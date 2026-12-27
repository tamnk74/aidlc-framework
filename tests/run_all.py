#!/usr/bin/env python3
"""Run every test of the framework, several at a time.

  python3 tests/run_all.py [-j N] [--node] [--again] [WORD ...]     # WORD: only tests whose file::Class.test contains one of them

It installs the package in a temporary project, runs the framework's own suites there (they expect a project around
them), and the installer's tests beside them, each test in its own process. test_install.py's InstalledFramework is left
out: it does the same, one suite after another. With --node the project gets the Node.js version, and the same tests run its
scripts (see on_node.py). Prints the output of what failed, the slowest tests and one total.
Exit 1 when anything failed, or when a suite holds no tests. Standard library only.
"""
import argparse, ast, concurrent.futures as cf, glob, json, os, re, shutil, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIMES = os.path.join(tempfile.gettempdir(), "aidlc-test-times.json")
FAILED = os.path.join(tempfile.gettempdir(), "aidlc-test-failed.json")


def tests(path):
    """["Class.test_name"] of one file, inherited tests aside."""
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    return [f"{c.name}.{t.name}" for c in tree.body if isinstance(c, ast.ClassDef) for t in c.body
            if isinstance(t, ast.FunctionDef) and t.name.startswith("test")]


def run(job):
    path, name, cwd, via = job
    t0 = time.time()
    p = subprocess.run([sys.executable, *via, path, name], cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    ran = re.search(r"Ran 1 test\b", p.stderr)
    return p.returncode if ran else p.returncode or 1, "skipped=1" in p.stderr, time.time() - t0, p.stdout + p.stderr


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-j", type=int, default=max(1, (os.cpu_count() or 2) - 2), help="tests at a time (default: cores less 2)")
    ap.add_argument("--node", action="store_true", help="test the Node.js version of the scripts")
    ap.add_argument("--again", action="store_true", help="only the tests that failed last time")
    ap.add_argument("word", nargs="*")
    a = ap.parse_args()
    tmp = tempfile.mkdtemp(prefix="aidlc-all-")
    try:
        proj = os.path.join(tmp, "shop")
        os.makedirs(proj)
        with open(os.path.join(proj, "package.json"), "w", encoding="utf-8") as f:
            json.dump({"name": "shop", "scripts": {"test": "vitest run"}}, f)
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=proj, check=True)
        if a.node:
            subprocess.run([os.environ.get("NODE") or "node", os.path.join(ROOT, "install.mjs"), "install", proj, "--local"], check=True, capture_output=True)
            for d in glob.glob(os.path.join(ROOT, "framework", ".claude", "skills", "*", "tests")):       # a Node.js project gets no tests
                shutil.copytree(d, os.path.join(proj, os.path.relpath(d, os.path.join(ROOT, "framework"))))
        else:
            subprocess.run([sys.executable, os.path.join(ROOT, "install.py"), "install", proj, "--local"], check=True, capture_output=True)
        via = [os.path.join(ROOT, "tests", "on_node.py")] if a.node else []
        suites = [(f, ROOT) for f in sorted(glob.glob(os.path.join(ROOT, "tests", "test_*.py")))] + \
                 [(f, proj) for f in sorted(glob.glob(os.path.join(proj, ".claude", "skills", "*", "tests", "test_*.py")))]
        bad = [f"{os.path.basename(f)} holds no tests" for f, _ in suites if not tests(f)]
        # test_node_library.py calls the library itself, so on_node.py, which turns names back into Python's, must not touch it
        jobs = [(f, t, cwd, [] if f.endswith("test_node_library.py") else via) for f, cwd in suites for t in tests(f) if not t.startswith("InstalledFramework.")]
        if a.again and os.path.isfile(FAILED):
            with open(FAILED, encoding="utf-8") as f:
                failed = set(json.load(f))
            jobs = [j for j in jobs if f"{os.path.basename(j[0])}::{j[1]}" in failed]
        jobs = [j for j in jobs if not a.word or any(w in f"{os.path.basename(j[0])}::{j[1]}" for w in a.word)]
        try:                                    # the slowest of the last run first, so no long test is left alone at the end
            with open(TIMES, encoding="utf-8") as f:
                last = json.load(f)
        except (OSError, ValueError):
            last = {}
        jobs.sort(key=lambda j: -last.get(f"{os.path.basename(j[0])}::{j[1]}", 0))
        t0, took, skipped = time.time(), [], 0
        with cf.ThreadPoolExecutor(a.j) as pool:
            for (path, name, _, _), (code, skip, secs, out) in zip(jobs, pool.map(run, jobs)):
                label = f"{os.path.basename(path)}::{name}"
                took.append((secs, label))
                skipped += skip
                if code:
                    bad.append(label)
                    print(f"---- {label}\n{out[-4000:]}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    with open(TIMES, "w", encoding="utf-8") as f:
        json.dump({**last, **{label: round(secs, 1) for secs, label in took}}, f)
    with open(FAILED, "w", encoding="utf-8") as f:
        json.dump(bad, f)
    print("slowest: " + ", ".join(f"{label} {secs:.0f}s" for secs, label in sorted(took, reverse=True)[:4]))
    for b in bad:
        print("FAILED", b)
    print(f"{len(jobs)} tests, {skipped} skipped, {time.time() - t0:.0f}s. Result: {'FAIL' if bad or not jobs else 'PASS'}")
    sys.exit(1 if bad or not jobs else 0)


if __name__ == "__main__":
    main()
