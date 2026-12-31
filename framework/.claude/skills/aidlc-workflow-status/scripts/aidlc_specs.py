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


RULE_ROW = re.compile(r"^\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?$")


def table_rows(text, first_col_re):
    """Markdown table rows whose first cell matches, as dicts keyed by the lower-cased header. The header is the row above
    the `|---|` line, so a row that does not match is skipped and never taken for the header of the rows below it. Inside a
    table, a row of dashes is a row with nothing in it; a second header needs a full `---` and must not be a row we look for."""
    header, ruled, out = None, False, []
    lines = [ln.strip() for ln in text.splitlines()]
    for s, below in zip(lines, lines[1:] + [""]):
        if not s.startswith("|"):
            header, ruled = (header, ruled) if s else (None, False)
        elif RULE_ROW.match(s):
            ruled = bool(header)
        elif below.startswith("|") and RULE_ROW.match(below) and (not ruled or "---" in below and (
                not re.match(first_col_re, cells(s)[0]) or cells(s)[0].lower() == header[0])):
            header, ruled = [x.lower() for x in cells(s)], False
        elif re.match(first_col_re, cells(s)[0]):
            if header:
                out.append(dict(zip(header, cells(s))))
        elif not ruled:      # a table written without its `|---|` line
            header = [x.lower() for x in cells(s)]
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
    return stories_in(os.path.join(feature, "inception", "user-stories.md"))


def stories_in(path):
    """stories() of one user-stories.md. Every checker reads stories through here: a shape one of them could not read
    counted as "no criteria", and then its coverage check passed on nothing."""
    out = {}
    for part in re.split(r"(?m)^##\s+(?=US-\d+)", read(path))[1:]:
        head = part.splitlines()[0]
        sid = re.match(r"US-\d+", head).group(0)
        pr = re.search(r"\*\*Priority:\*\*\s*(\w+)", part)
        tr = re.search(r"\*\*Traces to:\*\*\s*(.+)", part)
        acs, given, on, heading, notes = {}, {}, False, False, False
        for line in part.splitlines():
            # What a story says under Notes is about its criteria, and is not one of them.
            if re.match(r"(?i)(?:(?:#{3,}\s*|\*\*)notes?\b|notes?\s*:)", line):
                on, notes = False, True
                continue
            if notes and not re.match(r"(?i)(?:#{3,}\s*|\*\*)?acceptance criteria", line):
                continue
            # A list item that starts with its own id is a criterion, with or without the heading. The first reading of
            # an id stands: a later line that starts with it only mentions it.
            m = re.match(rf"^\s*(?:\d+\.|[-*])\s+(?:\*\*)?({sid}\.\d+):?(?:\*\*)?:?\s+(.+)", line)
            if m:
                acs.setdefault(m.group(1), m.group(2).strip())
                continue
            if re.search(r"acceptance criteria", line, re.I):
                on, heading, notes = True, True, False
                continue
            m = re.match(r"^\s*(\d+)\.\s+(.+)", line)
            if m and re.match(r"(?:\*\*)?Given\b", m.group(2)):
                given.setdefault(f"{sid}.{m.group(1)}", m.group(2).strip())
            if on:
                if m:
                    acs.setdefault(f"{sid}.{m.group(1)}", m.group(2).strip())
                elif line.startswith("**") and acs:
                    on = False
        if not heading or not acs:      # written without the heading: its Given/When/Then items are criteria too
            for ac, text in given.items():
                acs.setdefault(ac, text)
            acs = dict(sorted(acs.items(), key=lambda kv: int(kv[0].rsplit(".", 1)[1])))
        out[sid] = {"title": head[len(sid):].lstrip(": ").strip(), "priority": pr.group(1) if pr else "?",
                    "traces": ids("fr", tr.group(1)) + ids("nfr", tr.group(1)) if tr else [], "acs": acs}
    return out


def is_must(story):
    """Must, or no priority written: what nobody ranked is not optional."""
    return story["priority"] == "?" or story["priority"].lower().startswith("must")


def requirements(feature):
    """{FR-001: {text, priority}, NFR-001: {...}} from the requirement tables, or from a list (`- FR-001 ...`) under a
    heading that says Requirements, Functional or Non-functional."""
    out, text = {}, read(os.path.join(feature, "inception", "requirements.md"))
    for part in re.split(r"(?m)^## ", text)[1:]:
        if re.search(r"(?i)requirement|functional", part.splitlines()[0]):
            for m in re.finditer(r"(?m)^[-*]\s+(?:\*\*)?(N?FR-\d+):?(?:\*\*)?:?\s+(.+(?:\n[ \t]+\S.*)*)", part):
                pr = re.search(r"\b(Must|Should|Could|Won't)\b", m.group(2))
                out.setdefault(m.group(1), {"text": " ".join(m.group(2).split()), "priority": pr.group(1) if pr else "?"})
    for r in table_rows(text, r"^N?FR-\d+$"):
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
    """Rows of the requirements' "Open questions" table that are not marked resolved, answered or closed. In the question
    itself the word counts only as a mark, starting a sentence: "has not accepted the terms?" is still open."""
    rows = table_rows(section(read(os.path.join(feature, "inception", "requirements.md")), "open questions"),
                      r"^(OQ|Q)-?[\d.]+")
    word = r"(resolved|answered|closed|accepted|deferred)\b"
    def closed(column, cell):
        if "question" not in column:
            return re.search(word, cell, re.I)
        marks = re.finditer(r"(?:^|[.?!]\s+|[-:(—]\s*|\*\*|~~)" + word, cell, re.I)
        return any(m.group(1)[0].isupper() for m in marks)
    return [r for r in rows if not any(closed(k, v) for k, v in r.items())]


