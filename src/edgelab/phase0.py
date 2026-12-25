"""Gera o relatório da Fase 0: viabilidade, poder e tentativas herdadas."""
import json
import subprocess
from datetime import timedelta

from . import binance, config, holdout, power, viability


def _git(*args: str) -> str:
    cmd = ["git", "-C", str(config.ROOT), *args]
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout.strip()


def _commit() -> str:
    dirty = _git("status", "--porcelain", "--", "src", "config")
    return _git("rev-parse", "HEAD") + ("+alterações" if dirty else "")


def run() -> dict:
    p = config.load("project")
    studies = config.load("inherited_trials")["study"]
    last = holdout.start() - timedelta(days=1)
    k, digest = binance.load_klines(config.day(p["period"]["data_start"]), last)
    cost, years = config.round_trip_cost_bp(p["costs"]), p["period"]["oos_years"]
    v = p["viability"]
    rows = viability.table(k, v["horizons_min"], config.ms(config.day(p["period"]["recent_start"])), cost,
                           p["costs"]["stress"], v["max_breakeven"])
    inherited = sum(s["configs"] for s in studies)
    report = {
        "phase": 0, "commit": _commit(), "data_sha256": digest, "last_day_used": str(last),
        "source": "Binance BTCUSDT perp (proxy da Bybit)", "completeness": binance.completeness(k),
        "cost_round_trip_bp": cost, "viability": rows,
        "power": {
            "oos_years": years,
            "gate3": [{"trials": n, "required_sharpe": round(power.required_sharpe(n, years), 2),
                       "pass_probability": {str(s): round(power.pass_probability(s, n, years), 4)
                                            for s in (0.57, 1.0, 1.5, 2.0, 2.5)}}
                      for n in (1, 5, 20, 100, inherited)],
            "years_to_confirm": {str(s): round(power.years_to_confirm(s), 1) for s in (0.57, 1.0, 1.5, 2.0)},
            "min_detectable_sharpe_90d": round(power.min_detectable_sharpe(90), 1),
            "min_detectable_net_bp_200_trades": {
                str(r["horizon_min"]): round(power.min_detectable_net_bp(r["std_bp"], 200), 1) for r in rows},
        },
        "inherited_trials": {"total": inherited, "studies": studies},
        "experiments_run": 0, "verdict": "INCONCLUSIVO",
    }
    out = config.ROOT / "reports" / "phase0.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report
