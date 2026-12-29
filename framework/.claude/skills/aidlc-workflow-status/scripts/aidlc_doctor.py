#!/usr/bin/env python3
"""Health check of the AI-DLC framework files and of the specs written with it.

Usage:
  aidlc_doctor.py [--scope framework|specs|all] [--root 003] [--format md|json]
  aidlc_doctor.py --sync-mirror        # copy skills_dir and agents_dir into every mirror_dirs entry

Framework checks: the mirror copies match, every skill the map names is installed (and the other
way round), SKILL.md front matter, script paths and persona names cited in the docs exist, rule
numbers cited exist, every `/aidlc...` command the docs tell a person to type is installed, the guard hook is registered and
present, every script compiles.
Specs checks: config, ADR numbering and index, the feature index, gate log rows, `Validated`
documents without an approved gate (R4), duplicate IDs, references to IDs that do not exist,
change requests and defects in a known state; gates approved by delegation, tasks done with no G3, and product
code on this branch that is in no lane (a warning; `[develop] lane = "fail"` or strict mode makes it an error).

ERROR means a rule of the framework is broken or a link points nowhere. WARN is worth a look.
Exit 1 on any ERROR. The doctor only reports: it never edits a spec, a status or the gate log.
"""
import argparse, filecmp, json, os, re, shutil, sys

import aidlc_config, aidlc_develop, aidlc_specs as S

IGNORE = {"__pycache__", ".DS_Store"}
OURS = os.path.splitext(__file__)[1]                   # the framework's scripts here: .py, or .mjs in the Node.js version
DECISIONS = ("approved", "approved-with-conditions", "rejected")
ADR_STATES = ("proposed", "accepted", "deprecated", "superseded", "rejected")
DEFECT_STATES = ("open", "in-progress", "fixed", "reopened", "closed", "accepted")
CR_STATES = ("proposed", "approved", "rejected", "built", "verified")
# Document -> the gate whose approval lets it say `Validated`.
GATED = [(("inception", "requirements.md"), "G1"), (("construction", "architecture.md"), "G2"),
         (("construction", "threat-model.md"), "G2"), (("qa", "test-plan.md"), "G2"), (("qa", "test-cases.md"), "G2"),
         (("construction", "tasks.md"), "G2"), (("qa", "release-readiness.md"), "G4"),
         (("operations", "deployment-plan.md"), "G5")]


class Report:
    def __init__(self):
        self.items = []

    def error(self, area, msg):
        self.items.append({"level": "ERROR", "area": area, "message": msg})

    def warn(self, area, msg):
        self.items.append({"level": "WARN", "area": area, "message": msg})


def tree(root):
    out = {}
    for base, sub, files in os.walk(root):
        sub[:] = [s for s in sub if s not in IGNORE]
        for f in files:
            if f not in IGNORE:
                p = os.path.join(base, f)
                out[os.path.relpath(p, root)] = p
    return out


def framework_pairs(cfg):
    """(source folder, mirror folder) for skills and agents in each mirror."""
    root = cfg["_repo_root"]
    for m in cfg["framework"]["mirror_dirs"]:
        for key in ("skills_dir", "agents_dir"):
            src = os.path.join(root, cfg["framework"][key])
            yield src, os.path.join(root, m, os.path.basename(src))


