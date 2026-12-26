#!/usr/bin/env python3
"""Shared readers for the Phase 3 (Develop) checkers: risk tiers, the change since a base, tickets and plans.

Not a command. Imported by ticket_check.py, plan_check.py, test_first.py, batch_check.py, tier_check.py
and mutation_check.py. Standard library only.

Settings come from `[develop]` in aidlc/config.toml; every key has a default here:
  max_code_lines = 400        changed lines of non-test code in one change (the size cap)
  max_diff_lines = 800        changed lines in all, tests included
  mutation_min = 70           % of mutants the tests must kill in a critical module
  mutation_max_mutants = 40   per module
  critical_tier = 3           a changed source file at this tier or above is a critical module
  mutation_command = ""       a mutation tool for the stacks the built-in one does not cover (mutation_check.py)
  fast_max_code_lines = 200   the fast lane's own size cap (change_check.py, batch_check.py)
  fast_max_files = 10         files on one fast-lane page
  [develop.levels]            test level -> globs where a test of that level lives
"""
import datetime, fnmatch, json, os, re, subprocess
try:
    import tomllib
except ModuleNotFoundError:  # aidlc_config says so first
    tomllib = None

import aidlc_specs as S

DEFAULTS = {
    "max_code_lines": 400,
    "max_diff_lines": 800,
    "mutation_min": 70,
    "mutation_max_mutants": 40,
    "critical_tier": 3,
    "fast_max_code_lines": 200,
    "fast_max_files": 10,
    "levels": {
        "unit": ["src/*.test.ts", "src/*.test.tsx", "scripts/*.test.ts", "src/*.test.js", "src/*.test.jsx", "src/*.spec.ts", "src/*.spec.js",
                 "test_*.py", "*/test_*.py", "*_test.py", "*_test.go", "src/test/*", "tests/*.rs", "src/*.rs"],
        "int": ["test/*.int.test.ts", "tests/integration/*", "tests/int/*", "test/integration/*", "*_integration_test.go"],
        "contract": ["src/server/http/*.test.ts", "test/server.int.test.ts", "test/*.contract.test.ts", "tests/contract/*", "test/contract/*"],
        "e2e": ["e2e/features/*.feature", "e2e/*", "tests/e2e/*", "test/e2e/*"],
    },
}
LEVELS = ("unit", "int", "contract", "e2e")
# Changed files that are records or generated, not code under review. They do not count against the cap.
NOT_CODE = ("aidlc/*", "pnpm-lock.yaml", "*/pnpm-lock.yaml", "package-lock.json", "*.snap", "runbook/src/generated/*",
            "aidlc/knowledge/generated/*", "*.pyc")
IS_TEST = re.compile(r"(\.(test|spec)\.[cm]?[jt]sx?$|^e2e/|(^|/)(tests?|__tests__)/|_test\.(py|go)$|(^|/)test_[^/]*\.py$|"
                     r"(^|/)conftest\.py$|Tests?\.(java|kt|cs)$)")
# Program source a mutation tool can work on, in any stack. Everything else at Tier 3 is reviewed, not mutated.
SOURCE = re.compile(r"(?<!\.d)\.([cm]?[jt]sx?|py|go|rs|java|kt|kts|scala|rb|cs|php|swift|c|cc|cpp|h|hpp)$")
# Data and infrastructure steps: proven by the migration and rollback checks, not by mutating them.
NOT_MUTATED = ("migrations/*", "*/migrations/*", "db/migrate/*", "*/db/migrate/*", "alembic/*", "prisma/*", "infra/*",
               "terraform/*", "deploy/*", "k8s/*", "helm/*")
# What aidlc-ui-quality/scripts/ui_check.py reads.
UI_FILES = (".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte", ".astro", ".css", ".scss", ".less")
AI_NAMES = re.compile(r"(?i)^(claude|the ai|ai|assistant|the agent|agent|copilot|gpt|codex|model)\b")
APPROVAL = re.compile(r"(?m)^\s*Approved by:\s*(?P<name>[^,\n]+?)\s+on\s+(?P<date>\d{4}-\d{2}-\d{2})")


def settings(cfg):
    out = json.loads(json.dumps(DEFAULTS))
    mine = (cfg or {}).get("develop", {}) or {}
    for k, v in mine.items():
        if k == "levels" and isinstance(v, dict):
            out["levels"].update(v)
        else:
            out[k] = v
    return out


def h2(text, title):
    """Body of the `## <title>` section (exact heading, case ignored), or None when absent."""
    m = re.search(rf"(?ims)^##\s+{re.escape(title)}\s*$(.*?)(?=^##\s|\Z)", text)
    return m.group(1).strip() if m else None


