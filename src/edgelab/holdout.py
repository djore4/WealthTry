"""Isolamento do holdout. Todo o acesso a dados passa por aqui.

O holdout e tudo o que vem depois ficam bloqueados. Só abrem uma vez, com um ficheiro de autorização
criado pelo dono do projeto e com o commit do modelo congelado. A abertura fica em reports/holdout_openings.jsonl.
"""
import json
from datetime import UTC, date, datetime
from pathlib import Path

import polars as pl

from . import config


class HoldoutLocked(RuntimeError):
    pass


def start() -> date:
    return config.day(config.load("project")["period"]["holdout_start"])


def assert_allowed(last_day: date) -> None:
    """Recusa um pedido cujo último dia (inclusive) toque no holdout."""
    if last_day >= start():
        raise HoldoutLocked(f"{last_day} está no holdout (começa em {start()}).")


def assert_clean(df: pl.DataFrame, columns: tuple[str, ...] = ("event_time", "available_at")) -> pl.DataFrame:
    """Segunda barreira: verifica os próprios registos, não só o intervalo pedido."""
    limit = config.ms(start())
    # available_at pode ser igual ao limite: a última vela fecha exatamente à meia-noite.
    if df.height and (df[columns[0]].max() >= limit or df[columns[1]].max() > limit):
        raise HoldoutLocked("Há registos do holdout nos dados.")
    return df


def open_once(model_commit: str, authorization: Path | None = None, log: Path | None = None) -> dict:
    auth_path = authorization or config.ROOT / "HOLDOUT_AUTHORIZATION.json"
    log_path = log or config.ROOT / "reports" / "holdout_openings.jsonl"
    if log_path.exists() and log_path.read_text().strip():
        raise HoldoutLocked("O holdout já foi aberto uma vez. Está queimado.")
    if not auth_path.exists():
        raise HoldoutLocked("Falta a autorização explícita do dono do projeto.")
    auth = json.loads(auth_path.read_text())
    if not auth.get("authorized_by") or auth.get("model_commit") != model_commit:
        raise HoldoutLocked("A autorização não corresponde ao modelo congelado.")
    entry = {"opened_at": datetime.now(UTC).isoformat(), **auth}
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a") as f:
        f.write(json.dumps(entry) + "\n")
    return entry
