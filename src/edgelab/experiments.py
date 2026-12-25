"""Registo de experiências: só acrescenta, e uma experiência pré-registada só corre uma vez."""
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from . import config

LOG = config.ROOT / "reports" / "experiments.jsonl"


def git(*args: str) -> str:
    cmd = ["git", "-C", str(config.ROOT), *args]
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout.strip()


def read(log: Path = LOG) -> list[dict]:
    return [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines() if x] if log.exists() else []


def inherited() -> int:
    return sum(s["configs"] for s in config.load("inherited_trials")["study"])


def start(experiment_id: str, log: Path = LOG) -> str:
    """Recusa repetir uma experiência ou correr código por commitar. Devolve o commit."""
    if any(e["id"] == experiment_id for e in read(log)):
        raise RuntimeError(f"{experiment_id} já foi corrida. Uma nova corrida exige novo pré-registo.")
    if git("status", "--porcelain", "--", "src", "config", "docs"):
        raise RuntimeError("Há alterações por commitar. O pré-registo tem de estar no histórico antes de correr.")
    return git("rev-parse", "HEAD")


def record(entry: dict, log: Path = LOG) -> None:
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"recorded_at": datetime.now(UTC).isoformat(), **entry}, ensure_ascii=False) + "\n")
