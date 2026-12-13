---
name: overnight-run
description: Use when the user leaves a coding-agent session to work on its own for hours ("I'm going to bed", "keep working overnight", "while I'm away", "run as long as you can"). Asks every question in one batch before the user leaves, then works until the queue is empty without ever ending a turn on a question, parks merges and other risky actions behind a lock file, and leaves a morning report.
---

# overnight-run: questions first, then work until morning

An unattended session stops for one of two reasons. It needs an answer and the
user is asleep, or every remaining task needs the user's approval first. Both
can be solved before the user leaves, and that is most of what this skill does.

## 1. Recon (15 minutes or less)

Before writing any code, look at every candidate task: the tickets the user
named, or their open tickets if they named none. For each one:
- read the whole ticket, comments included, oldest first;
- check it isn't already done: an open PR, a merged PR, or a duplicate ticket;
- estimate how many files it touches;
- list its open decisions.

Drop what is done, already in progress, or blocked on something that can't be
phrased as a question.

## 2. One question batch, before the user leaves

Ask everything in at most 2 dialogs of 4 questions each, using your agent's
question dialog (AskUserQuestion in Claude Code). Put the
recommended option first, and name the ticket in each question.
- Open design decisions recon found.
- Plan approval for any task over the repo's plan threshold (3 files, if the
  repo has no rule): a one-line plan each, plus an "approve all listed plans"
  option.
- A fallback: what to pick up when the list runs out.

If recon raised no questions, say so in one line and ask none.

## 3. Start

1. Make a work dir on disk, never in `/tmp` (a reboot can wipe it):
   `mkdir -p ~/.cache/overnight-run && mkdir ~/.cache/overnight-run/<YYYY-MM-DD-HHMM>`
   (no `-p` on the second `mkdir`, so a second run the same night gets its own dir).
2. Create the ledger there with a no-clobber write (`set -o noclobber`), so two
   runs can never overwrite each other's.
3. Take the lock: `echo "<ledger path>" >> ~/.claude/away.lock`. While that file
   exists, the plugin's `away-merge-guard` hook refuses `gh pr merge` and
   `gh pr ready` in every session on the machine, not just this one. If the hook
   isn't installed, the lock is a reminder only.
4. Say in one line what will run and where the ledger is.

## 4. Run

**While work remains, never end a turn on a question and never open a dialog.**
An open dialog blocks the session until someone answers it. For each new question:
1. Post it as a comment on the ticket, if the ticket is the user's own.
2. Add it to the ledger with options and a recommendation.
3. Take the next task.

**Never done overnight, even with a question pending.** Each one goes in the
report as one line the user can run:
- merge, mark ready for review, re-queue, approve a deploy;
- writes to production or staging data;
- outbound messages and calls to external services;
- changes to settings, hooks or agent instruction files;
- closing or cancelling tickets;
- anything on another person's ticket.

**Go ahead:** commits, PRs, comments on the user's own tickets, follow-up
tickets after a duplicate check.

**Before each push to an open PR,** check `gh pr view <N> --json autoMergeRequest`.
If auto-merge is armed, park that PR: a green CI run would land the push in main
with no one awake.

**Waits:** give each CI or queue wait one background watcher whose exit notifies
the session. Never sleep in the foreground, and never end a turn "waiting"
without a live watcher.

**CI:** never rerun a red job without a verdict (see the `ci-triage` skill). If
the same check fails on main too, don't re-queue; park it.

**Ledger:** update it after each task. A long session compacts its context and
forgets what it finished; after a compaction, read the ledger and resume from it.

**Machine:** run one build-heavy job at a time, and check free memory before each
heavy step. Commit each fix as soon as its test passes.

**When the list runs out,** take the fallback from step 2, then your own PRs with
red CI, then a self-review of your open PRs. Then write the report.

## 5. Report and return

Finish the ledger and post the same summary in chat:
- **Shipped:** each PR, with its link and CI state.
- **Filed:** new tickets.
- **Parked questions:** each with options and a recommendation.
- **Waiting on you:** each parked action as one runnable line,
  e.g. `gh pr merge 1234 --squash`.
- **Skipped:** what the run didn't cover, and why.

Then open one dialog right away with the parked questions and actions. Don't
wait for the user to type: there is no work left, so the dialog blocks nothing.
Their answer, or their first prompt, means they're back. Then remove only this
run's line from `~/.claude/away.lock`, and delete the file only when it is
empty, because another away run may still hold it.

## Pairs well with

The `ask-guard` Stop hook in [sublimecoder/aios](https://github.com/sublimecoder/aios)
sends back a turn that ends on a prose question. Export
`ASK_GUARD_AWAY_GLOB="$HOME/.claude/away.lock"` once in the shell profile that
launches Claude Code (a running session doesn't pick up new variables). It only
acts while the lock exists, and keeps the hook quiet about stop points then.
