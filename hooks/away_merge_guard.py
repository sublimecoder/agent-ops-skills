#!/usr/bin/env python3
"""away-merge-guard: PreToolUse hook on Bash for the overnight-run skill.

While ~/.claude/away.lock exists (override with $AWAY_LOCK), refuse
`gh pr merge` and `gh pr ready` in every session on the machine, so an
unattended agent can't land code while the user is away. Exit 2 blocks the
call and sends stderr back to the agent. Anything unexpected fails open.

Run `python3 away_merge_guard.py --self-test` to check it.
"""
import json
import os
import re
import sys

# A guardrail against an agent forgetting the rule, not a boundary against one evading it:
# shell or `gh alias` aliases, other clients and the web UI get through. For a hard
# guarantee, require a human review in branch protection.
BLOCKED = re.compile(
    r"\bgh\s+pr\s+(?:(?:-R|--repo)(?:\s+|=)\S+\s+)?(?:merge|ready)\b"
    r"|\bgh\s+api\b.*(?:/pulls/\d+/merge\b|mergePullRequest|markPullRequestReadyForReview"
    r"|enablePullRequestAutoMerge)",
    re.S)
MESSAGE = ("Blocked: an away run holds {lock}, so merges and ready-for-review wait for the user. "
           "Park this as a one-line command in the run's report and take the next task.")


def lock_path():
    return os.path.expanduser(os.environ.get("AWAY_LOCK") or "~/.claude/away.lock")


def verdict(payload, lock):
    """(exit code, stderr text) for one PreToolUse payload."""
    if not isinstance(payload, dict) or not os.path.exists(lock):
        return 0, ""
    command = (payload.get("tool_input") or {}).get("command")
    if isinstance(command, str) and BLOCKED.search(command):
        return 2, MESSAGE.format(lock=lock)
    return 0, ""


def self_test():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        lock = os.path.join(d, "away.lock")
        run = lambda cmd: verdict({"tool_input": {"command": cmd}}, lock)[0]
        assert run("gh pr merge 12 --squash") == 0, "no lock: merge allowed"
        open(lock, "w").write("ledger\n")
        assert run("gh pr merge 12 --squash") == 2, "lock: merge blocked"
        assert run("cd repo && gh  pr ready 12") == 2, "lock: ready blocked"
        assert run("gh pr --repo o/r merge 12") == 2, "lock: --repo before merge blocked"
        assert run("gh pr -R o/r ready 12") == 2, "lock: -R before ready blocked"
        assert run("gh api -X PUT repos/o/r/pulls/12/merge") == 2, "lock: REST merge blocked"
        assert run("gh api graphql -f query='mutation { mergePullRequest(input: {}) { clientMutationId } }'") == 2, "lock: GraphQL merge blocked"
        assert run("gh api graphql -f query='mutation { enablePullRequestAutoMerge(input: {}) { clientMutationId } }'") == 2, "lock: auto-merge blocked"
        assert run("gh api repos/o/r/pulls/12") == 0, "lock: REST read allowed"
        assert run("gh pr view 12 --json state") == 0, "lock: reads allowed"
        assert run("git push origin HEAD") == 0, "lock: push allowed"
        assert verdict("not a dict", lock)[0] == 0, "bad payload fails open"
        assert verdict({"tool_input": None}, lock)[0] == 0, "missing input fails open"
    print("away-merge-guard self-test: all cases passed.")


def main():
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    code, text = verdict(payload, lock_path())
    if text:
        print(text, file=sys.stderr)
    return code


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test()
        sys.exit(0)
    try:
        sys.exit(main())
    except Exception:  # fail open: a broken guard must never trap a session
        sys.exit(0)
