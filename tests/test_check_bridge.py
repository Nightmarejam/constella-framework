"""Tests for scripts/check_bridge.py.

Run with either:
    python -m unittest discover -s tests -v
    python -m pytest tests
"""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))

import check_bridge as cb  # noqa: E402

SAMPLE = """\
# Sample

**`alpha-word` (CONFIRMED, 3-seed).** -> `ucf.md`.

- *claim:* alpha claim.
- *receipt:* `cargo run --release -- alpha --seeds 3`; logs in
  `~/Projects/elsewhere/LOGS.md`.

**`beta-word` (CONFIRMED).** -> `Ucf.md`

- *claim:* beta claim, run in `pen` mode.

**`gamma-word` (CONFIRMED).**

- *claim:* gamma claim, covered by `tests/test_gamma.py`.

### Word-status ledger (sample)

| word / finding | tier | receipt |
|---|---|---|
| alpha-word (does a thing) | **confirmed** | A1; `ucf.md` |
| beta-word | **confirmed** | B2; missing_doc.md |
| gamma-word | **candidate** | G1 |
| a finding with no block | **asserted** | SYNTHESIS.md; `sim::tests::test_finding` |
| bare finding | **asserted** | see above |
"""

FILES = {
    "README.md",
    "docs/governance/mapping.md",
    "docs/governance/ucf.md",
    "tests/test_gamma.py",
    "docs/a/dup.md",
    "docs/b/dup.md",
}


def alife_word(word, tier, boundary=None):
    entry = {"word": word, "tier": tier, "boundary": None}
    if boundary:
        entry["boundary"] = {"tier": boundary}
    return entry


# An ALife list and name table that agree with SAMPLE's ledger, word for word.
SAMPLE_WORDS = [
    alife_word("alpha", "confirmed"),
    alife_word("beta", "confirmed"),
    alife_word("gamma", "candidate"),
    alife_word("finding", "asserted"),
    alife_word("bare", "asserted"),
]
SAMPLE_TABLE = {
    "alpha-word": ("alpha",),
    "beta-word": ("beta",),
    "gamma-word": ("gamma",),
    "a finding with no block": ("finding",),
    "bare finding": ("bare",),
}


def sample_alife(words=None, matches_commit=True):
    return {
        "file": "data/alife_words.json",
        "commit": "c0ffee",
        "sha256": "abc123",
        "matches_commit": matches_commit,
        "words": SAMPLE_WORDS if words is None else words,
    }


def ledger(*rows):
    """Minimal check results: (word, tier cell) pairs."""
    return [{"word": word, "tier": tier, "line": 10 + i} for i, (word, tier) in enumerate(rows)]


def by_word(results):
    return {result["word"]: result for result in results}


class FindersTest(unittest.TestCase):
    def test_commands_need_a_launcher(self):
        text = "run `cargo run -- pen`, or `./run.sh`, or `$ python x.py`; mode `pen`; file `ucf.md`; `cargo`"
        self.assertEqual(cb.find_commands(text), ["cargo run -- pen", "./run.sh", "$ python x.py"])

    def test_prose_is_never_a_command(self):
        self.assertEqual(cb.find_commands("python run of the cargo experiment (Rust, 10-seed)"), [])

    def test_paths_backticked_and_bare(self):
        text = "`ucf.md`; core_framework.md \"x\"; `~/Projects/alife/LOG.md`; ucf.md again; v1.2; e.g. this"
        self.assertEqual(
            cb.find_paths(text), ["ucf.md", "core_framework.md", "~/Projects/alife/LOG.md"]
        )

    def test_tests_are_test_files_or_test_paths(self):
        text = "`tests/test_a.py`, `src/floor_test.rs`, `sim::tests::test_floor`, `ucf.md`, `a::b`"
        self.assertEqual(
            cb.find_tests(text), ["tests/test_a.py", "src/floor_test.rs", "sim::tests::test_floor"]
        )


