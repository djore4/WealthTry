"""Corre o teste pré-registado de H5. Ver docs/preregisto-h5.md."""
from datetime import UTC, datetime

import numpy as np
import polars as pl

from . import backtest as bt
from . import binance, config, experiments, features, h5, validation

ID = "H5-confirmatorio-v1"
DAY = 86_400_000


def evaluate(k: pl.DataFrame, funding: pl.DataFrame, cfg: dict, cost: float, trials: int) -> dict:
    """Avaliação completa. Não lê nem escreve ficheiros, para poder ser testada com dados sintéticos."""
    period, ex, v = cfg["period"], cfg["execution"], cfg["validation"]
    first, last = (config.ms(config.day(period[x])) for x in ("first_decision", "last_decision"))
    decisions = np.arange(first, last + 1, DAY)
    f = pl.DataFrame({"decision_time": decisions[:-1]}).join(features.compute(k), on="decision_time", how="left")
    if f.null_count().sum_horizontal().item():
        raise ValueError("Faltam features em dias de decisão.")
    days = bt.market_days(k, funding, decisions, ex["delay_min"])
    year = np.array([datetime.fromtimestamp(t / 1000, UTC).year for t in decisions[:-1]])

    def pos_of(expr: pl.Expr) -> np.ndarray:
        return f.with_columns(expr.alias("p"))["p"].to_numpy()  # with_columns: um literal ocupa todos os dias

    def summary(pos: np.ndarray, d: pl.DataFrame = days, c: float = cost) -> dict:
        t, net = bt.trades(pos, d, c), bt.daily_net(pos, d, c)
        return {"trades": t.height, "mean_net_bp": round(t["net_bp"].mean(), 2) if t.height else None,
                "total_net_bp": round(float(net.sum()), 1), "sharpe": round(validation.sharpe(net), 3)}

    pos = pos_of(h5.position())
    net, t = bt.daily_net(pos, days, cost), bt.trades(pos, days, cost)
    ci = validation.block_bootstrap(t["entry_time"], t["net_bp"], v["block_days"], v["n_boot"])
    sr = validation.sharpe(net)
    baselines = {n: summary(pos_of(e)) for n, e in h5.BASELINES.items()}
    controls = validation.shifted_controls(pos, lambda p: validation.sharpe(bt.daily_net(p, days, cost)), v["controls"])
    pct = float((controls < sr).mean() * 100)
    by_year = {int(y): round(float(net[year == y].sum()), 1) for y in np.unique(year)}
    total = float(net.sum())
    share = max(by_year.values()) / total if total > 0 else None
    dsr = {str(n): round(validation.deflated_sharpe(net, n), 4) for n in (1, 20, trials)}
    stress = {f"{s}x": summary(pos, c=cost * s) for s in (1.5, 2.0)}

    gates = {
        "1_ic_95": ci["lo"] is not None and ci["lo"] > 0,
        "2_deflated_sharpe": dsr[str(trials)] >= v["dsr_min"],
        "3_baselines": sr > max(0.0, *(b["sharpe"] for b in baselines.values())),
        "4_custos_1_5x": stress["1.5x"]["mean_net_bp"] > 0,
        "5_amostra_e_anos": t.height >= v["min_trades"] and share is not None and share <= v["max_year_share"],
        "6_labels_baralhadas": pct >= v["control_percentile"],
    }
    core = all(gates[g] for g in ("1_ic_95", "3_baselines", "4_custos_1_5x", "6_labels_baralhadas"))
    verdict = "PASSA GATE 3" if all(gates.values()) else "INCONCLUSIVO" if core else "SEM EDGE"

    equity = np.cumsum(net)
    slow = bt.market_days(k, funding, decisions, ex["stress_delay_min"])
    high = f.select(pl.col("vol_7d") > pl.col("vol_hi")).to_series().to_numpy()
    gross = pos * days["ret_bp"].to_numpy()
    best = t["net_bp"].sort(descending=True)[5:]
    return {
        "verdict": verdict, "gates": gates,
        "main": {**summary(pos), "ci95_bp": [ci["lo"], ci["hi"]], "blocks": ci["blocks"],
                 "win_rate": round(float((t["net_bp"] > 0).mean()), 4), "mean_days": round(t["days"].mean(), 2),
                 "gross_bp": round(float(gross.sum()), 1), "days_in_market": round(float((pos != 0).mean()), 3),
                 "max_drawdown_bp": round(float((np.maximum.accumulate(np.append(0, equity))[1:] - equity).max()), 1)},
        "deflated_sharpe": dsr, "trials_total": trials,
        "baselines": baselines, "control_percentile": round(pct, 1),
        "control_sharpe_p95": round(float(np.percentile(controls, 95)), 3),
        "by_year_bp": by_year, "max_year_share": round(share, 3) if share is not None else None,
        "diagnostics": {
            "custos": stress,
            "custo cobrado todos os dias (média por dia, bp)": round(float(
                (gross - pos * days["funding_bp"].to_numpy())[pos != 0].mean() - cost), 2),
            "atraso +60 min": summary(pos, slow),
            "atraso +1 dia": summary(np.concatenate([[0], pos[:-1]]).astype(np.int8)),
            "sem os 5 melhores trades (média, bp)": round(best.mean(), 2),
            "por regime (bp)": {"vol. alta": round(float(net[high].sum()), 1),
                                "vol. baixa e média": round(float(net[~high].sum()), 1)},
            "ablação": {n: summary(pos_of(e)) for n, e in h5.ABLATION.items()},
        },
        "equity": {"decision_time": decisions[:-1].tolist(), "h5_bp": np.round(equity, 1).tolist(),
                   "hold_bp": np.round(np.cumsum(bt.daily_net(pos_of(h5.BASELINES["comprar e segurar"]), days, cost)),
                                       1).tolist()},
    }


def run(correction: str | None = None) -> dict:
    """Corre uma vez. Com `correction`, repete só para corrigir um erro acessório: o resultado principal de H5
    tem de ficar igual ao já registado, e o registo original mantém-se."""
    log = experiments.read()
    original = next((e for e in log if e["id"] == ID), None)
    if correction and not original:
        raise RuntimeError("Não há resultado para corrigir.")
    entry_id = f"{ID}+correcao{sum(e['id'].startswith(ID) for e in log)}" if correction else ID
    commit = experiments.start(entry_id)
    cfg = config.load("h5")
    costs = config.load("project")["costs"]
    first, last = config.day(cfg["period"]["data_start"]), config.day(cfg["period"]["data_end"])
    k, k_hash = binance.load_klines(first, last)
    funding, f_hash = binance.load_funding(first, last)
    trials = original["result"]["trials_total"] if original else experiments.inherited() + len(log) + 1
    result = evaluate(k, funding, cfg, config.round_trip_cost_bp(costs), trials)
    equity = result.pop("equity")
    if original and result["main"] != original["result"]["main"]:
        raise RuntimeError("A correção alterou o resultado principal. Isso exige novo pré-registo.")
    entry = {"id": entry_id, "commit": commit, "data_sha256": {"klines": k_hash, "funding": f_hash},
             "params": {**cfg, "costs": costs}, "result": result}
    experiments.record(entry | ({"correction": correction} if correction else {}))
    pl.DataFrame(equity).write_csv(config.ROOT / "reports" / "h5_equity.csv")
    return result
