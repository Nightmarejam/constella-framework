# Training data

`constella_words.jsonl` is the first cut of the dataset in
[adaptive_loop.md](../../docs/governance/adaptive_loop.md) step 5: the constitution's words and rules, each
with its tier and receipt. It is generated. Do not edit it by hand; change the source doc and rebuild.

```sh
python scripts/build_training_dataset.py           # rebuild
python scripts/build_training_dataset.py --check   # exit 1 if the committed file is stale
python -m unittest discover -s tests -v            # the tests
```

## What is in it

One JSON object per line, in the word schema (word / claim / tier / holds-when / fails-when / receipt).

| kind | one record per | source |
|---|---|---|
| `word` | row of the word-status ledger | `docs/governance/alife_evidence_mapping.md` |
| `rule` | labelled bullet of a `## Tiers` section | `docs/governance/harm_and_repair.md`, `docs/governance/observability_layer.md` |

## Fields

| field | meaning |
|---|---|
| `id` | `word:<slug>` or `rule:<doc>:<label>`; unique |
| `kind` | `word` or `rule` |
| `word` | the backticked word name, when the ledger row has a word-schema block; otherwise `null` |
| `text` | the ledger's "word / finding" cell, or the rule's text |
| `tier` | the tier as the source writes it (bold markers removed, nothing else) |
| `tier_base` | the leading word of a ledger tier: `confirmed`, `asserted`, `candidate` or `refuted`; `null` for rules |
| `receipt` | the ledger's receipt cell, verbatim; `null` for rules, whose receipts are cited inside `text` |
| `receipt_command` | always `null` for now, see below |
| `claim`, `holds_when`, `fails_when` | from the word-schema block, when one exists; otherwise `null` |
| `source_file`, `source_line` | where the tier and receipt were read (1-indexed line) |
| `detail_line` | the line of the word-schema block, when one exists |

## What it does not do

- **It does not set tiers or receipts.** Both are copied from the cited line, and the test checks every
  record against that line. A rule's `tier` is the doc's own label (for example `Receipt-backed`); it is
  not mapped onto the ledger's tiers.
- **It has no receipt commands.** This repo records receipts as references (`B2 (Exp 9 in Rust)`); the
  runnable commands and logs live in the alife repo's `CONSTELLA_TO_EXPERIMENTS.md`. `receipt_command`
  stays `null` until they are synced here, rather than being guessed.
- **It does not read the chat transcripts.** `docs/conversations/`, `docs/constella/_inbox/` and
  `docs/discussions/` are refused as sources in the script and checked in the test.
- **It has no Civic Tome entries yet.** None exist in the new entry format (`EXPERIMENTS.md` C11).
- **It skips prose without a labelled tier.** The "Boundaries" sections of `temporal_floor.md` and
  `governance_cadence.md` mix tiers inside one sentence, so turning them into records would mean
  assigning tiers.
