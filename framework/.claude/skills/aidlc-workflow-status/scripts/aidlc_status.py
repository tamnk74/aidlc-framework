#!/usr/bin/env python3
"""Scan a feature's spec folder and report AI-DLC status by phase and gate, plus the next step.

Usage: aidlc_status.py [--root aidlc/specs/NNN-slug] [--format md|json]
       aidlc_status.py [--root aidlc/specs]      # overview: one line per feature folder
       aidlc_status.py --worktrees               # the same for every git worktree, with the decisions waiting for a person

Phases follow the framework (references/framework.md): 1 Analyze, 2 Ideate, 3 Develop, 4 Launch,
5 Curate. Gates G1-G5 are read from the feature's gates.md. ADRs are read from the feature's
construction/adr/ if it has one, otherwise from the shared system/adr/ next to the feature folders.
Script results are evidence, not approval.
"""
import argparse, concurrent.futures, glob, json, os, re, subprocess, sys

import aidlc_develop
import aidlc_config  # project config: aidlc/config.toml (same folder)
import aidlc_planning, aidlc_product
import aidlc_specs as S  # shared readers (owners' n/a notes)

FEATURE_DIR = re.compile(r"^\d{3}-")


adr_dir = aidlc_config.adr_dir


def every_worktree(cfg):
    """One folder per feature across all worktrees. The branch named after the feature has its newest state;
    otherwise the copy in this checkout counts, then any other."""
    here = cfg["_repo_root"]
    trees = S.worktrees(here)
    found = {}
    for tree in [here, *trees]:
        for F in S.feature_folders(os.path.join(tree, cfg["specs"]["root"])):
            name = os.path.basename(F)
            own = re.search(rf"(?<!\d){name[:3]}-", trees.get(tree, "")) is not None
            if name not in found or (own and not found[name][1]):
                found[name] = (F, own, tree)
    return [(F, os.path.basename(tree)) for _, (F, _, tree) in sorted(found.items())]


def built_step(n):
    """What comes next for a feature whose code is committed while no spec was approved: not a fresh requirements step."""
    return {"phase": "Built", "step": "a person reviews what was built", "state": f"{n} commit(s), no G2", "detail": "", "skill": "aidlc-workflow-status (gate)",
            "role": "human", "approver": "the approvers of G1 to G4", "optional": False, "covered_by": None}


def product_lines(cfg=None):
    """What stands above the features: the open planning rounds, then each initiative."""
    cfg = cfg or aidlc_config.load()
    return aidlc_planning.summary(cfg) + aidlc_product.summary(cfg)


def product_level(lines):
    """Prints the level above the features: planning rounds, market research, PRD, epics, and what comes next for each."""
    if lines:
        print("\nProduct level (what the features come from):\n" + "\n".join(f"- {x}" for x in lines))


