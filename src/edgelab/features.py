"""Motor único de features. Treino, backtest e live chamam `compute`; não há outra implementação.

Convenção: a linha com `decision_time` t só usa velas com `available_at <= t`.
"""
import polars as pl

HOUR = 3_600_000
VOL_WINDOW = 168
YEAR_WINDOW = 8760


def hourly_closes(k: pl.DataFrame) -> pl.DataFrame:
    """Fecho de cada hora completa. Horas com minutos em falta no fim não contam."""
    return (
        k.filter(pl.col("available_at") % HOUR == 0)
        .select(pl.col("available_at").alias("decision_time"), "close")
        .sort("decision_time")
    )


def compute(k: pl.DataFrame) -> pl.DataFrame:
    h = hourly_closes(k)
    past = h.select("decision_time", "close")
    for hours in (24, 72):
        lagged = past.select(pl.col("decision_time") + hours * HOUR, pl.col("close").alias("_c"))
        h = h.join(lagged, on="decision_time", how="left").with_columns(
            (pl.col("close") / pl.col("_c") - 1).alias(f"ret_{hours}h")).drop("_c")
    return h.with_columns(
        pl.col("close").log().diff().rolling_std(VOL_WINDOW).alias("vol_7d"),
        pl.col("ret_24h").abs().rolling_quantile(0.9, window_size=YEAR_WINDOW, min_samples=2000).alias("abs24_p90"),
    ).with_columns(
        pl.col("vol_7d").rolling_quantile(1 / 3, window_size=YEAR_WINDOW, min_samples=2000).alias("vol_lo"),
        pl.col("vol_7d").rolling_quantile(2 / 3, window_size=YEAR_WINDOW, min_samples=2000).alias("vol_hi"),
    )
