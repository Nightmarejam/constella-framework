#!/usr/bin/env python3
"""Check the evidence bridge: does every word name something a reader can run?

README.md says each confirmed word comes "with its boundary conditions and a runnable
command". This script reads the word-status ledger of
docs/governance/alife_evidence_mapping.md (parsed by scripts/build_training_dataset.py,
so both tools agree on what a word is) and reports, for each word:

  * whether the mapping names a command or a test for it, and
  * whether each file path it names exists in this repo.

A word's evidence is its ledger row plus its word-schema block (the bold heading and
the bullets under it) when it has one. Nothing else is read from the mapping: not the
sections a receipt cell points at ("B2", "§above").

It also compares the ledger with ALife's own word list. data/alife_words.json is a copy
of words.json from the alife repo at the commit recorded in ALIFE_WORDS_COMMIT below;
the alife repo itself is never read. Drift is reported word by word:

  * a ledger word ALife does not list,
  * an ALife word the ledger does not have, and
  * a word both sides have, at different tiers.

The two sides do not spell names the same way, so words are paired only through
NAME_TABLE below. A ledger word with no table entry is reported as not listed by ALife,
even when an ALife word has a similar name; pairing them is a person's edit to the table.

The script reports; it never judges a receipt and never guesses a command. A command
is an inline code span that opens with a known launcher (`cargo run ...`,
`python x.py`, `./run.sh`). A test is a named test file (`tests/...`, `test_x.py`,
`x_test.rs`) or a `module::test_name` path. A mode name such as `pen` is neither.

Usage:
    python scripts/check_bridge.py                 # report; exit 1 if any word names neither,
                                                   # or the ledger and ALife's list differ
    python scripts/check_bridge.py --report-only   # same report, always exit 0
    python scripts/check_bridge.py --json          # machine-readable report
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_training_dataset as btd  # noqa: E402

REPO = btd.REPO
MAPPING_FILE = btd.LEDGER_FILE

# ALife's word list: a copy of words.json from the alife repo, and the commit it was
# copied at. To refresh: copy the new words.json over ALIFE_WORDS_FILE, then update the
# commit and the hash together (the hash is sha256 of the file with LF line endings, and
# is how the check notices a copy that was replaced without updating the commit).
ALIFE_WORDS_FILE = "data/alife_words.json"
ALIFE_WORDS_COMMIT = "862b1be0f9817e457f02a5b46bdfe98e79c63136"
ALIFE_WORDS_SHA256 = "b03f16c6902ef993b8972f2979091eb0a20199f310099ea8c1b9fde915497d09"
ALIFE_SCHEMA_VERSION = 1

# Ledger word (exactly as this check reports it) -> the ALife entries it stands for.
# An ALife entry is a `word` from words.json, or `word/boundary` for that word's
# boundary finding, which ALife files under the word and the ledger gives its own row.
# One ledger row can stand for two ALife words. Only pairs a person has checked belong
# here: a ledger word ALife has no entry for is left out, and is reported.
NAME_TABLE: dict[str, tuple[str, ...]] = {
    "civic-floor → resilience (directional/shifting pressure)": ("civic-floor",),
    "civic-floor is context-dependent (cyclical drain → overshoot)": ("civic-floor/boundary",),
    "anticipation (conditional on global/predictable pressure)": ("anticipation",),
    "metabolic-thrift (cheap regulation wins; torpor purged)": ("metabolic-thrift",),
    "targeted-floor": ("targeted-floor",),
    "unconditional-floor → stasis; no-floor → gamble": ("unconditional-floor", "no-floor"),
    "founding-diversity": ("founding-diversity",),
    "entrainment": ("entrainment",),
    "transmission-trades-diversity": ("transmission-trades-diversity",),
    "adaptation-speed-limit": ("adaptation-speed-limit",),
    "reintegration-over-exclusion": ("reintegration-over-exclusion",),
    "niche-maintains-diversity (uniform environment converges; niches with independent "
    "capacity keep diversity)": ("niche-maintains-diversity",),
    "predictability law (predictable→converge / unpredictable→diversify)": ("predictability-law",),
    "unpredictability's value is structure-dependent": (
        "unpredictability-is-structure-dependent",
    ),
    "regularity-buffers-uniform-stress": ("regularity-buffers-uniform-stress",),
    "metronome-vs-reprieve (predictable-relentless deadlier than random)": (
        "metronome-vs-reprieve",
    ),
    '"89.2% anticipatory shielding"': ("89-2-anticipatory-shielding",),
}

# Second word of a ledger tier that ALife writes as part of the tier name.
TIER_QUALIFIERS = {"boundary": "boundary", "negative": "negative", "negatives": "negative"}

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


def ledger_tier(tier: str) -> str | None:
    """A ledger tier cell in ALife's spelling: `confirmed negatives` -> `confirmed-negative`.

    Only the base tier and a `boundary` / `negative` qualifier carry over; the ledger's
    other notes ("(bounded)", "refinement", "(thin: 6 of 8 seeds)") are not tiers in
    ALife's list. None when the cell does not open with a known tier.
    """
    base = btd.tier_base(tier)
    if base is None:
        return None
    words = re.findall(r"[a-z]+", tier.lower())
    qualifier = TIER_QUALIFIERS.get(words[1]) if len(words) > 1 else None
    return f"{base}-{qualifier}" if qualifier else base


def load_alife_words(repo: Path = REPO, rel_path: str = ALIFE_WORDS_FILE) -> dict:
    """ALife's word list, with where it came from and whether the copy is the recorded one."""
    raw = (repo / rel_path).read_bytes().replace(b"\r\n", b"\n")
    doc = json.loads(raw.decode("utf-8"))
    if doc.get("schema_version") != ALIFE_SCHEMA_VERSION:
        raise ValueError(
            f"{rel_path}: schema_version {doc.get('schema_version')!r}, "
            f"this check reads version {ALIFE_SCHEMA_VERSION}"
        )
    return {
        "file": rel_path,
        "commit": ALIFE_WORDS_COMMIT,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "matches_commit": hashlib.sha256(raw).hexdigest() == ALIFE_WORDS_SHA256,
        "words": doc["words"],
    }


