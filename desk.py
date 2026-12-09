"""Research and validate public BTC perpetual market-data feeds."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import sqlite3
import time
from urllib.request import Request, urlopen

BYBIT = "https://bybit-exchange.github.io/docs/v5/websocket/public/orderbook"
OKX = "https://www.okx.com/docs-v5/en/"
SOURCES = {"bybit": BYBIT, "okx": OKX}
CONFIG = {
    "bybit": ("wss://stream.bybit.com/v5/public/linear",
              ["orderbook.50.BTCUSDT", "publicTrade.BTCUSDT"]),
    "okx": ("wss://ws.okx.com:8443/ws/v5/public",
            [{"channel": c, "instId": "BTC-USDT-SWAP"} for c in ("books", "trades")]),
}


class DocText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.parts.append(" ".join(data.split()))


def fetch_document(url):
    request = Request(url, headers={"User-Agent": "ExchangeResearchDesk/0.1"})
    with urlopen(request, timeout=15) as response:
        parser = DocText()
        parser.feed(response.read().decode("utf-8", errors="replace"))
    return "\n".join(parser.parts)


def save_document(db, venue, body):
    digest = sha256(body.encode()).hexdigest()
    previous = db.execute(
        "SELECT digest FROM versions WHERE venue = ? ORDER BY id DESC LIMIT 1", (venue,)
    ).fetchone()
    if previous and previous[0] == digest:
        return "unchanged"
    db.execute(
        "INSERT INTO versions(venue, collected_at, digest, body) VALUES (?, ?, ?, ?)",
        (venue, datetime.now(timezone.utc).isoformat(), digest, body),
    )
    return "new version"


def update_docs(path):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS versions (
            id INTEGER PRIMARY KEY, venue TEXT NOT NULL, collected_at TEXT NOT NULL,
            digest TEXT NOT NULL, body TEXT NOT NULL)""")
        results = {}
        for venue, url in SOURCES.items():
            try:
                results[venue] = save_document(db, venue, fetch_document(url))
            except OSError as error:
                results[venue] = f"fetch failed: {error}"
        return results


class FeedCheck:
    def __init__(self, venue):
        self.venue = venue
        self.last = None
        self.synced = False
        self.counts = dict(snapshots=0, updates=0, trade_rows=0, gaps=0,
                           updates_without_snapshot=0, malformed=0)

    def observe(self, message):
        try:
            self._observe(message)
        except (KeyError, IndexError, TypeError, ValueError):
            self.counts["malformed"] += 1

    def _observe(self, message):
        if self.venue == "okx":
            channel = message.get("arg", {}).get("channel")
            if channel == "trades":
                self.counts["trade_rows"] += len(message.get("data", []))
                return
            if channel != "books" or "action" not in message:
                return
            row = message["data"][0]
            current = int(row["seqId"])
            previous = int(row["prevSeqId"])
            snapshot = message["action"] == "snapshot"
        else:
            topic = message.get("topic", "")
            if topic.startswith("publicTrade."):
                self.counts["trade_rows"] += len(message["data"])
                return
            if not topic.startswith("orderbook."):
                return
            snapshot = message["type"] == "snapshot"
            current = int(message["data"]["u"])
            previous = None

        if snapshot:
            self.counts["snapshots"] += 1
            self.synced = True
        else:
            self.counts["updates"] += 1
            if not self.synced:
                self.counts["updates_without_snapshot"] += 1
            elif self.venue == "okx" and previous != self.last:
                self.counts["gaps"] += 1
                self.synced = False
        self.last = current


def sample(venue, seconds):
    from websockets.sync.client import connect

    check = FeedCheck(venue)
    endpoint, args = CONFIG[venue]
    try:
        with connect(endpoint, open_timeout=10, close_timeout=2) as socket:
            socket.send(json.dumps({"op": "subscribe", "args": args}))
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                try:
                    raw = socket.recv(timeout=end - time.monotonic())
                except TimeoutError:
                    break
                msg = json.loads(raw)
                if msg.get("event") == "error" or msg.get("success") is False:
                    raise RuntimeError(msg.get("msg") or msg.get("ret_msg") or "subscription rejected")
                check.observe(msg)
    except Exception as error:
        return {"status": "incomplete", "error": str(error), **check.counts}
    complete = check.counts["snapshots"] > 0 and check.counts["trade_rows"] > 0
    return {"status": "sampled" if complete else "insufficient data", **check.counts}


def write_report(path, docs, samples):
    table = [
        "# Exchange Research Desk — BTC perpetuals",
        "",
        "| Venue | Subscription | Recovery rule | Source |",
        "|---|---|---|---|",
        f"| Bybit | orderbook.50.BTCUSDT + publicTrade.BTCUSDT | Replace local state on a new snapshot. This probe does not infer a gap from jumps in update IDs. | [Order book docs]({BYBIT}) |",
        f"| OKX | books + trades for BTC-USDT-SWAP | Check prevSeqId against the previous seqId. On mismatch, invalidate local state and obtain a fresh snapshot. A linked sequence reset is valid. | [API guide]({OKX}) |",
        "",
        "## Documentation collection",
        *[f"- {venue}: {result}" for venue, result in docs.items()],
        "",
        "## Feed observations",
        "",
        "A short sample can detect specific failures. It does not establish completeness or measure exchange latency.",
        "",
        "```json",
        json.dumps(samples, indent=2),
        "```",
    ]
    Path(path).write_text("\n".join(table) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="research.sqlite")
    parser.add_argument("--report", default="report.md")
    parser.add_argument("--seconds", type=int, default=10)
    parser.add_argument("--offline", action="store_true", help="Generate the reference comparison without network calls")
    args = parser.parse_args()
    if not 1 <= args.seconds <= 20:
        parser.error("--seconds must be between 1 and 20")
    docs = dict.fromkeys(SOURCES, "not fetched (offline)")
    samples = dict.fromkeys(SOURCES, "not sampled (offline)")
    if not args.offline:
        docs = update_docs(args.db)
        try:
            import websockets.sync.client
        except ImportError:
            samples = dict.fromkeys(SOURCES, "not sampled: install requirements.txt")
        else:
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = pool.map(lambda venue: sample(venue, args.seconds), SOURCES)
                samples = dict(zip(SOURCES, results))
    write_report(args.report, docs, samples)
    print(f"Wrote {args.report}")


if __name__ == "__main__":
    main()
