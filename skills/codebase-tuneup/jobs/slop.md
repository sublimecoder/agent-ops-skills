# slop: code nobody would miss (report first)

Change nothing until the report is agreed.

1. **Scan** every tracked source file for candidates: exports nobody names, modules nobody imports, functions that only pass their arguments on, catch blocks that only rethrow, options no caller sets, comments that repeat the code, handling for cases that cannot happen, blocks copied between files.
2. **Sample.** Read a random set of files in full, about 1% or at least 30, and count removable lines. That gives the rate. If it is under about 2%, a line-by-line read of the whole repo is not worth it. Say so and work from the scan. The sample gives a rate, not proof that the rest is clean.
3. **Refute.** A second agent looks for whatever still uses each item: names built from strings, framework conventions, templates, build and deploy steps, settings files, other repos. "No import found" is a lead.
4. **Dedupe** against open tickets and count each line once.

Two copies that differ on purpose are not slop. Record why and leave them.

Write the report as one table, a row per group of similar items: what it is, where it sits, how many lines would go, and what could break. List real bugs separately, since they need a fix and not a removal. Mark every estimate as one. Ship removals as small PRs grouped by area, never mixed with behaviour changes.

After each PR, update the list of what is left, so shipped items are not proposed again.

Done when every candidate is removed, refuted or listed with its risk.
