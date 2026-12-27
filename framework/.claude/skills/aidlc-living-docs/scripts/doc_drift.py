#!/usr/bin/env python3
"""Find where the docs no longer describe the product: README, docs/ and the runbook against the code.

Usage: doc_drift.py [--base main]

Everything product-specific is configured in the optional `[docs]` table of aidlc/config.toml; a check
whose key is missing prints "skipped: not configured" and never passes silently:
  usage_file = "src/cli.js"            file whose text lists the command-line options (--flag at line start)
  usage_pattern = "(?s)USAGE = `(.*?)`"  optional regex, one group, to cut the options text out of usage_file
  route_files = ["src/routes.js"]      files whose quoted "/path" literals are the product's routes
  route_prefix = "/api/"               only doc paths starting with this are checked against route_files
  env_prefix = "MYAPP_"                env var names with this prefix in the docs must be read somewhere
  env_search = ["src", "test"]         where to look for them (default: src test scripts .claude/skills)
  guard_files = ["src/auth.js"]        with --base: a change here with no README change is a FAIL
  view_glob = "src/ui/*View.tsx"       with --base: a new file matching this with no README change is a FAIL
  ui_dir = "src/ui"                    with --base: other changes here with no README change are a WARN
  package_manager = "pnpm"             how docs call package.json scripts (default: from the lockfile)

Checks, read-only:
  every option in usage_file                        appears in README.md (the user-facing contract)
  every `--flag` README.md names                    is in usage_file, package.json, init.sh or scripts/
  every `<pm> <script>` in README, docs/, runbook   is a script in package.json
  every <route_prefix> path in README, docs/        matches a route literal in route_files
  every <env_prefix>* name in README, docs/         is read by the env_search paths
With --base, the user-visible changes since base: options added or removed, new views, new routes and
guard changes, with no change to README.md, are FAIL (the README is the contract).
Generated knowledge-hub pages are checked by kb_build.py, not here; files installed by the aidlc-framework
package (listed in aidlc/.framework-manifest.json) are /aidlc-adopt's, not here. Exit 1 on any FAIL.
"""
import argparse, fnmatch, glob, json, os, re, subprocess, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D  # shared readers

PLACEHOLDER = re.compile(r"<|NNN|\bx\b|\.\.\.|\{|\*")
OPT = re.compile(r"(?m)^\s+(--[a-z][\w-]*)")
LITERAL = re.compile(r"[\"'`](/[A-Za-z0-9/:_{}.-]*)[\"'`]")
PM_RUN = {"pnpm": r"pnpm (?:run )?", "npm": r"npm (?:run(?:-script)? )", "yarn": r"yarn (?:run )?"}
SKIP_SUBCMDS = ("install", "exec", "dlx", "add", "audit", "i", "ci", "test", "start", "publish", "init", "create")


def listing(v):
    return [v] if isinstance(v, str) else [x for x in (v or []) if isinstance(x, str)]


def usage_flags(repo, dc):
    uf = dc.get("usage_file")
    if not uf:
        return None
    text = S.read(os.path.join(repo, uf))
    if dc.get("usage_pattern"):
        m = re.search(dc["usage_pattern"], text)
        text = m.group(1) if m and m.groups() else (m.group(0) if m else "")
    return sorted(set(OPT.findall(text)))


def route_table(repo, dc):
    files = listing(dc.get("route_files"))
    if not files:
        return None
    out = set()
    for f in files:
        out |= set(LITERAL.findall(S.read(os.path.join(repo, f))))
    return out


def route_regex(t):
    return re.compile("^" + re.sub(r"(:\w+|\{\w+\})", "[^/]+", re.escape(t).replace("\\:", ":").replace("\\{", "{").replace("\\}", "}")) + "$")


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


def detect_pm(repo, dc):
    if dc.get("package_manager"):
        return dc["package_manager"]
    for lock, pm in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("package-lock.json", "npm")):
        if os.path.isfile(os.path.join(repo, lock)):
            return pm
    return None


