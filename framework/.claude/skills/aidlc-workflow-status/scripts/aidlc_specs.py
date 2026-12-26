#!/usr/bin/env python3
"""Read one feature's spec folder into plain dicts.

Shared by aidlc_trace.py, aidlc_gate.py, aidlc_metrics.py and aidlc_doctor.py, so they all read the
artifacts the same way. No output of its own: import it.

Every function takes the feature folder (aidlc/specs/NNN-slug) and returns an empty value when the
artifact does not exist yet. A missing artifact is a fact to report, not an error.
"""
import csv, glob, os, re, subprocess

ID = {
    "ac": r"US-\d+\.\d+", "us": r"US-\d+", "fr": r"FR-\d+", "nfr": r"NFR-\d+", "uow": r"UOW-\d+",
    "tc": r"TC-\d+", "task": r"T-\d+", "def": r"DEF-\d+", "scr": r"SCR-\d+", "adr": r"ADR-\d+",
    "cr": r"CR-\d+", "tm": r"TM-\d+", "pm": r"PM-\d+", "fb": r"FB-\d+",
    # Phase 1 Analyze: sources, extracted statements, themes, contradictions, gaps, risks, questions
    "src": r"SRC-\d+", "ex": r"EX-\d+", "th": r"TH-\d+", "con": r"CON-\d+", "gap": r"GAP-\d+",
    "rk": r"RK-\d+", "oq": r"OQ-\d+", "dec": r"DEC-\d+",
}
OPEN_DEFECT = ("open", "in-progress", "fixed", "reopened")


def read(path):
    if not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8", errors="ignore") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def ids(kind, text):
    """Every ID of one kind in a text, in order, without repeats. A range `TC-030..TC-035` is expanded."""
    pat = ID[kind]
    for a, b in re.findall(rf"\b({pat})\s*\.\.\s*({pat})\b", text):
        (pre, lo), (_, hi) = a.rsplit("-", 1), b.rsplit("-", 1)
        if lo.isdigit() and hi.isdigit() and 0 < int(hi) - int(lo) < 500:
            text += " " + " ".join(f"{pre}-{n:0{len(lo)}d}" for n in range(int(lo), int(hi) + 1))
    out = []
    for m in re.findall(rf"(?<![\w/]){pat}\b" if kind != "us" else rf"(?<![\w/]){pat}\b(?!\.\d)", text):
        if m not in out:
            out.append(m)
    return out


def cells(line):
    """A table row's cells; `\\|` is a literal pipe inside a cell, as GitHub renders it."""
    body = line.strip()
    body = body[1:] if body.startswith("|") else body
    body = body[:-1] if body.endswith("|") and not body.endswith("\\|") else body
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", body)]


def table_rows(text, first_col_re):
    """Markdown table rows whose first cell matches, as dicts keyed by the lower-cased header."""
    header, out = None, []
    for ln in text.splitlines():
        s = ln.strip()
        if not s.startswith("|"):
            header = None if not s else header
            continue
        c = cells(s)
        if re.match(first_col_re, c[0]):
            if header:
                out.append(dict(zip(header, c)))
        elif not set(c[0]) <= set("-: "):
            header = [x.lower() for x in c]
    return out


def doc_state(path):
    """missing, draft or validated, from the document's `Status:` line."""
    if not os.path.isfile(path):
        return "missing"
    m = re.search(r"(?mi)^Status:\s*([A-Za-z]+)", read(path))
    return "validated" if m and m.group(1).lower().startswith("valid") else "draft"


def has_status_line(path):
    return bool(re.search(r"(?mi)^Status:\s*\S", read(path)))


