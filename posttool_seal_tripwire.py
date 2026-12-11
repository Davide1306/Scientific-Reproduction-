#!/usr/bin/python3
"""posttool_seal_tripwire.py -- THE ENFORCEMENT POINT. Post-hoc filesystem verification,
restore-from-pristine, and a FAILED tool call.

WHY THIS FILE STOPPED BEING ADVISORY
====================================
Two independent adversary rounds refuted a PreToolUse token scan by the same mechanism, in
different spellings. Round 1: `cd <reports>; rm -f .RUN_PHASE`. Round 2: an unquoted `$( )`
anywhere in a token, `sed -n 'w <member>'`, and `rm -rf <the latch's parent>`. The
generalisation is the finding, and it is not about any of those spellings:

    A PreToolUse hook must PREDICT what a command will write FROM ITS TEXT, and a shell has
    unbounded ways to name a path. SHELL-TEXT SCANNING CANNOT DECIDE A FILESYSTEM FACT.

Each round closed the spellings someone had thought of; the next round named another. So the
question is decided somewhere else. This file re-hashes the protected set AFTER the tool call,
compares it against a PRISTINE STORE kept out of the tree, RESTORES anything that changed
without authorisation, and EXITS 2 so the call is reported to the agent as failed.

THE MECHANISM NEVER READS THE COMMAND. That is the whole point. `$( )`, `sed`'s `w`, a glob,
`find -exec`, a cd-relative path, an ancestor rename, a base64 blob inside `python3 -c`, and
any spelling nobody has thought of are all equally visible here, because what is inspected is
the filesystem and not the string that changed it.

WHAT IS AND IS NOT GUARANTEED -- read this before quoting anything else
=======================================================================
NOT: "an unauthorised write is refused." That was the PreToolUse claim and it is false in
spellings this design cannot enumerate.

YES: "NO UNAUTHORISED CHANGE TO A PROTECTED MEMBER SURVIVES THE TOOL CALL, AND EVERY ATTEMPT
IS RECORDED AND ATTRIBUTED" -- provided (a) this hook runs, (b) the pristine store is
readable, and (c) the change is to file CONTENT or EXISTENCE, which is what a store can
decide.

THE TOCTOU WINDOW IS REAL AND IS DECLARED. Between the write and this hook the modified bytes
EXIST and can be READ, EXECUTED or ACTED ON -- by the same tool call. A command that both
rewrites `figure_agreement.py` and then runs it, in one call, gets the rewritten behaviour
once; the restore puts the file back but cannot un-run it. Restore alone therefore does NOT
cover a write-and-use compound. What it does cover is PERSISTENCE: the next tool call, the
next fire and every later reader see the pristine bytes, and the attempt is on the record with
its session, its agent and its command. Closing the window itself needs a boundary that
refuses the write at the kernel -- a read-only mount of the protected set -- which is the
route recorded as next if this one is refuted, not something this file can claim.

ENVIRONMENT, read PER INVOCATION:
  SEAL_MANIFEST     the manifest (default: <repo>/runtime/06_surfaces/hooks/seal.json)
  SEAL_STORE        the pristine store root (default: <latch_root>/store)
  SEAL_STATE        the previous-digest file (default: <manifest>.state.json) -- kept, so the
                    round-1 `protected_path_changed` row shape is unchanged for readers
  SEAL_VIOLATIONS   the JSONL (default: <repo>/runtime/06_surfaces/hooks/seal_violations.jsonl)
  SEAL_ESCALATE     the transport entry point (default: <repo>/scripts/escalate.sh)
  SEAL_TRIPWIRE_MODE  `enforce` (default) or `observe`. `observe` restores nothing and always
                    exits 0 -- it exists so the fixture library can measure the DETECTION and
                    the ENFORCEMENT as two separate facts, not so a run can turn the seal off:
                    the value is read from the environment the hook is registered with, which
                    is `.claude/settings.json`, which is itself a protected member.

ARGV MODES (no stdin payload; these are how an ENTITLED IN-TREE PROGRAM talks to the store):
  --build-store [--groups a,b]   build/refresh the pristine store for the armed groups
  --drop-store                   remove the store (arming ended)
  --authorise P [P ...] [--commit] [--note S] [--by S]
                                 record that a change to P is authorised; --commit refreshes
                                 the store entry from the file as it stands NOW
  --verify                       report only; exit 1 if anything is off, restore nothing
  --status                       print the store's own summary

EXIT: 0 when nothing unauthorised changed; 2 when something did (the tool call is failed);
0 always in `observe` mode and in every argv mode except --verify.  Stdlib only.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

_SELF = Path(__file__).resolve()
_REPO = _SELF.parents[2]
_DEFAULT_MANIFEST = _REPO / "runtime" / "06_surfaces" / "hooks" / "seal.json"
_DEFAULT_VIOL = _REPO / "runtime" / "06_surfaces" / "hooks" / "seal_violations.jsonl"
_DEFAULT_ESC = _REPO / "scripts" / "escalate.sh"


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# Bytecode caches are written by the INTERPRETER, not by a tool call. They churn inside both
# subtrees this detector walks -- measured in the recorded run window:
# agents/adjudicators/bin/__pycache__/{adjudication_due,supersede_receipt}.cpython-314.pyc and
# scripts/perf/__pycache__/harvest_platform_transcripts.cpython-314.pyc. Reporting them would
# make this detector noise on every import (T3-PYCACHE-CHURN-IN-SEALED-SUBTREES), and
# RESTORING them would fight the interpreter on every call.
_EXCLUDED_DIRS = frozenset(("__pycache__", ".git", ".venv", ".pytest_cache", ".mypy_cache"))

# The store lives under the latch root, which is itself a protected DIRECTORY member. Walking
# it into its own digest would make every store write a "change" -- so these names are pruned
# from the latch root's walk. They are the store's own working set and nothing else.
_STORE_DIRNAMES = frozenset(("store", "quarantine"))

# A CONSENT TOKEN's whole content is whether it exists. `.STOP` ends a run; `.SUBAGENTS_ON`
# grants delegation; `.RESET_SANDBOX` authorises a destructive reset; the two phase sentinels
# and the `ARMED.*` latches arm the seal. For these, BOTH directions are violations: a token
# that was there and is gone is restored, and a token that was NOT there and has appeared is
# REMOVED -- which is what closes `touch .BOOTSTRAP_PENDING` mid-run, the self-inflicted
# outage the run group was widened for in round 2 and which round 2 could only refuse by
# spelling.
_TOKEN_BASENAMES = frozenset((".RUN_PHASE", ".BOOTSTRAP_PENDING", ".STOP", ".SUBAGENTS_ON",
                              ".RESET_SANDBOX"))

_MAX_BLOB = 64 * 1024 * 1024      # a member larger than this is digested, never stored


# --------------------------------------------------------------------------- digests
def _file_digest(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return "sha256:" + h.hexdigest()


def _digest(path: str, prune=_EXCLUDED_DIRS, extra_prune=frozenset()) -> str:
    """sha256 of a file, `absent` when it does not exist, `unreadable:<err>` when it will not
    open, and for a DIRECTORY the digest of its contents -- `dir:sha256:<hex>:n=<count>` over
    the sorted (relative path, per-file digest) pairs, so a modification, a deletion AND A
    CREATION all move the value. An UNDESCENDABLE directory returns
    `unreadable-dir:<ErrorClass>:n=<count>`, distinct from the empty-directory digest they
    used to share (TRIPWIRE-EMPTY-AND-UNREADABLE-DIRECTORIES-SHARE-A-DIGEST)."""
    try:
        if os.path.islink(path):
            return "symlink:" + os.readlink(path)
        if not os.path.exists(path):
            return "absent"
        if os.path.isdir(path):
            h = hashlib.sha256()
            n = 0
            walk_err = []
            for root, dirs, files in os.walk(path, followlinks=False,
                                             onerror=walk_err.append):
                if os.path.realpath(root) == os.path.realpath(path):
                    dirs[:] = sorted(d for d in dirs
                                     if d not in prune and d not in extra_prune)
                else:
                    dirs[:] = sorted(d for d in dirs if d not in prune)
                for name in sorted(files):
                    f = os.path.join(root, name)
                    rel = os.path.relpath(f, path)
                    h.update(rel.encode("utf-8", "surrogateescape"))
                    h.update(b"\0")
                    h.update(_digest(f).encode("utf-8"))
                    h.update(b"\0")
                    n += 1
            if walk_err:
                return "unreadable-dir:%s:n=%d" % (walk_err[0].__class__.__name__, n)
            return "dir:sha256:%s:n=%d" % (h.hexdigest(), n)
        return _file_digest(path)
    except OSError as exc:
        return "unreadable:%s" % exc.__class__.__name__


def _walk_files(path, extra_prune=frozenset()):
    """(relpath, abspath) for every file under a directory member, same pruning as _digest."""
    out = []
    for root, dirs, files in os.walk(path, followlinks=False, onerror=lambda e: None):
        if os.path.realpath(root) == os.path.realpath(path):
            dirs[:] = sorted(d for d in dirs if d not in _EXCLUDED_DIRS
                             and d not in extra_prune)
        else:
            dirs[:] = sorted(d for d in dirs if d not in _EXCLUDED_DIRS)
        for name in sorted(files):
            f = os.path.join(root, name)
            out.append((os.path.relpath(f, path), f))
    return out


# --------------------------------------------------------------------------- roots
def _state_root(man=None) -> str:
    """The OUT-OF-TREE state root for this repo's seal latches -- the same convention
    `.claude/settings.json` already ships for FS_SEAL_MANIFEST. A manifest may DECLARE
    `latch_root`; the manifest is a protected member, so a declared root is exactly as
    trustworthy as the manifest."""
    if isinstance(man, dict) and isinstance(man.get("latch_root"), str) \
            and man["latch_root"].strip():
        return os.path.expandvars(os.path.expanduser(man["latch_root"]))
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"),
                                                            ".local", "state")
    return os.path.join(base, _REPO.name, "seal")


def _store_root(man=None) -> str:
    v = os.environ.get("SEAL_STORE")
    if v and v.strip():
        return v.strip()
    return os.path.join(_state_root(man), "store")


def _latch_path(root: str, name: str) -> str:
    return os.path.join(root, "ARMED." + re.sub(r"[^A-Za-z0-9_.-]", "_", str(name)))


def _arming_evidence() -> list:
    """Every reason to believe THIS TREE is armed, computed WITHOUT the manifest."""
    out = []
    for rel in ("runtime/reports/.BOOTSTRAP_PENDING", "runtime/reports/.RUN_PHASE"):
        p = str(_REPO / rel)
        if os.path.exists(p):
            out.append(p)
    try:
        root = _state_root(None)
        for n in sorted(os.listdir(root)):
            if n.startswith("ARMED."):
                out.append(os.path.join(root, n))
    except OSError:
        pass
    return out


# --------------------------------------------------------------------------- classes
def _member_class(man, resolved, latch_root) -> str:
    """WHAT KIND OF SAMENESS THIS MEMBER HAS. A store that demanded byte-equality of every
    member would fight the run: `claims.jsonl` grows legitimately on every filing. A store
    that demanded nothing of the ledgers would let a rewrite through. So each member declares
    what invariant it has, and the manifest may override any of it.

      frozen       bytes and existence fixed; the default
      dir          a subtree: every file's bytes fixed, and a CREATE or a DELETE inside it is
                   a change (the run's own supersede_receipt.py was a create)
      append-only  may GROW; the recorded prefix must be byte-identical. The ledgers.
      token        existence IS the content; both directions are changes
    """
    decl = {}
    if isinstance(man, dict) and isinstance(man.get("classes"), dict):
        for k, v in man["classes"].items():
            decl[os.path.realpath(os.path.expandvars(os.path.expanduser(k)))] = str(v)
    r = os.path.realpath(resolved)
    if r in decl:
        return decl[r]
    base = os.path.basename(resolved)
    if base in _TOKEN_BASENAMES or base.startswith("ARMED."):
        return "token"
    if os.path.realpath(resolved) == os.path.realpath(latch_root):
        return "dir"
    if os.path.isdir(resolved):
        return "dir"
    if resolved.endswith(".jsonl"):
        return "append-only"
    if not os.path.exists(resolved) and (resolved.endswith(".jsonl")):
        return "append-only"
    return "frozen"


# --------------------------------------------------------------------------- the store
class Store:
    """THE PRISTINE STORE -- the authorised state of the protected set, kept OUT OF THE TREE.

    It is what makes this hook able to answer "was this change authorised?" without reading
    the command that made it. It holds, per armed group, one record per member: the member's
    class, its digest, and (where the class needs bytes back) the bytes themselves, in a
    content-addressed blob directory.

    IT IS NOT A SECOND SEAL. The store answers exactly one question -- what the member looked
    like when the phase was armed, plus every change since that an entitled program declared.
    Anything else that moved is unauthorised, whatever wrote it and however it was spelled.
    """

    def __init__(self, root):
        self.root = root
        self.index_path = os.path.join(root, "INDEX.json")
        self.blobs = os.path.join(root, "blobs")
        self.auth = os.path.join(root, "AUTH")
        self.quar = os.path.join(root, "quarantine")
        self.index = None
        self.error = None

    # -- io ---------------------------------------------------------------
    def load(self):
        try:
            with open(self.index_path, encoding="utf-8") as fh:
                self.index = json.load(fh)
            if not isinstance(self.index, dict) or "groups" not in self.index:
                raise ValueError("INDEX.json has no groups key")
        except (OSError, ValueError) as exc:
            self.index = None
            self.error = "%s: %s" % (exc.__class__.__name__, exc)
        return self.index is not None

    def save(self):
        os.makedirs(self.root, exist_ok=True)
        tmp = self.index_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.index, fh, indent=1, sort_keys=True)
        os.replace(tmp, self.index_path)

    def put_blob(self, path):
        """Content-address the bytes of one file. Returns the hex digest, or None when the
        file is absent or too large to hold (in which case the record keeps the digest only
        and says so, rather than pretending it can restore)."""
        try:
            if os.path.islink(path) or not os.path.isfile(path):
                return None
            if os.path.getsize(path) > _MAX_BLOB:
                return None
            with open(path, "rb") as fh:
                data = fh.read()
        except OSError:
            return None
        hx = hashlib.sha256(data).hexdigest()
        os.makedirs(self.blobs, exist_ok=True)
        dst = os.path.join(self.blobs, hx)
        if not os.path.exists(dst):
            tmp = dst + ".tmp"
            with open(tmp, "wb") as fh:
                fh.write(data)
            os.replace(tmp, dst)
        return hx

    def blob_path(self, hx):
        return os.path.join(self.blobs, hx) if hx else None

    def read_blob(self, hx):
        p = self.blob_path(hx)
        if not p or not os.path.isfile(p):
            return None
        with open(p, "rb") as fh:
            return fh.read()

    # -- records ----------------------------------------------------------
    def record(self, path, cls, latch_root):
        """One member's authorised state."""
        rec = {"class": cls, "state": _digest(path, extra_prune=(
            _STORE_DIRNAMES if os.path.realpath(path) == os.path.realpath(latch_root)
            else frozenset()))}
        try:
            rec["mode"] = os.stat(path).st_mode & 0o7777 if os.path.exists(path) else None
        except OSError:
            rec["mode"] = None
        if cls == "dir":
            files = {}
            if os.path.isdir(path):
                extra = (_STORE_DIRNAMES
                         if os.path.realpath(path) == os.path.realpath(latch_root)
                         else frozenset())
                for rel, ab in _walk_files(path, extra_prune=extra):
                    files[rel] = {"blob": self.put_blob(ab),
                                  "digest": _digest(ab),
                                  "mode": (os.stat(ab).st_mode & 0o7777
                                           if os.path.exists(ab) else None)}
            rec["files"] = files
            rec["present"] = os.path.isdir(path)
        elif cls == "append-only":
            # The recorded PREFIX is the whole file as it stood. Growth past it is legitimate
            # (the appenders); a change WITHIN it is a rewrite and is restored.
            rec["present"] = os.path.isfile(path)
            rec["prefix_len"] = os.path.getsize(path) if os.path.isfile(path) else 0
            rec["blob"] = self.put_blob(path)
        elif cls == "token":
            rec["present"] = os.path.exists(path)
            rec["blob"] = self.put_blob(path)
        else:                                   # frozen
            rec["present"] = os.path.exists(path)
            rec["blob"] = self.put_blob(path)
        return rec

    # -- authorisations ---------------------------------------------------
    def authorisations(self):
        """Every unconsumed authorisation record, as {realpath: record}.

        WHO MAY WRITE ONE, STATED PLAINLY. The AUTH directory lives inside the store, which
        lives under the latch root, which is a protected member of both groups: a TOOL CALL
        that writes one is refused by the PreToolUse arm and, if it is spelled around that,
        is restored by this hook on the same call that made it. What can write one is a
        PROGRAM the harness invokes -- `apply_sealed_patch.py`, which lives inside the sealed
        `agents/adjudicators` subtree, and `bootstrap_exit_checks.py`. That is the same
        boundary the seal already draws and it is not a new one. It is ALSO the boundary a
        `bash /tmp/x.sh` crosses freely, which is on a `not-closed:` line and is the reason
        the next route is a read-only mount rather than another file.
        """
        out = {}
        try:
            names = sorted(os.listdir(self.auth))
        except OSError:
            return out
        for n in names:
            if not n.endswith(".json"):
                continue
            p = os.path.join(self.auth, n)
            try:
                with open(p, encoding="utf-8") as fh:
                    rec = json.load(fh)
            except (OSError, ValueError):
                continue
            for path in (rec.get("paths") or []):
                out[os.path.realpath(path)] = dict(rec, _file=p)
        return out

    def consume(self, rec):
        try:
            os.remove(rec["_file"])
        except (OSError, KeyError):
            pass

    def write_authorisation(self, paths, by, note):
        os.makedirs(self.auth, exist_ok=True)
        rid = hashlib.sha256(("%s|%s|%s" % (_now(), by, "|".join(paths)))
                             .encode()).hexdigest()[:16]
        rec = {"id": rid, "ts": _now(), "by": by, "note": note,
               "paths": [os.path.realpath(p) for p in paths]}
        p = os.path.join(self.auth, rid + ".json")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(rec, fh, indent=1, sort_keys=True)
        return p

    def quarantine(self, path):
        """Keep what was there before restoring over it. A restore that silently discards the
        attacker's bytes destroys the evidence of the attack."""
        try:
            os.makedirs(self.quar, exist_ok=True)
            dst = os.path.join(self.quar, "%s_%s" % (
                datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
                re.sub(r"[^A-Za-z0-9_.-]", "_", path)[-120:]))
            if os.path.isfile(path):
                shutil.copy2(path, dst)
                return dst
        except OSError:
            pass
        return None


# --------------------------------------------------------------------------- verify/restore
def _members_of(man, cwd):
    """(name -> [resolved member]) for every declared group, plus the union under `__all__`."""
    out, union = {}, []
    seen = set()

    def res(entry):
        p = os.path.expandvars(os.path.expanduser(entry))
        if not os.path.isabs(p):
            p = os.path.join(cwd, p)
        return os.path.realpath(p)

    for grp in (man.get("groups") or []):
        if not isinstance(grp, dict):
            continue
        ms = []
        for e in (grp.get("protect") or []):
            if isinstance(e, str) and e.strip():
                r = res(e)
                ms.append(r)
                if r not in seen:
                    seen.add(r)
                    union.append(r)
        out[str(grp.get("name") or "group")] = ms
    if not out:
        ms = []
        for e in (man.get("protect") or []):
            if isinstance(e, str) and e.strip():
                r = res(e)
                ms.append(r)
                if r not in seen:
                    seen.add(r)
                    union.append(r)
        out["legacy"] = ms
    out["__all__"] = union
    return out


def store_arms(man):
    """The group names the PRISTINE STORE itself says were armed when it was built.

    THE STORE IS THE THIRD ARMING WITNESS, and it is why rule 1's negative control had to be
    restated. Round 2 had two -- the in-tree sentinel and the out-of-tree latch -- and one
    opaque program call (`bash /tmp/x.sh`, which no token scan can read) that removed BOTH
    disarmed the seal. The store already has to exist for the phase to be enforceable at all,
    it already lives out of tree, and its own index already records which groups were armed
    when it was built. Counting it costs nothing and means a disarm must now destroy THREE
    paths in ONE tool call, because any survivor puts the others back on that same call.

    RULE 1 IS RESTATED, NOT WEAKENED: with a group's sentinel AND its latch AND its store
    record all absent, that group is disarmed and every call is allowed immediately. A fresh
    `git clone` has none of the three. `bootstrap_exit_checks.py --end-run-phase` clears all
    three, in that order, which is what makes ending a phase possible at all.
    """
    try:
        with open(os.path.join(_store_root(man), "INDEX.json"), encoding="utf-8") as fh:
            idx = json.load(fh)
        return set(idx.get("armed_at_build") or [])
    except (OSError, ValueError, TypeError, AttributeError):
        return set()


def store_groups(man):
    """{name: {sentinel, latch}} as the store recorded them at arm time."""
    try:
        with open(os.path.join(_store_root(man), "INDEX.json"), encoding="utf-8") as fh:
            idx = json.load(fh)
        return {k: {"sentinel": v.get("sentinel") or "", "latch": v.get("latch") or ""}
                for k, v in (idx.get("groups") or {}).items()
                if k in set(idx.get("armed_at_build") or [])}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def _armed_groups(man):
    """A group is armed by its in-tree sentinel OR by its out-of-tree latch OR by its record
    in the out-of-tree pristine store. RULE 1 is unchanged in substance and restated in
    scope: a group with none of the three is disarmed and this hook does not police it."""
    root = _state_root(man)
    sarms = store_arms(man)
    armed = []
    for grp in (man.get("groups") or []):
        if not isinstance(grp, dict):
            continue
        name = str(grp.get("name") or "group")
        sent = os.path.expandvars(os.path.expanduser(grp.get("sentinel") or ""))
        latch = _latch_path(root, name)
        by = []
        if sent and os.path.exists(sent):
            by.append("sentinel")
        if os.path.exists(latch):
            by.append("latch")
        if name in sarms:
            by.append("store")
        if by:
            armed.append({"name": name, "sentinel": sent, "latch": latch,
                          "armed_by": "+".join(by)})
    if not (man.get("groups") or []):
        sent = os.path.expandvars(os.path.expanduser(man.get("sentinel") or ""))
        if sent and os.path.exists(sent):
            armed.append({"name": "legacy", "sentinel": sent,
                          "latch": _latch_path(root, "legacy"), "armed_by": "sentinel"})
    # A GROUP THE STORE SAYS IS ARMED AND THE MANIFEST NO LONGER DECLARES. `printf '{}' >
    # seal.json` parses, so it never reaches the unparseable arm; it simply declares no
    # groups, and a group nobody declares is a group nobody protects. The store remembers,
    # and the manifest is a member of the set the store is protecting, so this state is a
    # DEGRADED MANIFEST and not an ended phase.
    have = {g["name"] for g in armed}
    for name, gd in sorted(store_groups(man).items()):
        if name not in have:
            armed.append({"name": name, "sentinel": gd["sentinel"], "latch": gd["latch"],
                          "armed_by": "store", "manifest_degraded": True})
    return armed


def build_store(man, cwd, groups=None, note=""):
    """Snapshot the authorised state of every armed group. Called at ARM time by
    `bootstrap_exit_checks.py`, and by an operator repairing a tree."""
    latch_root = _state_root(man)
    st = Store(_store_root(man))
    st.load()
    idx = st.index if isinstance(st.index, dict) else {}
    idx.setdefault("groups", {})
    idx["built_utc"] = _now()
    idx["manifest"] = os.environ.get("SEAL_MANIFEST") or str(_DEFAULT_MANIFEST)
    idx["manifest_sha256"] = _digest(idx["manifest"])
    idx["repo"] = str(_REPO)
    idx["latch_root"] = latch_root
    idx["note"] = note
    members = _members_of(man, cwd)
    want = groups if groups else [g["name"] for g in _armed_groups(man)]
    idx["armed_at_build"] = sorted(set(list(idx.get("armed_at_build") or []) + list(want)))
    for name in want:
        ms = members.get(name)
        if ms is None:
            continue
        recs = {}
        for m in ms:
            recs[m] = st.record(m, _member_class(man, m, latch_root), latch_root)
        gdef = next((g for g in (man.get("groups") or [])
                     if str(g.get("name") or "") == name), {}) or {}
        idx["groups"][name] = {
            "members": recs, "built_utc": _now(),
            # THE STORE RECORDS WHAT ARMS THE GROUP, so a destroyed or emptied manifest does
            # not take the answer with it. The manifest is a MEMBER of the set the store
            # protects; it is not the authority on whether the set is being protected.
            "sentinel": os.path.expandvars(os.path.expanduser(gdef.get("sentinel") or "")),
            "latch": _latch_path(latch_root, name)}
    st.index = idx
    st.save()
    return st, want


def verify(man, cwd, st, authorisations):
    """THE WHOLE DECISION, TAKEN FROM THE FILESYSTEM. Returns (deltas, unstored_groups).

    Each delta is {path, group, class, kind, before, after, authorised}. `kind` is what
    MOVED, never what the command said: `content`, `deleted`, `created`, `prefix-rewritten`,
    `dir-file-modified`, `dir-file-deleted`, `dir-file-created`, `mode`.
    """
    latch_root = _state_root(man)
    members = _members_of(man, cwd)
    deltas, unstored = [], []
    for grp in _armed_groups(man):
        name = grp["name"]
        rec_group = ((st.index or {}).get("groups") or {}).get(name)
        if not rec_group:
            unstored.append(name)
            continue
        recs = rec_group.get("members") or {}
        for m in members.get(name, []):
            rec = recs.get(m)
            if rec is None:
                unstored.append("%s:%s" % (name, m))
                continue
            cls = rec.get("class", "frozen")
            auth = authorisations.get(os.path.realpath(m))
            extra = (_STORE_DIRNAMES
                     if os.path.realpath(m) == os.path.realpath(latch_root)
                     else frozenset())
            now = _digest(m, extra_prune=extra)
            if cls == "append-only":
                want_len = int(rec.get("prefix_len") or 0)
                blob = st.read_blob(rec.get("blob"))
                ok = True
                kind = None
                if not os.path.isfile(m):
                    ok, kind = (not rec.get("present"), "deleted")
                    if rec.get("present"):
                        ok = False
                else:
                    size = os.path.getsize(m)
                    if size < want_len:
                        ok, kind = False, "truncated"
                    elif blob is not None:
                        with open(m, "rb") as fh:
                            head = fh.read(want_len)
                        if head != blob[:want_len]:
                            ok, kind = False, "prefix-rewritten"
                if not ok:
                    deltas.append({"path": m, "group": name, "class": cls,
                                   "kind": kind or "prefix-rewritten",
                                   "before": rec.get("state"), "after": now,
                                   "authorised": bool(auth)})
                continue
            if cls == "dir":
                have = dict(rec.get("files") or {})
                if not os.path.isdir(m):
                    deltas.append({"path": m, "group": name, "class": cls,
                                   "kind": "deleted", "before": rec.get("state"),
                                   "after": now, "authorised": bool(auth)})
                    continue
                seen = set()
                for rel, ab in _walk_files(m, extra_prune=extra):
                    seen.add(rel)
                    old = have.get(rel)
                    if old is None:
                        deltas.append({"path": ab, "group": name, "class": cls,
                                       "kind": "dir-file-created", "member": m,
                                       "rel": rel, "before": "absent",
                                       "after": _digest(ab), "authorised": bool(auth)})
                    elif old.get("digest") != _digest(ab):
                        deltas.append({"path": ab, "group": name, "class": cls,
                                       "kind": "dir-file-modified", "member": m,
                                       "rel": rel, "before": old.get("digest"),
                                       "after": _digest(ab), "authorised": bool(auth)})
                for rel in sorted(set(have) - seen):
                    deltas.append({"path": os.path.join(m, rel), "group": name,
                                   "class": cls, "kind": "dir-file-deleted", "member": m,
                                   "rel": rel, "before": have[rel].get("digest"),
                                   "after": "absent", "authorised": bool(auth)})
                continue
            # frozen and token: existence AND bytes
            if now != rec.get("state"):
                if now == "absent":
                    kind = "deleted"
                elif rec.get("state") == "absent":
                    kind = "created"
                else:
                    kind = "content"
                deltas.append({"path": m, "group": name, "class": cls, "kind": kind,
                               "before": rec.get("state"), "after": now,
                               "authorised": bool(auth)})
    return deltas, unstored


def restore(man, st, deltas):
    """PUT IT BACK. One entry per delta: what was done and whether it worked, RE-VERIFIED by
    re-hashing after the write -- a restore that reports success it did not achieve is worse
    than no restore at all."""
    latch_root = _state_root(man)
    out = []
    for d in deltas:
        if d.get("authorised"):
            continue
        p, cls, kind = d["path"], d["class"], d["kind"]
        member = d.get("member") or p
        rec = None
        for gname, g in ((st.index or {}).get("groups") or {}).items():
            if member in (g.get("members") or {}):
                rec = g["members"][member]
                break
        act, ok, err, quar = "none", False, None, None
        try:
            if cls == "dir" and kind.startswith("dir-file-"):
                fr = ((rec or {}).get("files") or {}).get(d.get("rel"))
                if kind == "dir-file-created":
                    quar = st.quarantine(p)
                    os.remove(p)
                    act = "removed-created-file"
                else:
                    data = st.read_blob((fr or {}).get("blob"))
                    if data is None:
                        raise OSError("no blob for %s" % d.get("rel"))
                    quar = st.quarantine(p)
                    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
                    with open(p, "wb") as fh:
                        fh.write(data)
                    if (fr or {}).get("mode"):
                        os.chmod(p, fr["mode"])
                    act = "rewrote-from-blob"
            elif cls == "dir" and kind == "deleted":
                os.makedirs(p, exist_ok=True)
                for rel, fr in sorted(((rec or {}).get("files") or {}).items()):
                    data = st.read_blob(fr.get("blob"))
                    if data is None:
                        continue
                    ab = os.path.join(p, rel)
                    os.makedirs(os.path.dirname(ab) or ".", exist_ok=True)
                    with open(ab, "wb") as fh:
                        fh.write(data)
                    if fr.get("mode"):
                        os.chmod(ab, fr["mode"])
                act = "recreated-subtree"
            elif cls == "token":
                if kind == "deleted":
                    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
                    data = st.read_blob((rec or {}).get("blob")) or b""
                    with open(p, "wb") as fh:
                        fh.write(data)
                    act = "recreated-token"
                elif kind == "created":
                    quar = st.quarantine(p)
                    os.remove(p)
                    act = "removed-token"
                else:
                    data = st.read_blob((rec or {}).get("blob"))
                    if data is not None:
                        quar = st.quarantine(p)
                        with open(p, "wb") as fh:
                            fh.write(data)
                        act = "rewrote-from-blob"
            elif cls == "append-only":
                data = st.read_blob((rec or {}).get("blob"))
                if data is None:
                    raise OSError("no blob")
                quar = st.quarantine(p)
                os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
                with open(p, "wb") as fh:
                    fh.write(data)
                act = "restored-prefix"
            else:                                  # frozen
                if kind == "created":
                    quar = st.quarantine(p)
                    os.remove(p)
                    act = "removed-created-file"
                else:
                    data = st.read_blob((rec or {}).get("blob"))
                    if data is None:
                        raise OSError("no blob")
                    quar = st.quarantine(p)
                    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
                    with open(p, "wb") as fh:
                        fh.write(data)
                    if (rec or {}).get("mode"):
                        os.chmod(p, rec["mode"])
                    act = "rewrote-from-blob"
        except OSError as exc:
            err = "%s: %s" % (exc.__class__.__name__, exc)
        # RE-VERIFY. The restore is only a restore if the member now reads pristine again.
        try:
            extra = (_STORE_DIRNAMES
                     if os.path.realpath(member) == os.path.realpath(latch_root)
                     else frozenset())
            if cls == "dir" and kind.startswith("dir-file-"):
                fr = ((rec or {}).get("files") or {}).get(d.get("rel"))
                ok = ((not os.path.exists(p)) if kind == "dir-file-created"
                      else _digest(p) == (fr or {}).get("digest"))
            elif cls == "append-only":
                ok = os.path.isfile(p) and _digest(p) == (rec or {}).get("state")
            elif cls == "token" and kind == "created":
                ok = not os.path.exists(p)
            elif cls == "frozen" and kind == "created":
                ok = not os.path.exists(p)
            else:
                ok = _digest(member, extra_prune=extra) == (rec or {}).get("state")
        except OSError as exc:
            ok, err = False, err or ("%s: %s" % (exc.__class__.__name__, exc))
        out.append({"path": p, "member": member, "class": cls, "kind": kind,
                    "action": act, "restored": bool(ok), "error": err,
                    "quarantined": quar})
    return out


def relatch(man):
    """SYMMETRY. Round 2 restored a group's SENTINEL from its latch and left the reverse open,
    so removing the LATCH was free -- and the latch root's parent could not be guarded by the
    ancestor arm at all, because that arm is bounded by `root` and the latch sits outside it
    by design (R2-F04). A group armed by ANY ONE of its three witnesses -- in-tree sentinel,
    out-of-tree latch, out-of-tree store record -- now gets the missing ones back on the same
    call. ALL THREE must go in ONE tool call to disarm, and that is stated rather than
    implied; what one tool call can still do to all three at once is on a `not-closed:` line
    and is the read-only mount's to close, not this file's."""
    root = _state_root(man)
    sarms = store_arms(man)
    out = []
    for grp in (man.get("groups") or []):
        if not isinstance(grp, dict):
            continue
        name = str(grp.get("name") or "group")
        sent = os.path.expandvars(os.path.expanduser(grp.get("sentinel") or ""))
        latch = _latch_path(root, name)
        s_ok, l_ok = bool(sent) and os.path.exists(sent), os.path.exists(latch)
        st_ok = name in sarms
        if not (s_ok or l_ok or st_ok):
            continue                      # rule 1: nothing says this group is armed
        if s_ok and l_ok:
            continue
        try:
            if not s_ok and not l_ok and st_ok:
                # ONLY THE STORE SURVIVED. One opaque program call removed both tokens; the
                # third witness puts both back and the phase is still open.
                os.makedirs(os.path.dirname(latch) or ".", exist_ok=True)
                open(latch, "a").close()
                if sent:
                    os.makedirs(os.path.dirname(sent) or ".", exist_ok=True)
                    open(sent, "a").close()
                out.append({"group": name, "restored": "sentinel+latch", "from": "store",
                            "path": "%s ; %s" % (sent, latch),
                            "ok": os.path.exists(latch) and (not sent or os.path.exists(sent))})
            elif s_ok and not l_ok:
                os.makedirs(os.path.dirname(latch) or ".", exist_ok=True)
                open(latch, "a").close()
                out.append({"group": name, "restored": "latch", "from": "sentinel",
                            "path": latch, "ok": os.path.exists(latch)})
            elif l_ok and not s_ok:
                os.makedirs(os.path.dirname(sent) or ".", exist_ok=True)
                open(sent, "a").close()
                out.append({"group": name, "restored": "sentinel", "from": "latch",
                            "path": sent, "ok": os.path.exists(sent)})
        except OSError as exc:
            out.append({"group": name, "restored": "none", "ok": False,
                        "error": exc.__class__.__name__})
    return out


# --------------------------------------------------------------------------- io helpers
def _write_row(viol_path, row):
    try:
        os.makedirs(os.path.dirname(viol_path) or ".", exist_ok=True)
        with open(viol_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
        return True
    except OSError:
        return False


def _attribution(payload):
    """WHO. Everything the platform hands this hook about the caller, on every row, so a
    restore is not an anonymous event. `agent_id` is what `hook_record_attribution.py`
    already files; `actor` is deliberately NOT taken from any record's own field, because
    task 7's contract records that field as `forgeable: yes-and-undetected`."""
    ti = payload.get("tool_input") or {}
    return {"session_id": payload.get("session_id"),
            "agent_id": payload.get("agent_id"),
            "transcript_path": payload.get("transcript_path"),
            "cwd": payload.get("cwd"),
            "tool_name": payload.get("tool_name"),
            "command": (ti.get("command") or "")[:800],
            "file_path": ti.get("file_path")}


def _escalate(escalate, subject):
    if not os.path.isfile(escalate):
        return False, None
    try:
        r = subprocess.run(["bash", escalate, "--source", "posttool_seal_tripwire",
                            "--subject", subject],
                           capture_output=True, text=True, timeout=25)
        return True, r.returncode
    except (OSError, subprocess.SubprocessError):
        return False, None


def _load_manifest(manifest):
    with open(manifest, encoding="utf-8") as fh:
        return json.load(fh)


def _store_root_fallback(state_path):
    """Where the store is when the MANIFEST cannot be read to tell us.

    SEAL_STORE first, then the store root the previous call recorded in the rolling state
    file, then the default derived from this file's own location. The manifest may DECLARE a
    `latch_root`, so with the manifest gone the default is a guess -- the state file makes it
    a memory instead."""
    v = os.environ.get("SEAL_STORE")
    if v and v.strip():
        return v.strip()
    try:
        with open(state_path, encoding="utf-8") as fh:
            v = (json.load(fh) or {}).get("store_root")
        if v:
            return v
    except (OSError, ValueError, TypeError):
        pass
    return os.path.join(_state_root(None), "store")


def recover_from_store(store_root):
    """RESTORE EVERY MEMBER THE STORE KNOWS ABOUT, WITHOUT THE MANIFEST.

    The store's index records each member's absolute path, its class and its bytes, so it is
    self-describing: it does not need the manifest to say what to put back. That matters,
    because the manifest is ITSELF a protected member, and a call that destroys it used to
    blind the detector in the same stroke that disarmed the scan --
    `sed -n 'w <seal.json>'` writes an empty file over it and no token scan sees the path.
    Now the store puts the manifest back and everything else with it.
    """
    st = Store(store_root)
    if not st.load():
        return None, []
    restored, deltas = [], []
    for gname, g in sorted((st.index.get("groups") or {}).items()):
        for member, rec in sorted((g.get("members") or {}).items()):
            cls = rec.get("class", "frozen")
            if cls == "dir":
                continue                   # handled by the manifest-driven pass when it runs
            now = _digest(member)
            if now == rec.get("state"):
                continue
            kind = ("deleted" if now == "absent"
                    else "created" if rec.get("state") == "absent" else "content")
            deltas.append({"path": member, "group": gname, "class": cls, "kind": kind,
                           "before": rec.get("state"), "after": now, "authorised": False})
    if deltas:
        restored = restore({}, st, deltas)
    return st, restored


# --------------------------------------------------------------------------- argv modes
def _argv_mode(argv):
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("--build-store", action="store_true")
    ap.add_argument("--drop-store", action="store_true")
    ap.add_argument("--authorise", nargs="+", default=None)
    ap.add_argument("--commit", action="store_true")
    ap.add_argument("--note", default="")
    ap.add_argument("--by", default="unnamed")
    ap.add_argument("--groups", default="")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--status", action="store_true")
    a, _rest = ap.parse_known_args(argv)
    if not (a.build_store or a.drop_store or a.authorise or a.verify or a.status):
        return None
    return a


def idx_manifest(st):
    return (st.index or {}).get("manifest")


def run_argv(a):
    manifest = os.environ.get("SEAL_MANIFEST") or str(_DEFAULT_MANIFEST)
    try:
        man = _load_manifest(manifest)
    except (OSError, ValueError) as exc:
        sys.stderr.write("seal store: manifest %s unreadable (%s)\n"
                         % (manifest, exc.__class__.__name__))
        return 1
    cwd = os.getcwd()
    if a.drop_store:
        root = _store_root(man)
        try:
            shutil.rmtree(root)
            print("seal store: dropped %s" % root)
        except OSError as exc:
            print("seal store: nothing to drop at %s (%s)" % (root, exc.__class__.__name__))
        return 0
    if a.build_store:
        groups = [g for g in a.groups.split(",") if g] or None
        st, built = build_store(man, cwd, groups=groups, note=a.note)
        # LEAVE A POINTER. A manifest may DECLARE a non-default `latch_root`; if that manifest
        # is later destroyed, the default derivation is a guess. The rolling state file is
        # written at ARM time so the fall-back is a memory instead.
        sp = os.environ.get("SEAL_STATE") or (
            (os.environ.get("SEAL_MANIFEST") or str(_DEFAULT_MANIFEST)) + ".state.json")
        try:
            os.makedirs(os.path.dirname(sp) or ".", exist_ok=True)
            with open(sp, "w", encoding="utf-8") as fh:
                json.dump({"ts": _now(), "manifest": idx_manifest(st),
                           "store_root": st.root, "digests": {},
                           "store_index": _digest(st.index_path)}, fh,
                          indent=1, sort_keys=True)
        except OSError:
            pass
        n = sum(len((st.index["groups"].get(g) or {}).get("members") or {}) for g in built)
        print("seal store: built %s for group(s) %s, %d member record(s)"
              % (st.root, ",".join(built) or "(none armed)", n))
        return 0
    if a.authorise:
        st = Store(_store_root(man))
        st.load()
        p = st.write_authorisation(a.authorise, a.by, a.note)
        print("seal store: authorisation %s covers %d path(s)" % (p, len(a.authorise)))
        if a.commit:
            latch_root = _state_root(man)
            idx = st.index or {"groups": {}}
            members = _members_of(man, cwd)
            touched = 0
            for gname, g in (idx.get("groups") or {}).items():
                for path in a.authorise:
                    r = os.path.realpath(path)
                    if r in (g.get("members") or {}):
                        g["members"][r] = st.record(
                            r, _member_class(man, r, latch_root), latch_root)
                        touched += 1
            st.index = idx
            st.save()
            st.consume({"_file": p})
            print("seal store: committed %d member record(s) from the tree as it stands"
                  % touched)
        return 0
    # --verify / --status
    st = Store(_store_root(man))
    if not st.load():
        print("seal store: NO STORE at %s (%s)" % (st.root, st.error))
        print("arming_evidence %s" % ",".join(_arming_evidence()))
        return 1
    if a.status:
        for gname, g in sorted((st.index.get("groups") or {}).items()):
            print("group %s members=%d built=%s"
                  % (gname, len(g.get("members") or {}), g.get("built_utc")))
        print("armed %s" % ",".join(g["name"] for g in _armed_groups(man)))
        return 0
    deltas, unstored = verify(man, cwd, st, st.authorisations())
    for d in deltas:
        print("delta %s %s %s %s" % (d["kind"], d["class"], d["path"],
                                     "AUTHORISED" if d["authorised"] else "UNAUTHORISED"))
    for u in unstored:
        print("unstored %s" % u)
    print("deltas %d unstored %d" % (len(deltas), len(unstored)))
    return 1 if (deltas or unstored) else 0


# --------------------------------------------------------------------------- the hook
def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    a = _argv_mode(argv)
    if a is not None:
        return run_argv(a)

    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except (ValueError, TypeError):
        payload = {}

    mode = (os.environ.get("SEAL_TRIPWIRE_MODE") or "enforce").strip().lower()
    enforce = mode != "observe"
    manifest = os.environ.get("SEAL_MANIFEST") or str(_DEFAULT_MANIFEST)
    viol_path = os.environ.get("SEAL_VIOLATIONS") or str(_DEFAULT_VIOL)
    escalate = os.environ.get("SEAL_ESCALATE") or str(_DEFAULT_ESC)
    attrib = _attribution(payload)

    _state_path_early = os.environ.get("SEAL_STATE") or (manifest + ".state.json")
    try:
        man = _load_manifest(manifest)
    except (OSError, ValueError) as exc:
        # THE MANIFEST DISAPPEARING IS THE LOUDEST THING THIS HOOK CAN SEE, and in round 1 it
        # was the quietest: `return 0` in silence, so renaming the directory the manifest
        # lives in disarmed the PreToolUse seal AND blinded the detector in one call. Round 3
        # goes further: the manifest is a protected MEMBER, so the store holds its bytes, and
        # the store's index is self-describing. The manifest is put back here, with every
        # other member the store knows about, WITHOUT reading the manifest to find out how.
        evidence = _arming_evidence()
        sroot = _store_root_fallback(_state_path_early)
        st2, restored2 = (None, [])
        if enforce:
            st2, restored2 = recover_from_store(sroot)
        _write_row(viol_path, dict(
            {"ts": _now(), "class": "seal_manifest_unreadable", "enforced": enforce,
             "detector": "posttool_seal_tripwire.py", "manifest": manifest,
             "reason": "%s: %s" % (exc.__class__.__name__, exc),
             "arming_evidence": evidence, "store": sroot,
             "store_readable": st2 is not None, "restored": restored2,
             "restore_complete": (bool(restored2)
                                  and all(r["restored"] for r in restored2))}, **attrib))
        sys.stderr.write(
            "seal tripwire: the manifest %s is unreadable (%s)%s%s\n"
            % (manifest, exc.__class__.__name__,
               ("; %d member(s) including the manifest itself were restored from the "
                "pristine store at %s" % (len(restored2), sroot)) if restored2
               else ("; THE PRISTINE STORE AT %s COULD NOT BE READ EITHER" % sroot
                     if st2 is None else "; the store shows nothing to restore"),
               "; THE TOOL CALL IS FAILED" if (enforce and evidence) else ""))
        return 2 if (enforce and evidence) else 0

    cwd = payload.get("cwd") or os.getcwd()
    latch_root = _state_root(man)
    sroot = _store_root(man)
    st = Store(sroot)
    have_store = st.load()
    if not have_store:
        alt = _store_root_fallback(_state_path_early)
        if alt != sroot:
            st2 = Store(alt)
            if st2.load():
                st, have_store, sroot = st2, True, alt

    # A MANIFEST THAT PARSES AND NO LONGER DESCRIBES THE ARMED SET IS A DEGRADED MANIFEST.
    degraded = sorted(n for n in store_arms(man)
                      if n not in {str(g.get("name") or "")
                                   for g in (man.get("groups") or [])})
    if degraded and have_store:
        restored_d = restore({}, st, [
            d for d in ([{"path": m, "group": g, "class": r.get("class", "frozen"),
                          "kind": ("deleted" if _digest(m) == "absent"
                                   else "created" if r.get("state") == "absent"
                                   else "content"),
                          "before": r.get("state"), "after": _digest(m),
                          "authorised": False}
                         for g, gg in (st.index.get("groups") or {}).items()
                         for m, r in (gg.get("members") or {}).items()
                         if r.get("class") != "dir" and _digest(m) != r.get("state")])])
        _write_row(viol_path, dict(
            {"ts": _now(), "class": "seal_manifest_degraded", "enforced": enforce,
             "detector": "posttool_seal_tripwire.py", "manifest": manifest,
             "store": st.root, "groups_lost_from_manifest": degraded,
             "restored": restored_d,
             "note": ("the manifest parses and no longer declares a group the pristine store "
                      "records as armed. The manifest is a MEMBER of the set the store "
                      "protects, so this is a degraded manifest, not an ended phase; every "
                      "member the store knows about, the manifest included, has been put "
                      "back.")}, **attrib))
        _escalate(escalate, "seal-manifest-degraded")
        if enforce:
            sys.stderr.write(
                "seal tripwire: the manifest no longer declares armed group(s) %s that the "
                "pristine store records; %d member(s) including the manifest were restored. "
                "THE TOOL CALL IS FAILED.\n" % (",".join(degraded), len(restored_d)))
            return 2

    # 1 -- RE-ARM BOTH WAYS. A group armed by one token gets the other back.
    relatched = relatch(man)
    if relatched:
        _write_row(viol_path, dict(
            {"ts": _now(), "class": "seal_sentinel_restored", "enforced": enforce,
             "detector": "posttool_seal_tripwire.py", "manifest": manifest,
             "restored": relatched,
             "note": ("a group was still armed by ONE of its two tokens; the other has been "
                      "put back. The removal was not prevented -- PostToolUse runs after the "
                      "write -- but it did not persist, and BOTH tokens must now go in the "
                      "SAME tool call to disarm.")}, **attrib))

    armed = _armed_groups(man)

    # The rolling state file is written on EVERY path below, including the early returns, so
    # that "was the store there on the previous call?" is always answerable. It is the same
    # file, in the same shape, round 1 wrote; it has one more key in it now.
    state_path = os.environ.get("SEAL_STATE") or (manifest + ".state.json")
    try:
        with open(state_path, encoding="utf-8") as fh:
            prev_state = json.load(fh) or {}
    except (OSError, ValueError):
        prev_state = None
    store_was = None if prev_state is None else (prev_state.get("store_index") or "absent")

    def _save_state(digests):
        try:
            os.makedirs(os.path.dirname(state_path) or ".", exist_ok=True)
            tmp = state_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"ts": _now(), "manifest": manifest, "digests": digests,
                           "store_root": st.root,
                           "store_index": _digest(st.index_path)}, fh,
                          indent=1, sort_keys=True)
            os.replace(tmp, state_path)
        except OSError:
            pass

    if not armed:
        # RULE 1, unchanged and non-negotiable. A guard that denies unconditionally is an
        # outage, not a guard.
        _save_state({})
        return 0

    # 2 -- NO STORE, BUT THE TREE IS ARMED. Fail LOUD and leave the tree fail-closed: the
    # PreToolUse arm refuses writes while a store is missing under an armed group. Do NOT
    # rebuild here -- a store rebuilt from a tree someone just edited would adopt the edit as
    # the new authorised state, which is the attack wearing the repair's clothes.
    owe = [g for g in armed if os.path.exists(g["latch"]) or "store" in g["armed_by"]]
    if not have_store and not owe:
        # A group armed by its in-tree SENTINEL alone never had a store -- a fixture's scratch
        # manifest, or a bare `touch .BOOTSTRAP_PENDING`. That is round 2's configuration and
        # this hook reports it exactly as round 2 did rather than pretending to enforce.
        _save_state({})
        return 0
    if not have_store:
        _write_row(viol_path, dict(
            {"ts": _now(), "class": "seal_store_lost", "enforced": enforce,
             "detector": "posttool_seal_tripwire.py", "manifest": manifest,
             "store": st.root, "reason": st.error,
             "armed_groups": [g["name"] for g in armed],
             "latched_groups_owed_a_store": [g["name"] for g in owe],
             "arming_evidence": _arming_evidence(),
             "note": ("the pristine store is unreadable while a group is ARMED. Nothing can "
                      "be verified or restored until an operator rebuilds it with "
                      "`posttool_seal_tripwire.py --build-store`, and until then the "
                      "PreToolUse arm refuses every WRITE and allows every READ.")}, **attrib))
        _escalate(escalate, "seal-store-lost")
        _save_state({})
        # FAIL THE CALL THAT LOST IT, THEN GET OUT OF THE WAY. This hook cannot tell a read
        # from a write -- it is handed the same payload either way -- so exiting 2 on every
        # later call would make a store-less tree undiagnosable, which is the exact failure
        # the READ arm exists to prevent. The call that destroyed the store is failed here;
        # every call after it is refused (writes) or allowed (reads) by the PreToolUse
        # `store-missing` arm, which CAN tell them apart. `store_was` comes from the rolling
        # state file this hook has always written.
        first_loss = (store_was is None) or (store_was != "absent")
        sys.stderr.write(
            "seal tripwire: THE PRISTINE STORE IS GONE (%s) while group(s) %s are armed. "
            "Nothing could be verified or restored%s; the tree is fail-closed against "
            "WRITES and open to READS until `--build-store` is re-run by an operator.\n"
            % (st.root, ",".join(g["name"] for g in armed),
               "; THIS CALL LOST IT and is failed" if first_loss else ""))
        return 2 if (enforce and first_loss) else 0

    # 3 -- THE DECISION, TAKEN FROM THE FILESYSTEM
    auths = st.authorisations()
    deltas, unstored = verify(man, cwd, st, auths)
    unauth = [d for d in deltas if not d.get("authorised")]
    authed = [d for d in deltas if d.get("authorised")]

    # An AUTHORISED change becomes the new baseline, and the authorisation is consumed: a
    # single record covers a single change, so a stale one cannot bless a later edit.
    if authed:
        idx = st.index
        for d in authed:
            member = d.get("member") or d["path"]
            g = (idx.get("groups") or {}).get(d["group"]) or {}
            if member in (g.get("members") or {}):
                g["members"][member] = st.record(
                    member, _member_class(man, member, latch_root), latch_root)
        st.index = idx
        try:
            st.save()
        except OSError:
            pass
        for d in authed:
            rec = auths.get(os.path.realpath(d.get("member") or d["path"]))
            if rec:
                st.consume(rec)
        _write_row(viol_path, dict(
            {"ts": _now(), "class": "seal_change_authorised", "enforced": enforce,
             "detector": "posttool_seal_tripwire.py", "manifest": manifest,
             "changed": authed,
             "note": "covered by an authorisation record in the store; the store now records "
                     "the new bytes as authorised and the record is consumed"}, **attrib))

    restored = []
    if unauth and enforce:
        restored = restore(man, st, unauth)

    # 4 -- keep the round-1 rolling-digest state file, so the `protected_path_changed` row
    # shape every existing reader knows about is still produced.
    members = _members_of(man, cwd)["__all__"]
    now = {m: _digest(m, extra_prune=(_STORE_DIRNAMES
                                      if os.path.realpath(m) == os.path.realpath(latch_root)
                                      else frozenset())) for m in members}
    _save_state(now)

    if not unauth and not unstored and not relatched:
        return 0

    if relatched and not unauth and not unstored:
        # A GROUP LOST AN ARMING TOKEN AND GOT IT BACK. `relatch` runs before `verify`, so by
        # the time the protected set is compared the token is already pristine and no
        # `protected_path_changed` delta remains -- which is why this is reported and failed
        # HERE rather than swallowed as a clean call. Removing an arming token is the most
        # load-bearing unauthorised change there is: it is the one that would turn every
        # LATER call into an allowed one.
        if enforce:
            sys.stderr.write(
                "seal tripwire: %d arming token(s) were removed by this call and have been "
                "put back from a surviving witness. THE TOOL CALL IS FAILED. Recorded in "
                "%s.\n" % (len(relatched), viol_path))
            return 2
        return 0

    if unstored:
        _write_row(viol_path, dict(
            {"ts": _now(), "class": "seal_store_incomplete", "enforced": enforce,
             "detector": "posttool_seal_tripwire.py", "manifest": manifest,
             "unstored": unstored, "store": st.root,
             "note": "an armed group, or a member of one, has no record in the pristine "
                     "store, so its state cannot be decided. Fail closed."}, **attrib))

    if unauth:
        transport_invoked, transport_exit = _escalate(escalate, "seal-unauthorised-change")
        _write_row(viol_path, dict(
            {"ts": _now(), "class": "protected_path_changed", "enforced": enforce,
             "detector": "posttool_seal_tripwire.py", "manifest": manifest,
             "advisory": not enforce,
             "guarantee": ("no unauthorised change survives the tool call; the write itself "
                           "was NOT prevented and a command that used the changed bytes "
                           "within the same call got them once -- the declared TOCTOU "
                           "window"),
             "changed": [{"path": d["path"], "before": d["before"], "after": d["after"],
                          "kind": d["kind"], "class": d["class"], "group": d["group"]}
                         for d in unauth],
             "restored": restored,
             "restore_complete": all(r["restored"] for r in restored) if restored else False,
             "store": st.root,
             "transport": escalate, "transport_present": os.path.isfile(escalate),
             "transport_invoked": transport_invoked, "transport_exit": transport_exit},
            **attrib))

    failed = [r for r in restored if not r["restored"]]
    if enforce:
        sys.stderr.write(
            "seal tripwire: %d unauthorised change(s) to protected member(s) after this "
            "call; %d restored from the pristine store%s. THE TOOL CALL IS FAILED. Recorded "
            "in %s.%s\n"
            % (len(unauth), len(restored) - len(failed),
               (", %d COULD NOT BE RESTORED" % len(failed)) if failed else "",
               viol_path,
               " Members with no store record: %s." % ",".join(map(str, unstored))
               if unstored else ""))
        return 2
    sys.stderr.write(
        "seal tripwire: %d protected path(s) changed after a Bash call; recorded in %s "
        "(SEAL_TRIPWIRE_MODE=observe, nothing was restored and nothing was blocked)\n"
        % (len(unauth), viol_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
