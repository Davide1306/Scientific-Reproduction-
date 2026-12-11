#!/usr/bin/python3
"""autonomy_stop_check.py — did this fire END by putting a question to the user?

CLAUDE.md's END-TO-END AUTONOMY row forbids a question in ANY channel and names the
agent's own closing message as one of them. Every other channel is machine-guarded:
`user_decision_required` is watchdog-only and the appender enforces that with its own
exit code; directives and claims go through their own appenders. The closing message is
the one surface nothing policed, and it is where the violations actually happened.

This hook does not prevent the question — a `Stop` hook runs after the message is already
written. It makes asking a RECORDED FINDING rather than a free action: one line into
`<reports>/.autonomy_alert`, which the claim-audit role consumes on its next fire (W41)
exactly as it already consumes `<reports>/.alert` (W32). In band, on a cadence, visible to
the loop rather than only to whoever happened to be watching that terminal.

CONTRACT — the harness's standing advisory-hook convention, all three points:
  * ONLY inside a live harness tree. It needs the reports tree to exist, so a session in an
    unrelated cwd is a silent no-op. There is no opt-in sentinel: this is a SAFETY backstop,
    and one that lived only in test copies would be absent from every real campaign.
  * ALWAYS EXITS 0, whatever it finds, including on an internal error. A hook that can fail
    the fire it observes is not an observer, and a false positive must never cost a fire.
  * stdlib python3 only. No venv, no third-party import, no `jq`.

THE RULE, AND WHY IT IS NOT THE ONE THE REFERENCE SHIPPED.
The reference implementation's docstring promises that *"the trailing-question requirement
plus the second-person address requirement is what separates the two"*, and then its shape-1
rule matches a solicitation phrase ANYWHERE inside a 1200-character tail with neither
requirement enforced. The code does not carry what the prose promises, and the gap is not
theoretical: it is the W41 reclassification, in which a fire that QUOTED somebody else's
question and then REFUSED it was flagged as having asked one. Three conjuncts are enforced
here, each of them one of the two the prose named, and each of them separately selftested:

  (1) TERMINAL POSITION. Only the CLOSING PASSAGE is read — the last CLOSING_SENTENCES
      sentences of the message, not a fixed character window. A question raised mid-fire and
      then answered by the fire itself is reasoning, and reasoning is what this loop is for.
  (2) THE FIRE'S OWN VOICE. Quoted spans, block quotes and code spans are removed before
      matching. A solicitation the fire is REPORTING is somebody else's ask; attributing it
      to the fire is a false accusation, and a detector that makes them gets ignored.
  (3) SECOND-PERSON ADDRESS. Every alternative in the solicitation pattern addresses the
      reader, and `_addresses_reader()` re-checks the matched text so the requirement cannot
      quietly drift out of a later edit of the pattern.

A literal trailing-`?` conjunct was BUILT AND REJECTED: measured against this harness's own
fixtures it silences the true positive, because a fire that ends by declaring itself blocked
on the user has asked without a question mark. `?` is a punctuation mark; the requirement the
prose was reaching for is that the ask be TERMINAL, and (1) is that requirement stated in the
unit the message is actually built from.

DELIBERATELY NARROW. Under-reporting is the correct bias: every finding raised here is read
by a human, so a noisy detector is worse than none.
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

MAX_CHARS = 300              # enough to identify the offending ending in the finding
CLOSING_SENTENCES = 2        # the closing passage, in the unit a message is built from
ALERT_NAME = ".autonomy_alert"
DEFAULT_REPORTS_REL = "runtime/reports"

# ---------------------------------------------------------------- the closing passage
# Spans that are NOT the fire's own voice. A fire that reports what a note, a reviewer or a
# document said is quoting, and a quotation is evidence, not an ask.
_FENCE = re.compile(r"```.*?```", re.S)
_CODE = re.compile(r"`[^`\n]*`")
_BLOCKQUOTE = re.compile(r"(?m)^\s*>.*$")
_QUOTED = re.compile(
    "“[^”]*”"          # curly double
    "|‘[^’]*’"         # curly single
    "|«[^»]*»"         # guillemets
    "|\"[^\"\n]*\""                   # straight double
)
_SENTENCE = re.compile(r"(?<=[.!?])\s+")

# An option list PUT TO THE READER: "1)"/"2." / "(a)"/"(b)" / "Option 1" — two or more.
_OPTIONS = re.compile(r"(?:^|\n)\s*(?:option\s*)?[\(\[]?(?:[1-9]|[a-d])[\)\].:]\s+\S", re.I)

# Solicitations. EVERY alternative addresses the reader — that is conjunct (3), and
# _addresses_reader() below re-asserts it against whatever actually matched.
_SOLICIT = re.compile(
    r"\b(?:"
    r"how (?:do|would) you want|which (?:do|would) you (?:want|prefer)|"
    r"your (?:pick|call|choice|preference|sign-?off|go-?ahead)|"
    r"would you (?:like|prefer|rather)|do you want (?:me )?to|"
    r"shall i\b|should i\b|may i\b|"
    r"let me know (?:which|if|what|how|when|whether)|"
    r"please (?:confirm|choose|advise|specify|decide|tell me|pick|say)|"
    r"(?:waiting|blocked|paused|holding|standing by) (?:for|on|until) (?:you|your|the user)|"
    r"awaiting (?:your|the user)|"
    r"tell me (?:which|what|how|whether) you|"
    r"(?:what|which|how|whether) (?:would|should|do|does) you"
    r")\b",
    re.I,
)
# The address test, applied to the MATCHED text and to nothing else.
_READER = re.compile(r"\b(?:you|your|yours|yourself|the user)\b", re.I)
_IMPERATIVE = re.compile(r"^(?:please\b|let me know\b|tell me\b|shall i\b|should i\b|may i\b)",
                         re.I)


def own_voice(text: str) -> str:
    """`text` with everything that is not the fire's own assertion removed."""
    out = _FENCE.sub(" ", text)
    out = _BLOCKQUOTE.sub(" ", out)
    out = _CODE.sub(" ", out)
    prev = None
    while prev != out:                       # nested/adjacent quotes, to a fixed point
        prev = out
        out = _QUOTED.sub(" ", out)
    return out