def overview(folders, fmt, title):
    """One line per NNN-slug feature folder: furthest approved gate and next step.
    `folders` is [(feature folder, worktree name or "")]."""
    rows = []
    scan = lambda f: subprocess.run([sys.executable, os.path.abspath(__file__), "--root", f[0], "--format", "json", "--in-overview"],
                                    capture_output=True, text=True).stdout
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:  # a few at a time: other work shares the machine
        here = aidlc_config.load()
        lanes = [pool.submit(f, here) for f in (aidlc_develop.lane_summary, aidlc_develop.merged_summary)]
        for repo in {aidlc_config.load(f)["_repo_root"]: f for f, _ in folders}.values():      # one per worktree, kept for the rows below
            pool.submit(aidlc_develop.built, repo, aidlc_config.load(repo))
        scans = list(pool.map(scan, folders))
        unfiled, merged = (x.result() for x in lanes)
    for (folder, tree), out in zip(folders, scans):
        name = os.path.basename(folder)
        data = json.loads(out or "{}")
        gates_done = [s["step"].split()[0] for s in data.get("steps", [])
                      if s["phase"] == "Gate" and s["state"] == "validated"]
        nxt = data.get("next")
        cfg = aidlc_config.load(folder)
        code = [] if data.get("lane") == "fast" else aidlc_develop.built(folder, cfg)
        if code and (not gates_done or gates_done[-1] == "G1") and nxt and (
                nxt["phase"] in ("1 Analyze", "2 Ideate", "3 Develop") or nxt["state"] == S.IN_ADVANCE):
            nxt = built_step(len(code))
        rows.append({"drift": data.get("task_drift", []), "feature": name, "worktree": tree, "built_early": aidlc_develop.built_early(folder, cfg), "last_gate": gates_done[-1] if gates_done else "none",
                     "next": f"{nxt['phase']} / {nxt['step']} ({nxt['state']})" if nxt else "done",
                     "stale": data.get("stale", [])})
    if fmt == "json":
        print(json.dumps({"features": rows, "product": product_lines(here)}, indent=2))
        return
    trees = any(r["worktree"] for r in rows)
    print(f"# AI-DLC features ({title})\n\n| Feature |" + (" Worktree |" if trees else "")
          + " Furthest gate approved | Next step | Stale |\n|---|---|---|---|" + ("---|" if trees else ""))
    for r in rows:
        print(f"| {r['feature']} |" + (f" {r['worktree']} |" if trees else "")
              + f" {r['last_gate']} | {r['next']} | {'; '.join(r['stale'])} |")
    why = {}
    for r in rows:
        if r["built_early"]:
            why.setdefault(re.sub(r"\d+ commit\(s\)", "commits", r["built_early"]), []).append(r["feature"][:3])
    if why:
        print("\nBuilt before Spec Freeze (R1): " + "; ".join(f"{', '.join(n)} ({w})" for w, n in why.items()) + ".")
    behind = [f"{r['feature'][:3]} ({', '.join(d.split()[0] for d in r['drift'])})" for r in rows if r["drift"]]
    if behind:
        print(f"\nTasks still todo that a commit names: {'; '.join(behind)}. The Developer confirms and sets the status (tasks_tool.py status).")
    waiting = [r["feature"][:3] for r in rows if r["next"].startswith(("Gate /", "Built /"))]
    if waiting:
        print(f"\nWaiting for a person's decision: {', '.join(waiting)}. One pack for all open gates of a feature, "
              "run in its worktree: aidlc_gate.py all --root NNN")
    if unfiled:
        print(f"\nThis branch: {unfiled}.")
    if merged:
        print(f"\nAlready on the default branch: {merged}.")
    product_level(product_lines(here))
    print("\nDetail: aidlc_status.py --root <NNN or feature folder>")

APPROVERS = {
    "G1": "Product Owner",
    "G2": "Architect + PO + QA lead (+ Design lead if UI)",
    "G3": "a developer who did not write the change",
    "G4": "PO + QA lead",
    "G5": "release approver",
}
GATE_NAMES = {"G1": "Requirements Signoff", "G2": "Spec Freeze", "G3": "Code Review",
              "G4": "Release Readiness", "G5": "Deployment Approval"}


def exists(p):
    return os.path.exists(p)


def read(p):
    return open(p, encoding="utf-8", errors="ignore").read() if exists(p) else ""


def doc_state(p):
    if not exists(p):
        return "missing"
    m = re.search(r"(?mi)^Status:\s*([A-Za-z]+)", read(p))
    return "validated" if m and m.group(1).lower().startswith("valid") else "draft"


def mtime(p):
    return os.path.getmtime(p) if exists(p) else 0


table_rows = S.table_rows


def tasks_progress(p):
    if not exists(p):
        return None
    rows = [r for r in table_rows(read(p), r"^T-\w+") if "depends" in r or "depends on" in r or "est" in r]
    H = {"S": 4, "M": 8, "L": 16, "XL": 32}

    def hrs(e):
        e = e.strip().upper()
        m = re.match(r"^([\d.]+)", e)
        return H.get(e, float(m.group(1)) if m else 0)

    st = lambda r: S.task_status(r.get("status"))
    tot = sum(hrs(r.get("est", "")) for r in rows)
    done = sum(hrs(r.get("est", "")) for r in rows if st(r) == "done")
    return {"tasks": len(rows), "done": sum(1 for r in rows if st(r) == "done"),
            "blocked": sum(1 for r in rows if st(r) == "blocked"),
            "started": sum(1 for r in rows if st(r) in ("in-progress", "done")),
            "done_hours": done, "total_hours": tot, "pct": round(100 * done / tot) if tot else
            round(100 * sum(st(r) == "done" for r in rows) / max(len(rows), 1))}  # no estimates: count tasks


def gates(path):
    """Latest decision per gate, plus all rows (for G3 counting and conditions)."""
    rows = S.gates(os.path.dirname(path) or ".", os.path.basename(path))
    latest = {}
    for r in rows:
        latest[r.get("gate", "")[:2]] = r
    return latest, rows


