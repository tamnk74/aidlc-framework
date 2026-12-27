#!/usr/bin/env python3
"""Mutation gate for critical modules: do the tests notice when the guard logic is broken on purpose?

Usage:
  mutation_check.py --files src/orders/guard.ts [--tests extra.test.ts] [--max 40] [--min 70]
  mutation_check.py --root NNN --ticket T-003 --base main          the critical files the change touches
  mutation_check.py --root NNN --ticket T-003 --base main --verify  read the recorded result only (Gate G3)

A critical module is a changed non-test source file, in any language, at [develop] critical_tier or above in
docs/aidlc/risk-tiers.md (Tier 3: the safety guards and other modules whose failure is costly). Tier 3 files that are
not program source, and migrations and infrastructure, are listed as not mutated.

The built-in tool covers .ts/.tsx files under src/ tested with Vitest. For any other stack set
  [develop] mutation_command = "sh scripts/mutate.sh {file}"
It runs once per critical module from the repository root and must exit 0 and print `score: <percent>`; when set, it is
used for every module. A critical module no tool covers FAILS: it is never passed in silence.

For each module the built-in tool copies src/, test/,
scripts/ and the config files to a temporary folder (node_modules linked, never the working tree, so a
running instance never sees a mutant), checks the sibling x.test.ts passes, then makes small mutants one at
a time (=== to !==, && to ||, < to <=, true to false, `if (!x)` to `if (x)`, `throw` to `void`) and runs
the tests against each. A mutant the tests fail on is killed; one they pass on survived. A timeout counts
as killed. Score = killed / mutants.

FAIL: a file named with --tests that does not exist or that Vitest does not run (its kills would silently not count);
      a critical module that no tool covers; one with no sibling test; its tests fail before any mutation; a score below
      [develop] mutation_min (default 70); --verify: no recorded result for a critical module, or the
      module changed since (sha256 differs; a later ticket's result for the module as it is now counts), or the recorded score is below the minimum.
Extra folder names to leave out of the copy go in `[develop] mutation_ignore` (a list).
With --root and --ticket the result is kept in construction/evidence/T-nnn-mutation.json (or in --out), survivors listed:
each survivor is a test to add (or an equivalent mutant to name in the review).
Exit 1 on any FAIL. Evidence for Gate G3 on Tier 3 changes.
"""
import argparse, datetime, glob, hashlib, json, os, re, shlex, shutil, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D  # shared readers

OPS = [
    ("=== to !==", re.compile(r"(?<=\s)===(?=\s)"), "!=="),
    ("!== to ===", re.compile(r"(?<=\s)!==(?=\s)"), "==="),
    ("&& to ||", re.compile(r"(?<=\s)&&(?=\s)"), "||"),
    ("|| to &&", re.compile(r"(?<=\s)\|\|(?=\s)"), "&&"),
    ("< to <=", re.compile(r"(?<=\s)<(?=\s)"), "<="),
    ("> to >=", re.compile(r"(?<=\s)>(?=\s)"), ">="),
    ("<= to <", re.compile(r"(?<=\s)<=(?=\s)"), "<"),
    (">= to >", re.compile(r"(?<=\s)>=(?=\s)"), ">"),
    ("true to false", re.compile(r"\btrue\b"), "false"),
    ("false to true", re.compile(r"\bfalse\b"), "true"),
    ("drop !", re.compile(r"(?<=if \()!(?=[\w(])"), ""),
    ("throw to void", re.compile(r"\bthrow\s+(?=new\b)"), "void "),
]
SKIP_LINE = re.compile(r"^\s*(//|\*|/\*|import\b|export\s+(type|interface)\b|type\s|interface\s)")
COPY_DIRS = ("src", "test", "scripts", "e2e")
IGNORE = []  # extra folder names left out of the temporary copy: [develop] mutation_ignore
COPY_FILES = ("package.json", "vitest.config.ts", "tsconfig.json", "tsconfig.node.json", "tsconfig.server.json", "vite.config.ts")


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def mutants(text, cap):
    out = []
    lines = text.split("\n")
    in_block = False
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("/*"):
            in_block = "*/" not in s
            continue
        if in_block:
            in_block = "*/" not in s
            continue
        if SKIP_LINE.match(line) or not s:
            continue
        code = re.sub(r"(['\"`])(?:\\.|(?!\1).)*\1", lambda m: " " * len(m.group(0)), line)  # ignore strings
        code = code.split("//")[0]
        for name, rx, rep in OPS:
            for m in rx.finditer(code):
                new = line[:m.start()] + rep + line[m.end():]
                out.append({"line": i + 1, "op": name, "before": line.strip(), "after": new.strip(), "_new": new})
    if len(out) > cap:
        step = len(out) / cap
        out = [out[int(k * step)] for k in range(cap)]
    return out


