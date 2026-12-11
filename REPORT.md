# REPORT — `1agentSystem_1.0`

The one-agent harness this repository is. Built by campaign 2 (v2),
`08.2026/08.22/1agent-migration-build-v2`, from the frozen architecture in that campaign's
`_artifacts/02_ARCHITECTURE_V2.md`, against the read-only reference oracle
`/home/david/fresh_system_rev1.1` at `01aa15c`, which was never modified and is still byte-clean.
Finished by campaign 3, `08.2026/08.23/1agent-finalize`, which made it startable, testable and
honestly measured.

**Read this line first.** This document previously said `dod-verdict: met` and `status: complete`
and mentioned neither the predecessor campaign's halted run nor its blocked segment. Both statements
were true of the predecessor's own Definition of done and both were read by everyone as something
much larger. What follows replaces them.

dod-verdict: not-met
procedural-status: campaign 3 (1agent-finalize) ran all six tasks to completion; campaign 2 (1agent-migration-build-v2) closed `Status: halted`, `25 done (25 verified [1 ruled]) · 1 blocked · 0 pending`, and this file never said so until now.

The verdict is computed clause by clause, never typed, in
`08.2026/08.23/1agent-finalize/Segments/_artifacts/06_VALIDATION.md`
`## The Definition of done, clause by clause` — 28 cells (13 prose, 15 fence), 27 met, one not.
The one unmet clause is `DOD-P08`. **The counts below are quoted from that artifact and are not
recomputed here**: two documents that compute the same number twice will disagree eventually.

---

## The procedural status, stated

- **Campaign 2 closed `Status: halted`.** Its tally was `25 done (25 verified [1 ruled]) · 1
  blocked · 0 pending`. One segment finished BLOCKED and its marker is on disk:
  `08.2026/08.22/1agent-migration-build-v2/Segments/5. The adjudication layer/Segment 4/SEGMENT4_BLOCKED.md`.
  It is not a Step-0 abort — every precondition passed and its own fence exits 0. It says BLOCKED
  because one defeat attempt SUCCEEDED: `residual-defeat: DA-18`, the full hand-forgery, below.
- **Campaign 2's `dod-verdict: met` was correct against campaign 2's own README** — and it sat
  beside 72 failing parity rows, `register-complete: no` and that blocked segment. A reader who
  took it to mean *everything passes* was reading something it never said.
- **Campaign 3 ran to completion**, six tasks, and computes `dod-verdict: not-met` against its own
  README. `not-met` you can check is worth more than `met` you cannot.
- **Three orchestrator rulings stand in campaign 3**, all on one predicate — `R-20260824T005433Z`
  (task 3 segment 1), `R-20260824T013908Z` (task 3 segment 2) and `R-20260824T022858Z` (task 3.a
  segment 1). Class: **broken instrument**. `adjudicate.sh:536` passed `--json-schema` a schema
  PATH where the flag takes the schema DOCUMENT, so `claude` v2.1.240 refused during argument
  validation, no session ever started and no `d13` block could be written. Task 3.a's repair and
  re-fires **made that predicate satisfiable again**. The rulings are recorded verbatim in
  `_artifacts/ORCHESTRATOR_RULINGS.md`.
- **Money, and two figures that must not be added together.** Campaign 3 spent **$68.66** on real
  `claude -p` invocations: **$29.09** on task 3 (ten gate invocations, every one refused at
  argument validation, no session started) and **$39.57** on task 3.a (ten costed re-fires). The
  **$104.33** some artifacts quote is the CUMULATIVE total and includes the predecessor campaign's
  **$35.67** of inline replays. Campaign 3's own spend is $68.66.

## The three defects this file under-advertised

### 1. The compaction contract re-establishes the register but never the body

`CLAUDE.md`'s `## Compaction contract` obliges the agent, when the `PostCompact` sentinel is newer
than `runtime/07_inline/reestablish.stamp`, to *"re-read the canonical state, re-read the register,
then write the stamp"*. **It does not name the operating body.** Measured across all five arms of
the predecessor's compaction proof: on the far side the agent re-read
`agents/main/inline_clauses.json` and the canonical state, and re-read
`agents/prompts/lead/lead.txt`, `agents/prompts/lead/refs/lead.md` and
`agents/prompts/lead/refs/INDEX.md` in **none** of them.

**The numbers, re-measured on this tree today** — not the predecessor's, because campaign 3's task 1
changed files inside the resident set and both figures moved:

| resident-set file | bytes | re-established after a boundary by |
|---|---|---|
| `CLAUDE.md` | 15792 | the platform, which re-injects it every fire |
| `agents/main/inline_clauses.json` | 13374 | the compaction clause, which names it |
| `agents/prompts/lead/lead.txt` | 859 | **nothing** |
| `agents/prompts/lead/refs/lead.md` | 10025 | **nothing** |
| `agents/prompts/lead/refs/INDEX.md` | 1482 | **nothing** |