def field(text, name):
    m = re.search(rf"(?im)^\s*(?:[-*]\s*)?\**{re.escape(name)}:\**\s*(.+)$", text)
    return m.group(1).strip() if m else ""


# --- risk tiers ---------------------------------------------------------------------------------

def tier_rows(repo):
    """[(glob, tier, why)] from docs/aidlc/risk-tiers.md."""
    out = []
    for r in S.table_rows(S.read(os.path.join(repo, "docs", "aidlc", "risk-tiers.md")), r"^`[^`]+`$"):
        vals = list(r.values())
        if len(vals) > 1 and vals[1].strip().isdigit():
            out.append((vals[0].strip("` "), int(vals[1].strip()), vals[2].strip() if len(vals) > 2 else ""))
    return out


def tier_of(path, rows):
    """Highest tier whose glob matches the path; 2 when none matches (risk-tiers.md's rule)."""
    hits = [(t, g) for g, t, _ in rows if fnmatch.fnmatch(path, g)]
    return max(hits)[0] if hits else 2


def tier_reason(path, rows):
    hits = sorted(((t, g, w) for g, t, w in rows if fnmatch.fnmatch(path, g)), reverse=True)
    return f"{hits[0][1]}: {hits[0][2]}" if hits else "no row: default Tier 2"


# --- git -----------------------------------------------------------------------------------------

def git(repo, *args):
    p = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)
    return p.stdout if p.returncode == 0 else ""


def is_git(repo):
    return bool(git(repo, "rev-parse", "--git-dir").strip())


def changed(repo, base):
    """{path: (added, removed)} for commits since the merge base with `base`, plus uncommitted and untracked files."""
    out = {}

    def add(numstat):
        for line in numstat.splitlines():
            parts = line.split("\t")
            if len(parts) == 3:
                a, d, p = parts
                p = re.sub(r"\{[^{}]*=> ([^{}]*)\}", r"\1", p).replace("//", "/")
                if " => " in p:
                    p = p.split(" => ")[1]
                old = out.get(p, (0, 0))
                out[p] = (old[0] + (int(a) if a.isdigit() else 0), old[1] + (int(d) if d.isdigit() else 0))

    if base:
        add(git(repo, "diff", "--numstat", f"{base}...HEAD"))
    add(git(repo, "diff", "--numstat", "HEAD"))
    for p in git(repo, "ls-files", "--others", "--exclude-standard").splitlines():
        if p and p not in out:
            try:
                with open(os.path.join(repo, p), encoding="utf-8", errors="replace") as f:
                    out[p] = (sum(1 for _ in f), 0)
            except OSError:
                out[p] = (0, 0)
    return out


def is_code(path):
    return not any(fnmatch.fnmatch(path, g) for g in NOT_CODE)


def is_test(path):
    return bool(IS_TEST.search(path))


def critical_modules(repo, paths, cfg):
    """(critical, left out) among the changed paths: files at [develop] critical_tier or above. The critical ones are
    program source in any stack, and need a mutation score; the rest (config, migrations, infrastructure) are listed."""
    rows, floor = tier_rows(repo), settings(cfg)["critical_tier"]
    top = sorted(p for p in paths if is_code(p) and not is_test(p) and tier_of(p, rows) >= floor and os.path.isfile(os.path.join(repo, p)))
    crit = [p for p in top if SOURCE.search(p) and not any(fnmatch.fnmatch(p, g) for g in NOT_MUTATED)]
    return crit, [p for p in top if p not in crit]


def baseline(cfg):
    """The check every change must pass: [commands] baseline, else lint, typecheck, test and build joined. Empty when
    there is no baseline and no test command: without tests the rest proves little."""
    c = (cfg or {}).get("commands", {}) or {}
    if c.get("baseline"):
        return c["baseline"]
    return " && ".join(c[k] for k in ("lint", "typecheck", "test", "build") if c.get(k)) if c.get("test") else ""


def review_source(repo, base, cfg):
    """Where G3 reads the human approval: "pull_request" (GitHub) or "record" (the signed review record, for one person or
    another host). The stricter of this checkout and the base branch counts, so a change cannot loosen its own review."""
    said = [((cfg or {}).get("review") or {}).get("source")]
    text = git(repo, "show", f"{base}:aidlc/config.toml") if base else ""
    try:
        said.append((tomllib.loads(text).get("review") or {}).get("source") if text else None)
    except (ValueError, AttributeError):
        pass
    return "pull_request" if any(s not in (None, "", "record") for s in said) else "record"


