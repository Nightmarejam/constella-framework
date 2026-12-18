#!/usr/bin/env python3
"""Build the Constella training dataset from the constitution and its receipts.

STATUS.md next action 1 / docs/governance/adaptive_loop.md step 5.

Output: data/training/constella_words.jsonl, one JSON object per line, one record per
word (a row of the word-status ledger) or rule (a labelled bullet of a "## Tiers"
section in a governance doc).

The script copies; it never judges. Tier and receipt are taken verbatim from the
source line (only markdown bold markers are stripped from the tier), and every record
carries the file and line it came from so it can be re-checked by eye. Nothing is read
outside SOURCES below: the raw chat transcripts are not an input.

Usage:
    python scripts/build_training_dataset.py           # rewrite the dataset
    python scripts/build_training_dataset.py --check   # exit 1 if the committed file is stale
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OUTPUT = REPO / "data" / "training" / "constella_words.jsonl"

# The word-status ledger: the one place a word, its tier and its receipt sit on one line.
LEDGER_FILE = "docs/governance/alife_evidence_mapping.md"
LEDGER_HEADING = "### Word-status ledger"

# Governance docs whose "## Tiers" section labels each bullet with its own tier.
RULE_FILES = (
    "docs/governance/harm_and_repair.md",
    "docs/governance/observability_layer.md",
)

SOURCES = (LEDGER_FILE,) + RULE_FILES

# Never an input, whatever SOURCES says (raw chat transcripts and bulk imports).
FORBIDDEN_PREFIXES = (
    "docs/conversations/",
    "docs/constella/_inbox/",
    "docs/discussions/",
)

# The ledger's own tier vocabulary. tier_base is the leading word of the tier cell and
# nothing more; the full cell is kept in "tier".
TIER_BASES = ("confirmed", "asserted", "candidate", "refuted", "speculative")

# The alife repo holds the runnable receipts; this repo records none.
RECEIPT_COMMAND = None

WORD_BLOCK = re.compile(r"^\*\*`(?P<word>[a-z0-9-]+)`")
SCHEMA_BULLET = re.compile(r"^- \*(?P<label>[^*:]+):\*\s*(?P<body>.*)$")
RULE_BULLET = re.compile(r"^- \*\*(?P<label>[^*]+?):\*\*\s*(?P<body>.*)$")


def read_lines(rel_path: str) -> list[str]:
    if rel_path.startswith(FORBIDDEN_PREFIXES):
        raise ValueError(f"{rel_path} is a raw transcript or bulk import, not a dataset source")
    return (REPO / rel_path).read_text(encoding="utf-8").splitlines()


def join_wrapped(text: str, continuation: str) -> str:
    """Append a wrapped source line; a line broken at a hyphen rejoins without a space."""
    continuation = continuation.strip()
    if re.search(r"\w-$", text):
        return text + continuation
    return text + " " + continuation


def split_row(line: str) -> list[str]:
    """Split a markdown table row into its cells."""
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def tier_base(tier: str) -> str | None:
    match = re.match(r"[a-z]+", tier.lower())
    return match.group(0) if match and match.group(0) in TIER_BASES else None


def parse_ledger(lines: list[str]) -> list[dict]:
    """Return one dict per ledger row: text, tier, receipt, line (1-indexed)."""
    start = next((i for i, line in enumerate(lines) if line.startswith(LEDGER_HEADING)), None)
    if start is None:
        raise ValueError(f"no '{LEDGER_HEADING}' heading found")
    rows: list[dict] = []
    in_table = False
    for index in range(start + 1, len(lines)):
        line = lines[index]
        if not line.startswith("|"):
            if in_table:
                break
            continue
        in_table = True
        cells = split_row(line)
        if len(cells) != 3:
            raise ValueError(f"ledger line {index + 1}: expected 3 cells, got {len(cells)}")
        if cells[0].startswith("word") or set(cells[0]) <= {"-"}:
            continue  # header and separator rows
        rows.append(
            {
                "text": cells[0],
                "tier": cells[1].replace("**", ""),
                "receipt": cells[2],
                "line": index + 1,
            }
        )
    if not rows:
        raise ValueError("word-status ledger has no rows")
    return rows


def parse_word_blocks(lines: list[str]) -> dict[str, dict]:
    """Find the word-schema blocks (claim / holds when / fails when) keyed by word.

    A block opens with a bold line naming the word in backticks and runs through the
    bullets under it. Bullet text is joined across wrapped lines, otherwise verbatim.
    """
    blocks: dict[str, dict] = {}
    index = 0
    while index < len(lines):
        match = WORD_BLOCK.match(lines[index])
        if not match:
            index += 1
            continue
        word = match.group("word")
        block = {"line": index + 1, "heading": lines[index], "fields": {}}
        index += 1
        # The heading may wrap onto following lines before the first blank line.
        while index < len(lines) and lines[index].strip():
            block["heading"] += " " + lines[index].strip()
            index += 1
        label = None
        while index < len(lines):
            line = lines[index]
            if line.startswith(("#", "**")):
                break
            bullet = SCHEMA_BULLET.match(line)
            if bullet:
                label = bullet.group("label").strip()
                block["fields"][label] = bullet.group("body").strip()
            elif line.startswith("  ") and label:
                block["fields"][label] = join_wrapped(block["fields"][label], line)
            elif line.strip():
                label = None  # a quote or other prose: not part of a bullet
            index += 1
        blocks.setdefault(word, block)
    return blocks


def field(block: dict, prefix: str) -> str | None:
    for label, body in block["fields"].items():
        if label.startswith(prefix):
            return body
    return None


def word_records(rel_path: str = LEDGER_FILE) -> list[dict]:
    lines = read_lines(rel_path)
    blocks = parse_word_blocks(lines)
    records = []
    for row in parse_ledger(lines):
        # A ledger row belongs to a schema block when it opens with that block's word.
        word = next(
            (name for name in sorted(blocks, key=len, reverse=True)
             if re.match(re.escape(name) + r"(?![a-z0-9-])", row["text"])),
            None,
        )
        block = blocks.get(word) if word else None
        records.append(
            {
                "id": "word:" + slugify(word or row["text"]),
                "kind": "word",
                "word": word,
                "text": row["text"],
                "tier": row["tier"],
                "tier_base": tier_base(row["tier"]),
                "receipt": row["receipt"],
                "receipt_command": RECEIPT_COMMAND,
                "claim": field(block, "claim") if block else None,
                "holds_when": field(block, "holds when") if block else None,
                "fails_when": field(block, "fails when") if block else None,
                "source_file": rel_path,
                "source_line": row["line"],
                "detail_line": block["line"] if block else None,
            }
        )
    return records


def parse_tier_section(lines: list[str]) -> list[dict]:
    """Return the labelled bullets of a doc's '## Tiers' section: label, body, line."""
    start = next((i for i, line in enumerate(lines) if line.startswith("## Tiers")), None)
    if start is None:
        raise ValueError("no '## Tiers' section found")
    bullets: list[dict] = []
    for index in range(start + 1, len(lines)):
        line = lines[index]
        if line.startswith("#"):
            break
        match = RULE_BULLET.match(line)
        if match:
            bullets.append(
                {"label": match.group("label"), "body": match.group("body").strip(), "line": index + 1}
            )
        elif line.startswith("  ") and bullets:
            bullets[-1]["body"] = join_wrapped(bullets[-1]["body"], line)
    if not bullets:
        raise ValueError("'## Tiers' section has no labelled bullets")
    return bullets