The resident set is **41532** bytes (`runtime/07_inline/budget.json`, `resident_bytes`, re-derived
from the probe results it names). The loader, the body and the index total **12366** bytes —
**29.8 %** of it — and are re-established by nothing. The predecessor quoted the same 12366 bytes
against a **45005**-byte resident set, i.e. 27 %; the share ROSE because the set shrank, not because
the gap did. `[IL-BODY]`, `[IL-LOADER]` and `[IL-INDEX]` are recorded `not-exercised` on the far
side rather than `discharged`, and the body's own rule — *"read this body IN FULL at the start of
EVERY fire"* — has no answer for a continuation that is not a new fire.

**What closes it:** add the body and the index to the re-establishment list in `## Compaction
contract`, or — cheaper in bytes, and `CLAUDE.md` has only 8 bytes of headroom under its own
declared cap — make the stamp record the body's `BODY-VERSION` token, so a re-establishment that
skipped the body is visible to `agents/main/detectors/reestablish_check.py`. Then re-run both arms
and record the new far-side lines. **It is open.**

### 2. `partial-loss: B04d` — the item that, if ignored, prevents a run finishing

partial-loss: B04d — one function inside `B04d` does not survive the collapse intact: the
countersignature that lets a spec-authored `data_absent` `BLOCKED_BY_SOURCE` row become terminal.
`final_reconcile.py:2323` fixes `COUNTERSIGN_ACTORS = ("supervisor","watchdog")` as a closed tuple
consumed at `:2495`. **With one agent no actor may countersign**, so `classify_row` returns
`PENDING`, `_row_is_terminal` refuses it, and `compute_ledger_clean` returns `False` —
`ledger_clean`, and with it `decision: D10`'s FINISHED state, **becomes unreachable for any run
needing that terminal**. The predecessor's own loss register calls `B04d` *"the item this
campaign's own record calls the one that, if ignored, prevents a run finishing."*

partial-loss: B04f — the same class, and it is named here beside it rather than left to luck: a
shipped paper-agnostic grader has a bounded metric-and-transform vocabulary and a run can no longer
widen it, so a paper needing a comparison metric or an axis transform outside the shipped set has
no legal way to add one, where before the run authored the grader and could.

**Why you have probably never seen them.** They were nearly invisible to the loss sweep's own
grammar. The predecessor's `_artifacts/08_LOSS_REGISTER.md` `## The sweep` records it: *"`partial-loss:`
is not a tier-1 pattern, and the hyphen before `loss` defeats the standalone-word test that tier-2
uses"*. Both rows carry a `loss_reason` and a `decision_needed` while NOT being `carrier: loss`
rows, so neither tier matched them; they reached the register only through `DEF-11` and `DEF-10`,
which happen to cite them. **That is luck, not design.** Any future sweep must add `^partial-loss:`
to its tier-1 pattern list.

### 3. Two consumers do not know a status token this harness now emits

Campaign 3 task 6 implemented the user's decision to re-open the W-slots:
`agents/communications/scripts/watchdog_monitor.sh` now emits `W05=RESERVED`, `W08=RESERVED` and
`W12=RESERVED` on the digest vector, each quoting the reference's own retirement reason, and `W18`
became a real check over the recorded pre-launch run. The battery documents the fifth token in its
own header, counts it in its own summary, and its exit code is unchanged both with and without
`--strict`. **Two consumers cannot read it**: `_groundwork/08_audit/probes/naive_probe.py`'s
`parse_status()` accepts only `PASS|WARN|FAIL|SKIP`, and `scripts/check.sh` scores an unknown token
as `ERROR` — moving that suite's exit code from 1 to 3. Both were outside task 6 segment 2's write
scope and are reported rather than repaired. Details and measurements:
`_artifacts/06_VALIDATION.md` `## The W-slots`.

---

## What campaign 3 changed, and where the evidence is

| task | what it did | the cell that says so | artifact |
|---|---|---|---|
| 1. Make it startable and commit it | fixed the dangling resident-set pointers, built `agents/docs/`, committed the whole build | `committed: f128304b158f04190700dcf0ae2a3d409783ebbd` (1783 files) · `0` `dangling:` lines | `_artifacts/01_STARTABLE.md` |
| 2. The startup gate and the aggregate runner | built `scripts/startup_check.sh` (the pre-launch gate, rulings as DATA in `scripts/startup_owners.json`) and `scripts/check.sh` (the whole surface in one command) | `suite: members=94 … exit=1` at the time; **98 members, exit 3** on the re-run below | `_artifacts/02_TEST_SURFACE.md` |
| 3. Fire the `claude -p` channel for real | ten real invocations, network authorized, $29.09 | `channel: loss` | `_artifacts/03_CHANNEL_PROOF.md` |
| 3.a. Repair the channel and re-fire | repaired the `--json-schema` defect the rulings name, ten costed re-fires, $39.57 | `channel-final: loss` | `_artifacts/03a_CHANNEL_REPAIR.md` |
| 4. Attempt the DA-18 close | four materially different routes, each built and measured | `da18: proved-unclosable` (4 `route:` lines) | `_artifacts/04_DA18.md` |
| 5. Performance capture and instrumentation | control-arm baseline as data, 17 falsifiable criteria, three emitters shipped | `treatment-arm: absent` | `_artifacts/05_PERFORMANCE.md` |
| 6. Pass 3, parity re-baseline, honest report | the genuine pass 3, the parity re-baseline, the W-slots, this rewrite | the three `naive-count:` lines, `dod-verdict: not-met` | `_artifacts/06_VALIDATION.md` |