def mirror(repo, own_modules=False):
    tmp = tempfile.mkdtemp(prefix="aidlc-mutation-")
    for d in COPY_DIRS:
        if os.path.isdir(os.path.join(repo, d)):
            shutil.copytree(os.path.join(repo, d), os.path.join(tmp, d),
                            ignore=shutil.ignore_patterns(".git", "node_modules", "dist", "coverage", *IGNORE))
    for f in COPY_FILES:
        if os.path.isfile(os.path.join(repo, f)):
            shutil.copy2(os.path.join(repo, f), os.path.join(tmp, f))
    src, dst = os.path.join(os.path.abspath(repo), "node_modules"), os.path.join(tmp, "node_modules")
    if not (own_modules and clone(src, dst)):
        os.symlink(src, dst)
    return tmp


def clone(src, dst):
    """A copy-on-write copy, or False where the disk cannot make one. A test that starts a process allowed to read only its
    own folder cannot follow a link out of it."""
    how = ["cp", "-Rc"] if sys.platform == "darwin" else ["cp", "-R", "--reflink=always"]
    try:
        if subprocess.run([*how, src, dst], capture_output=True, timeout=300).returncode == 0:
            return True
    except (OSError, subprocess.SubprocessError):
        pass
    shutil.rmtree(dst, ignore_errors=True)
    return False


def run_tests(where, tests, timeout, ran=None):
    """(exit code, seconds, output). `ran`, a list, receives the test files that were really run."""
    vitest = os.path.join(where, "node_modules", ".bin", "vitest")
    # The sibling tests are the unit project's. A test named with --tests may be in any project, and `--project unit` would drop it.
    only_unit = ["--project", "unit"] if all(BUILT_IN.match(t) for t in tests) else []
    report = os.path.join(where, ".mutation-report.json")
    cmd = [vitest, "run", *only_unit, *(["--reporter=json", f"--outputFile={report}"] if ran is not None else ["--reporter", "dot"]), *tests]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=where, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
        if ran is not None:
            root = os.path.realpath(where)
            ran += [os.path.relpath(os.path.realpath(r.get("name", "")), root).replace(os.sep, "/")
                    for r in json.loads(S.read(report) or "{}").get("testResults", [])]
        return p.returncode, time.time() - t0, (p.stdout + p.stderr)[-2000:]
    except subprocess.TimeoutExpired:
        return 124, time.time() - t0, "timeout"


BUILT_IN = re.compile(r"^src/.+\.tsx?$")
NO_TOOL = ("no mutation tool covers it (the built-in one covers .ts/.tsx under src/ with Vitest): set [develop] mutation_command "
           "in aidlc/config.toml, or the approver accepts this by name (R4)")
SCORE = re.compile(r"(?im)^\s*score:\s*(\d+(?:\.\d+)?)\s*%?\s*$")


