# 1agentSystem_1.0

The **single-agent** paper-reproduction harness: one session agent in one terminal, delegating to
bounded subagents, replacing the three-terminal `worker` / `supervisor` / `watchdog` trio of the
reference system. The two LLM roles that were measured to be load-bearing survive as
harness-invoked **adjudications** (`verdict_adjudication`, `claim_audit`) fired from inside the
loop against frozen, sha256-pinned prompts — never as terminals.

**Binding requirement: no loss of functionality.**

## Current state — 2026-08-23: built, startable, PRE-BOOTSTRAP

The harness exists and is committed. This tree holds `CLAUDE.md`, `agents/`, `runtime/`,
`scripts/`, `docs/`, `.claude/`, `REPORT.md` and `LOSSES.md`.

It is **pre-bootstrap**: there is no model layer yet. `model/reference/CONSTRAINTS.md` does not
exist, `agents/docs/BOOTSTRAP.md` steps B01-B17 have not run, and `runtime/reports/` holds no run
state — **this harness has never executed a fire.** That state is now *declared* rather than
merely true: `runtime/reports/.BOOTSTRAP_PENDING` is present, so `CLAUDE.md`'s precedence ladder
puts rung 1b first and the `lead` actor self-executes the bootstrap runbook on its first fire.
The pre-launch validator reports that as a PASS rather than an undefined failure.

The runbook needs exactly two things from you, and nothing else:

1. the paper declaration in `CLAUDE.md`'s model-layer header slot;
2. the article (and its supplement, if there is one) under `model/reference/source/`.

## Check before you launch

```bash
# One-shot, NON-AGENT. Exit 0 = all checks passed; exit 1 = one or more FAIL.
bash agents/communications/scripts/preflight_check.sh
```

Fix every `FAIL` line before launching. On this tree, as committed, it reports
**11 PASS / 0 FAIL / 2 SKIP / 1 INFO, exit 0** — the two `SKIP`s (`requirements`, `frozen pin`)
are the pre-bootstrap state reporting itself, not checks that were quietly dropped.

The validator needs the project venv, which is **not** in the repository (`.gitignore` excludes
`.venv/`). On a fresh clone, create it first — `docs/SETUP.md` is the install runbook:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install numpy scipy matplotlib pymupdf pytest jax
```

`.venv` is the ONLY interpreter this project uses; `CLAUDE.md`'s venv guard is step 0 of every
fire and aborts on a missing or foreign one. Never install into, mutate or `source` any venv
outside this repository.

## Launch

```bash
# Step 1 — pre-launch validator (one-shot, NON-AGENT). Fix every FAIL before launching.
bash agents/communications/scripts/preflight_check.sh

# Step 2 — the ONE session agent (long run). This is the whole launch.
/loop 5m execute agents/prompts/lead/lead.txt   # interval: your choice

