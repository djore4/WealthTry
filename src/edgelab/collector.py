"""Recolha 24/7 dos streams públicos da Bybit para Parquet. Só leitura, sem chaves.

Cada registo leva `event_time` (relógio da Bybit) e `available_at` (quando chegou aqui).
O livro (50 níveis) é reconstruído em memória e gravado uma vez por segundo.
"""
import asyncio
import contextlib
import json
import logging
import os
import random
import signal
import time
import urllib.parse
import urllib.request
from collections import OrderedDict
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import polars as pl
import websockets

from . import config, quality

log = logging.getLogger("collector")
SYMBOL = "BTCUSDT"
WS_URL = os.environ.get("EDGELAB_WS_URL", "wss://stream.bybit.com/v5/public/linear")
REST_URL = os.environ.get("EDGELAB_REST_URL", "https://api.bybit.com")
TOPICS = [f"publicTrade.{SYMBOL}", f"orderbook.50.{SYMBOL}", f"allLiquidation.{SYMBOL}", f"tickers.{SYMBOL}"]
TICKER_FIELDS = {"markPrice": "mark", "indexPrice": "index", "lastPrice": "last", "openInterest": "open_interest",
                 "fundingRate": "funding_rate", "nextFundingTime": "next_funding_time"}
STALE_S, PING_S, FLUSH_S, ALERT_DOWN_S, MAX_CLOCK_MS = 10, 20, 60, 60, 1000
LEVELS = 50


def now_ms() -> int:
    return time.time_ns() // 1_000_000


def alert(text: str) -> None:
    """Regista sempre; envia para Telegram se TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID existirem."""
    log.warning(text)
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if token and chat:
        body = urllib.parse.urlencode({"chat_id": chat, "text": f"[BTC Edge Lab] {text}"}).encode()
        try:
            urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", body, timeout=10).close()
        except OSError as e:  # nunca escrever o URL: contém o token
            log.error("Telegram falhou: %s", type(e).__name__)


class Book:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.bids: dict[float, float] = {}
        self.asks: dict[float, float] = {}
        self.ts = self.received = 0

    def apply(self, msg: dict, received: int) -> None:
        if msg["type"] == "snapshot":
            self.reset()
        elif not self.ts:
            return  # delta antes do snapshot: não há livro para atualizar
        for side, levels in ((self.bids, msg["data"]["b"]), (self.asks, msg["data"]["a"])):
            for price, size in levels:
                if float(size) == 0:
                    side.pop(float(price), None)
                else:
                    side[float(price)] = float(size)
        self.ts, self.received = msg["ts"], received

    def crossed(self) -> bool:
        return bool(self.bids and self.asks) and max(self.bids) >= min(self.asks)

    def row(self) -> dict | None:
        if not (self.bids and self.asks):
            return None
        bids, asks = sorted(self.bids.items(), reverse=True)[:LEVELS], sorted(self.asks.items())[:LEVELS]
        return {"event_time": self.ts, "bid_px": [p for p, _ in bids], "bid_sz": [s for _, s in bids],
                "ask_px": [p for p, _ in asks], "ask_sz": [s for _, s in asks]}


