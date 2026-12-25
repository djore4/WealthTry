"""Poder estatístico dos gates. Aproximação normal com tentativas independentes."""
import numpy as np
from scipy.stats import norm

Z80 = norm.ppf(0.975) + norm.ppf(0.80)


def expected_max_sharpe(trials: int, years: float) -> float:
    """Sharpe anual máximo esperado de `trials` estratégias sem edge (Bailey e López de Prado, 2014)."""
    if trials <= 1:
        return 0.0
    g = np.euler_gamma
    return float(((1 - g) * norm.ppf(1 - 1 / trials) + g * norm.ppf(1 - 1 / (trials * np.e))) / np.sqrt(years))


def required_sharpe(trials: int, years: float) -> float:
    """Sharpe observado exigido: Deflated Sharpe >= 0,95 e IC a 95% acima de zero."""
    se = 1 / np.sqrt(years)
    return float(max(expected_max_sharpe(trials, years) + norm.ppf(0.95) * se, norm.ppf(0.975) * se))


def pass_probability(true_sharpe: float, trials: int, years: float) -> float:
    return float(norm.cdf((true_sharpe - required_sharpe(trials, years)) * np.sqrt(years)))


def years_to_confirm(true_sharpe: float) -> float:
    return float((Z80 / true_sharpe) ** 2)


def min_detectable_sharpe(days: float) -> float:
    return float(Z80 / np.sqrt(days / 365.25))


def min_detectable_net_bp(std_bp: float, trades: int) -> float:
    return float(Z80 * std_bp / np.sqrt(trades))
