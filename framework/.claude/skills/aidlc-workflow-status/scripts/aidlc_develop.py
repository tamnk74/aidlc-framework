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
  lane = "warn"               what the doctor makes of product code in no lane: "warn", or "fail" (lane_check.py)
  [develop.levels]            test level -> globs where a test of that level lives
"""
import datetime, fnmatch, io, json, os, re, subprocess, tarfile, tempfile
try:
    import tomllib
except ModuleNotFoundError:  # aidlc_config says so first
    tomllib = None

import aidlc_config, aidlc_specs as S

DEFAULTS = {
    "max_code_lines": 400,
    "max_diff_lines": 800,
    "mutation_min": 70,
    "mutation_max_mutants": 40,
    "critical_tier": 3,
    "fast_max_code_lines": 200,
    "fast_max_files": 10,
    "lane": "warn",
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
    """Output of a git command, or "" when it fails (also when git is not installed). Names come unquoted: a quoted
    `"docs/h\\306\\260.md"` would match no pattern."""
    try:
        p = subprocess.run(["git", "-C", repo, "-c", "core.quotePath=false", *args], capture_output=True, text=True, errors="replace")
    except OSError:
        return ""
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


# --- lanes: does the work belong to something a person approved? ----------------------------------

TASK_REF = re.compile(r"(?<![\w/-])(\d{3})/(T-\d+)\b")
DEF_REF = re.compile(r"(?:(\d{3})/)?(DEF-\d+)\b")


def sha_of(repo, ref):
    return git(repo, "rev-parse", "-q", "--verify", f"{ref}^{{commit}}").strip()


def lane_range(repo, base, head="HEAD"):
    """(the refs the change is compared with, why it cannot be compared or ""). Both `base` and `origin/<base>` count as
    merged, so a stale local branch blames nobody for work already merged. On the base branch itself, or when it was
    just moved up to this commit, what is compared is what origin does not have yet."""
    refs = [r for r in (base, f"origin/{base}") if sha_of(repo, r)]
    if not refs:
        return [], f"no commit named {base} or origin/{base}"
    refs = [r for r in refs if sha_of(repo, r) != sha_of(repo, head)] or refs
    if not git(repo, "merge-base", head, *refs).strip():
        return [], f"{head} and {' and '.join(refs)} have no commit in common" + (
            " (a shallow clone: fetch the whole history)" if git(repo, "rev-parse", "--is-shallow-repository").strip() == "true" else "")
    return refs, ""


def specs_at(repo, ref, cfg, tmp):
    """{"003": its folder} as the specs were at `ref`, unpacked under `tmp`. Folders are found by number, so a rename
    does not hide what was already done."""
    rel = os.path.relpath(os.path.realpath(aidlc_config.specs_root(cfg)), os.path.realpath(repo)).replace(os.sep, "/")
    try:
        p = subprocess.run(["git", "-C", repo, "archive", ref, "--", rel], capture_output=True)
        if p.returncode == 0:
            with tarfile.open(fileobj=io.BytesIO(p.stdout)) as tar:
                tar.extractall(tmp, filter="data")
    except (OSError, tarfile.TarError):
        pass
    return by_number(os.path.join(tmp, rel))


def by_number(root):
    return {os.path.basename(F)[:3]: F for F in S.feature_folders(root)}


def finished(feature, tid):
    """Is the task done? By the task list; for a fast-lane page, by its G3 row."""
    if is_fast(feature):
        return any(r["gate"] == "G3" and r["decision"].startswith("approved") for r in S.gates(feature))
    return any(t["id"] == tid and t["status"] == "done" for t in S.tasks(feature))


def undoes(repo, sha, message):
    """The commit is a plain `git revert`: it names a commit and takes back exactly the lines that one changed."""
    def stat(c):
        return {f[2]: tuple(f[:2]) for f in (x.split("\t") for x in git(repo, "diff", "--numstat", "--no-renames", f"{c}^", c).splitlines()) if len(f) == 3}
    m = re.search(r"(?m)^This reverts commit ([0-9a-f]{7,40})\b", message)
    was = stat(m.group(1)) if m else {}
    return bool(was) and stat(sha) == {p: (d, a) for p, (a, d) in was.items()}


def no_lane(message, features, before):
    """Why a commit message puts its code in no lane, or "". One good reference is enough. `before`: the features as
    they were when the change began."""
    why = []
    for line in re.findall(r"(?im)^Tasks?:\s*(.+)$", message):
        for nnn, tid in TASK_REF.findall(line):
            F = features.get(nnn)
            if not F:
                why.append(f"there is no feature {nnn}")
            elif tid not in ([FAST_TASK] if is_fast(F) else [t["id"] for t in S.tasks(F)]):
                why.append(f"{nnn}/{tid} is not a task")
            elif not any(r["gate"] == "G2" and r["decision"].startswith("approved") for r in S.gates(F)):
                why.append(f"{os.path.basename(F)} has no approved G2")
            elif nnn in before and finished(before[nnn], tid):
                why.append(f"{nnn}/{tid} was already done before this change")
            else:
                return ""
    for line in re.findall(r"(?im)^Fixes:\s*(.+)$", message):
        for nnn, did in DEF_REF.findall(line):
            def closed(where):
                return [d["status"] == "closed" for k, F in where.items() if nnn in ("", k) for d in S.defects(F) if d["id"] == did]
            now, then = closed(features), closed(before)
            if not now:
                why.append(f"{did} is not logged")
            elif all(now) and then and all(then):
                why.append(f"{did} was already closed before this change")
            else:
                return ""
    return "; ".join(dict.fromkeys(why)) or "names no task or defect (`Task: NNN/T-nnn` or `Fixes: DEF-nnnn`)"


def lanes(repo, base, cfg, head="HEAD"):
    """[{sha, subject, lines, tier, why}] for each commit since `base` with product code; `why` is "" inside a lane.
    Empty when there is nothing to compare with: ask lane_range() first when that matters."""
    refs, _ = lane_range(repo, base, head)
    if not refs:
        return []
    rows, found = tier_rows(repo), []
    raw = git(repo, "log", "--reverse", "--no-merges", "--no-renames", "--numstat", "--format=%x1e%H%x1f%s%x1f%B%x1f", head, "--not", *refs)
    for rec in raw.split("\x1e")[1:]:
        sha, subject, message, stat = rec.split("\x1f", 3)
        code = {}
        for line in stat.splitlines():
            f = line.split("\t")
            if len(f) == 3 and is_code(f[2]) and not is_test(f[2]) and tier_of(f[2], rows) >= 2:
                code[f[2]] = sum(int(n) for n in f[:2] if n.isdigit())
        if code:
            found.append((sha, subject, message, code))
    if not found:
        return []
    # Where the change began: the parent of its first commit that is not merged. The merge base moves when main is merged in.
    first = git(repo, "rev-list", "--reverse", "--topo-order", head, "--not", *refs).split()
    start = sha_of(repo, f"{first[0]}^") if first else ""
    with tempfile.TemporaryDirectory() as then, tempfile.TemporaryDirectory() as there:
        before = specs_at(repo, start, cfg, then) if start else {}
        here = sha_of(repo, head) == sha_of(repo, "HEAD")
        features = by_number(aidlc_config.specs_root(cfg)) if here else specs_at(repo, head, cfg, there)
        return [{"sha": sha[:9], "subject": subject, "lines": sum(code.values()), "tier": max(tier_of(p, rows) for p in code),
                 "why": "" if undoes(repo, sha, message) else no_lane(message, features, before)}
                for sha, subject, message, code in found]


def lane_of_staged(repo, cfg, message):
    """(why, tier) for the commit about to be made: the product code that is staged, and why `message` puts it in no lane.
    ("", 0) when there is no product code or it is in a lane. lane_check.py asks the same of commits already made, and also
    sees what this cannot: an amended message whose code was staged before."""
    rows = tier_rows(repo)
    code = [p for p in git(repo, "diff", "--cached", "--name-only", "--no-renames", "--relative").splitlines()
            if p and is_code(p) and not is_test(p) and tier_of(p, rows) >= 2]
    if not code or re.search(r"(?m)^This reverts commit [0-9a-f]{7,40}\b", message):   # lane_check.py proves the revert
        return "", 0
    refs, _ = lane_range(repo, cfg.get("project", {}).get("default_branch", "main"))
    first = git(repo, "rev-list", "--reverse", "--topo-order", "HEAD", "--not", *refs).split() if refs else []
    start = sha_of(repo, f"{first[0]}^") if first else sha_of(repo, "HEAD")
    with tempfile.TemporaryDirectory() as tmp:
        why = no_lane(message, by_number(aidlc_config.specs_root(cfg)), specs_at(repo, start, cfg, tmp) if start else {})
    return why, max(tier_of(p, rows) for p in code) if why else 0


def lane_summary(cfg):
    """One sentence about this branch's commits that are in no lane, or about why that could not be checked; "" when all
    is well. With no git at all it speaks up only when the owner made the check block."""
    repo, base = cfg.get("_repo_root", "."), cfg.get("project", {}).get("default_branch", "main")
    if not is_git(repo):
        return "lanes not checked: git is not installed, or this is not a repository" if settings(cfg)["lane"] == "fail" else ""
    if not sha_of(repo, "HEAD"):
        return ""
    problem = lane_range(repo, base)[1]
    if problem:
        return f"lanes not checked: {problem}"
    rows = lanes(repo, base, cfg)
    bad = [r for r in rows if r["why"]]
    return (f"{len(bad)} of {len(rows)} commit(s) with product code are in no lane ({sum(r['lines'] for r in bad)} lines, "
            f"{sum(r['tier'] >= 3 for r in bad)} touching Tier 3): `lane_check.py` lists them (R1, R12)") if bad else ""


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


# The first cell of a Files row: one path, with or without an extension (`Dockerfile`, `app/(shop)/[id]/page.tsx`).
FILE_CELL = r"(?i)^(?!`?(?:none|n/a|tbd|[-.]+)`?$)`?[\w./@()\[\]{}$+~-]+`?$"


def files_table(body):
    """{path: action} from a `| File | Action | ... |` table."""
    out = {}
    for r in S.table_rows(body or "", FILE_CELL):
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
