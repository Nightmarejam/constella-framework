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

    def run_main(self, doc_text, argv):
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

    def test_exit_0_when_every_word_names_something(self):
        passing = "\n".join(
            line for line in SAMPLE.splitlines()
            if not line.startswith(("| beta-word", "| bare finding"))
        )
        code, out = self.run_main(passing, [])
        self.assertEqual(code, 0)
        self.assertIn("3 words: 3 name a command or test, 0 name none.", out)

    def test_json_output(self):
        import json

        code, out = self.run_main(SAMPLE, ["--json"])
        self.assertEqual(code, 1)
        data = json.loads(out)
        self.assertEqual(len(data), 5)
        self.assertEqual(data[0]["word"], "alpha-word")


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
