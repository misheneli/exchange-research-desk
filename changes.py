"""Review changes between the two latest saved exchange documentation versions."""
import argparse
from contextlib import closing
from difflib import SequenceMatcher
from pathlib import Path
import re
import sqlite3

from desk import SOURCES, save_document

RULES = (
    (re.compile(r"prevSeqId|seqId|sequence|update ID", re.I), "Sequence continuity",
     "Replay a sequence jump, a linked reset, and a duplicate update against the feed checker."),
    (re.compile(r"snapshot|resubscribe|recover", re.I), "Snapshot recovery",
     "Replay a gap followed by deltas and a fresh snapshot. Confirm the probe only marks the feed synchronized after the snapshot."),
    (re.compile(r"subscri|websocket|channel|topic", re.I), "Feed subscription",
     "Verify the configured endpoint and subscription payload against the revised documentation."),
)


def changes(before, after):
    old, new = before.splitlines(), after.splitlines()
    matcher = SequenceMatcher(None, old, new)
    for tag, i, j, k, l in matcher.get_opcodes():
        if tag == "equal":
            continue
        removed, added = old[i:j], new[k:l]
        changed_text = "\n".join(removed + added)
        impacted = [(name, task) for pattern, name, task in RULES if pattern.search(changed_text)]
        yield removed, added, impacted


def demo(db):
    db.execute("""CREATE TABLE versions (
        id INTEGER PRIMARY KEY, venue TEXT NOT NULL, collected_at TEXT NOT NULL,
        digest TEXT NOT NULL, body TEXT NOT NULL)""")
    save_document(db, "okx", "Order book recovery\nAfter a gap, wait for the next snapshot.")
    save_document(db, "okx", "Order book recovery\nAfter a gap, resubscribe to obtain a fresh snapshot.")


def report(db, venues, synthetic=False):
    lines = ["# Exchange documentation changes", ""]
    if synthetic:
        lines.extend(["**Synthetic example.** The excerpts below are illustrative and do not describe an actual OKX documentation change.", ""])
    lines.extend(["Suggested checks use keyword matching. Verify their relevance before changing code.", ""])
    for venue in venues:
        lines.extend([f"## {venue.upper()}", ""])
        if not synthetic:
            lines.extend([f"[Official documentation]({SOURCES[venue]})", ""])
        rows = db.execute(
            "SELECT id, collected_at, digest, body FROM versions WHERE venue = ? ORDER BY id DESC LIMIT 2",
            (venue,),
        ).fetchall()
        if len(rows) < 2:
            lines.extend(["Two distinct saved versions are required.", ""])
            continue
        new, old = rows
        lines.extend([f"Comparing version {old[0]} ({old[1]}, `{old[2][:12]}`) → {new[0]} ({new[1]}, `{new[2][:12]}`).", ""])
        if old[2] == new[2]:
            lines.extend(["The saved versions contain the same text.", ""])
            continue
        for index, (removed, added, impacted) in enumerate(changes(old[3], new[3]), 1):
            lines.extend([f"### Change {index}", "", "**Before**", ""])
            lines.extend(["    " + line for line in removed] or ["    (no lines)"])
            lines.extend(["", "**After**", ""])
            lines.extend(["    " + line for line in added] or ["    (no lines)"])
            lines.append("")
            lines.extend([f"- **{name}** — {task}" for name, task in impacted]
                         or ["- No matching check. Review manually."])
            lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="research.sqlite", type=Path)
    parser.add_argument("--venue", choices=SOURCES)
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    path = ":memory:" if args.demo else args.db.resolve().as_uri() + "?mode=ro"
    venues = [args.venue] if args.venue else (["okx"] if args.demo else SOURCES)
    try:
        with closing(sqlite3.connect(path, uri=not args.demo)) as db:
            if args.demo:
                demo(db)
            print(report(db, venues, args.demo))
    except sqlite3.Error as error:
        parser.exit(1, f"Could not read the documentation store: {error}. Run desk.py first.\n")


if __name__ == "__main__":
    main()
