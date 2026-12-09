import sqlite3
import unittest

from changes import changes, demo, report


class ChangeTests(unittest.TestCase):
    def test_classifier_uses_removed_and_added_text(self):
        result = list(changes("intro\nCheck prevSeqId.\nend",
                              "intro\nRequest a fresh snapshot.\nend"))
        self.assertEqual(len(result), 1)
        removed, added, impacted = result[0]
        self.assertEqual(removed, ["Check prevSeqId."])
        self.assertEqual(added, ["Request a fresh snapshot."])
        self.assertEqual([item[0] for item in impacted], ["Sequence continuity", "Snapshot recovery"])

    def test_unchanged_text_produces_no_hunks(self):
        self.assertEqual(list(changes("same", "same")), [])

    def test_report_distinguishes_demo_from_missing_history(self):
        with sqlite3.connect(":memory:") as db:
            demo(db)
            result = report(db, ["okx", "bybit"], synthetic=True)
        self.assertIn("Synthetic example", result)
        self.assertIn("wait for the next snapshot", result)
        self.assertIn("resubscribe", result)
        self.assertIn("Two distinct saved versions are required", result)