*(`_artifacts/` in this table is `08.2026/08.23/1agent-finalize/Segments/_artifacts/`.)*

**The measured counts, quoted from `_artifacts/06_VALIDATION.md` and not recomputed here.**

- **The genuine pass 3** — all three roots (both naive arms and the built tree) re-measured in one
  run by one instrument: `bit = 297 · failed-to-fail = 18 · not-runnable = 9`. Pass 1 was
  `279 / 21 / 24`, pass 2 was `300 / 0 / 24`. **15 of the 24 `not-runnable` rows converted, every
  one of them to `failed-to-fail`.** That is not a regression: tasks 1 and 2 built the artifacts
  those clauses name, the rows went live, and the measurement is that **both naive arms carry
  those files too**. `failed-to-fail` means *the test is defective*, not the system.
- **The parity re-baseline** — `pass = 263 · fail = 61 · not-runnable = 0` over 324 rows, against
  the predecessor's `252 / 72 / 0`, in seven causes, one of which the predecessor never had. Task 6
  segment 2's own W-slot change then moved it to `261 / 63`; both figures and the three rows that
  moved are named in the artifact.
- **The fourth count nobody reports** — `required-drops: 40`, rows on which
  `gate.accepts_legal_row` is a `required` clause the control does not satisfy, so it is dropped and
  is neither pass nor fail. 31 of those 40 rows are graded `pass`. Three published numbers exist for
  this one phenomenon (32, thirty-two, 40); the artifact derives it live and states the definition
  it counted under.
- **Retirements: zero.** No parity clause was retired or re-worded. The reason is measured, not
  asserted: the clauses that decide these failures are admitted from a row's IDENTITY, not from its
  test text, so the only sanctioned amendment channel cannot reach them. The experiment that shows
  it is kept beside the artifact.

## What is still true, and still not

- **One agent.** `lead` is the only session actor (`agents/roster.json`). No worker, supervisor or
  watchdog terminal. The two LLM roles measured to be load-bearing survive as harness-invoked
  ADJUDICATIONS, never terminals: `verdict_adjudication` and `claim_audit`.
- **A script spine** — `agents/communications/scripts/`, the locked append-only appenders, the
  acceptance engines, the comms battery, and `layout.env` as the only file that spells the reports
  path. The `script` carrier is CLOSED by set equality: **206 of 206 rows claimed, 0 unclaimed**
  (`_groundwork/08_audit/coverage.json`) — 205 before task 6 moved `W18` onto a script carrier.
- **The countersign rule, unconditionally.** A promotable claim carrying no VALID countersigning
  adjudication row is REFUSED at exit 7. No environment variable disables it.
- **A launcher** — `scripts/harness_watch.sh`, the out-of-session cessation clock, which resolves
  the roster LIVE and treats an empty matched actor set as an ALERT rather than health.
- **A startable tree.** `scripts/startup_check.sh` exits 0 with `STARTUP_CHECK: safe` and prints
  the launch command read live out of `agents/docs/WORKFLOW.md`. `RUNBOOK.md` is the long form.
- **`residual-defeat: DA-18` is still open and is now `proved-unclosable`.** A caller with a shell
  and direct write access to the reports tree can hand-write the receipt, the adjudication event and
  the adjudication row, and `append_claim.sh` accepts the promotable claim at exit 0. Four routes
  were built and measured in task 4; the closest, an external append-only allocator, holds against a
  naive forgery and falls to a root-escalated one. The honest claim is *a promotable claim cannot be
  filed by a caller that USES the harness*.
- **The cessation clock is DELIVERED, NOT ARMED.** `install_clock.sh --check` exits 1 on this tree:
  no timer enabled, no crontab line. Nothing fires the escalation unattended until a human installs
  it.
- **`treatment-arm: absent`.** There is no performance comparison of any kind: no throughput
  result, no billing figure, no tested prediction. A baseline exists as data and 17 criteria are
  written down with their falsifiers.