def rule_records(rel_path: str) -> list[dict]:
    stem = Path(rel_path).stem
    return [
        {
            "id": f"rule:{stem}:{slugify(bullet['label'])}",
            "kind": "rule",
            "word": None,
            "text": bullet["body"],
            # The doc's own label, verbatim. It is not mapped onto the ledger's tiers.
            "tier": bullet["label"],
            "tier_base": None,
            "receipt": None,
            "receipt_command": RECEIPT_COMMAND,
            "claim": None,
            "holds_when": None,
            "fails_when": None,
            "source_file": rel_path,
            "source_line": bullet["line"],
            "detail_line": None,
        }
        for bullet in parse_tier_section(read_lines(rel_path))
    ]


def build_records() -> list[dict]:
    records = word_records()
    for rel_path in RULE_FILES:
        records.extend(rule_records(rel_path))
    ids = [record["id"] for record in records]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        raise ValueError(f"duplicate record ids: {duplicates}")
    return records


def render(records: list[dict]) -> str:
    return "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if the committed dataset is stale")
    args = parser.parse_args(argv)

    records = build_records()
    text = render(records)
    rel_output = OUTPUT.relative_to(REPO).as_posix()
    if args.check:
        current = OUTPUT.read_text(encoding="utf-8") if OUTPUT.exists() else ""
        if current != text:
            print(f"{rel_output} is stale: run python scripts/build_training_dataset.py")
            return 1
        print(f"{rel_output} is up to date ({len(records)} records)")
        return 0
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {rel_output} ({len(records)} records)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
