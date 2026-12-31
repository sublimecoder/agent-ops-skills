#!/usr/bin/env python3
"""GitHub Actions timings and flakes. Read-only; needs an authenticated gh. Run it inside the repo.

  ci.py list                                  workflow files in this repo
  ci.py times  --workflow ci.yml [--runs 30]  per job: run, setup and queue time, and which job ends last
  ci.py flakes --workflow ci.yml [--days 14]  failures that passed on the same commit, and the tests they name
  ci.py --self-test
Options: --repo owner/name, --event pull_request|push|merge_group (times), --max-runs 200 (flakes).
"""
import argparse, collections, datetime as dt, json, re, statistics as st, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

SETUP = re.compile(r"set ?up|install|checkout|cache|initialize|^post |restore|deps", re.I)
ANSI = re.compile(r"\x1b\[[0-9;]*m")
TESTS = [re.compile(p, re.M) for p in (
    r"(?:FAIL|❯)\s+(?:\|[^|]*\|\s*)?(\S+?\.(?:test|spec)\.\w+)",   # vitest, jest
    r"\d+\) \[[^\]]+\] › (\S+?\.(?:spec|test)\.\w+)",               # playwright
    r"^(?:\S+Z )?\s+((?:apps/\S+/)?test/\S+_test\.exs):\d+\s*$",    # ExUnit
    r"FAILED (\S+?\.py)::",                                          # pytest
    r"rspec \./(\S+?_spec\.rb)",                                     # rspec
    r"bin/rails test (test/\S+?_test\.rb)",                          # rails
)]


def clean(s, most=160):
    """Names and logs can come from strangers' PRs: no control characters reach the terminal."""
    return re.sub(r"[\x00-\x1f\x7f-\x9f]", "", ANSI.sub("", s))[:most]