- **The performance emitter IS wired into the fire path, and the wiring is now proved.** This bullet
  used to read *"The performance emitter is not wired into the fire path … nothing in `agents/`,
  `scripts/`, `.claude/`, `CLAUDE.md` or `RUNBOOK.md` invokes them … the single unmet
  Definition-of-done clause"*. **That was stale and the tree contradicted it.**
  `agents/adjudicators/bin/adjudicate.sh:969` carries `# ---- DOD-P08: THE ONE COSTED SPAWN IS
  METERED.` and the `exec` dispatch prepends `scripts/perf/fire_meter.sh --id … --label … --stream
  … --` to the child's argv, spliced INSIDE the launcher's own `--` separator so the metered command
  runs inside the jail. Measured end to end against this tree by
  `Segments/4. E03 answered, the rename bypass registered, residuals wired/tools/dodp08_check.sh`,
  17 of 17 checks, exit 0: both selftests pass (`fire_meter.sh --selftest` 17 checks,
  `perf_rollup.py --selftest` 18 checks); one adjudication fired through `--dispatch exec` against a
  throwaway copy with a stub `claude` writes a `fire.meta`, and the meter is the child's own parent
  process carrying the gate's `--id/--label/--stream`; and the exit recorded by both `fire.meta` and
  the receipt's `d13.process_exit` equals the stub's chosen return code, so the meter is
  RC-transparent and cannot move a verdict. **The metering is FAIL-OPEN BY CONTRACT** — the guard is
  `if meter and os.access(meter, os.X_OK) and fire_dir:` — so the negative control, the same fire
  with the executable bit cleared, still runs and writes no `fire.meta` at all; the check
  distinguishes the two arms and returns non-zero on the unmetered one. **What is still open is the
  PROOF PATH, not the wiring:** `scripts/check_members.json` and `scripts/check.sh` carry zero `perf`
  references so nothing exercises the emitter in the aggregate battery, `fire_meter_proof.json` —
  which `adjudicate.sh`'s own comment cites as the proof — does not exist anywhere in this tree,
  there is no `runtime/perf/`, and `perf_baseline.json`'s pinned sha256 for `perf_rollup.py`,
  `fire_meter.sh` and `rejection_tripwire.py` no longer match the files on disk. Those four are
  registered as residuals rather than papered over, and `perf_baseline.json` is deliberately NOT
  re-pinned: re-taking a record to match the bytes it was supposed to police is the defect class this
  campaign exists to correct.
- **`compaction-proof: loss`** — the durable channel discharged after all 32 measured boundaries,
  but the negative control discharged too, so the test could not discriminate. It means *untested
  by this test*, not that the duty failed.
- **Nine reference capability FAMILIES were never testable** — none has an `inventory.json` id, so
  no carrier, no parity row and no audit row ever bound on any of them.

## Open decisions — `register-complete: no`

Eight `decision_needed` entries stand in `LOSSES.md`. **None was ruled by any campaign**, and none
can be closed by another build step. They are listed with their sources in `_artifacts/06_VALIDATION.md`
`## What this campaign cannot close`; in brief:

1. **`W05` / `W08` / `W12` — ratify or reverse the default now taken.** The tokens are emitted; the
   question is whether keeping them (branch a) is the answer, rather than dropping the id (b) or
   re-opening the slot (c).
2. **`W18` — ratify or reverse branch (c), which campaign 3 took.** Its loss row's retirement is
   withdrawn IN PART and it now carries a real check; the `loss_reason` was kept in full with the
   withdrawal appended, so the premise is still auditable.
3. **`CONTESTED-ROW-NINE-OR-THIRTEEN`** — widen the re-carry set to thirteen, hold at nine, or
   re-derive it.
4. **`D15-SURFACING-HALF`** — give the surfacing half an `inventory.json` id, or track it outside
   `mapping.json` and discharge D15 by register entry.
5. **`DEF-10`** — fix the shipped metric/transform vocabulary's extent and the procedure for a paper
   that needs one outside it. This is the human half of `partial-loss: B04f`.
6. **`DEF-22`** — supply the `tol_policy` magnitude bound.
7. **And, though it is not a `decision_needed` row: `B04d`'s question.** Who may countersign a
   `data_absent` record in a one-agent system? Until that is answered, no run needing that terminal
   can reach FINISHED.

Two more items need a human but are not register entries: **install the cessation clock**
(`install_clock.sh --route systemd`, then `loginctl enable-linger`, then `--check` must answer 0),
and **decide whether the adjudication layer's threat model includes a parent that writes the reports
tree directly** — if it does, the appenders' allocation has to move outside that parent's write
reach, and no in-process secret in a single-agent harness can substitute.

## Where the evidence is

| Question | Document |
|---|---|
| Did the Definition of done hold, clause by clause? | `08.23/1agent-finalize/Segments/_artifacts/06_VALIDATION.md` |
| What is the tree actually measured to be? | same, `## The pass 3` and `## The parity re-baseline` |
| Why were no clauses retired? | same, `## Retired and re-worded clauses` |
| What can a human still not have decided for them? | same, `## What this campaign cannot close` |
| Was the `claude -p` channel exercised, and what happened? | `08.23/…/_artifacts/03_CHANNEL_PROOF.md`, `03a_CHANNEL_REPAIR.md` |
| Can the adjudication layer be defeated? | `08.23/…/_artifacts/04_DA18.md`; `08.22/…/_artifacts/05_ADJUDICATION_CONTRACT.md` `## Residual risk` |
| What does performance mean here, and what is not established? | `08.23/…/_artifacts/05_PERFORMANCE.md` `## What this does not establish` |
| Did the built system reproduce the logged incidents? | `08.22/…/_artifacts/09_REPLAY_PROOF.md` |
| What was lost, and who has to decide? | `LOSSES.md`; `08.22/…/_artifacts/08_LOSS_REGISTER.md` |
| What survives a compaction boundary? | `08.22/…/_artifacts/07_INLINE_CONTRACT.md`, `runtime/07_inline/compaction_proof.json` |
| Which segment closed BLOCKED, and why? | `08.22/…/Segments/5. The adjudication layer/Segment 4/SEGMENT4_BLOCKED.md` |

