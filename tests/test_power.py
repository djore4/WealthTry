import numpy as np
import pytest

from edgelab import power


def test_expected_max_matches_simulation():
    years, trials = 4.25, 50
    sims = np.random.default_rng(1).normal(0, 1 / np.sqrt(years), (20_000, trials)).max(axis=1)
    assert power.expected_max_sharpe(trials, years) == pytest.approx(sims.mean(), rel=0.02)


def test_more_trials_make_it_harder():
    req = [power.required_sharpe(n, 4.25) for n in (1, 5, 20, 100, 10_000)]
    assert req == sorted(req) and len(set(req)) == 5


def test_no_edge_rarely_passes():
    assert power.pass_probability(0, 1, 4.25) == pytest.approx(0.025)
    assert power.pass_probability(0, 20, 4.25) < 0.001


def test_years_to_confirm_is_consistent_with_mde():
    assert power.min_detectable_sharpe(power.years_to_confirm(1.5) * 365.25) == pytest.approx(1.5)
