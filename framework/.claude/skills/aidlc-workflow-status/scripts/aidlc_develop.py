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
  lane_since = ""             a commit: lane_check.py --merged starts after it (default: the one that brought aidlc/config.toml)
  lane = "warn"               what the doctor makes of product code in no lane: "warn", or "fail" (lane_check.py).
                              Strict mode (`[gates] strict`) makes it "fail" whatever this says: lane_blocks()
  [develop.levels]            test level -> globs where a test of that level lives
"""
import datetime, fnmatch, functools, io, json, os, re, subprocess, sys, tarfile, tempfile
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
    "lane_since": "",
    "levels": {
        "unit": ["src/*.test.ts", "src/*.test.tsx", "scripts/*.test.ts", "src/*.test.js", "src/*.test.jsx", "src/*.spec.ts", "src/*.spec.js",
                 "test/*.test.js", "test/*.test.ts", "test/*.test.mjs", "tests/*.test.js", "tests/*.test.ts",
                 "test_*.py", "*/test_*.py", "*_test.py", "*_test.go", "src/test/*", "tests/*.rs", "src/*.rs"],
        "int": ["test/*.int.test.ts", "tests/integration/*", "tests/int/*", "test/integration/*", "*_integration_test.go"],
        "contract": ["src/server/http/*.test.ts", "test/server.int.test.ts", "test/*.contract.test.ts", "tests/contract/*", "test/contract/*"],
        "e2e": ["e2e/features/*.feature", "e2e/*", "tests/e2e/*", "test/e2e/*"],
    },
}
LEVELS = ("unit", "int", "contract", "e2e")
# Changed files that are records or generated, not code under review. They do not count against the cap.
NOT_CODE = ("aidlc/*", "pnpm-lock.yaml", "*/pnpm-lock.yaml", "package-lock.json", "*.snap", "runbook/src/generated/*",
            "aidlc/knowledge/generated/*", "*.pyc",
            ".claude/*.new", "docs/aidlc/*.new",             # an upgrade leaves these beside the files a project edited
            ".gitignore", "*/.gitignore")            # which files git leaves out: the installer adds two lines to it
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
    """Output of a git command, or "" when it fails (also when git is not installed). Names come unquoted: a quoted
    `"docs/h\\306\\260.md"` would match no pattern."""
    try:
        p = subprocess.run(["git", "-C", repo, "-c", "core.quotePath=false", *args], capture_output=True, text=True, errors="replace")
    except OSError:
        return ""
    return p.stdout if p.returncode == 0 else ""


def is_git(repo):
    return bool(git(repo, "rev-parse", "--git-dir").strip())


def base_ref(repo, base):
    """`base` when it names a commit here, else `origin/<base>` (a CI checkout and a fresh clone often have only that), else ""."""
    return next((r for r in (base, f"origin/{base}") if base and sha_of(repo, r)), "")


def need_base(repo, base):
    """The ref to compare with, or stop. An unknown base makes every diff empty, and a check of an empty diff passes."""
    ref = base_ref(repo, base)
    if base and not ref and sha_of(repo, "HEAD"):
        sys.exit(f"cannot compare with '{base}': no commit named {base} or origin/{base} here. Fetch it, or pass --base <ref>")
    return ref


def numstat(text, out):
    """Add the lines of a `git ... --numstat` output to out: {path: (added, removed)}. A renamed file counts under its new name."""
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) == 3:
            a, d, p = parts
            p = re.sub(r"\{[^{}]*=> ([^{}]*)\}", r"\1", p).replace("//", "/")
            if " => " in p:
                p = p.split(" => ")[1]
            old = out.get(p, (0, 0))
            out[p] = (old[0] + (int(a) if a.isdigit() else 0), old[1] + (int(d) if d.isdigit() else 0))
    return out


def uncommitted(repo, out=None):
    """{path: (added, removed)} of the work that is not committed yet, untracked files too, added to `out`."""
    out = numstat(git(repo, "diff", "--numstat", "HEAD"), {} if out is None else out)
    for p in git(repo, "ls-files", "--others", "--exclude-standard").splitlines():
        if p and p not in out:
            try:
                with open(os.path.join(repo, p), encoding="utf-8", errors="replace") as f:
                    out[p] = (sum(1 for _ in f), 0)
            except OSError:
                out[p] = (0, 0)
    return out


def changed(repo, base):
    """{path: (added, removed)} for commits since the merge base with `base`, plus uncommitted and untracked files."""
    ref = need_base(repo, base)
    return uncommitted(repo, numstat(git(repo, "diff", "--numstat", f"{ref}...HEAD"), {}) if ref else {})


def is_code(path):
    return not any(fnmatch.fnmatch(path, g) for g in NOT_CODE)


def is_test(path):
    return bool(IS_TEST.search(path))


def test_folders(repo):
    """The top folders that hold tracked test files, the framework's own left out."""
    tops = {p.split("/")[0] for p in git(repo, "ls-files").splitlines() if "/" in p and is_test(p) and p.endswith(S.TEST_EXTS)}
    return sorted(t for t in tops if t not in ("aidlc", ".claude", "docs") and os.path.isdir(os.path.join(repo, t)))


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
    another host). The stricter of this checkout and the base branch counts, so a change cannot loosen its own review.
    Team mode always reads the pull request."""
    if cfg and cfg.get("_repo_root") and aidlc_config.team(cfg, base):
        return "pull_request"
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


def read_log(repo, *what):
    """[{sha, author, email, date, subject, body}] of `git log <what>`, oldest first."""
    raw = git(repo, "log", "--reverse", "--format=%H%x1f%an%x1f%ae%x1f%aI%x1f%s%x1f%b%x1e", *what)
    out = []
    for rec in raw.split("\x1e"):
        f = rec.strip("\n").split("\x1f")
        if len(f) == 6:
            out.append({"sha": f[0][:9], "author": f[1], "email": f[2], "date": f[3][:10], "subject": f[4], "body": f[5]})
    return out


def commits(repo, base):
    """The commits since the merge base with `base`, oldest first."""
    ref = need_base(repo, base)
    return read_log(repo, f"{ref}..HEAD") if ref else []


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


def lane_blocks(cfg):
    """Why product code in no lane is refused rather than reported, or "" when it is only reported."""
    if settings(cfg)["lane"] == "fail":
        return '[develop] lane = "fail"'
    where = aidlc_config.strict(cfg)
    return f"strict mode is on in {where}" if where else ""


def finished(feature, tid):
    """Is the task done? By the task list; for a fast-lane page, by its G3 row as written: an approval that strict mode does
    not accept does not reopen the page for new work."""
    if is_fast(feature):
        return any(r["gate"] == "G3" and r["decision"].startswith("approved") for r in S.gate_rows(feature))
    return any(t["id"] == tid and t["status"] == "done" for t in S.tasks(feature))


def undoes(repo, sha, message):
    """The commit is a plain `git revert`: it names a commit and takes back exactly the lines that one changed."""
    def stat(c):
        return {f[2]: tuple(f[:2]) for f in (x.split("\t") for x in git(repo, "diff", "--numstat", "--no-renames", f"{c}^", c).splitlines()) if len(f) == 3}
    m = re.search(r"(?m)^This reverts commit ([0-9a-f]{7,40})\b", message)
    was = stat(m.group(1)) if m else {}
    return bool(was) and stat(sha) == {p: (d, a) for p, (a, d) in was.items()}


# The branches a build may run ahead on: the same names the guard lets an agent push
WORK_BRANCH = re.compile(r"(feature|feat|bugfix|fix|hotfix|chore|docs|refactor|test|perf|style|build|ci|spike)/[\w][\w./-]*")


def no_lane(message, features, before, ahead=False):
    """Why a commit message puts its code in no lane, or "". One good reference is enough. `before`: the features as
    they were when the change began. `ahead`: a G2 that nobody has decided yet does not count against it."""
    why = []
    for line in re.findall(r"(?im)^Tasks?:\s*(.+)$", message):
        for nnn, tid in TASK_REF.findall(line):
            F = features.get(nnn)
            if not F:
                why.append(f"there is no feature {nnn}")
            elif tid not in ([FAST_TASK] if is_fast(F) else [t["id"] for t in S.tasks(F)]):
                why.append(f"{nnn}/{tid} is not a task")
            elif S.why_not(rows := S.gates(F), "G2") and not (
                    ahead and not any(r["gate"] == "G2" and r["decision"].startswith("rejected") for r in rows)):
                early = any(r["gate"] == "G2" and r["decision"] == S.IN_ADVANCE for r in rows)
                why.append(f"{os.path.basename(F)} has no approved G2" + (" (given in advance, and strict mode is on)" if early else ""))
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


def trailers(message):
    """[(feature number or "", T-nnn or DEF-nnnn)] in the trailers of a commit message."""
    return [r for key, ref in (("Tasks?", TASK_REF), ("Fixes", DEF_REF))
            for line in re.findall(rf"(?im)^{key}:\s*(.+)$", message) for r in ref.findall(line)]


def adopted(repo, cfg):
    """The commit work is judged from: `[develop] lane_since`, else the one that brought aidlc/config.toml. Earlier commits
    could not name a lane. "" when neither is known."""
    since = str(settings(cfg).get("lane_since") or "")
    return sha_of(repo, since) if since else since_adoption(repo)


def done_before(repo, cfg, features, commits_, tmp):
    """For each (sha, message): "" or "001/T-014 was already done", when every task it names was finished just before it.
    One git process reads the few files that say so, for all commits together."""
    root, asks, refs = cfg["specs"]["root"].strip("/"), [], []
    for sha, message in commits_:
        named = [(n, t) for ln in re.findall(r"(?im)^Tasks?:\s*(.+)$", message) for n, t in TASK_REF.findall(ln) if n in features]
        refs.append(named)
        for n, _ in named:
            name = os.path.basename(features[n])
            asks += [(sha, n, name, rel) for rel in ("construction/tasks.md", "gates.md", "change.md")]
    blobs = {}
    if asks:
        p = subprocess.run(["git", "-C", repo, "cat-file", "--batch"], capture_output=True,
                           input="".join(f"{s}^:{root}/{name}/{rel}\n" for s, _, name, rel in asks).encode())
        data, at = p.stdout, 0
        for ask in asks:
            end = data.find(b"\n", at)
            head = data[at:end].split()
            at = end + 1
            if len(head) == 3 and head[1] == b"blob":
                blobs[ask] = data[at:at + int(head[2])]
                at += int(head[2]) + 1
    known, out = {}, []
    for (sha, _), named in zip(commits_, refs):
        late = []
        for n, tid in named:
            texts = tuple(blobs.get((sha, n, os.path.basename(features[n]), rel)) for rel in ("construction/tasks.md", "gates.md", "change.md"))
            if (n, tid, texts) not in known:
                F = os.path.join(tmp, str(len(known)), os.path.basename(features[n]))
                os.makedirs(os.path.join(F, "construction"))
                for rel, text in zip(("construction/tasks.md", "gates.md", "change.md"), texts):
                    if text is not None:
                        with open(os.path.join(F, rel), "wb") as f:
                            f.write(text)
                known[(n, tid, texts)] = finished(F, tid)
            late.append(f"{n}/{tid}" if known[(n, tid, texts)] else "")
        out.append(f"{', '.join(late)} was already done" if late and all(late) else "")
    return out


def lanes(repo, base, cfg, head="HEAD", history=False):
    """[{sha, subject, lines, tier, why, late, names}] for each commit since `base` with product code; `why` is "" inside a
    lane, and `names` holds the (feature, task or defect) pairs its message names, ("", "DEF-0004") without a feature.
    Empty when there is nothing to compare with: ask lane_range() first when that matters.
    `history`: every commit since the framework came in, merged or not. There is no one change to date from, so a commit
    that names a task finished just before it is not judged: `late` says so. It is a follow-up, or new work under an old name."""
    refs = [adopted(repo, cfg)] if history else lane_range(repo, base, head)[0]
    if not any(refs):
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
        before = specs_at(repo, start, cfg, then) if start and not history else {}
        here = sha_of(repo, head) == sha_of(repo, "HEAD")
        features = by_number(aidlc_config.specs_root(cfg)) if here else specs_at(repo, head, cfg, there)
        out = [{"sha": sha[:9], "subject": subject, "lines": sum(code.values()), "tier": max(tier_of(p, rows) for p in code), "late": "", "names": trailers(message),
                "why": "" if undoes(repo, sha, message) else no_lane(message, features, before)} for sha, subject, message, code in found]
        if history:
            fine = [(row, sha, message) for row, (sha, _, message, _) in zip(out, found) if not row["why"]]
            for row, late in zip([x[0] for x in fine], done_before(repo, cfg, features, [x[1:] for x in fine], then)):
                row["late"] = late
        return out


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


def built_ahead(repo, cfg, message):
    """True when the staged commit may be made before its G2: the message says `Built-ahead:`, the branch is a work branch
    and nothing else is wrong. The commit stays in no lane for lane_check.py and the merge until G2 is approved."""
    branch_now = branch(repo)
    if (not re.search(r"(?im)^Built-ahead:[ \t]*\S", message) or not WORK_BRANCH.fullmatch(branch_now)
            or branch_now == cfg.get("project", {}).get("default_branch", "main")):
        return False
    with tempfile.TemporaryDirectory() as tmp:
        start = sha_of(repo, "HEAD")
        return not no_lane(message, by_number(aidlc_config.specs_root(cfg)), specs_at(repo, start, cfg, tmp) if start else {}, ahead=True)


def merged_summary(cfg):
    """One sentence about commits already on the default branch that are in no lane, or "". The check of a branch stops
    seeing them the moment they are merged, and unreviewed code does not get reviewed by being merged."""
    repo, base = cfg.get("_repo_root", "."), cfg.get("project", {}).get("default_branch", "main")
    if not is_git(repo) or not sha_of(repo, base):
        return ""
    rows = lanes(repo, base, cfg, head=base, history=True)
    size = lambda rs: f"{sum(r['lines'] for r in rs)} lines, {sum(r['tier'] >= 3 for r in rs)} touching Tier 3"
    bad, late = [r for r in rows if r["why"]], [r for r in rows if r["late"]]
    said = ([f"{len(bad)} in no lane ({size(bad)})"] if bad else []) + \
        ([f"{len(late)} filed under a task that was already done, so follow-ups or new work under an old name ({size(late)})"] if late else [])
    return f"of {len(rows)} commit(s) with product code since the framework came in, {' and '.join(said)}: `lane_check.py --merged` lists them" if said else ""


def lane_summary(cfg):
    """One sentence about this branch's commits that are in no lane, or about why that could not be checked; "" when all
    is well. With no git at all it speaks up only when the owner made the check block."""
    repo, base = cfg.get("_repo_root", "."), cfg.get("project", {}).get("default_branch", "main")
    if not is_git(repo):
        return "lanes not checked: git is not installed, or this is not a repository" if lane_blocks(cfg) else ""
    if not sha_of(repo, "HEAD"):
        return ""
    problem = lane_range(repo, base)[1]
    if problem:
        return f"lanes not checked: {problem}"
    rows = lanes(repo, base, cfg)
    bad = [r for r in rows if r["why"]]
    return (f"{len(bad)} of {len(rows)} commit(s) with product code are in no lane ({sum(r['lines'] for r in bad)} lines, "
            f"{sum(r['tier'] >= 3 for r in bad)} touching Tier 3): `lane_check.py` lists them (R1, R12)") if bad else ""


# --- what the history says was built ---------------------------------------------------------------

def built_since_g2(repo, F, unit, path, doc=None):
    """Is this file, marked `create` in `doc`, the spec being built? True, False (it was there, or is not this feature's), or
    the reason why it cannot be said. True: this feature's own commit added it since the unit's G2, or after the commit that
    brought `doc`, or nobody committed it yet. A feature built before its G2 created its own files all the same; that the
    spec came late is what "Decided before the build (R1)" reports."""
    g2 = [r for r in S.gate_rows(F) if r["gate"] == "G2" and r["decision"].startswith("approved")
          and unit in (S.ids("uow", r.get("scope", "")) or [unit])]
    if not is_git(repo):
        return False
    added = git(repo, "log", "-1", "--no-renames", "--diff-filter=A", "--format=%H%x1f%as%x1f%B", "--", path).strip()
    if git(repo, "rev-parse", "--is-shallow-repository").strip() == "true" or (not added and git(repo, "check-ignore", path).strip()):
        return "git cannot tell since when (a shallow clone, or the file is ignored)"
    if not added:
        return bool(g2)
    sha, date, message = added.split("\x1f", 2)
    if not re.search(rf"(?im)^Tasks?:.*\b{os.path.basename(os.path.normpath(F))[:3]}/T-\d+", message):
        return False
    wrote = git(repo, "log", "-1", "--no-renames", "--diff-filter=A", "--format=%H", "--", os.path.relpath(os.path.realpath(doc), os.path.realpath(repo))).strip() if doc else ""
    if (g2 and date >= g2[0].get("date", "")) or (wrote and wrote != sha and git(repo, "merge-base", wrote, sha).strip() == wrote):
        return True
    return f"this feature's own commit {sha[:9]} added it, before this document was written or approved"


@functools.lru_cache(maxsize=None)
def landed(repo, specs_rel, since="", head="HEAD"):
    """{"012": [{sha, date}]}, oldest first: commits with product code that name a task of the feature, or that change the
    folder of that one feature together with the code. A feature built in one go often has no task list and no gate, so
    its documents alone say "not started"."""
    rows, out = tier_rows(repo), {}
    raw = git(repo, "log", "--reverse", "--no-merges", "--no-renames", "--name-only", "--format=%x1e%h%x1f%as%x1f%B%x1f", head, *(["--not", since] if since else []))
    for rec in raw.split("\x1e")[1:]:
        sha, date, message, files = rec.split("\x1f", 3)
        files = files.split()
        if not any(is_code(p) and not is_test(p) and tier_of(p, rows) >= 2 for p in files):
            continue
        named = {n for ln in re.findall(r"(?im)^Tasks?:\s*(.+)$", message) for n, _ in TASK_REF.findall(ln)}
        folders = {m.group(1) for p in files for m in [re.match(re.escape(specs_rel) + r"/(\d{3})-", p)] if m}
        for n in named or (folders if len(folders) == 1 else ()):
            out.setdefault(n, []).append({"sha": sha, "date": date})
    return out


@functools.lru_cache(maxsize=None)
def since_adoption(repo):
    return (git(repo, "log", "--diff-filter=A", "--format=%H", "--", "aidlc/config.toml").split() or [""])[-1]


def built(feature, cfg):
    """The commits that already hold this feature's code."""
    repo = cfg.get("_repo_root", ".")
    return landed(repo, cfg["specs"]["root"].strip("/"), since_adoption(repo)).get(os.path.basename(os.path.normpath(feature))[:3], []) if is_git(repo) else []


def built_early(feature, cfg):
    """Why the feature counts as built before Spec Freeze (R1), or "": from its documents, else from its commits."""
    said = S.built_before_freeze(feature, cfg["specs"]["gate_log"])
    done = built(feature, cfg)
    if said or not done or is_fast(feature):
        return said
    g2 = [r for r in S.gates(feature, cfg["specs"]["gate_log"]) if r["gate"] == "G2" and r["decision"].startswith("approved")]
    if not g2:
        return f"no G2 approval, and its code is in {len(done)} commit(s)"
    return f"G2 on {g2[0]['date']}, first code on {done[0]['date']}" if done[0]["date"] < g2[0].get("date", "") else ""


# --- the change that belongs to one ticket ----------------------------------------------------------

ANY_REF = re.compile(r"(?<![\w/-])(?:(\d{3})/)?(T-\d+|DEF-\d+)\b")


def named(commit):
    """[(feature number or "", T-nnn or DEF-nnnn)] in the `Task:` and `Fixes:` trailers of a commit."""
    message = commit["subject"] + "\n" + commit["body"]
    return [r for line in re.findall(r"(?im)^(?:Tasks?|Fixes):\s*(.+)$", message) for r in ANY_REF.findall(line)]


def ticket_change(repo, base, feature, tid, cfg):
    """What has to be reviewed for one ticket: {"files": {path: (added, removed)}, "commits": [...], "others": {ref: count}, "merged": bool,
    "how": text}.

    A branch that holds one ticket is that ticket's change, uncommitted work included. A feature branch often holds one
    commit per task, and then only the commits that name this ticket count. Once they are merged the branch differs from
    its base in nothing, so they are looked up in the history. "how" is "" when nothing was found: that is no pass."""
    num, ref = os.path.basename(os.path.normpath(feature))[:3], need_base(repo, base)
    mine = lambda c: any(t == tid and n in ("", num) for n, t in named(c))
    here = read_log(repo, f"{ref}..HEAD") if ref else []
    others = {}
    for c in here:
        for n, t in dict.fromkeys(named(c)) if not mine(c) else ():
            key = f"{n}/{t}" if n else t
            others[key] = others.get(key, 0) + 1
    since = adopted(repo, cfg)
    history = [c for c in read_log(repo, "--no-merges", "--fixed-strings", f"--grep={num}/{tid}", "HEAD", *(["--not", since] if since else [])) if mine(c)]
    own = [c for c in here if mine(c)]
    seen = {c["sha"] for c in history}
    ours = history + [c for c in own if c["sha"] not in seen]
    left = {} if ours and finished(feature, tid) else uncommitted(repo)
    if here and not others and (own or not ours):
        files = changed(repo, base)
        return {"files": files, "commits": here, "others": {}, "merged": False, "how": f"the branch against {ref}" if files else ""}
    files = {}
    for c in ours:
        numstat(git(repo, "show", "--numstat", "--format=", c["sha"]), files)
    uncommitted_too = " and the uncommitted work" if left and ours else ""
    for p, (a, d) in left.items():
        old = files.get(p, (0, 0))
        files[p] = (old[0] + a, old[1] + d)
    how = "" if not files else "the uncommitted work" if not ours else \
        f"{len(ours)} commit(s) that name {num}/{tid}{'' if own else f', already on {ref}' if ref else ''}{uncommitted_too}"
    return {"files": files, "commits": ours, "others": others, "merged": bool(ours and not own), "how": how}


def nothing_to_review(feature, tid, base):
    return (f"nothing to check for {os.path.basename(os.path.normpath(feature))[:3]}/{tid}: no commit since {base} names it, nor does an "
            "earlier one, and no work is uncommitted. An empty change proves nothing: commit the work with `Task: NNN/T-nnn`, or pass the --base it started from")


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
