#!/usr/bin/bash -p
# pretool_no_self_scheduling.sh — the preventive half of GUAR.NO_SELF_SCHEDULING.
#
# CARRIED FORWARD FROM THE REFERENCE, whose .claude/settings.json:47 holds the identical
# refusal as the ONLY `exit 2` in the file. Two live mapping rows require it and both still
# carry `hook`: GUAR.NO_SELF_SCHEDULING ("so the launcher's clock remains the sole re-fire
# mechanism (decision: D1: no agent starts itself)") and HOOK.PreToolUse.ScheduleWakeup.
#
# ONE DELIBERATE DIFFERENCE FROM THE REFERENCE, and it is recorded in SEGMENT1_CHANGES.md:
# the reference wrote this refusal INLINE in settings.json. Here it is a FILE. An inline
# command has no path, so it cannot be fired on its own, cannot be tested, and cannot carry a
# `surface:` line whose executable a reader can open. The refusal text is carried verbatim.
#
# oq11 (status: confirmed) measured that a PreToolUse deny binds inside a delegated step and
# under --permission-mode bypassPermissions, which is what makes this a boundary rather than
# a promise.
#
# Exit: 2 — always. This hook has exactly one job.
set -u
cat >/dev/null 2>&1 || true    # drain the payload; the decision does not depend on it
echo 'BLOCKED: ScheduleWakeup is disabled in this harness. The user /loop cron is the sole re-fire; never self-schedule. End the turn now (STOP); the next /loop fire or task-notification resumes.' >&2
exit 2
