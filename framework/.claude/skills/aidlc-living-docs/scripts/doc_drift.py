#!/usr/bin/env python3
"""Find where the docs no longer describe the product: README, docs/ and the runbook against the code.

Usage: doc_drift.py [--base main]

Checks, read-only:
  every option in src/server/main.ts USAGE           appears in README.md (the user-facing contract)
  every `--flag` README.md names                     is in USAGE, package.json, init.sh or scripts/
  every `pnpm <script>` in README, docs/, runbook    is a script in package.json
  every /api/... path in README, docs/, runbook      matches a route in src/server/http/routes.ts
  every KESTREL_* name in README, docs/, runbook     is read by src/, test/, compose.yaml, Dockerfile or a skill
With --base, the user-visible changes since base:
  an option added to or removed from USAGE, a new view (src/web/*View.tsx), a new route,
  a change to a guard (src/server/kube/actions.ts, contexts.ts, gcp/changes.ts)
  with no change to README.md                         FAIL (CLAUDE.md: ALWAYS update README.md)
  other src/web/ changes with no README change        WARN (check whether a user would notice)
Generated knowledge-hub pages are checked by kb_build.py, not here; files installed by the aidlc-framework
package (listed in aidlc/.framework-manifest.json) are /aidlc-adopt's, not here. Exit 1 on any FAIL.
"""
import argparse, glob, json, os, re, subprocess, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D, aidlc_curate as C  # shared readers

GUARDS = ("src/server/kube/actions.ts", "src/server/kube/contexts.ts", "src/server/gcp/changes.ts")
PLACEHOLDER = re.compile(r"<|NNN|\bx\b|\.\.\.|\{|\*")


def usage_flags(repo):
    m = re.search(r"(?s)const USAGE = `(.*?)`;", S.read(os.path.join(repo, "src", "server", "main.ts")))
    return sorted(set(re.findall(r"(?m)^\s+(--[a-z][\w-]*)", m.group(1)))) if m else []


