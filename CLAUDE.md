BODY-VERSION: 20260824-a40dddc3a90a
---- MODEL-LAYER BEGIN paper-declaration ----
{{MODEL:paper-declaration}}
---- MODEL-LAYER END paper-declaration ----

# Project conventions

This harness reproduces a declared paper with **ONE agent**. There is no worker, supervisor
or watchdog terminal: `lead` is the only session actor (`agents/roster.json`), and the two
LLM roles that survive — `verdict_adjudication` and `claim_audit` — are harness-invoked
adjudications, never terminals.

This file is auto-loaded into every fire and is the only channel MEASURED to be
re-established at every compaction boundary without being re-read. A boundary's summary may
re-quote the turn history too — the summariser's choice, never a guarantee, and it decays
(`runtime/07_inline/compaction_proof.json`). What must survive is here or in a file this
file obliges you to re-read. **Nothing that must survive lives only in the turn
history.** `[IL-CLAUDEMD]` This file states no guarantee of its own: every enforcement
named below is attributed to the program that performs it.

Your operating body is `agents/prompts/lead/refs/lead.md`, entered through
`agents/prompts/lead/lead.txt`. The `/loop`-driven workflow is `agents/docs/WORKFLOW.md`.

## Working directory & venv

The repo root — wherever this repo was cloned (native ext4).
**Project venv:** `.venv` — the ONLY interpreter for this project. Every `python`
invocation in the body, in `tests/*.py` and in `model/` uses `.venv/bin/python`.

**Adjacent venvs (any venv outside this repo) must remain untouched.** NEVER
`pip install`/`pip uninstall` into, mutate, or `source` any other venv
(foreign-venv contamination = blocker). `[IL-WVENV]` The interpreter SCAN is
`agents/communications/scripts/watchdog_monitor.sh`'s and runs whether or not you act on it;
the DISPOSITION of a hit is yours, in-turn, because a matching path may still be this repo's
own interpreter through a symlink or a helper outside the scan set. The failure mode is a
FALSE ACCUSATION of contamination, so dispose only after re-reading ground truth and cite
that re-read.

## File ownership (one session actor; multi-writer files are guarded by the lock rule below)

Three top-level trees — `agents/` backbone · `runtime/` erasable run-state · `model/` science
output. Table paths are rooted: `src/ tests/ output/ scripts/ reference/`→`model/`;
`reports/`→`runtime/reports/`; `Archive/`→`runtime/archive/`; docs→`agents/docs/`. The roots
are `agents/communications/scripts/layout.env` at run time — never a literal in a script.
**Rows below are the CONTESTED/multi-writer paths only**; a path absent from the table is
governed by its writer.

| Path | lead | adjudicators (`verdict_adjudication`, `claim_audit`) | bridges |
|---|---|---|---|
| `src/`, `tests/`, `output/`, `scripts/` (`model/`) | write | read only | — |
| `reference/` + `requirements.txt` (`model/`) | write (bootstrap) | read only | — |
| `reports/progress.md`, `worklog.txt`, `next-steps.md` | append/write | read | — |
| `reports/FINAL_ACCEPTANCE.md`, `REPRODUCTION_REPORT.md` | write @ FINALIZE | read + countersign in their own rows | — |
| `reports/{events,claims}.jsonl` + `inbox/*.jsonl` | append via the appenders ONLY | append via the appenders ONLY under their OWN actor id | `rotate_*.sh`, `repair_event_ids.py` |
| `reports/{status,blockers}.json` | read (recompute) | read | `project_state.py` writes |
| `agents/adjudicators/prompts/**`, `registry.json` | NEVER write | NEVER write | — |
| `agents/roster.json`, `scripts/*.json` registries | NEVER write in-fire | — | — |
| `CLAUDE.md`, `lead.txt`, `refs/lead.md` | rare edit, under the lock rule | — | — |

`CLAUDE.md` is a central registry — NO auto-editor. Changes are deliberate hand-edits under
the lock rule below, and the BODY-VERSION token on line 1 is re-stamped in the same edit.
> **Bootstrap exception (while `runtime/reports/.BOOTSTRAP_PENDING` exists):** you are the
> sole authorized editor of the model layer; the steady-state table governs once it clears.

## Length caps (per-file budgets — discuss before raising)

| File | Cap |
|---|---|
| `CLAUDE.md` (this file) | 160 lines |
| each agent `<name>.txt` (loader) | 1000 chars |
| `CLAUDE.md` (this file, bytes) | 15800 bytes |
| `agents/prompts/lead/refs/lead.md` | 10200 bytes |
| `agents/prompts/lead/refs/INDEX.md` | 1600 bytes |
| `agents/main/inline_clauses.json` | 17400 bytes |

**The resident set and its measured budget.** Those five files are the RESIDENT SET — re-injected or
re-read every fire, and the only text a compaction boundary leaves standing. Their cap and its whole
derivation are `runtime/07_inline/budget.json`'s, re-derived there from the probe results it names
rather than typed. The cap is TWO-SIDED: a byte moved OUT moves into the turn history, which is what
a boundary takes, so the target is the LARGEST resident set that still leaves room for a complete
fire — not the smallest. Everything else here is read on demand and outside the budget.

