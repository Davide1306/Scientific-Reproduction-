#!/usr/bin/python3
"""precompact_checkpoint.py -- refuse the compaction boundary until canonical state is checkpointed.

NEW CAPABILITY, NOT A PORT. `/home/david/fresh_system_rev1.1/.claude/settings.json` carries no
`PreCompact` and no `PostCompact` entry (measured: 0 occurrences). Its absence is itself a
finding: the reference harness crosses every auto-compaction boundary with nothing written down
on either side of it.

WHAT THE MEASUREMENT SAYS. `_groundwork/03_probes/results/oq09_precompact_hook_and_boundary_detection.json`
(status: confirmed): PreCompact fires on a real auto-compaction boundary (fires=5 against 5
`system/compact_boundary` transcript records) with BOTH negative controls holding, and it CAN
REFUSE the boundary -- `exit 2` called 19 times with 0 boundaries following, `{"decision":"block"}`
20 times with 0 following, and BOTH RUNS STILL COMPLETED. The live payload keys are
["custom_instructions","cwd","hook_event_name","prompt_id","session_id","transcript_path","trigger"]:
THE KEY IS `trigger`, NOT the documented `trigger_reason`. This file reads `trigger`, tolerates
its absence, and never keys behaviour off the documented spelling.

THE SHARP EDGE, AND THE BOUND. Blocking is survivable but an UNBOUNDED blocker is a defect, not a
stronger guarantee: a hook that refuses forever wedges a session against its context ceiling with
no way out, and oq09 measured that compaction fires at preTokens [73018, 69551, 77002, 76242]
against a declared 100k window -- 69-77% of it, not at it -- so the refusals start well before the
ceiling and there is real room to burn. This file therefore carries a REFUSAL COUNTER KEYED BY
session_id and, past PRECOMPACT_MAX_REFUSALS (default 3), ALLOWS and records `forced: true` with
the reason. Three, because every way this checkpoint can fail is deterministic -- an unresolvable
reports root, an unwritable evidence directory, an unreadable stream -- so a fourth identical
attempt cannot succeed where three failed, and 3 sits far inside the 19-20 consecutive refusals
oq09 measured as survivable.

WHAT IT CHECKPOINTS. The canonical-state pointers the BUILT spine already exposes -- state_io.py's
declared model (status.json, blockers.json, events.jsonl, claims.jsonl, heartbeats/, inbox/) plus
the branch selectors declared in agents/communications/scripts/sentinels.json -- resolved through
harness_paths.py, which is the ONE reader of layout.env. No schema is invented here: the
checkpoint is a POINTER record (path, present, bytes, sha256, rows) over files this harness
already owns, and it is written to runtime/06_surfaces/hooks/compaction/, NEVER into a live ledger.

EXIT: 0 checkpoint written (or forced past the bound) · 2 checkpoint failed, boundary REFUSED,
      with the reason on stderr naming exactly what could not be checkpointed.
Stdlib only.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

_SELF = Path(__file__).resolve()
_REPO = _SELF.parents[2]
# The ONE relative hop this file spells, the same hop and for the same reason as
# agents/adjudicators/hook_record_attribution.py: a file outside the scripts tree cannot
# bootstrap into layout.env without naming the scripts tree once. Every root below comes
# from harness_paths, never from a literal.
sys.path.insert(0, str(_REPO / "agents" / "communications" / "scripts"))

_EVID = _REPO / "runtime" / "06_surfaces" / "hooks" / "compaction"
_COUNTER = _EVID / "precompact_refusals.json"
_DEFAULT_BOUND = 3


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha_and_rows(path: Path):
    h = hashlib.sha256()
    rows = 0
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
            rows += chunk.count(b"\n")
    return "sha256:" + h.hexdigest(), rows


def _pointer(path: Path) -> dict:
    rec = {"path": str(path), "present": path.exists()}
    if not path.exists():
        rec["state"] = "absent"
        return rec
    if path.is_dir():
        rec["state"] = "dir"
        rec["entries"] = sorted(p.name for p in path.iterdir())
        return rec
    st = path.stat()
    digest, rows = _sha_and_rows(path)
    rec.update({"state": "file", "bytes": st.st_size, "sha256": digest,
                "rows": rows, "mtime": int(st.st_mtime)})
    return rec


def _bound() -> int:
    try:
        return max(0, int(os.environ.get("PRECOMPACT_MAX_REFUSALS", _DEFAULT_BOUND)))
    except ValueError:
        return _DEFAULT_BOUND


def _refusals(session_id: str) -> int:
    try:
        with open(_counter_path(), encoding="utf-8") as fh:
            return int((json.load(fh) or {}).get(session_id or "?", 0))
    except (OSError, ValueError, TypeError):
        return 0


def _counter_path() -> str:
    return os.environ.get("PRECOMPACT_COUNTER") or str(_COUNTER)


def _bump(session_id: str) -> int:
    path = _counter_path()
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh) or {}
    except (OSError, ValueError):
        data = {}
    key = session_id or "?"
    data[key] = int(data.get(key, 0)) + 1
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=1, sort_keys=True)
        os.replace(tmp, path)
    except OSError:
        pass
    return data[key]


def _evid_dir() -> Path:
    return Path(os.environ.get("PRECOMPACT_EVIDENCE") or str(_EVID))


def main() -> int:
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except (ValueError, TypeError):
        payload = {}

    session_id = payload.get("session_id") or ""
    # `trigger`, off the wire (oq09). The documented `trigger_reason` is not what arrives, and
    # nothing here keys behaviour off either: an absent trigger is tolerated.
    trigger = payload.get("trigger")

    failures = []
    pointers = {}
    reports_root = None
    try:
        import harness_paths                                    # noqa: E402
        reports_root = Path(harness_paths.REPORTS)
    except Exception as exc:                                    # noqa: BLE001
        failures.append("the reports root could not be resolved through "
                        "agents/communications/scripts/harness_paths.py (%s: %s)"
                        % (exc.__class__.__name__, exc))

    if reports_root is not None:
        canonical = ["status.json", "blockers.json", "events.jsonl", "claims.jsonl",
                     "heartbeats", "inbox", "sessions", "checkpoints", "locks"]
        for name in canonical:
            try:
                pointers[name] = _pointer(reports_root / name)
            except OSError as exc:
                failures.append("canonical pointer %s could not be read (%s)" % (name, exc))
        try:
            sent_reg = _REPO / "agents" / "communications" / "scripts" / "sentinels.json"
            with open(sent_reg, encoding="utf-8") as fh:
                reg = json.load(fh)
            sent = {}
            for sid, row in (reg.get("sentinels") or {}).items():
                rel = str(row.get("path") or "")
                if "{" in rel or not rel:
                    sent[sid] = {"path_template": rel, "state": "templated-skip"}
                    continue
                sent[sid] = {"path": str(reports_root / rel),
                             "present": (reports_root / rel).exists()}
            pointers["_sentinels"] = sent
        except (OSError, ValueError) as exc:
            failures.append("the sentinel registry could not be read (%s)" % exc)

    if os.environ.get("PRECOMPACT_FORCE_FAIL") == "1":
        # The deliberate-refusal injection point. It only ever makes this hook refuse MORE,
        # never less, which is why it is safe to ship: it is how the block arm and the bound
        # are demonstrated live (see runtime/06_surfaces/hooks/compaction_proof.json).
        failures.append("PRECOMPACT_FORCE_FAIL=1 was set for this invocation (deliberate refusal)")

    evid = _evid_dir()
    record = {
        "ts": _now(), "hook": "precompact_checkpoint.py", "hook_event_name":
            payload.get("hook_event_name"), "session_id": session_id, "trigger": trigger,
        "prompt_id": payload.get("prompt_id"), "cwd": payload.get("cwd"),
        "transcript_path": payload.get("transcript_path"),
        "payload_keys": sorted(payload.keys()),
        "reports_root": str(reports_root) if reports_root else None,
        "pointers": pointers, "failures": failures,
    }

    if not failures:
        try:
            evid.mkdir(parents=True, exist_ok=True)
            out = evid / ("checkpoint_%s_%s.json" % (session_id[:12] or "nosid", _now().replace(":", "")))
            out.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            with open(evid / "checkpoints.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"ts": record["ts"], "session_id": session_id,
                                     "trigger": trigger, "file": str(out),
                                     "verdict": "allowed"}, sort_keys=True) + "\n")
        except OSError as exc:
            failures.append("the checkpoint file could not be written under %s (%s)" % (evid, exc))

    if not failures:
        return 0

    n = _bump(session_id)
    bound = _bound()
    if n > bound:
        record["forced"] = True
        record["forced_reason"] = (
            "the checkpoint failed %d consecutive times for this session, past the declared "
            "bound of %d; ALLOWING the boundary. An unbounded refusal would wedge the session "
            "against its context ceiling with no way out, which is a defect and not a stronger "
            "guarantee. What could not be checkpointed: %s" % (n, bound, "; ".join(failures)))
        try:
            evid.mkdir(parents=True, exist_ok=True)
            with open(evid / "checkpoints.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"ts": record["ts"], "session_id": session_id,
                                     "trigger": trigger, "verdict": "forced",
                                     "refusals": n, "bound": bound,
                                     "failures": failures}, sort_keys=True) + "\n")
        except OSError:
            pass
        sys.stderr.write("precompact: " + record["forced_reason"] + "\n")
        return 0

    try:
        evid.mkdir(parents=True, exist_ok=True)
        with open(evid / "checkpoints.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"ts": record["ts"], "session_id": session_id,
                                 "trigger": trigger, "verdict": "blocked",
                                 "refusals": n, "bound": bound,
                                 "failures": failures}, sort_keys=True) + "\n")
    except OSError:
        pass
    sys.stderr.write(
        "precompact: REFUSING this compaction boundary (refusal %d of a bound of %d for this "
        "session). Canonical state was NOT checkpointed: %s\n" % (n, bound, "; ".join(failures)))
    return 2


if __name__ == "__main__":
    sys.exit(main())