def alife_entries(words: list[dict]) -> dict[str, str]:
    """Every ALife entry a table row can name -> its tier: `word`, and `word/boundary`."""
    entries: dict[str, str] = {}
    for word in words:
        entries[word["word"]] = word["tier"]
        if word.get("boundary"):
            entries[word["word"] + "/boundary"] = word["boundary"]["tier"]
    return entries


def compare_words(
    results: list[dict], words: list[dict], table: dict[str, tuple[str, ...]] | None = None
) -> list[dict]:
    """Drift between the ledger and ALife's list, one item per word.

    Kinds: `ledger_only` (ALife does not list it), `alife_only` (the ledger has no row
    for it), `tier_differs`, and `table_stale` (a NAME_TABLE row names a ledger word
    that is no longer in the ledger; the table needs a person's edit).
    """
    table = NAME_TABLE if table is None else table
    entries = alife_entries(words)
    drift: list[dict] = []
    claimed: set[str] = set()
    for result in results:
        word = result["word"]
        tier = ledger_tier(result["tier"])
        targets = table.get(word)
        if targets is None:
            drift.append({
                "kind": "ledger_only", "ledger_word": word, "ledger_tier": result["tier"],
                "line": result["line"], "detail": "no entry in the name table",
            })
            continue
        for target in targets:
            if target not in entries:
                drift.append({
                    "kind": "ledger_only", "ledger_word": word, "ledger_tier": result["tier"],
                    "line": result["line"], "alife_word": target,
                    "detail": f"the name table pairs it with {target}, which ALife does not list",
                })
                continue
            claimed.add(target)
            if tier != entries[target]:
                drift.append({
                    "kind": "tier_differs", "ledger_word": word, "ledger_tier": result["tier"],
                    "line": result["line"], "alife_word": target, "alife_tier": entries[target],
                    "detail": f"ledger reads as {tier or 'no known tier'}, ALife says {entries[target]}",
                })
    ledger_words = {result["word"] for result in results}
    for word in table:
        if word not in ledger_words:
            drift.append({
                "kind": "table_stale", "ledger_word": word,
                "alife_word": ", ".join(table[word]),
                "detail": "the name table has this ledger word, the ledger does not",
            })
    for target, tier in entries.items():
        if target not in claimed:
            drift.append({
                "kind": "alife_only", "alife_word": target, "alife_tier": tier,
                "detail": "no ledger row is paired with it",
            })
    return drift


