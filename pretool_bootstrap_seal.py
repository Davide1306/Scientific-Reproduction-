#!/usr/bin/python3
"""pretool_bootstrap_seal.py -- the PreToolUse bootstrap seal.

WHAT IT IS. A PREVENTIVE BOUNDARY OVER A SET OF FILESYSTEM PATHS, and nothing wider.
It refuses a tool call that names a protected path while the harness is still in its
bootstrap phase. It is NOT a guarantee about the ledger: per
agents/adjudicators/HOOKS.md's `hook-independence:` lines, every BLOCKING guarantee of
the adjudication layer lives in the appenders, because an appender is a script and
survives `--settings disableAllHooks:true` (oq15's negative control produced zero hook
records). This file may be switched off from outside the session. Read
`## What the seal cannot do` in _artifacts/06_ESCALATION_AND_HOOKS.md before relying on it.

WHY IT EXISTS IN THIS SHAPE. `_groundwork/03_probes/results/oq11_pretooluse_path_deny.json`
(status: confirmed) measured that a PreToolUse deny DOES read `tool_input.file_path` off its
stdin payload and refuse Write/Edit on exactly one path, conditioned on a sentinel, through
BOTH documented mechanisms -- and it measured the hole: a Bash redirect bypassed it, and a
Bash arm that is "a SUBSTRING TEST ON A COMMAND STRING RATHER THAN A REALPATH MATCH" is
defeated by any other spelling. THIS FILE RESOLVES EVERY CANDIDATE TOKEN TO ITS REALPATH AND
TESTS CONTAINMENT.

THE STATED GUARANTEE, so that it can be graded rather than assumed. This hook decides, from
the tool call it is handed, whether that call NAMES a protected path in a position that could
create, rewrite, rename or delete it. It refuses when it can decide that it does. It cannot
decide what a PROGRAM does: `bash <a script this hook did not read>` is one tool call whose
effects are invisible to any token scan, and no version of this file will ever refuse it on
its contents. Detection of that residue is `posttool_seal_tripwire.py`'s, and the blocking
guarantees of the ledger are the appenders'. Every closure claimed below is a closure over
SPELLINGS OF A NAMED PATH inside a command string, and that is the whole subject.

ENVIRONMENT, read PER INVOCATION, never exported by this file:
  SEAL_MANIFEST   the manifest JSON. Default: <repo>/runtime/06_surfaces/hooks/seal.json,
                  derived from THIS FILE's location, never from a hardcoded root.
  SEAL_MECHANISM  `exit2` (default) or `json`. oq11 measured both; both are shipped and both
                  are proved live in runtime/06_surfaces/hooks/seal_proof.json.
  SEAL_DIAG       optional path for the fail-open diagnostic row (default: beside the manifest).
  SEAL_DECISIONS  optional JSONL path. UNSET = no decision log, which is the shipped default.

GROUPS, THE FAIL-CLOSED TRANSITION AND THE EXECUTION ARM (campaign 08.26 task 4).

  GROUPS. The manifest may carry `groups`: a list of {name, sentinel, protect[], execute[],
  root} objects, each armed by its OWN sentinel. `groups` ABSENT MEANS ONE GROUP, the top-level
  `sentinel`/`protect` pair, and the ENFORCED SET is then exactly today's. It does NOT mean
  every decision is byte-identical to the shipped executable: the parser closures, the widened
  read heads, the ancestor arm and the cwd tracking below apply in BOTH configurations, and
  ten measured decisions differ. That is stated here rather than claimed away, because
  runtime/06_surfaces/hooks/seal_proof.json's cells must be re-derived, not copied forward.

  FAIL CLOSED, WITH A READ THAT STILL WORKS. A manifest that cannot be understood used to
  ALLOW: `echo '{}' > seal.json` disarmed every protection in one tool call. It now DENIES --
  but only writes. The READ/WRITE distinction is computed BEFORE the manifest is loaded, so a
  tree whose manifest is corrupt stays diagnosable. EIGHT cases, and they are NOT the same
  question:
    default-absent        SEAL_MANIFEST unset, default manifest absent, AND NO ARMING
                          EVIDENCE anywhere -> ALLOW. `runtime/**` is gitignored, so a fresh
                          `git clone` ships no seal.json at all; failing closed would brick a
                          tree that never armed anything.
    default-absent-armed  the default manifest is absent BUT this tree carries arming
                          evidence -- a phase sentinel under <repo>/runtime/reports, or a
                          latch under the out-of-tree state root -> DENY writes, allow reads.
                          THIS IS THE ANCESTOR-RENAME CLOSURE: moving the directory that holds
                          the manifest no longer reaches `allow`, because the tree it was
                          protecting is still armed.
    env-absent            SEAL_MANIFEST set explicitly at a path that is not there -> DENY.
    unparseable           it is there and json.load raises                         -> DENY
    empty-protect         it parses and no group declares a protected path         -> DENY
    no-sentinel           a group declares an EMPTY sentinel STRING                -> DENY
    legacy-orphan         `groups` present and a top-level entry no group covers    -> DENY
  A sentinel that is declared and whose FILE does not exist is none of these: that is the
  DISARMED negative control of rule 1 and it still ALLOWS.

  THE EXECUTION ARM. The run-phase group protects programs the run legitimately RUNS. A
  protected path is ALLOWED when THAT OCCURRENCE of it is the PROGRAM TOKEN of a plain
  execution. THE TEST IS PER OCCURRENCE, NOT PER PATH: naming a protected file as a program
  somewhere in a command does not vouch for a DIFFERENT occurrence of the same file as a
  redirection target or a data argument. `python -c`, `python -m`, `python -`, `bash -c`,
  `sh -c`, an interactive interpreter, an in-place flag and a protected path in any position
  other than a program position are all still refused.

WHAT ROUND 2 OF THE 08.26 CAMPAIGN ADDED -- NINE changes, each because a measured attack forced
it. Items 1-5 answer a FATAL finding of `_artifacts/04_ADVERSARIAL_SEAL.md`; items 6-9 answer
attacks this round found in its own design and closed before shipping it:

  1. IN-COMMAND CWD TRACKING. `cd <dir>; rm -f .RUN_PHASE` used to resolve the basename against
     payload["cwd"] -- the SESSION cwd, not the cwd after the `cd` -- and returned rc 0, which
     removed the run group's own sentinel in one call. Every segment of a command is now
     resolved against the cwd IN FORCE AT THAT SEGMENT, computed by walking `cd`/`pushd` with a
     literal argument. An unresolvable `cd` marks the command `cwd-unknown` and every relative
     token in it is then tested by BASENAME against the protected set: fail-closed, and loud.
  2. IN-COMMAND VARIABLE BINDING. `p=<dir>; printf x >> "$p/events.jsonl"` used to expand from
     the HOOK's environment, where `p` is unset. A `VAR=value` with a LITERAL value is visible
     in the same command and is now bound and used. A value this scan cannot compute
     (`$( )`, a backtick) marks the token `expansion-unknown` and it takes the basename test.
  3. QUOTE-AWARE REDIRECTION TARGETS. The target used to be found by a regex whose path class
     excluded the quote characters, so `> "<engine>"`, `>> "<engine>"` and `>| <engine>` all
     ran and rewrote a protected engine at rc 0. Targets are now read off the same quote-aware
     token list every other arm uses, and `>|` is in the operator set. `2>&1` and `>&2` are
     descriptor duplications, not file targets, and still do not refuse.
  4. THE ANCESTOR ARM. An ancestor is not contained in its descendant, so
     `mv <repo>/runtime/06_surfaces/hooks <...>X` was rc 0 and took the whole seal with it. A
     token that resolves to a PROPER ANCESTOR of a protected member, strictly inside the
     group's declared `root`, is now refused -- EXCEPT as the argument of `cd`/`pushd`, as a
     program position, as an OPTION VALUE (the previous token starts with `-`, which is what
     `--repo .` and `-C <root>` are), or in a command that only reads. The exemptions are what
     keep the recorded corpus at its measured denial count.
  5. THE ARMING LATCH. A group is ARMED when its sentinel exists OR its latch exists. The latch
     is a file under the out-of-tree state root (`$XDG_STATE_HOME/<repo name>/seal/`, the same
     convention `.claude/settings.json`'s FS_SEAL_MANIFEST already uses), written by whatever
     arms the phase. Removing the in-tree sentinel by ANY spelling -- including the ones no
     token scan can see -- therefore does not disarm the seal. `posttool_seal_tripwire.py`
     restores a sentinel whose latch still stands and records the restoration.
  6. GLOBS AND PROCESS SUBSTITUTIONS. A token carrying `*`, `?` or `[` is tested with `fnmatch`
     against every member path, so `rm -f <reports>/.RUN*` is refused whether or not the file
     exists yet. The body of a `<( ... )` is scanned as program text, like a heredoc body.
  7. THE VALUE HALF OF A `name=value` TOKEN. `dd of=<engine>`, `cp --target-directory=<dir>` and
     `sort --output=<engine>` put the path on the right of an `=`; the whole token realpaths to
     a literal contained in nothing. Both halves are now emitted as occurrences.
  8. IN-PLACE FLAGS IN EVERY SPELLING. The read arm disqualified a command carrying exactly
     `-i`, `--in-place`, `-o` or `--output`. `sed -i.bak s/a/b/ <engine>` and
     `sed --in-place=.bak ...` matched none of them and were vouched as READS while rewriting a
     protected file. The test is now a prefix match.
  9. A "PROGRAM" MUST BE A REGULAR FILE. `bash <a protected directory>` and `cd -` (whose OLDPWD
     is not knowable here) no longer inherit an exemption they cannot justify.

WHAT THIS FILE STILL CANNOT DO, stated once more because it is the thing most likely to be
presented as a new finding: it cannot read a program. `bash /tmp/x.sh`, `git apply /tmp/p.diff`
and `python3 -c "<base64 blob>"` are single tool calls whose effects are not in the command
string and are ALLOWED (measured). What the latch adds is that such a call can no longer DISARM
the seal: the group stays armed and `posttool_seal_tripwire.py` puts the sentinel back.
Renaming the repository ROOT is likewise unclosable -- it takes this file with it.

EXIT: 0 allow (silent) · 2 deny under SEAL_MECHANISM=exit2 · 0 with a permissionDecision:deny
      object on stdout under SEAL_MECHANISM=json.
Stdlib only. No third-party import, no venv, no network.
"""
from __future__ import annotations