def by_agent(commit):
    """The commit says a model wrote it: `Co-Authored-By: Claude ...`, or a `Model:` trailer that is not `none`."""
    return bool(re.search(r"(?im)^Co-Authored-By:\s*Claude\b|^Model:\s*(?!none\b)\S", commit["body"]))


def commits(repo, base):
    """[{sha, author, email, date, subject, body}] since the merge base with `base`, oldest first."""
    if not base:
        return []
    raw = git(repo, "log", "--reverse", "--format=%H%x1f%an%x1f%ae%x1f%aI%x1f%s%x1f%b%x1e", f"{base}..HEAD")
    out = []
    for rec in raw.split("\x1e"):
        f = rec.strip("\n").split("\x1f")
        if len(f) == 6:
            out.append({"sha": f[0][:9], "author": f[1], "email": f[2], "date": f[3][:10], "subject": f[4], "body": f[5]})
    return out


def branch(repo):
    return git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip()


def in_worktree(repo):
    return "/worktrees/" in git(repo, "rev-parse", "--git-dir")


# --- tickets and plans ---------------------------------------------------------------------------

def construction(feature, *parts):
    return os.path.join(feature, "construction", *parts)


FAST_TASK = "T-001"     # a fast-lane page is one task


def change_path(feature):
    """The fast lane's only document. A folder that has it is in the fast lane."""
    return os.path.join(feature, "change.md")


def is_fast(feature):
    return os.path.isfile(change_path(feature))


def ticket_path(feature, tid):
    if tid == FAST_TASK and is_fast(feature):   # the page is its own ticket: same sections, same readers
        return change_path(feature)
    return construction(feature, "tickets", f"{tid}.md")


def plan_path(feature, tid):
    return construction(feature, "plans", f"{tid}.md")


def evidence_path(feature, tid, kind):
    return construction(feature, "evidence", f"{tid}-{kind}.json")


def files_table(body):
    """{path: action} from a `| File | Action | ... |` table."""
    out = {}
    for r in S.table_rows(body or "", r"^`?[\w./@\[\]-]+\.\w+`?$"):
        out[r.get("file", "").strip("` ")] = r.get("action", "").strip().lower()
    return out


def ticket(feature, tid):
    """{id, path, text, status, criteria: {US-n.m: {text, level, tcs}}, files, tier, flag, rollback, data} or None."""
    path = ticket_path(feature, tid)
    if not os.path.isfile(path):
        return None
    raw = S.read(path)
    text = re.sub(r"(?s)<!--.*?-->", "", raw)  # template guidance and examples are not content
    crit = {}
    for r in S.table_rows(h2(text, "Acceptance criteria") or "", r"^(\d+/)?US-\d+\.\d+$"):
        cid = r.get("id", "").split("/")[-1]
        crit[cid] = {"text": r.get("given / when / then", r.get("criterion", "")), "level": r.get("level", "").lower(),
                     "tcs": S.ids("tc", r.get("test cases", ""))}
    tier = re.search(r"(?i)\bTier:?\s*([123])\b", h2(text, "Risk tier") or "")
    data = []
    for r in S.table_rows(h2(text, "Data touched") or "", r"(?i)^(?!data$)(?!:?-+:?$).+"):
        if r.get("data", "").strip("- ") or r.get("class", ""):
            data.append({"data": r.get("data", ""), "access": r.get("access", "").lower(), "class": r.get("class", "").lower()})
    return {"id": tid, "path": path, "text": raw, "status": field(text, "Status").split(" ")[0].lower() if field(text, "Status") else "",
            "unit": (S.ids("uow", field(text, "Unit")) or [""])[0],
            "criteria": crit, "files": files_table(h2(text, "Files")), "tier": int(tier.group(1)) if tier else None,
            "flag": field(h2(text, "Flag") or "", "Flag"), "rollback": h2(text, "Rollback") or "", "data": data}


def approval(text):
    """(name, date) of the `Approved by: <name> on <YYYY-MM-DD>` line, or (None, None)."""
    m = APPROVAL.search(text or "")
    return (m.group("name").strip(), m.group("date")) if m else (None, None)


def is_ai(name):
    return bool(AI_NAMES.match((name or "").strip()))


def today():
    return datetime.date.today().isoformat()


def task_from_scope(feature, scope):
    """The T-nnn named in a gate scope ('T-003, PR #42'), else the single in-progress task, else None."""
    if is_fast(feature):
        return FAST_TASK
    m = re.search(r"\bT-\d+\b", scope or "")
    if m:
        return m.group(0)
    doing = [t["id"] for t in S.tasks(feature) if t["status"] == "in-progress"]
    return doing[0] if len(doing) == 1 else None
