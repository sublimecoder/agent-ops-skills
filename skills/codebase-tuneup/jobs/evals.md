# evals: mistakes agents repeat here

1. **Collect** from this repo's transcripts (`~/.claude/projects/<repo path with dashes>/`, plus the folders that add `--claude-worktrees-` to that name; a bare `*` would also read other projects whose names start the same way): user corrections, repeated tool errors, and hook denials. Group them by mistake and count sessions. Keep those that happened in three or more. Transcripts are private: keep quotes out of commits and PRs.
2. **Write a case** for each: a natural prompt that led to the mistake, and a check a script can grade. Do not hint at the right answer. Grade the first real command or edit. Reuse the repo's own guard hooks as graders where they exist.
3. **Test the grader** on known good and known bad answers before you trust a score.
4. **Run it isolated**: a separate clone, an invalid GitHub token, and a PreToolUse hook that records the target command, denies it and stops the run. Let only plain reads through. Use `claude -p` with turn and budget limits. The command under test must never execute.
5. **Confirm the mistake** at least three runs per case and model. A case that passes every time is already fixed. Drop it.
6. **Fix the cause.** Look first for an instruction that tells the agent to do the wrong thing: one wrong line in CLAUDE.md can cause every failure. Then try a clearer instruction, then a hook. Change one thing per round.
7. **Rerun** all cases, at least five runs for the fixed one, to see that nothing else got worse.

Instructions, hooks and settings are the user's: propose the exact line, with scores before and after, and wait for a yes.

Done when each case has a before and after score, or a reason it was dropped.
