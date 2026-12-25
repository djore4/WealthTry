"""Configuração do projeto, lida de config/*.toml."""
import os
import tomllib
from datetime import UTC, date, datetime
from pathlib import Path

ROOT = Path(os.environ.get("EDGELAB_ROOT", Path(__file__).resolve().parents[2]))
DATA = Path(os.environ.get("EDGELAB_DATA", ROOT / "data"))


def load(name: str) -> dict:
    return tomllib.loads((ROOT / "config" / f"{name}.toml").read_text(encoding="utf-8"))


def day(text: str) -> date:
    return date.fromisoformat(text)


def ms(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp() * 1000)


def round_trip_cost_bp(costs: dict) -> float:
    return 2 * costs["taker_fee_per_side"] + costs["spread_slippage_round_trip"]
