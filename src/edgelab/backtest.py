"""Contabilidade diária de uma posição de cada vez, em bp do nocional.

O dia i vai da execução da decisão i até à execução da decisão i+1. Paga-se custo só quando a posição muda.
Um trade é uma sequência de dias com a mesma posição diferente de zero.
"""
import numpy as np
import polars as pl

MIN = 60_000


def market_days(k: pl.DataFrame, funding: pl.DataFrame, decisions: np.ndarray, delay_min: int) -> pl.DataFrame:
    """Retorno do preço e funding entre execuções consecutivas. Falha se faltar um preço de execução."""
    opens = dict(k.filter(pl.col("event_time").is_in((decisions + delay_min * MIN).tolist()))
                 .select("event_time", "open").iter_rows())
    fills = np.array([opens[int(t) + delay_min * MIN] for t in decisions])
    ft, fr = funding["event_time"].to_numpy(), funding["rate"].to_numpy()
    cum = np.concatenate([[0.0], np.cumsum(fr)])
    at = np.searchsorted(ft, decisions + delay_min * MIN, side="right")
    return pl.DataFrame({
        "decision_time": decisions[:-1],
        "ret_bp": (fills[1:] / fills[:-1] - 1) * 1e4,
        "funding_bp": (cum[at[1:]] - cum[at[:-1]]) * 1e4,
    })


def daily_net(pos: np.ndarray, days: pl.DataFrame, cost_rt_bp: float) -> np.ndarray:
    if len(pos) != days.height:
        raise ValueError("Uma posição por dia, exatamente.")
    pos = pos.astype(float)
    turnover = np.abs(np.diff(pos, prepend=0.0))
    turnover[-1] += abs(pos[-1])  # fecho no fim
    return pos * (days["ret_bp"].to_numpy() - days["funding_bp"].to_numpy()) - turnover * cost_rt_bp / 2


def trades(pos: np.ndarray, days: pl.DataFrame, cost_rt_bp: float) -> pl.DataFrame:
    """Um registo por trade. A soma dos trades é igual à soma dos dias."""
    gross = pos.astype(float) * (days["ret_bp"].to_numpy() - days["funding_bp"].to_numpy())
    start = np.flatnonzero(np.diff(pos, prepend=pos[0] + 1) != 0)
    end = np.append(start[1:], len(pos))
    t = days["decision_time"].to_numpy()
    rows = [(int(t[a]), int(pos[a]), int(b - a), float(gross[a:b].sum() - cost_rt_bp))
            for a, b in zip(start, end, strict=True) if pos[a] != 0]
    return pl.DataFrame(rows, schema=["entry_time", "side", "days", "net_bp"], orient="row")