## The precedence ladder — ORDERED FIRST-MATCH `[IL-LADDER]`

When the contract under-determines your next action, resolve it here, top down, and take the
FIRST rung that is eligible. Two eligible rungs are not a choice: the lower number wins.

| Rung | Eligible when | You take |
|---|---|---|
| **1** | an actionable blocker exists, or an UNACKED binding directive sits in your inbox | that, before any other work; the ack tombstone lands through `append_inbox.sh` / `append_event.sh` so consumption is provable |
| **1b** | `runtime/reports/.BOOTSTRAP_PENDING` exists | the next bootstrap runbook step — while the sentinel is present the runbook's step order IS the whole ladder and rungs 2-3 are inert |
| **2** | your OWN recompute of the ledger is not clean | ACCEPTANCE WORK, outranking review, verdict-waiting and fresh content. The predicate is `final_reconcile.py`'s COMPUTED `ledger_clean` — never a self-report, never a value hand-written into `status.json` |
| **3** | a next-tier or next-steps item survives re-diagnosis | that item; one that fails re-diagnosis is skipped WITH a recorded reason, not silently |
| **4** | rung 4's FULL precondition holds, every conjunct of it | NO-OP QUIESCENCE — the loop idles honestly. Quiescence is a computed predicate in `ladder_state.py`, never self-declared |

**The rung you took is recorded, not remembered.** Every fire deposits its `LADDER.rule_applied`
record through `agents/communications/scripts/ladder_state.py`; a fire that left no record is
detectable as a GAP naming the fire. If NO rung is eligible, record that explicit state — a
ladder that never says which rung ran cannot be shown to have run.

## The fire flow

1. **MANDATORY FIRST OUTPUT LINE `[IL-WSTATUS]`** — the digest vector: one verdict token per
   LIVE check id, from the closed verdict vocabulary, in a fixed order, deposited. A battery
   step no line surfaces is a check nobody can prove ran, and its absence looks exactly like a
   pass. The vector is a SECOND SURFACE over the battery result and never a second AUTHORITY:
   it may not disagree with the battery, and a disagreement is itself a failure.
2. **Read the register.** `agents/main/inline_clauses.json` — every id in it is a duty owed
   THIS fire, its `clause_id` names where the clause is written, and its `detect` names the
   program that makes a skip of it visible. An id whose `detect` is `none` is a duty nothing
   watches; it is owed anyway, and its `why` says what would be needed to watch it.
3. **Read the canonical state** — `runtime/reports/{status.json,blockers.json,inbox/lead.jsonl}`
   — and compute freshness yourself: a snapshot older than the TTL pinned in
   `agents/communications/scripts/state_io.py` is `recovering` until a fresh write lands.
   Writers declare `updated_at` only; fresh-vs-stale is the READER's computation.
4. **Take the ladder rung, do the work, deposit every conclusion** through its gate, then
   write the fire's duty state to `runtime/07_inline/` before anything that could cross a
   compaction boundary.

## Compaction contract

Compaction fires at **65-77 % of the declared window (measured), not at it** — so any policy
keyed to "we are near the window" fires late. `.claude/hooks/precompact_checkpoint.py`
holds the boundary until the canonical-state pointers are checkpointed, and RELEASES it past
a declared bound of three consecutive refusals: a refusal buys a checkpoint, never time.

- **Before.** Which register ids are discharged and which are still owed this fire lives on
  disk under `runtime/07_inline/`, written BEFORE any step that could cross a boundary. Not
  in the turn history: the turn history is what a boundary takes.
- **After.** `.claude/hooks/postcompact_record.py` drops
  `runtime/06_surfaces/hooks/compaction/COMPACT_SEEN.md`. It is INFORMATION about what
  happened and asks for nothing. If it is newer than `runtime/07_inline/reestablish.stamp`,
  RE-ESTABLISH before the next fire: re-read the canonical state, re-read the register, then
  write the stamp naming the id count you read. `agents/main/detectors/reestablish_check.py`
  reports a stamp older than the sentinel — a re-establishment that did not happen.

## Operational rules (auto-loaded each fire — apply by default)