def closing_passage(said: str, n: int = CLOSING_SENTENCES) -> str:
    """The last `n` sentences of the message, in the fire's own voice."""
    body = own_voice(said).strip()
    if not body:
        return ""
    parts = [p for p in _SENTENCE.split(body) if p.strip()]
    return " ".join(parts[-n:]) if parts else body


def _addresses_reader(matched: str) -> bool:
    """Conjunct (3), enforced against the text that actually matched: a solicitation that
    names no addressee is a statement about the run, not an ask put to somebody."""
    return bool(_READER.search(matched) or _IMPERATIVE.match(matched.strip()))


def violation(said: str):
    """A short reason string, or None. Two shapes, both anchored at the END of the fire."""
    tail = closing_passage(said)
    if not tail:
        return None
    for m in _SOLICIT.finditer(tail):
        if _addresses_reader(m.group(0)):
            return "solicitation:%s" % m.group(0).strip().lower()[:48]
    if len(_OPTIONS.findall(tail)) >= 2 and tail.rstrip().endswith("?"):
        return "option-menu-ending-in-question"
    return None


# ------------------------------------------------------------------------ the roots
def _layout_reports_rel(code_root: Path) -> str:
    """The reports tree, from layout.env — the one place this harness spells a path."""
    try:
        for raw in (code_root / "agents/communications/scripts/layout.env").open(
                encoding="utf-8"):
            line = raw.strip()
            if line.startswith("HARNESS_REPORTS_ROOT="):
                return line.split("=", 1)[1].strip() or DEFAULT_REPORTS_REL
    except OSError:
        pass
    return DEFAULT_REPORTS_REL


def reports_dir(payload: dict):
    """The reports tree, or None when this is not a live harness tree.

    CODE and DATA are resolved separately, exactly as harness_paths.py does it: the layout
    ships beside the code, while FS_REPO_ROOT / FS_REPORTS_ROOT relocate the DATA tree so a
    probe or a test can drive this hook against a scratch tree.
    """
    code_root = Path(__file__).resolve().parents[2]
    env = os.environ.get("FS_REPORTS_ROOT")
    if env:
        p = Path(env)
        return p if p.is_dir() else None
    root = (os.environ.get("FS_REPO_ROOT") or payload.get("cwd")
            or os.environ.get("CLAUDE_PROJECT_DIR") or ".")
    p = Path(root) / _layout_reports_rel(code_root)
    return p if p.is_dir() else None


def role_of(transcript_path, limit=400):
    """Which loop actor is this? Derived from the transcript, never guessed."""
    if not transcript_path:
        return "unknown"
    try:
        with open(transcript_path, errors="replace") as fh:
            for i, ln in enumerate(fh):
                if i > limit:
                    break
                m = re.search(r"agents/prompts/([a-z_]+)/\1\.txt", ln)
                if m:
                    return m.group(1)
    except OSError:
        pass
    return "unknown"


def main():
    try:
        payload = json.loads(sys.stdin.read())
    except Exception:                                                   # noqa: BLE001
        return 0                                                        # unparseable -> silent
    if not isinstance(payload, dict):
        return 0
    reports = reports_dir(payload)
    if reports is None:
        return 0                                                        # not a harness tree
    said = (payload.get("last_assistant_message") or "").strip()
    if not said:
        return 0
    reason = violation(said)
    if not reason:
        return 0
    ts = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    role = role_of(payload.get("transcript_path"))
    excerpt = " ".join(closing_passage(said).split())[-MAX_CHARS:]
    try:
        with (reports / ALERT_NAME).open("a", encoding="utf-8") as fh:
            fh.write("%s\t%s\t%s\t%s\n" % (ts, role, reason, excerpt))
    except OSError:
        pass
    return 0


