#!/usr/bin/env python3
"""Keep the instruction files alive: every name they cite exists, the copies agree, and the review is on time.

Usage: instruction_check.py [--files .claude/CLAUDE.md aidlc/active-memory/project.md] [--strict]

Instruction files (default): .claude/CLAUDE.md, .claude/rules/*.md, aidlc/active-memory/{team,project}.md and phases/*.md.
For each backticked name and each line of a fenced command block it checks:
  a path (has a / or a file extension)          exists, or is a glob that matches a tracked file
  `<pm> <script>` (pnpm, npm run, yarn)           is a script in package.json
  `--flag`                                        appears in package.json, init.sh, scripts/, a skill script, a
                                                  [commands] entry of aidlc/config.toml or [instructions] flag_files
  <env_prefix>* name                              appears in the [instructions] source_roots (a `*` is a wildcard)
  camelCase symbol, UPPER_SNAKE error code        appears in the [instructions] source_roots (default: src)
  /command                                        is a file in .claude/commands/ or a skill
  a scoped package (`@scope/name`)                is a dependency in package.json
Project specifics live in the optional `[instructions]` table of aidlc/config.toml: source_roots (list),
flag_files (list), env_prefix (string, e.g. "MYAPP_"; env check skipped when unset). A check that has no
input prints "skipped: <why>" (for example no package.json).
Names with a placeholder (<...>, NNN, x.ts) are skipped.
It also compares the `## Forbidden` and `## Mandated` bullets of CLAUDE.md and project.md (they are copies),
reads docs/aidlc/instruction-reviews.md for the last review, and dates each `(learned YYYY-MM-DD)` correction.
FAIL: a cited name that does not exist (a stale rule misleads every agent that reads it); Forbidden or Mandated
      bullets that differ between the two copies.
WARN: no review recorded, or the last one older than [curate] instruction_review_days (FAIL with --strict);
      a correction older than [curate] correction_review_days (still needed? still true?).
Read-only. Exit 1 on any FAIL.
"""
import argparse, datetime, glob, json, os, re, subprocess, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D, aidlc_curate as C  # shared readers

REVIEWS = "docs/aidlc/instruction-reviews.md"
SKIP = {"main", "unit", "int", "check", "any", "prod", "prd", "confirm", "accepted", "Validated", "generated/", "[people]"}
PM_CMD = re.compile(r"^(?:pnpm|yarn|npm run)\s+([\w:.-]+)")
PLACEHOLDER = re.compile(r"<[^>]*>|\bNNN\b|\bx\.(test\.)?ts\b|T-003|US-004")


def grep_tree(repo, needle, roots, regex=False):
    if not D.is_git(repo):  # a plain folder: walk it
        rx = re.compile(needle if regex else re.escape(needle))
        for root in roots:
            base = os.path.join(repo, root)
            paths = [base] if os.path.isfile(base) else [os.path.join(d, f) for d, _, fs in os.walk(base) for f in fs]
            for p in paths:
                try:
                    if rx.search(open(p, encoding="utf-8", errors="replace").read()):
                        return True
                except OSError:
                    pass
        return False
    args = ["git", "-C", repo, "grep", "--untracked", "-q", "-E" if regex else "-F", "-e", needle, "--"] + roots
    return subprocess.run(args, capture_output=True).returncode == 0


