import json
from pathlib import Path

import numpy as np
import pytest

from edgelab import power
from edgelab import validation as v

GOLDEN = json.loads((Path(__file__).parent / "fixtures" / "cryptoscan_golden.json").read_text())


def test_ports_match_the_original_code():
    draw = v.mulberry32(7)
    assert [draw() for _ in range(5)] == pytest.approx(GOLDEN["rng7"], abs=1e-15)
    b, g = v.block_bootstrap(GOLDEN["times"], GOLDEN["values"]), GOLDEN["bootstrap"]
    assert [b["lo"], b["hi"], b["se"], b["blocks"]] == pytest.approx([g["lo"], g["hi"], g["se"], g["blocks"]])
    assert v.bh_qvalues(GOLDEN["p"]) == pytest.approx(GOLDEN["q"])


def test_block_bootstrap_is_wider_when_blocks_are_correlated():
    rng = np.random.default_rng(0)
    t = np.arange(700) * v.DAY_MS
    x = np.repeat(rng.normal(0, 1, 100), 7)
    assert v.block_bootstrap(t, x, 7)["se"] > 2 * v.block_bootstrap(t, x, 1)["se"]


def test_deflated_sharpe_falls_with_trials_and_agrees_with_power():
    x = np.random.default_rng(3).normal(0.05, 1, 2000)
    assert v.deflated_sharpe(x, 1) > v.deflated_sharpe(x, 20) > v.deflated_sharpe(x, 9943)
    years = 2000 / 365.25
    z = np.random.default_rng(4).normal(0, 1, 2000)
    z = (z - z.mean()) / z.std(ddof=1) + power.required_sharpe(20, years) / np.sqrt(365.25)
    assert v.deflated_sharpe(z, 20) == pytest.approx(0.95, abs=0.01)