---

## Correction — 2026-08-24, post-campaign independent verification

An independent verifier that ran none of the segments reviewed this document and found two
defects. Both are corrected here rather than by silently editing the text above, so the record of
what was originally written survives.

**1. The $29.09 was misattributed.** This document credited it to "ten real invocations" of the
`claude -p` channel in task 3. That is wrong, and self-contradictory with the same document's own
statement that those fires started no session. The correct attribution, from
`_artifacts/03_CHANNEL_PROOF.md`:

- The **ten gate fires** of task 3 cost **$0.00** and started **no session** — every one was refused
  at argument validation by the `--json-schema`-takes-a-path defect. Its own cell reads
  `spend: 0 USD | fires=10 | costed=0 | uncosted=10`.
- The **$29.0917490** belongs to **nine channel-diagnostic invocations** (one in Segment 1 at
  $2.8233125, eight in Segment 2 at $26.2684365) which did start sessions and did return output.
- Task 3.a's **ten real re-fires** cost **$39.5705**.
- Campaign total **$68.6622** — unchanged and independently re-verified: all nine diagnostic session
  ids and all ten re-fire session ids exist as transcripts under `~/.claude/projects/`, and their
  recorded `total_cost_usd` values sum to those figures exactly.

**2. The build was left uncommitted, and this document did not say so.** At the time of
verification `git status --porcelain -uall` returned 18 entries, none gitignored — including
`scripts/check.sh`, `scripts/startup_check.sh`, `RUNBOOK.md`, `perf_baseline.json`, the task-3.a
adjudication repair and the task-6 W-slot work. Only tasks 1 and 4 had committed
(`f128304b`, `ab2229a`). **This is the same failure this campaign's own README held against its
predecessor**, repeated silently.

Corrected: the remainder is committed as **`15a5b91`**, and `git status --porcelain -uall` now
returns **0** lines. The verifier's point stands on the record — the omission was real, and it was
found by review rather than by the campaign noticing it.

**Also noted by the verifier, not corrected because neither is false:**

- `DOD-P06` cites "32 `required` drops" while the campaign measured **40**, derived live with its
  definition stated on the line. Three published values exist for one phenomenon (32, thirty-two, 40);
  the measured one is 40.
- `DOD-P07` ("every retired parity clause carries its justification") is **vacuously** met, because
  retirements were zero. That is graded by a standard this harness explicitly refuses elsewhere —
  `decision: D16`, *an empty MATCHED set is SKIP-with-reason and never PASS*. Recorded rather than
  re-graded, since the clause as written is satisfied.
- `scripts/check.sh` runs **98** members, not the 94 quoted in some earlier task briefs; the
  campaign's own final figure of 98 is the correct one.
---

## Correction — 2026-08-24, task 4: `partial-loss: B04d` re-measured, and the claim it rests on

Campaign `1agent-first-run` task 4 set out to port the countersignature this document calls a
partial loss. It could not: **the defect is not in this tree.** As with the block above, the
correction is appended rather than edited into the text, so what was originally written survives.

**1. The symbol this document names does not exist in the built file.** `### 2.` above states:

> `final_reconcile.py:2323` fixes `COUNTERSIGN_ACTORS = ("supervisor","watchdog")` as a closed tuple
> consumed at `:2495`. **With one agent no actor may countersign**, so `classify_row` returns
> `PENDING`, `_row_is_terminal` refuses it, and `compute_ledger_clean` returns `False` —
> `ledger_clean`, and with it `decision: D10`'s FINISHED state, **becomes unreachable for any run
> needing that terminal**.

Measured on this tree: **`grep -n 'COUNTERSIGN_ACTORS' agents/communications/scripts/final_reconcile.py`
exits 1 and prints nothing.** The symbol is absent. What the file carries instead, re-derived by name
rather than by line number:

- `COUNTERSIGN_CLASS = "adjudication"` at **`:2399`** — the closed set is resolved from the roster
  **by class**, never from an actor literal (`decision: D16`). The design note at `:381-383` says so
  in the file's own words: the roster *"is the one place an actor name is written down"*, and
  `COUNTERSIGN_CLASS` *"resolves the countersign closed set through it rather than through a literal
  actor tuple"*.
- `countersign_closed_set()` at **`:2668`**, which returns the matched set of roster actors in that
  class **minus the party under check**, and publishes what it matched.