def stories(feature):
    """{US-001: {title, priority, traces: [FR/NFR ids], acs: {US-001.1: text}}}"""
    out = {}
    text = read(os.path.join(feature, "inception", "user-stories.md"))
    for part in re.split(r"(?m)^##\s+(?=US-\d+)", text)[1:]:
        head = part.splitlines()[0]
        sid = re.match(r"US-\d+", head).group(0)
        pr = re.search(r"\*\*Priority:\*\*\s*(\w+)", part)
        tr = re.search(r"\*\*Traces to:\*\*\s*(.+)", part)
        acs, on = {}, False
        for line in part.splitlines():
            if re.search(r"acceptance criteria", line, re.I):
                on = True
                continue
            if on:
                m = re.match(r"^\s*(\d+)\.\s+(.+)", line)
                if m:
                    acs[f"{sid}.{m.group(1)}"] = m.group(2).strip()
                elif line.startswith("**") and acs:
                    on = False
        out[sid] = {"title": head[len(sid):].lstrip(": ").strip(), "priority": pr.group(1) if pr else "?",
                    "traces": ids("fr", tr.group(1)) + ids("nfr", tr.group(1)) if tr else [], "acs": acs}
    return out


def requirements(feature):
    """{FR-001: {text, priority}, NFR-001: {...}} from the requirement tables."""
    out = {}
    for r in table_rows(read(os.path.join(feature, "inception", "requirements.md")), r"^N?FR-\d+$"):
        vals = list(r.values())
        pr = next((v for v in vals if v in ("Must", "Should", "Could", "Won't")), "?")
        out[vals[0]] = {"text": max(vals[1:], key=len) if len(vals) > 1 else "", "priority": pr}
    return out


def section(text, title):
    """The body of the first `## ` section whose heading contains the title (case ignored)."""
    for part in re.split(r"(?m)^## ", text)[1:]:
        if title.lower() in part.splitlines()[0].lower():
            return part
    return ""


def open_questions(feature):
    """Rows of the requirements' "Open questions" table that are not marked resolved, answered or closed."""
    rows = table_rows(section(read(os.path.join(feature, "inception", "requirements.md")), "open questions"),
                      r"^(OQ|Q)-?[\d.]+")
    return [r for r in rows if not re.search(r"(?i)\b(resolved|answered|closed|accepted|deferred)\b", " ".join(r.values()))]


def _inception_rows(feature, name, first_col_re, title=None):
    text = read(os.path.join(feature, "inception", name))
    return table_rows(section(text, title) if title else text, first_col_re)


def sources(feature):
    """Rows of inception/sources.md (SRC-nn), keyed by the lower-cased header."""
    return _inception_rows(feature, "sources.md", r"^SRC-\d+$")


def extracted(feature):
    """Rows of inception/extracted.md (EX-nnn): kind, statement, source, speaker, quote, confidence, used by."""
    return _inception_rows(feature, "extracted.md", r"^EX-\d+$")


def themes(feature):
    """Theme rows (TH-n) of inception/research-synthesis.md."""
    return _inception_rows(feature, "research-synthesis.md", r"^TH-\d+$")


def contradictions(feature):
    """Contradiction rows (CON-n) of inception/research-synthesis.md."""
    return _inception_rows(feature, "research-synthesis.md", r"^CON-\d+$")


def gaps(feature):
    """Gap rows (GAP-nn) of inception/gap-analysis.md."""
    return _inception_rows(feature, "gap-analysis.md", r"^GAP-\d+$")


def decisions(feature):
    """Decision rows (DEC-n) of inception/validation.md: conflicts and questions settled by a named person."""
    return _inception_rows(feature, "validation.md", r"^DEC-\d+$")


def risks(feature):
    """Risk register rows (RK-nn) in the Risks section of inception/requirements.md."""
    return _inception_rows(feature, "requirements.md", r"^RK-\d+$", "risks")


def question_ids(feature):
    """Every OQ-n defined in the requirements' open questions table (open or closed)."""
    rows = table_rows(section(read(os.path.join(feature, "inception", "requirements.md")), "open questions"),
                      r"^OQ-\d+$")
    return [list(r.values())[0] for r in rows]