def check_framework(cfg, rep):
    root = cfg["_repo_root"]
    skills_dir, agents_dir = (os.path.join(root, cfg["framework"][k]) for k in ("skills_dir", "agents_dir"))
    older = aidlc_config.newer_framework(cfg)
    if older:
        rep.warn("framework", older)
    # 1. mirrors
    for src, dst in framework_pairs(cfg):
        a, b = tree(src), tree(dst)
        diff = sorted([k for k in a if k not in b] + [k for k in b if k not in a]
                      + [k for k in a if k in b and not filecmp.cmp(a[k], b[k], shallow=False)])
        if diff:
            rep.error("mirror", f"{os.path.relpath(dst, root)} differs from {os.path.relpath(src, root)} in {len(diff)} file(s): "
                      + ", ".join(diff[:6]) + (" ..." if len(diff) > 6 else "") + ". Run `aidlc_doctor.py --sync-mirror`")
    # 2. skills and the skill map
    installed = sorted(d for d in os.listdir(skills_dir) if os.path.isfile(os.path.join(skills_dir, d, "SKILL.md"))) \
        if os.path.isdir(skills_dir) else []
    here = os.path.dirname(os.path.abspath(__file__))
    fw_text = S.read(os.path.join(here, "..", "references", "framework.md"))
    map_text = S.read(os.path.join(here, "..", "references", "skill-map.md"))
    named = lambda text: set(re.findall(r"\b((?:aidlc|design-hub)-[a-z-]+[a-z])\b", text))
    agents = sorted(f[:-3] for f in os.listdir(agents_dir) if f.endswith(".md")) if os.path.isdir(agents_dir) else []
    # Slash commands (.claude/commands/aidlc*.md) are entry points a person types; the skill map lists them.
    commands_dir = os.path.join(os.path.dirname(skills_dir), "commands")
    commands = sorted(f[:-3] for f in os.listdir(commands_dir) if f.startswith("aidlc") and f.endswith(".md")) \
        if os.path.isdir(commands_dir) else []
    known = set(installed) | set(agents) | set(commands)
    ours = [s for s in installed if s.startswith(("aidlc-", "design-hub-"))]
    for s in ours:
        if s not in named(map_text):
            rep.warn("skill map", f"skill {s} is installed but not in skill-map.md")
        if s not in named(fw_text):
            rep.warn("framework", f"skill {s} is installed but framework.md never names it")
        head = S.read(os.path.join(skills_dir, s, "SKILL.md"))
        fm = re.match(r"---\n(.*?)\n---", head, re.S)
        name = re.search(r"(?m)^name:\s*(.+)$", fm.group(1)) if fm else None
        if not fm or not name or name.group(1).strip() != s:
            rep.error("skill", f"{s}/SKILL.md: front matter `name:` must be `{s}`")
        if fm and not re.search(r"(?m)^description:\s*\S", fm.group(1)):
            rep.error("skill", f"{s}/SKILL.md: no description, so nothing will trigger it")
    # 3. names and paths cited in the docs
    docs = {os.path.join(skills_dir, s, "SKILL.md"): s for s in ours}
    docs.update({os.path.join(agents_dir, a + ".md"): a for a in agents})
    docs[os.path.join(here, "..", "references", "framework.md")] = "framework.md"
    docs[os.path.join(here, "..", "references", "skill-map.md")] = "skill-map.md"
    docs.update({os.path.join(here, "..", "references", n): n for n in ("theory.md", "principles.md", "policy.md", "rules.md", "maturity.md", "capabilities.md")})
    docs.update({os.path.join(commands_dir, c + ".md"): f"/{c}" for c in commands})  # skills a command runs must exist
    rules = {int(n) for n in re.findall(r"(?m)^- \*\*R(\d+)\b", fw_text)}
    scripts = {os.path.basename(p) for p in tree(skills_dir).values() if p.endswith(OURS)}
    for path, label in docs.items():
        text = S.read(path)
        for n in sorted(named(text) - known):
            if n.endswith("-agent") or n in named(map_text) or re.search(rf"`{n}`", text):
                rep.error("reference", f"{label} names `{n}`, which is not an installed skill or persona")
        for rel in sorted(set(re.findall(r"\.claude/skills/([\w-]+/(?:scripts|references)/[\w.-]+\.\w+)", text))):
            if not os.path.isfile(os.path.join(skills_dir, rel)):
                rep.error("reference", f"{label} cites {rel}, which does not exist")
        for name in sorted(set(re.findall(rf"`(\w+\{OURS})\b", text))):
            if name not in scripts:
                rep.error("reference", f"{label} cites the script {name}, which no skill has")
        if rules:
            for n in sorted({int(x) for x in re.findall(r"\bR(\d{1,2})\b(?!-)", text)} - rules):
                if n <= 30:
                    rep.error("reference", f"{label} cites rule R{n}; the framework defines R1-R{max(rules)}")
            for m in re.findall(r"R1-R(\d+)", text):
                if int(m) != max(rules):
                    rep.warn("reference", f"{label} says rules R1-R{m}; the framework defines R1-R{max(rules)}")
    # rules.md explains the rules one by one, and quotes each as framework.md words it
    detail = S.read(os.path.join(here, "..", "references", "rules.md"))
    for n, title, wording in re.findall(r"(?m)^- \*\*R(\d+) ([^*]+?)\.\*\* (.+)$", fw_text) if detail else ():
        said = re.search(rf"(?m)^## R{n} {re.escape(title)}\n\n> (.+)$", detail)
        if not said:
            rep.error("reference", f"rules.md has no section `## R{n} {title}` that starts with the rule's wording")
        elif said.group(1).strip() != wording.strip():
            rep.error("reference", f"rules.md quotes R{n} differently from framework.md section 7: change both together")
    # 4. slash commands a person is told to type
    typed = dict(docs)
    typed.update({os.path.join(root, *p): "/".join(p) for p in (("docs", "aidlc", "COMMANDS.md"), ("docs", "aidlc", "README.md"),
                                                                 (".claude", "CLAUDE.md"))})
    if commands:
        for path, label in typed.items():
            for n in sorted(set(re.findall(r"`/(aidlc(?:-[a-z]+)*)(?=[\s`])", S.read(path))) - set(commands)):
                rep.error("reference", f"{label} tells people to type /{n}, which is not in {os.path.relpath(commands_dir, root)}")
    # 5. the guard hook
    claude = os.path.dirname(skills_dir)
    guard = os.path.join(claude, "hooks", "aidlc_guard.py")
    try:
        settings = json.loads(S.read(os.path.join(claude, "settings.json")) or "{}")
        entries = settings.get("hooks", {}).get("PreToolUse", [])
        on = any("aidlc_guard.py" in str(h.get("command", "")) for e in entries for h in e.get("hooks", []))
        if on and not os.path.isfile(guard):
            rep.error("guard", "settings.json loads hooks/aidlc_guard.py, which does not exist: nothing is guarded. Run the installer's `upgrade --restore`")
        elif on and settings.get("disableAllHooks"):
            rep.error("guard", "settings.json sets disableAllHooks: the guard does not run")
        elif os.path.isfile(guard) and not on:
            rep.warn("guard", "the guard is installed but not registered in settings.json: pushes, merges and gate-log edits by an agent are not stopped")
    except (ValueError, AttributeError, TypeError):
        rep.warn("guard", "settings.json could not be read, so the guard cannot be confirmed")
    # 6. scripts compile
    for rel, p in sorted(tree(skills_dir).items()):
        if p.endswith(OURS):
            try:
                compile(S.read(p), p, "exec")
            except SyntaxError as e:
                rep.error("script", f"{rel}: {e.msg} (line {e.lineno})")