- Two typed refusals, both live: `countersignature_actor_is_the_party_under_check` at **`:2752`**
  and `countersignature_no_independent_role_in_roster` at **`:2701`**, plus the ledger rail
  `countersignature_orphan_no_ledger_event` at **`:2801`**.
- Measured against the shipped `agents/roster.json`: the `adjudication` class holds
  `['verdict_adjudication', 'claim_audit']`, so against a party under check of `lead` the closed set
  has size **2**, not 0.

**Both anchors this document cites are correct — of a different tree.** `:2323` and `:2495` resolve
exactly as written in `/home/david/fresh_system_rev1.1` @ `01aa15c`, the read-only reference oracle:
`COUNTERSIGN_ACTORS = ("supervisor", "watchdog")` and `if sig.get("actor") not in COUNTERSIGN_ACTORS:`.
Campaign 2 ported the rule to a class when it built this tree, and this paragraph describes the
reference it was ported from. The line numbers are the tell: they were never re-derived against the
build.

**2. The property was proved end to end, not merely argued.** Seven fixture arms were built and run
against the shipped engine (sha256 `a4542367…`), each through `read_repo()` so the value was read off
the object the engine builds rather than returned by a call made for the purpose, and every arm was
reproduced cell-for-cell under both `/usr/bin/python3` and the tree's own `.venv` interpreter. The
campaign's ruling, carried here verbatim so this document and that record cannot drift apart:

    ledger-clean-reachable: yes
    rails-intact: yes

The arms behind it, named so a reader who disagrees knows where to look:

- **`reachable_distinct_adjudicator_terminal`** — two census panels, each with its own spec-authored
  `data_absent` / `BLOCKED_BY_SOURCE` record, each countersigned by `verdict_adjudication` with the
  adjudication event behind it. Result: both rows terminal, `ledger_clean` **`True`** with an
  **empty** reasons list, `run_state` **`FINISHED`**, signer `!=` party under check, ledger-backed.
- **`unsigned_same_fixture_without_the_signature`** — the identical fixture with only the signature
  removed reads `False`. The signature is load-bearing.
- **`self_countersign_by_the_party_under_check`** — **the refusal still bites.** A signature by
  `lead` over `lead` is refused with `countersignature_actor_is_the_party_under_check`, the rows stay
  `PENDING`, and `ledger_clean` is `False` — **even with a ledger event deliberately written behind
  the signature**, so it was the party-under-check rail and not the orphan rail that refused it.
- **`no_independent_role_class_matched_nothing`** and **`no_independent_role_emptied_by_the_exclusion`**
  — a roster with no distinct adjudication actor refuses the whole path (`n_closed_set = 0`) with the
  signature sitting unread on disk, rather than passing vacuously.
- **`orphan_countersign_file_with_no_ledger_event`** and **`empty_row_set_zero_rows_is_not_clean`** —
  a countersign file with no event behind it is refused, and zero rows is not a clean ledger
  (`empty_row_set=0_rows`). `all()` over an empty set is not a measurement.

**So the conclusion above is withdrawn on this tree**: `ledger_clean`, and with it `decision: D10`'s
FINISHED state, is **reachable under one agent**, and it is reachable without weakening anything —
the self-countersign is still refused. `## Open decisions` item 7 asks *"Who may countersign a
`data_absent` record in a one-agent system?"* and states that until it is answered *"no run needing
that terminal can reach FINISHED."* **It is answered, by the build itself:** any roster actor in the
`adjudication` class other than the party under check — as shipped, `verdict_adjudication` or
`claim_audit`. The item is left standing above rather than edited; this block is the answer to it.

**What this does not say.** Reachable is not reached. The terminal being computable says nothing
about the census producing panels, the exit checks, or the phase loop terminating; every arm above
ran on synthetic fixtures. Whether a real run produces rows that need this terminal is the smoke
run's measurement, not this one's.

**Also noted by task 4, not corrected because none of it is false:**

- **The two ledger-event predicates disagree, and the docstring says they do not.**
  `final_reconcile.py:2521`'s `_adjudication_event_index` describes `countersign.py` condition 4 as
  *"the same condition on this engine's signature path"*. Measured over identical `events.jsonl`
  streams, it is not: the index requires two properties of an event and joins on `<actor>|panel_id`,
  while `countersign.py`'s `_ledger_event_check` requires nine — including a `prompt_sha256` the
  engine's own fixture writer never emits, and a DA-18 allocator token — and joins on the **claim
  id**. **No single event satisfies both.** The two guard different objects, so the different subject
  binding is defensible; *"the same condition"* is not. Neither file was edited. It is recorded here
  because the first real adjudication event a fire files will meet it.
- **Two rails were not exercised.** `countersignature_spec_sha_moved` could not fire, because a
  repo-path row's `provenance.panel_spec.spec_sha` was `None` on every fixture and the guard reads
  `if spec_sha and ...`. And `countersign_closed_set`'s `source` field is a fixed literal
  (`agents/roster.json:classes.adjudication`) even when a fixture roster answered through
  `FS_ROSTER`, so the published record alone cannot tell an auditor which roster was read. Both are
  limits on the evidence's legibility, not defects in the rule.