def units(feature):
    """{UOW-1: {title, stories: [US ids], nfrs: [NFR ids]}}"""
    out = {}
    text = read(os.path.join(feature, "inception", "units-of-work.md"))
    for part in re.split(r"(?m)^##\s+(?=UOW-\d+)", text)[1:]:
        head = part.splitlines()[0]
        uid = re.match(r"UOW-\d+", head).group(0)
        st = re.search(r"\*\*Stories:\*\*\s*(.+)", part)
        nf = re.search(r"\*\*Applicable NFRs:\*\*\s*(.+)", part)
        out[uid] = {"title": re.sub(r"\s*\(build order.*", "", head[len(uid):].lstrip(": ")).strip(),
                    "stories": ids("us", st.group(1)) if st else [], "nfrs": ids("nfr", nf.group(1)) if nf else []}
    return out


def screens(feature):
    """{SCR-001: {file, acs: [AC ids the spec cites], html: bool}}"""
    out = {}
    for f in sorted(glob.glob(os.path.join(feature, "design", "screens", "**", "SCR-*.md"), recursive=True)):
        sid = re.match(r"SCR-\d+", os.path.basename(f)).group(0)
        html = glob.glob(os.path.join(feature, "design", "html", sid + "-*.html"))
        acs = ids("ac", read(f))
        for h in html:
            for attr in re.findall(r'data-ac="([^"]*)"', read(h)):
                acs += [a for a in ids("ac", attr) if a not in acs]
        out[sid] = {"file": f, "acs": acs, "html": bool(html)}
    return out


def operations(feature):
    """[{id, stories, file}] from OpenAPI (operationId + x-story) and .proto (rpc + a `// US-nnn` comment)."""
    out = []
    for f in sorted(glob.glob(os.path.join(feature, "construction", "*", "openapi.y*ml"))):
        for block in re.split(r"(?m)^(?=\s+operationId:)", read(f))[1:]:
            op = re.match(r"\s+operationId:\s*(\S+)", block)
            xs = re.search(r"x-story:\s*(\[[^\]]*\]|.+)", block)
            out.append({"id": op.group(1), "stories": ids("us", xs.group(1)) if xs else [], "file": f})
    for f in sorted(glob.glob(os.path.join(feature, "construction", "*", "*.proto"))):
        lines = read(f).splitlines()
        # A .proto has no x-story field: the story is in a comment above the rpc, or in the RPC
        # table of the api.md next to it (first cell is the RPC name).
        api = {cells(ln)[0].strip("` ").split(".")[-1]: ln
               for ln in read(os.path.join(os.path.dirname(f), "api.md")).splitlines() if ln.strip().startswith("| `")}
        for i, ln in enumerate(lines):
            m = re.match(r"\s*rpc\s+(\w+)", ln)
            if m:
                near = " ".join(x for x in lines[max(0, i - 4):i + 1] if "//" in x)
                out.append({"id": m.group(1), "stories": ids("us", near) or ids("us", api.get(m.group(1), "")), "file": f})
    return out


NA_SCREEN = re.compile(r"\bno (?:screen|ui)\b", re.I)
NA_API = re.compile(r"\bno (?:api|operation|rpc|unit design)\b", re.I)
NA_STORY = re.compile(r"\bno story\b", re.I)


def not_applicable(feature):
    """What the owners marked as needing no screen or no API, so the trace shows n/a instead of a gap.

    - No screen: a line saying "no UI" or "no screen" with US-nnn in design/flows.md or design/design-brief.md
      (the Designer; design_trace.py reads the same lines).
    - No API: a line saying "no API", "no RPC", "no operation" or "no unit design" with US-nnn or UOW-n in
      construction/architecture.md, construction/<unit>/api.md or construction/trace-notes.md (the Architect;
      trace-notes.md is for notes added after Spec Freeze, so a validated document stays untouched). A unit
      named there needs no API operation for its stories and no unit design folder.
    - No story: a line saying "no story" with FR-nnn in inception/trace-notes.md (the Product Owner), for a
      requirement that is a constraint on the work, such as a build order, rather than something a user does.
    Returns {"screen": {US: line}, "operation": {US: line}, "units": {UOW: line}, "story": {FR: line}}."""
    out = {"screen": {}, "operation": {}, "units": {}, "story": {}}
    for ln in read(os.path.join(feature, "inception", "trace-notes.md")).splitlines():
        if NA_STORY.search(ln):
            for fid in re.findall(r"FR-\d+", ln):
                out["story"].setdefault(fid, ln.strip()[:100])
    for f in ("flows.md", "design-brief.md"):
        for ln in read(os.path.join(feature, "design", f)).splitlines():
            if NA_SCREEN.search(ln):
                for sid in re.findall(r"US-\d+", ln):
                    out["screen"].setdefault(sid, ln.strip()[:100])
    files = [os.path.join(feature, "construction", f) for f in ("architecture.md", "trace-notes.md")] + \
        sorted(glob.glob(os.path.join(feature, "construction", "*", "api.md")))
    for f in files:
        for ln in read(f).splitlines():
            if NA_API.search(ln):
                for sid in re.findall(r"US-\d+", ln):
                    out["operation"].setdefault(sid, ln.strip()[:100])
                for uid in re.findall(r"UOW-\d+", ln):
                    out["units"].setdefault(uid, ln.strip()[:100])
    for uid, d in units(feature).items():
        if uid in out["units"]:
            for sid in d["stories"]:
                out["operation"].setdefault(sid, out["units"][uid])
    return out