def check_system(cfg, rep):
    for msg in aidlc_config.validate(cfg):
        rep.error("config", msg)
    root = aidlc_config.specs_root(cfg)
    adr = os.path.join(root, cfg["specs"]["adr_dir"])
    if os.path.isdir(adr):
        files = sorted(f for f in os.listdir(adr) if re.match(r"\d{4}-.*\.md$", f))
        seen = {}
        for f in files:
            if f[:4] in seen:
                rep.error("ADR", f"number {f[:4]} is used twice: {seen[f[:4]]} and {f}. An ADR-{f[:4]} reference is ambiguous; "
                          "the Architect decides which keeps the number")
            seen[f[:4]] = f
            m = re.search(r"(?mi)^Status:\s*([a-z]+)", S.read(os.path.join(adr, f)))
            if not m or m.group(1).lower() not in ADR_STATES:
                rep.error("ADR", f"{f}: Status must start with one of {', '.join(ADR_STATES)}")
        index = S.read(os.path.join(adr, "README.md"))
        for f in files:
            if index.count(f"({f})") > 1:
                rep.warn("ADR", f"{f} is in the ADR index twice; run `adr_new.py {os.path.relpath(adr)} --reindex`")
            if f not in index:
                rep.warn("ADR", f"{f} is not in the ADR index; run `adr_new.py {os.path.relpath(adr)} --reindex`")
    readme = S.read(os.path.join(root, "README.md"))
    for F in S.feature_folders(root):
        name = os.path.basename(F)
        if readme and f"({name}/)" not in readme:
            rep.warn("index", f"{name} has no row in the specs README feature table")
    for name in re.findall(r"\]\((\d{3}-[\w-]+)/\)", readme):
        if not os.path.isdir(os.path.join(root, name)):
            rep.error("index", f"the specs README lists {name}, which has no folder")
    rows = re.findall(r"(?m)^\|\s*\[\d{3}\]\((\d{3}-[\w-]+)/\)", readme)
    for name in sorted({r for r in rows if rows.count(r) > 1}):
        rep.error("index", f"{name} has more than one row in the specs README (a merge kept both); keep the newer one")
    nums = [os.path.basename(F)[:3] for F in S.feature_folders(root)]
    for n in sorted({n for n in nums if nums.count(n) > 1}):
        rep.error("index", f"feature number {n} is used by more than one folder")


