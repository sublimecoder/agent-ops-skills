# ci: speed and flakes

## Measure
```bash
C=<skill folder>/scripts/ci.py
python3 -I $C list
python3 -I $C times  --workflow <file.yml> --event pull_request --runs 30
python3 -I $C flakes --workflow <file.yml> --days 14
```
Run `times` once per event (`pull_request`, `push`, `merge_group`): they often use different runners.

## Speed
- Compare like with like: same event, same set of jobs, first attempts, and enough runs on both sides. Give the number of runs. If the ranges overlap, write "no difference shown", not "no gain".
- Only the job that **ends last** sets the wall time. The script skips jobs under 15 s, because a summary job always ends last. Work on that one, then measure again, because another job takes its place.
- Split its time into queue, setup and work. Queue time needs more or freer runners. Setup needs caching or a shared build. Work needs sharding or faster tests.
- Look for: full git history fetched for no reason, a cache that never hits, the same build made in several jobs, superseded runs left running, jobs that run for paths they do not cover.
- Check runner memory before raising test workers. Trial it on a temporary branch: same commit, both settings, at least three runs each. Decide the pass mark first.
- A partial clone can be slower than a full one when the job reads history. Time it.

## Flakes
- "Passed on the same commit" is a flake **candidate**. Read the failed log first: a lost runner, an outage or a moved base branch (`pull_request`) looks the same.
- A test that fails on many commits and never passes on the same one is probably broken or has caught something real. Without a rerun you do not know: say so.
- If you cannot reproduce it, make CI keep a trace when it fails, and stop there.
- Fix the cause: wait for the condition, control the clock, isolate shared state. A retry or a longer timeout hides it.
- Prove the fix under load or with repeated runs, and break the product code once to see the test still fail.

Done when the last-ending job and every flake that hit more than one commit has a fix, a ruled-out reason, or a ticket. CI config changes always need a yes.