def in_code(repo, flag):
    """Does a file that is neither documentation nor the framework's own hold this option? The usage file names the options of
    one program; a parser in any other language or folder says the same."""
    word = r"(^|[^[:alnum:]_-])" + re.escape(flag).replace("\\-", "-") + r"($|[^[:alnum:]_-])"
    return subprocess.run(["git", "-C", repo, "grep", "--untracked", "-q", "-I", "-E", "-e", word, "--", ".", ":!*.md", ":!*.mdx", ":!.claude", ":!aidlc", ":!docs"],
                          capture_output=True).returncode == 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base")
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = a.repo or cfg.get("_repo_root", ".")
    dc = cfg.get("docs", {}) if isinstance(cfg.get("docs"), dict) else {}
    fails, warns = [], []
    readme = S.read(os.path.join(repo, "README.md"))
    if not readme:
        print("skipped: no README.md in the repository")
    flags = usage_flags(repo, dc)
    if flags is None:
        print("skipped: options in the usage file (not configured: set docs.usage_file in aidlc/config.toml)")
    for f in flags or []:
        if f not in readme:
            fails.append(f"README.md never mentions `{f}`, an option in {dc['usage_file']}")
    known = set(flags or [])
    for p in ("package.json", "init.sh"):
        known |= set(re.findall(r"--[a-z][\w-]*", S.read(os.path.join(repo, p))))
    for p in glob.glob(os.path.join(repo, "scripts", "**", "*.*"), recursive=True):
        known |= set(re.findall(r"--[a-z][\w-]*", S.read(p)))
    for i, ln in enumerate(readme.splitlines(), 1):
        if re.search(r"\b(docker|git|helm|terraform|aws|az)\b", ln):
            continue  # another tool's options
        for f in re.findall(r"`(--[a-z][\w-]*)", ln):
            if f not in known and not in_code(repo, f):
                fails.append(f"README.md:{i} names `{f}`, which no option or script accepts")
    pkg = os.path.join(repo, "package.json")
    scripts = set(json.load(open(pkg, encoding="utf-8")).get("scripts", {})) if os.path.isfile(pkg) else None
    rb = os.path.join(repo, "runbook", "package.json")
    rb_scripts = set(json.load(open(rb, encoding="utf-8")).get("scripts", {})) if os.path.isfile(rb) else set()
    pm = detect_pm(repo, dc)
    if scripts is None or pm not in PM_RUN:
        print("skipped: package.json script check (no package.json, or package manager not detected: set docs.package_manager)")
    table = route_table(repo, dc)
    if table is None:
        print("skipped: route check (not configured: set docs.route_files in aidlc/config.toml)")
    prefix = dc.get("route_prefix", "/api/")
    env_prefix = dc.get("env_prefix")
    if not env_prefix:
        print("skipped: environment variable check (not configured: set docs.env_prefix in aidlc/config.toml)")
    env_search = listing(dc.get("env_search")) or ["src", "test", "scripts", ".claude/skills"]
    checked = 0
    for p in docs(repo):
        rel = os.path.relpath(p, repo)
        fenced = False
        for i, ln in enumerate(S.read(p).splitlines(), 1):
            if ln.strip().startswith("```"):
                fenced = not fenced
                continue
            spans = [ln] if fenced else re.findall(r"`([^`]+)`", ln)  # commands live in code, not prose
            if scripts is not None and pm in PM_RUN:
                for s in [m for c in spans for m in re.findall(r"\b" + PM_RUN[pm] + r"([a-z][\w:-]*)", c)]:
                    checked += 1
                    own = (rb_scripts | scripts) if rel.startswith("runbook" + os.sep) else scripts
                    if s not in own and s not in SKIP_SUBCMDS:
                        fails.append(f"{rel}:{i}: `{pm} {s}` is not a script in package.json")
            if table is not None:
                for path in re.findall(r"(" + re.escape(prefix) + r"[A-Za-z0-9:_{}<>*-][A-Za-z0-9/:_{}.<>*-]*)", ln):
                    path = path.rstrip(".")
                    if PLACEHOLDER.search(path) and ":" not in path:
                        continue
                    checked += 1
                    if not any(t == path or route_regex(t).match(path) for t in table):
                        fails.append(f"{rel}:{i}: {path} matches no route in {', '.join(listing(dc.get('route_files')))}")
            if env_prefix:
                for k in re.findall(r"\b" + re.escape(env_prefix) + r"[A-Z0-9_*]+", ln):
                    checked += 1
                    paths = [x for x in env_search if os.path.exists(os.path.join(repo, x))]
                    if not paths or subprocess.run(["git", "-C", repo, "grep", "--untracked", "-q", "-E", "-e", k.replace("*", "[A-Z0-9_]*"),
                                                    "--"] + paths, capture_output=True).returncode != 0:
                        fails.append(f"{rel}:{i}: {k} is not read in {', '.join(env_search)}")
    if a.base:
        names = list(D.changed(repo, a.base))
        readme_changed = "README.md" in names
        visible = []
        if flags is not None:
            old = subprocess.run(["git", "-C", repo, "show", f"{a.base}:{dc['usage_file']}"], capture_output=True, text=True).stdout
            if dc.get("usage_pattern"):
                m = re.search(dc["usage_pattern"], old)
                old = (m.group(1) if m and m.groups() else (m.group(0) if m else ""))
            old_flags = sorted(set(OPT.findall(old)))
            if set(old_flags) != set(flags):
                visible.append(f"options changed ({', '.join(sorted(set(flags) ^ set(old_flags)))})")
        added = D.git(repo, "diff", "--name-only", "--diff-filter=A", a.base).split("\n")
        if dc.get("view_glob"):
            visible += [f"new view {n}" for n in added if fnmatch.fnmatch(n, dc["view_glob"])]
        else:
            print("skipped: new-view check (not configured: set docs.view_glob)")
        if table is not None:
            old_t = set()
            for f in listing(dc.get("route_files")):
                old_t |= set(LITERAL.findall(subprocess.run(["git", "-C", repo, "show", f"{a.base}:{f}"], capture_output=True, text=True).stdout))
            visible += [f"new route {t}" for t in sorted(table - old_t)]
        guards = listing(dc.get("guard_files"))
        if not guards:
            print("skipped: guard-change check (not configured: set docs.guard_files)")
        visible += [f"guard changed {g}" for g in guards if g in names]
        if visible and not readme_changed:
            for v in visible:
                fails.append(f"since {a.base}: {v}, and README.md did not change")
        ui = dc.get("ui_dir")
        if ui and not readme_changed and any(n.startswith(ui.rstrip("/") + "/") for n in names):
            warns.append(f"{ui} changed since {a.base} and README.md did not: check whether a user would notice")
    print(f"{len(docs(repo))} doc file(s), {len(flags or [])} usage option(s), {checked} reference(s) checked"
          + (f", user-visible changes since {a.base} checked" if a.base else ""))
    for x in dict.fromkeys(fails):
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