class ResolvePathTest(unittest.TestCase):
    def test_repo_root_relative(self):
        result = cb.resolve_path("docs/governance/ucf.md", FILES, "docs/governance")
        self.assertTrue(result["exists"])
        self.assertEqual(result["found_at"], ["docs/governance/ucf.md"])
        self.assertNotIn("note", result)

    def test_doc_folder_relative(self):
        result = cb.resolve_path("ucf.md", FILES, "docs/governance")
        self.assertEqual(result["found_at"], ["docs/governance/ucf.md"])
        self.assertNotIn("note", result)

    def test_matched_by_name(self):
        result = cb.resolve_path("ucf.md", FILES, "")
        self.assertTrue(result["exists"])
        self.assertEqual(result["note"], "matched by name")

    def test_ambiguous_name(self):
        result = cb.resolve_path("dup.md", FILES, "")
        self.assertEqual(result["found_at"], ["docs/a/dup.md", "docs/b/dup.md"])
        self.assertEqual(result["note"], "matched by name, ambiguous")

    def test_case_must_match(self):
        self.assertFalse(cb.resolve_path("Ucf.md", FILES, "docs/governance")["exists"])

    def test_outside_the_repo(self):
        for path in ("~/Projects/alife/README.md", "/etc/README.md", "../README.md"):
            result = cb.resolve_path(path, FILES, "")
            self.assertFalse(result["exists"], path)
            self.assertEqual(result["note"], "points outside this repo")


class CheckLinesTest(unittest.TestCase):
    def setUp(self):
        self.results = cb.check_lines(SAMPLE.splitlines(), FILES, "docs/governance")
        self.by_word = by_word(self.results)

    def test_one_result_per_ledger_row(self):
        self.assertEqual(
            [r["word"] for r in self.results],
            ["alpha-word", "beta-word", "gamma-word", "a finding with no block", "bare finding"],
        )
        self.assertEqual(self.by_word["alpha-word"]["line"], 21)
        self.assertEqual(self.by_word["alpha-word"]["detail_line"], 3)
        self.assertIsNone(self.by_word["bare finding"]["detail_line"])

    def test_command_in_block_counts(self):
        alpha = self.by_word["alpha-word"]
        self.assertTrue(alpha["ok"])
        self.assertEqual(alpha["commands"], ["cargo run --release -- alpha --seeds 3"])
        self.assertEqual(
            [(p["path"], p["exists"]) for p in alpha["paths"]],
            [("ucf.md", True), ("~/Projects/elsewhere/LOGS.md", False)],
        )

    def test_mode_name_is_not_a_command(self):
        beta = self.by_word["beta-word"]
        self.assertFalse(beta["ok"])
        self.assertEqual(beta["commands"], [])
        self.assertEqual(
            [(p["path"], p["exists"]) for p in beta["paths"]],
            [("missing_doc.md", False), ("Ucf.md", False)],
        )

    def test_test_file_counts(self):
        gamma = self.by_word["gamma-word"]
        self.assertTrue(gamma["ok"])
        self.assertEqual(gamma["tests"], ["tests/test_gamma.py"])
        self.assertTrue(gamma["paths"][0]["exists"])
        self.assertEqual(gamma["tier_base"], "candidate")

    def test_row_without_block_uses_its_receipt_cell(self):
        finding = self.by_word["a finding with no block"]
        self.assertTrue(finding["ok"])
        self.assertEqual(finding["tests"], ["sim::tests::test_finding"])
        self.assertFalse(finding["paths"][0]["exists"])

    def test_row_naming_nothing(self):
        bare = self.by_word["bare finding"]
        self.assertFalse(bare["ok"])
        self.assertEqual(bare["paths"], [])

    def test_render_lists_every_word_and_counts(self):
        text = cb.render(self.results, "docs/governance/mapping.md")
        self.assertIn("[ok  ] alpha-word", text)
        self.assertIn("[NONE] beta-word", text)
        self.assertIn("path missing_doc.md: MISSING (not in this repo)", text)
        self.assertIn("path ucf.md: exists at docs/governance/ucf.md", text)
        self.assertIn("5 words: 3 name a command or test, 2 name none.", text)
        self.assertIn("6 file paths named: 4 not found in this repo.", text)


