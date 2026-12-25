import asyncio
import json
from datetime import UTC, date, datetime, timedelta

import polars as pl
import pytest
import websockets

from edgelab import collector as c
from edgelab import quality


def trade(i, price="100"):
    return {"T": c.now_ms(), "s": c.SYMBOL, "S": "Buy", "v": "0.5", "p": price, "i": i, "seq": 1}


def message(topic, data, kind="snapshot"):
    return {"topic": f"{topic}.{c.SYMBOL}", "type": kind, "ts": c.now_ms(), "data": data}


BOOK = {"s": c.SYMBOL, "b": [["99.5", "1"], ["99", "2"]], "a": [["100", "3"], ["100.5", "4"]], "u": 1, "seq": 1}
TICKER = {"markPrice": "100", "indexPrice": "100.1", "lastPrice": "100", "openInterest": "5", "fundingRate": "0.0001",
          "nextFundingTime": "1800000000000"}


def test_book_deltas_and_reset():
    b = c.Book()
    b.apply(message("orderbook.50", BOOK, "delta"), 1)
    assert b.row() is None  # delta sem snapshot é ignorado
    b.apply(message("orderbook.50", BOOK), 1)
    b.apply(message("orderbook.50", {"b": [["99.5", "0"], ["99.2", "7"]], "a": []}, "delta"), 2)
    assert b.row()["bid_px"] == [99.2, 99.0] and b.row()["bid_sz"] == [7.0, 2.0] and b.row()["ask_px"] == [100.0, 100.5]
    b.apply(message("orderbook.50", {"b": [["100", "1"]], "a": []}, "delta"), 3)
    assert b.crossed()


def test_ticker_delta_keeps_unchanged_fields_and_liquidation_side(tmp_path):
    x = c.Collector(tmp_path)
    x.handle(message("tickers", TICKER), c.now_ms())
    x.handle(message("tickers", {"markPrice": "101"}, "delta"), c.now_ms())
    assert x.ticker["mark"] == 101 and x.ticker["index"] == 100.1
    x.handle(message("allLiquidation", [{"T": 1, "s": c.SYMBOL, "S": "Buy", "v": "1", "p": "90"}]), c.now_ms())
    assert x.buf["liquidations"][0]["liquidated"] == "long"


def test_stale_book_is_not_sampled(tmp_path):
    x = c.Collector(tmp_path)
    x.connected = True
    x.handle(message("orderbook.50", BOOK), c.now_ms())
    x.sample()
    x.book.received -= 5000  # os outros streams podem continuar vivos
    x.sample()
    assert len(x.buf["book"]) == 1


def test_reconnects_deduplicates_and_records_the_gap(tmp_path, monkeypatch):
    sessions = []

    async def server(ws):
        sessions.append(json.loads(await ws.recv())["args"])
        for m in (message("orderbook.50", BOOK), message("tickers", TICKER)):
            await ws.send(json.dumps(m))
        # O trade "b" repete-se depois da reconexão.
        await ws.send(json.dumps(message("publicTrade", [trade("a"), trade("b")] if len(sessions) == 1
                                         else [trade("b"), trade("c")])))
        if len(sessions) == 1:
            await asyncio.sleep(1.2)
            return  # o servidor desliga
        while True:
            await asyncio.sleep(0.2)
            await ws.send(json.dumps(message("tickers", {"markPrice": "101"}, "delta")))

    async def scenario():
        async with websockets.serve(server, "127.0.0.1", 0) as s:
            monkeypatch.setattr(c, "WS_URL", f"ws://127.0.0.1:{s.sockets[0].getsockname()[1]}")
            x = c.Collector(tmp_path)
            backfilled = {"execId": "z", "time": "1", "price": "99", "size": "1", "side": "Sell"}
            monkeypatch.setattr(x, "_backfill", lambda: [backfilled])
            run = asyncio.create_task(x.run())
            await asyncio.sleep(5)
            x.stop.set()
            await asyncio.wait_for(run, 5)

    asyncio.run(scenario())
    assert sessions == [c.TOPICS, c.TOPICS]
    today = datetime.now(UTC).date()
    trades = quality.load("trades", today, tmp_path)
    assert sorted(trades["id"]) == ["a", "b", "c", "z"]
    assert trades.filter(pl.col("backfilled"))["id"].to_list() == ["z"]
    gaps = quality.load("gaps", today, tmp_path)
    assert gaps.height == 2 and (gaps["end"] >= gaps["start"]).all()
    assert quality.load("book", today, tmp_path).height >= 3
    assert json.loads((tmp_path / "status.json").read_text())["duplicates"] >= 1


def _day(root, day, missing):
    start = int(datetime(day.year, day.month, day.day, tzinfo=UTC).timestamp() * 1000)
    t = [start + s * 1000 for s in range(missing, 86_400)]
    base = pl.DataFrame({"available_at": t, "event_time": t})
    one = pl.lit([1.0], pl.List(pl.Float64))
    for stream, cols in (("book", {n: one for n in ("bid_px", "bid_sz", "ask_px", "ask_sz")}),
                         ("ticker", {n: pl.lit(1.0) for n in list(quality.STREAMS["ticker"])[2:]})):
        folder = root / stream / f"date={day}"
        folder.mkdir(parents=True)
        df = base.with_columns(**cols)
        df.head(40_000).write_parquet(folder / "1.parquet")
        df.slice(40_000).write_parquet(folder / "2.parquet")


@pytest.mark.parametrize("missing,ok", [(400, True), (500, False)])
def test_quality_threshold_and_compaction(tmp_path, missing, ok):
    day = date(2027, 1, 3)
    _day(tmp_path, day, missing)
    r = quality.daily(day, tmp_path)
    assert r["pass"] is ok and r["completeness"] == pytest.approx(1 - missing / 86_400, abs=1e-5)
    assert [f.name for f in (tmp_path / "book" / f"date={day}").iterdir()] == ["day.parquet"]
    assert quality.daily(day, tmp_path)["completeness"] == r["completeness"]


def test_gate1_needs_seven_consecutive_good_days(tmp_path):
    (tmp_path / "quality").mkdir()

    def put(offset, ok=True):
        d = date(2027, 1, 1) + timedelta(days=offset)
        body = {"day": str(d), "pass": ok, "completeness": 1.0}
        (tmp_path / "quality" / f"{d}.json").write_text(json.dumps(body))

    for i in range(6):
        put(i)
    assert not quality.gate1(tmp_path)["pass"]
    put(7)
    assert not quality.gate1(tmp_path)["pass"]  # falta o dia 6
    put(6)
    assert quality.gate1(tmp_path)["pass"]


def test_yesterday_is_reported_after_a_restart_and_failures_do_not_stop_collection(tmp_path, monkeypatch):
    x, day = c.Collector(tmp_path), date(2027, 1, 3)
    assert not x._needs_report(day)
    _day(tmp_path, day, 0)
    assert x._needs_report(day)
    x._report(day)
    assert not x._needs_report(day)
    sent = []
    monkeypatch.setattr(c, "alert", sent.append)
    monkeypatch.setattr(quality, "daily", lambda *_: 1 / 0)
    x._report(day)
    assert "falhou" in sent[0]
