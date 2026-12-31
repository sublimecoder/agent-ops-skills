#!/usr/bin/env python3
"""Where Claude Code sessions wait: tool time by category, foreground polls by agent type, longest calls.

Reads local transcripts only. Run from inside a repo, or pass --project.
  waits.py [--days 14] [--since YYYY-MM-DD --until YYYY-MM-DD] [--project PATH] [--top 25] [--commands]
  waits.py --self-test
"""
import argparse, collections, datetime as dt, glob, json, os, re, subprocess, sys, tempfile

ROOT = os.path.expanduser("~/.claude/projects")
USER_WAIT = {"AskUserQuestion", "ExitPlanMode"}
POLL = re.compile(r"\bsleep \d|\buntil .*\bdo\b|\bwhile .*sleep|tail --pid|gh run watch|gh pr checks.*--watch", re.S)
CATS = [(n, re.compile(p)) for n, p in [
    ("poll or sleep loop", POLL.pattern),
    ("git push (and its hooks)", r"\bgit\b[^|;&\n]*\bpush\b"),
    ("install", r"\b(npm|pnpm|yarn|bun) (ci|install|i)\b|mix deps\.get|bundle install|pip install|uv sync"),
    ("browser tests", r"playwright|cypress|wallaby"),
    ("tests", r"vitest|jest|(npm|pnpm|yarn|bun) (run )?test|mix test|pytest|rspec|rails test|go test|cargo test"),
    ("typecheck, lint, format", r"\btsc\b|typecheck|eslint|\blint\b|dialyzer|credo|rubocop|mypy|ruff|clippy|mix format"),
    ("build", r"run build|vite build|mix compile|assets\.deploy|cargo build|go build|docker build"),
    ("gh", r"\bgh\b"), ("git", r"\bgit\b"),
    ("search or read", r"\b(grep|rg|find|cat|sed|ls|head|tail|jq|wc)\b"),
]]


def seconds(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def slug(path):
    return re.sub(r"[^A-Za-z0-9]", "-", path)


def repo_root():
    """The main checkout, also from a worktree."""
    p = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True)
    return os.path.dirname(p.stdout.strip()) if p.returncode == 0 else os.getcwd()


def project_dirs(path):
    """Transcript folders of this checkout and its worktrees; sessions started in a subfolder are not counted. 'app' must not match 'app-private'."""
    p = subprocess.run(["git", "-C", path, "worktree", "list", "--porcelain"], capture_output=True, text=True)
    trees = [l[9:] for l in p.stdout.splitlines() if l.startswith("worktree ")]
    names = {slug(t) for t in [path, *trees]}
    # Removed worktrees are no longer listed; Claude Code keeps its own under .claude/worktrees.
    return [d for d in glob.glob(f"{ROOT}/*") if os.path.basename(d) in names or os.path.basename(d).startswith(slug(path) + "--claude-worktrees-")]


def merged(rows):
    """Seconds with at least one call open, per transcript, so parallel calls count once."""
    total = 0
    for f in {r["file"] for r in rows}:
        end = 0
        for a, s in sorted((r["t"], r["s"]) for r in rows if r["file"] == f):
            total += max(0, a + s - max(a, end))
            end = max(end, a + s)
    return total


def clean(cmd):
    """One short line without control characters, safe to print."""
    return re.sub(r"[\x00-\x1f\x7f-\x9f]+", " ", cmd)[:110]


def category(name, inp):
    if name in USER_WAIT:
        return "waiting for the user"
    if name != "Bash":
        return name
    cmd = str(inp.get("command", ""))
    return "Bash: " + next((n for n, p in CATS if p.search(cmd)), "other") + (" [background]" if inp.get("run_in_background") else "")


def agent_type(path):
    if "subagents" not in path:
        return "main session"
    try:
        return json.load(open(path[:-6] + ".meta.json")).get("agentType") or "unknown subagent"
    except (OSError, ValueError):
        return "unknown subagent"


def read(files, since, until):
    """One row per finished tool call. A resumed session copies old lines, so calls are deduped by id."""
    seen, rows = set(), []
    for f in files:
        pending, who = {}, agent_type(f)
        for line in open(f, errors="replace"):
            if '"tool_use"' not in line and '"tool_result"' not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            content, t = (d.get("message") or {}).get("content"), d.get("timestamp")
            if not isinstance(content, list) or not t:
                continue
            for b in content:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "tool_use":
                    pending[b["id"]] = (t, b["name"], b.get("input") or {})
                elif b.get("type") == "tool_result" and b.get("tool_use_id") in pending:
                    i = b["tool_use_id"]
                    t0, name, inp = pending.pop(i)
                    if i in seen or not since <= t0[:10] <= until:
                        continue
                    seen.add(i)
                    cmd = str(inp.get("command", "")) if name == "Bash" else ""
                    rows.append(dict(t=seconds(t0), s=seconds(t) - seconds(t0), cat=category(name, inp), who=who, file=f, cmd=cmd,
                                     poll=bool(cmd and POLL.search(cmd) and not inp.get("run_in_background"))))
    return rows