class MainTest(unittest.TestCase):
    """main() against a throwaway repo, so the result does not depend on the real doc."""

    def run_main(self, doc_text, argv, words=None, matches_commit=True):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            doc = repo / "docs" / "governance" / "mapping.md"
            doc.parent.mkdir(parents=True)
            doc.write_text(doc_text, encoding="utf-8")
            (doc.parent / "ucf.md").write_text("x", encoding="utf-8")
            (repo / "tests").mkdir()
            (repo / "tests" / "test_gamma.py").write_text("", encoding="utf-8")
            (repo / ".git").mkdir()
            (repo / ".git" / "missing_doc.md").write_text("", encoding="utf-8")

            buffer = io.BytesIO()
            fake_stdout = io.TextIOWrapper(buffer, encoding="utf-8")
            real_check = cb.check
            with mock.patch.object(
                cb, "check", lambda: real_check(repo, "docs/governance/mapping.md")
            ), mock.patch.object(
                cb, "load_alife_words", lambda: sample_alife(words, matches_commit)
            ), mock.patch.object(
                cb, "NAME_TABLE", SAMPLE_TABLE
            ), contextlib.redirect_stdout(fake_stdout):
                code = cb.main(argv)
                fake_stdout.flush()
            return code, buffer.getvalue().decode("utf-8")

    def test_exit_1_when_a_word_names_nothing(self):
        code, out = self.run_main(SAMPLE, [])
        self.assertEqual(code, 1)
        self.assertIn("[NONE] beta-word", out)
        # .git is not part of the repo's files
        self.assertIn("path missing_doc.md: MISSING", out)

    def test_report_only_exits_0_with_the_same_report(self):
        code, out = self.run_main(SAMPLE, ["--report-only"])
        self.assertEqual(code, 0)
        self.assertIn("[NONE] beta-word", out)

    def run_passing(self, **kwargs):
        """The doc without its two failing rows, and an ALife list without those two words."""
        words = [w for w in SAMPLE_WORDS if w["word"] not in ("beta", "bare")]
        table = {k: v for k, v in SAMPLE_TABLE.items() if k not in ("beta-word", "bare finding")}
        with mock.patch.dict(SAMPLE_TABLE, table, clear=True):
            return self.run_main(self.passing_doc(), [], words=words, **kwargs)

    def test_exit_0_when_every_word_names_something(self):
        code, out = self.run_passing()
        self.assertEqual(code, 0)
        self.assertIn("3 words: 3 name a command or test, 0 name none.", out)
        self.assertIn("0 drift items", out)

    def test_json_output(self):
        import json

        code, out = self.run_main(SAMPLE, ["--json"])
        self.assertEqual(code, 1)
        data = json.loads(out)
        self.assertEqual(len(data["words"]), 5)
        self.assertEqual(data["words"][0]["word"], "alpha-word")
        self.assertEqual(data["drift"], [])
        self.assertEqual(data["alife_words"]["commit"], "c0ffee")
        self.assertNotIn("words", data["alife_words"])

    def passing_doc(self):
        return "\n".join(
            line for line in SAMPLE.splitlines()
            if not line.startswith(("| beta-word", "| bare finding"))
        )

    def test_exit_1_on_drift_even_when_every_word_names_something(self):
        # beta and bare are still in ALife's list, but their ledger rows are gone
        code, out = self.run_main(self.passing_doc(), [])
        self.assertEqual(code, 1)
        self.assertIn("3 words: 3 name a command or test, 0 name none.", out)
        self.assertIn("ALife words the ledger does not have: 2", out)
        self.assertIn("[DRIFT] beta  (ALife tier: confirmed)", out)
        self.assertIn("[DRIFT] bare finding  (paired with bare)", out)
        self.assertIn("Name table rows that match no ledger word: 2", out)

    def test_report_prints_the_alife_commit(self):
        code, out = self.run_main(SAMPLE, ["--report-only"])
        self.assertEqual(code, 0)
        self.assertIn("copied from the alife repo at commit c0ffee", out)
        self.assertIn("alife: alpha (confirmed)", out)
        self.assertIn("0 drift items between the ledger and ALife's word list (5 ALife words).", out)

    def test_exit_1_when_the_copy_is_not_the_recorded_one(self):
        code, out = self.run_passing(matches_commit=False)
        self.assertEqual(code, 1)
        self.assertIn("COPY CHANGED", out)


