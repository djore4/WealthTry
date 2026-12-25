"""H5: momentum e reversão condicionados ao regime de volatilidade. Regra única, sem parâmetros ajustados."""
import polars as pl


def position() -> pl.Expr:
    """+1 long, -1 short, 0 fora. Direções fixadas em HYPOTHESES.md."""
    high = pl.col("vol_7d") > pl.col("vol_hi")
    extreme = pl.col("ret_24h").abs() > pl.col("abs24_p90")
    return (
        pl.when(~high).then(pl.col("ret_72h").sign())
        .when(extreme).then(-pl.col("ret_24h").sign())
        .otherwise(0)
        .cast(pl.Int8)
    )


BASELINES = {
    "comprar e segurar": pl.lit(1, pl.Int8),
    "momentum simples": pl.col("ret_72h").sign().cast(pl.Int8),
    "reversão simples": (-pl.col("ret_24h").sign()).cast(pl.Int8),
}
ABLATION = {
    "só momentum": pl.when(pl.col("vol_7d") > pl.col("vol_hi")).then(0).otherwise(position()).cast(pl.Int8),
    "só reversão": pl.when(pl.col("vol_7d") > pl.col("vol_hi")).then(position()).otherwise(0).cast(pl.Int8),
}
