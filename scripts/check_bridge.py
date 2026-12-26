#!/usr/bin/env python3
"""Check the evidence bridge: does every word name something a reader can run?

README.md says each confirmed word comes "with its boundary conditions and a runnable
command". This script reads the word-status ledger of
docs/governance/alife_evidence_mapping.md (parsed by scripts/build_training_dataset.py,
so both tools agree on what a word is) and reports, for each word:

  * whether the mapping names a command or a test for it, and
  * whether each file path it names exists in this repo.

A word's evidence is its ledger row plus its word-schema block (the bold heading and
the bullets under it) when it has one. Nothing else is read: not the sections a receipt
cell points at ("B2", "§above"), and not the alife repo.

The script reports; it never judges a receipt and never guesses a command. A command
is an inline code span that opens with a known launcher (`cargo run ...`,
`python x.py`, `./run.sh`). A test is a named test file (`tests/...`, `test_x.py`,
`x_test.rs`) or a `module::test_name` path. A mode name such as `pen` is neither.

Usage:
    python scripts/check_bridge.py                 # report; exit 1 if any word names neither
    python scripts/check_bridge.py --report-only   # same report, always exit 0
    python scripts/check_bridge.py --json          # machine-readable report
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_training_dataset as btd  # noqa: E402

REPO = btd.REPO
MAPPING_FILE = btd.LEDGER_FILE

# First token of an inline code span that makes it a command line.
LAUNCHERS = frozenset(
    {
        "cargo", "python", "python3", "py", "pytest", "bash", "sh", "make", "just",
        "npm", "npx", "node", "go", "docker", "uv", "pipx", "tox", "nox",
    }
)

PATH_EXTENSIONS = (
    "md", "rs", "py", "toml", "json", "jsonl", "yml", "yaml", "sh", "txt", "csv", "ipynb", "lock",
)

CODE_SPAN = re.compile(r"`([^`]+)`")
PATH_TOKEN = re.compile(
    r"(?<![\w./~-])(?P<path>~?[\w./-]*\w\.(?:" + "|".join(PATH_EXTENSIONS) + r"))(?![\w-])"
)
TEST_FILE = re.compile(r"(^|/)(test_[\w.-]+\.\w+|[\w.-]+_test\.\w+|[\w.-]+\.test\.\w+)$")
TEST_PATH = re.compile(r"\w+(::\w+)*::test\w*$")

SKIP_DIRS = frozenset({".git", "node_modules", "__pycache__", ".venv", "venv"})


def repo_files(repo: Path) -> set[str]:
    """Every file under repo as a posix path relative to it, in the case it has on disk.

    Paths are matched against this listing (not Path.exists) so the answer is the same
    on a case-insensitive checkout as in CI.
    """
    found: set[str] = set()
    for root, dirs, files in os.walk(repo):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        rel_root = Path(root).relative_to(repo).as_posix()
        for name in files:
            found.add(name if rel_root == "." else f"{rel_root}/{name}")
    return found


def find_commands(text: str) -> list[str]:
    """Inline code spans that are command lines."""
    commands = []
    for span in CODE_SPAN.findall(text):
        tokens = span.strip().lstrip("$ ").split()
        if not tokens:
            continue
        first = tokens[0]
        if first in LAUNCHERS and len(tokens) > 1:
            commands.append(span.strip())
        elif first.startswith("./") and len(first) > 2:
            commands.append(span.strip())
    return commands


def find_paths(text: str) -> list[str]:
    """File paths named in the text, in order, without repeats."""
    paths: list[str] = []
    for match in PATH_TOKEN.finditer(text):
        path = match.group("path")
        if path not in paths:
            paths.append(path)
    return paths


def find_tests(text: str) -> list[str]:
    """Named test files and `module::test_name` code spans."""
    tests = [path for path in find_paths(text) if is_test_file(path)]
    for span in CODE_SPAN.findall(text):
        span = span.strip()
        if TEST_PATH.match(span) and span not in tests:
            tests.append(span)
    return tests


def is_test_file(path: str) -> bool:
    return bool(TEST_FILE.search(path)) or "tests" in path.split("/")[:-1]


def resolve_path(path: str, files: set[str], doc_dir: str) -> dict:
    """Say whether a named path exists in the repo, and where.

    Tried in order: relative to the repo root, relative to the mapping doc's folder,
    then by file name anywhere in the repo (the doc often writes `ucf.md` for
    docs/governance/ucf.md). A path that starts with `~` or `/` points outside the repo.
    """
    result = {"path": path, "exists": False, "found_at": []}
    if path.startswith(("~", "/")) or ".." in path.split("/"):
        result["note"] = "points outside this repo"
        return result
    clean = path[2:] if path.startswith("./") else path
    for candidate in (clean, f"{doc_dir}/{clean}" if doc_dir else clean):
        if candidate in files:
            result["exists"] = True
            result["found_at"] = [candidate]
            return result
    matches = sorted(f for f in files if f == clean or f.endswith("/" + clean))
    if matches:
        result["exists"] = True
        result["found_at"] = matches
        result["note"] = "matched by name" if len(matches) == 1 else "matched by name, ambiguous"
    return result


def match_word(row_text: str, blocks: dict[str, dict]) -> str | None:
    """The word-schema block a ledger row belongs to (same rule as the dataset builder)."""
    return next(
        (name for name in sorted(blocks, key=len, reverse=True)
         if re.match(re.escape(name) + r"(?![a-z0-9-])", row_text)),
        None,
    )


def check_lines(lines: list[str], files: set[str], doc_dir: str = "") -> list[dict]:
    """One result per ledger row of the mapping doc."""
    blocks = btd.parse_word_blocks(lines)
    results = []
    for row in btd.parse_ledger(lines):
        word = match_word(row["text"], blocks)
        block = blocks.get(word) if word else None
        parts = [row["text"], row["tier"], row["receipt"]]
        if block:
            parts.append(block["heading"])
            parts.extend(block["fields"].values())
        evidence = "\n".join(parts)
        commands = find_commands(evidence)
        tests = find_tests(evidence)
        results.append(
            {
                "word": word or row["text"],
                "tier": row["tier"],
                "tier_base": btd.tier_base(row["tier"]),
                "receipt": row["receipt"],
                "line": row["line"],
                "detail_line": block["line"] if block else None,
                "commands": commands,
                "tests": tests,
                "paths": [resolve_path(path, files, doc_dir) for path in find_paths(evidence)],
                "ok": bool(commands or tests),
            }
        )
    return results


def check(repo: Path = REPO, rel_path: str = MAPPING_FILE) -> list[dict]:
    lines = (repo / rel_path).read_text(encoding="utf-8").splitlines()
    doc_dir = Path(rel_path).parent.as_posix()
    return check_lines(lines, repo_files(repo), "" if doc_dir == "." else doc_dir)


def render(results: list[dict], rel_path: str = MAPPING_FILE) -> str:
    out = [f"Evidence bridge check: {rel_path}", ""]
    for result in results:
        mark = "ok  " if result["ok"] else "NONE"
        out.append(f"[{mark}] {result['word']}  (line {result['line']}, tier: {result['tier']})")
        if result["commands"]:
            out.append("       command: " + "; ".join(result["commands"]))
        if result["tests"]:
            out.append("       test: " + "; ".join(result["tests"]))
        if not result["ok"]:
            out.append("       no command or test named")
        if not result["paths"]:
            out.append("       no file path named")
        for path in result["paths"]:
            if path["exists"]:
                where = ", ".join(path["found_at"])
                note = f" ({path['note']})" if path.get("note") else ""
                out.append(f"       path {path['path']}: exists at {where}{note}")
            else:
                note = path.get("note", "not in this repo")
                out.append(f"       path {path['path']}: MISSING ({note})")
    failing = [r for r in results if not r["ok"]]
    paths = [p for r in results for p in r["paths"]]
    missing = [p for p in paths if not p["exists"]]
    out.append("")
    out.append(
        f"{len(results)} words: {len(results) - len(failing)} name a command or test, "
        f"{len(failing)} name none."
    )
    out.append(f"{len(paths)} file paths named: {len(missing)} not found in this repo.")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", action="store_true", help="print the results as JSON")
    parser.add_argument(
        "--report-only", action="store_true", help="print the report but always exit 0"
    )
    args = parser.parse_args(argv)

    results = check()
    if args.json:
        text = json.dumps(results, ensure_ascii=False, indent=2) + "\n"
    else:
        text = render(results)
    # The doc uses arrows and section signs; a legacy console must not crash the report.
    sys.stdout.buffer.write(text.encode("utf-8"))
    sys.stdout.flush()
    if args.report_only:
        return 0
    return 1 if any(not result["ok"] for result in results) else 0


if __name__ == "__main__":
    sys.exit(main())
