# RUNBOOK — what each check is, and what its failure actually MEANS

Two commands decide two different questions in this tree, and confusing them is the mistake
this document exists to prevent.

- **`scripts/startup_check.sh`** — *is it safe to START?* Seconds. Reads the tree, classifies
  what it finds, and answers in a closed vocabulary: `safe` / `unsafe` / `unmeasurable`.
- **`scripts/check.sh`** — *what does the whole surface say today?* Minutes. Runs every member
  of the live suite and reports each one individually.

A green gate and a non-zero suite are **not** a contradiction. The gate says the plumbing a
first fire needs is intact; the suite says what every battery, engine and guarantee in the tree
currently reports, including things that cannot be true until the loop has run at least once.
This tree is exactly that case today, and the sections below say which is which, line by line.

*Every number in this document was DERIVED from the live source named beside it when the
document was generated (`2026-08-24T00:06:58Z`); none is typed. Re-derive any of them with the command named in
its own section — `bash scripts/check.sh --list`, `bash scripts/startup_check.sh --json`,
`runtime/reports/check_results.json`.*

## Before you start

```bash
bash scripts/startup_check.sh          # seconds. The pre-launch gate.
bash scripts/startup_check.sh --require-clock   # ... and refuse to bless an unarmed clock
```

It runs **7** checks, each printing the size of the set it matched — the harness's own
`matched=` idiom, decision D16, whose rule is that *an empty MATCHED set is SKIP-with-reason and
never PASS*. It runs no battery, no engine selftest and no member of `check.sh`'s registry.

- **`resident_presence`** — every resident file `runtime/07_inline/budget.json` declares is present and non-empty. **HARD.**
- **`resident_caps`** — every per-file cap in that same file holds, and the resident total is inside `budget_bytes`. **HARD.**
- **`dangling_pointers`** — every path-shaped token in the resident set resolves. **HARD.** The token convention is the shipped one, imported from `check_doc_consistency.py` rather than re-typed.
- **`wiring`** — every executable the resident set names exists and is invocable. **HARD** for a missing carrier; a present carrier that has a shebang but no execute bit is a classified finding.
- **`clock`** — is a cessation-clock route armed? **STATED, advisory by default** — arming it writes outside this repository, so it is a human step. `--require-clock` promotes it to a hard stop.
- **`preflight`** — `preflight_check.sh`'s verdict, **CLASSIFIED against `scripts/startup_owners.json`, never echoed**. An UNDEFINED `FAIL` is the only preflight outcome that stops a launch.
- **`freshness`** — is `check.sh`'s recorded reading still true of this tree? **STATED.** A stale reading contributes nothing — not a pass, not a fail.

**The three verdicts, and what to do about each.**

| last line | exit | what it means | what you do |
|---|---|---|---|
| `STARTUP_CHECK: safe` | `0` | every hard check passed; every advisory finding is stated above it | launch — the gate prints the launch command itself, read live out of `agents/docs/WORKFLOW.md` |
| `STARTUP_CHECK: unsafe` | `1` | a hard check failed, or preflight raised a `FAIL` no ruling recognises | read the `check <id>:` line that says `FAIL`, and the `undefined [...]` lines under it. Fix the tree. Do **not** add a ruling to make the line go away unless you can name its owner and quote evidence |
| `STARTUP_CHECK: unsafe` | `4` | `--require-clock` was given and no route is armed | run `bash scripts/launcher/install_clock.sh --route systemd` (or `--route cron`); `docs/SETUP.md` is the runbook |
| `STARTUP_CHECK: unmeasurable` | `3` | a hard source is absent or unreadable, or every matched set is empty | the **instrument** is broken, not (necessarily) the tree. Read the `could-not-measure:` lines. This is never reported as safe |

