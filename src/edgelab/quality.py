"""Esquemas da recolha live e relatório diário de qualidade."""
import json
from datetime import date, timedelta
from itertools import pairwise
from pathlib import Path

import polars as pl

from . import config

I, F, S = pl.Int64, pl.Float64, pl.String
_L = pl.List(pl.Float64)
STREAMS = {
    "trades": {"id": S, "event_time": I, "available_at": I, "price": F, "size": F, "taker_side": S,
               "backfilled": pl.Boolean},
    "book": {"available_at": I, "event_time": I, "bid_px": _L, "bid_sz": _L, "ask_px": _L, "ask_sz": _L},
    "liquidations": {"event_time": I, "available_at": I, "liquidated": S, "size": F, "bankruptcy_price": F},
    "ticker": {"available_at": I, "event_time": I, "mark": F, "index": F, "last": F, "open_interest": F,
               "funding_rate": F, "next_funding_time": F},
    "gaps": {"available_at": I, "start": I, "end": I},
}
MIN_COMPLETENESS = 0.995


def load(stream: str, day: date, root: Path) -> pl.DataFrame:
    files = sorted((root / stream / f"date={day}").glob("*.parquet"))
    if not files:
        return pl.DataFrame(schema=STREAMS[stream])
    df = pl.concat([pl.read_parquet(f) for f in files])
    # Uma falha a meio da compactação pode deixar partes repetidas.
    return (df.unique("id") if stream == "trades" else df.unique()).sort("available_at")


def compact(stream: str, day: date, root: Path) -> None:
    folder = root / stream / f"date={day}"
    files = sorted(folder.glob("*.parquet"))
    if len(files) < 2:
        return
    tmp = folder / "day.tmp"
    load(stream, day, root).write_parquet(tmp, compression="zstd")
    tmp.replace(folder / "day.parquet")
    for f in files:
        if f.name != "day.parquet":
            f.unlink()


def daily(day: date, root: Path | None = None) -> dict:
    """Completude = segundos do dia com livro e com ticker frescos. É o critério do Gate 1."""
    root = root or config.DATA / "live"
    d = {s: load(s, day, root) for s in STREAMS}

    def seconds(s: str) -> float:
        return d[s].select((pl.col("available_at") // 1000).n_unique()).item() / 86_400

    trades, tick = d["trades"].sort("event_time"), d["ticker"]
    jumps = trades.select((pl.col("price").log().diff().abs() > 0.01).sum()).item()
    basis = tick.select(((pl.col("mark") / pl.col("index") - 1).abs() > 0.005).sum()).item()
    lat = d["trades"].filter(~pl.col("backfilled")).select(pl.col("available_at") - pl.col("event_time")).to_series()
    completeness = min(seconds("book"), seconds("ticker"))
    report = {
        "day": str(day), "completeness": round(completeness, 5), "pass": completeness >= MIN_COMPLETENESS,
        "rows": {s: x.height for s, x in d.items()},
        "gaps": d["gaps"].height, "gap_seconds": round((d["gaps"]["end"] - d["gaps"]["start"]).sum() / 1000, 1),
        "price_jumps_over_1pct": jumps, "mark_index_over_50bp": basis,
        "latency_ms": {"median": lat.median(), "p99": lat.quantile(0.99)} if lat.len() else None,
        "mb": round(sum(f.stat().st_size for s in STREAMS
                        for f in (root / s / f"date={day}").glob("*.parquet")) / 1e6, 1),
    }
    for s in STREAMS:
        compact(s, day, root)
    out = root / "quality"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{day}.json").write_text(json.dumps(report, indent=2))
    return report


def gate1(root: Path | None = None) -> dict:
    """Os últimos 7 relatórios diários têm de ser seguidos e todos com pelo menos 99,5%."""
    root = root or config.DATA / "live"
    reports = [json.loads(f.read_text()) for f in sorted((root / "quality").glob("*.json"))[-7:]]
    days = [date.fromisoformat(r["day"]) for r in reports]
    consecutive = all(b - a == timedelta(days=1) for a, b in pairwise(days))
    return {"days": len(days), "consecutive": consecutive, "pass": len(days) == 7 and consecutive
            and all(r["pass"] for r in reports), "completeness": {r["day"]: r["completeness"] for r in reports}}