- **`partial-loss: B04f`, named beside `B04d` above, is untouched by this.** Only the `B04d` half was
  re-measured; the grader's bounded metric-and-transform vocabulary is a separate item and remains
  open, as does `DEF-10`.

**Where the evidence is:** `08.24/1agent-first-run/Segments/_artifacts/04_COUNTERSIGN.md` (the seven
`case:` lines, the `rule:` lines re-derived by name, and `## The ruling`) and its machine-readable
mirror `04_cases.json`, which carries the engine's own record for every arm verbatim.

---

## Correction — 2026-08-24, task 4: the resident-set total, re-measured

`### 1.` above states that **"The resident set is 41532 bytes"** and tabulates `CLAUDE.md` at
**15792** bytes. Both were correct when written and are now superseded — twice, by measurements this
document predates.

A live re-sum with `os.path.getsize` over `runtime/07_inline/budget.json`'s own `resident_files`
measures the set at **40866 bytes**:

| resident-set file | bytes quoted above | bytes measured today |
|---|---|---|
| `CLAUDE.md` | 15792 | **15126** |
| `agents/main/inline_clauses.json` | 13374 | 13374 |
| `agents/prompts/lead/lead.txt` | 859 | 859 |
| `agents/prompts/lead/refs/lead.md` | 10025 | 10025 |
| `agents/prompts/lead/refs/INDEX.md` | 1482 | 1482 |
| **total** | **41532** | **40866** |

The 666-byte move is all `CLAUDE.md`: campaign `1agent-first-run` task 1 registered the
paper-declaration model-layer slot and paid for it by de-padding two tables and compressing the
paragraph that restates the budget. `budget.json` was re-stamped at the time (`resident_restamp_2`),
and its own `historical_note` names this document's sentence as the one left quoting the previous
value and assigns the correction here. The earlier `45005 → 41532` move is recorded in the same file
as `resident_restamp`.

**The gap this section is actually about is unchanged, and slightly wider than stated.** The loader,
the body and the index still total **12366** bytes and are still re-established by **nothing** — that
figure did not move. Against the live total they are **30.3 %** of the resident set, not the 29.8 %
computed above against 41532, and not the predecessor's 27.5 % against 45005. The share keeps rising
because the set keeps shrinking while the un-re-established trio does not. **The defect stands
exactly as written; only its denominator moved.**

**The standing rule, from `budget.json` itself:** *"ALWAYS re-sum off disk. This number is a cache
and a cache can go stale again."* `scripts/perf/perf_rollup.py` emits `resident_set.drift_bytes` on
every run, so the next drift is data rather than folklore. `perf_baseline.json`'s
`PERF-RESIDENT-SET` evidence still quotes an earlier value; that is deliberately preserved captured
evidence, correct when captured, and is not corrected here.

## Correction — 2026-08-26, 1agent-first-run: the B04d symbol re-anchored, and the campaign's computed state

Campaign `1agent-first-run` — the fourth campaign against this tree, and the first one to run a
paper end to end — closes here. This block is **appended, not edited in**, for the reason the first
correction above already gives: *"the record of what was originally written survives."* Not one byte
above this heading is altered.

### 1. `COUNTERSIGN_ACTORS` — the correction re-anchored beneath its own last citation

The task-4 correction above — the one headed *Correction — 2026-08-24, task 4: `partial-loss: B04d`
re-measured, and the claim it rests on* — already establishes the substance, and it is not
repeated here: the symbol this document names is
absent from the built engine, both anchors it cites resolve exactly as written in the READ-ONLY
reference oracle `/home/david/fresh_system_rev1.1` @ `01aa15c` instead, and the property was proved
on seven executed fixture arms rather than argued. **That correction stands as written.**

**What it left open is placement, not substance.** Deriving the stale set mechanically at close-out —
the `COUNTERSIGN_*` assignment names in the built `agents/communications/scripts/final_reconcile.py`
subtracted from the `COUNTERSIGN_*` tokens cited anywhere in this file — leaves exactly one stale
symbol: `COUNTERSIGN_ACTORS`, cited at lines 92, 300, 306 and twice at 326, and assigned nowhere in
the build. The task-4 block's closing paragraph quotes that symbol once more at `:326`, *after* its
own naming of the built symbol at `:310` and `:313`. A reader who searches this file for its **last**
mention of the stale symbol therefore lands below every correction of it. This block supplies the
missing one, so that no citation of a symbol the build does not define is left uncorrected beneath it.

**What the built file actually carries**, re-derived by name at close-out and never by line number:
`COUNTERSIGN_CLASS = "adjudication"` at `:2399` and `COUNTERSIGN_FIELDS` at `:2397` — the only two
`COUNTERSIGN_*` assignments in the file — with `countersign_closed_set()` resolving the roster
**class** minus the party under check, never an actor literal. Campaign `1agent-first-run` task 4
measured the consequence instead of arguing it; its cells, quoted verbatim from
`_artifacts/04_COUNTERSIGN.md`:

    ledger-clean-reachable: yes
    rails-intact: yes
    dod-clause: met

