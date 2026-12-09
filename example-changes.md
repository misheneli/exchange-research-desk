# Exchange documentation changes

**Synthetic example.** The excerpts below are illustrative and do not describe an actual OKX documentation change.

Suggested checks use keyword matching. Verify their relevance before changing code.

## OKX

Comparing version 1 (2026-12-09T21:23:02.103763+00:00, `84101b40872a`) → 2 (2026-12-09T21:23:02.103859+00:00, `a0ccd08f208f`).

### Change 1

**Before**

    After a gap, wait for the next snapshot.

**After**

    After a gap, resubscribe to obtain a fresh snapshot.

- **Snapshot recovery** — Replay a gap followed by deltas and a fresh snapshot. Confirm the probe only marks the feed synchronized after the snapshot.
- **Feed subscription** — Verify the configured endpoint and subscription payload against the revised documentation.