def external(command, repo, f):
    """(result or None, why not) of the project's own mutation tool on one file."""
    path = os.path.join(repo, f)
    before = sha(path)
    try:
        p = subprocess.run(command.replace("{file}", shlex.quote(f)), shell=True, cwd=repo, capture_output=True, text=True,
                           timeout=3600, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return None, "mutation_command ran for over an hour"
    if not os.path.isfile(path) or sha(path) != before:
        return None, "mutation_command left the file changed: restore it, and make the tool work on a copy"
    out = p.stdout + p.stderr
    if p.returncode != 0:
        return None, f"mutation_command exited {p.returncode}\n{out[-600:]}"
    found = SCORE.findall(out)
    if not found or float(found[-1]) > 100:
        return None, "mutation_command printed no `score: <percent>` line"
    return {"sha256": before, "tool": command, "score": float(found[-1]), "survived": []}, ""


def newer(specs_root, f, now):
    """The result another ticket recorded for this module as it is now, or None. A later ticket that changed the module again
    was measured on today's code, and that is the score that counts."""
    for path in sorted(glob.glob(os.path.join(specs_root, "*", "construction", "evidence", "*-mutation.json"))):
        try:
            r = (json.loads(S.read(path) or "{}").get("files") or {}).get(f) or {}
        except ValueError:
            continue
        if r.get("sha256") == now:
            return r
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--files", nargs="*", default=[])
    ap.add_argument("--tests", nargs="*", default=[], help="more test files to run with each module's sibling test")
    ap.add_argument("--root", default=None)
    ap.add_argument("--ticket", default=None)
    ap.add_argument("--base", default=None)
    ap.add_argument("--max", type=int, default=None, help="mutants per module")
    ap.add_argument("--min", type=float, default=None, help="minimum score, in percent")
    ap.add_argument("--verify", action="store_true", help="check the recorded result; run nothing")
    ap.add_argument("--out", default=None, help="write the result to this JSON file (Launch: the release re-check)")
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    st = D.settings(cfg)
    IGNORE.extend((cfg.get("develop", {}) or {}).get("mutation_ignore", []) or [])
    repo = os.path.abspath(a.repo or cfg.get("_repo_root", "."))
    lo = a.min if a.min is not None else float(st["mutation_min"])
    cap = a.max or int(st["mutation_max_mutants"])
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg)) if a.root else None
    if a.root and not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    ev_path = a.out or (D.evidence_path(F, a.ticket, "mutation") if F and a.ticket else None)
    files, left_out = a.files, []
    if not files and D.is_git(repo):
        base = a.base or cfg.get("project", {}).get("default_branch", "main")
        own = D.ticket_change(repo, base, F, a.ticket, cfg) if F and a.ticket else None
        if own and not own["how"]:
            print("FAIL:", D.nothing_to_review(F, a.ticket, base))
            print("Result: FAIL")
            sys.exit(1)
        found = own["files"] if own else D.changed(repo, base)
        if not found:
            print(f"Nothing changed against {base}, so nothing was measured. For work that is already merged, pass --root and --ticket")
        files, left_out = D.critical_modules(repo, found, cfg)
    command = str(st.get("mutation_command") or "")
    fails = []
    if left_out:
        print(f"Not mutated (Tier {st['critical_tier']}, but not program source, or a migration or infrastructure step): {', '.join(left_out)}")
    if not files:
        print("No critical module in the change: the mutation gate does not apply.")
        print("Result: PASS")
        return
    if a.verify:
        ev = json.loads(S.read(ev_path) or "{}") if ev_path else {}
        for f in files:
            r = ev.get("files", {}).get(f)
            if not a.out and (not r or r.get("sha256") != sha(os.path.join(repo, f))):
                r = newer(aidlc_config.specs_root(cfg), f, sha(os.path.join(repo, f))) or r
            if not r and not command and not BUILT_IN.match(f):
                fails.append(f"{f}: {NO_TOOL}")
            elif not r:
                fails.append(f"{f}: no recorded mutation result; run `mutation_check.py --root {a.root} --ticket {a.ticket} --base <base>`")
            elif r.get("sha256") != sha(os.path.join(repo, f)):
                fails.append(f"{f}: changed since the mutation run on {ev.get('at', '?')}; run it again")
            elif r.get("score", 0) < lo:
                fails.append(f"{f}: score {r['score']}% is below {lo:g}%")
            else:
                print(f"{f}: " + (f"{r['killed']}/{r['total']} killed, " if r.get("total") else "") + f"{r['score']}% (recorded {ev.get('at', '?')})")
        for x in fails:
            print("FAIL:", x)
        print("Result:", "FAIL" if fails else "PASS")
        sys.exit(1 if fails else 0)
    result = {"at": datetime.datetime.now().isoformat(timespec="seconds"), "min": lo, "files": {}}
    built_in = []
    for f in files:
        if command:
            r, why = external(command, repo, f)
            if not r:
                fails.append(f"{f}: {why}")
                continue
            result["files"][f] = r
            print(f"{f}: {r['score']}% (min {lo:g}%)")
            if r["score"] < lo:
                fails.append(f"{f}: score {r['score']}% is below {lo:g}%: add tests that fail on the survivors")
        elif BUILT_IN.match(f):
            built_in.append(f)
        else:
            fails.append(f"{f}: {NO_TOOL}")
    if built_in and not os.path.exists(os.path.join(repo, "node_modules", ".bin", "vitest")):
        fails += [f"{f}: Vitest is not installed in node_modules: install the dependencies, or set [develop] mutation_command" for f in built_in]
        built_in = []
    if command and a.tests:
        fails.append("--tests only works with the built-in tool: name the tests in [develop] mutation_command instead")
    top = os.path.realpath(repo)
    a.tests = [os.path.relpath(os.path.realpath(os.path.join(top, t)), top).replace(os.sep, "/") for t in a.tests]
    absent = [t for t in a.tests if not os.path.isfile(os.path.join(repo, t))]
    if absent:
        fails += [f"--tests {t} does not exist" for t in absent]
        built_in = []
    tmp = mirror(repo, own_modules=bool(a.tests)) if built_in else None
    try:
        for f in built_in:
            sib = re.sub(r"\.(tsx?)$", r".test.\1", f)
            if not os.path.isfile(os.path.join(repo, sib)):
                fails.append(f"{f}: no sibling test {sib} to mutate against")
                continue
            tests = [sib] + a.tests
            ran = []
            code, took, out = run_tests(tmp, tests, 300, ran)
            if code == 0 and set(tests) - set(ran):
                fails += [f"{f}: {t} was not run: no Vitest project includes it, so the score would not count it" for t in sorted(set(tests) - set(ran))]
                continue
            if code != 0:
                fails.append(f"{f}: its tests fail before any mutation; fix them first\n{out[-600:]}")
                continue
            timeout = max(30, int(took * 4))
            target = os.path.join(tmp, f)
            original = S.read(target)
            ms = mutants(original, cap)
            killed, survived = 0, []
            for m in ms:
                lines = original.split("\n")
                lines[m["line"] - 1] = m["_new"]
                with open(target, "w", encoding="utf-8") as fh:
                    fh.write("\n".join(lines))
                rc, _, _ = run_tests(tmp, tests, timeout)
                if rc != 0:
                    killed += 1
                else:
                    survived.append({k: v for k, v in m.items() if not k.startswith("_")})
            with open(target, "w", encoding="utf-8") as fh:
                fh.write(original)
            score = round(100.0 * killed / len(ms), 1) if ms else 100.0
            result["files"][f] = {"sha256": sha(os.path.join(repo, f)), "tests": tests, "total": len(ms),
                                  "killed": killed, "score": score, "survived": survived}
            print(f"{f}: {killed}/{len(ms)} mutants killed, {score}% (min {lo:g}%)")
            for s in survived[:15]:
                print(f"  survived line {s['line']} ({s['op']}): {s['after'][:100]}")
            if score < lo:
                fails.append(f"{f}: score {score}% is below {lo:g}%: add tests that fail on the survivors")
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    if ev_path and result["files"]:
        os.makedirs(os.path.dirname(ev_path), exist_ok=True)
        with open(ev_path, "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=2)
        print(f"Recorded in {os.path.relpath(ev_path)}")
    for x in fails:
        print("FAIL:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