class LedgerTierTest(unittest.TestCase):
    def test_tiers_in_alife_spelling(self):
        self.assertEqual(cb.ledger_tier("confirmed"), "confirmed")
        self.assertEqual(cb.ledger_tier("confirmed boundary"), "confirmed-boundary")
        self.assertEqual(cb.ledger_tier("confirmed negatives"), "confirmed-negative")
        self.assertEqual(cb.ledger_tier("REFUTED"), "refuted")

    def test_other_notes_are_not_tiers(self):
        self.assertEqual(cb.ledger_tier("confirmed (bounded)"), "confirmed")
        self.assertEqual(cb.ledger_tier("confirmed refinement"), "confirmed")
        self.assertEqual(cb.ledger_tier("asserted (was confirmed until 2026-12-31)"), "asserted")
        self.assertEqual(cb.ledger_tier("refuted (general); bounded to differential stress"), "refuted")

    def test_unknown_tier(self):
        self.assertIsNone(cb.ledger_tier("maybe"))


class CompareWordsTest(unittest.TestCase):
    def kinds(self, drift):
        return [(item["kind"], item.get("ledger_word"), item.get("alife_word")) for item in drift]

    def test_no_drift_when_both_sides_agree(self):
        results = ledger(("One (note)", "confirmed"), ("two", "candidate"))
        words = [alife_word("one", "confirmed"), alife_word("two", "candidate")]
        table = {"One (note)": ("one",), "two": ("two",)}
        self.assertEqual(cb.compare_words(results, words, table), [])

    def test_ledger_word_alife_does_not_list(self):
        results = ledger(("one", "confirmed"), ("extra", "confirmed"))
        drift = cb.compare_words(results, [alife_word("one", "confirmed")], {"one": ("one",)})
        self.assertEqual(self.kinds(drift), [("ledger_only", "extra", None)])
        self.assertEqual(drift[0]["line"], 11)

    def test_same_spelling_is_not_matched_without_a_table_row(self):
        # never by guessing: identical names still need a row in the table
        drift = cb.compare_words(ledger(("one", "confirmed")), [alife_word("one", "confirmed")], {})
        self.assertEqual(
            self.kinds(drift), [("ledger_only", "one", None), ("alife_only", None, "one")]
        )

    def test_table_points_at_a_word_alife_dropped(self):
        drift = cb.compare_words(ledger(("one", "confirmed")), [], {"one": ("uno",)})
        self.assertEqual(self.kinds(drift), [("ledger_only", "one", "uno")])
        self.assertIn("uno", drift[0]["detail"])

    def test_alife_word_the_ledger_does_not_have(self):
        words = [alife_word("one", "confirmed"), alife_word("new", "candidate")]
        drift = cb.compare_words(ledger(("one", "confirmed")), words, {"one": ("one",)})
        self.assertEqual(self.kinds(drift), [("alife_only", None, "new")])
        self.assertEqual(drift[0]["alife_tier"], "candidate")

    def test_tier_differs(self):
        results = ledger(("one", "confirmed (thin)"), ("two", "maybe"))
        words = [alife_word("one", "candidate"), alife_word("two", "asserted")]
        drift = cb.compare_words(results, words, {"one": ("one",), "two": ("two",)})
        self.assertEqual(
            self.kinds(drift), [("tier_differs", "one", "one"), ("tier_differs", "two", "two")]
        )
        self.assertEqual(drift[0]["ledger_tier"], "confirmed (thin)")
        self.assertEqual(drift[0]["alife_tier"], "candidate")

    def test_boundary_is_its_own_entry(self):
        words = [alife_word("floor", "confirmed", boundary="confirmed-boundary")]
        results = ledger(("floor", "confirmed"), ("floor is bounded", "confirmed boundary"))
        table = {"floor": ("floor",), "floor is bounded": ("floor/boundary",)}
        self.assertEqual(cb.compare_words(results, words, table), [])
        drift = cb.compare_words(results[:1], words, {"floor": ("floor",)})
        self.assertEqual(self.kinds(drift), [("alife_only", None, "floor/boundary")])

    def test_one_row_can_stand_for_two_alife_words(self):
        words = [alife_word("a", "confirmed-negative"), alife_word("b", "confirmed")]
        drift = cb.compare_words(ledger(("a; b", "confirmed negatives")), words, {"a; b": ("a", "b")})
        self.assertEqual(self.kinds(drift), [("tier_differs", "a; b", "b")])

    def test_table_row_for_a_ledger_word_that_is_gone(self):
        drift = cb.compare_words([], [alife_word("one", "confirmed")], {"old name": ("one",)})
        self.assertEqual(
            self.kinds(drift), [("table_stale", "old name", "one"), ("alife_only", None, "one")]
        )

    def test_render_lists_each_drifting_word(self):
        results = ledger(("one", "confirmed"), ("extra", "asserted"))
        words = [alife_word("one", "candidate"), alife_word("new", "refuted")]
        drift = cb.compare_words(results, words, {"one": ("one",)})
        text = "\n".join(cb.render_drift(drift, sample_alife(words)))
        self.assertIn("Ledger words ALife does not list: 1", text)
        self.assertIn("[DRIFT] extra  (line 11, tier: asserted)", text)
        self.assertIn("ALife words the ledger does not have: 1", text)
        self.assertIn("[DRIFT] new  (ALife tier: refuted)", text)
        self.assertIn("Words whose tier differs: 1", text)
        self.assertIn("[DRIFT] one  (line 10, tier: confirmed) vs one (ALife tier: candidate)", text)