def alife_pairs(result: dict, entries: dict[str, str], table: dict[str, tuple[str, ...]]) -> str:
    """The `alife:` line of one ledger word in the text report."""
    targets = table.get(result["word"])
    if targets is None:
        return "not listed (no entry in the name table)"
    return "; ".join(
        f"{target} ({entries[target]})" if target in entries else f"{target} (not listed)"
        for target in targets
    )


DRIFT_HEADINGS = (
    ("ledger_only", "Ledger words ALife does not list"),
    ("alife_only", "ALife words the ledger does not have"),
    ("tier_differs", "Words whose tier differs"),
    ("table_stale", "Name table rows that match no ledger word"),
)


def render_drift(drift: list[dict], alife: dict) -> list[str]:
    out = [
        f"ALife word list: {alife['file']}",
        f"  copied from the alife repo at commit {alife['commit']}",
    ]
    if not alife["matches_commit"]:
        out.append(
            "  COPY CHANGED: the file is not the one recorded for that commit "
            f"(sha256 {alife['sha256']}); update ALIFE_WORDS_COMMIT and ALIFE_WORDS_SHA256"
        )
    for kind, heading in DRIFT_HEADINGS:
        items = [item for item in drift if item["kind"] == kind]
        out.append("")
        out.append(f"{heading}: {len(items)}")
        for item in items:
            if kind == "alife_only":
                out.append(f"  [DRIFT] {item['alife_word']}  (ALife tier: {item['alife_tier']})")
            elif kind == "tier_differs":
                out.append(
                    f"  [DRIFT] {item['ledger_word']}  (line {item['line']}, "
                    f"tier: {item['ledger_tier']}) vs {item['alife_word']} "
                    f"(ALife tier: {item['alife_tier']})"
                )
            elif kind == "table_stale":
                out.append(f"  [DRIFT] {item['ledger_word']}  (paired with {item['alife_word']})")
            else:
                out.append(
                    f"  [DRIFT] {item['ledger_word']}  (line {item['line']}, "
                    f"tier: {item['ledger_tier']}): {item['detail']}"
                )
    return out


def render(
    results: list[dict],
    rel_path: str = MAPPING_FILE,
    alife: dict | None = None,
    drift: list[dict] | None = None,
    table: dict[str, tuple[str, ...]] | None = None,
) -> str:
    table = NAME_TABLE if table is None else table
    entries = alife_entries(alife["words"]) if alife else {}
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
        if alife:
            out.append("       alife: " + alife_pairs(result, entries, table))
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
    if alife:
        out.append("")
        out.extend(render_drift(drift or [], alife))
        out.append("")
        out.append(
            f"{len(drift or [])} drift items between the ledger and ALife's word list "
            f"({len(alife['words'])} ALife words)."
        )
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", action="store_true", help="print the results as JSON")
    parser.add_argument(
        "--report-only", action="store_true", help="print the report but always exit 0"
    )
    args = parser.parse_args(argv)

    results = check()
    alife = load_alife_words()
    drift = compare_words(results, alife["words"])
    if args.json:
        report = {
            "mapping": MAPPING_FILE,
            "alife_words": {key: alife[key] for key in ("file", "commit", "sha256", "matches_commit")},
            "words": results,
            "drift": drift,
        }
        text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    else:
        text = render(results, alife=alife, drift=drift)
    # The doc uses arrows and section signs; a legacy console must not crash the report.
    sys.stdout.buffer.write(text.encode("utf-8"))
    sys.stdout.flush()
    if args.report_only:
        return 0
    failed = any(not result["ok"] for result in results) or drift or not alife["matches_commit"]
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
