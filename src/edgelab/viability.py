"""Viabilidade económica por horizonte. Não olha para nenhum sinal nem para a direção."""
import polars as pl

MIN = 60_000


def breakeven(cost_bp: float, mean_abs_bp: float) -> float:
    """Taxa de acerto de breakeven para payoff simétrico."""
    return 0.5 + cost_bp / (2 * mean_abs_bp)


def moves(k: pl.DataFrame, horizon_min: int) -> pl.DataFrame:
    """Movimentos absolutos sem sobreposição, em bp, entre aberturas separadas por `horizon_min`."""
    step = horizon_min * MIN
    grid = k.filter(pl.col("event_time") % step == 0).select("event_time", "open")
    exit_ = grid.select((pl.col("event_time") - step).alias("event_time"), pl.col("open").alias("exit"))
    return grid.join(exit_, on="event_time").select(
        pl.col("event_time").alias("decision_time"),
        ((pl.col("exit") / pl.col("open") - 1) * 1e4).alias("ret_bp"),
    )


def volatility_state(k: pl.DataFrame) -> pl.DataFrame:
    """Tercil da volatilidade de 7 dias face ao último ano, usando só velas de 1 h já fechadas."""
    hour = 60 * MIN
    return (
        k.group_by((pl.col("event_time") // hour * hour).alias("h"), maintain_order=True)
        .agg(pl.col("close").last(), pl.col("available_at").max())
        .with_columns(pl.col("close").log().diff().rolling_std(168).alias("vol"))
        .with_columns(
            pl.col("vol").rolling_quantile(1 / 3, window_size=8760, min_samples=2000).alias("lo"),
            pl.col("vol").rolling_quantile(2 / 3, window_size=8760, min_samples=2000).alias("hi"),
        )
        .drop_nulls()
        .select(
            "available_at",
            pl.when(pl.col("vol") > pl.col("hi")).then(pl.lit("alta"))
            .when(pl.col("vol") < pl.col("lo")).then(pl.lit("baixa"))
            .otherwise(pl.lit("média")).alias("vol_state"),
        )
        .sort("available_at")
    )


def table(k: pl.DataFrame, horizons: list[int], recent_ms: int, cost: float, stress: list[float],
          max_breakeven: float) -> list[dict]:
    state = volatility_state(k)
    out = []
    for h in horizons:
        m = moves(k, h).sort("decision_time").join_asof(
            state, left_on="decision_time", right_on="available_at", strategy="backward")
        recent = m.filter(pl.col("decision_time") >= recent_ms)
        full_abs, mean_abs = m["ret_bp"].abs().mean(), recent["ret_bp"].abs().mean()
        high = recent.filter(pl.col("vol_state") == "alta")["ret_bp"].abs().mean()
        be = breakeven(cost, mean_abs)
        out.append({
            "horizon_min": h, "n_recent": recent.height,
            "mean_abs_bp_full": round(full_abs, 1), "mean_abs_bp": round(mean_abs, 1),
            "median_abs_bp": round(recent["ret_bp"].abs().median(), 1), "std_bp": round(recent["ret_bp"].std(), 1),
            "breakeven": {str(s): round(breakeven(cost * s, mean_abs), 4) for s in stress},
            "breakeven_high_vol": round(breakeven(cost, high), 4),
            "viable": be <= max_breakeven,
        })
    return out