def test_cases(feature):
    """[{id, covers: [AC and NFR ids], priority, type, level, auto, title}]"""
    out = []
    for r in table_rows(read(os.path.join(feature, "qa", "test-cases.md")), r"^TC-\d+$"):
        cov = r.get("covers", "")
        out.append({"id": r.get("id", ""), "covers": ids("ac", cov) + ids("nfr", cov), "title": r.get("title", ""),
                    "priority": r.get("priority", "?"), "type": r.get("type", ""), "level": r.get("level", ""),
                    "auto": r.get("auto", "")})
    return out


def results(feature):
    """{TC-001: latest row} from qa/results.csv (the last row per test case wins)."""
    path, out = os.path.join(feature, "qa", "results.csv"), {}
    if os.path.isfile(path):
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row.get("tc"):
                    out[row["tc"].strip()] = row
    return out


def defects(feature):
    """[{id, title, status, severity, tcs, acs, file}]"""
    out = []
    for f in sorted(glob.glob(os.path.join(feature, "qa", "defects", "DEF-*.md"))):
        t = read(f)
        field = lambda name: (re.search(rf"(?mi)^{name}:\s*(.+)", t) or [None, ""])[1].strip()
        head = re.match(r"#\s*(DEF-\d+):?\s*(.*)", t)
        out.append({"id": head.group(1) if head else os.path.basename(f)[:8], "title": head.group(2) if head else "",
                    "status": field("Status").split()[0].lower() if field("Status") else "?",
                    "severity": field("Severity").split()[0] if field("Severity") else "?",
                    "tcs": ids("tc", field("Test case")), "acs": ids("ac", field("Acceptance criterion")), "file": f})
    return out


def tasks(feature):
    """[{id, title, unit, stories, nfrs, depends, est, status, refs}]"""
    out = []
    for r in table_rows(read(os.path.join(feature, "construction", "tasks.md")), r"^T-\d+$"):
        r.setdefault("depends", r.get("depends on"))  # the small-change lane's shorter table
        if "est" not in r and r["depends"] is None:
            continue
        r["depends"] = r["depends"] or ""
        out.append({"id": r.get("id", ""), "title": r.get("title") or r.get("task", ""), "unit": r.get("unit", ""),
                    "stories": ids("us", r.get("stories", "")), "nfrs": ids("nfr", r.get("nfrs", "")),
                    "depends": ids("task", r.get("depends", "")), "est": r.get("est", ""),
                    "status": r.get("status", "todo").lower().replace(" ", "-") or "todo",
                    "refs": r.get("refs", "")})
    return out


