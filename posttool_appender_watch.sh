#!/usr/bin/bash -p
# posttool_appender_watch.sh — the PostToolUse(Bash) wrapper task 5's HOOKS.md asks task 6 to write.
#
# Usage (from .claude/settings.json):  posttool_appender_watch.sh <abs path to adjudicate.sh>
#
# IT DOES EXACTLY TWO THINGS, and neither of them is a gate.
#
#  (1) THE FAST STREAM SLICE — mapping row HOOK.impl.posttool_comms_check.sh, ported: "it reads
#      the hook's stdin JSON, detects an appender invocation, and runs only the fast
#      stream-validate slice, never blocking or failing a tool call". The appender set is
#      RE-DERIVED from the scripts tree at run time (append_*.sh), never listed here.
#
#  (2) FIRES THE INVOCATION GATE after a call to append_claim.sh — agents/adjudicators/HOOKS.md,
#      task 5 segment 2: "inspect the command string for a call to append_claim.sh and, when it
#      finds one, run adjudicate.sh --fire-due and exit 0 whatever the gate returns"; and task 5
#      segment 3: the same, "when that call exited with the appender's countersign code" (7).
#      BOTH requests are satisfied by firing on either outcome, which is safe because the gate is
#      idempotent by construction — "a receipt already dispatched or consumed for the same point
#      and subject is refused with exit 6 — so firing it more often than necessary costs a
#      refusal and never a duplicate". The row records which outcome it saw.
#
# THIS FILE IS NOT WHERE ANY GUARANTEE LIVES. HOOKS.md's `hook-independence:` lines are binding:
# the countersign rule is inside append_claim.sh and refuses whether or not this hook ever runs;
# what a disabled hook costs is AUTOMATIC firing, which is liveness, never soundness.
#
# Env, per invocation: APPENDER_WATCH_EVIDENCE · APPENDER_WATCH_TIMEOUT (default 90).
# Exit: 0, always.
set -u
ADJ="${1:-}"
SELF_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$SELF_DIR/../.." && pwd)"
PAYLOAD="$(cat 2>/dev/null || true)"
EVID="${APPENDER_WATCH_EVIDENCE:-$ROOT/runtime/06_surfaces/hooks}"
mkdir -p "$EVID" 2>/dev/null || true

SCRIPTS=""
if [ -r "$ROOT/agents/communications/scripts/layout.sh" ]; then
  SELF_DIR_SAVE="$SELF_DIR"; SELF_DIR="$ROOT/agents/communications/scripts"
  # shellcheck disable=SC1090
  . "$ROOT/agents/communications/scripts/layout.sh" 2>/dev/null || true
  SCRIPTS="${HARNESS_SCRIPTS:-}"; SELF_DIR="$SELF_DIR_SAVE"
fi

# The appender set, re-derived. A name typed here would be a second place it is written down.
APPENDERS=""
if [ -n "$SCRIPTS" ] && [ -d "$SCRIPTS" ]; then
  for f in "$SCRIPTS"/append_*.sh; do [ -e "$f" ] || continue; APPENDERS="$APPENDERS $(basename "$f")"; done
fi

CMD="$(printf '%s' "$PAYLOAD" | python3 -c 'import json,sys
try: p=json.load(sys.stdin)
except Exception: p={}
print(((p.get("tool_input") or {}).get("command") or "").replace("\n"," "))' 2>/dev/null || true)"
RESP="$(printf '%s' "$PAYLOAD" | python3 -c 'import json,sys
try: p=json.load(sys.stdin)
except Exception: p={}
print(json.dumps(p.get("tool_response"))[:4000])' 2>/dev/null || true)"

HIT=""; CLAIM=0
for a in $APPENDERS; do
  case "$CMD" in *"$a"*) HIT="$HIT $a"; [ "$a" = "append_claim.sh" ] && CLAIM=1 ;; esac
done

FAST_RC=""; FIRE_RC=""; OUTCOME="n/a"
if [ -n "$HIT" ]; then
  if [ -x "${SCRIPTS:-}/comms_check.sh" ]; then
    timeout "${APPENDER_WATCH_TIMEOUT:-90}" bash "$SCRIPTS/comms_check.sh" --fast \
        > "$EVID/appender_watch_last_fast.out" 2>&1
    FAST_RC=$?
  else
    FAST_RC=127
  fi
fi
if [ "$CLAIM" = "1" ]; then
  case "$RESP" in
    *"COUNTERSIGN refusal"*) OUTCOME="claim_refused_countersign" ;;
    *"is_error\": true"*|*"is_error\":true"*) OUTCOME="claim_call_errored" ;;
    *) OUTCOME="claim_landed_or_unknown" ;;
  esac
  if [ -n "$ADJ" ] && [ -x "$ADJ" ]; then
    timeout "${APPENDER_WATCH_TIMEOUT:-90}" bash "$ADJ" --fire-due \
        > "$EVID/appender_watch_last_fire.out" 2>&1
    FIRE_RC=$?
  else
    FIRE_RC=127
  fi
fi

EVID="$EVID" CMD="$CMD" HIT="$HIT" CLAIM="$CLAIM" FAST_RC="${FAST_RC:-}" \
FIRE_RC="${FIRE_RC:-}" OUTCOME="$OUTCOME" ADJ="$ADJ" PAYLOAD="$PAYLOAD" python3 - <<'PY'
import json, os, datetime
e = os.environ
try: p = json.loads(e.get("PAYLOAD") or "{}")
except Exception: p = {}
row = {
 "ts": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
 "hook": "posttool_appender_watch.sh", "advisory": True,
 "session_id": p.get("session_id"), "agent_id": p.get("agent_id"),
 "tool_name": p.get("tool_name"), "command": e["CMD"][:600],
 "appenders_matched": e["HIT"].split(), "append_claim_seen": e["CLAIM"] == "1",
 "fast_slice_exit": int(e["FAST_RC"]) if e["FAST_RC"] else None,
 "gate": e["ADJ"] or None,
 "gate_fire_exit": int(e["FIRE_RC"]) if e["FIRE_RC"] else None,
 "claim_outcome": e["OUTCOME"],
 "note": ("The countersign rule is inside append_claim.sh and refuses whether or not this hook "
          "ran; a disabled hook costs automatic firing (liveness), never the refusal (soundness)."),
}
try:
    with open(os.path.join(e["EVID"], "appender_watch.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, sort_keys=True) + "\n")
except OSError:
    pass
if row["appenders_matched"]:
    print("appender watch: %s | fast-slice exit=%s | gate=%s"
          % (",".join(row["appenders_matched"]), row["fast_slice_exit"], row["gate_fire_exit"]))
PY
exit 0
