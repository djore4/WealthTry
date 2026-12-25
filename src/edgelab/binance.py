"""Arquivo público da Binance (proxy da Bybit enquanto não houver backfill próprio).

Meses completos vêm de ficheiros mensais; o mês onde começa o holdout vem de ficheiros diários,
para que nenhum dado do holdout chegue sequer ao disco.
"""
import hashlib
import io
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import polars as pl

from . import config, holdout

BASE = "https://data.binance.vision/data/futures/um"
SYMBOL = "BTCUSDT"


def _next_month(d: date) -> date:
    return date(d.year + d.month // 12, d.month % 12 + 1, 1)


def kline_paths(first: date, last: date) -> list[str]:
    """Ficheiros de velas de 1 min que cobrem [first, last], sem tocar em dias fora do intervalo."""
    holdout.assert_allowed(last)
    out, d = [], first
    while d <= last:
        end = _next_month(d) - timedelta(days=1)
        if d.day == 1 and end <= last:
            out.append(f"monthly/klines/{SYMBOL}/1m/{SYMBOL}-1m-{d:%Y-%m}.zip")
            d = _next_month(d)
        else:
            out.append(f"daily/klines/{SYMBOL}/1m/{SYMBOL}-1m-{d}.zip")
            d += timedelta(days=1)
    return out


def _get(url: str) -> bytes:
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2**attempt)
    raise AssertionError


def fetch(rel: str) -> tuple[str, Path, str]:
    """Descarrega um ficheiro e confere o SHA-256 publicado pela Binance."""
    target = config.DATA / "raw" / "binance" / rel
    if not target.exists():
        body = _get(f"{BASE}/{rel}")
        expected = _get(f"{BASE}/{rel}.CHECKSUM").decode().split()[0]
        if hashlib.sha256(body).hexdigest() != expected:
            raise ValueError(f"Checksum errado: {rel}")
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".part")
        tmp.write_bytes(body)
        tmp.rename(target)
    return rel, target, hashlib.sha256(target.read_bytes()).hexdigest()


def parse_klines(raw: bytes) -> pl.DataFrame:
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        body = z.read(z.namelist()[0])
    df = pl.read_csv(body, has_header=body[:1].isalpha(), infer_schema_length=0)
    df.columns = [f"c{i}" for i in range(df.width)]
    names = ["open", "high", "low", "close", "volume"]
    return df.select(
        pl.col("c0").cast(pl.Int64).alias("event_time"),
        (pl.col("c0").cast(pl.Int64) + 60_000).alias("available_at"),
        *[pl.col(f"c{i + 1}").cast(pl.Float64).alias(n) for i, n in enumerate(names)],
    )


def load_klines(first: date, last: date) -> tuple[pl.DataFrame, str]:
    """Devolve as velas e um hash único que identifica exatamente os ficheiros usados."""
    with ThreadPoolExecutor(12) as pool:
        files = list(pool.map(fetch, kline_paths(first, last)))
    digest = hashlib.sha256("".join(f"{r}:{h}\n" for r, _, h in files).encode()).hexdigest()
    df = pl.concat([parse_klines(p.read_bytes()) for _, p, _ in files]).unique("event_time").sort("event_time")
    return holdout.assert_clean(df), digest


def completeness(df: pl.DataFrame) -> dict:
    t = df["event_time"]
    expected = (t[-1] - t[0]) // 60_000 + 1
    return {"rows": df.height, "expected": expected, "ratio": df.height / expected}


def load_funding(first: date, last: date) -> tuple[pl.DataFrame, str]:
    """Funding liquidado. Só há ficheiros mensais, por isso `last` tem de ser o fim de um mês."""
    holdout.assert_allowed(last)
    if (last + timedelta(days=1)).day != 1 or first.day != 1:
        raise ValueError("O funding só pode ser pedido em meses completos.")
    paths, d = [], first
    while d <= last:
        paths.append(f"monthly/fundingRate/{SYMBOL}/{SYMBOL}-fundingRate-{d:%Y-%m}.zip")
        d = _next_month(d)
    with ThreadPoolExecutor(12) as pool:
        files = list(pool.map(fetch, paths))
    frames = []
    for _, p, _ in files:
        with zipfile.ZipFile(p) as z:
            raw = pl.read_csv(z.read(z.namelist()[0]))
        frames.append(raw.select(pl.col("calc_time").cast(pl.Int64).alias("event_time"),
                                 pl.col("calc_time").cast(pl.Int64).alias("available_at"),
                                 pl.col("last_funding_rate").cast(pl.Float64).alias("rate")))
    digest = hashlib.sha256("".join(f"{r}:{h}\n" for r, _, h in files).encode()).hexdigest()
    return holdout.assert_clean(pl.concat(frames).unique("event_time").sort("event_time")), digest
