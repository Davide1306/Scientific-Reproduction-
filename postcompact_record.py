#!/usr/bin/python3
"""postcompact_record.py -- record the compaction boundary and leave the agent a note it can read.

NEW CAPABILITY, NOT A PORT: the reference settings.json carries no PostCompact entry.

WHAT IT RECORDS, and where each field comes from.
  * `trigger` and `compact_summary` off the PostCompact payload. oq09 captured the PostCompact
    key set VERBATIM off the wire -- ["compact_summary","cwd","hook_event_name","prompt_id",
    "session_id","transcript_path","trigger"] -- so the live key is `trigger`. The DOCUMENTED
    key `trigger_reason` is not what arrives and nothing here reads it.
  * `compactMetadata` (trigger, preTokens, durationMs, preservedSegment, preservedMessages) read
    out of the transcript at the payload's own `transcript_path`. EVERY hook payload carries
    that path, and that is how the boundary is reachable at all: it is the only place preTokens
    is written down.

HOW IT REACHES THE AGENT: oq09's mechanism m1 -- a file the agent reads -- reached the agent on
all four counts it was measured on (sentinel written, the agent's own tool call read it, the
agent's own text reported the boundary, the operator's exact token was used). m2
(`additionalContext`) reached the model's records 17 times and was NOT quoted back, deliberately:
the notice is PHRASED AS INFORMATION, NOT AS AN INSTRUCTION, because an earlier variant of that
probe had its imperative injected instruction refused by the model as untrusted content. The note
this file drops is therefore a statement of fact with no imperative in it.

WHERE IT WRITES: runtime/06_surfaces/hooks/compaction/ only. Never a live ledger.
EXIT: always 0 -- PostCompact is after the fact and this hook observes.
Stdlib only.
"""
from __future__ import annotations

import datetime
import json
import os
import sys
from pathlib import Path

_SELF = Path(__file__).resolve()
_REPO = _SELF.parents[2]
_EVID = _REPO / "runtime" / "06_surfaces" / "hooks" / "compaction"

_META_KEYS = ("trigger", "preTokens", "durationMs", "preservedSegment", "preservedMessages")


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _boundaries(transcript_path: str):
    """Every compact_boundary record in the transcript, with its compactMetadata.

    The transcript is JSONL; a record is a boundary when it carries compactMetadata or when
    its subtype names a compact boundary. Both spellings are accepted because the shape is
    the platform's, not this harness's, and a reader that insisted on one would go blind on
    a rename."""
    found = []
    if not transcript_path or not os.path.isfile(transcript_path):
        return found, "transcript not readable at %r" % transcript_path
    try:
        with open(transcript_path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if not line or "compact" not in line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                meta = rec.get("compactMetadata")
                sub = str(rec.get("subtype") or "")
                if not isinstance(meta, dict) and "compact_boundary" not in sub:
                    continue
                found.append({
                    "type": rec.get("type"), "subtype": rec.get("subtype"),
                    "timestamp": rec.get("timestamp"), "uuid": rec.get("uuid"),
                    "compactMetadata": {k: (meta or {}).get(k) for k in _META_KEYS}
                    if isinstance(meta, dict) else None,
                })
    except OSError as exc:
        return found, "transcript unreadable: %s" % exc
    return found, None


def main() -> int:
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except (ValueError, TypeError):
        payload = {}

    evid = Path(os.environ.get("POSTCOMPACT_EVIDENCE") or str(_EVID))
    transcript = payload.get("transcript_path") or ""
    bounds, err = _boundaries(transcript)
    summary = payload.get("compact_summary")
    trigger = payload.get("trigger")

    record = {
        "ts": _now(), "hook": "postcompact_record.py",
        "hook_event_name": payload.get("hook_event_name"),
        "session_id": payload.get("session_id"), "prompt_id": payload.get("prompt_id"),
        "cwd": payload.get("cwd"), "transcript_path": transcript,
        "payload_keys": sorted(payload.keys()),
        "trigger": trigger,
        "trigger_present": "trigger" in payload,
        "compact_summary_bytes": len(summary) if isinstance(summary, str) else None,
        "compact_summary_head": (summary or "")[:600] if isinstance(summary, str) else None,
        "boundaries_in_transcript": len(bounds),
        "boundaries": bounds[-5:],
        "transcript_error": err,
    }
    try:
        evid.mkdir(parents=True, exist_ok=True)
        out = evid / ("postcompact_%s_%s.json" % ((payload.get("session_id") or "nosid")[:12],
                                                  _now().replace(":", "")))
        out.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        with open(evid / "boundaries.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"ts": record["ts"], "session_id": record["session_id"],
                                 "trigger": trigger, "boundaries": len(bounds),
                                 "file": str(out)}, sort_keys=True) + "\n")
    except OSError:
        return 0

    # m1 -- the file the agent reads. INFORMATION, not an instruction: oq09 measured that an
    # imperative injected notice was refused by the model as untrusted content, and that the
    # informational phrasing reached the agent on all four counts.
    last = bounds[-1]["compactMetadata"] if bounds and bounds[-1].get("compactMetadata") else {}
    try:
        (evid / "COMPACT_SEEN.md").write_text(
            "# COMPACT-SEEN\n\n"
            "A context compaction boundary was crossed in this session.\n\n"
            "- recorded at: %s\n- session_id: %s\n- trigger (the live payload key; the\n"
            "  documented `trigger_reason` is not what arrives): %s\n"
            "- compact_summary bytes: %s\n- compact_boundary records in the transcript: %d\n"
            "- last compactMetadata: %s\n- full record: %s\n- pre-boundary checkpoints: %s\n\n"
            "This file is a statement of what happened. It asks for nothing.\n"
            % (record["ts"], record["session_id"], trigger,
               record["compact_summary_bytes"], len(bounds),
               json.dumps(last, sort_keys=True), str(out), str(evid / "checkpoints.jsonl")),
            encoding="utf-8")
    except OSError:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
