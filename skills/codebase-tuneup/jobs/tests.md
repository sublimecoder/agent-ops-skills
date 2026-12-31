# tests: weak ones and slow ones

## Weak tests
Start with the kinds that most often cannot fail:
- tests that read source files as text and look for a string;
- tests with no assertion, or one that is always true;
- "nothing was sent" tests with no proof that the thing can be sent at all;
- tests that mock the unit they claim to test, or repeat what the type checker proves.

Before you propose a trim or delete, look through the last 30 days of CI failures. A test that caught a real mistake stays.

Give each file one verdict: **keep**, **trim**, **rewrite** or **delete**, with the reason and, for trim and delete, the test that already covers it. A source-reading test is often right when it guards a rule across many files, a build artifact, or a security list. A second agent challenges every verdict except keep. For each trim and delete, plant the bug and see the test that stays fail. List any check that is lost in the PR text, also one you accept losing.

## The plant rule
A rewrite or replacement counts only after this, one planted bug at a time:
1. Add the new test. It passes.
2. Break the product code in the way the test should catch. It fails, on the assertion you meant.
3. Restore the code. It passes. Then delete the old test.

An absence check also needs a **control**: the same setup where the thing does happen. Without it, a broken fixture passes too. Watch for an action that lands before the feature is armed (an autosave without its baseline, a listener not attached yet).

## Slow tests
Use per-file times from several CI runs and take the median. Then find the fixed waits.
- **Product timer** (debounce, autosave, poll): use a fake clock, and keep every wait the same length on it.
- **The test's own delay**: hold the reply and release it on demand.
- **A sleep before a wait for a condition**: delete the sleep.

A fake clock can hide a bug that only shows on the real one. Plant the bug before the change and record which tests fail. After the change the same tests must fail on the same assertions. If one stops failing, put that file back on the real clock. Then run it five times in a row.

Done when every file in scope has a verdict, and every changed test has been seen red on a planted bug.