# Optional — arm the out-of-session liveness clock. It is NOT a second agent.
bash scripts/launcher/install_clock.sh
```

`agents/prompts/lead/lead.txt` is the loader path `agents/roster.json` declares for `lead`, the
only `class: session` actor. **There is no second or third terminal.** `verdict_adjudication` and
`claim_audit` are fired from inside the loop by `agents/adjudicators/bin/adjudicate.sh` when the
ledger owes an adjudication — never by a `/loop` line of their own.

The authoritative, longer form of this block — with the fire sequence, the discipline rails, the
termination contracts and the stop/resume procedure — is `agents/docs/WORKFLOW.md`. It carries the
same command, byte for byte; if the two ever disagree, `agents/docs/WORKFLOW.md` is the one the
lead reads.

**Stopping:** `runtime/reports/.STOP` is the sole terminator. No other file, timer, budget
threshold or event count ends the loop.

## What is known not to work yet

Stated here so nobody has to discover it by running into it. `REPORT.md` is the honest,
clause-by-clause status of record; this is the short operational list.

- **The model layer does not exist and the bootstrap has never run.** `model/` is absent in its
  entirety, so `model/requirements.txt`, `model/reference/CONSTRAINTS.md` and the acceptance
  specs come into being only at bootstrap. `preflight_check.sh` reports both as pre-bootstrap
  SKIPs by design.
- **The harness has never executed a fire.** `runtime/reports/` carries no `events.jsonl`,
  `claims.jsonl`, `status.json` or heartbeat, so ten of `comms_check.sh`'s twenty members
  legitimately report `SKIP` with an empty matched set rather than `PASS`.
- **`scripts/startup_check.sh` and `scripts/check.sh` are not built.**
  `_groundwork/05_mapping/mapping.json` already points at `scripts/check.sh:2` as the aggregate
  runner. Until they exist, checking the tree means running `preflight_check.sh`,
  `agents/communications/scripts/comms_check.sh` and
  `agents/communications/scripts/watchdog_monitor.sh` by hand.
- **The `claude -p` adjudication channel has never been fired for real.** Every proof of it to
  date used `--dispatch print` with an in-session stand-in: the gate, the frozen prompt, the
  pointer envelope, the receipt and the appender are proved; the shipped subprocess returning a
  usable adjudication is not.
- **The cessation clock is delivered, not armed.** `bash scripts/launcher/install_clock.sh --check`
  reports `NOT ARMED`: no `systemd` timer enabled, no crontab line. The escalation transport
  itself works and has a recorded receipt. `docs/SETUP.md` is the install runbook.
- **Three advisory `WARN`s stand in `comms_check.sh`**: the lead body lacks the C-07
  tombstone-skip rule, no checkpoint carries a confirmed events-offset yet (both land on first
  run), and the portability guard reports two absolute paths in the launcher, which is additive
  and never fails.
- **Two user-facing messages name a file that does not exist.** `preflight_check.sh` check 9 and
  `agents/communications/scripts/sentinels.json` both spell the provisioner
  `bootstrap_provision.sh`; the shipped file is `bootstrap_provision.py`. The `jax` failure text
  cites `agents/docs/alternatives.md`, which this tree does not carry.
- **`runtime/07_inline/clause_map.json` records `n_clauses: 70` against the live 57** in
  `agents/main/inline_clauses.json`. Nothing executable reads that file; it is a stale audit
  derivation, not a live pointer.
- **Loss register.** `LOSSES.md` carries the inherited losses and the eight `decision_needed`
  entries, seven of which are a human's to answer. Nothing in this tree closes them.

## Repository layout

| Path | Holds |
|---|---|
| `CLAUDE.md` | Auto-loaded into every fire. The precedence ladder, the ownership table, the length caps, the operational rules. Part of the resident set. |
| `agents/roster.json` | The actor set and each actor's `class` — the single source every script reads instead of hardcoding actor names |
| `agents/prompts/lead/` | The one prompt family: the `lead.txt` loader, `refs/lead.md` (the operating body), `refs/INDEX.md` |
| `agents/adjudicators/` | The frozen sha256-pinned adjudication prompts, their registry, and `bin/adjudicate.sh` |
| `agents/communications/` | `PROTOCOL.md` and the script spine — the locked appenders, the acceptance engines, `preflight_check.sh`, `comms_check.sh`, `watchdog_monitor.sh`, the bootstrap provisioner and exit checks |
| `agents/docs/` | `WORKFLOW.md`, `BOOTSTRAP.md`, `SPINE.md`, the restart contracts, `FIGURE_CERTIFICATION_PROTOCOL.md`, `lessons_general.md` |
| `agents/main/` | `inline_clauses.json` — the per-fire duty register — and its detectors |
| `docs/` | `ARCHITECTURE.md`, `SETUP.md`, `SECURITY.md`, `EXIT_CODE_CONTRACTS.md`, `ACCEPTANCE_ENGINES.md` |
| `.claude/` | The platform hooks `CLAUDE.md`'s compaction contract names — `precompact_checkpoint.py`, `postcompact_record.py`, the session-start battery and the appender/seal tripwires — plus `settings.json` |
| `runtime/` | Erasable run state. `reports/` is the live tree; only the `.gitkeep` skeleton is tracked, so a clone gets the shape and none of the state |
| `scripts/` | `harness_watch.sh`, `escalate.sh`, the launcher (clock install) and the transports |
| `model/` | Created at bootstrap. The science output: `src/`, `tests/`, `output/`, `reference/` |
| `_groundwork/` | Campaign 1's machine-readable groundwork. **Never part of the shipped system** |
| `REPORT.md` | The status of record — what was built, what was proved, what was not |
| `LOSSES.md` | The loss register carried forward from the reference system |

### `_groundwork/` layout

| Path | Holds |
|---|---|
| `_groundwork/00_inputs/` | Staged read-only reference: the three Desktop memos, the second-pass assessment, `BASELINE.md`, and `OPEN_QUESTIONS.md` |
| `_groundwork/01_inventory/` | `inventory.json`, `registries.txt` — the machine-readable inventory |
| `_groundwork/03_probes/` | Rerunnable probe scripts and `results/*.json` |
| `_groundwork/05_mapping/` | `mapping.json`, `parity_matrix.json` |
| `_groundwork/06_duties/`, `_groundwork/07_fixtures/`, `_groundwork/08_audit/` | Duty derivations, replay fixtures, and the audit probes |
| `_groundwork/REPORT.md` | The assessment of record |

The campaigns' numbered prose deliverables (`01_INVENTORY.md` … `09_CAMPAIGN_VALIDATION.md`) live
in each campaign's own `_artifacts/`, not here; `_groundwork/` holds the machine-readable
registries, the probe scripts and their results. The scaffolded `02_platform/`, `04_design/` and
`06_campaign2/` directories are therefore expected to stay empty.

## The reference system

`/home/david/fresh_system_rev1.1` @ `01aa15c` — **read-only, absolute.** It is the oracle this
harness is measured against and it is never written, at any rung of any ladder. See
`_groundwork/00_inputs/BASELINE.md` for the functional surface being preserved and the
prohibition's full scope.

Build-fresh-and-prove-parity was chosen over patching a clone precisely so that
`fresh_system_rev1.1` stays untouched and "no loss of functionality" becomes a checkable gate
rather than an assertion.

## The campaign arc

| | Campaign | What it does | Where it lives |
|---|---|---|---|
| **1** | `08.21/1agent-migration-groundwork` | Establishes what must be preserved, what the platform can actually do (probed, not assumed), the frozen target architecture, and a construction spec with a parity matrix. **Migrates nothing.** | `…/00. Actions for CC/08.2026/08.21/` |
| **2** | `08.22/1agent-migration-build-v2` | **Builds the harness in this tree** from the frozen architecture, then proves parity against the inventory row by row. | `…/00. Actions for CC/08.2026/08.22/` |
| **3** | `08.23/1agent-finalize` | Makes it startable, testable and honestly measured: the resident set, the checkers, this README, the launch command, the first commit, the test surface, the real adjudication channel, and the honest report. | `…/00. Actions for CC/08.2026/08.23/` |

## Provenance

Preceded by a verification pass over the three memos
(`_groundwork/00_inputs/AGENTIC_ARCHITECTURE_SECOND_PASS.md`, 2026-08-21) which found the memos'
stated decisive argument void against this tree, established that the acceptance verdict is
already ~85–95 % a deterministic program, and identified the two gaps a migration must not
inherit: the bootstrap authorship gap, and unmodelled session compaction.