def docs(repo):
    out = [os.path.join(repo, "README.md")]
    out += glob.glob(os.path.join(repo, "docs", "**", "*.md"), recursive=True)
    out += glob.glob(os.path.join(repo, "runbook", "src", "content", "**", "*.md*"), recursive=True)
    # Files the aidlc-framework installer put here describe the framework, not this product: retargeting them is
    # /aidlc-adopt's job (adopt_scan.py), so they are left out once a manifest says they came from the package.
    try:
        managed = set(json.load(open(os.path.join(repo, "aidlc", ".framework-manifest.json"), encoding="utf-8"))["files"])
    except (OSError, ValueError, KeyError):
        managed = set()
    return [p for p in out if os.path.isfile(p) and os.path.relpath(p, repo).replace(os.sep, "/") not in managed]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base")
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = a.repo or cfg.get("_repo_root", ".")
    fails, warns = [], []
    readme = S.read(os.path.join(repo, "README.md"))
    flags = usage_flags(repo)
    for f in flags:
        if f not in readme:
            fails.append(f"README.md never mentions `{f}`, an option in USAGE (src/server/main.ts)")
    known = set(flags)
    for p in ("package.json", "init.sh"):
        known |= set(re.findall(r"--[a-z][\w-]*", S.read(os.path.join(repo, p))))
    for p in glob.glob(os.path.join(repo, "scripts", "**", "*.*"), recursive=True):
        known |= set(re.findall(r"--[a-z][\w-]*", S.read(p)))
    for i, ln in enumerate(readme.splitlines(), 1):
        if re.search(r"\b(gcloud|kubectl|docker|git|helm)\b", ln):
            continue  # another tool's options
        for f in re.findall(r"`(--[a-z][\w-]*)", ln):
            if f not in known:
                fails.append(f"README.md:{i} names `{f}`, which no option or script accepts")
    scripts = set(json.load(open(os.path.join(repo, "package.json"), encoding="utf-8")).get("scripts", {}))
    rb = os.path.join(repo, "runbook", "package.json")
    rb_scripts = set(json.load(open(rb, encoding="utf-8")).get("scripts", {})) if os.path.isfile(rb) else set()
    table = C.routes(repo)
    checked = 0
    for p in docs(repo):
        rel = os.path.relpath(p, repo)
        fenced = False
        for i, ln in enumerate(S.read(p).splitlines(), 1):
            if ln.strip().startswith("```"):
                fenced = not fenced
                continue
            spans = [ln] if fenced else re.findall(r"`([^`]+)`", ln)  # commands live in code, not prose
            for s in [m for c in spans for m in re.findall(r"\bpnpm (?:run )?([a-z][\w:-]*)", c)]:
                checked += 1
                own = (rb_scripts | scripts) if rel.startswith("runbook" + os.sep) else scripts
                if s not in own and s not in ("install", "exec", "dlx", "add", "audit"):
                    fails.append(f"{rel}:{i}: `pnpm {s}` is not a script in package.json")
            for path in re.findall(r"(/api/[A-Za-z0-9:_{}<>*-][A-Za-z0-9/:_{}.<>*-]*)", ln):
                path = path.rstrip(".")
                if PLACEHOLDER.search(path) and ":" not in path:
                    continue
                checked += 1
                if not any(t == path or rx.match(path) for _, t, rx, _ in table):
                    fails.append(f"{rel}:{i}: {path} matches no route in routes.ts")
            for k in re.findall(r"\bKESTREL_[A-Z0-9_*]+", ln):
                checked += 1
                if not subprocess.run(["git", "-C", repo, "grep", "--untracked", "-q", "-E", "-e", k.replace("*", "[A-Z0-9_]*"),
                                       "--", "src", "test", "vitest.config.ts", "compose.yaml", "Dockerfile", "scripts",
                                       ".claude/skills"], capture_output=True).returncode == 0:
                    fails.append(f"{rel}:{i}: {k} is not read by Kestrel, its tests, its container files or a skill")
    if a.base:
        names = list(D.changed(repo, a.base))
        readme_changed = "README.md" in names
        old_main = subprocess.run(["git", "-C", repo, "show", f"{a.base}:src/server/main.ts"], capture_output=True, text=True).stdout
        m = re.search(r"(?s)const USAGE = `(.*?)`;", old_main)
        old_flags = sorted(set(re.findall(r"(?m)^\s+(--[a-z][\w-]*)", m.group(1)))) if m else flags
        visible = []
        if set(old_flags) != set(flags):
            visible.append(f"options changed ({', '.join(sorted(set(flags) ^ set(old_flags)))})")
        added = D.git(repo, "diff", "--name-only", "--diff-filter=A", a.base).split("\n")
        visible += [f"new view {n}" for n in added if re.fullmatch(r"src/web/\w+View\.tsx", n)]
        old_routes = set(re.findall(C.ROUTE.pattern, subprocess.run(
            ["git", "-C", repo, "show", f"{a.base}:src/server/http/routes.ts"], capture_output=True, text=True).stdout))
        new_routes = set(re.findall(C.ROUTE.pattern, S.read(os.path.join(repo, "src", "server", "http", "routes.ts"))))
        visible += [f"new route {m} {p}" for m, p in sorted(new_routes - old_routes)]
        visible += [f"guard changed {g}" for g in GUARDS if g in names]
        if visible and not readme_changed:
            for v in visible:
                fails.append(f"since {a.base}: {v}, and README.md did not change")
        elif not readme_changed and any(n.startswith("src/web/") for n in names):
            warns.append(f"src/web/ changed since {a.base} and README.md did not: check whether a user would notice")
    print(f"{len(docs(repo))} doc file(s), {len(flags)} USAGE option(s), {checked} reference(s) checked"
          + (f", user-visible changes since {a.base} checked" if a.base else ""))
    for x in dict.fromkeys(fails):
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
