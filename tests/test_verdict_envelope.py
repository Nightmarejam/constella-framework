"""Tests for tools/verdict_envelope.py (stdlib unittest; also runs under pytest).

    python -m unittest discover -s tests -v
"""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("verdict_envelope", ROOT / "tools" / "verdict_envelope.py")
ve = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ve)

LEDGER = """\
Some prose with a | pipe that is not a table.

| word / finding | tier | receipt |
|---|---|---|
| alpha | **confirmed** | B2; `ucf.md` |
| beta | **confirmed (bounded)** | exp3 V2 |
| gamma | **asserted** (spine supported) | SYNTHESIS.md |
| delta | **candidate** | B1 (14-seed monotonic) |
| epsilon | speculative | |
| zeta | **REFUTED** | see correction above |
| eta | **confirmed** | |
| theta | refuted | - |
| iota | **stable** | somewhere |

| other | status |
|---|---|
| not a record | confirmed |
"""


class Mapping(unittest.TestCase):
    """The mapping in docs/reference/verdict_envelope.md, one test per line of it."""

    def test_confirmed_with_receipt_is_resistance_0(self):
        e = ve.envelope_of("**confirmed**", "B2; `ucf.md`")
        self.assertEqual((e["provenance"], e["resistance"], e["verdict"], e["applied"]),
                         ("confirmed", 0, "CONCLUSION", "run"))
        self.assertTrue(e["receipt"])
        self.assertEqual(e["problems"], [])

    def test_asserted_needs_evidence(self):
        e = ve.envelope_of("asserted", "SYNTHESIS.md")
        self.assertEqual((e["provenance"], e["resistance"], e["verdict"]), ("asserted", 2, "NEEDS-EVIDENCE"))
        self.assertEqual(e["problems"], [])

    def test_asserted_does_not_need_a_receipt(self):
        self.assertEqual(ve.envelope_of("asserted", None)["problems"], [])

    def test_speculative_is_a_statement_never_applied(self):
        e = ve.envelope_of("speculative", None)
        self.assertEqual((e["provenance"], e["verdict"], e["applied"]), ("speculative", "STATEMENT", "never"))
        self.assertEqual(e["resistance"], 1)
        self.assertEqual(e["problems"], [])

    def test_refuted_with_receipt_is_rejected(self):
        e = ve.envelope_of("**REFUTED**", "see correction above")
        self.assertEqual((e["provenance"], e["resistance"], e["verdict"], e["applied"]),
                         ("refuted", 4, "REJECT", "never"))
        self.assertEqual(e["problems"], [])

    def test_one_run_candidate_is_resistance_2(self):
        e = ve.envelope_of("**candidate**", "B1 (14-seed monotonic)")
        self.assertEqual((e["provenance"], e["stage"], e["resistance"], e["verdict"]),
                         ("asserted", "candidate", 2, "NEEDS-EVIDENCE"))
        self.assertEqual(e["problems"], [])

    def test_confirmed_without_receipt_is_gated_as_asserted_and_flagged(self):
        for empty in (None, "", "  ", "-", "—", "TBD", "n/a"):
            e = ve.envelope_of("confirmed", empty)
            self.assertEqual((e["provenance"], e["resistance"], e["verdict"]), ("confirmed", 2, "NEEDS-EVIDENCE"), empty)
            self.assertEqual(len(e["problems"]), 1, empty)

    def test_refuted_without_receipt_is_still_rejected_and_flagged(self):
        e = ve.envelope_of("refuted", None)
        self.assertEqual((e["resistance"], e["verdict"], e["applied"]), (3, "REJECT", "never"))
        self.assertEqual(len(e["problems"]), 1)

    def test_unknown_label_is_a_problem_with_no_axes(self):
        e = ve.envelope_of("**stable**", "somewhere")
        self.assertEqual((e["provenance"], e["resistance"], e["verdict"], e["applied"]), (None, None, None, None))
        self.assertEqual(len(e["problems"]), 1)

    def test_qualifier_is_kept_and_does_not_change_the_axes(self):
        plain = ve.envelope_of("confirmed", "r")
        for label, qualifier in (("**confirmed (bounded)**", "(bounded)"), ("**confirmed boundary**", "boundary"),
                                 ("**refuted (general); bounded to differential stress**",
                                  "(general); bounded to differential stress")):
            e = ve.envelope_of(label, "r")
            self.assertEqual(e["qualifier"], qualifier)
            if e["provenance"] == "confirmed":
                self.assertEqual((e["resistance"], e["verdict"]), (plain["resistance"], plain["verdict"]))

    def test_a_word_that_only_starts_like_a_tier_is_unknown(self):
        self.assertIsNone(ve.envelope_of("confirmedish", "r")["provenance"])