def check_parallel(cfg, rep):
    """A number this checkout uses that another worktree or branch gave to something else."""
    specs = cfg["specs"]["root"]
    for what, rel, digits in (("feature", specs, 3), ("ADR", os.path.join(specs, cfg["specs"]["adr_dir"]), 4)):
        by_number = {}
        for name, where in aidlc_config.names_everywhere(rel, cfg).items():
            if re.match(rf"\d{{{digits}}}-", name):
                by_number.setdefault(name[:digits], {})[name] = where
        for n, names in sorted(by_number.items()):
            here = [x for x, where in names.items() if "here" in where]
            away = [f"{x} ({where[0]})" for x, where in names.items() if "here" not in where]
            if here and away:
                rep.warn("parallel", f"{what} {n} is {here[0]} here but also {', '.join(away)}; renumber the one not on main "
                         "before merging (`aidlc_config.py next`)")


def check_feature(F, cfg, rep):
    name = os.path.basename(os.path.normpath(F))
    J = lambda *x: os.path.join(F, *x)
    E = lambda msg: rep.error(name, msg)
    W = lambda msg: rep.warn(name, msg)
    log = J(cfg["specs"]["gate_log"])
    if not os.path.isfile(log):
        W(f"no {cfg['specs']['gate_log']}: gate decisions have nowhere to go")
    rows = S.gate_rows(F, cfg["specs"]["gate_log"])      # as written: a feature merged long ago must not turn the doctor red
    held = aidlc_config.strict(cfg) if S.unread(rows) else ""
    ok = {}
    for i, r in enumerate(rows, 1):
        where = f"gate log row {i} ({r['gate']})"
        if r["decision"] not in DECISIONS:
            E(f"{where}: decision '{r['decision']}' is not one of {', '.join(DECISIONS)}")
        if not re.match(r"\d{4}-\d{2}-\d{2}$", r.get("date", "")):
            E(f"{where}: date '{r.get('date', '')}' is not YYYY-MM-DD")
        who = r.get("approver", "").strip()
        if not who or who in ("-", "?", "TBD") or who.startswith("<") or re.search(r"(?i)\b(claude|the ai|assistant|orchestrator)\b", who):
            E(f"{where}: approver '{who}' is not a named person (R4)")
        if r["decision"] == "approved-with-conditions" and not r.get("notes", "").strip():
            W(f"{where}: approved with conditions, but Notes lists none")
        if r in S.unread(rows):
            W(f"{where}: approved by delegation: no person read it" + (f". Strict mode is on ({held}), so it does not count" if held else ""))
        if not r.get("evidence", "").strip():
            W(f"{where}: no evidence recorded")
        if r["decision"].startswith("approved"):
            ok.setdefault(r["gate"], r.get("date", ""))
    for later, earlier in (("G2", "G1"), ("G4", "G2"), ("G5", "G4")):
        if later in ok and earlier not in ok:
            E(f"{later} is approved but {earlier} never was: a gate was skipped (framework section 9)")
        elif later in ok and ok[later] < ok[earlier]:
            E(f"{later} ({ok[later]}) is dated before {earlier} ({ok[earlier]})")
    # Status lines against the gate log (R4)
    behind = {}
    for parts, gate in GATED:
        p, label = J(*parts), "/".join(parts)
        if not os.path.isfile(p):
            continue
        if not S.has_status_line(p):
            W(f"{label} has no `Status:` line")
        elif S.doc_state(p) == "validated" and gate not in ok:
            E(f"{label} says Validated, but the gate log has no approved {gate} (R4)")
        elif S.doc_state(p) == "draft" and gate in ok and parts[-1] != "tasks.md":
            behind.setdefault(gate, []).append(label)
    for gate, labels in sorted(behind.items()):      # one line a gate: a page of these hides the warning that matters
        W(f"{gate} was approved on {ok[gate]}, but {len(labels)} document(s) still say Draft; their owners set Validated: {', '.join(labels)}")
    # A document the readers cannot parse counts as empty everywhere else, so a coverage check would pass on it
    blind = [sid for sid, story in S.stories(F).items() if not story["acs"]]
    if blind:
        W(f"no acceptance criterion can be read in {', '.join(blind)} (a numbered list under **Acceptance criteria**, or items starting {blind[0]}.1)")
    listed = len(set(re.findall(r"(?m)^\|\s*(TC-\d+)", S.read(J("qa", "test-cases.md")))))
    cases = S.test_cases(F)
    if listed and not any(t["id"] for t in cases):
        W("qa/test-cases.md lists test cases, but none can be read: the table needs an ID column (see the test case template)")
    silent = [t["id"] for t in cases if t["id"] and not t["covers"]]
    if silent:
        W(f"qa/test-cases.md: {len(silent)} test case(s) name no criterion or NFR in a Covers or Proves column: {', '.join(silent[:8])}")
    said = set(re.findall(r"\bN?FR-\d+", S.read(J("inception", "requirements.md"))))
    if said and not S.requirements(F):
        W(f"inception/requirements.md names {len(said)} FR and NFR ids, but none can be read: a table, or `- FR-001 ...` under a Requirements or Functional heading")
    # IDs: duplicates and references to nothing
    st, req, un = S.stories(F), S.requirements(F), S.units(F)
    acs = {ac for d in st.values() for ac in d["acs"]}
    if aidlc_develop.is_fast(F):
        acs |= set(aidlc_develop.ticket(F, aidlc_develop.FAST_TASK)["criteria"])
    text = S.read(J("inception", "user-stories.md"))
    heads = re.findall(r"(?m)^##\s+(US-\d+)", text)
    for d in sorted({h for h in heads if heads.count(h) > 1}):
        E(f"story {d} is defined twice")
    for sid, d in st.items():
        for ref in d["traces"]:
            if req and ref not in req:
                E(f"{sid} traces to {ref}, which is not in requirements.md")
    for u, d in un.items():
        for ref in d["stories"]:
            if st and ref not in st:
                E(f"{u} lists {ref}, which is not in user-stories.md")
    tcs = S.test_cases(F)
    tc_ids = [t["id"] for t in tcs]
    for d in sorted({t for t in tc_ids if tc_ids.count(t) > 1}):
        E(f"test case {d} is defined twice")
    for t in tcs:
        for ref in t["covers"]:
            if ref not in acs and ref not in req:
                E(f"{t['id']} covers {ref}, which does not exist")
    tasks = S.tasks(F)
    t_ids = [t["id"] for t in tasks]
    for d in sorted({t for t in t_ids if t_ids.count(t) > 1}):
        E(f"task {d} is defined twice")
    n_done = sum(t["status"] == "done" for t in tasks)
    if n_done and not any(r["gate"] == "G3" and r["decision"].startswith("approved") for r in rows):
        W(f"{n_done} task(s) are done, but no approved G3 is recorded: nobody is on record as having reviewed the code (R6)")
    code = aidlc_develop.built(F, cfg)
    if code and not n_done and not {r["gate"] for r in rows if r["decision"].startswith("approved")} & {"G2", "G3"}:
        W(f"its code is in {len(code)} commit(s) ({', '.join(c['sha'] for c in code[:3])}), but no G2 or G3 is approved and no task is done: "
          "`aidlc_gate.py all` puts the open gates on one page")
    for t in tasks:
        for ref in t["stories"] + t["nfrs"]:
            if ref not in st and ref not in req:
                E(f"{t['id']} cites {ref}, which does not exist")
        for ref in t["depends"]:
            if ref not in t_ids:
                E(f"{t['id']} depends on {ref}, which does not exist")
        if t["status"] not in ("todo", "in-progress", "done", "blocked"):
            W(f"{t['id']}: status '{t['status']}' is not todo, in-progress, done or blocked")
    res = S.results(F)
    ghost = sorted(k for k in res if tc_ids and k not in tc_ids)
    if ghost:
        E(f"results.csv has results for unknown test cases: {', '.join(ghost[:8])}")
    defs = S.defects(F)
    d_ids = [d["id"] for d in defs]
    for d in sorted({x for x in d_ids if d_ids.count(x) > 1}):
        E(f"defect {d} is logged twice")
    for d in defs:
        if d["status"] not in DEFECT_STATES:
            E(f"{d['id']}: status '{d['status']}' is not one of {', '.join(DEFECT_STATES)}")
        for ref in d["tcs"]:
            if tc_ids and ref not in tc_ids:
                E(f"{d['id']} names {ref}, which is not a test case")
        for ref in d["acs"]:
            if ref not in acs:
                E(f"{d['id']} names {ref}, which is not an acceptance criterion")
        if d["status"] == "accepted" and not re.search(r"(?mi)accepted\W.*\bby\b|\|\s*accepted\s*\|\s*\S", S.read(d["file"])):
            W(f"{d['id']} is accepted, but the file does not say by whom (R4)")
    seen = set()
    for r in S.change_requests(F):
        cr = r.get("cr", "")
        if cr in seen:
            E(f"change request {cr} is logged twice")
        seen.add(cr)
        words = [w for w in re.findall(r"[a-z]+", r.get("status", "").lower()) if w in CR_STATES]
        by = r.get("approved by", "").strip()
        if not words:
            E(f"{cr}: status '{r.get('status', '')}' has none of {', '.join(CR_STATES)}")
        elif words != ["proposed"] and (not by or by in ("-", "?", "TBD") or by.startswith("<")):
            E(f"{cr}: {r.get('status')}, but nobody is named in Approved by (R4)")
        if "G2" not in ok:
            W(f"{cr}: a change request before G2; the spec is not frozen yet, a plain edit by the owner is enough")
    scr = S.screens(F)
    for sid, d in scr.items():
        for ref in d["acs"]:
            if acs and ref not in acs:
                E(f"{sid} cites {ref}, which is not an acceptance criterion")