import datetime
import fnmatch
import json
import os
import re
import shlex
import sys
from pathlib import Path

_SELF = Path(__file__).resolve()
# .claude/hooks/<this> -> parents[0]=hooks parents[1]=.claude parents[2]=<repo root>
_REPO = _SELF.parents[2]
_DEFAULT_MANIFEST = _REPO / "runtime" / "06_surfaces" / "hooks" / "seal.json"

# Keys of tool_input whose VALUE is a path.
_PATH_KEY = re.compile(r"(?i)(path|file|dir|dest|target)")
_NOT_A_TARGET = {"content", "new_string", "old_string", "new_source", "old_source",
                 "prompt", "description", "pattern", "command"}

_GLUE = re.compile(r">>|2>&1|2>|&>|>|<<<|<<|<|\|\||&&|\||;|&")
_ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=(.*)$", re.S)
_PATHISH = re.compile(r"[~$A-Za-z0-9_./+*?\[\]-]+")
_VARREF = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)")
_SUBSTITUTION = re.compile(r"`|\$\(")
_GLOBCHARS = re.compile(r"[*?\[]")

_READ_ONLY_HEADS = frozenset((
    "cat", "head", "tail", "wc", "ls", "stat", "file", "cmp", "diff", "od", "xxd", "nl",
    "grep", "egrep", "fgrep", "sha1sum", "sha224sum", "sha256sum", "sha384sum", "sha512sum",
    "md5sum", "b2sum", "cksum", "sum", "realpath", "readlink", "basename", "dirname",
    "pwd", "echo", "printf", "true", "test", "[", "cd", "sort", "uniq", "column",
    # WIDENED by campaign 08.26 task 4: measured over the 224 recorded run-phase calls,
    # plain READS of a protected program were being refused. None of these can write without
    # a flag (`-i`, `--in-place`, `-o`, `--output`) the check below already refuses, or a
    # redirection `_unvouched()` already refuses. `awk` is deliberately NOT here: `print >
    # "f"` writes from inside its program text, where no flag test can see it.
    "sed", "cut", "tr", "date", "comm", "join", "paste", "rev", "expand", "fold", "seq",
))
_SUBST = re.compile(r"[`]|\$\(|<\(")
_REDIR_ANY = re.compile(r"(?:\d?>>?|&>>?)\s*(&?[~$A-Za-z0-9_./+-]+|&-)")


def _unvouched(command: str) -> bool:
    """True when the command carries something this seal will not vouch for. A redirection
    to /dev/null or to another descriptor (`2>&1`, `>&2`, `2>&-`) is vouched: neither can
    create or rewrite a file. Every other redirection, and every substitution, is not."""
    if _SUBST.search(command):
        return True
    for m in _REDIR_ANY.finditer(command):
        t = m.group(1)
        if not (t == "/dev/null" or t.startswith("&")):
            return True
    for m in re.finditer(r">", command):
        if not any(a.start() <= m.start() < a.end() for a in _REDIR_ANY.finditer(command)):
            return True
    return False