def task_commits(feature, branch="main"):
    """{T-nnn: [short hash, ...]} for this feature's tasks named in commit messages on `branch`, newest first.

    A commit names a task of feature NNN when its message says "NNN/T-007" (the trailer
    "Task: NNN/T-007" from aidlc-task-implementation), or says a bare "T-007" and changes files in the
    feature's own folder (task IDs are per feature, so a bare ID elsewhere may be another feature's).
    Empty when there is no git or no such branch: the check is a hint, never a failure."""
    feature = os.path.abspath(feature)
    num = os.path.basename(feature)[:3]
    try:
        top = subprocess.run(["git", "-C", feature, "rev-parse", "--show-toplevel"], capture_output=True,
                             text=True, timeout=10).stdout.strip()
        if not top:
            return {}
        log = subprocess.run(["git", "-C", top, "log", branch, "--format=%x1e%h%x1f%B%x1f", "--name-only"],
                             capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    rel = os.path.relpath(os.path.realpath(feature), os.path.realpath(top)).replace(os.sep, "/") + "/"
    out = {}
    for rec in log.split("\x1e")[1:]:
        parts = rec.split("\x1f")
        if len(parts) < 3:
            continue
        sha, msg, files = parts[0].strip(), parts[1], parts[2].split()
        named = set(re.findall(rf"\b{num}/(T-\d+)\b", msg))
        if any(f.startswith(rel) for f in files):
            named |= set(re.findall(r"(?<![\w/])(T-\d+)\b", msg))
        for tid in named:
            out.setdefault(tid, []).append(sha)
    return out


def hours(est):
    est = est.strip().upper()
    m = re.match(r"^([\d.]+)", est)
    return {"S": 4, "M": 8, "L": 16, "XL": 32}.get(est, float(m.group(1)) if m else 0)


def gates(feature, gate_log="gates.md"):
    """Every row of the gate log, oldest first: {gate, date, decision, approver, scope, evidence, notes}"""
    rows = table_rows(read(os.path.join(feature, gate_log)), r"^G[1-5]\b")
    for r in rows:
        r["gate"] = r.get("gate", "")[:2]
        r["decision"] = r.get("decision", "").lower()
    return rows


def built_before_freeze(feature, gate_log="gates.md"):
    """Why this feature counts as built before Spec Freeze (R1), or "" when it was not. Built means a task is done.
    Files hold dates, not times: on the same day only the gate row's own note can say the build came first."""
    if not any(t["status"] == "done" for t in tasks(feature)):
        return ""
    g2 = [r for r in gates(feature, gate_log) if r["gate"] == "G2" and r["decision"].startswith("approved")]
    if not g2:
        return "no G2 approval"
    runs = sorted(r["date"].strip()[:10] for r in results(feature).values() if (r.get("date") or "").strip())
    if runs and runs[0] < g2[0].get("date", ""):
        return f"G2 on {g2[0]['date']}, first test result on {runs[0]}"
    first = next((r for r in gates(feature, gate_log) if r["decision"].startswith("approved")), {})
    if re.search(r"(?i)after the (build|merge)", first.get("notes", "") + " " + g2[0].get("notes", "")):
        return "the gate log says G2 came after the build"
    return ""


def worktrees(root):
    """{folder: branch} for every git worktree of the repository, the main one first ({root: ""} without git)."""
    try:
        text = subprocess.run(["git", "-C", root, "worktree", "list", "--porcelain"], capture_output=True, text=True,
                              timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        text = ""
    out = {}
    for block in text.split("\n\n"):
        path = re.search(r"(?m)^worktree (.+)$", block)
        branch = re.search(r"(?m)^branch refs/heads/(.+)$", block)
        if path and os.path.isdir(path.group(1)):
            out[path.group(1)] = branch.group(1) if branch else ""
    return out or {root: ""}


def change_requests(feature):
    """[{cr, date, change, driver, affects, status, approved by, notes}]"""
    return table_rows(read(os.path.join(feature, "inception", "change-requests.md")), r"^CR-\d+$")


def threats(feature):
    """[{id, threat, stride, component, risk, mitigation, verified by, status}] from the threat model."""
    return table_rows(read(os.path.join(feature, "construction", "threat-model.md")), r"^TM-\d+$")


TEST_EXTS = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".py", ".sh", ".go", ".java", ".kt", ".rb", ".cs", ".php", ".rs",
             ".swift", ".feature")
SKIP_DIRS = ("node_modules", "dist", ".next", ".git", "coverage", "__pycache__")
# `025/US-001.2` names a feature for its own line; `(025)`, `feature 025` and `025 US-` also for the lines below.
OWN_LINE = re.compile(r"(?<![\w.-])(\d{3})/(?=[A-Z]+-?\d)")
SCOPE = re.compile(r"\((\d{3})[),]|\b[Ff]eature (\d{3})\b|(?<![\w.-])(\d{3}) (?=US-)")
AC_ID = re.compile(r"US[-_ ]?(\d{1,3})[._](\d+)")


def test_refs(text, features):
    """[(line, AC id, feature numbers or None)]. IDs repeat across features, so an ID alone proves nothing."""
    out, scope = [], None
    for i, line in enumerate(text.splitlines(), 1):
        above = {n for m in SCOPE.findall(line) for n in m if n in features}
        scope = above or scope
        owners = above | {n for n in OWN_LINE.findall(line) if n in features} or scope
        out += [(i, f"US-{int(a):03d}.{int(b)}", owners) for a, b in AC_ID.findall(line)]
    return out


def code_tests(dirs, feature=None, exts=TEST_EXTS, weak=None):
    """{AC id: [file:line]} for the IDs in test-like files under `dirs`.

    With `feature`, IDs that belong to another feature are left out. Pass a set as `weak` to collect the
    criteria whose only proof names no feature.
    """
    mine = os.path.basename(os.path.normpath(feature))[:3] if feature else None
    known = {os.path.basename(f)[:3] for f in feature_folders(os.path.dirname(os.path.normpath(feature)))} if feature else set()
    named, unnamed = {}, {}
    for d in dirs:
        for base, sub, files in os.walk(d):
            sub[:] = [s for s in sub if s not in SKIP_DIRS]
            for f in sorted(files):
                path = os.path.join(base, f)
                if not f.endswith(exts) or not re.search(r"(test|spec|smoke|e2e)", path, re.I):
                    continue
                for line, ac, owners in test_refs(read(path), known):
                    if owners is None:
                        unnamed.setdefault(ac, []).append(f"{path}:{line}")
                    elif mine in owners:
                        named.setdefault(ac, []).append(f"{path}:{line}")
    if weak is not None:
        weak.update(set(unnamed) - set(named))
    return {ac: named.get(ac) or unnamed[ac] for ac in {*named, *unnamed}}


def need_folders(parser, dirs):
    """A mistyped tests folder must not look like "no tests"."""
    gone = [d for d in dirs if not os.path.isdir(d)]
    if gone:
        parser.error(f"no such tests folder: {', '.join(gone)} (separate folders with spaces, relative to {os.getcwd()})")


def feature_folders(specs_root):
    if not os.path.isdir(specs_root):
        return []
    return [os.path.join(specs_root, d) for d in sorted(os.listdir(specs_root))
            if re.match(r"^\d{3}-", d) and os.path.isdir(os.path.join(specs_root, d))]


def resolve_feature(arg, specs_root):
    """Accept a folder path, `003`, or `003-grpc-internal-calls`."""
    if arg and os.path.isdir(arg):
        return arg
    for f in feature_folders(specs_root):
        name = os.path.basename(f)
        if arg and (name == arg or name.startswith(arg.rstrip("-") + "-")):
            return f
    return None


def root_defaults(parser, args, paths):
    """Let a checker take `--root 003`: fill each path that was not given from the feature folder.

    paths: {argument name: (path inside the feature, required)}. An optional file that does not exist stays unset.
    """
    if args.root:
        import aidlc_config
        feature = resolve_feature(args.root, aidlc_config.specs_root())
        if not feature:
            parser.error(f"no feature folder matches '{args.root}'")
        for name, (rel, required) in paths.items():
            path = os.path.join(feature, rel)
            if not getattr(args, name) and (required or os.path.exists(path)):
                setattr(args, name, path)
    missing = [n for n, (_, required) in paths.items() if required and not getattr(args, n)]
    if missing:
        parser.error(f"give --root NNN, or: {', '.join(missing)}")
