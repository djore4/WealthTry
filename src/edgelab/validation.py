"""Estatística de validação. As três primeiras funções foram portadas do CryptoScan (Trade@b40c8d5) e são
comparadas com a saída do código original em tests/fixtures/cryptoscan_golden.json."""
from collections.abc import Callable

import numpy as np
from scipy.stats import kurtosis, norm, skew

from .power import expected_max_sharpe

DAY_MS = 86_400_000


def mulberry32(seed: int) -> Callable[[], float]:
    """Gerador do CryptoScan (backtest/engine.ts), para reproduzir os mesmos números."""
    a, mask = seed & 0xFFFFFFFF, 0xFFFFFFFF

    def draw() -> float:
        nonlocal a
        a = (a + 0x6D2B79F5) & mask
        t = ((a ^ (a >> 15)) * (a | 1)) & mask
        t ^= (t + (((t ^ (t >> 7)) * (t | 61)) & mask)) & mask
        return (t ^ (t >> 14)) / 4294967296

    return draw


def block_bootstrap(times_ms, values, block_days: int = 7, n_boot: int = 2000, seed: int = 7) -> dict:
    """IC a 95% da média por blocos de calendário: observações do mesmo bloco são sorteadas juntas."""
    blocks: dict[int, list[float]] = {}
    for t, v in zip(times_ms, values, strict=True):
        blocks.setdefault(int(t) // (block_days * DAY_MS), []).append(float(v))
    sums = np.array([sum(b) for b in blocks.values()])
    counts = np.array([len(b) for b in blocks.values()])
    m = len(blocks)
    if m < 5:
        return {"lo": None, "hi": None, "se": None, "blocks": m}
    draw = mulberry32(seed)
    idx = np.array([int(draw() * m) for _ in range(n_boot * m)]).reshape(n_boot, m)
    means = np.sort(sums[idx].sum(axis=1) / counts[idx].sum(axis=1))
    return {"lo": float(means[int(0.025 * n_boot)]), "hi": float(means[int(0.975 * n_boot)]),
            "se": float(means.std(ddof=1)), "blocks": m}


def bh_qvalues(pvalues) -> np.ndarray:
    """Benjamini-Hochberg: q-value de cada teste."""
    p = np.asarray(pvalues, dtype=float)
    order, m = np.argsort(p, kind="stable"), len(p)
    q = np.empty(m)
    q[order] = np.minimum.accumulate((p[order] * m / np.arange(1, m + 1))[::-1])[::-1]
    return np.minimum(q, 1.0)


def sharpe(daily: np.ndarray) -> float:
    sd = daily.std(ddof=1)
    return float(daily.mean() / sd * np.sqrt(365.25)) if sd > 0 else 0.0


def deflated_sharpe(daily: np.ndarray, trials: int) -> float:
    """Probabilidade de o Sharpe real exceder o máximo esperado de `trials` estratégias sem edge."""
    n = len(daily)
    sr = sharpe(daily) / np.sqrt(365.25)
    sr0 = expected_max_sharpe(trials, n / 365.25) / np.sqrt(365.25)
    spread = 1 - skew(daily) * sr + (kurtosis(daily, fisher=False) - 1) / 4 * sr**2
    return float(norm.cdf((sr - sr0) * np.sqrt(n - 1) / np.sqrt(spread)))


def shifted_controls(positions: np.ndarray, score: Callable[[np.ndarray], float], n: int = 1000,
                     min_shift: int = 30, seed: int = 20261225) -> np.ndarray:
    """Labels baralhadas por blocos: desloca as posições no tempo. Mantém rotação, exposição e persistência
    e destrói só a ligação ao retorno. Muitas sementes, porque uma só engana."""
    shifts = np.random.default_rng(seed).integers(min_shift, len(positions) - min_shift, n)
    return np.array([score(np.roll(positions, int(s))) for s in shifts])