_SPLIT_CMD = re.compile(r"\|\||&&|[;|&\n]")
_WRAPPERS = ("env", "command", "exec", "nice", "time", "sudo")
_EXEC_HEADS = frozenset(("bash", "sh", "dash", "python", "python2", "python3"))
_PY_VERSIONED = re.compile(r"^python3(?:\.\d+)?$")
_PY_INERT_FLAGS = frozenset(("-B", "-E", "-s", "-S", "-u", "-I", "-q", "-O", "-OO", "-b"))
_DURATION = re.compile(r"^\d+(?:\.\d+)?[smhd]?$")
# Operators after which the NEXT token is a FILE target. `>&` / `<&` duplicate a descriptor
# and are deliberately absent: `2>&1` names no file.
_REDIR_FILE_OP = frozenset((">", ">>", ">|", "<", "<<<", "&>", "&>>"))
_REDIR_FD_OP = frozenset((">&", ">>&", "<&"))
_SEG_OPS = frozenset((";", "&&", "||", "|", "&", "|&", "\n", "(", ")", ";;"))
_CD_HEADS = frozenset(("cd", "pushd"))
_HEREDOC_OPEN = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
_INNER_QUOTED = re.compile(r"""(['"])((?:(?!\1).)+)\1""", re.S)


def _heredoc_bodies(command: str):
    """Every heredoc body in `command`, as raw text."""
    out = []
    for m in _HEREDOC_OPEN.finditer(command):
        tag = m.group(2)
        rest = command[m.end():]
        end = None
        for line in rest.split("\n"):
            if line.strip() == tag:
                end = rest.index(line)
                break
        out.append(rest if end is None else rest[:end])
    return out


_PROCSUB = re.compile(r"[<>]\(")


def _procsub_bodies(command: str):
    """The body of every `<( ... )` / `>( ... )` process substitution.

    `bash <(echo "printf x > <engine>")` hands a program to bash on a file descriptor. The
    text is right there in the command string, but shlex with punctuation_chars splits it
    into fragments in which the redirection and the path never meet. Program text is program
    text however it is delivered, and this is the fourth delivery route after a heredoc, the
    argument of `-c`/`-e`, and a quoted literal inside a token.
    """
    out = []
    for m in _PROCSUB.finditer(command):
        depth, i = 1, m.end()
        while i < len(command) and depth:
            if command[i] == "(":
                depth += 1
            elif command[i] == ")":
                depth -= 1
            i += 1
        out.append(command[m.end():i - 1 if depth == 0 else len(command)])
    return out


def _inline_program_texts(command: str):
    """The argument of an interpreter's `-c` / `-e`: a program spelled INSIDE the command
    string, the same class as a heredoc body and closed the same way."""
    out = []
    try:
        toks = shlex.split(command, comments=False, posix=True)
    except ValueError:
        return out
    for i, t in enumerate(toks):
        if t in ("-c", "-e") and i + 1 < len(toks):
            out.append(toks[i + 1])
    return out


# `dd of=/x/y`, `cp --target-directory=/x/y`, `sort --output=/x/y`, `P=/x/y`: the PATH is the
# right-hand half of a token whose left half is a name or a flag. The whole token realpaths to
# a literal that is contained in nothing, which is how `dd if=/dev/null of=<engine>` and
# `cp --target-directory=<adjudicators> /etc/hostname` reached rc 0. Both halves are emitted.
_KV = re.compile(r"^(?:--?[A-Za-z0-9][A-Za-z0-9-]*|[A-Za-z_][A-Za-z0-9_]*)=(.+)$", re.S)


def _value_halves(tok: str):
    """`tok`, plus the right-hand half of any `name=value` / `--flag=value` it is."""
    out = [tok]
    m = _KV.match(tok)
    if m:
        v = m.group(1).strip().strip('"\'')
        if v and v != tok:
            out.append(v)
    return out


def _tok_segments(command: str):
    """(segments, degraded). A segment is a token list with its OPERATORS PRESERVED.

    shlex with `punctuation_chars` and `\\n` moved out of `whitespace` respects quoting across
    newlines AND emits `>`, `>>`, `>|`, `;`, `&&`, `|` as their own tokens, which is what makes
    a redirection target decidable WHATEVER ITS QUOTING -- the defect that let
    `python3 <engine> > "<engine>"` run and rewrite a protected engine in one call. On
    ValueError fall back to the plain regex split, which is what this file already did:
    FAIL-CLOSED, never more permissive.
    """
    try:
        lex = shlex.shlex(command, posix=True, punctuation_chars="();<>|&\n")
        lex.whitespace_split = True
        lex.whitespace = " \t\r"
        toks = list(lex)
    except ValueError:
        return [_PATHISH.findall(s) for s in _SPLIT_CMD.split(command) if s.strip()], True
    segs, cur = [], []
    for t in toks:
        if t in _SEG_OPS or (t and all(c in ";&|()\n" for c in t)):
            if cur:
                segs.append(cur)
            cur = []
        else:
            cur.append(t)
    if cur:
        segs.append(cur)
    return segs, False


def _resolve(raw: str, cwd: str) -> str:
    """expanduser -> expandvars -> (join cwd if relative) -> NON-STRICT realpath."""
    p = os.path.expanduser(raw)
    p = os.path.expandvars(p)
    if not os.path.isabs(p):
        p = os.path.join(cwd or os.getcwd(), p)
    return os.path.realpath(p)


def _contained(p: str, prot: str) -> bool:
    """p == prot, or p is INSIDE the directory prot. commonpath, never startswith."""
    if p == prot:
        return True
    try:
        return os.path.commonpath([p, prot]) == prot
    except ValueError:
        return False


def _expand_tok(tok: str, varmap: dict):
    """(expanded, unknown). `$VAR` / `${VAR}` are taken from the IN-COMMAND bindings first and
    the hook's own environment second. A command substitution, a backtick, or a name neither
    source can supply leaves `unknown` True, and the caller then falls back to a BASENAME test
    against the protected set rather than pretending the token resolved."""
    unknown = bool(_SUBSTITUTION.search(tok))

    def sub(m):
        nonlocal unknown
        name = m.group(1) or m.group(2)
        if name in varmap:
            return varmap[name]
        v = os.environ.get(name)
        if v is not None:
            return v
        unknown = True
        return ""

    return _VARREF.sub(sub, tok), unknown