class Collector:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or config.DATA / "live"
        self.buf: dict[str, list[dict]] = {s: [] for s in quality.STREAMS}
        self.book, self.ticker = Book(), {}
        self.seen: OrderedDict[str, None] = OrderedDict()
        self.last_msg = self.down_since = now_ms()
        self.connected = self.alerted = False
        self.duplicates = 0
        self.min_latency: int | None = None
        self.stop = asyncio.Event()

    def _trade(self, trade_id: str, row: dict) -> None:
        if trade_id in self.seen:
            self.duplicates += 1
            return
        self.seen[trade_id] = None
        if len(self.seen) > 300_000:
            self.seen.popitem(last=False)
        self.buf["trades"].append({"id": trade_id, **row})

    def handle(self, msg: dict, received: int) -> None:
        topic = msg.get("topic")
        if not topic:
            if msg.get("success") is False:
                raise ConnectionError(f"Subscrição recusada: {msg.get('ret_msg')}")
            return
        latency = received - msg["ts"]
        self.min_latency = latency if self.min_latency is None else min(self.min_latency, latency)
        self.last_msg = received
        data = msg["data"]
        if topic.startswith("publicTrade"):
            for t in data:
                self._trade(t["i"], {"event_time": t["T"], "available_at": received, "price": float(t["p"]),
                                     "size": float(t["v"]), "taker_side": t["S"], "backfilled": False})
        elif topic.startswith("orderbook"):
            self.book.apply(msg, received)
            if self.book.crossed():
                raise ConnectionError("Livro cruzado: é preciso um snapshot novo")
        elif topic.startswith("allLiquidation"):
            # Na Bybit, S = "Buy" significa que foi liquidada uma posição long.
            self.buf["liquidations"] += [
                {"event_time": x["T"], "available_at": received, "liquidated": "long" if x["S"] == "Buy" else "short",
                 "size": float(x["v"]), "bankruptcy_price": float(x["p"])} for x in data]
        elif topic.startswith("tickers"):
            if msg["type"] == "snapshot":
                self.ticker = {}
            self.ticker |= {TICKER_FIELDS[k]: float(v) for k, v in data.items() if k in TICKER_FIELDS and v != ""}
            self.ticker |= {"event_time": msg["ts"], "received": received}

    def sample(self) -> None:
        """Uma linha por segundo, e só com dados frescos: um livro parado não é gravado como se estivesse vivo."""
        now = now_ms()
        if self.connected and now - self.book.received < 3000 and (row := self.book.row()):
            self.buf["book"].append({"available_at": now, **row})
        complete = len(self.ticker) == len(TICKER_FIELDS) + 2
        if self.connected and complete and now - self.ticker["received"] < 3000:
            row = {k: v for k, v in self.ticker.items() if k != "received"}
            self.buf["ticker"].append({"available_at": now, **row})

    def flush(self) -> None:
        for stream, rows in self.buf.items():
            if not rows:
                continue
            df = pl.DataFrame(rows, schema=quality.STREAMS[stream])
            for (day,), part in df.with_columns(
                pl.from_epoch("available_at", time_unit="ms").dt.date().alias("_d")).group_by("_d"):
                folder = self.root / stream / f"date={day}"
                folder.mkdir(parents=True, exist_ok=True)
                target = folder / f"{time.time_ns()}.parquet"
                part.drop("_d").write_parquet(target.with_suffix(".tmp"), compression="zstd")
                target.with_suffix(".tmp").rename(target)
            self.buf[stream] = []
        status = {"updated_at": now_ms(), "last_message": self.last_msg, "connected": self.connected,
                  "duplicates": self.duplicates, "min_latency_ms": self.min_latency}
        self.root.mkdir(parents=True, exist_ok=True)
        tmp = self.root / "status.tmp"
        tmp.write_text(json.dumps(status))
        tmp.replace(self.root / "status.json")

    def _check_clock(self) -> None:
        if self.min_latency is not None and not -MAX_CLOCK_MS < self.min_latency < MAX_CLOCK_MS:
            alert(f"Relógio desacertado ou ligação lenta: atraso mínimo de {self.min_latency} ms.")
        self.min_latency = None

    def _backfill(self) -> list[dict]:
        url = f"{REST_URL}/v5/market/recent-trade?category=linear&symbol={SYMBOL}&limit=1000"
        with urllib.request.urlopen(url, timeout=10) as r:
            return json.load(r)["result"]["list"]

    async def backfill(self) -> None:
        """Recupera os últimos 1000 trades após uma falha. O resto vem do arquivo diário público."""
        try:
            rows = await asyncio.to_thread(self._backfill)
        except (OSError, ValueError, KeyError) as e:
            log.warning("Backfill indisponível: %s", e)
            return
        t = now_ms()
        for x in rows:
            self._trade(x["execId"], {"event_time": int(x["time"]), "available_at": t, "price": float(x["price"]),
                                      "size": float(x["size"]), "taker_side": x["side"], "backfilled": True})

    async def _session(self) -> None:
        async with websockets.connect(WS_URL, ping_interval=None, open_timeout=15, close_timeout=3) as ws:
            self.book.reset()
            self.ticker = {}
            await ws.send(json.dumps({"op": "subscribe", "args": TOPICS}))
            next_ping = time.monotonic() + PING_S
            first, deadline = True, time.monotonic() + STALE_S
            while not self.stop.is_set():
                wait = min(next_ping, deadline) - time.monotonic()
                try:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), max(wait, 0.001)))
                except TimeoutError:
                    if time.monotonic() >= deadline:
                        raise ConnectionError(f"Sem dados há {STALE_S} s") from None
                    await ws.send('{"op":"ping"}')
                    next_ping = time.monotonic() + PING_S
                    continue
                self.handle(msg, now_ms())
                if "topic" not in msg:
                    continue
                deadline = time.monotonic() + STALE_S
                if self.connected and self.book.ts and now_ms() - self.book.received > STALE_S * 1000:
                    raise ConnectionError("O livro parou, embora os outros streams continuem")
                if time.monotonic() >= next_ping:
                    await ws.send('{"op":"ping"}')
                    next_ping = time.monotonic() + PING_S
                if first:
                    first, self.connected = False, True
                    self._close_gap()
                    task = asyncio.create_task(self.backfill())
                    self._task = task  # manter referência

    def _close_gap(self) -> None:
        t = now_ms()
        self.buf["gaps"].append({"available_at": t, "start": self.down_since, "end": t})
        if self.alerted:
            alert(f"Recolha retomada após {(t - self.down_since) // 1000} s.")
        self.alerted = False

    async def _connect_forever(self) -> None:
        failures = 0
        while not self.stop.is_set():
            try:
                await self._session()
            except (OSError, TimeoutError, websockets.WebSocketException, ValueError, KeyError) as e:
                log.warning("Ligação perdida: %s: %s", type(e).__name__, e)
            if self.connected:
                failures, self.connected, self.down_since = 0, False, self.last_msg
            failures += 1
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self.stop.wait(), min(60, 2 ** min(failures - 1, 6)) * random.uniform(0.5, 1))

    async def _housekeeping(self) -> None:
        next_flush = time.monotonic() + FLUSH_S
        reported: date | None = None
        while not self.stop.is_set():
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self.stop.wait(), 1 - time.time() % 1)
            self.sample()
            if not self.connected and not self.alerted and now_ms() - self.down_since > ALERT_DOWN_S * 1000:
                self.alerted = True
                await asyncio.to_thread(alert, f"Sem dados da Bybit há mais de {ALERT_DOWN_S} s.")
            if time.monotonic() >= next_flush:
                next_flush = time.monotonic() + FLUSH_S
                self._check_clock()
                self.flush()
            now = datetime.now(UTC)
            yesterday = now.date() - timedelta(days=1)
            if now.minute >= 5 and yesterday != reported and self._needs_report(yesterday):
                reported = yesterday
                await asyncio.to_thread(self._report, yesterday)

    def _needs_report(self, day: date) -> bool:
        has_data = (self.root / "book" / f"date={day}").exists()
        return has_data and not (self.root / "quality" / f"{day}.json").exists()

    def _report(self, day: date) -> None:
        """Um relatório falhado avisa, mas nunca para a recolha."""
        try:
            report = quality.daily(day, self.root)
            if not report["pass"]:
                alert(f"Qualidade de {day}: completude de {report['completeness']:.2%}.")
        except Exception as e:
            log.exception("Relatório de qualidade falhou")
            alert(f"O relatório de qualidade de {day} falhou: {type(e).__name__}.")

    async def run(self) -> None:
        with contextlib.suppress(NotImplementedError):  # Windows sem Docker
            for sig in (signal.SIGINT, signal.SIGTERM):
                asyncio.get_running_loop().add_signal_handler(sig, self.stop.set)
        try:
            async with asyncio.TaskGroup() as tasks:
                tasks.create_task(self._housekeeping())
                connect = tasks.create_task(self._connect_forever())
                await self.stop.wait()
                connect.cancel()  # recv() pode estar à espera
        finally:
            self.flush()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    asyncio.run(Collector().run())