def fast_status(R, fmt, latest, gate_rows):
    """The fast lane: one page, one approval for G1 and G2, the code, G3."""
    ok = lambda g: latest.get(g, {}).get("decision", "").lower().startswith("approved")
    num = os.path.basename(os.path.normpath(R))[:3]
    ev = lambda k: exists(os.path.join(R, "construction", "evidence", f"T-001-{k}.json"))
    said = lambda g: "not recorded in gates.md" if g not in latest else S.why_not(gate_rows, g) if latest[g]["decision"] == S.IN_ADVANCE else \
        f"{latest[g].get('decision', '')} by {latest[g].get('approver', '?')} on {latest[g].get('date', '?')}"
    both = ok("G1") and ok("G2")
    S_ = lambda phase, name, state, detail, skill, role, who="": {"phase": phase, "step": name, "state": state, "detail": detail, "skill": skill,
                                                                 "role": role, "approver": who, "optional": False, "covered_by": None}
    built = ev("green")
    steps = [S_("Fast lane", "Change page", "validated" if both else "draft", "change.md", "aidlc-fast-lane", "Developer", "one named person")]
    how = lambda g: "validated" if ok(g) else S.IN_ADVANCE if latest.get(g, {}).get("decision") == S.IN_ADVANCE else "missing"
    steps += [S_("Gate", f"{g} {GATE_NAMES[g]}", how(g), said(g), "aidlc-workflow-status (gate)", "human", "one named person, for both") for g in ("G1", "G2")]
    steps.append(S_("3 Develop", "Tests, code, pre-review", "validated" if built else ("draft" if ev("red") else "missing"), "green run recorded" if built else "", "aidlc-fast-lane", "Developer"))
    steps.append(S_("Gate", f"G3 {GATE_NAMES['G3']}", how("G3"), said("G3"), "aidlc-workflow-status (gate)", "human", APPROVERS["G3"]))
    nxt = next((s for s in steps if s["state"] != "validated"), None)
    if fmt == "json":
        print(json.dumps({"steps": steps, "stale": [], "task_drift": [], "next": nxt, "lane": "fast"}, indent=2))
        return
    print(f"# AI-DLC status ({R}), fast lane\n\n| Phase | Step | State | Detail | Skill | Role | Approves |\n|---|---|---|---|---|---|---|")
    for s in steps:
        print(f"| {s['phase']} | {s['step']} | {s['state']} | {s['detail']} | {s['skill']} | {s['role']} | {s['approver']} |")
    print()
    if not nxt:
        print("Next step: the owner asks for the merge. It ships with the next release (G5 when it is deployed).")
    elif nxt["phase"] == "Gate" and nxt["step"].startswith("G3"):
        print(f"Next step: {nxt['step']}. Type /aidlc-gate G3 {num} T-001. Approved by: {nxt['approver']}.")
    else:
        print(f"Next step: {nxt['step']} ({nxt['state']}). Type /aidlc-fast {num}.")
    print("(Script results are evidence; only rows in gates.md are approvals.)")


