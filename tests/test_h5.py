import numpy as np
import polars as pl
import pytest

from edgelab import backtest as bt
from edgelab import experiments, features, h5, run_h5

MIN, HOUR, DAY = 60_000, 3_600_000, 86_400_000
T0 = 1_577_836_800_000  # 2020-01-01


def sparse(hourly_close):
    """Velas só nos minutos que contam: a última de cada hora e as de execução (minutos 1 e 61)."""
    n = len(hourly_close)
    ends = T0 + (np.arange(n) + 1) * HOUR
    last = pl.DataFrame({"event_time": ends - MIN, "open": hourly_close, "close": hourly_close})
    fills = pl.DataFrame({"event_time": ends + MIN, "open": hourly_close, "close": hourly_close})
    return pl.concat([last, fills]).with_columns((pl.col("event_time") + MIN).alias("available_at")).sort("event_time")


def walk(days, seed, momentum=0.0):
    """Passeio aleatório horário. Com momentum > 0, cada dia continua os três anteriores."""
    rng = np.random.default_rng(seed)
    daily = []
    for _ in range(days):
        drift = momentum * np.sign(sum(daily[-3:])) if len(daily) >= 3 else 0.0
        daily.append(drift + rng.normal(0, 0.02))
    hourly = np.repeat(np.array(daily) / 24, 24) + rng.normal(0, 1e-3, days * 24)
    return 20_000 * np.exp(np.cumsum(hourly))


def test_features_match_live_recalculation():
    k = sparse(walk(500, 1))
    batch = features.compute(k)
    for day in (420, 455, 499):
        t = T0 + day * DAY
        live = features.compute(k.filter(pl.col("available_at") <= t)).tail(1)
        offline = batch.filter(pl.col("decision_time") == t)
        assert live["decision_time"].item() == t
        assert live.row(0) == pytest.approx(offline.row(0), rel=1e-9)


@pytest.mark.parametrize("vol,r24,r72,expected", [
    (1.0, 0.09, -0.01, -1), (1.0, 0.01, 0.02, 1),   # vol. baixa: segue 72h
    (3.0, 0.09, 0.10, -1), (3.0, -0.09, 0.10, 1),   # vol. alta e extremo: contra 24h
    (3.0, 0.01, 0.10, 0),                            # vol. alta sem extremo: fora
])
def test_rule(vol, r24, r72, expected):
    f = pl.DataFrame({"vol_7d": [vol], "vol_hi": [2.0], "ret_24h": [r24], "ret_72h": [r72], "abs24_p90": [0.05]})
    assert f.select(h5.position()).item() == expected


def test_accounting_by_hand():
    t = T0 + np.arange(5) * DAY
    k = pl.DataFrame({"event_time": t + MIN, "available_at": t + 2 * MIN, "open": [100.0, 101.0, 101.0, 99.99, 99.99]})
    funding = pl.DataFrame({"event_time": t[:-1] + 8 * HOUR, "rate": [0.0001] * 4})
    days = bt.market_days(k, funding, t, 1)
    assert days["ret_bp"].to_list() == pytest.approx([100, 0, -100, 0])
    pos = np.array([1, 1, -1, 0], dtype=np.int8)
    tr = bt.trades(pos, days, 13)
    # long: +100 - 2 de funding - 13; short: +100 + 1 de funding - 13
    assert tr["net_bp"].to_list() == pytest.approx([85, 88])
    assert bt.daily_net(pos, days, 13).sum() == pytest.approx(tr["net_bp"].sum())


def test_missing_fill_fails_loudly():
    t = T0 + np.arange(3) * DAY
    k = pl.DataFrame({"event_time": t[:2] + MIN, "open": [1.0, 1.0]})
    with pytest.raises(KeyError):
        bt.market_days(k, pl.DataFrame({"event_time": [T0], "rate": [0.0]}), t, 1)


CFG = {"period": {"first_decision": "2021-01-01", "last_decision": "2024-12-01"},
       "execution": {"delay_min": 1, "stress_delay_min": 61},
       "validation": {"block_days": 28, "n_boot": 500, "controls": 200, "min_trades": 100, "max_year_share": 0.5,
                      "dsr_min": 0.95, "control_percentile": 95}}


def simulate(seed, momentum):
    k = sparse(walk(1800, seed, momentum))
    funding = pl.DataFrame({"event_time": T0 + np.arange(1800 * 3) * 8 * HOUR, "rate": np.zeros(1800 * 3)})
    return run_h5.evaluate(k, funding, CFG, 13, 1)


def test_pipeline_finds_a_planted_edge():
    r = simulate(5, 0.008)
    assert r["gates"]["1_ic_95"] and r["gates"]["6_labels_baralhadas"] and r["gates"]["4_custos_1_5x"]


def test_every_strategy_total_equals_sum_of_its_trades():
    r = simulate(5, 0.0)
    for s in (r["main"], *r["baselines"].values(), *r["diagnostics"]["ablação"].values()):
        assert s["trades"] * s["mean_net_bp"] == pytest.approx(s["total_net_bp"], abs=0.01 * s["trades"] + 0.1)
    assert r["baselines"]["comprar e segurar"]["trades"] == 1


def test_pipeline_rejects_random_walks():
    verdicts = [simulate(s, 0.0)["verdict"] for s in range(12)]
    assert verdicts.count("SEM EDGE") >= 11


def test_experiment_runs_only_once(tmp_path):
    log = tmp_path / "e.jsonl"
    experiments.record({"id": "x"}, log)
    with pytest.raises(RuntimeError, match="já foi corrida"):
        experiments.start("x", log)