def unvalidated(feature):
    """Ids of the assumptions (A-n, in a table or a list) that say nowhere that a person confirmed them."""
    part = section(read(os.path.join(feature, "inception", "requirements.md")), "assumptions")
    rows = {r_id: r.get("validated", "") for r in table_rows(part, r"^A-\d+$") for r_id in [next(iter(r.values()))]}
    for m in re.finditer(r"(?m)^[-*]\s+(?:\*\*)?(A-\d+)\b(.*(?:\n[ \t]+\S.*)*)", part):
        rows.setdefault(m.group(1), (re.search(r"(?i)[^.;(]*\b(?:validated|confirmed)\b[^.;)]*", m.group(2)) or [""])[0])
    return [i for i, said in rows.items() if not re.search(r"(?i)\b(yes|validated|confirmed|accepted)\b", said)
            or re.search(r"(?i)\b(not|un)\s*-?(validated|confirmed|accepted)\b", said)]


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


def runbooks(feature):
    """The runbook files: operations/runbooks/*.md, and operations/runbook*.md of a feature that needs only one or two."""
    at = os.path.join(feature, "operations")
    return sorted(glob.glob(os.path.join(at, "runbooks", "*.md")) + glob.glob(os.path.join(at, "runbook*.md")))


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


def test_case_rows(path):
    """The test case table(s) of a test-cases.md as written, one dict per TC row, keyed by the lower-cased header."""
    return table_rows(read(path), r"^TC-\d+")


def covered(row):
    """The AC and NFR ids a test case row says it proves, in its Covers or Proves column."""
    cov = row.get("covers") or row.get("proves") or ""
    return ids("ac", cov) + ids("nfr", cov)


def test_cases(feature):
    """[{id, covers: [AC and NFR ids], priority, type, level, auto, title}]"""
    return [{"id": r.get("id", ""), "covers": covered(r), "title": r.get("title") or r.get("case", ""),
             "priority": r.get("priority", "?"), "type": r.get("type", ""), "level": r.get("level", ""),
             "auto": r.get("auto", "")}
            for r in test_case_rows(os.path.join(feature, "qa", "test-cases.md"))]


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


SAME_STATUS = {"doing": "in-progress", "wip": "in-progress", "started": "in-progress", "ongoing": "in-progress", "active": "in-progress",
               "finished": "done", "complete": "done", "completed": "done", "built": "done", "open": "todo", "ready": "todo", "planned": "todo",
               "waiting": "blocked"}


def task_status(said):
    """todo, in-progress, done or blocked for the word in a task's Status cell; a word nobody knows is returned as written.
    Every reader asks here: one that took `doing` for `todo` offered a running task as the next one to start."""
    word = re.sub(r"[\s_]+", "-", (said or "").strip().strip("*`").lower()) or "todo"
    return SAME_STATUS.get(word, word)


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
                    "status": task_status(r.get("status")),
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


IN_ADVANCE = "in-advance"     # what gates() says of an approval that strict mode does not accept


def gates(feature, gate_log="gates.md", base=""):
    """The gate log as it counts, oldest first. In strict mode an approval given in advance is none: its decision reads
    `in-advance`, not `approved`, until a person approves. Every question "may this go on?" is asked of these rows.
    `base`: the branch a change will merge into, whose strict mode counts too."""
    rows = gate_rows(feature, gate_log)
    early = unread(rows)
    if early:
        import aidlc_config
        if aidlc_config.strict(base=base):
            for r in early:
                r["decision"] = IN_ADVANCE
    return rows


def why_not(rows, gate):
    """Why `gate` does not count as approved in the rows of gates(), or "" when it does."""
    if any(r["gate"] == gate and r["decision"].startswith("approved") for r in rows):
        return ""
    early = [r for r in rows if r["gate"] == gate and r["decision"] == IN_ADVANCE]
    return (f"approved in advance on {early[-1].get('date', '?')} by {early[-1].get('approver', '?')}, which strict mode does not accept: "
            "a named person decides on the evidence") if early else "not approved"


def gate_rows(feature, gate_log="gates.md"):
    """Every row of the gate log as it was written, oldest first: {gate, date, decision, approver, scope, evidence, notes}.
    For history and for checking the log itself; what counts today is gates()."""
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


def delegated(row):
    """An approval given in advance ("by standing delegation"): nobody read what it approves. It counts, except in strict mode
    (gates()). Read from the approver cell; in the notes only the plain words "no person read" count, since notes delegate other things too."""
    return (row.get("decision", "").startswith("approved") or row.get("decision") == IN_ADVANCE) and bool(
        re.search(r"(?i)\bby (a )?(standing )?delegation\b|\bstanding (delegation|approval)\b|\bby proxy\b", row.get("approver", ""))
        or re.search(r"(?i)\bno(body| person| one) (has )?read\b", row.get("notes", "")))


def unread(rows):
    """The delegated approvals no person has approved since: a later row for the same gate, with the same scope or for the
    whole feature, clears one."""
    def clears(late, row):
        scope = late.get("scope", "").strip().lower()
        return late["gate"] == row["gate"] and late["decision"].startswith("approved") and not delegated(late) and \
            (scope == row.get("scope", "").strip().lower() or scope in ("all", "whole feature"))
    return [r for i, r in enumerate(rows) if delegated(r) and not any(clears(x, r) for x in rows[i + 1:])]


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