def spike_status(R, fmt):
    """The Spike lane: a folder with spikes and no requirements. It ends with the answers: nothing ships, so it has no gate."""
    rows = table_rows(read(os.path.join(R, "construction", "spikes.md")), r"^SPK-\d+$")
    over = lambda r: r.get("status", "").strip().lower() in ("answered", "inconclusive", "dropped")
    steps = [{"phase": "Spike", "step": r.get("id", "?"), "state": "validated" if over(r) else "draft", "detail": f"{r.get('status', '?')}: {r.get('question', '')}",
              "skill": "aidlc-spike", "role": r.get("owner", ""), "approver": "", "optional": False, "covered_by": None} for r in rows]
    nxt = next((s for s in steps if s["state"] != "validated"), None)
    if not rows:
        nxt = {"phase": "Spike", "step": "Write the question", "state": "missing"}
    if fmt == "json":
        print(json.dumps({"steps": steps, "stale": [], "task_drift": [], "next": nxt, "lane": "spike"}, indent=2))
        return
    num = os.path.basename(os.path.normpath(R))[:3]
    print(f"# AI-DLC status ({R}), Spike lane\n\n| Spike | Status and question | Owner | Result |\n|---|---|---|---|")
    for r in rows:
        print(f"| {r.get('id', '')} | {r.get('status', '')}: {r.get('question', '')} | {r.get('owner', '')} | {r.get('result', '')} |")
    print(f"\nNext step: {nxt['step']} ({nxt['state']}). Type /aidlc-spike {num}." if nxt else
          f"\nDone: every question has its answer. An answer that lasts becomes an ADR. To build on it, type /aidlc-analyze {num}: requirements make it a feature.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=aidlc_config.specs_root(),
                    help="specs.root from aidlc/config.toml (overview) or one feature folder")
    ap.add_argument("--worktrees", action="store_true", help="overview of the features in every git worktree")
    ap.add_argument("--format", default="md", choices=["md", "json"])
    ap.add_argument("--in-overview", action="store_true", help=argparse.SUPPRESS)  # the overview reads the commits once, for all
    a = ap.parse_args()
    older = aidlc_config.newer_framework(aidlc_config.load()) if a.format == "md" and not a.in_overview else ""
    if older:
        print(f"Note: {older}.\n")
    if a.worktrees:
        overview(every_worktree(aidlc_config.load()), a.format, "every worktree")
        return
    above = product_lines() if a.root == aidlc_config.specs_root() and not S.feature_folders(a.root) else []
    if above:       # a product was described, and no feature of it has started: the specs folder is not a feature
        if a.format == "json":
            print(json.dumps({"features": [], "product": above}, indent=2))
        else:
            print("# AI-DLC features\n\nNo feature has started.")
            product_level(above)
        return
    R = a.root if os.path.isdir(a.root) else (S.resolve_feature(a.root, aidlc_config.specs_root()) or a.root)
    if not os.path.isdir(R):
        msg = f"No {R} folder found. Start Phase 1 Analyze with aidlc-requirements-analysis: describe the business intent."
        print(json.dumps({"steps": [], "next": None, "message": msg}) if a.format == "json" else msg)
        return
    if not exists(os.path.join(R, "gates.md")) and not exists(os.path.join(R, "inception")) and \
            any(FEATURE_DIR.match(d) for d in os.listdir(R)):
        overview([(F, "") for F in S.feature_folders(R)], a.format, R)
        return
    J = lambda *p: os.path.join(R, *p)
    steps = []
    latest, gate_rows = gates(J("gates.md"))

    cover = {"1 Analyze": "G1", "2 Ideate": "G2", "4 Launch": "G4"}  # gate that approves a phase's drafts
    OPS = ("Observability and SLOs", "Runbooks and incident process", "Deployment plan")

    def step(phase, name, state, detail, skill, role, approver="", optional=False):
        g = "G5" if name in OPS else cover.get(phase)
        steps.append({"phase": phase, "step": name, "state": state, "detail": detail, "skill": skill,
                      "role": role, "approver": approver, "optional": optional, "covered_by": g})

    def gate(g, optional=False, detail=""):
        r = latest.get(g)
        dec = (r or {}).get("decision", "").lower()
        state = "validated" if dec.startswith("approved") else S.IN_ADVANCE if dec == S.IN_ADVANCE else ("draft" if r else "missing")
        d = f"{dec} by {r.get('approver', '?')} on {r.get('date', '?')}" if r else "not recorded in gates.md"
        if dec == S.IN_ADVANCE:
            d = S.why_not(gate_rows, g) or d
        if dec == "approved-with-conditions" and r.get("notes"):
            d += f" (conditions: {r['notes']})"
        step(f"Gate", f"{g} {GATE_NAMES[g]}", state, detail or d, "aidlc-workflow-status (gate)", "human",
             APPROVERS[g], optional)

    if aidlc_develop.is_fast(R):
        fast_status(R, a.format, latest, gate_rows)
        return
    if exists(J("construction", "spikes.md")) and not exists(J("inception", "requirements.md")):
        spike_status(R, a.format)
        return

    # ---- Phase 1 Analyze
    P = "1 Analyze"
    req, st, uw = J("inception", "requirements.md"), J("inception", "user-stories.md"), J("inception", "units-of-work.md")
    stories_txt = read(st)
    n_us = len(re.findall(r"(?m)^##\s+US-\d+", stories_txt))
    n_uow = len(re.findall(r"(?m)^##\s+UOW-\d+", read(uw)))
    n_fr = len(set(re.findall(r"\bFR-\d+", read(req))))
    n_nfr = len(set(re.findall(r"NFR-\d+", read(req))))
    g1_done = latest.get("G1", {}).get("decision", "").lower().startswith("approved")
    src, ex = J("inception", "sources.md"), J("inception", "extracted.md")
    n_src = len(set(re.findall(r"(?m)^\|\s*(SRC-\d+)", read(src))))
    ex_rows = re.findall(r"(?m)^\|\s*EX-\d+\s*\|.*$", read(ex))
    n_pending = sum(1 for r in ex_rows if re.search(r"(?i)\|\s*pending\s*\|\s*$", r))
    step(P, "Sources and extracted statements", "missing" if not exists(ex) else doc_state(src),
         f"{n_src} sources, {len(ex_rows)} statements, {n_pending} pending", "aidlc-requirements-extraction", "Analyst",
         "Product Owner", optional=True)
    n_th = len(set(re.findall(r"(?m)^\|\s*(TH-\d+)", read(J("inception", "research-synthesis.md")))))
    step(P, "Research synthesis", doc_state(J("inception", "research-synthesis.md")), f"{n_th} themes",
         "aidlc-research-synthesis", "Analyst", "Product Owner", optional=n_src < 2 or g1_done)
    step(P, "Requirements (FR, NFR)", doc_state(req), f"{n_fr} FR, {n_nfr} NFR", "aidlc-requirements-analysis",
         "Analyst", "Product Owner")
    n_rk = len(set(re.findall(r"(?m)^\|\s*(RK-\d+)", read(req))))
    step(P, "Risks, dependencies and blockers", "missing" if not n_rk else doc_state(req), f"{n_rk} risks",
         "aidlc-risk-identification", "Analyst", "Product Owner", optional=g1_done)
    gap = J("inception", "gap-analysis.md")
    n_gap = len(set(re.findall(r"(?m)^\|\s*(GAP-\d+)", read(gap))))
    step(P, "Gaps and questions before design", doc_state(gap), f"{n_gap} gaps",
         "aidlc-gap-analysis, aidlc-question-sweep", "Analyst", "Product Owner", optional=g1_done)
    val = J("inception", "validation.md")
    n_dec = len(set(re.findall(r"(?m)^\|\s*(DEC-\d+)", read(val))))
    step(P, "Human review and stakeholder validation", doc_state(val), f"{n_dec} decisions",
         "aidlc-stakeholder-validation", "Analyst", "Product Owner", optional=g1_done)
    step(P, "User stories and units of work", "missing" if not (exists(st) and exists(uw)) else doc_state(req),
         f"{n_us} stories, {n_uow} units", "aidlc-requirements-analysis", "Analyst", "Product Owner")
    step(P, "Requirements brief", doc_state(J("inception", "requirements-brief.md")), "", "aidlc-requirements-brief",
         "Analyst", "Product Owner", optional=g1_done)
    gate("G1")

    # ---- Phase 2 Ideate
    P = "2 Ideate"
    has_ui = exists(J("design"))
    step(P, "Design brief", doc_state(J("design", "design-brief.md")), "", "aidlc-design-brief", "Designer", "Design lead", not has_ui)
    vd = J("design", "visual-direction.md")
    vds = "missing" if not exists(vd) else ("validated" if re.search(r"(?mi)^Status:\s*(decided|validated)", read(vd)) else "draft")
    step(P, "Visual direction (no design system yet)", vds, "", "aidlc-visual-direction", "Designer", "Design lead", True)
    scr = glob.glob(J("design", "screens", "**", "SCR-*.md"), recursive=True)
    step(P, "Flows and screen specs", "missing" if not scr else doc_state(J("design", "flows.md")), f"{len(scr)} screen specs",
         "aidlc-screen-specs", "Designer", "Design lead", not has_ui)
    html = [f for f in glob.glob(J("design", "html", "*.html")) if not f.endswith("index.html")]
    tr = read(J("design", "traceability.md"))
    trs = "validated" if re.search(r"Result:\s*PASS", tr) else ("draft" if tr else "missing")
    step(P, "HTML designs", "missing" if not html else ("validated" if trs == "validated" else "draft"),
         f"{len(html)} screens", "aidlc-html-design", "Designer", "Design lead", not has_ui)
    crit = J("design", "critique.md")
    crows = S.table_rows(read(crit), r"^DC-\d+$")
    undecided = sum(1 for r in crows if r.get("decision", "").strip().lower() in ("", "open", "fix"))
    step(P, "Design critique", "missing" if not exists(crit) else ("draft" if undecided else "validated"),
         f"{len(crows)} findings, {undecided} undecided" if exists(crit) else "", "aidlc-design-critique", "Designer", "Design lead", True)
    step(P, "Design traceability", trs, "Result: PASS" if trs == "validated" else ("Result: FAIL" if tr else "not run"),
         "aidlc-design-traceability", "Designer", "Design lead", not has_ui)
    arch, note = J("construction", "architecture.md"), J("construction", "design-note.md")
    by_note = not exists(arch) and exists(note)      # enough when the system's shape does not change, as the G2 pack says
    step(P, "Architecture", doc_state(note if by_note else arch), "design-note.md" if by_note else "", "aidlc-architecture-design", "Architect", "Architect")
    adrs = glob.glob(os.path.join(adr_dir(R), "[0-9][0-9][0-9][0-9]-*.md"))
    prop = sum(1 for f in adrs if re.search(r"(?mi)^Status:\s*proposed", read(f)))
    # A design note says for each decision whether it needs an ADR. When none does, or G2 has been approved on what is there,
    # a missing one is not what comes next.
    wants_adr = any(r.get("adr needed", "").strip().lower().startswith("yes") for r in S.table_rows(read(note), r"^D-\d+$"))
    no_adr = (by_note and not wants_adr) or latest.get("G2", {}).get("decision", "").lower().startswith("approved")
    step(P, "Decision records (ADR)", "missing" if not adrs else ("draft" if prop else "validated"),
         f"{len(adrs)} ADRs, {prop} proposed" + ("; no decision of the design note needs one" if by_note and not wants_adr and not adrs else ""),
         "aidlc-adr-records", "Architect", "Architect", optional=no_adr and not adrs)
    oas = glob.glob(J("construction", "*", "openapi.y*ml"))
    protos = glob.glob(J("construction", "*", "*.proto"))
    dms = glob.glob(J("construction", "*", "domain-model.md"))
    # Validated only when every unit that needs one has a domain model and each says Status: Validated.
    # A unit the Architect marked "no API" / "no unit design" (an ops or docs unit) needs none.
    no_design = len(S.not_applicable(R)["units"])
    need = max((n_uow or 0) - no_design, 0)
    n_val = sum(1 for f in dms if doc_state(f) == "validated")
    ud = "missing" if not dms else ("validated" if need and n_val >= need else "draft")
    contracts = ", ".join(x for x in (f"{len(oas)} OpenAPI" if oas else "", f"{len(protos)} proto" if protos else "") if x) or "no contracts"
    step(P, "Unit design (domain + API)", ud,
         f"{len(dms)} of {need or '?'} units" + (f" (+{no_design} need none)" if no_design else "")
         + f", {n_val} validated, {contracts}",
         "aidlc-domain-api-design", "Architect", "Architect")
    tm = J("construction", "threat-model.md")
    n_tm = len(set(re.findall(r"(?m)^\|\s*(TM-\d+)", read(tm))))
    n_tm_open = len(re.findall(r"(?mi)^\|\s*TM-\d+.*\|\s*open\s*\|\s*$", read(tm)))
    step(P, "Threat model", doc_state(tm), f"{n_tm} threats, {n_tm_open} open" if n_tm else "", "aidlc-threat-model",
         "Architect", "Architect", True)
    tp_ = J("qa", "test-plan.md")
    step(P, "Test strategy", doc_state(tp_), "", "aidlc-test-strategy", "QA", "QA lead + PO")
    tcf = J("qa", "test-cases.md")
    n_tc = len(set(re.findall(r"(?m)^\|\s*(TC-\d+)", read(tcf))))
    step(P, "Test cases from ACs", "missing" if not n_tc else doc_state(tcf), f"{n_tc} cases", "aidlc-test-case-design",
         "QA", "QA lead")
    tasks = J("construction", "tasks.md")
    prog = tasks_progress(tasks)
    step(P, "Task breakdown (bolts)", "missing" if not prog else doc_state(tasks), f"{prog['tasks']} tasks" if prog else "",
         "aidlc-task-breakdown", "Architect + Developer", "Architect + team")
    gate("G2")

    # ---- Phase 3 Develop
    P = "3 Develop"
    if prog and prog["tasks"]:
        ist = "validated" if prog["done"] == prog["tasks"] else ("draft" if prog["started"] else "missing")
        idt = (f"{prog['done']}/{prog['tasks']} tasks done, {prog['pct']}% of effort "
               f"({prog['done_hours']:g}/{prog['total_hours']:g}h)" + (f", {prog['blocked']} blocked" if prog["blocked"] else ""))
    else:
        ist, idt = "missing", ""
    step(P, "Implementation (TDD, review, delivery)", ist, idt, "aidlc-task-implementation", "Developer", "")
    # Task drift: a task still `todo` while a commit on the main branch names it. Status is the Developer's
    # to set; this only points at the mismatch (a hint, so it never changes a step's state).
    drift = []
    if prog and prog["tasks"]:
        branch = aidlc_config.load(R)["project"].get("default_branch") or "main"
        named = S.task_commits(R, branch)
        drift = [f"{t['id']} ({', '.join(named[t['id']][:3])})" for t in S.tasks(R)
                 if t["status"] == "todo" and t["id"] in named]
    n_g3 = sum(1 for r in gate_rows if r.get("gate", "").startswith("G3") and r.get("decision", "").lower().startswith("approved"))
    # One G3 per change, so it is no single step; but with every task done and none recorded, it is what comes next.
    unreviewed = bool(prog and prog["tasks"] and prog["done"] == prog["tasks"] and not n_g3)
    gate("G3", optional=not unreviewed, detail=f"{n_g3} code review approvals recorded (one per change)"
         + (f"; {prog['done']} task(s) done with no review by a person" if unreviewed else ""))

    # ---- Phase 4 Launch
    P = "4 Launch"
    rs = J("qa", "results.csv")
    nres = max(0, len(read(rs).strip().splitlines()) - 1) if exists(rs) else 0
    rr = read(J("qa", "release-readiness.md"))
    step(P, "Test execution and defects", "missing" if not nres else ("validated" if rr else "draft"),
         f"{nres} result rows, {len(glob.glob(J('qa', 'defects', 'DEF-*.md')))} defects", "aidlc-test-execution", "QA", "QA lead")
    step(P, "Design review of the build", doc_state(J("qa", "design-review.md")), "", "aidlc-design-traceability (verify)",
         "Designer", "Design lead", not has_ui)
    m = re.search(r"Recommendation:\s*(GO(?: with accepted risks)?|NO-GO)", rr)
    # A GO is QA's recommendation; the report is validated when its Status line says so, like any document (R4)
    step(P, "Release readiness", "missing" if not m else ("draft" if m.group(1).startswith("NO") else doc_state(J("qa", "release-readiness.md"))),
         m.group(1) if m else "", "aidlc-release-readiness", "QA", "PO + QA lead")
    gate("G4")
    step(P, "Observability and SLOs", doc_state(J("operations", "observability.md")), "", "aidlc-observability-slo",
         "Operations", "SRE lead")
    rb = S.runbooks(R)
    step(P, "Runbooks and incident process", "missing" if not rb else doc_state(J("operations", "incident-process.md")),
         f"{len(rb)} runbooks", "aidlc-incident-response", "Operations", "SRE lead")
    step(P, "Deployment plan", doc_state(J("operations", "deployment-plan.md")), "", "aidlc-deployment-plan", "Operations",
         "release approver")
    gate("G5")

    # ---- Phase 5 Curate
    P = "5 Curate"
    pm = glob.glob(J("operations", "postmortems", "PM-*.md"))
    step(P, "Incidents and postmortems", "validated" if pm else "missing", f"{len(pm)} postmortems",
         "aidlc-incident-response", "Operations", "SRE lead", True)
    step(P, "Retrospective", doc_state(J("operations", "retro.md")), "", "aidlc-retrospective", "Operations + PO",
         "the team", True)
    fb = exists(J("operations", "feedback", "triage.md"))
    step(P, "Feedback triage and next intent", "validated" if fb else "missing", "triage present" if fb else "not done",
         "aidlc-ops-feedback-loop", "Operations + PO", "Product Owner", True)

    # ---- staleness: upstream newer than downstream
    stale = []
    pairs = [(req, tasks, "requirements newer than tasks"), (arch, tasks, "architecture newer than tasks"),
             (st, tcf, "stories newer than test cases"), (req, tcf, "requirements newer than test cases"),
             (st, J("design", "traceability.md"), "stories newer than design traceability"),
             (J("inception", "change-requests.md"), tasks, "change requests newer than tasks"),
             (J("inception", "change-requests.md"), tcf, "change requests newer than test cases"),
             (arch, tm, "architecture newer than the threat model"),
             (tcf, J("qa", "release-readiness.md"), "test cases newer than release readiness"),
             (rs, J("qa", "release-readiness.md"), "results newer than release readiness")]
    for up, down, msg in pairs:
        if exists(up) and exists(down) and mtime(up) > mtime(down) + 1:
            stale.append(msg)

    approved = {g for g, r in latest.items() if r.get("decision", "").lower().startswith("approved")}
    # A draft step does not block once the gate that covers its phase is approved; it is still listed. A missing one
    # stops blocking when a later gate is approved too: people went on without it, so it is not the next thing to do.
    past = lambda g: g in approved and (g == "G5" or any(x > g for x in approved))
    nxt = next((s for s in steps if not s["optional"] and s["state"] != "validated"
                and not (s["state"] == "draft" and s.get("covered_by") in approved)
                and not (s["state"] == "missing" and past(s.get("covered_by") or "-"))), None)
    skipped = [f"{s['step']} ({s['covered_by']})" for s in steps if s["state"] == "missing" and not s["optional"] and past(s.get("covered_by") or "-")]

    # Drafts become Validated through their gate (R4). Once nothing required is missing before it, the next step
    # is the gate, not another run of the skill that wrote the draft.
    if nxt and nxt["state"] == "draft" and nxt.get("covered_by") in ("G1", "G2", "G4") \
            and "NO-GO" not in nxt["detail"]:
        at = next(i for i, s in enumerate(steps) if s["step"].startswith(nxt["covered_by"]))
        if not any(s["state"] == "missing" and not s["optional"] for s in steps[:at] if s["phase"] != "Gate") \
                and not (nxt["covered_by"] == "G4" and nxt["step"].startswith("Test execution")):
            nxt = steps[at]
    # Strict mode: a gate approved in advance is what people decide next, not the documents that were skipped before it
    held = next((s for s in steps if s["state"] == S.IN_ADVANCE), None)
    if held and nxt and steps.index(nxt) < steps.index(held):
        nxt = held
    cfg = aidlc_config.load()
    early = "" if a.in_overview else aidlc_develop.built_early(R, cfg)
    code = [] if a.in_overview else aidlc_develop.built(R, cfg)
    if code and not approved & {"G2", "G3", "G4", "G5"} and nxt and (nxt["phase"] in ("1 Analyze", "2 Ideate", "3 Develop") or nxt["step"][:2] in ("G1", "G2") or nxt is held):
        nxt = built_step(len(code))

    if a.format == "json":
        print(json.dumps({"steps": steps, "stale": stale, "task_drift": drift, "built_early": early, "next": nxt}, indent=2))
        return
    print(f"# AI-DLC status ({R})\n\n| Phase | Step | State | Detail | Skill | Role | Approves |\n|---|---|---|---|---|---|---|")
    for s in steps:
        opt = " (optional)" if s["optional"] else ""
        print(f"| {s['phase']} | {s['step']}{opt} | {s['state']} | {s['detail']} | {s['skill']} | {s['role']} | {s['approver']} |")
    if not has_ui:
        print("\nNote: no design/ folder, so the design track is optional. Run it if the change has a UI.")
    crs = [r for r in table_rows(read(J("inception", "change-requests.md")), r"^CR-\d+")
           if "proposed" in r.get("status", "").lower()]
    if crs:
        print(f"\nChange requests waiting for a decision: {', '.join(r.get('cr', '') for r in crs)} (aidlc-change-request).")
    if drift:
        print(f"\nTask status may have drifted: {'; '.join(drift)} still todo, but a commit on {branch} names it. "
              "The Developer confirms and sets the status (tasks_tool.py status).")
    if early:
        print(f"\nBuilt before Spec Freeze (R1): {early}. Tasks are done, so the approver decides on a spec that is already "
              "code: say so when you present the gate, and note it in the gate row.")
    if stale:
        print("\nPossibly stale: " + "; ".join(stale) + ". Re-run the downstream skill or its check.")
    if skipped:
        print(f"\nApproved without: {', '.join(skipped)}.")
    print()
    if nxt:
        if nxt["phase"] == "Built":
            print(f"Next step: {nxt['step']} ({nxt['state']}). One page with every open gate: aidlc_gate.py all --root {os.path.basename(os.path.normpath(R))[:3]}. "
                  "Decided by: the people named there, gate by gate.")
        elif nxt["phase"] == "Gate":
            print(f"Next step: {nxt['step']} ({nxt['state']}). Prepare the gate pack and get approval from: {nxt['approver']}.")
        else:
            verb = {"missing": "Run", "draft": "Finish and validate"}.get(nxt["state"], "Continue")
            print(f"Next step: Phase {nxt['phase']} / {nxt['step']} ({nxt['state']}). {verb} {nxt['skill']} "
                  f"as {nxt['role']}. Validated by: {nxt['approver'] or 'team'}.")
    else:
        print("All required steps and gates are done. Run aidlc-ops-feedback-loop to start the next cycle.")
    print("(Script results are evidence; only rows in gates.md are approvals.)")


if __name__ == "__main__":
    main()