def when(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def gh(path, raw=False):
    p = subprocess.run(["gh", "api", path] + (["--allow-escape-sequences"] if raw else []), capture_output=True)
    if raw and p.returncode and b"unknown flag" in p.stderr:  # older gh
        p = subprocess.run(["gh", "api", path], capture_output=True)
    if p.returncode:
        print(f"gh api {path.split('?')[0]}: {clean(p.stderr.decode(errors='replace'))}", file=sys.stderr)
        return None
    text = p.stdout.decode("utf8", "replace")
    return text if raw else json.loads(text)


def pages(path, key, most):
    out = []
    for n in range(1, 11):
        j = gh(f"{path}{'&' if '?' in path else '?'}per_page=100&page={n}")
        if j is None:
            return out or None
        out += j[key]
        if len(j[key]) < 100 or len(out) >= most:
            break
    return out[:most]


def base(name):
    """Merge matrix shards but keep what tells jobs apart: 'Tests (shard 2/4)' is 'Tests', 'Tests (web 1/3)' is 'Tests (web)'."""
    name = re.sub(r"\s*\b(?:shard\s+)?\d+\s*/\s*\d+|(?<=\()\d+(?=\))", "", clean(name))
    return re.sub(r"\s*\(\s*\)", "", name).replace("( ", "(").strip()


def failing_tests(log):
    log = ANSI.sub("", log)
    return sorted({clean(m) for p in TESTS for m in p.findall(log)})


def flaky(failed, passed):
    """A failed (sha, job) is a flake candidate when the same job passed on the same commit. Read a log before you call it one."""
    return {k for k in failed if k in passed}


def times(repo, wf, event, n):
    q = f"repos/{repo}/actions/workflows/{wf}/runs?status=success" + (f"&event={event}" if event else "")
    runs = pages(q, "workflow_runs", n) or sys.exit("no green runs found")
    with ThreadPoolExecutor(8) as ex:
        jobs = list(ex.map(lambda r: pages(f"repos/{repo}/actions/runs/{r['id']}/jobs", "jobs", 1000), runs))
    run, setup, queue, last, wall = *(collections.defaultdict(list) for _ in range(3)), collections.Counter(), collections.defaultdict(list)
    for r, js in zip(runs, jobs):
        js = [j for j in js or [] if j["conclusion"] == "success" and j["started_at"] and j["completed_at"]]
        if not js:
            continue
        end = max(js, key=lambda j: j["completed_at"])
        # A summary job that only collects results always ends last, so look past jobs under 15 s.
        real = [j for j in js if when(j["completed_at"]) - when(j["started_at"]) >= 15] or js
        last[base(max(real, key=lambda j: j["completed_at"])["name"])] += 1
        wall[r["event"]].append(when(end["completed_at"]) - when(r["run_started_at"]))
        for j in js:
            k = base(j["name"])
            run[k].append(when(j["completed_at"]) - when(j["started_at"]))
            queue[k].append(max(0, when(j["started_at"]) - when(j["created_at"])))
            setup[k].append(sum(when(s["completed_at"]) - when(s["started_at"]) for s in j["steps"]
                                if s.get("started_at") and s.get("completed_at") and SETUP.search(s["name"])))
    if any(j is None for j in jobs):
        print(f"incomplete: the jobs of {sum(j is None for j in jobs)} of {len(runs)} runs could not be read")
    for e, v in wall.items():
        print(f"{e}: {len(v)} green runs, wall p50 {st.median(v):.0f} s, slowest {max(v):.0f} s")
    print(f"\n{'job':44}{'n':>5}{'run p50':>9}{'setup p50':>10}{'queue p50':>10}{'total min':>10}")
    for k, v in sorted(run.items(), key=lambda x: -sum(x[1]))[:20]:
        print(f"{k[:43]:44}{len(v):5}{st.median(v):9.0f}{st.median(setup[k]):10.0f}{st.median(queue[k]):10.0f}{sum(v) / 60:10.0f}")
    print("\nends last:", ", ".join(f"{k} ({n})" for k, n in last.most_common(6)))


def flakes(repo, wf, days, most):
    today = dt.datetime.now(dt.timezone.utc).date()
    window = [(today - dt.timedelta(i)).isoformat() for i in range(days)]
    listing = f"repos/{repo}/actions/workflows/{wf}/runs?created="
    with ThreadPoolExecutor(8) as ex:
        runs = [r for l in ex.map(lambda d: pages(listing + d, "workflow_runs", 1000), window) for r in l or []]
        # A run that went green on a rerun has conclusion "success", so attempts count as well as failures.
        suspect = [r for r in runs if r["conclusion"] == "failure" or r["run_attempt"] > 1]
        shas = {r["head_sha"] for r in suspect[:most]}
        look = [r for r in runs if r["head_sha"] in shas]
        jobs = list(ex.map(lambda r: pages(f"repos/{repo}/actions/runs/{r['id']}/jobs?filter=all", "jobs", 1000), look))
        failed, passed = collections.defaultdict(list), set()
        for r, js in zip(look, jobs):
            for j in js or []:
                key = (r["event"], r["head_sha"], j["name"])
                if j["conclusion"] == "success":
                    passed.add(key)
                elif j["conclusion"] == "failure":
                    failed[key].append(j["id"])
        ids = [(k, i) for k, v in failed.items() for i in v]
        logs = list(ex.map(lambda x: gh(f"repos/{repo}/actions/jobs/{x[1]}/logs", raw=True), ids))
    candidates = flaky(failed, passed)
    print(f"{len(runs)} runs in {days} days, {len(suspect)} failed or were rerun" + (f", newest {most} read" if len(suspect) > most else ""))
    print(f"{len(ids)} failed jobs, {sum(l is None for l in logs)} logs gone, {sum(j is None for j in jobs)} runs unread")
    group = collections.defaultdict(lambda: [0, 0])
    test = collections.defaultdict(lambda: [0, 0, set()])
    for (k, _), log in zip(ids, logs):
        group[base(k[2])][0] += 1
        group[base(k[2])][1] += k in candidates
        for t in failing_tests(log or ""):
            test[t][0] += 1
            test[t][1] += k in candidates
            test[t][2].add(k[1])
    print("\nfailed  passed on the same commit  job")
    for k, (a, b) in sorted(group.items(), key=lambda x: -x[1][0])[:15]:
        print(f"{a:6}{b:27}  {k}")
    print("\nfailed  passed on the same commit  commits  test file")
    for k, (a, b, c) in sorted(test.items(), key=lambda x: (-x[1][1], -x[1][0]))[:25]:
        print(f"{a:6}{b:27}{len(c):9}  {k}")


def self_test():
    assert base("Tests (2/4)") == base("Tests 2/4") == base("Tests (shard 2/4)") == "Tests" and base("Build (linux)") == "Build (linux)"
    assert base("Unit (web 1/4)") == "Unit (web)" and base("Docs (links 2/3, image build)") == "Docs (links, image build)" and base("Unit (3)") == "Unit"
    log = ("2026-01-01T00:00:00.0Z \x1b[31m FAIL \x1b[39m src/a.test.ts > adds\n"
           "2026-01-01T00:00:00.0Z   1) [chromium] › home.spec.ts:4:1 › loads\n"
           "2026-01-01T00:00:00.0Z      test/app/user_test.exs:12\n"
           "FAILED tests/test_x.py::test_y - boom\nrspec ./spec/models/user_spec.rb:9\n")
    assert failing_tests(log) == ["home.spec.ts", "spec/models/user_spec.rb", "src/a.test.ts", "test/app/user_test.exs", "tests/test_x.py"], failing_tests(log)
    assert failing_tests("all 12 tests passed in src/a.test.ts") == []
    assert failing_tests("FAIL src/\x1b]0;x\x07a.test.ts") == ["src/]0;xa.test.ts"] and base("T\x1b[2J\x9b") == "T[2J"
    assert flaky({("s1", "T"): [1], ("s2", "T"): [2]}, {("s1", "T"), ("s2", "Other")}) == {("s1", "T")}
    print("self-test ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", nargs="?", choices=["list", "times", "flakes"])
    ap.add_argument("--repo"); ap.add_argument("--workflow"); ap.add_argument("--event")
    ap.add_argument("--runs", type=int, default=30); ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--max-runs", type=int, default=200); ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.cmd or (a.cmd != "list" and not a.workflow):
        ap.error("give a command, and --workflow for times and flakes")
    repo = a.repo or subprocess.run(["gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"],
                                    capture_output=True, text=True).stdout.strip() or sys.exit("no GitHub repo here: pass --repo")
    if a.cmd == "list":
        for w in pages(f"repos/{repo}/actions/workflows", "workflows", 1000) or []:
            print(clean(w["path"].split("/")[-1]), "|", clean(w["name"]), "|", w["state"])
    elif a.cmd == "times":
        times(repo, a.workflow, a.event, a.runs)
    else:
        flakes(repo, a.workflow, a.days, a.max_runs)


if __name__ == "__main__":
    main()