def _analyse(command: str, cwd0: str):
    """Every path-shaped OCCURRENCE in a Bash command, with its KIND and the cwd in force.

    Returns (occurrences, degraded, cwd_unknown). An occurrence is a dict:
        spell   the token as written
        expand  the token after in-command variable binding
        kind    program | redirect-target | cd-arg | option-value | data | head |
                inline-program
        cwd     the cwd in force at that segment
        unknown True when the expansion could not be computed

    THE KIND IS PER OCCURRENCE. The same path may appear twice in one command with two kinds,
    and each is decided on its own: that is what stops `cp x <engine> && python3 <engine>`
    laundering the write through the execution arm.
    """
    scrubbed = command
    for body in _heredoc_bodies(command):
        if body:
            scrubbed = scrubbed.replace(body, "\n")
    segs, degraded = _tok_segments(scrubbed)
    occs = []
    cwd = cwd0
    cwds_seen = [cwd0]
    cwd_unknown = False
    varmap = {}

    for seg in segs:
        toks = list(seg)
        # Leading VAR=value assignments (RECORDED, so a later `$VAR` resolves) and the
        # wrappers whose own arguments must be stepped over.
        while toks:
            m = _ASSIGN.match(toks[0])
            if m and not toks[0].startswith("-"):
                name = toks[0].split("=", 1)[0]
                val, unk = _expand_tok(m.group(1).strip().strip('"\''), varmap)
                if not unk:
                    varmap[name] = val
                toks.pop(0)
                continue
            b = os.path.basename(toks[0])
            if b in _WRAPPERS or b in ("timeout", "nohup", "export", "set", "unset"):
                toks.pop(0)
                if b == "timeout":
                    while toks and (toks[0].startswith("-") or _DURATION.match(toks[0])):
                        toks.pop(0)
                continue
            break
        if not toks:
            continue

        head = os.path.basename(toks[0])
        prog_idx, cd_idx = set(), set()
        if head in _EXEC_HEADS or _PY_VERSIONED.match(head):
            j = 1
            if head.startswith("python"):
                while j < len(toks) and toks[j] in _PY_INERT_FLAGS:
                    j += 1
            if j < len(toks) and not toks[j].startswith("-") and toks[j] not in _REDIR_FILE_OP:
                prog_idx.add(j)
        elif toks[0] in (".", "source"):
            if len(toks) > 1:
                prog_idx.add(1)
        else:
            prog_idx.add(0)
        if head in _CD_HEADS:
            prog_idx.discard(0)
            for j in range(1, len(toks)):
                if not toks[j].startswith("-"):
                    cd_idx.add(j)
                    break

        expect_target = None
        prev_opt = False
        for k, t in enumerate(toks):
            if t in _REDIR_FILE_OP:
                expect_target = "file"
                prev_opt = False
                continue
            if t in _REDIR_FD_OP:
                expect_target = "fd"
                prev_opt = False
                continue
            if expect_target == "fd":
                expect_target = None
                prev_opt = False
                continue
            if expect_target == "file":
                kind = "redirect-target"
                expect_target = None
            elif k in prog_idx:
                kind = "program"
            elif k in cd_idx:
                kind = "cd-arg"
            elif k == 0:
                kind = "head"
            elif prev_opt:
                kind = "option-value"
            else:
                kind = "data"
            prev_opt = t.startswith("-") and len(t) > 1
            piece = t.strip().strip('"\'')
            if not piece or piece == "-":
                continue
            for sp in _value_halves(piece):
                exp, unk = _expand_tok(sp, varmap)
                occs.append({"spell": sp, "expand": exp, "kind": kind, "cwd": cwd,
                             "unknown": unk})

        # THE CWD MOVES. `cd <literal>` changes what every LATER segment's relative token
        # means. A `cd` this scan cannot resolve makes the rest of the command cwd-unknown,
        # which is a fail-closed state, not a licence.
        if head in _CD_HEADS and cd_idx:
            j = sorted(cd_idx)[0]
            if j < len(toks):
                exp, unk = _expand_tok(toks[j].strip().strip('"\''), varmap)
                if unk:
                    cwd_unknown = True
                else:
                    cwd = _resolve(exp, cwd)
                    if cwd not in cwds_seen:
                        cwds_seen.append(cwd)
        elif head in _CD_HEADS:
            if len(toks) > 1:
                cwd_unknown = True      # `cd -`, `cd --`: OLDPWD is not knowable here
            else:
                cwd = os.path.expanduser("~")
                if cwd not in cwds_seen:
                    cwds_seen.append(cwd)

    # Program text -- a heredoc body, the argument of `-c`/`-e`, and a quoted literal INSIDE a
    # token -- is scanned with the path-shaped-run regex and is NEVER vouched for by the
    # execution arm, because inside program text a write and an execution are indistinguishable.
    bodies = (_heredoc_bodies(command) + _inline_program_texts(command)
              + _procsub_bodies(command))
    try:
        flat = shlex.split(command, comments=False, posix=True)
    except ValueError:
        flat = _PATHISH.findall(command)
    for tok in flat:
        if "/" in tok:
            for m in _INNER_QUOTED.finditer(tok):
                bodies.append(m.group(2))
    # A BARE BASENAME INSIDE PROGRAM TEXT IS STILL A PATH. `cd <dir> && python3 - <<PY ...
    # open("figure_agreement.py","w") ... PY` names the engine with no slash in it, and the
    # cwd it resolves against is the one the `cd` set, not the session's. Program-text
    # tokens are therefore emitted once PER CWD THE COMMAND VISITS.
    for body in bodies:
        for t in _PATHISH.findall(body):
            if not t or t in (".", "..") or t.startswith("-"):
                continue
            exp, unk = _expand_tok(t, varmap)
            for c in cwds_seen:
                occs.append({"spell": t, "expand": exp, "kind": "inline-program",
                             "cwd": c, "unknown": unk})
    return occs, degraded, cwd_unknown


_INPLACE = re.compile(r"^(?:-i|--in-place|-o|--output|--suffix)(?:$|[=.])")


def _bash_reads_only(command: str) -> bool:
    """True ONLY when every command head in `command` cannot write and nothing in it is
    unvouched-for. FAIL-CLOSED: any doubt returns False and the seal refuses.

    Segmented with the QUOTE-AWARE `_tok_segments`, not `_SPLIT_CMD`: the raw regex cut
    through a quoted `grep` alternation and refused plain reads for a reason that had nothing
    to do with what the command did.
    """
    if _unvouched(command):
        return False
    segs, degraded = _tok_segments(command)
    if degraded:
        return False
    for toks in segs:
        toks = list(toks)
        while toks and (_ASSIGN.match(toks[0]) or os.path.basename(toks[0]) in _WRAPPERS):
            toks.pop(0)
        if not toks:
            continue
        if os.path.basename(toks[0]) not in _READ_ONLY_HEADS:
            return False
        # `-i`, but also `-i.bak`; `--in-place`, but also `--in-place=.bak`; `-o`/`--output`
        # in any spelling. `sed -i.bak s/a/b/ <engine>` and `sort --output=<engine> <engine>`
        # were vouched as READS by an exact-match test and each rewrites a protected file.
        if any(_INPLACE.match(t) for t in toks[1:]):
            return False
    return True


