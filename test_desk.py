import sqlite3
import unittest

from brief import validated_items
from desk import FeedCheck, save_document


def book(action, previous, current):
    return {"arg": {"channel": "books"}, "action": action,
            "data": [{"seqId": current, "prevSeqId": previous}]}


class DeskTests(unittest.TestCase):
    def test_okx_tracks_linked_reset_and_flags_gap(self):
        check = FeedCheck("okx")
        for event in [book("snapshot", -1, 10), book("update", 10, 4),
                      book("update", 4, 4), book("update", 6, 8),
                      book("update", 8, 9), book("snapshot", -1, 20)]:
            check.observe(event)
        self.assertEqual(check.counts["gaps"], 1)
        self.assertEqual(check.counts["updates_without_snapshot"], 1)
        self.assertTrue(check.synced)

    def test_bybit_jumps_do_not_imply_gaps(self):
        check = FeedCheck("bybit")
        for kind, sequence in [("snapshot", 1), ("delta", 195)]:
            check.observe({"topic": "orderbook.50.BTCUSDT", "type": kind, "data": {"u": sequence}})
        self.assertEqual(check.counts["gaps"], 0)
        self.assertEqual(check.counts["updates"], 1)

    def test_document_version_and_reversion(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE versions(id INTEGER PRIMARY KEY, venue, collected_at, digest, body)")
        for body, result in [("a", "new version"), ("a", "unchanged"),
                             ("b", "new version"), ("a", "new version")]:
            self.assertEqual(save_document(db, "okx", body), result)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM versions").fetchone()[0], 3)

    def test_rejects_unsourced_ai_quote(self):
        chunks = {"okx-1": {"url": "https://example.com", "text": "Sequence numbers may reset."}}
        items = [{"source_id": "okx-1", "quote": quote, "requirement": "Handle maintenance"}
                 for quote in ("Sequence numbers may reset.", "Made up evidence")]
        self.assertEqual(len(list(validated_items(items, chunks))), 1)
