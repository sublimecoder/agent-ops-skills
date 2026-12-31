# waits: where agent sessions sit waiting

## Measure
```bash
python3 -I <skill folder>/scripts/waits.py --days 14 > <scratch>/waits.txt
```
It reads this repo's Claude Code transcripts, including those from worktrees. For before and after, use two windows of equal length with `--since` and `--until`.

Check retention first, for every coding agent on the machine (Claude Code, Codex, others): history should last at least six months. For Claude Code that is `cleanupPeriodDays` in `~/.claude/settings.json`; the default deletes transcripts after 30 days. Raising it is a settings change, so ask.

`--commands` also prints the longest commands. They can hold secrets: keep them out of reports.

## Read it
- Hours are agent-hours: three agents waiting one hour each count as three. In the total and in the poll table, calls that one agent runs in parallel count once. The category table adds them up. A permission prompt counts as tool time.
- None of these hours is a promised saving. Some of the waiting is needed.
- **Foreground polls by a subagent** are the first thing to fix. The agent pays for its whole context on each poll. The main session should own long waits as one background command whose exit wakes it.
- **`git push`** is mostly the pre-push hook. Time each step of the hook before you change it.
- **A long call in a cheap category** (git, search) usually queued for a lock inside a longer command. Read the command.
- This job covers time, not what the tokens cost.

## Fixes that tend to hold
Incremental typecheck. Lint only the areas that changed. Run independent light steps together, memory permitting. Put the exact wait command in the agent's brief or definition.

Done when each of the five largest categories has a cause and either a fix, a ruled-out reason, or an owner.