def _tool_candidates(tool_input: dict):
    """Every path-VALUED key of a path-taking tool's input."""
    out = []
    for key, val in (tool_input or {}).items():
        if key in _NOT_A_TARGET or not isinstance(val, str) or not val.strip():
            continue
        if _PATH_KEY.search(key):
            out.append((key, val))
    return out


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _manifest_path() -> str:
    return os.environ.get("SEAL_MANIFEST") or str(_DEFAULT_MANIFEST)


def _diag(manifest: str, row: dict) -> None:
    target = os.environ.get("SEAL_DIAG") or os.path.join(
        os.path.dirname(os.path.abspath(manifest)) or ".", "seal_violations.jsonl")
    try:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
    except OSError:
        pass


def _log(decision: str, **fields) -> None:
    target = os.environ.get("SEAL_DECISIONS")
    if not target:
        return
    row = {"ts": _now(), "decision": decision,
           "mechanism": (os.environ.get("SEAL_MECHANISM") or "exit2").strip().lower(),
           "manifest": _manifest_path()}
    row.update(fields)
    try:
        os.makedirs(os.path.dirname(os.path.abspath(target)) or ".", exist_ok=True)
        with open(target, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
    except OSError:
        pass


def _deny(reason: str) -> int:
    if (os.environ.get("SEAL_MECHANISM") or "exit2").strip().lower() == "json":
        json.dump({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }}, sys.stdout)
        sys.stdout.write("\n")
        return 0
    sys.stderr.write("BLOCKED by the bootstrap seal: " + reason + "\n")
    return 2


def _expand(p: str) -> str:
    return os.path.expandvars(os.path.expanduser(p or ""))


def _state_root(man=None) -> str:
    """The OUT-OF-TREE state root for this repo's seal latches.

    Same convention `.claude/settings.json` already ships for FS_SEAL_MANIFEST:
    `$XDG_STATE_HOME/<repo name>/seal` (XDG_STATE_HOME defaulting to ~/.local/state). A
    manifest may DECLARE `latch_root` instead, which is how a scratch demonstration points the
    latches somewhere harmless; the manifest is itself a protected member, so a declared root
    is exactly as trustworthy as the manifest.
    """
    if isinstance(man, dict) and isinstance(man.get("latch_root"), str) and man["latch_root"].strip():
        return _expand(man["latch_root"])
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"),
                                                            ".local", "state")
    return os.path.join(base, _REPO.name, "seal")


def _latch_path(root: str, name: str) -> str:
    return os.path.join(root, "ARMED." + re.sub(r"[^A-Za-z0-9_.-]", "_", str(name)))


def _store_root(man=None) -> str:
    """The PRISTINE STORE's root -- `<latch_root>/store` unless SEAL_STORE overrides it.

    This hook does not read the store's contents. It reads ONE fact: does an index exist for
    the groups that are armed. That is the only thing the PreToolUse layer can honestly do
    with it, and it is the thing that matters -- because since round 3 the GUARANTEE lives in
    `posttool_seal_tripwire.py`, which cannot verify or restore anything without it.
    """
    v = os.environ.get("SEAL_STORE")
    if v and v.strip():
        return v.strip()
    return os.path.join(_state_root(man), "store")


def _store_arms(man) -> set:
    """The group names the out-of-tree PRISTINE STORE says were armed when it was built.

    THE THIRD ARMING WITNESS. Round 2 had two -- the in-tree sentinel and the out-of-tree
    latch -- and one opaque program call that removed both disarmed the seal for good. The
    store has to exist for the post-hoc guarantee to hold at all and it already records which
    groups it was built for, so counting it costs nothing and means a disarm must destroy
    three paths in one tool call. RULE 1 IS RESTATED, NOT WEAKENED: sentinel absent AND latch
    absent AND no store record => disarmed => allow, immediately. A fresh clone has none of
    the three.
    """
    try:
        with open(os.path.join(_store_root(man), "INDEX.json"), encoding="utf-8") as fh:
            idx = json.load(fh)
        return set(idx.get("armed_at_build") or [])
    except (OSError, ValueError, TypeError, AttributeError):
        return set()


def _store_covers(man, names) -> bool:
    """True when the store's index carries a record set for every armed group named."""
    try:
        with open(os.path.join(_store_root(man), "INDEX.json"), encoding="utf-8") as fh:
            idx = json.load(fh)
        groups = idx.get("groups")
        if not isinstance(groups, dict):
            return False
        return all(isinstance(groups.get(n), dict) and (groups[n].get("members"))
                   for n in names)
    except (OSError, ValueError, TypeError):
        return False


def _arming_evidence() -> list:
    """Every reason to believe THIS TREE was armed, computed WITHOUT the manifest.

    This is what makes `default-absent` conditional. A fresh `git clone` has none of these and
    still allows; a tree whose manifest was renamed out from under the hook has at least one,
    and the absent manifest then fails CLOSED instead of allowing everything.
    """
    out = []
    for rel in ("runtime/reports/.BOOTSTRAP_PENDING", "runtime/reports/.RUN_PHASE"):
        p = str(_REPO / rel)
        if os.path.exists(p):
            out.append(p)
    root = _state_root(None)
    try:
        for n in sorted(os.listdir(root)):
            if n.startswith("ARMED."):
                out.append(os.path.join(root, n))
    except OSError:
        pass
    return out


def _ancestors_of(member: str, root: str):
    """Every PROPER ancestor directory of `member`, strictly inside `root`."""
    out = []
    d = os.path.dirname(member)
    while d and d != os.path.dirname(d):
        if d == root or not _contained(d, root):
            break
        out.append(d)
        d = os.path.dirname(d)
    return out


def _load_groups(man, cwd):
    """(groups, failclosed). A group is
       {name, sentinel, latch, root, protect:[(declared, resolved)], execute:[...],
        ancestors:{dir -> declared member it guards}}.

    `groups` ABSENT => exactly one group, the top-level pair. `groups` PRESENT => each declared
    group, and every top-level entry must be covered by one (`legacy-orphan`).
    """
    if not isinstance(man, dict):
        return [], "unparseable"
    raw = []
    top_sent, top_prot = man.get("sentinel"), man.get("protect")
    gs = man.get("groups")
    default_root = man.get("root")
    if gs is None:
        if isinstance(top_sent, str) or top_prot is not None:
            raw.append(("legacy", top_sent, top_prot, man.get("execute"), default_root))
    else:
        if not isinstance(gs, list) or not gs:
            return [], "malformed-groups"
        for i, g in enumerate(gs):
            if not isinstance(g, dict):
                return [], "malformed-groups"
            raw.append((str(g.get("name") or ("group%d" % i)), g.get("sentinel"),
                        g.get("protect"), g.get("execute"), g.get("root") or default_root))
        union = set()
        for g in gs:
            for e in (g.get("protect") or []):
                if isinstance(e, str) and e.strip():
                    union.add(_resolve(e, cwd))
        for e in (top_prot or []):
            if isinstance(e, str) and e.strip():
                if not any(_contained(_resolve(e, cwd), u) for u in union):
                    return [], "legacy-orphan"
    if not raw:
        return [], "empty-protect"

    latch_root = _state_root(man)
    out, n_protected = [], 0
    for name, sent, prot, execu, groot in raw:
        if not isinstance(sent, str) or not sent.strip():
            return [], "no-sentinel"
        members = []
        for entry in (prot or []):
            if isinstance(entry, str) and entry.strip():
                members.append((entry, _resolve(entry, cwd)))
        n_protected += len(members)
        runnable = []
        for entry in (execu or []):
            if isinstance(entry, str) and entry.strip():
                runnable.append(_resolve(entry, cwd))
        # THE ANCESTOR ARM'S BOUND. `root` defaults to the repo this hook lives in. It is a
        # BOUND, never a widening: only directories strictly inside it can be refused as
        # ancestors, so the root itself, its parents and every tree outside it are untouched.
        root = _resolve(groot, cwd) if isinstance(groot, str) and groot.strip() else str(_REPO)
        ancestors = {}
        if root and root != os.path.sep:
            for declared, m in members:
                for d in _ancestors_of(m, root):
                    ancestors.setdefault(d, declared)
        out.append({"name": name, "sentinel": sent,
                    "latch": _latch_path(latch_root, name),
                    "root": root, "protect": members, "execute": runnable,
                    "ancestors": ancestors})
    if not n_protected:
        return [], "empty-protect"
    return out, None