class Repo:
    def __init__(self, repo, ic=None, commands=None):
        self.repo = repo
        self.command_flags = {w.split("=")[0] for c in (commands or {}).values() if isinstance(c, str) for w in c.split() if w.startswith("--")}
        ic = ic or {}
        self.roots = [x for x in (ic.get("source_roots") or ["src"]) if isinstance(x, str)]
        self.flag_files = [x for x in (ic.get("flag_files") or []) if isinstance(x, str)]
        self.env_prefix = ic.get("env_prefix")
        if D.is_git(repo):
            self.files = [f for f in D.git(repo, "ls-files").split("\n") if f]
            self.files += [f for f in D.git(repo, "ls-files", "--others", "--exclude-standard").split("\n") if f]
        else:
            self.files = [os.path.relpath(os.path.join(d, f), repo) for d, _, fs in os.walk(repo) for f in fs]
        pj = os.path.join(repo, "package.json")
        self.has_pkg = os.path.isfile(pj)
        pkg = json.load(open(pj, encoding="utf-8")) if self.has_pkg else {}
        self.scripts = set(pkg.get("scripts", {}))
        self.deps = set(pkg.get("dependencies", {})) | set(pkg.get("devDependencies", {}))
        self.commands = {os.path.basename(p)[:-3] for p in glob.glob(os.path.join(repo, ".claude", "commands", "*.md"))}
        self.skills = {os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(repo, ".claude", "skills", "*", "SKILL.md"))}
        self.agents = {os.path.basename(p)[:-3] for p in glob.glob(os.path.join(repo, ".claude", "agents", "*.md"))}

    def path_exists(self, p):
        p = p.rstrip("/")
        p = p[2:] if p.startswith("./") else p
        if any(ch in p for ch in "*?"):
            return any(C.glob_match(f, p) or C.glob_match(f, p + "/**") for f in self.files)
        if os.path.exists(os.path.join(self.repo, p)):
            return True
        return any(f == p or f.endswith("/" + p) or ("/" + p + "/") in ("/" + f) for f in self.files)

    def flag_exists(self, flag):
        if flag in self.command_flags:  # a flag of the project's own configured command (pytest --cov)
            return True
        roots = self.flag_files + ["package.json", "init.sh", "scripts", ".claude/skills"]
        return grep_tree(self.repo, flag, [r for r in roots if os.path.exists(os.path.join(self.repo, r))])


def names(text, env_prefix=None):
    """(kind, name, line) for every checkable name in the text."""
    out = []
    fenced = False
    for i, ln in enumerate(text.splitlines(), 1):
        if ln.strip().startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            cmd = ln.split("#")[0].strip()
            if cmd:
                out += [(k, n, i) for k, n in classify(cmd, env_prefix)]
            continue
        for tok in re.findall(r"`([^`]+)`", ln):
            out += [(k, n, i) for k, n in classify(tok, env_prefix)]
    return out


def classify(tok, env_prefix=None):
    tok = tok.strip()
    if not tok or tok in SKIP or PLACEHOLDER.search(tok):
        return []
    out = []
    m = PM_CMD.match(tok)
    if m and m.group(1) not in ("install", "exec", "dlx", "run", "ci", "add", "test", "start"):
        out.append(("script", m.group(1)))
    m = re.match(r"^/([a-z][\w-]+)", tok)
    if m and "/" not in tok[1:].split()[0]:
        out.append(("command", m.group(1)))
        return out
    for f in re.findall(r"(?<![\w-])(--[a-z][\w-]*)", tok):
        out.append(("flag", f))
    for k in (re.findall(r"\b" + re.escape(env_prefix) + r"[A-Z0-9_*]+", tok) if env_prefix else []):
        out.append(("env", k))
    words = tok.split()
    first = words[0]
    if first in ("python3", "sh", "bash", "node") and len(words) > 1:
        first = words[1]
    if first.startswith("./") or ("/" in first and not first.startswith("@") and not first.startswith("http")
                                  and not re.match(r"^\d", first)) or re.match(r"^[\w.-]+\.(md|ts|tsx|json|toml|yaml|yml|css|py|mjs|sh)$", first):
        if not first.startswith("feat/") and not first.startswith("fix/") and ":" not in first:
            out.append(("path", first))
    elif len(words) == 1:
        if re.fullmatch(r"@[\w-]+/[\w.-]+|[a-z][\w.-]*", tok) and not re.fullmatch(r"[a-z]+[A-Z]\w*", tok):
            out.append(("package?", tok))
        elif re.fullmatch(r"[a-z]+[A-Z]\w*", tok):
            out.append(("symbol", tok))
        elif re.fullmatch(r"[A-Z][A-Z0-9]*_[A-Z0-9_]+", tok) and not (env_prefix and tok.startswith(env_prefix)):
            out.append(("code", tok))
    return out


