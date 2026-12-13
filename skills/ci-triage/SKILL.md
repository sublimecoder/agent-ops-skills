---
name: ci-triage
description: Classify a red CI run (PR run, merge-queue run or push to main) as REAL, INFRA, TIMEOUT-CANCEL, KNOWN-FLAKE, PRE-EXISTING or CANCELLED, with evidence, before anyone reruns it or calls it a flake. Use when a PR's checks are red, a PR was ejected from the merge queue, or before deciding whether to rerun a job.
---

# ci-triage: a verdict before any rerun

An agent that reruns red jobs "to see if it's flaky" will rerun a real failure
until it passes by luck, and on a merge queue every rerun pays for a full gate
run. This skill gives every red run one class, with evidence, so only real
failures reach a human and only safe reruns happen.

It is read-only. It never reruns anything itself; it says whether a rerun is
allowed, and the user or the session decides.

## Gather the evidence

```bash
gh pr checks <N>                                  # which checks are red
gh run view <run-id> --json event,headSha,headBranch,createdAt,conclusion,jobs
gh run view <run-id> --log-failed                 # failed steps' logs
gh pr diff <N> --name-only                        # files the PR touches
gh run list --branch main --workflow <file> --limit 10   # is main red too?
```

For each failed job, note the failing step, the first real error line, the
test or file it names, and whether the job hit its `timeout-minutes` cap.

## Classify, in this order

The first rule that matches wins.

1. **Skip the rollup.** A summary job that only aggregates other jobs inherits
   their verdict. Classify the jobs it depends on instead.
2. **Never started.** A job the provider never ran (an Actions spending limit,
   no runner available) is **INFRA**. Always escalate: no rerun can start until
   the cause is fixed.
3. **Overlap means REAL.** If the PR could have caused it, it is **REAL**, even
   if it also looks like a known flake:
   - the failing test or file is in the PR's diff;
   - the PR changes a workflow file or a lockfile (that overlaps every job);
   - the failing step is a ratchet or count check (type errors, lint counts,
     translation keys): those are about code by construction.
4. **Lost runner.** The runner died or was preempted mid-step (the step shows as
   cancelled with no error of its own, on a self-hosted or spot runner): **INFRA**.
5. **Timeout.** Cancelled at the job's `timeout-minutes` cap: **TIMEOUT-CANCEL**.
   Not automatically infra: a hang the PR introduced looks the same.
6. **Cancelled early.** Cancelled well below the cap (a concurrency cancel, a
   manual cancel, a fail-fast stop after another job failed): **CANCELLED**. In a
   fail-fast run, classify the job that failed and ignore its cancelled siblings.
7. **Known flake.** The failed step's log matches an active entry in the flake
   registry, it is the only failure in the run, and the entry's ticket isn't
   closed: **KNOWN-FLAKE**. A match on a closed ticket is a regression: **REAL**.
8. **Pre-existing.** The same job and test failed on main, or in 2 or more other
   runs at different SHAs in the last 24 hours that don't touch its files:
   **PRE-EXISTING**. Main is broken.
9. **Infra signature.** Network or package-mirror errors in an install step
   (DNS failures, registry 5xx, connection resets): **INFRA**.
10. **Anything else: REAL.** If nothing explains it, treat it as caused by the PR.

## What each verdict allows

| Verdict | Next step |
|---|---|
| REAL | Fix it. No rerun. |
| PRE-EXISTING | Main is broken. Don't rebase or re-queue this PR; wait for the fix on main, then update the branch. Report it once per job and assertion, not once per PR. |
| KNOWN-FLAKE | At most 2 reruns per job per commit. Never rerun a merge-queue run: report "dequeued by flake X, re-queue?" and let a human re-queue. |
| INFRA | Wait until the same step has passed in a newer run on another branch, then rerun once. A lost runner reruns once right away; lost again on the same commit, escalate, since the PR may be starving the runner. |
| TIMEOUT-CANCEL | One rerun of that job. A second timeout on the same commit escalates as a possible hang. |
| CANCELLED | Nothing. |

**Never rerun:** a push run on main (a rerun can fire a deploy), a merge-queue
run, or a stale run (the PR was pushed after the run started).

## Before re-queueing an ejected PR

Re-queue only once the PR's own failure is fixed, or when the verdict is
KNOWN-FLAKE. If it is PRE-EXISTING, or the same job and assertion failed in
another queue entry within the hour, main is broken for everyone: leave the PR
out and re-queue after the fix merges. Each re-queue into a broken main pays a
full gate run, and every entry behind it rebuilds too.

## The flake registry

One file is the only list of known flakes, e.g. `.github/known-flakes.json`.
Never call something a flake from memory.

```json
[
  {
    "id": "checkout-e2e-timeout",
    "job": "e2e",
    "match": "Timeout 30000ms exceeded.*checkout\\.spec",
    "status": "active",
    "ticket": "https://github.com/org/repo/issues/123",
    "added": "2026-01-15"
  }
]
```

- `status`: `active` matches; `fixed` and `quarantined` never match, so a
  recurrence of a fixed flake shows up as REAL.
- `match` is a regex run against the failed step's log only, not the whole run.
- Expire entries after 60 days; a flake nobody fixed in that time gets a fresh look.
- A job that isn't in the registry but passes on rerun is a candidate. Draft the
  entry and its ticket, and ask the user before adding it.

## Report

For each failed job: the verdict, the rule that decided it, the evidence (step,
error line, file, the overlapping diff path or the matching registry entry), and
one "your move" line.