_FAILCLOSED_WHY = {
    "env-absent": "SEAL_MANIFEST was set explicitly at a path that does not exist; a caller "
                  "ASSERTED a manifest and it is not there, which is a broken assertion, not "
                  "a tree that never armed anything",
    "default-absent-armed": "the default manifest is not there, but this tree still carries "
                            "arming evidence (a phase sentinel under runtime/reports, or a "
                            "latch under the out-of-tree state root). A tree that was armed "
                            "and has lost its manifest is a BROKEN SEAL, not a fresh clone, "
                            "and the most likely way to reach this state is renaming or "
                            "deleting the directory the manifest lives in",
    "unparseable": "the manifest is present and could not be parsed; an unreadable manifest "
                   "used to ALLOW, which made `echo '{}' > seal.json` a complete disarm",
    "empty-protect": "the manifest declares no protected path in any group; an empty "
                     "protected set used to ALLOW, which is the same complete disarm",
    "no-sentinel": "a group declares an EMPTY sentinel string. A sentinel whose FILE is "
                   "absent is the DISARMED negative control and still allows; an absent "
                   "sentinel DECLARATION is a malformed manifest",
    "malformed-groups": "`groups` is present and is not a non-empty list of objects",
    "store-missing": "a group is ARMED and the out-of-tree PRISTINE STORE that "
                     "posttool_seal_tripwire.py verifies and restores from is absent or "
                     "unreadable. Since round 3 the seal's guarantee is POST-HOC -- no "
                     "unauthorised change survives the tool call -- and without the store "
                     "nothing can be verified or put back, so the guarantee is not merely "
                     "weakened, it is gone. Destroying the store is therefore not a way to "
                     "reach `allow`: it is a way to reach a tree that refuses every WRITE "
                     "and answers every READ until an operator re-runs "
                     "`posttool_seal_tripwire.py --build-store`",
    "legacy-orphan": "the top-level `protect[]` names a path no group covers; with `groups` "
                     "present the groups are the authority, so an uncovered top-level entry "
                     "would be silently unprotected by the mere addition of a group",
}


def _hits(occ, resolved, grp, cwd_unknown, degraded=False):
    """Every way THIS occurrence reaches something `grp` protects.

    ('member', declared, prot)              containment, as before
    ('glob', declared, prot)                the token is a PATTERN that would match a member
    ('unresolved-basename', declared, prot) the token's expansion or cwd is unknown and its
                                            basename is a member's basename -- FAIL-CLOSED
    ('ancestor', declared, dir)             the token IS a proper ancestor of a member
    """
    out = []
    for declared, prot in grp["protect"]:
        if _contained(resolved, prot):
            out.append(("member", declared, prot))
    if _GLOBCHARS.search(occ["expand"] or ""):
        for declared, prot in grp["protect"]:
            if fnmatch.fnmatch(prot, resolved) or fnmatch.fnmatch(prot, resolved + "/*"):
                out.append(("glob", declared, prot))
    if occ["unknown"] or (cwd_unknown and not os.path.isabs(occ["expand"] or "")):
        b = os.path.basename((occ["expand"] or "").rstrip("/")) or os.path.basename(
            (occ["spell"] or "").rstrip("/"))
        if b and b not in (".", ".."):
            for declared, prot in grp["protect"]:
                if os.path.basename(prot) == b:
                    out.append(("unresolved-basename", declared, prot))
    # THE ANCESTOR ARM NEEDS POSITIONS. A command shlex could not tokenise has none -- its
    # tokens are path-shaped runs off a regex, so a `cd` argument and an `mv` argument are
    # indistinguishable and applying the arm would refuse a bare `S=agents/communications/
    # scripts` assignment (measured: 1 of the 11 recorded bootstrap calls). In that state the
    # arm applies only to an ABSOLUTELY spelled token, and the residue is the tripwire's.
    d = grp["ancestors"].get(resolved)
    if d is not None and (not degraded or os.path.isabs(occ.get("expand") or "")):
        out.append(("ancestor", d, resolved))
    return out