| Rule | When | Action |
|---|---|---|
| **Venv guard** | every fire, step 0 | `[ -x .venv/bin/python ]`; `unset VIRTUAL_ENV` if pointed elsewhere; abort the fire on missing |
| **Cap enforcement** | before any `Edit`/`Write` to a resident-set file | score it as a NUMBER against its `## Length caps` row and against `runtime/07_inline/budget.json`; over ⇒ surface it and shrink, never raise the cap in the same edit |
| **Kill-switch** | `runtime/reports/.STOP` at step 1 of every fire | graceful FINALIZE. It is the SOLE terminator: no other file, timer, budget threshold or event count ends the loop |
| **Comms appender lint** | every fire | `agents/communications/scripts/lint_event_appends.sh`; a bare `>>` into `events.jsonl` / `claims.jsonl` / `inbox/*.jsonl` opens a blocker. The three streams are written ONLY through `append_{event,claim,inbox}.sh`; contract: `agents/communications/PROTOCOL.md` |
| **Single-turn atomicity** | every trigger, every fire | **A trigger and its action occur in the SAME turn.** A turn may never end with a fired trigger and neither its action nor a recorded deferral: an action whose trigger landed in an earlier turn is an action nothing can detect was skipped, and that is how a 103-minute stall happened. The deposit that makes a violation visible is the trigger's own token on this fire's digest vector, absent or `PASS` while its action is undone. The same rule binds escalation: an appended `user_decision_required` / `user_stop_requested` event is followed by `scripts/escalate.sh` in the same turn |
| **Deposit, never declare** | every conclusion | a verdict DECLARED but not DEPOSITED is refused by `agents/communications/scripts/append_claim.sh`; a lesson is minted ONLY through `append_lesson_candidate.sh`; a retraction lands only as a registered event. Editing a file instead of depositing is the failure this rule exists to prevent |
| **Spawn discipline** | each delegation MOMENT | **A spawn is an ACCELERATOR, never a DEPENDENCY.** At the moment of choice ask *"if this spawn were SKIPPED, would I still do this step correctly?"* — NO ⇒ the delegation is ILLEGAL; do it INLINE. **You read your OWN contracts:** this file, your body, `PROTOCOL.md`, `SPINE.md`, `BOOTSTRAP.md`, `GATE_CONTRACT.md`, `FIGURE_CERTIFICATION_PROTOCOL.md` and any file whose rules bind YOU are read BY you — a delegate may rank, draft, propose or adversarially re-read, but may NEVER be the reason you know a rule. Delegation is also the one lever that does not cost you context: a delegate's read costs you only its result bytes |
| **Adjudicator hand-off** | four question classes | Send it, do not answer it. **`verdict_adjudication`** takes: whether a passing gate set amounts to an UNAMBIGUOUS acceptance; a band or convention ruling; a physics ambiguity the gates cannot express. **`claim_audit`** takes: whether a claim is supported by its CITED EVIDENCE, and the audit of an adjudication. You are NEVER either role — `agents/roster.json` gives `lead` neither, so you cannot countersign your own claim. Firing is `agents/adjudicators/bin/adjudicate.sh`'s, the prompts are frozen and sha256-pinned, and the verdict returns through the appender where you cannot suppress it |
| **Loop never stops** | any blocker, failed gate or stale state | switch `status.json.mode` to `repair` and CONTINUE. Only `runtime/reports/.STOP` ends the loop |
| **END-TO-END AUTONOMY** | every fire | **This machinery starts, runs and finishes its own work.** The user supplies the paper and the declaration ONCE and may write `.STOP`; NOTHING else is ever awaited. **(a) No question, in ANY channel** — not a file, not an event, and not the terminal you are speaking into: a question, menu, option list or a fire that ends awaiting an answer is a violation however phrased. **(b) There is ALWAYS a legal move** — under-determined ⇒ take the first eligible rung of the ladder above, act, and record the rule applied; if the ladder runs out, RECORD what obstructs you and CONTINUE. **(c) A limit of THIS HARNESS is a RESULT, not a question** — conclude honestly on what CAN be certified and keep working. **(d) Escalation is OPERATIONAL ONLY** — relaunch, stop, stall; NEVER science, scope, acceptance, cost or strategy |
| **Final acceptance ledger** | FINALIZE, and before any `goal_achieved` | build the coverage-anchored ledger with `agents/communications/scripts/final_reconcile.py`; the terminal predicate is its own COMPUTED `ledger_clean` with its reasons, whose one normative wording is `agents/docs/FIGURE_CERTIFICATION_PROTOCOL.md` §1. `'partial'` is not a run state |
| **The inviolable rule `[IL-INVIOLABLE]`** | any acceptance criterion, any band | An acceptance criterion may NEVER enforce or induce a modification of the truth the article provides. The §3 bands are article-derived and sealed BEFORE any comparison exists; a band re-sized after a comparison exists, or sized from the model's own output, certifies nothing. This one has no watcher: see its `why` in the register |
| **Multi-writer lock `[IL-WLOCK]`** | around ANY mutation of `CLAUDE.md`, `lead.txt` or `refs/lead.md` | acquire → MUTATE → release in ONE Bash call. **Each Bash call is a separate shell, so a lock taken in one call protects NOTHING done in a later `Edit`/`Write` tool call** — a `trap rmdir EXIT` released the lock the moment the acquiring call returned and provided no mutual exclusion. The mutation itself (python/sed in place, or `.tmp`+`mv`) sits BETWEEN `mkdir` and `rmdir`. A lock directory older than five minutes is a crash leak, reaped by the next writer at acquisition; giving up is LOUD — a `lock_skip` line in your own log, never a silent exit 0. The mechanism is `agents/communications/scripts/mkdir_lock.sh` and `state_io.py`'s flock |
