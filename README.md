# Agent Ops Skills

Two free skills for running coding agents on a team codebase, plus one small hook. They come from the skills I use daily on a production repo where agents open most of the pull requests, rewritten so they fit any repo on GitHub.

- **`overnight-run`**: for a session you leave running when you go to bed. The agent asks every question it needs before you leave, in at most two dialogs. Then it works until its list is empty without ever stopping on a question, parks merges and other risky actions for the morning, and leaves a report.
- **`ci-triage`**: gives every red CI run one verdict (REAL, INFRA, TIMEOUT-CANCEL, KNOWN-FLAKE, PRE-EXISTING or CANCELLED) with evidence, before anyone reruns it or calls it a flake. It says when a rerun is allowed and when main is broken for everyone.
- **`away-merge-guard` hook**: while `~/.claude/away.lock` exists, it refuses `gh pr merge`, `gh pr ready` and the `gh api` calls that merge, mark ready or turn on auto-merge, in every Claude Code session on the machine. `overnight-run` takes that lock when it starts and removes its line when you're back. It stops an agent that forgets the rule, not one trying to get around it: for a hard guarantee, require a human review in branch protection.

Neither skill merges, deploys or reruns CI on its own.

## Install

Tell your agent: "Read the README at https://github.com/sublimecoder/agent-ops-skills and install it."

**Claude Code** (installs both skills and the hook)

```
claude plugin marketplace add sublimecoder/agent-ops-skills
claude plugin install agent-ops-skills@agent-ops-skills
```

**Codex, Cursor, Gemini CLI, GitHub Copilot CLI and other agents** (uses the [skills](https://skills.sh) CLI; skills only, no hook)

```
npx skills add sublimecoder/agent-ops-skills
```

**Or by hand:** copy `skills/overnight-run/` and `skills/ci-triage/` into your agent's skills folder. For Claude Code that's `~/.claude/skills/`, or `.claude/skills/` inside one project. To add the hook by hand, register `hooks/away_merge_guard.py` as a `PreToolUse` hook on `Bash` in `~/.claude/settings.json`, the same way `hooks/hooks.json` does.

Both skills need `git` and the GitHub CLI (`gh`), signed in. The hook needs Python 3 as `python3`. On Windows, where that name is usually `py`, the hook doesn't run and nothing is blocked, so take the lock as a reminder only.

## Run it

Before bed, in the repo:

> I'm going to bed. Work through my open tickets overnight.

The agent spends up to 15 minutes reading the tickets, asks its questions in one batch, takes the lock and starts. In the morning you get a report: what shipped, what it filed, the questions it parked, and each action it left for you as one command to run.

When a PR goes red:

> Triage the failed checks on PR 1234.

You get a verdict per failed job, the rule that decided it, the evidence, and what to do next. The skill reads known flakes from one registry file (for example `.github/known-flakes.json`); its format is in `skills/ci-triage/SKILL.md`.

## Pairs well with

The `ask-guard` Stop hook in [sublimecoder/aios](https://github.com/sublimecoder/aios) sends back a turn that ends on a question asked in prose instead of in the question dialog. Export `ASK_GUARD_AWAY_GLOB="$HOME/.claude/away.lock"` once in the shell profile that launches Claude Code; it only acts while an overnight run holds the lock.

## Check it

```
python3 -I hooks/away_merge_guard.py --self-test
```

CI runs the same self-test on Linux, macOS and Windows.

## License

MIT. By [Jared Smith](https://sublimecoding.com).