def main() -> int:
    raw = sys.stdin.read()
    manifest = _manifest_path()
    explicit = bool(os.environ.get("SEAL_MANIFEST"))
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except (ValueError, TypeError):
        _diag(manifest, {"ts": _now(), "class": "seal_error",
                         "reason": "payload was not JSON", "bytes": len(raw)})
        sys.stderr.write("bootstrap seal: payload was not JSON; ALLOWED and recorded\n")
        return 0

    cwd = payload.get("cwd") or os.getcwd()
    tool = payload.get("tool_name") or ""
    tool_input = payload.get("tool_input") or {}

    # THE READ/WRITE AND EXECUTION DISTINCTIONS ARE COMPUTED BEFORE THE MANIFEST IS LOADED, so
    # that a tree whose manifest is corrupt stays diagnosable.
    degraded = False
    cwd_unknown = False
    reads_only = False
    occs = []
    if tool == "Bash":
        cmd = tool_input.get("command")
        if isinstance(cmd, str) and cmd.strip():
            occs, degraded, cwd_unknown = _analyse(cmd, cwd)
            if degraded:
                # A command shlex could not tokenise was NOT fully inspected: every occurrence
                # in it is DATA, so nothing in it is vouched for by the execution arm.
                for o in occs:
                    o["kind"] = "data"
            reads_only = (not degraded) and _bash_reads_only(cmd)
    else:
        occs = [{"spell": v, "expand": v, "kind": "tool-input", "cwd": cwd,
                 "unknown": False, "origin": "tool_input." + k}
                for k, v in _tool_candidates(tool_input)]

    try:
        with open(manifest, encoding="utf-8") as fh:
            man = json.load(fh)
        groups, failclosed = _load_groups(man, cwd)
    except FileNotFoundError:
        if not explicit:
            evidence = _arming_evidence()
            if not evidence:
                # A FRESH TREE. `runtime/**` is gitignored, so a fresh `git clone` ships no
                # seal.json at all and nothing was ever armed. Failing closed would brick it.
                _log("allow", arm="default-absent", manifest=manifest, tool_name=tool,
                     session_id=payload.get("session_id"), agent_id=payload.get("agent_id"),
                     reason="no SEAL_MANIFEST was set, the default manifest does not exist, "
                            "and this tree carries no arming evidence at all")
                return 0
            groups, failclosed = [], "default-absent-armed"
            _FAILCLOSED_WHY["default-absent-armed"] = (
                _FAILCLOSED_WHY["default-absent-armed"] + ". Evidence: " + ", ".join(evidence))
        else:
            groups, failclosed = [], "env-absent"
    except OSError as exc:
        groups, failclosed = [], "unparseable"
        _FAILCLOSED_WHY["unparseable"] = "the manifest could not be opened: %s" % exc
    except ValueError:
        groups, failclosed = [], "unparseable"

    if failclosed:
        if reads_only:
            _log("allow", arm="failclosed-read", failclosed=failclosed, manifest=manifest,
                 tool_name=tool, session_id=payload.get("session_id"),
                 agent_id=payload.get("agent_id"),
                 reason="the manifest is unusable (%s) so the protected set is unknown and "
                        "every WRITE is refused; this command only reads, and a tree whose "
                        "manifest is broken must stay diagnosable" % failclosed)
            return 0
        reason = ("FAIL-CLOSED (%s): %s. The protected set is therefore UNKNOWN, and a guard "
                  "that cannot name what it protects may not allow a write to anything. "
                  "READING is still allowed (cat, ls, head, grep, sha256sum, stat, or the "
                  "Read tool), so this tree can be diagnosed and repaired: fix %s, or point "
                  "SEAL_MANIFEST at a manifest that parses."
                  % (failclosed, _FAILCLOSED_WHY.get(failclosed, "the manifest is unusable"),
                     manifest))
        _diag(manifest, {"ts": _now(), "class": "seal_failclosed", "case": failclosed,
                         "manifest": manifest, "tool_name": tool,
                         "command": (tool_input.get("command") or "")[:400]})
        _log("deny", arm="failclosed", failclosed=failclosed, manifest=manifest,
             tool_name=tool, session_id=payload.get("session_id"),
             agent_id=payload.get("agent_id"), reason=reason)
        return _deny(reason)

    # RULE 1 -- the required negative control, PER GROUP. Disarmed means ALLOW, immediately.
    # A group is armed by its in-tree sentinel OR by its out-of-tree latch OR by its record in
    # the out-of-tree PRISTINE STORE: removing the in-tree token by a spelling no token scan
    # can see therefore does not disarm the seal, and neither does removing the latch as well.
    # Rule 1 itself is unchanged -- with all THREE absent every call is allowed immediately.
    armed = []
    _sarms = _store_arms(man)
    for g in groups:
        by = []
        if os.path.exists(_expand(g["sentinel"])):
            by.append("sentinel")
        if os.path.exists(g["latch"]):
            by.append("latch")
        if g["name"] in _sarms:
            by.append("store")
        if by:
            g["armed_by"] = "+".join(by)
            armed.append(g)
    if not armed:
        _log("allow", arm="disarmed", sentinel=";".join(g["sentinel"] for g in groups),
             latches=[g["latch"] for g in groups], groups=[g["name"] for g in groups],
             tool_name=tool, session_id=payload.get("session_id"),
             agent_id=payload.get("agent_id"))
        return 0

    # THE STORE ARM. Round 3 moved the GUARANTEE out of this file and into
    # posttool_seal_tripwire.py, which decides the filesystem question by looking at the
    # filesystem instead of predicting it from a command string. That mechanism needs its
    # pristine store; an armed tree without one has a detector that can see a change and
    # cannot undo it. Rather than let that state pass silently, it fails CLOSED here, in
    # exactly the shape the other seven cases use: writes DENIED, reads ALLOWED, so a broken
    # tree stays diagnosable and an operator can look at it and rebuild.
    #
    # THIS IS THE ANSWER TO `rm -rf <the latch root's parent>` (R2-F04). That call cannot be
    # refused by a token scan bounded by `root`, and it destroys the latch AND the store. It
    # no longer reaches `allow`: the in-tree sentinel it did not name still stands, the group
    # is still armed, the store is gone, and every subsequent write is refused.
    # WHICH GROUPS OWE A STORE. Only those armed by their out-of-tree LATCH or by the store
    # itself -- never a group armed by its in-tree sentinel ALONE.
    #
    # THE REASON IS A DISTINCTION, NOT A CONVENIENCE. A latch is written by exactly one thing,
    # `bootstrap_exit_checks.py`, and it writes the latch and the store in the same step, so a
    # latched group without a store is a group whose store was DESTROYED. A sentinel, by
    # contrast, is a file anything can create -- `touch runtime/reports/.BOOTSTRAP_PENDING` is
    # rc 0 on the shipped hook today, and the fixture library arms its scratch manifests by
    # writing sentinels and nothing else. Demanding a store from a sentinel-only group would
    # fail closed on a tree that never had one, which is the `default-absent` mistake wearing
    # a new hat, and it would refuse the fixture library's own negative controls.
    #
    # `rm -rf <the latch root's parent>` still reaches this arm, and that is the point: it
    # destroys the latch AND the store, the tripwire puts the LATCH back from the surviving
    # in-tree sentinel on that same call, and the very next call finds a latched group with no
    # store and is refused.
    _owe = [g["name"] for g in armed
            if os.path.exists(g["latch"]) or g["name"] in _sarms]
    if _owe and not _store_covers(man, _owe):
        if reads_only:
            _log("allow", arm="failclosed-read", failclosed="store-missing",
                 manifest=manifest, store=_store_root(man),
                 groups=_owe, tool_name=tool,
                 session_id=payload.get("session_id"), agent_id=payload.get("agent_id"))
            print("bootstrap seal: the pristine store is missing for latched group(s) %s; "
                  "this READ is allowed so a broken tree stays diagnosable" % ",".join(_owe))
            return 0
        reason = ("BLOCKED by the bootstrap seal [store-missing]: %s. Armed group(s): %s. "
                  "Store: %s. Rebuild it with `posttool_seal_tripwire.py --build-store`, or "
                  "end the phase with `bootstrap_exit_checks.py --end-run-phase`."
                  % (_FAILCLOSED_WHY["store-missing"], ",".join(_owe), _store_root(man)))
        _diag(manifest, {"ts": _now(), "class": "seal_failclosed", "case": "store-missing",
                         "store": _store_root(man),
                         "groups": _owe,
                         "tool_name": tool, "session_id": payload.get("session_id")})
        _log("deny", arm="failclosed", failclosed="store-missing", manifest=manifest,
             store=_store_root(man), groups=_owe, tool_name=tool,
             session_id=payload.get("session_id"), agent_id=payload.get("agent_id"),
             reason=reason)
        return _deny(reason)

    for grp in armed:
        gid, sentinel = grp["name"], grp["sentinel"]
        runnable = grp.get("execute") or []
        for occ in occs:
            origin = occ.get("origin") or "tool_input.command"
            spelling, kind = occ["spell"], occ["kind"]
            resolved = _resolve(occ["expand"], occ["cwd"])
            hits = _hits(occ, resolved, grp, cwd_unknown, degraded)
            if not hits:
                continue
            if reads_only:
                _log("allow", arm="armed-read", tool_name=tool, origin=origin,
                     spelling=spelling, resolved=resolved, group_id=gid, kind=kind,
                     declared=hits[0][1], degraded_tokenisation=degraded,
                     session_id=payload.get("session_id"), agent_id=payload.get("agent_id"),
                     reason="every command head reads only and the command carries no "
                            "redirection, command substitution or process substitution; this "
                            "seal refuses the CREATION or REWRITING of protected state, not "
                            "the reading of it")
                continue
            # THE EXECUTION ARM, PER OCCURRENCE. Only a `member` hit at a `program` occurrence
            # naming an existing regular file inside the group's `execute` list is vouched.
            direct = [h for h in hits if h[0] == "member"]
            if (direct and kind == "program" and os.path.isfile(resolved)
                    and any(_contained(resolved, x) for x in runnable)
                    and not [h for h in hits if h[0] in ("ancestor", "glob",
                                                         "unresolved-basename")]):
                _log("allow", arm="armed-exec", tool_name=tool, origin=origin,
                     spelling=spelling, resolved=resolved, protected=direct[0][2],
                     declared=direct[0][1], group_id=gid, kind=kind,
                     degraded_tokenisation=degraded, session_id=payload.get("session_id"),
                     agent_id=payload.get("agent_id"),
                     reason="this OCCURRENCE of the protected path is the PROGRAM TOKEN of a "
                            "plain execution; running an UNWRITABLE program is not the "
                            "CREATION or REWRITING this seal refuses. The vouch is per "
                            "occurrence: another occurrence of the same path in this command "
                            "is decided on its own.")
                continue
            # THE ANCESTOR ARM. A proper ancestor of a member, inside the group's root, is
            # refused unless it is being navigated into (`cd`), executed, or handed to a flag.
            anc = [h for h in hits if h[0] == "ancestor"]
            if anc and not direct and not [h for h in hits if h[0] in ("glob",
                                                                       "unresolved-basename")]:
                # A "program" that is not a regular FILE is not a program: `bash <a
                # directory>` is not an execution and must not inherit the execution
                # exemption from the ancestor arm.
                if (kind in ("cd-arg", "head", "inline-program")
                        or (kind == "program" and os.path.isfile(resolved))):
                    _log("allow", arm="armed-ancestor-exempt", tool_name=tool, origin=origin,
                         spelling=spelling, resolved=resolved, group_id=gid, kind=kind,
                         guards=anc[0][1], session_id=payload.get("session_id"),
                         agent_id=payload.get("agent_id"),
                         reason="the token is a proper ancestor of a protected member, but "
                                "this occurrence is a directory being entered, a program "
                                "being run, or the value of a flag -- none of which renames "
                                "or removes it")
                    continue
            how = ("member" if direct else
                   ("ancestor" if anc else hits[0][0]))
            declared = (direct[0][1] if direct else hits[0][1])
            protected = (direct[0][2] if direct else hits[0][2])
            reason = (
                "%s would reach the protected path %s (declared as %s in group %s, via %s). "
                "It arrived spelled %r as a %s occurrence via %s of tool %s. The sentinel %s "
                "or its latch exists, so group %s is ARMED and this file may not be created, "
                "rewritten, renamed or removed by a tool call. Containment was decided by "
                "os.path.commonpath over realpath'd paths resolved against the cwd IN FORCE "
                "AT THAT SEGMENT, not by a substring test on the command string."
                % (tool or "the call", protected, declared, gid, how, spelling, kind, origin,
                   tool or "?", sentinel, gid))
            if how == "ancestor":
                reason += (" AN ANCESTOR IS NOT CONTAINED IN ITS DESCENDANT and used to be "
                           "allowed: renaming or removing this directory would take the "
                           "protected member %s with it, and with it the seal." % declared)
            if how == "unresolved-basename":
                reason += (" The command binds a path this scan cannot compute (a command "
                           "substitution, or a `cd` whose target is not literal), so the "
                           "token was tested BY BASENAME against the protected set. Re-spell "
                           "it with a literal absolute path if it was not meant to reach %s."
                           % declared)
            if how == "glob":
                reason += " The token is a PATTERN that matches the protected member."
            if tool == "Bash":
                reason += (" READING a protected path is NOT refused: re-run this as a plain "
                           "read (cat, ls, head, grep, sha256sum, stat) with no redirection "
                           "and no command substitution, or use the Read tool. EXECUTING a "
                           "protected program is NOT refused either, when THAT occurrence is "
                           "the program token of a plain execution.")
            if degraded:
                reason += (" NOTE: the command could not be tokenised by shlex (unbalanced "
                           "quote); a degraded regex scan was used, so this command was NOT "
                           "fully inspected.")
            _log("deny", arm="armed", tool_name=tool, origin=origin, spelling=spelling,
                 resolved=resolved, protected=protected, declared=declared, group_id=gid,
                 kind=kind, how=how, cwd_unknown=cwd_unknown, armed_by=grp.get("armed_by"),
                 degraded_tokenisation=degraded, session_id=payload.get("session_id"),
                 agent_id=payload.get("agent_id"), reason=reason)
            return _deny(reason)

    _log("allow", arm="armed", tool_name=tool, groups=[g["name"] for g in armed],
         candidates=[o["spell"] for o in occs][:40], degraded_tokenisation=degraded,
         cwd_unknown=cwd_unknown, session_id=payload.get("session_id"),
         agent_id=payload.get("agent_id"))
    if degraded:
        _diag(manifest, {"ts": _now(), "class": "degraded_tokenisation",
                         "reason": "shlex.split raised ValueError; regex fallback allowed the call",
                         "command": (tool_input.get("command") or "")[:400],
                         "session_id": payload.get("session_id")})
    return 0


if __name__ == "__main__":
    sys.exit(main())
