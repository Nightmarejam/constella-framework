#!/usr/bin/env python3
"""Sweep a public repo for keys and personal details.

Prints the file, line and kind of each find, never the value, so the output is
safe to show in a public CI log.

Two levels:

- STOP: keys, private key blocks, Social Security and card numbers, committed
  `.env` files. These make the sweep fail (exit 1).
- LOOK: emails, phone numbers, street addresses, GPS points, private network
  addresses, home folder names, exported chat logs. A person decides. They only
  fail the sweep with `--strict`.

Names, towns and other private words can't be listed in a public script. Put
them one per line in a file outside the repo and pass it with `--terms`.

The sweep matches patterns, so a clean result means "nothing of a known shape",
not "nothing private". Images, PDFs and other binary files are counted but not
read.

Usage:
    python scripts/public_sweep.py                  # files in this repo
    python scripts/public_sweep.py --history        # every version ever committed
    python scripts/public_sweep.py --repo ../other --terms ~/private-terms.txt

Exit 0 clean (or only LOOK finds), 1 something to fix, 2 the sweep did not run.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

STOP = "STOP"
LOOK = "LOOK"

KINDS = [
    (STOP, "Anthropic key", r"\bsk-ant-[A-Za-z0-9_\-]{20,}"),
    (STOP, "OpenAI-style key", r"\bsk-(?!ant-)(?:proj-|svcacct-)?(?=[A-Za-z_\-]*\d)[A-Za-z0-9_\-]{20,}"),
    (STOP, "Google key", r"\bAIza[0-9A-Za-z_\-]{35}"),
    (STOP, "GitHub token", r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})"),
    (STOP, "Groq key", r"\bgsk_[A-Za-z0-9]{20,}"),
    (STOP, "Hugging Face token", r"\bhf_[A-Za-z0-9]{30,}"),
    (STOP, "Tailscale key", r"\btskey-[a-z]+-[A-Za-z0-9\-]{10,}"),
    (STOP, "AWS key", r"\bAKIA[0-9A-Z]{16}\b"),
    (STOP, "Slack token", r"\bxox[abprs]-[A-Za-z0-9\-]{10,}"),
    (STOP, "signed web token", r"\beyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}"),
    (STOP, "private key block", r"-----BEGIN [A-Z ]*PRIVATE KEY"),
    (STOP, "password or key value",
     r"(?i)\b(?:api[_\s-]?key|secret(?:[_\s-]?key)?|access[_\s-]?token|passw(?:or)?d)"
     r"[\"']?\s*[:=]\s*[\"']?(?P<value>[A-Za-z0-9_\-+/]{20,})"),
    (STOP, "Social Security number shape", r"(?<![\d-])(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}(?![\d-])"),
    (STOP, "card number", r"(?<![\w.-])(?P<card>\d{4}([ -]?)\d{4}\2\d{4}\2\d{4})(?![\w.-])"),
    (LOOK, "email address", r"(?P<email>[A-Za-z0-9._%+\-]+@(?:[A-Za-z0-9\-]+\.)+[A-Za-z]{2,})"),
    (LOOK, "phone number", r"(?<![\w.-])(?:\+?1[ .-])?(?:\(\d{3}\) ?|\d{3}[.-])\d{3}[.-]\d{4}(?![\w.-])"),
    (LOOK, "street address",
     r"\b\d{2,5} (?:[NSEW]{1,2}\.? )?(?:[A-Z][a-z]+ ){1,2}"
     r"(?:St|Street|Ave|Avenue|Rd|Road|Dr|Drive|Ln|Lane|Blvd|Hwy|Ct|Court)\b"),
    (LOOK, "GPS point", r"(?<![\d.])-?\d{1,2}\.\d{4,}\s*,\s*-?\d{1,3}\.\d{4,}(?![\d.])"),
    (LOOK, "private network address",
     r"(?<![\w.-])(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
     r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}"
     r"|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3})(?![\w-]|\.\d)|\b[\w-]+\.ts\.net\b"),
    (LOOK, "home folder name", r"(?i)(?:[A-Z]:\\+Users\\+|/Users/|/home/)(?P<user>[\w.\-]+)"),
    (LOOK, "exported chat log", r"(?im)^origin:\s*chat_export\b|^\*?_?Model:_?\*?\s*`(?:gpt|claude|user)"),
]
KINDS = [(level, name, re.compile(rx)) for level, name, rx in KINDS]

PLACEHOLDER = re.compile(r"(?i)your|xxx|placeholder|example|change_?me|replace|dummy|redacted|\*{3}")
# One-case words joined by underscores are names in code, not values.
IDENTIFIER = re.compile(r"^(?:[a-z]+(?:_[a-z]+)+|[A-Z]+(?:_[A-Z]+)+)$")
SAFE_EMAIL = re.compile(r"(?i)noreply|^git@|@(?:[\w-]+\.)*(?:example|test|invalid|localhost)(?:\.\w+)?$|@\dx?\.")
SHARED_USERS = {"runner", "user", "username", "you", "yourname", "your_username", "public", "shared"}
ENV_FILE = re.compile(r"(?:^|/)\.env(?:\.[^/]*)?$")
ENV_TEMPLATE = re.compile(r"(?i)example|sample|template")
# The sweep and its test hold the patterns themselves.
SELF = {"scripts/public_sweep.py", "tests/test_public_sweep.py"}


def luhn(digits: str) -> bool:
    nums = [int(c) for c in digits if c.isdigit()][::-1]
    return sum(n if i % 2 == 0 else sum(divmod(n * 2, 10)) for i, n in enumerate(nums)) % 10 == 0


def is_noise(match: re.Match) -> bool:
    got = match.groupdict()
    if got.get("value"):
        return bool(PLACEHOLDER.search(got["value"]) or IDENTIFIER.match(got["value"]))
    if got.get("card"):
        digits = re.sub(r"\D", "", got["card"])
        return len(set(digits)) == 1 or not luhn(digits)
    if got.get("email"):
        return bool(SAFE_EMAIL.search(got["email"]))
    if got.get("user"):
        return got["user"].lower() in SHARED_USERS
    return False


def load_terms(path: str | None) -> re.Pattern | None:
    if not path:
        return None
    lines = Path(path).expanduser().read_text(encoding="utf-8-sig").splitlines()
    terms = [t.strip() for t in lines if t.strip() and not t.lstrip().startswith("#")]
    if not terms:
        raise ValueError("the terms file is empty")
    return re.compile(r"(?i)(?<!\w)(?:" + "|".join(map(re.escape, terms)) + r")(?!\w)")


def scan_text(text: str, terms: re.Pattern | None = None) -> list[tuple[str, str, int]]:
    """(level, kind, line) for each find. Values are never returned."""
    found = []
    for level, name, rx in KINDS:
        for m in rx.finditer(text):
            if not is_noise(m):
                found.append((level, name, text.count("\n", 0, m.start()) + 1))
    if terms:
        found += [(LOOK, "private term", text.count("\n", 0, m.start()) + 1) for m in terms.finditer(text)]
    return found


def scan_file(path: str, data: bytes, terms: re.Pattern | None = None) -> list[tuple[str, str, int]] | None:
    """Finds in one file, or None when it is binary and was not read."""
    found = []
    if ENV_FILE.search(path) and not ENV_TEMPLATE.search(path):
        found.append((STOP, "committed .env file", 1))
    if b"\0" in data[:8192] or data[:5] == b"%PDF-":
        return found or None
    return found + scan_text(data.decode("utf-8", errors="replace"), terms)


def git(repo: str, *args: str) -> bytes:
    done = subprocess.run(["git", "-C", repo, *args], capture_output=True)
    if done.returncode:
        raise RuntimeError(done.stderr.decode("utf-8", "replace").strip() or f"git {args[0]} failed")
    return done.stdout


def current_files(repo: str):
    for path in git(repo, "ls-files", "-z").decode("utf-8", "replace").split("\0"):
        full = Path(repo, path)
        if path and full.is_file() and not full.is_symlink():
            yield path, path, full.read_bytes()


def past_files(repo: str):
    """Every distinct file version reachable from any branch or tag."""
    if git(repo, "rev-parse", "--is-shallow-repository").strip() == b"true":
        raise RuntimeError("this clone has no full history; run git fetch --unshallow first")
    names = {}
    for line in git(repo, "rev-list", "--all", "--objects").decode("utf-8", "replace").splitlines():
        oid, _, path = line.partition(" ")
        if path:
            names.setdefault(oid, path)
    with subprocess.Popen(["git", "-C", repo, "cat-file", "--batch"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        for oid, path in names.items():
            proc.stdin.write(oid.encode() + b"\n")
            proc.stdin.flush()
            _, kind, size = proc.stdout.readline().split()
            data = proc.stdout.read(int(size))
            proc.stdout.read(1)
            if kind == b"blob":
                yield path, f"{path} @{oid[:8]}", data
        proc.stdin.close()


def sweep(repo: str, history: bool, terms: re.Pattern | None, strict: bool) -> int:
    read = unread = 0
    levels = Counter()
    for path, label, data in (past_files if history else current_files)(repo):
        if path in SELF:
            continue
        found = scan_file(path, data, terms)
        if found is None:
            unread += 1
            continue
        read += 1
        by_kind: dict[tuple[str, str], list[int]] = {}
        for level, name, line in found:
            by_kind.setdefault((level, name), []).append(line)
        for (level, name), lines in sorted(by_kind.items(), reverse=True):
            levels[level] += len(lines)
            print(f"{level}  {label}:{lines[0]}  {name}" + (f" (x{len(lines)})" if len(lines) > 1 else ""))
    if not read:
        print("SWEEP DID NOT RUN: no files were read.")
        return 2
    print(f"\nRead {read} files, {unread} binary files not read. "
          f"{levels[STOP]} to fix, {levels[LOOK]} to look at.")
    if levels[STOP]:
        print("Replace any real key first. Deleting the file leaves it in the history.")
    return 1 if levels[STOP] or (strict and levels[LOOK]) else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Sweep a public repo for keys and personal details.")
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--history", action="store_true", help="scan every version ever committed")
    ap.add_argument("--terms", help="file of private words to look for; keep it outside the repo")
    ap.add_argument("--strict", action="store_true", help="fail on LOOK finds too")
    args = ap.parse_args(argv)
    try:
        return sweep(args.repo, args.history, load_terms(args.terms), args.strict)
    except (OSError, RuntimeError, ValueError) as err:
        print(f"SWEEP DID NOT RUN: {err}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
