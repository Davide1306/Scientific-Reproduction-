#!/usr/bin/bash -p
# session_start_battery.sh — the SessionStart integrity snapshot. REPORT-ONLY. ALWAYS EXIT 0.
#
# WHAT IT IS. The implementation half of mapping row HOOK.SessionStart (and the port of
# HOOK.impl.session_start_comms_check.sh): every fire begins with the canonical state loaded
# and an integrity snapshot in the session's starting context. It runs the battery task 4
# built — agents/communications/scripts/comms_check.sh --session-start, which shells
# preflight_check.sh first — and writes its own snapshot under
# runtime/06_surfaces/hooks/sessionstart/.
#
# IT OBSERVES; IT DOES NOT GATE. agents/adjudicators/HOOKS.md's `hook-independence:` lines are
# binding on this file: every BLOCKING guarantee of this harness lives in the appenders, because
# an appender is a script and survives `--settings disableAllHooks:true`. This hook is evidence.
# It exits 0 whatever the battery says, so a failing check never gates a session — the reference's
# own header bound its port the same way.
#
# THE MEASURED LIMIT, and it is not a footnote:
# _groundwork/03_probes/results/oq15_subagent_inherits_project_settings.json (status: confirmed)
# measured that ["SessionEnd","SessionStart","Stop","UserPromptSubmit"] fire FOR THE PARENT ONLY
# while ["PostToolUse","PreToolUse","SubagentStart","SubagentStop"] fire INSIDE the delegate.
# A DELEGATED STEP THEREFORE NEVER GETS THIS SNAPSHOT. What that costs is named in
# _artifacts/06_ESCALATION_AND_HOOKS.md under `## The session-start battery`.
#
# NO SCRIPT NAME IS HARDCODED THAT WAS NOT RE-DERIVED: the roots come from layout.env through
# layout.sh (the ONE place a path is spelled at run time), and the member list comes from
# comms_check.sh's own ALL_CHECKS line plus the report it writes — never from a list kept here.
#
# WHAT IT WRITES. Its own snapshot under runtime/06_surfaces/hooks/sessionstart/, plus whatever
# the battery writes on its own account (its report file, and preflight's two declared idempotent
# repairs: mkdir -p of the reports subtree, and rm -f of a MALFORMED .session_id.txt). Set
# FS_REPORTS_ROOT per-invocation to point all of that at a scratch tree.
#
# Env, read per invocation: SESSIONSTART_EVIDENCE (snapshot dir) · BATTERY_TIMEOUT (default 240).
# Exit: 0, always.
set -u

SELF_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$SELF_DIR/../.." && pwd)"
PAYLOAD="$(cat 2>/dev/null || true)"

EVID="${SESSIONSTART_EVIDENCE:-$ROOT/runtime/06_surfaces/hooks/sessionstart}"
mkdir -p "$EVID" 2>/dev/null || true
TS="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"

# --- the roots, from layout.env and nowhere else -----------------------------
SCRIPTS=""
if [ -r "$ROOT/agents/communications/scripts/layout.sh" ]; then
  # The ONE relative hop this file spells — the same hop, for the same reason, as
  # agents/adjudicators/hook_record_attribution.py: a file outside the scripts tree cannot
  # bootstrap into layout.env without naming the scripts tree once.
  SELF_DIR_SAVE="$SELF_DIR"
  SELF_DIR="$ROOT/agents/communications/scripts"
  # shellcheck disable=SC1090
  . "$ROOT/agents/communications/scripts/layout.sh" 2>/dev/null || true
  SCRIPTS="${HARNESS_SCRIPTS:-}"
  SELF_DIR="$SELF_DIR_SAVE"
fi
BATTERY="${SCRIPTS:-}/comms_check.sh"

OUT="$EVID/battery_$STAMP.out"
SNAP="$EVID/snapshot_$STAMP.json"
RC=""
DECLARED=""
if [ -n "${SCRIPTS:-}" ] && [ -x "$BATTERY" ]; then
  DECLARED="$(sed -n 's/^ALL_CHECKS="\(.*\)"$/\1/p' "$BATTERY" | head -1)"
  timeout "${BATTERY_TIMEOUT:-240}" bash "$BATTERY" --session-start > "$OUT" 2>&1
  RC=$?
else
  printf 'session_start_battery: comms_check.sh not found under %s — the registration resolves to nothing.\n' "${SCRIPTS:-<unresolved>}" > "$OUT"
  RC=127
fi

EVID="$EVID" OUT="$OUT" SNAP="$SNAP" RC="$RC" TS="$TS" ROOT="$ROOT" \
BATTERY="$BATTERY" DECLARED="$DECLARED" PAYLOAD="$PAYLOAD" \
REPORTS="${HARNESS_REPORTS:-}" python3 - <<'PY'
import json, os, re, sys
env = os.environ
try:
    payload = json.loads(env.get("PAYLOAD") or "{}")
except (ValueError, TypeError):
    payload = {}
try:
    text = open(env["OUT"], encoding="utf-8", errors="replace").read()
except OSError:
    text = ""
# Per-member lines, named INDIVIDUALLY. Aggregation is what makes an omission invisible, so the
# snapshot records the declared member list beside the reported one and names the difference.
seen = {}
for line in text.splitlines():
    m = re.match(r"^(PASS|WARN|FAIL|SKIP)\s+([A-Za-z0-9_]+)\s+—?\s*(.*)$", line)
    if m:
        seen[m.group(2)] = {"status": m.group(1), "evidence": m.group(3)[:400]}
declared = [x for x in (env.get("DECLARED") or "").split() if x]
missing = sorted(set(declared) - set(seen))
extra = sorted(set(seen) - set(declared))
summary = ""
for line in text.splitlines():
    if line.startswith("COMMS_CHECK SUMMARY"):
        summary = line.strip()
snap = {
    "ts": env["TS"], "hook": "session_start_battery.sh", "advisory": True,
    "always_exits_0": True,
    "hook_event_name": payload.get("hook_event_name"),
    "session_id": payload.get("session_id"),
    "source": payload.get("source"),
    "cwd": payload.get("cwd"),
    "payload_keys": sorted(payload.keys()),
    "battery": env["BATTERY"], "battery_exit": int(env["RC"] or -1),
    "reports_root": env.get("REPORTS") or None,
    "declared_members": declared, "reported_members": sorted(seen),
    "declared_not_reported": missing, "reported_not_declared": extra,
    "members": seen, "summary_line": summary, "output_file": env["OUT"],
    "oq15_limit": ("SessionStart fires FOR THE PARENT ONLY (oq15, confirmed): a delegated step "
                   "never receives this snapshot."),
}
with open(env["SNAP"], "w", encoding="utf-8") as fh:
    json.dump(snap, fh, indent=1, sort_keys=True)
counts = {}
for v in seen.values():
    counts[v["status"]] = counts.get(v["status"], 0) + 1
print("session-start battery (advisory, non-blocking): %s | members reported=%d declared=%d%s"
      % (", ".join("%s %s" % (counts[k], k) for k in sorted(counts)) or "no member line parsed",
         len(seen), len(declared),
         ("" if not missing else " | DECLARED BUT NOT REPORTED: " + ",".join(missing))))
if summary:
    print(summary)
for name in sorted(seen):
    if seen[name]["status"] in ("FAIL", "WARN"):
        print("  %-6s %s — %s" % (seen[name]["status"], name, seen[name]["evidence"][:220]))
print("snapshot: %s" % env["SNAP"])
PY

exit 0