Seven fixture arms were executed against the shipped engine; two of them decide the clause.
`reachable_distinct_adjudicator_terminal` measured `ledger_clean True` over a non-empty row set with
an **empty** reasons list, and `self_countersign_by_the_party_under_check` measured `valid false`
with the signing actor equal to the party under check and both rows left `PENDING`. **The terminal is
reachable under one agent, and the self-signature is still refused** — which is the whole of what the
campaign's Definition of done asks on this point, and both halves hold.

### 2. The campaign's state, computed rather than declared

Neither line below was typed. The Definition of done was **derived** clause by clause from the
campaign README — one clause per prose sentence of its `## Definition of done`, one per assertion
line of that section's own `verify` fence, **26 clauses in all** — and each clause carries a
re-runnable predicate whose **exit status IS the cell**. Every predicate was then re-executed against
a shadow world in which every campaign artifact exists and is **empty**, so that a predicate which
cannot fail is refused rather than believed; 24 of the 26 exit non-zero there, and the two that do
not are the two `git` lines that read the reference oracle and mention no campaign artifact at all.
The verdict is the conjunction of the cells. The comparison ruling was computed the same way, from
three conjuncts over the smoke run's measured state.

campaign-verdict: met | campaign=1agent-first-run | computed-in=/mnt/c/Users/david/Desktop/Folder/Latest_Backup/0. Workbench/00. Actions for CC/08.2026/08.24/1agent-first-run/Segments/_artifacts/07_VALIDATION.md
campaign-comparison: no-go | computed-in=/mnt/c/Users/david/Desktop/Folder/Latest_Backup/0. Workbench/00. Actions for CC/08.2026/08.24/1agent-first-run/Segments/_artifacts/07_VALIDATION.md

**These two lines do not contradict each other, and the distance between them is this campaign's main
result.** The Definition of done asks the smoke run to reach *"a computed `run_state`, `FINISHED` or
`RUNNING`, with its reasons named — a run that stopped and said why is a pass; a run that hung is
not."* The run reached `B17`, the last step of the bootstrap ladder, with all 25 steps `DONE`, and
the frozen engine computes `RUNNING` with **4** named reasons. That is a pass by the clause as
written. The **comparison** gate is stricter and asks for a terminal run — `FINISHED` with zero
reasons — before two arms may be raced; that conjunct fails, so the comparison is `no-go`. A harness
that provably runs a paper end to end is not yet a harness whose run has terminated.

The `dod-verdict:` line at the head of this document belongs to **campaign 3** and means what it
meant; it is untouched, and the two keys above are deliberately spelled differently so that neither
can be mistaken for it.

### 3. What this campaign did **not** close

The campaign README puts one thing **explicitly not in scope**, and the report says so here. **The
two-arm comparison was not run and is not closed by this campaign.** It is gated on the smoke run
reaching a terminal state, which it did not, and it belongs to a follow-on campaign that is staged
but unexecuted. Three things about it are now settled and should not be re-litigated:

- **The arms are not the forecast's arms.** What this system can be raced against is *our migrated
  one-agent harness versus a cheaply-fixed trio* — **not** the forecast's arm C. The forecast's own §7
  void clause applies, because this migration rewrote the actor body: `lead.md` is 10295 bytes and
  shares **zero** non-blank lines with the reference `worker.md`. The two arms are therefore recorded
  as *deviation-from-C* and *deviation-from-D*, named for what they are.
- **The sibling-arm mask must be closed before any arm runs**, and the route is settled: by the
  launch wrapper, from a runtime glob, over seven paths, each with an executed before/after
  visibility proof. The literal `case` inside `bwrap_launch.sh` masks only one of the four sibling
  arm trees, and closing it in place would mean writing inside a READ-ONLY tree.
- **The follow-on must re-clone its arms from the built tree.** During its last four fires the smoke
  run edited five harness surfaces — including the acceptance engine, the run-state engine and the
  frozen-prompt seal itself — so that run root's engines are no longer the engines the built tree
  ships, and the modified engine grades the same ledger `FINISHED` where the frozen one grades it
  `RUNNING`. The seals in this harness protect the ledgers, not the engines. Whether the instruments
  that grade a run should be write-protected against the actor they judge is a design question this
  campaign raises and does not answer.

Four dated `DEFERRED.md` entries, six `nodefect:` findings, and two disposition cells that did not
reach their affirmative value are enumerated one line each, with their evidence, under
`## What this campaign did not close` in `07_VALIDATION.md`. Two of those deferred entries are worth
naming here because they touch **this** tree rather than a run tree: the
`MODEL-LAYER BEGIN claim-proof-grammar` marker pair in `agents/communications/PROTOCOL.md` was
installed **by the run, inside the run tree** — measured at `PROTOCOL.md:107-114` there — and the
built tree at `/home/david/1agentSystem_1.0` still carries **no** such marker pair. Bootstrap step
B12 is closed where the run happened and open where this document lives.
