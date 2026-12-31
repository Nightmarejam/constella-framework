# Constella experiments: what still needs evidence, and how to get it

Written 2026-12-07 from a read-only pass over this repo at `20b7117`, the `alife` repo at `5233d54`, and the
homelab notes. Nothing else in this repo was changed. This file turns every unproven claim into a small test
with a clean way to stop. It is a list to pull from, not a list to finish.

## One screen: the overall picture

**What Constella is.** A civic framework built on one rule, *no claim is treated as true without a checkable
receipt* (the attestation tiers). It is also the reasoning discipline for FAITHH. It is a design: zero pilots,
nothing deployed.

**Proven (has receipts):**

- **14 sandbox words** (`civic-floor`, `targeted-floor`, `reintegration-over-exclusion`, ...) reproduce
  across seeds in the bit-exact Rust sim. They are proven *in simulation only*.
- **The tier discipline is applied in running code:** homelab `pipeline/extract.py` and `promote.py`, FAITHH
  `source_tier.py`, and the learning loop (v0.2, running on Gen8). This proves the rule is *used*, not that it
  *helps*.
- **One honest refutation** is kept on record (the "89.2%" anticipation figure).

**Unproven:**

- Everything about **people**: no human or group has run any mechanism.
- Every **number** in the constitution (UCF cap, Astris decay, the ±40% trim).
- **The joule anchor**: no real work has ever been metered in joules.
- **Proof of Life and the PET device**: design only.
- **Every Harmony body prediction**: none has been tested.
- **The founding hypothesis**: unprovable on purpose.