class AlifeWordsFileTest(unittest.TestCase):
    """The committed copy of ALife's list, and the table that reads it."""

    def test_copy_is_the_one_recorded_for_the_commit(self):
        alife = cb.load_alife_words()
        self.assertTrue(alife["matches_commit"], "update ALIFE_WORDS_COMMIT and ALIFE_WORDS_SHA256")
        self.assertRegex(alife["commit"], r"^[0-9a-f]{40}$")
        self.assertEqual(alife["file"], "data/alife_words.json")

    def test_words_are_unique_and_carry_a_tier(self):
        words = cb.load_alife_words()["words"]
        names = [word["word"] for word in words]
        self.assertEqual(len(names), len(set(names)))
        for word in words:
            self.assertTrue(word["tier"])

    def test_wrong_schema_version_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "words.json").write_text('{"schema_version": 2, "words": []}', encoding="utf-8")
            with self.assertRaises(ValueError):
                cb.load_alife_words(Path(tmp), "words.json")

    def test_crlf_checkout_hashes_the_same(self):
        raw = (REPO / cb.ALIFE_WORDS_FILE).read_bytes().replace(b"\r\n", b"\n")
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "words.json").write_bytes(raw.replace(b"\n", b"\r\n"))
            self.assertTrue(cb.load_alife_words(Path(tmp), "words.json")["matches_commit"])

    def test_no_alife_entry_is_paired_twice(self):
        targets = [target for row in cb.NAME_TABLE.values() for target in row]
        self.assertEqual(len(targets), len(set(targets)))


class RealDocTest(unittest.TestCase):
    """The real mapping doc must stay parseable; its pass/fail state is CI's to report."""

    def test_real_doc_parses(self):
        results = cb.check()
        self.assertGreater(len(results), 10)
        for result in results:
            self.assertIsInstance(result["ok"], bool)
            self.assertTrue(result["word"])


if __name__ == "__main__":
    unittest.main()