def sync_mirror(cfg):
    n = 0
    for src, dst in framework_pairs(cfg):
        if os.path.isdir(dst):
            shutil.rmtree(dst)
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns(*IGNORE))
        n += 1
        print(f"copied {os.path.relpath(src, cfg['_repo_root'])} -> {os.path.relpath(dst, cfg['_repo_root'])}")
    print("mirrors are in sync" if n else "framework.mirror_dirs is empty: nothing to copy")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scope", default="all", choices=["framework", "specs", "all"])
    ap.add_argument("--root", help="specs scope: one feature (folder, number or name). Default: every feature")
    ap.add_argument("--sync-mirror", action="store_true")
    ap.add_argument("--format", default="md", choices=["md", "json"])
    a = ap.parse_args()
    cfg = aidlc_config.load()
    if a.sync_mirror:
        return sync_mirror(cfg)
    rep = Report()
    if a.scope in ("framework", "all"):
        check_framework(cfg, rep)
    if a.scope in ("specs", "all"):
        root = aidlc_config.specs_root(cfg)
        check_system(cfg, rep)
        check_parallel(cfg, rep)
        feats = [S.resolve_feature(a.root, root)] if a.root else S.feature_folders(root)
        unfiled = aidlc_develop.lane_summary(cfg)
        if unfiled:
            (rep.error if aidlc_develop.lane_blocks(cfg) else rep.warn)("lane", unfiled)
        for F in feats:
            if not F:
                sys.exit(f"no feature folder matches '{a.root}'")
            check_feature(F, cfg, rep)
    errors = [i for i in rep.items if i["level"] == "ERROR"]
    warns = [i for i in rep.items if i["level"] == "WARN"]
    if a.format == "json":
        print(json.dumps({"errors": errors, "warnings": warns}, indent=2))
    else:
        print(f"# AI-DLC doctor (scope: {a.scope})\n")
        for title, items in (("Errors", errors), ("Warnings", warns)):
            print(f"## {title}\n")
            print("\n".join(f"- **{i['area']}**: {i['message']}" for i in items) or "- None")
            print()
        print(f"Result: {'FAIL' if errors else 'PASS'} ({len(errors)} error(s), {len(warns)} warning(s))")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
