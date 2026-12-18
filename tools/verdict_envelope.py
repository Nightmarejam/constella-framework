#!/usr/bin/env python3
"""verdict_envelope: read constella's word records and report each one's two-axis envelope.

In plain words
--------------
A constella word record (a row of the word-status ledger in docs/governance/alife_evidence_mapping.md) carries
a tier label and a receipt. The shared verdict schema (docs/reference/verdict_envelope.md) says every record
sits on two axes at once: provenance (confirmed / asserted / speculative / refuted) and resistance 0-4 (how
hard a gate pushes back before the record is applied). This tool reads the records as they are written today
and prints the envelope each one gets. It is read-only: it never edits a record, a tier or a receipt.

The mapping (schema doc section "The mapping")
----------------------------------------------
    confirmed + receipt   -> resistance 0, CONCLUSION
    asserted              -> resistance 2, NEEDS-EVIDENCE
    candidate (one run)   -> provenance asserted, stage candidate, resistance 2, NEEDS-EVIDENCE
    speculative           -> resistance 1, STATEMENT, never applied
    refuted + receipt     -> resistance 4, REJECT
    confirmed, no receipt -> gated as asserted (resistance 2) and reported as a problem
    refuted, no receipt   -> resistance 3, REJECT, and reported as a problem

Usage
-----
    python tools/verdict_envelope.py                 # the word-status ledger, as a table
    python tools/verdict_envelope.py --json          # the same, as JSON (schemas/verdict_envelope.schema.json)
    python tools/verdict_envelope.py path/to/doc.md  # any markdown file with a table that has a `tier` column

Exit code 0 when every record maps cleanly, 1 when any record has a problem, 2 when no records were found.
Stdlib only. The tier, verdict and resistance vocabulary comes from the vendored tools/attestation_schema.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DEFAULT_SOURCE = ROOT / "docs" / "governance" / "alife_evidence_mapping.md"


def _load_schema():
    spec = importlib.util.spec_from_file_location("attestation_schema", HERE / "attestation_schema" / "__init__.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SCHEMA = _load_schema()

# A stage is a label used in the ledger that is not a provenance tier. It names where a record is on the way
# to a tier; the envelope gives it a provenance and a resistance without adding a fifth tier.
STAGES = {"candidate": "asserted"}

# provenance -> (loop kind, resistance with what the tier needs, resistance without it)
_RULES = {
    "confirmed": ("conclusion", 0, 2),
    "asserted": ("conclusion", 2, 2),
    "speculative": ("statement", 1, 1),
    "refuted": ("conclusion", 4, 3),
}
NEEDS_RECEIPT = ("confirmed", "refuted")
NEVER_APPLIED = ("speculative", "refuted")
_EMPTY_RECEIPT = {"", "-", "--", "–", "—", "?", "none", "n/a", "na", "tbd", "todo", "pending"}
_ALLOWED = {e["tier"]: tuple(e["resistance"]) for e in SCHEMA.ENVELOPE}


def _plain(cell: str) -> str:
    """A table cell without markdown emphasis, quotes or code ticks."""
    return re.sub(r"\s+", " ", re.sub(r"[*`~]", "", cell)).strip()


def has_receipt(cell: str | None) -> bool:
    return cell is not None and _plain(cell).lower() not in _EMPTY_RECEIPT


def parse_label(label: str) -> tuple[str | None, str | None, str]:
    """Split a ledger tier label into (provenance, stage, qualifier).

    'confirmed (bounded)' -> ('confirmed', None, '(bounded)'); 'candidate' -> ('asserted', 'candidate', '');
    an unknown first word -> (None, None, the whole label).
    """
    text = _plain(label)
    m = re.match(r"[A-Za-z]+", text)
    word = m.group(0).lower() if m else ""
    rest = text[m.end():].strip() if m else text
    if word in SCHEMA.TIERS:
        return word, None, rest
    if word in STAGES:
        return STAGES[word], word, rest
    return None, None, text


def envelope_of(label: str, receipt: str | None = None) -> dict:
    """The envelope for one record: its stated label and receipt in, both axes out. Never raises on bad data."""
    provenance, stage, qualifier = parse_label(label)
    receipted = has_receipt(receipt)
    out = {
        "stated": _plain(label), "provenance": provenance, "stage": stage, "qualifier": qualifier,
        "receipt": receipted, "resistance": None, "verdict": None, "applied": None, "problems": [],
    }
    if provenance is None:
        out["problems"].append(
            f"label {out['stated']!r} does not start with a tier {SCHEMA.TIERS} or a stage {tuple(STAGES)}")
        return out
    kind, with_needs, without = _RULES[provenance]
    resistance = with_needs
    if provenance in NEEDS_RECEIPT and not receipted:
        resistance = without
        out["problems"].append(
            f"{provenance} needs a receipt and none is written; "
            + ("gated as asserted (needs evidence)" if provenance == "confirmed" else "held at interlock, not trip"))
    out["resistance"] = resistance
    out["verdict"] = SCHEMA.verdict_of(kind, resistance)
    out["applied"] = "never" if provenance in NEVER_APPLIED else SCHEMA.ACT[resistance]
    # A cleanly mapped record must sit inside the range the shared schema allows for its tier.
    if not out["problems"] and resistance not in _ALLOWED[provenance]:
        out["problems"].append(f"resistance {resistance} is outside the shared schema's range for {provenance}")
    return out


def _cells(line: str) -> list[str]:
    parts = re.split(r"(?<!\\)\|", line.strip())
    if parts and parts[0] == "":
        parts = parts[1:]
    if parts and parts[-1].strip() == "":
        parts = parts[:-1]
    return [p.strip() for p in parts]


def parse_records(text: str) -> list[dict]:
    """Every row of every markdown table that has a `tier` column. First column is the record's name."""
    records, header, tier_col, receipt_col = [], None, None, None
    for n, line in enumerate(text.splitlines(), 1):
        if not line.lstrip().startswith("|"):
            header = None
            continue
        cells = _cells(line)
        if header is None:
            header = [_plain(c).lower() for c in cells]
            tier_col = header.index("tier") if "tier" in header else None
            receipt_col = header.index("receipt") if "receipt" in header else None
            continue
        if all(re.fullmatch(r":?-+:?", c) for c in cells) or tier_col is None or len(cells) <= tier_col:
            continue
        receipt = cells[receipt_col] if receipt_col is not None and len(cells) > receipt_col else None
        records.append({"line": n, "name": _plain(cells[0]), "tier": cells[tier_col], "receipt": receipt})
    return records


