---
name: codebase-tuneup
description: Run one maintenance job on the current repo (agent waits, CI speed and flakes, weak and slow tests, slop, agent failure evals, app cost and speed), measured before and after.
disable-model-invocation: true
---

# Codebase tune-up

`/codebase-tuneup <job> [scope]` runs one job on the repo you are in. With no job, print the table and ask which one.

| Job | File | Answers | Run it again |
|---|---|---|---|
| `waits` | `jobs/waits.md` | Where do agent sessions sit waiting? | monthly, or when sessions feel slow |
| `ci` | `jobs/ci.md` | What makes CI slow, and which failures are flakes? | monthly |
| `tests` | `jobs/tests.md` | Which tests cannot fail, and which only sleep? | quarterly |
| `slop` | `jobs/slop.md` | What code could go without anyone noticing? | twice a year |
| `evals` | `jobs/evals.md` | Which mistakes do agents repeat here, and does a new instruction stop them? | after changing instructions, hooks or models |
| `app` | `jobs/app.md` | Where does the app spend time and money? | quarterly |

`waits` and `ci` measure with scripts in `scripts/`, inside this skill's own folder. The other jobs are written steps.

## Every job, in order

1. **Read the repo's rules** (CLAUDE.md, AGENTS.md, CI config, issue tracker, open PRs). They win over this file: approval steps, worktree limits, one heavy command at a time, who may merge. Done when you can name the test, lint and build commands and what needs approval.
2. **Read the last run** at `~/.cache/codebase-tuneup/<repo>/<job>/last.md`, if it exists. It holds the last numbers and the ideas already ruled out. An idea on that list needs new evidence to come back.
3. **Take the baseline.** One number per claim, with the command that produced it. Done when a second person could rerun it.
4. **List candidates**, biggest measured cost first.
5. **Refute each candidate.** A separate agent gets the candidate and tries to prove it wrong, already fixed, or not worth it. It checks callers, config, dynamic use, open PRs and tickets. Only survivors go on.
6. **Agree the scope.** Show the survivors with size of win and risk, and ask which to build. Billing, auth, migrations, data deletion, CI config and anything that closes or deletes in bulk always need a yes.
7. **Build one small change per win**, each on its own branch. Put before, after and risk (low, medium, high) at the top of the PR. If the change turns out to need more files than agreed, stop and ask before editing them.
8. **Measure again** the same way. If the gain is smaller than the spread between two runs of the same code, say so and drop the claim.
9. **Report** the wins ranked by gain and risk, and what was not covered. Then **write `last.md`**: date, commit, baseline and new numbers, what shipped, what was ruled out and why, what was not covered.

## Traps that cost time before

- A saving in one place can hide: a job that is not the last to finish does not shorten CI, and a test that sleeps does not use CPU.
- One before and one after run prove nothing when runs of the same code differ by 15%. Repeat runs, or compare a smaller unit such as a single file.
- A modelled saving is a guess until measured. Label it.
- For a large repo, count and sample before reading everything. If a random sample shows little to gain, stop and report that.
- A stand-in is not the measurement: the number of sign-ins does not tell how often a page is loaded. If you could not measure it, say so.
- An agent's finding is a lead. Open the code before you repeat it.

## Credit

The job list grew out of a prompt thread by Theo (t3.gg), December 24, 2026: https://x.com/theo/status/2136193752117252340. The steps, scripts and traps here were rewritten after running the jobs on two codebases.
