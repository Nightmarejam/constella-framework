# Verdict envelope v0.1: one record, two axes

Status: first step, written 2026-12-18. It adds a reading of the records, not a new vocabulary: every word in
it comes from the shared [attestation schema](attestation_schema.md) (vendored in `tools/attestation_schema/`).
No record, tier or receipt was changed to write it, and no existing enum was removed.

## In plain words

The November 2026 ecosystem review asked for "one verdict schema as a two-axis envelope, not a merge".
Constella's tiers and the learning loop's resistance answer two different questions, so neither can replace
the other. A record carries both:

- **Provenance**: what backs the claim. Constella's four [confirmability tiers](confirmability.md):
  `confirmed`, `asserted`, `speculative`, `refuted`.
- **Resistance**: how hard a gate pushes back before the claim is applied, from 0 (go) to 4 (never). The
  loop's PLC review and FAITHH's Act layer already use this scale.

The attestation schema gives each tier a *range* of resistance (asserted may sit anywhere in 0 to 2). This
page picks the one value a constella record gets when nothing else is known about it, so that a reader in
another repo can gate a constella word without reading constella's prose.

## The mapping

| A record that is | Provenance | Resistance | Verdict | A gate does |
|---|---|---|---|---|
| confirmed, with a receipt | `confirmed` | 0 permissive, strong | CONCLUSION | run |
| asserted | `asserted` | 2 conditional | NEEDS-EVIDENCE | needs a written reason |
| a one-run candidate | `asserted`, stage `candidate` | 2 conditional | NEEDS-EVIDENCE | needs a written reason |
| speculative | `speculative` | 1 permissive, standard | STATEMENT | never applied |
| refuted, with a receipt | `refuted` | 4 trip | REJECT | never |

Two more rows cover records that claim a tier they cannot back. Both are reported as problems:

| A record that is | Provenance | Resistance | Verdict | Why |
|---|---|---|---|---|
| confirmed, no receipt written | `confirmed` (as stated) | 2 conditional | NEEDS-EVIDENCE | Rule 1 of confirmability: no promotion without a receipt, so it is gated as asserted |
| refuted, no receipt written | `refuted` (as stated) | 3 interlock | REJECT | Still never offered as support, but a trip needs the negative result on record |

A label that starts with neither a tier nor a stage (for example `stable`) gets no axes at all and is
reported as a problem. The validator does not guess.

### Notes on the choices

- **Confirmed is 0, not 0 to 1.** A receipt is the strongest backing this ecosystem has, so a receipted
  record gets the lowest friction. Level 1 is left for the loop's own approved conclusions.
- **Asserted and candidate share resistance 2.** They differ in what would move them: an asserted record
  needs a first receipt; a candidate has one run behind it and needs that run repeated. `candidate` is a
  *stage* on the asserted tier. It is not a fifth tier, so the tier list stays at four.
- **Speculative is 1 and never applied.** Resistance measures the gate in front of *applying* a claim. A
  speculative record is held as a statement and is not applied at any level, so its number only says that
  holding it costs nothing. The "never" is carried by the `applied` field, the same way it is for refuted.
- **Qualifiers are kept and do not move the axes.** The ledger writes labels such as `confirmed (bounded)`,
  `confirmed boundary` and `refuted (general); bounded to differential stress`. The first word decides the
  provenance; the rest is reported verbatim as `qualifier`. Whether a thin confirmation (for example 6 of 8
  seeds) should sit at 1 instead of 0 is an open question, listed below.
- **The validator never mints `confirmed`.** It reads what the record states and checks that a receipt cell
  is not empty. It does not open the receipt, so "receipt: yes" means "one is written", not "one was checked".

## The validator

`tools/verdict_envelope.py` reads every markdown table that has a `tier` column (by default the word-status
ledger in [`alife_evidence_mapping.md`](../governance/alife_evidence_mapping.md)) and prints one envelope per
row. It is read-only and stdlib-only.

```bash
python tools/verdict_envelope.py                 # the word-status ledger, as a table
python tools/verdict_envelope.py --json          # the same, as JSON
python tools/verdict_envelope.py path/to/doc.md  # any other file with a `tier` column
python -m unittest discover -s tests -v          # its tests
```

Exit code 0 when every record maps cleanly, 1 when any record has a problem, 2 when no records were found.
The JSON output is described by [`schemas/verdict_envelope.schema.json`](../../schemas/verdict_envelope.schema.json);
a test fails if that file's enums drift from the vendored attestation schema.