def bullets(text, section):
    body = D.h2(text, section) or ""
    return [re.sub(r"\s+", " ", b).strip() for b in re.findall(r"(?ms)^- (.+?)(?=^- |\Z)", body)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--files", nargs="*")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = a.repo or cfg.get("_repo_root", ".")
    st = C.settings(cfg)
    ic = cfg.get("instructions", {}) if isinstance(cfg.get("instructions"), dict) else {}
    R = Repo(repo, ic, cfg.get("commands"))
    if not R.has_pkg:
        print("skipped: script and package checks (no package.json)")
    if not R.env_prefix:
        print("skipped: environment variable check (not configured: set instructions.env_prefix in aidlc/config.toml)")
    files = a.files or [f for f in [".claude/CLAUDE.md"] +
                        sorted(os.path.relpath(p, repo) for p in glob.glob(os.path.join(repo, ".claude", "rules", "*.md"))) +
                        ["aidlc/active-memory/team.md", "aidlc/active-memory/project.md"] +
                        sorted(os.path.relpath(p, repo) for p in glob.glob(os.path.join(repo, "aidlc", "active-memory", "phases", "*.md")))
                        if os.path.isfile(os.path.join(repo, f))]
    fails, warns, checked = [], [], 0
    for f in files:
        text = S.read(os.path.join(repo, f))
        for kind, n, line in names(text, R.env_prefix):
            checked += 1
            ok = True
            if kind == "script":
                if not R.has_pkg:
                    checked -= 1
                    continue
                ok = n in R.scripts
            elif kind == "command":
                ok = n in R.commands or n in R.skills
            elif kind == "flag":
                ok = R.flag_exists(n)
            elif kind == "env":
                ok = grep_tree(repo, n.replace("*", "[A-Z0-9_]*"), R.roots, regex=True)
            elif kind == "path":
                ok = R.path_exists(n)
            elif kind in ("symbol", "code"):
                ok = grep_tree(repo, n, [x for x in R.roots if os.path.exists(os.path.join(repo, x))] or ["."])
            elif kind == "package?":
                ok = not R.has_pkg or not n.startswith("@") or n in R.deps  # only a scoped name is surely a package
            if not ok and kind == "path" and "/" not in n.rstrip("/"):
                warns.append(f"{f}:{line}: file `{n}` is not in the repo yet (a generic name?)")
            elif not ok:
                fails.append(f"{f}:{line}: {kind.rstrip('?')} `{n}` does not exist")
    # the two copies of the safety contract
    a_text, b_text = S.read(os.path.join(repo, ".claude/CLAUDE.md")), S.read(os.path.join(repo, "aidlc/active-memory/project.md"))
    if not (a_text and b_text):
        print("skipped: Forbidden/Mandated copy comparison (.claude/CLAUDE.md or aidlc/active-memory/project.md missing)")
    if a_text and b_text:
        for sec in ("Forbidden", "Mandated"):
            x, y = bullets(a_text, sec), bullets(b_text, sec)
            for b in x:
                if b not in y:
                    fails.append(f"## {sec}: in .claude/CLAUDE.md but not in project.md: {b[:90]}")
            for b in y:
                if b not in x:
                    fails.append(f"## {sec}: in project.md but not in .claude/CLAUDE.md: {b[:90]}")
    # cadence
    today = datetime.date.today()
    dates = re.findall(r"(?m)^\|\s*(\d{4}-\d{2}-\d{2})\s*\|", S.read(os.path.join(repo, REVIEWS)))
    last = max(dates, default=None)
    due = st["instruction_review_days"]
    if not last:
        (fails if a.strict else warns).append(f"no instruction review recorded in {REVIEWS}")
    elif (today - datetime.date.fromisoformat(last)).days > due:
        (fails if a.strict else warns).append(f"last instruction review {last} is more than {due} days ago")
    for f in files:
        for m in re.finditer(r"(?m)^- (.{0,80}).*\(learned (\d{4}-\d{2}-\d{2})\)", S.read(os.path.join(repo, f))):
            age = (today - datetime.date.fromisoformat(m.group(2))).days
            if age > st["correction_review_days"]:
                warns.append(f"{f}: correction from {m.group(2)} ({age} days): still needed and true? {m.group(1)}")
    print(f"{len(files)} instruction file(s), {checked} name(s) checked; last review: {last or 'never'}")
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
