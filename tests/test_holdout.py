import json
from datetime import date, timedelta

import polars as pl
import pytest

from edgelab import binance, config, holdout


def test_request_touching_holdout_is_refused():
    holdout.assert_allowed(holdout.start() - timedelta(days=1))
    for d in (holdout.start(), holdout.start() + timedelta(days=400)):
        with pytest.raises(holdout.HoldoutLocked):
            holdout.assert_allowed(d)
        with pytest.raises(holdout.HoldoutLocked):
            binance.kline_paths(date(2026, 1, 1), d)


def test_rows_are_checked_too():
    limit = config.ms(holdout.start())
    ok = pl.DataFrame({"event_time": [limit - 60_000], "available_at": [limit]})
    assert holdout.assert_clean(ok).height == 1
    with pytest.raises(holdout.HoldoutLocked):
        holdout.assert_clean(pl.DataFrame({"event_time": [limit], "available_at": [limit + 60_000]}))


def test_no_monthly_file_covers_the_holdout():
    paths = binance.kline_paths(date(2026, 5, 1), date(2026, 6, 24))
    assert paths[0].endswith("2026-05.zip")
    assert not any("monthly" in p and "2026-06" in p for p in paths)
    assert len(paths) == 25 and paths[-1].endswith("2026-06-24.zip")


def test_opens_only_once_and_only_with_matching_authorization(tmp_path):
    auth, log = tmp_path / "a.json", tmp_path / "log.jsonl"
    with pytest.raises(holdout.HoldoutLocked):
        holdout.open_once("abc", auth, log)
    auth.write_text(json.dumps({"authorized_by": "dono", "model_commit": "outro"}))
    with pytest.raises(holdout.HoldoutLocked):
        holdout.open_once("abc", auth, log)
    auth.write_text(json.dumps({"authorized_by": "dono", "model_commit": "abc"}))
    holdout.open_once("abc", auth, log)
    with pytest.raises(holdout.HoldoutLocked):
        holdout.open_once("abc", auth, log)