**Three records already disagree with their own receipts.** Fixing them takes about 15 minutes (see [Free
wins](#free-wins-not-experiments)), and it is the cheapest way to stop re-scanning them.

**The 3 active experiments.** All run on your phone, need no purchases, and keep the PC off:

| # | Test | First step (≤ 15 min) |
|---|---|---|
| **A1** | **Two review beats a week instead of constant scanning** (the Governance Cadence + Temporal Floor on yourself) | Start a phone note called "scan tally". Add a mark each time you open a repo, GitHub or Claude "just to check". Set one reminder for 7 days from now: "start beats". |
| **A2** | **Does tongue posture change how much you sway when standing?** (Harmony's cheapest body prediction, with the phone as the sensor) | Install the free *phyphox* app, open "Acceleration (without g)", and do one 30-second practice standing still. |
| **A3** | **Meter one real job in joules** (the UCF/Astris joule anchor, read off Gen8's own power meter) | At home on the LAN, open iLO on your phone, go to *Power Meter*, and screenshot the 24-hour graph. Change nothing. |

**Energy rule.** A1 is the only thing that runs continuously. A2 and A3 happen *inside* A1's beats (one beat
each, about 25 minutes). Everything else is **queued** with a trigger: you don't check on it, the trigger
tells you when it's due. That is the fail-safe against this becoming another thing to scan.

**What you can realistically get in about 3 weeks:**

- the first **human** receipt (A1);
- the first **body** receipt (A2);
- the first **physical** joule receipt (A3);
- three stale records corrected.

That would move Constella from "proven in simulation" to "touches the real world in three places", without
buying anything or taking on a new project.

**How this sits with your parking lot.** If NOW is full, A1 takes one slot, the one for Constella or other
"keeping track" work. A2 and A3 aren't NOW items; they're single beats.

---

## 1. Evidence gaps (one line each)

Tier is the claim's current label in this repo. **Source** is where it's written.

### Foundations

- **F1** Harm is mostly downstream of information asymmetry, not malice. `founding_hypothesis.md`. *Unprovable by design.*
- **F2** Agents reading a noisy signal beat agents reading an accurate one (stochastic resonance). `docs/research/stochastic_resonance_hypothesis.md`. *"Observed, not confirmed"*, but alife's `SANDBOX_REVIEW.md` records the gen6/7 noise sweep as a **null** (the gap flips sign between runs). **Drift.**
- **F3** Attestation tiers *reduce* drift and rework, not just label it. `docs/reference/confirmability.md`. *Applied in code; effect unmeasured.*
- **F4** Receipts age: confirmed facts about mutable systems decay back to asserted. `confirmability.md` rule 3. *Rule; no decay rate measured.*

### Sandbox claims not yet confirmed

- **S1** Predictability law: predictable pressure → converge, unpredictable → diversify. `alife_evidence_mapping.md`. *Asserted.*
- **S2** The value of unpredictability depends on structure. *Asserted.*
- **S3** `regularity-buffers-uniform-stress`. *Candidate* (B1, 14 seeds, monotonic).
- **S4** The three-mechanism system: tolerating minimum compliance is load-bearing, and "any two without the third is lesser". *Python Exp 9 only; the third mechanism isn't in the Rust ledger.*
- **S5** "Gamer lifecycle as scaffolding" and "Penumbra as diversity maintenance". *Novel; Python Exp 9 only.*
- **S6** Dissolution as a survival strategy (Exp 7). *Python only; C2 found it doesn't map to Penumbra.*
- **S7** `niche-maintains-diversity`. Confirmed in alife (Rust, **6 of 8 seeds**), but this repo's mapping still says "no word yet" while four governance docs cite it as a receipt. **Drift**, and 6/8 is thin.
- **S8** Any sim word holds for real people. The mapping's own warning: novel findings "require empirical validation in human systems". **The biggest gap.**
- **S9** Regular cycles converge a population on one strategy (`convergence-under-cycles`). `alife_evidence_mapping.md`. *Asserted since 2026-12-31; it was listed as confirmed, but the alife section it cites says "not a new confirmed word".*

### Constitution: numbers and values

- **C1** `UCF = min(BasePop × H, 0.25 × Surplus)`: `H` and the 0.25 cap are uncalibrated. `ucf.md`.
- **C2** Verified joules of useful work (`J_v`) can be metered for real work. `ucf.md`, `tokens_astris_auctor.md`. *Never measured.*
- **C3** Astris decay of 2%/week, ≥ 1 action/week to stop decay, 2 actions/quarter to reactivate. *Values chosen; the sim gives direction only (`adaptation-speed-limit`).*
- **C4** Judgment trim `C_q` limited to ±40%. *Chosen, not derived.*
- **C5** A protected fallow phase keeps a system from drifting, and *how much* fallow is enough. `temporal_floor.md`. *Structure sim-backed; amount asserted.*
- **C6** A few hard beats plus many optional ones let people anticipate cheaply. `governance_cadence.md`. *Sim receipt (`entrainment`); no human receipt.*
- **C7** The harm gradient's bands (observe → dignity → restore → deliberate). `harm_and_repair.md`. *Asserted; 3 real cases, 10 `[verify]` flags open in `real_world_harm_cases.md`.*
- **C8** Privacy dial defaults (off by default, consent, aggregate-only). `observability_layer.md`. *Asserted values.*
- **C9** Penumbra's four steps work with real people. `penumbra_accord.md`. *Zero pilots.*
- **C10** The US compliance overlay's mappings are legally sound. `compliance_overlay_us.md`. *No legal review.*
- **C11** The Civic Tome entry format captures real cases well. `civic_tome.md` (PR #70). *No entry in the new format yet; `docs/tome/` holds five 2025 Gaia examples in the old shape.*

### Identity and chain

- **I1** Behavioural entropy separates a live human session from a synthetic one. `rfcs/001`, open question 2. *Threshold unknown.*
- **I2** The FAITHH node (ASRock X570, this PC) has TPM 2.0. `rfcs/001`, open question 1. *Unverified.*
- **I3** Node health (temperature, power) is a presence signal. `rfcs/001`. *Design.*
- **I4** PET: one device per human at enrolment, plus a recovery ceremony for a lost device. `docs/vision/pet_attestation_device.md`. *No answer yet: "the highest-leverage gap".*
- **I5** RFC 002's composition of node + hardware attester + ledger. *Speculative.*
- **I6** Proof-of-useful-work concepts. `docs/research/proof_of_useful_work_session_notes.md`. *Asserted notes.*

### Harmony (the body side, physical)

- **H1** Tongue posture changes the standing centre of pressure. Harmony v4 Feet prediction 3.
- **H2** Jaw–hyoid–C1 interventions change subtalar motion within 2–3 gait cycles. Anchor Claim #1.
- **H3** Sustained grip raises jaw EMG within 30 s; finger spreading lowers trapezius EMG within 10 s. Hands 4 and 6.
- **H4** Precision grip changes foot pronation within 1–2 gait cycles. Hand → Foot.
- **H5** Hydration changes cranial "micro-buoyancy" frequency. Head 4.
- **H6** Mechanisms with a Harmony counterpart outperform unmapped ones in pilots. `constella_harmony_bridge_v1.0.0.md`.
- **H7** "Policy tremor": a change at one node has measurable effects at distant nodes. Same doc.
- **H8** Current AI lacks a return loop, and resonance gating prevents premature plans. `harmony_ai_bridge_v1.0.0.md`, `resonance_gating_architecture_note_v1.0.md`. *Research concept.*

### Loop, AI and pilots

- **L1** The adaptive loop's *reflect* step: something can detect when a boundary is consistently backed by evidence. `adaptive_loop.md`. *Not built.* The homelab learning loop running on Gen8 is the human-gated half: a partial receipt.
- **L2** A dataset of the constitution plus its receipts trains a better FAITHH (the two-tier model). *Unbuilt; STATUS next action 1.*
- **L3** "Perfect alignment is mathematically impossible" (Zenil et al. 2025), as cited in `docs/vision/faithh_reasoning_architecture.md`. *External citation not checked.*
- **L4** The TempleOS substrate. `docs/alife/templeos_substrate.md`. *Phase 2 gate not met.*
- **P1** Floating Garden Soundworks is a viable first pilot. STATUS next action 4. *Undecided.*
- **P2** The Gaia/Sky example pilot. `docs/pilots/`. *Placeholder.*

---

## Free wins (not experiments)

These records already contradict a receipt that exists. Fix them first: each is about 5 minutes of editing,
and each removes one thing you'd otherwise keep re-checking. This pass left them unedited, as asked.

- **D1** `alife_evidence_mapping.md` §C4 says "no word yet" for `niche-maintains-diversity`. alife's
  `CONSTELLA_TO_EXPERIMENTS.md` confirms it (2026-07-10, Rust, 6 of 8 seeds). Sync the word into the ledger
  table. The "zero drift" claim is currently off by one.
- **D2** `stochastic_resonance_hypothesis.md` still says "observed". Add the gen6/7 null from alife
  `SANDBOX_REVIEW.md` §3. On tiny runs (30 agents, 15 ticks) that is "inconclusive", not "refuted" (see F2).
- **D3** `STATUS.md` says Chroma serves `alife_lineage` (~340k), `faithh_knowledge_base` (~56k) and
  `governance_corpus` (~19k). The homelab record (2026-11-02, MAP D7) says:
  - `alife_lineage` moved to SQLite on Gen8 and was removed from Chroma;
  - `faithh_knowledge_base` was archived to the NAS and dropped;
  - `governance_corpus` isn't on the live instance.

  Rule 3 applies: date the claim, or remove it.

Already tracked in INDEX (not new): the Proof of Life duplicate (D) and the `map_of_intent.md` stub (B).

---

## 2. Experiments

For every row, the **hypothesis is the claim in §1 holding as written**. *Locked in* means what changes for
good if the test passes. *Fail-safe* means how to stop without losing anything.

**Ranking.** Rows are ranked by evidence per unit of effort, then by fit with your constraints: no purchases,
phone or MacBook first, the PC only when it's already on, and low energy.

### Active (cap 3)

#### A1: two beats a week instead of constant scanning (C5, C6, S8; feeds C11)

- **Hypothesis.** A published, loose cadence (two fixed review beats a week, and protected fallow time between
  them) cuts "just checking" without anything important being missed. This is the Governance Cadence and
  Temporal Floor run on one person: Constella's first human receipt.
- **Smallest test.**
  - **Week 0 (baseline):** keep a tally in a phone note of every "just to check" visit to a repo, GitHub,
    Claude or the homelab.
  - **Weeks 1–2:** two beats of about 30 minutes each, for example Wednesday and Sunday. Outside the beats,
    don't scan.
  - **The one interrupt channel is ntfy.** The homelab heartbeat and alerts already push there, so an outage
    still reaches you.
  - **After each beat,** write one line: what you did, and anything you nearly missed.
- **Pass/fail.**
  - **Pass:** checks per week fall by at least half against week 0, with **zero** real misses.
  - **Fail:** a drop under 25%, or one real miss that only scanning would have caught.
- **Locked in.** The cadence becomes your default rhythm. Each beat's one-liner is a Civic Tome entry in the
  PR #70 format, which also tests C11. This is the first human receipt for `entrainment` and the Temporal
  Floor.
- **Effort.** S.
- **Fail-safe.** Delete the two reminders. The parking lot is untouched, and the tally note is the only thing
  created. Alerts never depended on scanning, so stopping can't hide an outage.

#### A2: tongue posture and standing sway, measured with the phone (H1)

- **Hypothesis.** Resting the tongue on the palate, compared with letting it rest loose, changes standing sway.
  It is Harmony's cheapest Layer-1 prediction, and the only one a phone can measure.
- **Smallest test.**
  - **Setup:** *phyphox* (free), "Acceleration (without g)". Phone tucked flat in a waistband at the lower
    back, near the centre of mass.
  - **Stance:** feet together, eyes closed, within reach of a wall or counter. 30 s per trial.
  - **Trials:** 10 pairs in A-B-B-A order. A is tongue up, B is tongue relaxed. Note the RMS of horizontal
    acceleration for each trial.
- **Pass/fail.**
  - **Pass:** the same direction in at least 9 of 10 pairs (sign test, p ≈ 0.02).
  - **Suggestive:** 8 of 10 (p ≈ 0.11). Repeat once on another day.
  - **Fail:** 7 of 10 or fewer. This is "no effect visible at phone resolution", not a refutation of the
    anatomy.
- **Locked in.** Harmony's first Layer-1 receipt. It's a body "word" with holds-when (eyes closed, feet
  together), re-run monthly in a beat. It also earns a phone protocol for H4 and H5.
- **Effort.** S (about 25 minutes).
- **Fail-safe.** Record the null in the Harmony doc. The bridge already says no governance claim rests on
  anatomy, so nothing downstream moves. Stop if you feel dizzy. This is self-measurement, not medical advice.

#### A3: one real job, metered in joules (C2)

- **Hypothesis.** The joules of a real, useful piece of work can be read off physical hardware and separated
  from idle. If not, `J_v`, the unit both UCF and Astris are denominated in, has no meter.
- **Smallest test.**
  - **Where:** at home on the LAN, open Gen8's iLO on the phone, then *Power Management → Power Meter*. It is
    read only.
  - **What:** on the 24-hour graph, find a known scheduled job, such as the nightly Chroma backup or the
    learning-loop run. Note idle watts, job watts and duration.
  - **Compute:** `J = (job W − idle W) × seconds`.
  - **Repeat:** on a second night.
- **Pass/fail.**
  - **Pass:** the job's bump is at least twice the idle wobble, and the two nights agree within ±25%.
  - **Fail:** no distinguishable bump. iLO averages over minutes, so a short job can vanish. Then `J_v` needs
    a finer meter (purchases are on hold, so it waits) or stays an *estimate* at a lower tier.
- **Locked in.** A dated "joule receipt" per scheduled job. It is the first physical measurement under the
  UCF/Astris unit. Later it could be read automatically through iLO's Redfish API, which needs a session.
- **Effort.** S.
- **Fail-safe.** View only: don't touch power settings or buttons in iLO. If it fails, C2 stays asserted and
  no doc changes.

### Queued (ranked; each waits for its trigger)

| Rank | ID | Smallest real test | Pass / fail | Locked in if it passes | Effort | Fail-safe | Trigger |
|---|---|---|---|---|---|---|---|
| 1 | D1–D3 | The three edits above | The docs agree with their receipts | "Zero drift" is true again | S | Plain doc edits; git keeps history | The first A1 beat |
| 2 | C7 | Check the 10 `[verify]` flags against primary sources (TRC final report, Norwegian recidivism statistics), on the phone | Each flag confirmed or corrected with a citation | 3 cases become receipt-backed; the harm bands gain human evidence | S | A flag that can't be sourced stays `[verify]`; nothing deleted | A beat with reading energy |
| 3 | L3 | Read the Zenil et al. 2025 abstract and conclusion | The paper says what the doc says it says | Citation confirmed | S | Soften the sentence to what the paper says | Any beat |
| 4 | I2 | Elevated `Get-Tpm`, or `tpm.msc` | `TpmPresent` and `TpmReady` are true, spec 2.0 | RFC 001 open question 1 closed | S | If absent, record it; no module purchase while purchases are on hold | The next time the PC is on for something else |
| 5 | C11 | Write A1's beat logs as Tome entries | Every field fills without stretching, across 4+ entries | Entry format v1 marked stable | S | Keep notes in plain text if the format fights you | Comes free with A1 |
| 6 | C1 | Spreadsheet: run the UCF formula on one real county's public numbers | The result is within 10× of an existing real floor (e.g. the federal poverty guideline) | `H` and the 0.25 cap get a dated calibration | S | Mark "uncalibrated"; nothing is deployed | A beat with numbers energy (MacBook) |
| 7 | F3, F4 | Re-check 20 *asserted* and 20 *confirmed* homelab claims that are at least 3 months old | Confirmed wrong ≤ 10%, and asserted wrong at least 3× as often; the age at which confirmed ones fail gives a re-verify interval | Tiers proven worth their cost; a re-verify interval per class | M | If there's no difference, simplify to fewer tiers; records unchanged | The next homelab verify sweep |
| 8 | L1 | After 30+ days of loop records, try one plain rule ("N supporting cases, 0 contradicting") to flag a consistently backed boundary | It flags at least one boundary you agree with, and nothing you'd reject | A rule-based *reflect* step; the model comes later | M | The reflect step stays manual | The homelab loop has 30 days of nightly records |
| 9 | F2 | Rerun band2 gen10 head-to-head with noise 0 / 0.1 / 0.2 / 0.3 / 0.4, at least 20 seeds and 200+ ticks, Chroma writes off (MacBook) | An inverted U (a middle noise level beats both zero and high noise in ≥ 2/3 of seeds) | A `noise-aids-detection` word; the founding hypothesis gets the refinement already drafted in that doc | M | Flat or flipping means refuted at this design; the founding hypothesis is unchanged | A free sim afternoon |
| 10 | S7 | Rerun C4 SPLIT at 16 seeds | ≥ 13/16 seeds keep both strategies | The word firms up from 6/8 | S | Downgrade to *candidate*; the cadence docs keep the `entrainment` backing | Next alife session |
| 11 | C3, C4 | Sweep decay 0.5–5%/week, plus `C_q` at ±20/40/60%, in the C1 (speed-limit) setup | A band of decay rates avoids both entrenchment and churn; outcomes insensitive to `C_q` inside ±40% | Decay range with holds-when; ±40% justified or replaced | M | Parameters stay *asserted*; nothing is live | A sim week |
| 12 | S1–S3 | Rust multi-seed runs for each (≥ 10 seeds), with holds-when / fails-when | Each reproduces in ≥ 8/10 seeds | Three more confirmed words | M each | Mark refuted; by the ledger rule no mechanic depends on asserted words | A sim week, after S7 |
| 13 | S4 | Rust port of Exp 9 as a 2×2×2 ablation (8 arms × 10 seeds) | The all-three arm beats every two-mechanism arm in ≥ 8/10 seeds | The three-mechanism system confirmed in Rust | L | Restate as "two confirmed mechanisms + one asserted"; the UCF and Penumbra text is already scoped | After S1–S3 |
| 14 | S5, S6 | Reuse the S4 harness for the gamer-lifecycle and dissolution arms | Same 8/10 bar | Two more words, or two honest negatives | M | Mark refuted; never deleted | After S4 |
| 15 | P1 | One 30-minute conversation with one Floating Garden person: try Penumbra's four steps on one small, real disagreement, once | They agree to try it once | The first real pilot | M (social energy) | Thank them and stop; nothing is owed | A1 passed and you have people energy |
| 16 | C9, H6, H7 | Inside a P1 pilot: run the four steps; note which mechanisms helped; note any change at one member that showed up at another | The steps complete; mapped mechanisms help at least as much as unmapped ones | Penumbra's first human receipt; a bridge datapoint | M | The pilot ends at any step without consequence | P1 runs |
| 17 | C8 | Watch the homelab private domains (off by default, masked) for a month | Zero times you had to override a default to get work done | The privacy-dial defaults hold in daily use | S (passive) | Note any override and why; the defaults stay | Already running; look at a monthly beat |
| 18 | I1, I3 | Compare the timing entropy of your real shell or chat sessions against a scripted session | A threshold separates them with no overlap across 10 sessions each | RFC 001 open question 2 answered for one person | M | RFC stays draft | PoL is picked back up |
| 19 | I4 | On paper: write the recovery ceremony and try it against lost, stolen and incapacitated-holder cases | Each case recovers without you personally | The PET's highest-leverage gap closed on paper | S | Stays an open gap, stated plainly | Before any PET build |
| 20 | H2–H5 | Motion capture, EMG or force plates (H5 maybe by phone, after A2) | Per the predictions' own timing windows | Harmony Layer 1 receipts | L | The predictions stay testable claims; no governance claim rests on them | Purchases resume, or access to a gait/biomechanics lab |
| 21 | C10 | Review by someone qualified in US law | The mappings hold | Overlay usable beyond paper | L | Never used outside paper until then | A pilot touches money or voting |
| 22 | I5, I6, H8, L2, L4 | Each is gated on an earlier result | Per each doc's own gate | Per doc | L | Stay parked | I1+I2 pass (I5/I6); FAITHH back on (H8); L1 passes (L2); Phase 2 gate met (L4) |

**No experiment, on purpose:**

- **F1** is the stated unprovable assumption. F2, S8 and A1 refine it; nothing proves it.
- **P2** is a format example, not a claim.