Exit codes, read out of the script's own column-0 `# Exit codes:` header by the shipped parser
(`finalize.py`'s `read_exit_code_map`):

- **`0`** — safe to start: every hard check passed, and every advisory finding is STATED rather than swallowed
- **`1`** — NOT safe: >=1 hard check failed, or preflight raised a FAIL that the ruling table does not recognise
- **`2`** — usage
- **`3`** — the gate could not MEASURE: a hard source is absent or unreadable, or every matched set is empty — never reported as safe, and deliberately distinct from 1, because a failed CHECK and a BROKEN INSTRUMENT are different answers
- **`4`** — --require-clock was given and no clock route is armed

**Why the ruling table is DATA and not a `case` statement.** `scripts/startup_owners.json`
carries `default_disposition: undefined`, so a failure text that matches no ruling **stops the
launch**. That is what makes this layer an interpretation rather than an echo: a new failure
cannot silently inherit an old excuse. Every ruling carries an `owner`, an `evidence_path` and
an `evidence_quote` that the gate re-reads off disk at run time — a ruling whose quote is no
longer in the file it cites is REFUSED, not trusted. So is any ruling whose `match` is a blanket
pattern. Both refusals print as `ruling-refused:` lines and amnesty nothing.

A ruling may dispose of preflight, of the clock, and of a `not-executable:` wiring finding. It
may **never** downgrade a missing resident file, a breached cap, a missing carrier or a dangling
pointer; for those it only annotates the line with its owner. A gate whose ruling table can
excuse a missing resident file is an echo again.

## The full suite

```bash
bash scripts/check.sh                  # the whole live surface, one command
bash scripts/check.sh --list           # the derived member ids, running nothing
bash scripts/check.sh --only id[,id]   # a partial reading (writes check_results.partial.json)
```

`scripts/check.sh` expands its members LIVE from six registries — the two batteries' own
`--list` output, the conformance manifest, each engine's own `--help`, `run_guarantees.py`'s
docstring, and `scripts/check_members.json` — so a member that vanishes from its registry
vanishes from the suite and the vacuity guard says so. **No count is typed in it.** The reading
it wrote to `runtime/reports/check_results.json` derives **94** members
(**75** gating / **19** informational) and reports
**PASS=37 · WARN=5 · FAIL=8 · SKIP=43 · ERROR=1**, exit **1**.

Its exit-code contract, again read out of its own header by the shipped parser:

- **`0`** — every gating member PASSed (SKIPs recorded and reported, never counted as passes)
- **`1`** — >=1 gating member FAILed
- **`2`** — usage
- **`3`** — >=1 gating member could not be MEASURED (ERROR: timeout, crash, or a documented internal error) — a broken battery, deliberately distinct from 1
- **`4`** — vacuity refusal: a member registry expanded empty, or fewer members ran than were derived, or every gating member SKIPped so nothing was measured at all — in each case the suite could not have measured what it reports

**Roughly how long.** The recorded whole-suite wall-clock is **49.4 s** on one core with no
parallelism. The engine selftests dominate it:

- `engine/figure_agreement:agree` — 16.2 s
- `engine/final_reconcile` — 13.7 s
- `engine/figure_agreement:digitize` — 5.0 s
- `engine/finalize` — 1.6 s

Both batteries together are about two seconds of that. The pre-launch gate's own measured
wall-clock is **1.09 s**, which is the whole reason it is a separate program: 49 s is not a
pre-launch gate.

**The suite's exit is not the gate's verdict, and neither speaks for the other.** Today the
suite exits non-zero while the gate exits `0`. That is the honest reading of this tree: the
failures the suite reports are engine selftests broken by one environmental fact, guarantees
that cannot be proved over an empty ledger, and one hook that a later task ships — none of them
a reason a first fire cannot start. Each one has its own row below.

## Known, owned absences

An absence is *known and owned* when someone is named who can close it and the reason is
written down where it can be re-read. An absence with no named owner is not owned — it is just
an absence, and this tree's gate treats it as `undefined` and stops.

Each entry below is one ruling in `scripts/startup_owners.json`. The gate re-reads every quote
off disk on every run; if one stops matching, the ruling is refused and the absence goes back to
stopping the launch.

### `preflight-skip-requirements-prebootstrap` — expected-prebootstrap

**Source:** `preflight_check.sh`. **Matches:** `^SKIP requirements: pre-bootstrap`.

**Owner:** the bootstrap phase — agents/docs/BOOTSTRAP.md step B04a, executed by the lead on its first fire

model/requirements.txt cannot exist before the model layer does; check 5's own branch calls that absent-by-design and turns it back into a real FAIL the moment model/reference/CONSTRAINTS.md exists, so the SKIP is the pre-bootstrap state reporting itself and not a check quietly dropped.

**Evidence** — `agents/communications/scripts/preflight_check.sh`, which says: *"pre-bootstrap: absent by design — the launch gate below owns that verdict"*

### `preflight-skip-frozen-pin-prebootstrap` — expected-prebootstrap

**Source:** `preflight_check.sh`. **Matches:** `^SKIP frozen pin: pre-bootstrap`.

**Owner:** the bootstrap phase — agents/docs/BOOTSTRAP.md step B13, which seals the pin data

check_frozen_pin.py is installed but there is no sealed pin DATA and no model layer to pin, and its own header hands that decision to the caller rather than to the exit code; a PASS here before bootstrap would be a check passing over an empty set, which this tree's D16 rule forbids.

**Evidence** — `agents/communications/scripts/check_frozen_pin.py`, which says: *"the caller decides whether that is a legitimate"*

### `preflight-info-llm-tier-escalation-off` — known-owned-absence

**Source:** `preflight_check.sh`. **Matches:** `^INFO llm-tier: escalation OFF`.

**Owner:** a human decision — create runtime/reports/.SUBAGENTS_ON when delegation is wanted; nothing in the harness may create it

the consent token is absent, so subagent escalation is OFF and delegation_unavailable is a DECLARED run state rather than a silent fallback; fail-closed is the correct default here, so the absence is a posture and not a defect.

**Evidence** — `agents/communications/scripts/preflight_check.sh`, which says: *"delegation_unavailable is a RUN STATE, not a silent fallback: decision: D18"*

### `clock-delivered-not-armed` — known-owned-absence

**Source:** `clock`. **Matches:** `^install_clock: NOT ARMED`.

**Owner:** a human — scripts/launcher/install_clock.sh --route systemd|cron, with docs/SETUP.md as its runbook

arming the cessation clock writes into ~/.config/systemd/user or the user crontab, which no segment of the building campaign could touch, so the carrier ships DELIVERED and UNARMED by construction; --check exists precisely so the absence is asked about instead of assumed, and an unarmed clock costs out-of-session liveness alerting, never the ability to start.

**Evidence** — `scripts/launcher/install_clock.sh`, which says: *"must be installed by hand and nothing in check.sh,"*

### `wiring-watchdog-monitor-mode-bit` — known-owned-absence

**Source:** `wiring`. **Matches:** `^not-executable: agents/communications/scripts/watchdog_monitor\.sh$`.

**Owner:** task 6 — the next task of this campaign with agents/** in its write scope; task 2 may not edit agents/**

the file is present and carries a #!/usr/bin/env bash shebang, and every shipped caller drives it through the interpreter rather than by execve — scripts/check_members.json runs it as ["bash", "agents/communications/scripts/watchdog_monitor.sh"] — so no wiring is broken; the reference tree at 01aa15c ships the same file 0755, which makes this a mode bit lost in the collapse and worth naming.

**Evidence** — `scripts/check_members.json`, which says: *"["bash", "agents/communications/scripts/watchdog_monitor.sh""*

### `wiring-check-doc-consistency-mode-bit` — known-owned-absence

**Source:** `wiring`. **Matches:** `^not-executable: agents/communications/scripts/check_doc_consistency\.py$`.

**Owner:** task 6 — the next task of this campaign with agents/** in its write scope; task 2 may not edit agents/**

the file is present and carries a #!/usr/bin/env python3 shebang, and its own header says W22 drives it through comms_check.sh, i.e. through python3 and never by execve, so no wiring is broken; the reference tree at 01aa15c ships the same file 0755, which makes this a mode bit lost in the collapse and worth naming.

**Evidence** — `agents/communications/scripts/check_doc_consistency.py`, which says: *"comms_check.sh --only doc_consistency"*

### `bootstrap_provision.sh` is named in a user-facing message; the shipped file is `bootstrap_provision.py`

Not a ruling, because the line it lives on does not print today — but a human who ever sees it
will be sent to a file that does not exist, and will reasonably conclude the system is broken.
`preflight_check.sh`'s launch-gate FAIL branch says *"run the bootstrap provisioner
(bootstrap_provision.sh) before launching"*, and `agents/communications/scripts/sentinels.json`
spells it the same way. The shipped provisioner is
**`agents/communications/scripts/bootstrap_provision.py`** — verified present, executable, and
the only spelling that exists on disk.

The branch is reached only if `runtime/reports/.BOOTSTRAP_PENDING` is removed while
`model/reference/CONSTRAINTS.md` still does not exist. **If you see that FAIL: run
`.venv/bin/python agents/communications/scripts/bootstrap_provision.py`, not the `.sh`.** Owner:
task 6, the next task of this campaign with `agents/**` in its write scope; it is registered in
the campaign's `DEFERRED.md`.

## What a SKIP means here

It means *nothing was measured*, and this tree's own rule is that it is never a pass.
`watchdog_monitor.sh` states it in terms: **"an empty MATCHED set is SKIP-with-reason and never
PASS (decision: D16)"**. Both batteries, both detectors and the pre-launch gate follow it.

**This tree has never run.** There is no `events.jsonl`, no `claims.jsonl`, no `status.json`, no
model layer. So a large block of the suite correctly SKIPs — its inputs do not exist yet. Of the
**94** members `check.sh --list` derives, **41** rows below carry
`expected-on-a-never-run-tree`. Those are the rows that will start saying something once the loop
has fired once, and until then a SKIP on any of them is the *correct* answer, not a gap.

A SKIP is worth reading twice in exactly two situations:

1. **After the first fire.** A member that still SKIPs once its inputs exist is telling you the
   inputs did not appear — which is a finding about the run, not about the checker.
2. **When the SKIP is about the checker's own scan set, not the tree.** `lint_fence_traps_corpus`
   is the live example: it found zero fences in its corpus, so it measured the SCAN SET and not
   this tree. Its own header calls that outcome out by name.

## What this does not tell you

**A green gate means the plumbing is startable. It says nothing about whether the science is
right.**

`startup_check.sh` measures presence, caps, pointers, wiring, a clock, a classified preflight
verdict and the freshness of a recorded reading. Not one of those is an opinion about whether a
figure reproduces, whether a band is honest, whether a claim is supported by the evidence it
cites, or whether a run may call itself finished. Those belong to the acceptance layer
(`final_reconcile.py`'s computed `ledger_clean`) and to the two adjudication roles
(`verdict_adjudication`, `claim_audit`), which are fired from inside the loop against frozen,
sha256-pinned prompts. **The gate never speaks for them, and a `safe` verdict is not a
scientific claim of any kind.**

Three more things it does not tell you:

- **It does not run the suite.** `ran_suite_members` in its report is `0` by construction. It
  consults `preflight_check.sh` as a SOURCE TO CLASSIFY — an id that also happens to be a suite
  member — and its report names that overlap in `overlapping_sources` rather than hiding it.
- **It does not repair anything.** It is a measuring instrument. Everything it finds is reported
  and owned somewhere else.
- **Its own inputs are git-ignored.** `runtime/07_inline/budget.json` (the resident set and its
  caps) and `runtime/reports/check_results.json` (the recorded reading) both live under
  `runtime/`, which `.gitignore` excludes. A `git clean -xdf` therefore deletes the gate's
  budget source and the recorded reading in one stroke; the gate would then answer
  `unmeasurable` and `results: stale` respectively, which is the honest behaviour but is not a
  recoverable state — the reading has to be re-taken with `bash scripts/check.sh`. Whether those
  files should be tracked is a repository-composition question that belongs to `.gitignore` and
  is registered in the campaign's `DEFERRED.md`; this runbook's job is only to make sure nobody
  is surprised by it.

**The negative controls behind these claims.** Every behaviour promised above is proved by a
planted case in `runtime/09_validation/sandbox/startup/negative_control.json`
(**9** cases, every one `held`), each run in its own sandbox copy — nothing was ever planted in
the live tree. The three the campaign named by name are `dangling_resident_pointer` (exit **1**,
never 0), `stale_results` (the recorded counts are not presented as a verdict) and
`all_sets_empty` (exit **3**, `unmeasurable`, never `safe`).

## Every member of the suite, and what its failure means

One row per id in `bash scripts/check.sh --list`, joined to this document by that id and nothing
else. The grammar is fixed so a script can read it too:

```
  runbook: <member id> | <gating|info> | <what it is> | <what a failure means> | <posture>
```

The posture vocabulary is closed, and it answers *"must I fix this before starting?"*:

- **`must-fix-before-start`** — a failure here really does stop a launch (**28** rows).
- **`known-owned-absence`** — the thing is absent or failing for a written-down reason with a
  named owner (**10** rows; watchdog/W32 left this class on 2026-08-25 when heartbeat_alert.py shipped).
- **`advisory`** — worth reading, never a blocker on its own (**14** rows).
- **`expected-on-a-never-run-tree`** — its inputs do not exist until the loop has fired
  (**42** rows; watchdog/W32 joined this class on 2026-08-25).

Where many members share a meaning — the stream checks that SKIP because no stream exists — each
row says the same thing in full rather than pointing at a neighbour. A runbook is read by
somebody who has one failing line and no patience.

runbook: comms_check/appender_lint | gating | the comms appender lint: no bare >> into reports/{events,claims,inbox}/*.jsonl | a bare append bypassed the three appenders, so a stream row exists that no gate ever validated; fix before starting or the ledger is unfalsifiable | must-fix-before-start
runbook: comms_check/heartbeats | gating | the in-session heartbeat gather over the roster's loop actors | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16); once the loop runs, a FAIL means what this audit asserts no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: comms_check/stream_events | gating | a structural parse of every row of reports/events.jsonl | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [parseable rows in events.jsonl]; once the loop runs, a FAIL means the predicate [parseable rows in events.jsonl] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: comms_check/stream_claims | gating | a structural parse of every row of reports/claims.jsonl | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [rows in claims.jsonl]; once the loop runs, a FAIL means the predicate [rows in claims.jsonl] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: comms_check/stream_inbox | gating | a structural parse of every row across the inbox files | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [rows across the inbox files]; once the loop runs, a FAIL means the predicate [rows across the inbox files] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: comms_check/state_freshness | gating | the canonical status.json snapshot and its age against the TTL | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [an existing status.json snapshot]; once the loop runs, a FAIL means the predicate [an existing status.json snapshot] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: comms_check/directives | gating | binding directives in the roster inboxes and whether each was acked | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [binding directives in the roster inboxes ['claim_audit', 'lead', 'verdict_adjudication']; once the loop runs, a FAIL means the predicate [binding directives in the roster inboxes ['claim_audit', 'lead', 'verdict_adjudication'] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: comms_check/claims_verdicts | gating | every claims.jsonl row from a roster claimant carries a verdict | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [claims.jsonl rows whose actor is a roster claimant ['lead']; once the loop runs, a FAIL means the predicate [claims.jsonl rows whose actor is a roster claimant ['lead'] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: comms_check/dark_adjudications | gating | claims that owe an adjudication and never received one | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [claim rows whose actor is a roster claimant ['lead']; once the loop runs, a FAIL means the predicate [claim rows whose actor is a roster claimant ['lead'] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: comms_check/locks | gating | stale mkdir-locks over 5 min and leaked archive .lock_N over 120 min | a lock survived its writer, so the multi-writer rule is no longer protecting the resident set; clear the stale lock before starting | must-fix-before-start
runbook: comms_check/idempotency | gating | the C-07 tombstone-skip rule that stops an inbox re-read re-executing a closed directive | the lead body lacks the tombstone-skip rule, so a re-read of the inbox may re-execute a directive that was already closed; it is a WARN today and a real duplicate-work hazard once directives exist | advisory
runbook: comms_check/inbox_rotation | gating | rotation of the inbox/*.jsonl files under the reports tree | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [inbox/*.jsonl files under the reports tree]; once the loop runs, a FAIL means the predicate [inbox/*.jsonl files under the reports tree] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: comms_check/stream_rotation | gating | rotation of the events.jsonl and claims.jsonl streams | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [existing events.jsonl / claims.jsonl streams]; once the loop runs, a FAIL means the predicate [existing events.jsonl / claims.jsonl streams] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: comms_check/checkpoint_offsets | gating | a confirmed events-offset checkpoint per actor (C-08) | no actor has a confirmed offset, which on a tree that has never fired is the expected state; after the first fire it means an actor cannot prove where it stopped reading | expected-on-a-never-run-tree
runbook: comms_check/gate_selftest | gating | the appender gate's own nine scratch subchecks over accept and refuse paths | the gate that refuses a malformed event no longer refuses it, so nothing downstream can be trusted; fix before starting | must-fix-before-start
runbook: comms_check/doc_consistency | gating | cross-file SSOT fact drift over the active spec set, run WITHOUT --strict inside the battery | a number or a path is spelled two different ways in two documents that must agree, so one of them is lying to the reader; fix before starting | must-fix-before-start
runbook: comms_check/portability | gating | reintroduced absolute /home/... paths in files that must travel | an absolute path from this machine was baked into a file, so a clone of this tree resolves it to nothing; advisory here because the hits are guarded fallbacks and unit Documentation= lines | advisory
runbook: comms_check/spine_anchors | gating | the SPINE anchor slots still resolve to the sections they name | an anchor slot points at a section that moved or vanished, so a body reference resolves to nothing; fix before starting | must-fix-before-start
runbook: watchdog/W01 | gating | loaders and preflight present and non-empty, and CLAUDE.md inside its line cap | the loader or the validator is missing or the resident body has burst its line cap, so the fire cannot enter or cannot carry its contract; fix before starting | must-fix-before-start
runbook: watchdog/W02 | gating | the W02 watchdog audit over [progress.md mtime samples for the loop actor] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [progress.md mtime samples for the loop actor]; once the loop runs, a FAIL means the predicate [progress.md mtime samples for the loop actor] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W03 | gating | the verdict_adjudication read lag against its recorded byte-offset | no per-fire offset has been recorded, so lag is size-only and unprovable; after the first fire a FAIL means an actor is falling behind its stream | expected-on-a-never-run-tree
runbook: watchdog/W04 | gating | the session slot: session_id absent means FRESH-ready | the session marker is malformed, so RESUME and FRESH are no longer distinguishable; fix before starting | must-fix-before-start
runbook: watchdog/W06 | gating | the W06 watchdog audit over [declared dependency rows in model/requirements.txt] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [declared dependency rows in model/requirements.txt]; once the loop runs, a FAIL means the predicate [declared dependency rows in model/requirements.txt] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W07 | gating | the W07 watchdog audit over [the body/model-src pair the default-drift compare needs] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [the body/model-src pair the default-drift compare needs]; once the loop runs, a FAIL means the predicate [the body/model-src pair the default-drift compare needs] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W09 | gating | the W09 watchdog audit over [model/tests/*.py modules] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [model/tests/*.py modules]; once the loop runs, a FAIL means the predicate [model/tests/*.py modules] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W10 | gating | the W10 watchdog audit over [import statements under model/src] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [import statements under model/src]; once the loop runs, a FAIL means the predicate [import statements under model/src] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W11 | gating | stale archive .lock_N over 120 min and stale locks/*.lock over 5 min | a lock outlived its writer and the next writer will either block or reap it; clear it before starting | must-fix-before-start
runbook: watchdog/W13 | gating | host resources: MemAvailable, swap in use, disk free | the machine is short of memory or disk, so a long run will die mid-fire rather than at a checkpoint; fix before starting | must-fix-before-start
runbook: watchdog/W14 | gating | the archived FINAL body-sha for the lead | no FINAL archive exists yet on a tree that has never fired; after a run a FAIL means the archived body is not the body that ran | expected-on-a-never-run-tree
runbook: watchdog/W15 | gating | the W15 watchdog audit over [runtime/reports/web_budget.md rows] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [runtime/reports/web_budget.md rows]; once the loop runs, a FAIL means the predicate [runtime/reports/web_budget.md rows] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W16 | gating | the resident bodies against their WARN threshold and their hard cap | a resident body is at or over its cap, so the next edit pushes bytes out of the resident set and into the turn history a compaction boundary takes; today CLAUDE.md sits one line under the warn line | advisory
runbook: watchdog/W17 | gating | orphan *.tmp files over 30 min under the reports tree or model/output | an atomic write did not complete, so a half-written file is sitting where a reader may pick it up; clear it before starting | must-fix-before-start
runbook: watchdog/W19 | gating | the ownership mtime scan, which needs a since-last-fire anchor no on-disk fact supplies | a SKIP is the shipped posture: the anchor does not exist off-fire, so this surfaces only and never auto-reverts; a FAIL means a file changed owner between fires | known-owned-absence
runbook: watchdog/W20 | gating | the W20 watchdog audit over [an existing claim_audit_log.md] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [an existing claim_audit_log.md]; once the loop runs, a FAIL means the predicate [an existing claim_audit_log.md] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W22 | gating | the doc-consistency drift audit, driven through comms_check --only doc_consistency | a fact drifted between two documents that must agree; fix before starting | must-fix-before-start
runbook: watchdog/W23 | gating | the W23 watchdog audit over [G<n> tier tokens in progress.md] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [G<n> tier tokens in progress.md]; once the loop runs, a FAIL means the predicate [G<n> tier tokens in progress.md] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W26 | gating | the W26 watchdog audit over [actor==roster[worker] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [actor==roster[worker]; once the loop runs, a FAIL means the predicate [actor==roster[worker] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W28 | gating | the W28 watchdog audit over [environment probes declared by the model layer (model/requirements.txt rows + model/reference/source/*.pdf)] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [environment probes declared by the model layer (model/requirements.txt rows + model/reference/source/*.pdf)]; once the loop runs, a FAIL means the predicate [environment probes declared by the model layer (model/requirements.txt rows + model/reference/source/*.pdf)] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W29 | gating | the W29 watchdog audit over [binding directives in the roster inboxes ['claim_audit', 'lead', 'verdict_adjudication'] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [binding directives in the roster inboxes ['claim_audit', 'lead', 'verdict_adjudication']; once the loop runs, a FAIL means the predicate [binding directives in the roster inboxes ['claim_audit', 'lead', 'verdict_adjudication'] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W30 | gating | the W30 watchdog audit over [claims.jsonl rows whose actor is a roster claimant ['lead'] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [claims.jsonl rows whose actor is a roster claimant ['lead']; once the loop runs, a FAIL means the predicate [claims.jsonl rows whose actor is a roster claimant ['lead'] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W31 | gating | the W31 watchdog audit over [an existing status.json snapshot] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [an existing status.json snapshot]; once the loop runs, a FAIL means the predicate [an existing status.json snapshot] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W32 | gating | the in-session heartbeat gather over the roster's loop actors, run as `heartbeat_alert.py --dry-run --actors <loop set>` | CORRECTED 2026-08-25: the previous reading of this row said heartbeat_alert.py was absent BY DESIGN and that a SKIP was therefore the designed posture. That was true only while the tool was unbuilt. It is now shipped at agents/communications/scripts/heartbeat_alert.py, resolving its watch set from agents/roster.json and grading a declared actor with no heartbeat file as STALE never-seen rather than skipping it (mapping.json SCRIPT.heartbeat_alert.py, whose parity_test names exactly that vacuous pass). So this row now MEASURES: on a tree that has never fired every loop actor is never-seen and the row is a WARN, which is the honest reading and not a gap; a FAIL means the gather itself did not run, and a PASS requires every loop actor to have beaten inside the threshold. The out-of-session half is unchanged and still carried by scripts/harness_watch.sh (Rows carried: W32) | expected-on-a-never-run-tree
runbook: watchdog/W33 | gating | the W33 watchdog audit over [sealed frozen-parameter rows] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [sealed frozen-parameter rows]; once the loop runs, a FAIL means the predicate [sealed frozen-parameter rows] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W34 | gating | roster consistency: registry actors equal roster loop actors and every declared prompt is present | the roster and the adjudicator registry disagree about who exists, so a fire may load a prompt for an actor nothing recognises; fix before starting | must-fix-before-start
runbook: watchdog/W35 | gating | the W35 watchdog audit over [roster loop actors with a heartbeat younger than 45min (ACTIVE)] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [roster loop actors with a heartbeat younger than 45min (ACTIVE)]; once the loop runs, a FAIL means the predicate [roster loop actors with a heartbeat younger than 45min (ACTIVE)] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W36 | gating | the in_reply_to correlation join, which needs the per-fire events window | a SKIP is the shipped posture: the window does not exist off-fire and this is advisory MEDIUM, never a blocker; a FAIL means a reply names a message that is not in the stream | known-owned-absence
runbook: watchdog/W37 | gating | the W37 watchdog audit over [inbox/*.jsonl files under the reports tree] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [inbox/*.jsonl files under the reports tree]; once the loop runs, a FAIL means the predicate [inbox/*.jsonl files under the reports tree] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W38 | gating | the W38 watchdog audit over [lesson_candidate rows in events.jsonl] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [lesson_candidate rows in events.jsonl]; once the loop runs, a FAIL means the predicate [lesson_candidate rows in events.jsonl] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W_PCR1 | gating | the W_PCR1 watchdog audit over [iter_completed rows in events.jsonl] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [iter_completed rows in events.jsonl]; once the loop runs, a FAIL means the predicate [iter_completed rows in events.jsonl] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W_PCR2 | gating | the W_PCR2 watchdog audit over [[DECISION NOTE] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [[DECISION NOTE]; once the loop runs, a FAIL means the predicate [[DECISION NOTE] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W_PCR3 | gating | the W_PCR3 watchdog audit over [exhausted-angles / documented-limitation triggers in the window] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [exhausted-angles / documented-limitation triggers in the window]; once the loop runs, a FAIL means the predicate [exhausted-angles / documented-limitation triggers in the window] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W_ES1 | gating | the W_ES1 watchdog audit over [rows in the events stream the projection is taken over] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [rows in the events stream the projection is taken over]; once the loop runs, a FAIL means the predicate [rows in the events stream the projection is taken over] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W_LLMTIER | gating | the W_LLMTIER watchdog audit over [opus/sonnet spawn rows in opus_budget.md] | the input set is empty on a tree that has never fired, so this measured nothing and is NOT a pass (decision: D16) - the predicate is [opus/sonnet spawn rows in opus_budget.md]; once the loop runs, a FAIL means the predicate [opus/sonnet spawn rows in opus_budget.md] no longer holds and the loop switches mode to repair | expected-on-a-never-run-tree
runbook: watchdog/W01f | gating | the conditional first-fire member that watchdog --list declares as W01f(first-fire) | a SKIP means the batch that carries it did not run in this invocation, so it measured nothing and is not a pass; a FAIL means the first-fire audit itself found drift | expected-on-a-never-run-tree
runbook: engine/final_reconcile | info | the final_reconcile engine's own --selftest over its ledger cases | five cases fail today and every one roots in figure_census.py returning a deprecation warning on STDOUT instead of JSON, so the recompute cannot parse its own child; the acceptance ledger cannot be rebuilt until that is fixed, and it is registered as a known, owned absence | known-owned-absence
runbook: engine/figure_agreement:digitize | info | the figure_agreement engine's digitize layer --selftest | one case fails: no_write_outside_workdir, because the engine resolves its eleven skill children into the operator's ~/.claude/skills and finds a pre-existing __pycache__ beside them; it is a resolution defect with a named owner, not a startability blocker | known-owned-absence
runbook: engine/figure_agreement:agree | info | the figure_agreement engine's agree layer --selftest, which also carries seven of the nine conformance cases | a failure here means the pairing and grading rules that decide whether a figure reproduces have themselves regressed; nothing downstream of it can be trusted | advisory
runbook: engine/figure_census | info | the figure_census engine's own --selftest | the cli_contract case fails because pymupdf 1.28.2 prints its fitz deprecation warning to STDOUT, so a child process that promises JSON emits prose first; worse, figure_census.py reports that failure through rc 0, so a caller that reads only the exit code sees a pass | known-owned-absence
runbook: engine/ambiguity_sweep | info | the ambiguity_sweep engine's own --selftest | a failure means the sweep that finds under-determined article claims has regressed, so ambiguities would pass unflagged | advisory
runbook: engine/article_flaw_trace | info | the article_flaw_trace engine's own --selftest | a failure means the trace that attributes a mismatch to the article rather than the model has regressed | advisory
runbook: engine/finalize | info | the finalize engine's own --selftest over its report-assembly cases | four cases fail, all at step3a where the recompute did not emit JSON, and all rooted in the same fitz-on-stdout fact; the report cannot be assembled from a recompute it cannot parse | known-owned-absence
runbook: conformance/conformance_series_names_differ_pair_nothing_and_are_never_guessed | gating | the conformance property that series names differ pair nothing and are never guessed, proved inside the figure_agreement selftest | a named refusal rule of the acceptance layer stopped refusing, so a comparison that should have been declined would instead be graded; this is a gating case and a failure means the engine may not be trusted to say a figure reproduces | must-fix-before-start
runbook: conformance/conformance_partial_series_overlap_never_grades_the_subset | gating | the conformance property that partial series overlap never grades the subset, proved inside the figure_agreement selftest | a named refusal rule of the acceptance layer stopped refusing, so a comparison that should have been declined would instead be graded; this is a gating case and a failure means the engine may not be trusted to say a figure reproduces | must-fix-before-start
runbook: conformance/conformance_unnamed_side_against_many_is_refused_not_guessed | gating | the conformance property that unnamed side against many is refused not guessed, proved inside the figure_agreement selftest | a named refusal rule of the acceptance layer stopped refusing, so a comparison that should have been declined would instead be graded; this is a gating case and a failure means the engine may not be trusted to say a figure reproduces | must-fix-before-start
runbook: conformance/conformance_coverage_limb_decides_a_row_and_names_its_basis | gating | the conformance property that coverage limb decides a row and names its basis, proved inside the figure_agreement selftest | a named refusal rule of the acceptance layer stopped refusing, so a comparison that should have been declined would instead be graded; this is a gating case and a failure means the engine may not be trusted to say a figure reproduces | must-fix-before-start
runbook: conformance/conformance_coverage_only_ever_adds_a_pass_route | gating | the conformance property that coverage only ever adds a pass route, proved inside the figure_agreement selftest | a named refusal rule of the acceptance layer stopped refusing, so a comparison that should have been declined would instead be graded; this is a gating case and a failure means the engine may not be trusted to say a figure reproduces | must-fix-before-start
runbook: conformance/conformance_all_three_blame_classes_are_honoured_through_the_real_path | gating | the conformance property that all three blame classes are honoured through the real path, proved inside the final_reconcile selftest | a named refusal rule of the acceptance layer stopped refusing, so a comparison that should have been declined would instead be graded; this is a gating case and a failure means the engine may not be trusted to say a figure reproduces | must-fix-before-start
runbook: conformance/conformance_each_blame_class_refusal_is_typed_and_distinct | gating | the conformance property that each blame class refusal is typed and distinct, proved inside the final_reconcile selftest | a named refusal rule of the acceptance layer stopped refusing, so a comparison that should have been declined would instead be graded; this is a gating case and a failure means the engine may not be trusted to say a figure reproduces | must-fix-before-start
runbook: conformance/conformance_untrusted_coverage_join_is_refused_not_zipped | gating | the conformance property that untrusted coverage join is refused not zipped, proved inside the figure_agreement selftest | a named refusal rule of the acceptance layer stopped refusing, so a comparison that should have been declined would instead be graded; this is a gating case and a failure means the engine may not be trusted to say a figure reproduces | must-fix-before-start
runbook: conformance/conformance_fixture_is_byte_pinned_and_absence_is_a_failure | gating | the conformance property that fixture is byte pinned and absence is a failure, proved inside the figure_agreement selftest | a named refusal rule of the acceptance layer stopped refusing, so a comparison that should have been declined would instead be graded; this is a gating case and a failure means the engine may not be trusted to say a figure reproduces | must-fix-before-start
runbook: guarantee/GUAR.LOOP_NEVER_STOPS | gating | the terminator audit: nothing in the shipped tree may end the loop except runtime/reports/.STOP | both of today's two hits are the SAME line of agents/docs/RESTART_CONTRACT.md section 6, which FORBIDS spend caps and token budgets rather than implementing one, so this is a literal-match false positive in the scan and not a shipped terminator; a hit on any other line means something really can end the loop and must be removed before starting | known-owned-absence
runbook: guarantee/GUAR.TWO_STATE_RUN | gating | the two-state rule: a run is RUNNING or FINISHED and never partial | matched=0 because the acceptance ledger holds no investigable row on a tree that has never fired, and this tool makes a guarantee proved over nothing a FAILURE rather than a SKIP by its own design; after a real run a FAIL means a run called itself finished with work still un-dispositioned | expected-on-a-never-run-tree
runbook: guarantee/GUAR.DE_BIAS | gating | the independence residue: verdict independence in this build is COMPUTATIONAL, and the residue is printed rather than hidden | a failure means the independence claim is being made without the recompute that backs it, which would make every verdict self-certified | must-fix-before-start
runbook: guarantee/GUAR.READ_YOUR_OWN_CONTRACTS | gating | a proof-of-read BODY-VERSION token over each contract body | three bodies carry no BODY-VERSION stamp today - agents/adjudicators/prompts/claim_audit.v1.md, agents/prompts/lead/lead.txt and agents/prompts/lead/refs/lead.md - so a fire that skipped reading one leaves no detectable trace; it does not stop a first fire but it removes the evidence that the contract was read | must-fix-before-start
runbook: guarantee/GUAR.SPAWN_IS_AN_ACCELERATOR | gating | the spawn-discipline question, asked at the delegation moment | a failure means a delegation became a dependency, so a step would be wrong if the spawn were skipped; that is an illegal delegation and must be made inline | must-fix-before-start
runbook: guarantee/GUAR.NO_SUBAGENT_IS_A_LOOP_ACTOR | gating | the delegate guard: no delegated step may become a loop actor | the PreToolUse guard is missing its Edit/Write/NotebookEdit matcher arm, which run_guarantees own docstring says task 6 ships; until then a delegated step could write where only the loop actor may, and the guard would not see it | known-owned-absence
runbook: preflight | gating | the shipped pre-launch validator, run in full | a FAIL here is the one the startup gate CLASSIFIES rather than echoes: an undefined FAIL stops a launch, a ruled one is stated; read scripts/startup_owners.json for who owns each | must-fix-before-start
runbook: check_doc_consistency | gating | the same drift scan as the battery member, but run WITH --strict | a registration failure or a divergent fact means two documents disagree about one number or path; fix before starting | must-fix-before-start
runbook: lint_event_appends | gating | the standalone appender lint over the whole tree | a bare >> into a stream exists somewhere, so a row can enter the ledger without passing its gate; fix before starting | must-fix-before-start
runbook: verify_prompt_pins | gating | the frozen adjudicator prompts against their sha256 pins in the registry | a frozen body drifted from the pin adjudicate.sh fires against, so the adjudication that returns is not the one that was reviewed; fix before starting | must-fix-before-start
runbook: check_frozen_pin | gating | the sealed frozen-parameter pin data | a SKIP is the legitimate pre-bootstrap state its own header names: no model layer, so no sealed pins can exist; on a tree that HAS a model layer the same code means B13 was skipped and must be treated as a FAIL | expected-on-a-never-run-tree
runbook: finalize_exit_codes | gating | finalize.py's own exit-code contract scan over the shipped spine | a script in the spine documents an exit code its own code no longer returns, so a caller decodes a failure as a pass; note that this scan does not yet reach scripts/, so neither check.sh nor startup_check.sh is in its corpus | advisory
runbook: check_spine_anchors | info | the SPINE anchor slots, standalone and REPORT-ONLY | an anchor slot resolves to nothing, so a body reference is dangling; informational because the battery member above is the gating copy | advisory
runbook: check_spine_anchors_selftest | info | the spine-anchor checker's own proof suite | the checker itself is broken, so its PASS lines mean nothing until it is fixed | advisory
runbook: check_portability | info | the standalone absolute-path scan, which NEVER fails the battery by its own declaration | an absolute /home/... path was reintroduced into a file that must travel; the three hits today are guarded fallbacks and a unit Documentation= line | advisory
runbook: check_skills | info | the vendored skill trees and their declared members | a vendored skill lost a member or drifted from its manifest, so a driven skill script may resolve to nothing | advisory
runbook: append_article_finding_selftest | info | the article-finding appender's own proof suite | the appender that records an article defect is broken, so a finding could be lost silently | advisory
runbook: lint_fence_traps_corpus | info | the fence-trap lint over its corpus directory | a SKIP means the lint found ZERO fences in its scan set, so it measured the SCAN SET and not the tree; that is not a pass, and a populated corpus with findings is what a FAIL would mean | known-owned-absence
runbook: lint_fence_traps_selftest | info | the fence-trap lint's own proof suite over its ten rules | the lint that protects every verify fence is itself broken, so no fence finding can be trusted | advisory
runbook: adjudication_check | info | the dark-adjudication scan, ADVISORY by its own header | a SKIP is the tool's OWN status token: nothing was in scope, so nothing was measured; code 0 has two meanings here and only the printed token separates them | expected-on-a-never-run-tree
runbook: countersign_classes | info | the countersign class map that says which claims need a second signature | the class map cannot be computed, so the harness cannot tell which claims still owe a countersignature | advisory
runbook: detector/digest_vector_check | info | the digest-vector detector, REPORT-ONLY by its declared posture | a SKIP means there is no digest vector to score on a tree that has never fired, and the detector says in terms that this is not a pass; after a fire a FAIL means a check ran with no token on the vector | expected-on-a-never-run-tree
runbook: detector/reestablish_check | info | the compaction re-establishment detector, REPORT-ONLY by its declared posture | a SKIP means no PostCompact sentinel exists yet, so no re-establishment could have been skipped; after a boundary a FAIL means the stamp is older than the sentinel and the re-establishment did not happen | expected-on-a-never-run-tree
runbook: smoke/digitization_audit | info | the vendored digitization-audit skill's own smoke test | recorded ERROR and not FAIL: _smoke.py computes its census path against the PRE-COLLAPSE skill layout, so the child emits no stdout and json.loads raises; its header documents only exit 0, so a non-zero cannot honestly be read as a finding | known-owned-absence

---

*Generated 2026-08-24T00:06:58Z from the live tree: member ids from `bash scripts/check.sh --list`, verdicts and
timings from `runtime/reports/check_results.json`, gate rows from
`runtime/reports/startup_check.json`, rulings from `scripts/startup_owners.json`, negative
controls from `runtime/09_validation/sandbox/startup/negative_control.json`. Task 2, Segment 2 of
the `1agent-finalize` campaign. This document reports; it repairs nothing.*