def report(rows, top, commands=False):
    groups = collections.defaultdict(list)
    for r in rows:
        groups[r["cat"]].append(r["s"])
    work = [r for r in rows if r["cat"] != "waiting for the user"]
    print(f"waiting on tools, not the user: {merged(work) / 3600:.1f} agent-hours ({sum(r['s'] for r in work) / 3600:.1f} if parallel calls are added up) in {len(work)} calls")
    print("Hours per category add up parallel calls, so they can exceed the total.")
    print(f"\n{'category':42}{'calls':>8}{'hours':>8}{'p50 s':>8}{'p90 s':>8}{'max s':>8}")
    for k, v in sorted(groups.items(), key=lambda x: -sum(x[1]))[:top]:
        v.sort()
        print(f"{k[:41]:42}{len(v):8}{sum(v) / 3600:8.1f}{v[len(v) // 2]:8.1f}{v[int(len(v) * .9)]:8.1f}{v[-1]:8.0f}")
    polls = collections.defaultdict(list)
    for r in rows:
        if r["poll"]:
            polls[r["who"]].append(r)
    print(f"\nforeground polls\n{'who':34}{'sessions':>9}{'polls':>7}{'hours':>8}{'under 60 s':>11}")
    for k, v in sorted(polls.items(), key=lambda x: -sum(r["s"] for r in x[1]))[:12]:
        print(f"{k[:33]:34}{len({r['file'] for r in v}):9}{len(v):7}{merged(v) / 3600:8.1f}{sum(r['s'] < 60 for r in v):11}")
    print("\nlongest calls")
    for r in sorted(work, key=lambda r: -r["s"])[:10]:
        print(f"{r['s']:7.0f} s  {r['cat']}" + (f": {clean(r['cmd'])}" if commands else ""))


def self_test():
    def use(i, t, name, **inp):
        return {"timestamp": t, "message": {"content": [{"type": "tool_use", "id": i, "name": name, "input": inp}]}}

    def result(i, t):
        return {"timestamp": t, "message": {"content": [{"type": "tool_result", "tool_use_id": i}]}}
    with tempfile.TemporaryDirectory() as d:
        a, b = d + "/a.jsonl", d + "/b.jsonl"
        lines = [use("1", "2026-01-02T00:00:00Z", "Bash", command="sleep 30; cat log"), result("1", "2026-01-02T00:00:30Z"),
                 use("2", "2026-01-02T00:01:00Z", "Bash", command="mix test"), result("2", "2026-01-02T00:02:00Z"),
                 use("3", "2026-01-02T00:03:00Z", "AskUserQuestion"), result("3", "2026-01-02T01:03:00Z"),
                 use("4", "2025-12-01T00:00:00Z", "Read"), result("4", "2025-12-01T00:00:09Z")]
        for f in (a, b):  # b repeats a, as a resumed session does
            open(f, "w").write("\n".join(json.dumps(x) for x in lines) + "\nnot json \"tool_use\"\n")
        rows = read([a, b], "2026-01-01", "2026-01-31")
    assert [(r["s"], r["cat"], r["poll"]) for r in rows] == [
        (30, "Bash: poll or sleep loop", True), (60, "Bash: tests", False), (3600, "waiting for the user", False)], rows
    assert merged([dict(file="a", t=0, s=60), dict(file="a", t=30, s=60), dict(file="a", t=200, s=10), dict(file="b", t=0, s=60)]) == 160
    assert slug("/home/me/my_app") == "-home-me-my-app"
    assert clean("a\n\x1b[2Jb") == "a [2Jb"
    print("self-test ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project"); ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--since"); ap.add_argument("--until"); ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--commands", action="store_true", help="print the longest commands; they can hold secrets, so keep them out of reports")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    until = a.until or dt.datetime.now(dt.timezone.utc).date().isoformat()
    since = a.since or (dt.date.fromisoformat(until) - dt.timedelta(a.days - 1)).isoformat()
    path = os.path.abspath(os.path.expanduser(a.project)) if a.project else repo_root()
    start = dt.datetime.fromisoformat(since).timestamp() - 86400
    files = [f for d in project_dirs(path) for f in glob.glob(glob.escape(d) + "/**/*.jsonl", recursive=True) if os.path.getmtime(f) >= start]
    rows = read(files, since, until)
    print(f"{path}: {len(files)} transcripts, {since} to {until}")
    if not rows:
        sys.exit("no tool calls found: check --project and the dates")
    report(rows, a.top, a.commands)


if __name__ == "__main__":
    main()
