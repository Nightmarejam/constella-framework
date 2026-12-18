"""Tests for scripts/build_training_dataset.py.

Run with either:
    python -m unittest discover -s tests -v
    python -m pytest tests
"""
import json
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))

import build_training_dataset as btd  # noqa: E402

SAMPLE = """\
# Sample

**`alpha-word` (CONFIRMED, 3-seed) wraps
onto a second line.** -> `ucf.md`.

- *claim:* the first line of a claim that carries a hyphen-
  ated word and then
  a third line.
- *holds when:* it holds.
- *fails when (boundary):* it fails.
- *governance note:* not part of the schema fields.

> a quote that is not a bullet

**`beta-word` (CONFIRMED).**

- *claim:* beta claim.

### Word-status ledger (sample)

| word / finding | tier | receipt |
|---|---|---|
| alpha-word (does a thing) | **confirmed** (thin) | A1; `ucf.md` |
| alpha-word-extended | **candidate** | A2 |
| "42% something" | **REFUTED** | see above |

Trailing prose | with a pipe is not a row.
"""

TIERS_SAMPLE = """\
# Doc

## Tiers (earned / asserted / beyond)

- **Receipt-backed:** first rule (`alpha-word`), wrapped
  onto a second line.
- **Asserted values:** second rule.

## Next section

- **Not a tier:** ignored.
"""


class ParserTests(unittest.TestCase):
    def test_ledger_rows_are_copied_verbatim_with_line_numbers(self):
        rows = btd.parse_ledger(SAMPLE.splitlines())
        self.assertEqual(
            rows,
            [
                {"text": "alpha-word (does a thing)", "tier": "confirmed (thin)",
                 "receipt": "A1; `ucf.md`", "line": 23},
                {"text": "alpha-word-extended", "tier": "candidate", "receipt": "A2", "line": 24},
                {"text": '"42% something"', "tier": "REFUTED", "receipt": "see above", "line": 25},
            ],
        )

    def test_ledger_missing_heading_is_an_error(self):
        with self.assertRaises(ValueError):
            btd.parse_ledger(["# nothing here"])

    def test_word_blocks_capture_schema_fields(self):
        blocks = btd.parse_word_blocks(SAMPLE.splitlines())
        self.assertEqual(sorted(blocks), ["alpha-word", "beta-word"])
        alpha = blocks["alpha-word"]
        self.assertEqual(alpha["line"], 3)
        self.assertEqual(
            btd.field(alpha, "claim"),
            "the first line of a claim that carries a hyphen-ated word and then a third line.",
        )
        self.assertEqual(btd.field(alpha, "holds when"), "it holds.")
        self.assertEqual(btd.field(alpha, "fails when"), "it fails.")
        self.assertIsNone(btd.field(blocks["beta-word"], "fails when"))

    def test_tier_base_is_the_leading_ledger_word_only(self):
        self.assertEqual(btd.tier_base("confirmed (thin: 6 of 8 seeds)"), "confirmed")
        self.assertEqual(btd.tier_base("REFUTED"), "refuted")
        self.assertEqual(btd.tier_base("refuted (general); bounded"), "refuted")
        self.assertIsNone(btd.tier_base("Receipt-backed"))

    def test_tier_section_bullets(self):
        bullets = btd.parse_tier_section(TIERS_SAMPLE.splitlines())
        self.assertEqual(
            bullets,
            [
                {"label": "Receipt-backed",
                 "body": "first rule (`alpha-word`), wrapped onto a second line.", "line": 5},
                {"label": "Asserted values", "body": "second rule.", "line": 7},
            ],
        )

    def test_transcripts_are_refused_as_sources(self):
        for path in (
            "docs/conversations/constella_conversations.md",
            "docs/constella/_inbox/constella_raw.md",
            "docs/discussions/qna.md",
        ):
            with self.assertRaises(ValueError):
                btd.read_lines(path)


class DatasetTests(unittest.TestCase):
    """The committed dataset against the docs it was built from."""

    @classmethod
    def setUpClass(cls):
        cls.records = btd.build_records()
        cls.sources = {path: btd.read_lines(path) for path in btd.SOURCES}

    def test_committed_file_matches_a_fresh_build(self):
        self.assertTrue(btd.OUTPUT.exists(), "run python scripts/build_training_dataset.py")
        self.assertEqual(
            btd.OUTPUT.read_text(encoding="utf-8"),
            btd.render(self.records),
            "dataset is stale: run python scripts/build_training_dataset.py",
        )

    def test_committed_file_is_valid_jsonl_with_one_shape(self):
        lines = btd.OUTPUT.read_text(encoding="utf-8").splitlines()
        keys = set(self.records[0])
        for line in lines:
            self.assertEqual(set(json.loads(line)), keys)
        self.assertEqual(len(lines), len(self.records))

    def test_one_word_record_per_ledger_row(self):
        lines = self.sources[btd.LEDGER_FILE]
        start = next(i for i, line in enumerate(lines) if line.startswith(btd.LEDGER_HEADING))
        table = []
        for line in lines[start + 1:]:
            if line.startswith("|"):
                table.append(line)
            elif table:
                break
        words = [r for r in self.records if r["kind"] == "word"]
        self.assertEqual(len(words), len(table) - 2)  # minus header and separator
        self.assertGreaterEqual(len(words), 18)

    def test_tier_and_receipt_are_verbatim_from_the_cited_line(self):
        for record in self.records:
            line = self.sources[record["source_file"]][record["source_line"] - 1]
            if record["kind"] == "word":
                cells = btd.split_row(line)
                self.assertEqual(record["text"], cells[0])
                self.assertEqual(record["tier"], cells[1].replace("**", ""))
                self.assertEqual(record["receipt"], cells[2])
                self.assertIn(record["tier_base"], btd.TIER_BASES)
                self.assertTrue(record["tier"].lower().startswith(record["tier_base"]))
            else:
                self.assertTrue(line.startswith(f"- **{record['tier']}:**"), line)
                self.assertIsNone(record["receipt"])

    def test_schema_fields_point_at_the_word_block(self):
        detailed = [r for r in self.records if r["detail_line"]]
        self.assertGreaterEqual(len(detailed), 6)
        for record in detailed:
            heading = self.sources[record["source_file"]][record["detail_line"] - 1]
            self.assertTrue(heading.startswith(f"**`{record['word']}`"), heading)
            self.assertTrue(record["claim"])
            self.assertTrue(record["holds_when"])

    def test_ids_are_unique(self):
        ids = [r["id"] for r in self.records]
        self.assertEqual(len(ids), len(set(ids)))

    def test_no_receipt_command_is_invented(self):
        # This repo records receipts as references; the runnable commands live in alife.
        self.assertTrue(all(r["receipt_command"] is None for r in self.records))

    def test_no_record_comes_from_a_transcript(self):
        for record in self.records:
            self.assertIn(record["source_file"], btd.SOURCES)
            self.assertFalse(record["source_file"].startswith(btd.FORBIDDEN_PREFIXES))
        for path in btd.SOURCES:
            self.assertFalse(path.startswith(btd.FORBIDDEN_PREFIXES))


if __name__ == "__main__":
    unittest.main()