def report(text: str) -> list[dict]:
    """One envelope per record, in file order, each with the record's name and line."""
    out = []
    for r in parse_records(text):
        env = envelope_of(r["tier"], r["receipt"])
        out.append({"line": r["line"], "name": r["name"], **env})
    return out


def as_table(rows: list[dict]) -> str:
    lines = ["| line | record | stated | provenance | resistance | verdict | applied | receipt | problems |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        prov = (r["provenance"] or "?") + (f" ({r['stage']})" if r["stage"] else "")
        res = "?" if r["resistance"] is None else f"{r['resistance']} {SCHEMA.LEVELS[r['resistance']]}"
        lines.append(f"| {r['line']} | {r['name']} | {r['stated']} | {prov} | {res} | {r['verdict'] or '?'} | "
                     f"{r['applied'] or '?'} | {'yes' if r['receipt'] else 'no'} | {'; '.join(r['problems']) or 'none'} |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Report the two-axis verdict envelope of each constella word record.")
    ap.add_argument("source", nargs="?", type=Path, default=DEFAULT_SOURCE,
                    help="markdown file with a table that has a `tier` column (default: the word-status ledger)")
    ap.add_argument("--json", action="store_true", help="print JSON instead of a markdown table")
    args = ap.parse_args(argv)
    rows = report(args.source.read_text(encoding="utf-8"))
    bad = [r for r in rows if r["problems"]]
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if args.json:
        print(json.dumps({"schema": "verdict_envelope", "version": "0.1",
                          "attestation_schema": SCHEMA.SCHEMA_VERSION, "source": args.source.name,
                          "records": rows}, indent=2, ensure_ascii=False))
    else:
        print(as_table(rows))
        print(f"\n{len(rows)} records, {len(bad)} with problems")
    if not rows:
        return 2
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
