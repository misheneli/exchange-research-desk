# Exchange Research Desk

A research tool for comparing how Bybit and OKX publish market data for BTC perpetuals. It keeps three kinds of evidence distinct: exchange documentation, observed feed behavior, and AI-drafted integration requirements.

## Run the demo

```sh
python3 desk.py --offline
python3 -m unittest -v
```

See [the offline report](example-report.md) for the comparison and its citations.

## Collect live evidence

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python desk.py --seconds 10
```

The collector stores changed documentation in SQLite and samples the public order book and trade feeds in parallel. The report records errors and distinguishes insufficient data from a successful sample. For OKX, a broken sequence link invalidates the probe's state until a snapshot arrives. This is a diagnostic probe: it does not rebuild market depth or submit orders.

## Draft an AI integration brief

With `OPENAI_API_KEY` set in the environment, run:

```sh
python brief.py > integration-brief.md
```

Only excerpts from public documentation are provided to the model. The script drops items without an exact matching source quote. Review whether the cited quote actually supports each proposed requirement before using the brief.

## Review documentation changes

Run the offline example:

```sh
python3 changes.py --demo
```

See [the example change report](example-changes.md) for a synthetic change to
a recovery instruction. The example uses its own in-memory store.

After collecting two distinct versions with `desk.py`, use
`python changes.py --venue okx` to compare the latest pair. The report shows
the old and new text, version hashes, and suggested checks for sequence
continuity, snapshot recovery, and subscriptions. The suggestions come from
keyword rules, so an engineer reviews their applicability.