Each envelope has these fields:

| Field | Meaning |
|---|---|
| `line`, `name` | where the record is and what it is called, as written |
| `stated` | the tier label as written, markdown emphasis removed |
| `provenance` | axis 1: one of the four tiers, or null when the label is unknown |
| `stage` | `candidate` or null |
| `qualifier` | whatever follows the tier word, verbatim |
| `receipt` | true when the receipt cell is not empty |
| `resistance` | axis 2: 0 to 4, or null |
| `verdict` | CONCLUSION, STATEMENT, NEEDS-EVIDENCE or REJECT, from `verdict_of(kind, resistance)` |
| `applied` | what a gate does: run, needs a written reason, needs a named approval, or never |
| `problems` | empty when the record maps cleanly |

### What it says about the ledger today

Run on 2026-12-18 against the ledger as it stands: 18 records, 0 with problems. 13 are confirmed with a
receipt (resistance 0), 2 are asserted (2), 1 is a candidate (2), 2 are refuted with a receipt (4). These
counts are a dated reading; rerun the tool for the current one.

## Enums that could go next

Nothing was deleted in this step. These are the vocabularies that the envelope can now express, in the order
they look safe to retire. Each needs its own change with its own check.

In this repo:

1. **`stable` / `contested` / `speculative` claim labels.** Written in `docs/governance/civic_tome.md`
   (Claim Labels and the entry format), `docs/governance/adaptive_loop.md`, `docs/OVERVIEW.md`, `REVIEW.md`,
   `docs/reference/real_world_harm_cases.md` and `docs/reference/data/framework_v1.3.json`. `CONTRIBUTING.md`
   already notes that this vocabulary predates the tiers and was never reconciled. It overlaps the tiers on
   one word (`speculative`) with a different meaning for the other two, which is the easiest drift to cause.
2. **The ledger's compound tier labels**: `confirmed boundary`, `confirmed refinement`, `confirmed negatives`,
   `confirmed (bounded)`, `confirmed (thin: ...)`, `asserted (spine supported)`, `candidate`. With the
   envelope these become a plain tier plus a `stage` or a `qualifier` column, and the tier column goes back
   to four values.
3. **The free-text status labels in `EXPERIMENTS.md` section 1** ("Candidate", "Asserted", "Python only",
   "Observed, not confirmed", "Applied in code; effect unmeasured"). Each is a provenance tier plus a note.
4. **Evidence levels E0 to E5** (`docs/reference/Robustness_Pack_v1.3.md`, `framework_v1.3.json`) and the
   "Evidence Type" column of the Epistemic Status Summary in `alife_evidence_mapping.md`. These grade how
   much replication stands behind a claim. They may be better kept as a third, separate field than folded
   in; listed here so the decision is made once.

In the shared schema (owned by homelab; a change there means a version bump, a re-pin and a re-vendor):

1. **`BASES`** repeats three tiers in upper case (`CONFIRMED`, `ASSERTED`, `SPECULATIVE`) and two verdicts
   (`CONCLUSION`, `STATEMENT`). With provenance and verdict both on the record, only `BULK` and `UNKNOWN`
   are new information.
2. **`ACT_ON` / `CONFIRM_FIRST` / `STOP`** restate resistance: act is 0 to 1, confirm first is 2, stop is 3
   to 4 or never applied. They could be derived from the envelope.
3. **The resistance ranges in `ENVELOPE`** could narrow to the single defaults on this page once the other
   repos agree with them.

In other repos, as described by [`confirmability.md`](confirmability.md) (not read for this step, so
asserted): the tier list in homelab `pipeline/extract.py` and `promote.py`, and the tier weights in FAITHH
`backend/source_tier.py` (which adds `bulk`). Both should import the shared tiers instead of spelling them.

## Open questions

- Should a qualified confirmation (`thin`, `bounded`) sit at resistance 1 instead of 0? Today it does not.
- Should receipts that have aged (confirmability Rule 3) raise resistance on their own? The validator does
  not read dates.
- Rule records: constella holds its words in the ledger and has no separate rule store yet. The validator
  reads any table with a `tier` column, so a future rule ledger in the same shape needs no code change.
- Docs CI does not run `tests/` yet. Adding it is a one-line step in `.github/workflows/docs-ci.yml`.