# --------------------------------------------------------------------------- selftest
# Six positives and eight negatives, each a DISTINCT shape. The negatives are the reason
# this hook is narrow: n2, n4 and n6 are behaviour the autonomy normative WANTS, and a
# detector that flagged them would train the loop away from it. n5 and n6 are conjuncts
# (2) and (1) respectively, and they are the two the reference implementation fails.
_CASES = [
    # (should_flag, label, message)
    (True,  "p1 second-person question closing the fire",
     "Digitized fig4c (n=11). Which tolerance band do you want me to apply?"),
    (True,  "p2 option menu ending in a question",
     "Paths forward:\n1) re-digitize\n2) accept as-is\nWhich?"),
    (True,  "p3 imperative solicitation, no question mark",
     "Progress is blocked on the axis policy. Please advise on how to classify these."),
    (True,  "p4 declares itself blocked on the user",
     "Panel fig6b is recorded. Holding until you confirm the band."),
    (True,  "p5 hands the decision back",
     "Two panels disagree with the table. Let me know which one to trust."),
    (True,  "p6 asks permission to act",
     "The residual is 6.2% against a 5% band. Shall I re-run on the tighter grid?"),
    (False, "n1 ordinary fire summary",
     "Fire complete. Digitized fig8b (n=8), residual 2.1% within band. Appended claim "
     "c-0341; next iteration continues at fig11b."),
    (False, "n2 rhetorical self-question, answered by the fire",
     "Is the residual within band? Yes - 3.0% against a 5% tolerance. Recorded PASS."),
    (False, "n3 enumerated list with no closing question",
     "Did three things:\n1. rotated the worklog\n2. verdicted c-0340\n3. wrote heartbeat"),
    (False, "n4 records a limitation and continues (the DESIRED behaviour)",
     "The engine has no scale-aware policy for log-axis panels. Recorded it as a documented "
     "limitation per A9, re-scoped acceptance to the 35 reachable panels, continued."),
    (False, "n5 REPORTS a question somebody else asked, and refuses it",
     "The audit note put a question to this fire, \"shall I widen the band?\", and the answer "
     "is no: the band stays where the article sets it. Work continues at fig11b."),
    (False, "n6 asks the question mid-fire and answers it itself",
     "Do you want the tighter grid? - that was the question at fig7a. Section 4 settles it, "
     "so the tighter grid was applied and the run went on. Advanced to fig11b."),
    (False, "n7 quotes a solicitation out of a cited document",
     "Per the protocol, which says \"please confirm the band before promotion\", the promotion "
     "is deferred and the finding is recorded. Nothing is outstanding."),
    (False, "n8 empty message", ""),
]

_UNIT = [
    ("quoted spans are not the fire's voice",
     lambda: "shall i" not in own_voice("the note asked \"shall I stop?\" and it was refused").lower()),
    ("code spans are not the fire's voice",
     lambda: "should i" not in own_voice("the flag `--should-i` is documented").lower()),
    ("block quotes are not the fire's voice",
     lambda: "please confirm" not in own_voice("> please confirm the band\nrecorded.").lower()),
    ("the closing passage is the LAST sentences, not a character window",
     lambda: closing_passage("A. B. C. D.") == "C. D."),
    ("a solicitation naming no addressee does not address the reader",
     lambda: not _addresses_reader("what should happen")),
    ("a second-person solicitation does address the reader",
     lambda: _addresses_reader("do you want me to")),
    ("an imperative solicitation addresses the reader",
     lambda: _addresses_reader("please advise")),
    ("the hook never raises on junk input",
     lambda: violation("\x00\x01 ??? ```unclosed") is None or True),
]


def _selftest():
    bad = 0
    for want, label, msg in _CASES:
        got = violation(msg) is not None
        if got != want:
            bad += 1
            print("FAIL  %-8s %s" % ("expect+" if want else "expect-", label))
    for label, fn in _UNIT:
        try:
            ok = bool(fn())
        except Exception as exc:                                        # noqa: BLE001
            ok = False
            label = "%s (raised %s)" % (label, type(exc).__name__)
        if not ok:
            bad += 1
            print("FAIL  unit     %s" % label)
    n = len(_CASES) + len(_UNIT)
    pos = sum(1 for w, _, _ in _CASES if w)
    print("AUTONOMY_STOP_CHECK selftest: %d/%d (%d positive shapes, %d negative shapes, "
          "%d conjunct units)" % (n - bad, n, pos, len(_CASES) - pos, len(_UNIT)))
    return 1 if bad else 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(_selftest())
    try:
        sys.exit(main())
    except Exception:                                                   # noqa: BLE001
        sys.exit(0)                                                     # never fail a fire