class AgainstTheSharedSchema(unittest.TestCase):
    """The envelope must stay inside the vendored attestation schema; it adds no vocabulary of its own."""

    def test_every_tier_has_a_rule_and_nothing_else_does(self):
        self.assertEqual(set(ve._RULES), set(ve.SCHEMA.TIERS))
        self.assertTrue(set(ve.STAGES.values()) <= set(ve.SCHEMA.TIERS))
        self.assertFalse(set(ve.STAGES) & set(ve.SCHEMA.TIERS))

    def test_clean_resistance_is_inside_the_shared_range(self):
        allowed = {e["tier"]: e["resistance"] for e in ve.SCHEMA.ENVELOPE}
        kinds = {e["tier"]: e["kind"] for e in ve.SCHEMA.ENVELOPE}
        for tier in ve.SCHEMA.TIERS:
            e = ve.envelope_of(tier, "a receipt")
            self.assertEqual(e["problems"], [], tier)
            self.assertIn(e["resistance"], allowed[tier], tier)
            self.assertEqual(ve._RULES[tier][0], kinds[tier], tier)
            self.assertIn(e["verdict"], ve.SCHEMA.VERDICTS, tier)

    def test_json_schema_enums_match_the_shared_schema(self):
        js = json.loads((ROOT / "schemas" / "verdict_envelope.schema.json").read_text(encoding="utf-8"))
        props = js["$defs"]["envelope"]["properties"]
        self.assertEqual(props["provenance"]["enum"], list(ve.SCHEMA.TIERS) + [None])
        self.assertEqual(props["verdict"]["enum"], list(ve.SCHEMA.VERDICTS) + [None])
        self.assertEqual(props["resistance"]["enum"], sorted(ve.SCHEMA.LEVELS) + [None])
        self.assertEqual(props["stage"]["enum"], list(ve.STAGES) + [None])
        self.assertEqual(set(props["applied"]["enum"]), set(ve.SCHEMA.ACT.values()) | {None})


class Parsing(unittest.TestCase):
    def test_only_tables_with_a_tier_column_are_records(self):
        rows = ve.parse_records(LEDGER)
        self.assertEqual([r["name"] for r in rows],
                         ["alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta", "iota"])
        self.assertEqual(rows[0]["line"], 5)

    def test_table_without_receipt_column_reads_as_no_receipt(self):
        rows = ve.report("| Doc | Tier | Note |\n|---|---|---|\n| a.md | **speculative** | a note |\n"
                         "| b.md | **confirmed** | a note |\n")
        self.assertEqual([(r["provenance"], r["receipt"], bool(r["problems"])) for r in rows],
                         [("speculative", False, False), ("confirmed", False, True)])

    def test_escaped_pipe_stays_inside_its_cell(self):
        rows = ve.parse_records("| word | tier | receipt |\n|---|---|---|\n| a \\| b | asserted | r |\n")
        self.assertEqual((rows[0]["name"], rows[0]["tier"]), ("a \\| b", "asserted"))

    def test_report_matches_the_json_schema_shape(self):
        js = json.loads((ROOT / "schemas" / "verdict_envelope.schema.json").read_text(encoding="utf-8"))
        spec = js["$defs"]["envelope"]
        for row in ve.report(LEDGER):
            self.assertEqual(set(row), set(spec["required"]))
            self.assertEqual(set(row), set(spec["properties"]))
            for key in ("provenance", "stage", "resistance", "verdict", "applied"):
                self.assertIn(row[key], spec["properties"][key]["enum"], key)

    def test_report_on_the_sample(self):
        got = {r["name"]: (r["provenance"], r["resistance"], bool(r["problems"])) for r in ve.report(LEDGER)}
        self.assertEqual(got, {
            "alpha": ("confirmed", 0, False), "beta": ("confirmed", 0, False), "gamma": ("asserted", 2, False),
            "delta": ("asserted", 2, False), "epsilon": ("speculative", 1, False), "zeta": ("refuted", 4, False),
            "eta": ("confirmed", 2, True), "theta": ("refuted", 3, True), "iota": (None, None, True),
        })


class Cli(unittest.TestCase):
    def _run(self, text, *flags):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "ledger.md"
            p.write_text(text, encoding="utf-8")
            before = p.read_bytes()
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = ve.main([str(p), *flags])
            self.assertEqual(p.read_bytes(), before, "the validator must never write to its source")
        return code, buf.getvalue()

    def test_exit_1_when_a_record_has_a_problem(self):
        code, out = self._run(LEDGER)
        self.assertEqual(code, 1)
        self.assertIn("9 records, 3 with problems", out)

    def test_exit_0_when_clean_and_json_parses(self):
        code, out = self._run("| word | tier | receipt |\n|---|---|---|\n| a | confirmed | r |\n", "--json")
        self.assertEqual(code, 0)
        doc = json.loads(out)
        self.assertEqual((doc["schema"], doc["source"], len(doc["records"])), ("verdict_envelope", "ledger.md", 1))

    def test_exit_2_when_there_are_no_records(self):
        self.assertEqual(self._run("no tables here\n")[0], 2)


class TheRealLedger(unittest.TestCase):
    """Constella's own word-status ledger, read as it stands. This pins behaviour, not content: it checks that
    every record maps, and names no word, so editing the ledger honestly never needs a test change."""

    def test_every_ledger_record_maps_cleanly(self):
        rows = ve.report(ve.DEFAULT_SOURCE.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(rows), 1)
        self.assertEqual([(r["line"], r["name"], r["problems"]) for r in rows if r["problems"]], [])
        for r in rows:
            self.assertIn(r["provenance"], ve.SCHEMA.TIERS)
            if r["provenance"] == "confirmed":
                self.assertEqual(r["resistance"], 0)
            if r["stage"] == "candidate":
                self.assertEqual(r["resistance"], 2)


if __name__ == "__main__":
    unittest.main()
