#!/usr/bin/env python3
"""Prepare the evidence pack for one gate: run that gate's checks and print them in one table.

Usage:
  aidlc_gate.py G2 --root aidlc/specs/NNN-slug [--scope "UOW-1"] [--base main] [--tests e2e services/orders]
                   [--allow-open-tasks] [--format md|json]
  aidlc_gate.py merge [--base origin/main] [--strict]   # what the features this branch touches still lack: in strict mode a
                                      # missing gate exits 1; --strict also fails on missing evidence, in either mode
  aidlc_gate.py all --root NNN        # every gate still open up to G4, in one page: only what needs attention
The feature may also stand beside the gate, in either order: aidlc_gate.py G4 001.
G3 without a ticket in --scope checks every finished task that no approved G3 row names, one row per check. A ticket that shares its
branch with others, or is merged already, is judged by its own commits.

G1 Requirements Signoff, G2 Spec Freeze, G3 Code Review, G4 Release Readiness, G5 Deployment Approval
(framework section 3). The pack lists each check as PASS, WARN or FAIL, then the open questions, the
conditions still open from earlier gates, who has to approve, and a gate row to fill in.

In the fast lane (a feature folder with change.md) one approval of the page covers G1 and G2: either pack checks the page and
prints both rows.

In strict mode (`[gates] strict` in aidlc/config.toml) an approval given in advance does not count: the gate after it fails
until a named person approves.

It never writes to gates.md. A PASS here is evidence; the approval is a named person saying so (R4).
Exit 1 when a check fails, so CI or a hook can stop on it.
"""
import argparse, concurrent.futures, datetime, glob, json, os, re, subprocess, sys

import aidlc_config, aidlc_develop, aidlc_launch, aidlc_specs as S, aidlc_trace

SKILLS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
NAMES = {"G1": "Requirements Signoff", "G2": "Spec Freeze", "G3": "Code Review",
         "G4": "Release Readiness", "G5": "Deployment Approval"}
APPROVERS = {"G1": ["product_owner"], "G2": ["architect", "product_owner", "qa_lead", "design_lead"],
             "G3": [], "G4": ["product_owner", "qa_lead"], "G5": ["release_approver"]}
PRIOR = {"G2": "G1", "G3": "G2", "G4": "G2", "G5": "G4"}


UI_FILE = re.compile(r"\.(tsx|jsx|vue|svelte|astro|html|css|scss|less)$")


class Pack:
    def __init__(self):
        self.rows = []

    def add(self, name, level, detail=""):
        self.rows.append({"check": name, "result": level, "detail": detail})

    def ok(self, name, passed, detail="", warn=False):
        self.add(name, "PASS" if passed else ("WARN" if warn else "FAIL"), detail)

    def run(self, name, skill, script, args, warn=False):
        """Run another skill's checker. Its exit code decides; its last line is the detail."""
        path = os.path.join(SKILLS, skill, "scripts", script)
        if not os.path.isfile(path):
            return self.add(name, "WARN", f"{skill}/scripts/{script} is not installed; do this check by hand")
        p = subprocess.run([sys.executable, path] + args, capture_output=True, text=True)
        lines = [l.strip() for l in (p.stdout + "\n" + p.stderr).splitlines() if l.strip()]
        key = [l for l in lines if re.match(r"(?i)(result|proposed recommendation|.*\bcovered\b|.*blocker)", l)]
        detail = (key[-1] if key else (lines[-1] if lines else ""))[:200]
        first_fail = [l for l in lines if l.startswith("FAIL:")]
        if "## Blockers" in lines:                  # diff_guard.py lists them under a heading, which itself says nothing
            detail = lines[lines.index("## Blockers") + 1].lstrip("- ")[:200] if p.returncode else "no blockers"
        elif "## Failures" in lines and p.returncode:
            after = lines[lines.index("## Failures") + 1:]
            end = next((i for i, l in enumerate(after) if l.startswith("#") or l.startswith("Coverage:")), len(after))
            listed = [l for l in after[:end] if l.startswith("- ")]
            detail = (listed[0].lstrip("- ") + (f" (+{len(listed) - 1} more)" if len(listed) > 1 else ""))[:200] if listed else detail
        nothing = next((l for l in lines if l.startswith("Nothing to scan")), "")
        if nothing and p.returncode == 0:
            return self.add(name, "WARN", f"`{script}`: {nothing}"[:200])
        if p.returncode != 0 and first_fail:
            detail = (first_fail[0] + (f" (+{len(first_fail) - 1} more)" if len(first_fail) > 1 else ""))[:200]
        if p.returncode == 0 and not key:
            detail = "clean"
        self.add(name, "PASS" if p.returncode == 0 else ("WARN" if warn else "FAIL"), f"`{script}`: {detail}")


def approved(rows, gate):
    return [r for r in rows if r["gate"] == gate and r["decision"].startswith("approved")]


def open_conditions(rows):
    """Notes of approved-with-conditions rows. A later row clears one by naming it in its notes."""
    out = []
    for i, r in enumerate(rows):
        if r["decision"] == "approved-with-conditions" and r.get("notes"):
            later = " ".join(x.get("notes", "") for x in rows[i + 1:])
            if not re.search(rf"(?i)conditions? (of|from) {r['gate']}[^.|]*(met|cleared|closed)", later):
                out.append(f"{r['gate']} {r.get('date', '')}: {r['notes']}")
    return out


def g1(p, F, a):
    st, req, un = S.stories(F), S.requirements(F), S.units(F)
    J = lambda *x: os.path.join(F, "inception", *x)
    p.ok("Requirements written", bool(req), f"{sum(k.startswith('FR') for k in req)} FR, {sum(k.startswith('NFR') for k in req)} NFR")
    no_ac = [s for s, d in st.items() if not d["acs"]]
    p.ok("Every story has acceptance criteria", bool(st) and not no_ac,
         f"{len(st)} stories, {sum(len(d['acs']) for d in st.values())} criteria" + (f"; none in {', '.join(no_ac)}" if no_ac else ""))
    loose = [ac for d in st.values() for ac, t in d["acs"].items() if not re.search(r"(?i)\bgiven\b.*\bwhen\b.*\bthen\b", t)]
    p.ok("Criteria are Given / When / Then", not loose, f"not in that form: {', '.join(loose[:8])}" if loose else "", warn=True)
    p.ok("Units of work defined", bool(un), f"{len(un)} units")
    open_a = S.unvalidated(F)
    if open_a:
        p.add("Assumptions confirmed", "MANUAL", f"{len(open_a)} nobody has confirmed: {', '.join(open_a[:12])}{' ...' if len(open_a) > 12 else ''}. "
              "Read them out: approving G1 accepts them, or names the ones to change")
    for l in aidlc_trace.build(F)["links"]:
        if l["link"] in ("FR → story", "story → unit"):
            p.ok(f"Traceability: {l['link']}", l["pct"] == 100, f"{l['done']}/{l['total']}", warn=True)
    nfr_free = [k for k in req if k.startswith("NFR") and not any(k in d["nfrs"] for d in un.values())
                and not any(k in d["traces"] for d in st.values())]
    p.ok("Every NFR lands on a unit or story", not nfr_free, ", ".join(nfr_free), warn=True)
    vague = [k for k, d in req.items() if k.startswith("NFR") and not re.search(r"\d", d["text"])]
    p.ok("NFRs carry a number or a check", not vague, f"no number in: {', '.join(vague)}" if vague else "", warn=True)
    oq = S.open_questions(F)
    p.ok("Open questions closed or accepted", not oq, f"{len(oq)} open (listed below)", warn=True)
    p.ok("Intent recorded", os.path.isfile(J("intent.md")), "inception/intent.md", warn=True)
    if os.path.isfile(J("sources.md")):
        p.run("Sources classified, cited and used", "aidlc-requirements-extraction", "source_check.py", ["--root", F])
    if S.risks(F):
        p.run("Risks owned and mitigated", "aidlc-risk-identification", "risk_check.py", ["--root", F])
    else:
        p.ok("Risk register written", False, "no RK-nn rows in requirements.md (aidlc-risk-identification)", warn=True)
    if os.path.isfile(J("gap-analysis.md")):
        p.run("Gaps routed, IDs resolve, ambiguity", "aidlc-gap-analysis", "gap_check.py", ["--root", F])
    else:
        p.ok("Gap analysis done", False, "no inception/gap-analysis.md (aidlc-gap-analysis)", warn=True)
    if os.path.isfile(J("requirements-brief.md")):
        p.run("Requirements brief complete; validation recorded", "aidlc-requirements-brief", "brief_check.py", ["--root", F])
    else:
        p.ok("Requirements brief written", False, "no inception/requirements-brief.md (aidlc-requirements-brief)", warn=True)


def g2(p, F, a):
    J = lambda *x: os.path.join(F, *x)
    stories, reqs = J("inception", "user-stories.md"), J("inception", "requirements.md")
    arch = [f for f in ("architecture.md", "design-note.md") if os.path.isfile(J("construction", f))]
    p.ok("Architecture written", bool(arch), "construction/" + (" + ".join(arch) if arch else
         "architecture.md or design-note.md (a design note is enough when the system's shape does not change)"))
    if os.path.isfile(J("construction", "design-note.md")):
        p.run("Design decisions chosen, challenged, recorded", "aidlc-design-decisions", "decisions_check.py", ["--root", F])
    else:
        p.add("Design decisions chosen, challenged, recorded", "WARN",
              "no construction/design-note.md; run aidlc-design-decisions (/aidlc-decisions)")
    if os.path.isfile(J("construction", "diagrams.md")):
        p.run("Diagrams name only what exists or is new", "aidlc-diagrams", "diagram_check.py",
              [J("construction", "diagrams.md"), "--root", F])
    if os.path.isfile(J("construction", "breakdown.md")):
        p.run("Technical breakdown: owners, seams and steps hold together", "aidlc-technical-breakdown", "breakdown_check.py", ["--root", F])
    if os.path.isfile(J("construction", "spikes.md")):
        p.run("Spikes answered with evidence", "aidlc-spike", "spike_check.py", ["--root", F])
        waiting = [r.get("id", "?") for r in S.table_rows(S.read(J("construction", "spikes.md")), r"^SPK-\d+$")
                   if r.get("status", "").strip().lower() in ("planned", "running")]
        p.ok("No spike still open", not waiting, f"{', '.join(waiting)}: answer or drop it, or leave what it blocks out of this freeze" if waiting else "", warn=True)
    adr = aidlc_config.adr_dir(F)
    proposed = [f[:4] for f in sorted(os.listdir(adr)) if f[:4].isdigit()
                and re.search(r"(?mi)^Status:\s*proposed", S.read(os.path.join(adr, f)))] if os.path.isdir(adr) else []
    # The ADR log is shared: this gate accepts the ones this feature cites, not another feature's.
    cited = {i[4:] for f in glob.glob(J("**", "*.md"), recursive=True) for i in S.ids("adr", S.read(f))}
    mine = [n for n in proposed if n in cited]
    p.ok("No ADR of this feature still proposed", not mine,
         "proposed: " + ", ".join("ADR-" + n for n in mine) if mine else "", warn=True)
    un = S.units(F)
    missing = [u for u in un if not os.path.isfile(J("construction", u, "domain-model.md"))]
    p.ok("Every unit has a design", not missing, f"no domain model for {', '.join(missing)}" if missing else f"{len(un)} units",
         warn=True)
    for f in sorted(glob.glob(J("construction", "*", "openapi.y*ml"))):
        p.run(f"Contract {os.path.relpath(f, J('construction'))}", "aidlc-domain-api-design", "openapi_check.py",
              [f, "--stories", stories])
        for skill in aidlc_config.load().get("contract", {}).get("checks", []):   # a profile's own contract rules
            if os.path.isfile(os.path.join(SKILLS, skill, "scripts", "contract_check.py")):
                p.run(f"{skill} {os.path.relpath(f, J('construction'))}", skill, "contract_check.py", [f])
    scoped = S.ids("uow", a.scope or "") or list(un)
    for u in scoped:
        if os.path.isfile(J("construction", u, "spec.md")):
            p.run(f"Spec {u} buildable without a conversation", "aidlc-agent-spec", "spec_check.py",
                  ["--root", F, "--unit", u])
        else:
            p.add(f"Spec {u} buildable without a conversation", "WARN",
                  f"no construction/{u}/spec.md; run aidlc-agent-spec (/aidlc-spec)")
    protos = glob.glob(J("construction", "*", "*.proto"))
    if protos:
        untraced = [o["id"] for o in S.operations(F) if o["file"].endswith(".proto") and not o["stories"]]
        p.ok(f"gRPC contracts name their stories ({len(protos)} .proto)", not untraced,
             f"no story for: {', '.join(untraced[:10])}" if untraced else "", warn=True)
    if os.path.isdir(J("design")) and os.listdir(J("design")):
        p.run("Design traceability", "aidlc-design-traceability", "design_trace.py", ["--root", F])   # the file may be older than the design
        if os.path.isfile(J("design", "visual-direction.md")):
            p.run("Visual direction chosen by a person, contrast checked", "aidlc-visual-direction", "direction_check.py", ["--root", F])
        if os.path.isfile(J("design", "critique.md")):
            p.run("Design critique: nothing serious left undecided", "aidlc-design-critique", "critique_check.py", ["--root", F])
        else:
            p.add("Design critique: nothing serious left undecided", "WARN", "no design/critique.md; run aidlc-design-critique (/aidlc-critique)")
    else:
        ui = [f for u in scoped for f in aidlc_develop.files_table(aidlc_develop.h2(S.read(J("construction", u, "spec.md")), "Files"))
              if UI_FILE.search(f) and not aidlc_develop.is_test(f)]
        p.add("Design traceability", "WARN" if ui else "N/A", f"no design/ folder, but the spec changes screens ({', '.join(ui[:3])}): "
              "design them, or have the design lead say none is needed" if ui else "no design/ folder and no screen in the specs")
    for d in sorted(glob.glob(J("design", "prototypes", "P-*"))):
        if os.path.isdir(d):
            p.run(f"Prototype {os.path.basename(d)}", "aidlc-prototype", "prototype_check.py", [d, "--root", F])
    p.ok("Test plan written", os.path.isfile(J("qa", "test-plan.md")), "qa/test-plan.md")
    if os.path.isfile(J("qa", "test-cases.md")):
        p.run("Test cases cover every criterion", "aidlc-test-case-design", "tc_check.py",
              [J("qa", "test-cases.md"), "--stories", stories, "--requirements", reqs])
    else:
        p.add("Test cases cover every criterion", "FAIL", "qa/test-cases.md is missing")
    if os.path.isfile(J("construction", "tasks.md")):
        p.run("Task breakdown", "aidlc-task-breakdown", "tasks_check.py",
              [J("construction", "tasks.md"), "--stories", stories, "--requirements", reqs])
    else:
        p.add("Task breakdown", "FAIL", "construction/tasks.md is missing")
    if os.path.isfile(J("construction", "threat-model.md")):
        p.run("Threat model", "aidlc-threat-model", "threat_check.py", ["--root", F])
    else:
        p.add("Threat model", "WARN", "no construction/threat-model.md; run aidlc-threat-model or say why none is needed")
    tr = aidlc_trace.build(F)
    p.ok("End-to-end trace has no Must gap", bool(S.stories(F)) and not tr["must_gaps"], "no stories, so nothing to trace" if not S.stories(F) else
         ", ".join(tr["must_gaps"][:10]) or
         "; ".join(f"{l['link']} {l['pct']}%" for l in tr["links"]))


def fast_page(p, F, a):
    p.run("One page: complete, small, Tier 1-2", "aidlc-fast-lane", "change_check.py", ["--root", F])


def ticket_checks(F, tid, a, base, fast):
    """The Phase 3 checks of one ticket: (rows, the ticket's own change)."""
    p, root, tk, args = Pack(), ["--root", os.path.basename(os.path.normpath(F))], ["--ticket", tid], ["--base", base]
    own = aidlc_develop.ticket_change(a._repo, base, F, tid, aidlc_config.load()) if aidlc_develop.is_git(a._repo) else None
    if fast:
        p.run("Page approved before the code, unchanged since; diff inside it", "aidlc-fast-lane", "change_check.py", root + ["--require-approved"] + args)
    if own is not None:
        p.ok("There is a change to review", bool(own["how"]), own["how"] or aidlc_develop.nothing_to_review(F, tid, base))
    if fast:
        pass                                          # the page is the ticket and the plan
    elif os.path.isfile(aidlc_develop.ticket_path(F, tid)):
        p.run("Ticket contract", "aidlc-ticket-contract", "ticket_check.py", root + tk)
    else:
        p.add("Ticket contract", "WARN", f"no construction/tickets/{tid}.md (aidlc-ticket-contract); light lanes may skip it")
    if not fast:
        p.run("Plan approved by a person before the code", "aidlc-task-plan", "plan_check.py", root + tk + ["--require-approved"] + args)
    p.run("Tests first, at each criterion's level", "aidlc-tdd-acceptance", "test_first.py", ["check"] + root + tk)
    if own is None or own["how"]:                     # with nothing to review these say so once more each
        p.run("Small batch: size cap, task and model trailers", "aidlc-agent-run", "batch_check.py", root + tk + args)
        if os.path.isfile(os.path.join(F, "construction", "reviews", f"{tid}.md")):
            p.run("Review at the risk tier", "aidlc-tier-review", "tier_check.py", root + tk + args + ["--review"])
        else:
            p.run("Risk tier of the change", "aidlc-tier-review", "tier_check.py", root + tk + args)
            p.add("Review record at the tier", "MANUAL", f"construction/reviews/{tid}.md: a person who did not write it ticks the checklist (R6)")
        p.run("Mutation gate on critical modules", "aidlc-mutation-gate", "mutation_check.py", root + tk + args + ["--verify"])
    return p.rows, own


def unreviewed(F, rows):
    """The finished tasks that no approved G3 row names."""
    named = " ".join(r.get("scope", "") for r in approved(rows, "G3"))
    return [t["id"] for t in S.tasks(F) if t["status"] == "done" and not re.search(rf"\b{t['id']}\b", named)]


def merge_rows(found):
    """One row per check for several tickets: the worst result, and which tickets have it."""
    order, out = ("FAIL", "WARN", "MANUAL", "PASS", "N/A"), {}
    for tid, rows in found:
        for r in rows:
            out.setdefault(r["check"], []).append((tid, r))
    merged = []
    for check, got in out.items():
        worst = min((r["result"] for _, r in got), key=order.index)
        who = [t for t, r in got if r["result"] == worst]
        first = next(r["detail"] for _, r in got if r["result"] == worst)
        detail = f"all {len(got)} tickets" if worst == "PASS" else f"{len(who)} of {len(found)} ({', '.join(who[:8])}{', ...' if len(who) > 8 else ''}), e.g. {who[0]}: {first}"
        merged.append({"check": check, "result": worst, "detail": detail[:320]})
    return merged


def g3(p, F, a):
    cfg = aidlc_config.load()
    base = a.base or cfg.get("project", {}).get("default_branch", "main")
    tid = aidlc_develop.task_from_scope(F, a.scope)
    fast = aidlc_develop.is_fast(F)
    git_here = aidlc_develop.is_git(a._repo)
    ref = aidlc_develop.base_ref(a._repo, base) if git_here else base
    if git_here and not ref:
        p.add("The change can be compared with its base", "FAIL", f"no commit named {base} or origin/{base} here, so nothing about the change was "
              "checked: fetch it, or pass --base <ref>")
        return
    base = ref                                        # a fresh clone may know only origin/main
    todo, own = [], []
    if tid:
        rows, change = ticket_checks(F, tid, a, base, fast)
        p.rows += [{**r, "check": f"{r['check']} ({tid})" if r["check"] == "Ticket contract" else r["check"]} for r in rows]
        own = [change] if change else []
    else:
        # No ticket named: every finished task that nobody has reviewed yet, on one page.
        todo = unreviewed(F, S.gates(F, cfg["specs"]["gate_log"]))
        if todo:
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                found = list(pool.map(lambda t: ticket_checks(F, t, a, base, fast), todo))
            p.add("Finished tasks without a review", "WARN", f"{', '.join(todo)}: a G3 row names each task it approves in its scope")
            p.rows += merge_rows([(t, rows) for t, (rows, _) in zip(todo, found)])
            own = [c for _, c in found if c]
        else:
            p.add("Ticket, plan, tests first, batch, tier, mutation", "WARN", "no finished task is waiting for a review: name the ticket in --scope "
                  "(e.g. 'T-003, PR #42') to run the Phase 3 checks on one")
    merged = list(dict.fromkeys(c["sha"] for o in own if o["merged"] for c in o["commits"]))
    p.run("Diff guard (secrets, debug code, conflict markers)", "aidlc-code-review", "diff_guard.py",
          ["--repo", a._repo, "--base", base] + (["--commits", *merged] if merged else []))
    files = {f for o in own for f in o["files"]} | (set(aidlc_develop.changed(a._repo, base)) if git_here else set())
    ui = sorted(f for f in files if f.lower().endswith(aidlc_develop.UI_FILES) and os.path.isfile(os.path.join(a._repo, f)))
    if ui:
        p.run("UI code: names, labels, focus, motion", "aidlc-ui-quality", "ui_check.py",
              [os.path.join(a._repo, f) for f in ui] if merged else ["--base", base], warn=True)
    tests = a.tests or [os.path.join(a._repo, d) for d in aidlc_develop.test_folders(a._repo)]
    if fast:
        pass                                          # test_first.py has matched each criterion to its tests
    elif tests:
        # All folders together: a criterion is often proven in another component than the one that changed most
        p.run("Criteria have tests in code", "aidlc-tdd-acceptance", "ac_test_coverage.py",
              ["--stories", os.path.join(F, "inception", "user-stories.md"), "--tests", *tests], warn=True)
    else:
        p.add("Criteria have tests in code", "WARN", "no test file is tracked in this repository; pass --tests with every folder that holds this change's tests")
    doing = [t["id"] for t in S.tasks(F) if t["status"] == "in-progress"]
    p.ok("The change names its task", bool(tid or doing or a.scope or todo), f"in progress: {', '.join(doing)}" if doing else
         f"scope: {a.scope}" if a.scope else tid or ("finished, not reviewed: " + ", ".join(todo) if todo else
         "no task is in progress; say which task or defect this change serves (R12)"), warn=True)
    p.add("Reviewer sub-agent report", "MANUAL", "aidlc-code-review dispatches aidlc-reviewer-agent; attach its findings")
    p.add("Project checks (build, tests, lint, CI)", "MANUAL", "paste the results; this script does not run them")
    if aidlc_develop.review_source(a._repo, base, cfg) == "pull_request":
        pr = re.search(r"(?i)\bPR\s*#?(\d+)|#(\d+)", a.scope or "")
        p.run("Approved on the pull request by someone who did not write it", "aidlc-tier-review", "pr_review_check.py",
              ["--base", base] + (["--pr", pr.group(1) or pr.group(2)] if pr else []))
    else:
        p.add("Human reviewer is not the author", "MANUAL",
              "rule R6. `Reviewed by:` is typed text, which no script can verify; a team sets [review] source = \"pull_request\"")


def launch_args(a):
    return ["--root", a._F] + (["--base", a.base] if a.base else [])


NOT_CODE = re.compile(r"^(aidlc|docs|\.claude)/|\.md$")


def results_match_code(F):
    """(ok, detail): were the latest results taken from the code this checkout has? The build cell starts with a commit."""
    rows = S.results(F).values()
    if not rows:
        return False, "no results"
    build = max(rows, key=lambda r: r.get("date", "")).get("build", "")
    m = re.search(r"\b[0-9a-f]{7,40}\b", build)
    if not m:
        return False, f"the build '{build}' names no commit"
    git = lambda *x: subprocess.run(["git", "-C", F, *x], capture_output=True, text=True)
    if git("merge-base", "--is-ancestor", m.group(0), "HEAD").returncode:
        return False, f"build {build} is not in this branch's history (rebased?): run the tests again"
    if "uncommitted" in build:
        return False, f"build {build}: tested before the commit; confirm the commit holds the same code"
    since = [f for f in git("diff", "--name-only", "--no-relative", m.group(0), "HEAD").stdout.splitlines() if not NOT_CODE.search(f)]
    return not since, f"{len(since)} code file(s) changed since build {build}" if since else f"build {build}"


def g4(p, F, a):
    J = lambda *x: os.path.join(F, *x)
    a._F = F
    if aidlc_develop.is_git(a._repo):
        p.run("Release candidate: merged, reviewed at tier, flags and rollbacks", "aidlc-release-candidate",
              "release_manifest.py", ["check"] + launch_args(a))
        p.run("Full suite green on this RC, mutation re-checked, gaps closed", "aidlc-release-assurance",
              "assurance_check.py", launch_args(a))
    if a.allow_open_tasks:
        p.add("Nothing let through by a flag", "WARN", "run with --allow-open-tasks: open tasks do not fail this pack. Name them to the approver")
    p.run("Exit criteria", "aidlc-release-readiness", "release_gate.py",
          ["--root", F] + (["--allow-open-tasks"] if a.allow_open_tasks else []))
    rr = S.read(J("qa", "release-readiness.md"))
    m = re.search(r"Recommendation:\s*(GO(?: with accepted risks)?|NO-GO)", rr)
    p.ok("QA recommendation written", bool(m) and not m.group(1).startswith("NO"), m.group(1) if m else "qa/release-readiness.md has none")
    if os.path.isdir(J("design")) and os.listdir(J("design")):
        dr = S.read(J("qa", "design-review.md"))
        mism = len(re.findall(r"\|\s*MISMATCH\s*\|", dr))
        p.ok("Design review of the build", bool(dr) and not mism, f"{mism} MISMATCH row(s)" if dr else "qa/design-review.md is missing",
             warn=bool(dr))
    have = [os.path.isfile(J("qa", x)) for x in ("results.csv", "release-readiness.md")]
    res_t, rr_t = (os.path.getmtime(x) if os.path.isfile(x) else 0 for x in (J("qa", "results.csv"), J("qa", "release-readiness.md")))
    p.ok("Readiness report is newer than the results", all(have) and rr_t >= res_t - 1, "nothing to compare: qa/results.csv or "
         "qa/release-readiness.md is missing" if not all(have) else "" if rr_t >= res_t - 1 else "results changed after the report", warn=True)
    p.ok("Results are from this code", *results_match_code(F), warn=True)
    accepted = [d["id"] for d in S.defects(F) if d["status"] == "accepted"]
    if accepted:
        p.add("Accepted defects have a named owner", "MANUAL", ", ".join(accepted) + ": check each names who accepted it (R4)")


def g5(p, F, a):
    J = lambda *x: os.path.join(F, *x)
    a._F = F
    if aidlc_develop.is_git(a._repo):
        base = a.base or aidlc_launch.default_base(a._repo, aidlc_config.load())
        p.run("Pipeline least-privilege, changes read by a person", "aidlc-pipeline-change", "pipeline_check.py",
              ["--root", F, "--base", base])
        p.run("Data steps labelled, irreversible ones decided", "aidlc-state-migration", "migration_check.py", launch_args(a))
        p.run("Rollback rehearsed on this RC", "aidlc-deployment-plan", "rollback_rehearse.py", launch_args(a) + ["--verify"])
        rc = aidlc_launch.sha(a._repo, "HEAD")
        v = aidlc_launch.read_json(aidlc_launch.release_dir(F, "validation-preview.json"))
        p.ok("Preview ring validated (smoke.py --ring preview)", bool(v) and v.get("passed") and v.get("rc") == rc,
             "passed on this RC" if v and v.get("passed") and v.get("rc") == rc else
             ("for another commit" if v else "no record: /aidlc-smoke <url> <NNN> preview"), warn=True)
    p.run("Pre-deploy check", "aidlc-deployment-plan", "predeploy_check.py",
          ["--root", F] + (["--allow-open-tasks"] if a.allow_open_tasks else []))
    plan = S.read(J("operations", "deployment-plan.md"))
    p.ok("Deployment plan has a rollback", bool(re.search(r"(?i)rollback|roll back|roll-forward", plan)), "operations/deployment-plan.md")
    rb = S.runbooks(F)
    p.ok("Runbooks written", bool(rb), f"{len(rb)} runbook(s)", warn=True)
    p.ok("Observability plan written", os.path.isfile(J("operations", "observability.md")), "operations/observability.md", warn=True)
    high = [t.get("id", "") for t in S.threats(F) if t.get("status", "").lower() == "open" and t.get("risk", "").lower() == "high"]
    p.ok("No open High threat", not high, ", ".join(high), warn=False)
    envs = [e for e in aidlc_config.load().get("environments", []) if e.get("ai_may_deploy")]
    p.ok("The AI does not deploy (R9)", not envs, "ai_may_deploy is true for: " + ", ".join(e["name"] for e in envs) if envs
         else "a person runs the deploy command after approval")


def build(gate, F, a, rows):
    """The finished evidence pack of one gate."""
    a._repo = getattr(a, "_repo", None) or aidlc_config.load().get("_repo_root", ".")
    fast = aidlc_develop.is_fast(F) and gate in ("G1", "G2")  # one page, one approval for both
    p, prior = Pack(), None if fast else PRIOR.get(gate)
    early = [r for r in rows if r["decision"] == S.IN_ADVANCE]          # strict mode is on: they do not count
    if prior:
        got = approved(rows, prior)
        p.ok(f"{prior} {NAMES[prior]} approved", bool(got),
             f"{got[-1].get('date', '')} by {got[-1].get('approver', '?')}" if got else
             S.why_not(rows, prior) if any(r["gate"] == prior for r in early) else f"no approved {prior} row in the gate log")
    if any(r["gate"] == gate for r in early):
        p.add("Approved in advance", "MANUAL", f"{S.why_not(rows, gate)} below")
    unread = sorted({r["gate"] for r in S.unread(rows) if r["gate"] < gate})
    if early:
        unread = [g for g in unread if g != prior]                      # that one has its own row
        if unread:
            p.add(READ, "FAIL", f"{', '.join(unread)} approved in advance, which strict mode does not accept: a named person decides on them first")
    elif unread:
        p.add(READ, "WARN", f"{', '.join(unread)} approved by delegation: no person read it. Whoever approves "
              f"{gate} is the first to see what they cover: show it to them")
    (fast_page if fast else {"G1": g1, "G2": g2, "G3": g3, "G4": g4, "G5": g5}[gate])(p, F, a)
    if gate in ("G1", "G2"):
        early = aidlc_develop.built_early(F, aidlc_config.load())
        if early and not approved(rows, gate):
            p.add("Decided before the build (R1)", "WARN", f"{early}: it is already built. Say so when presenting, and note it in the row")
    return p


READ = "Earlier gates read by a person"
ONE_PERSON = "one named person, for G1 and G2 together"


def fast_rows(F):
    """The two rows of a fast-lane page. They carry the page's fingerprint, so a later edit voids the approval."""
    page = subprocess.run([sys.executable, os.path.join(SKILLS, "aidlc-fast-lane", "scripts", "change_check.py"), "--root", F],
                          capture_output=True, text=True)
    mark = (re.search(r"page [0-9a-f]{12}", page.stdout) or ["page ?"])[0]
    return [f"| {g} | {datetime.date.today().isoformat()} | <approved / approved-with-conditions / rejected> | <name (role)> | "
            f"fast lane, T-001 | change.md, {mark} | <conditions> |" for g in ("G1", "G2")]


def approvers(gate, people):
    return [k.replace("_", " ") + (f" ({people[k]})" if people.get(k) else "") for k in APPROVERS[gate]] or \
           ["a developer who did not write the change"]


def gate_row(gate, scope, notes="<conditions, accepted risks>"):
    return (f"| {gate} | {datetime.date.today().isoformat()} | <approved / approved-with-conditions / rejected> | <name (role)> | "
            f"{scope or '<scope>'} | <evidence from the table above> | {notes} |")


def every_open_gate(F, a, rows, people):
    """One page for a feature that reached the end with its gates still open. Each gate stays its own decision:
    a person may approve the first and reject the second. G5 is left out: it needs a release and a build."""
    name = os.path.basename(os.path.normpath(F))
    todo = [g for g in ("G1", "G2", "G3", "G4") if not approved(rows, g)]
    page = aidlc_develop.is_fast(F) and "G2" in todo  # the fast lane's page is approved once, for both gates
    if page:
        todo = [g for g in todo if g != "G1"]
    print(f"# Open gates: {name}\n")
    if not todo:
        print("G1 to G4 are approved. Next: aidlc_gate.py G5")
        return 0
    early = aidlc_develop.built_early(F, aidlc_config.load())
    if early:
        print(f"Built before Spec Freeze (R1): {early}. The spec is already code, so rejecting G1 or G2 means rework, not redrafting.\n")
    bad = 0
    for g in todo:
        p = build(g, F, a, rows)
        # An earlier gate on this same page is decided first: its missing row is not a second problem.
        p.rows = [r for r in p.rows if not (PRIOR.get(g) in todo and r["check"].startswith(f"{PRIOR[g]} "))
                  and not (r["check"] == READ and r["result"] == "FAIL")]
        n = {k: sum(r["result"] == k for r in p.rows) for k in ("PASS", "WARN", "FAIL", "MANUAL")}
        bad += n["FAIL"]
        one = page and g == "G2"
        print(f"## {'G1 and G2 Change page' if one else f'{g} {NAMES[g]}'}\n\nDecides: {ONE_PERSON if one else ', '.join(approvers(g, people))}. "
              f"{n['PASS']} pass, {n['WARN']} warn, {n['FAIL']} fail, {n['MANUAL']} to check by hand.\n")
        rest = [r for r in p.rows if r["result"] not in ("PASS", "N/A")]
        if rest:
            print("| Needs attention | Result | Detail |\n|---|---|---|")
            print("\n".join(f"| {r['check']} | {r['result']} | {r['detail']} |" for r in rest) + "\n")
        if g == "G1":
            qs = S.open_questions(F)
            print("Open questions: " + ("; ".join(" | ".join(v for v in q.values() if v) for q in qs) or "none") + ".\n")
    print("## Rows for the gate log, once a named person has decided each one (R4)\n")
    late = "after the build; <conditions, accepted risks>"
    out = fast_rows(F) if page else []
    out += [gate_row(g, a.scope, late if early and g in ("G1", "G2") else "<conditions, accepted risks>")
            for g in todo if not (page and g == "G2")]
    print("\n".join(out))
    print("\n(Evidence only. One message may decide several gates, but it has to name them.)")
    return 1 if bad else 0


def changed_files(top, base):
    """Files this branch changes against `base`, committed or not. None when git can't compare them."""
    git = lambda *x: subprocess.run(["git", "-C", top, *x], capture_output=True, text=True)
    diff = git("diff", "--name-only", f"{base}...HEAD")
    if diff.returncode:
        return None
    # -uall: a new folder is listed file by file; the first three characters are the state
    return sorted(set(diff.stdout.splitlines()) | {l[3:] for l in git("status", "--porcelain", "-uall").stdout.splitlines()})


def last_word(rows, gate):
    """Why `gate` does not hold in these rows, or "". The last decision counts: a rejection takes an earlier approval back."""
    said = [r for r in rows if r["gate"] == gate and r["decision"] != S.IN_ADVANCE]
    if said and not said[-1]["decision"].startswith("approved"):
        return f"{said[-1]['decision'] or 'no decision'} on {said[-1].get('date', '?')} by {said[-1].get('approver', '?')}"
    return S.why_not(rows, gate)


def held_back(cfg, base, on_pr):
    """What strict mode stops at the merge: product code on this branch that lacks a gate. [sentence]
    Code in no lane has no gate at all. Code of a task needs G1, G2 for its unit and a G3 that names the task; a defect's fix
    needs a G3 that names the defect. A branch with documents only is never stopped, so a spec can land gate by gate."""
    repo, out = cfg["_repo_root"], []
    problem = aidlc_develop.lane_range(repo, base)[1]
    if problem:
        return [f"the commits of this branch could not be read: {problem}"]
    commits = aidlc_develop.lanes(repo, base, cfg)
    loose = [c for c in commits if c["why"]]
    if loose:
        out.append(f"{len(loose)} commit(s) with product code are in no lane: `lane_check.py --base {base}` lists them")
    features = aidlc_develop.by_number(aidlc_config.specs_root(cfg))
    named = dict.fromkeys(x for c in commits if not c["why"] for x in c["names"])
    for nnn, F in sorted(features.items()):
        units = {t["id"]: S.ids("uow", t["unit"]) for t in S.tasks(F)}
        if aidlc_develop.is_fast(F):
            units = {aidlc_develop.FAST_TASK: []}
        logged = [d["id"] for d in S.defects(F)]
        tasks = [i for n, i in named if n == nnn and i in units]
        fixes = [i for n, i in named if n in ("", nnn) and i in logged]
        rows, name = S.gates(F, cfg["specs"]["gate_log"], base), os.path.basename(F)
        if tasks and last_word(rows, "G1"):
            out.append(f"{name}: G1 {NAMES['G1']}: {last_word(rows, 'G1')}")
        for unit in dict.fromkeys(u for i in tasks for u in units[i] or [""]):
            mine = [r for r in rows if not unit or unit in (S.ids("uow", r.get("scope", "")) or [unit])]
            if last_word(mine, "G2"):
                out.append(f"{name}: G2 {NAMES['G2']}{f' of {unit}' if unit else ''}: {last_word(mine, 'G2')}")
        for i in [] if on_pr else tasks + fixes:
            mine = [r for r in rows if re.search(rf"\b{i}\b", r.get("scope", ""))]
            if last_word(mine, "G3"):
                out.append(f"{name}: G3 {NAMES['G3']} of {i}: {last_word(mine, 'G3')} (the row names {i} in its scope)")
    return out


def before_merge(cfg, base, strict):
    """What each feature this branch touches still lacks: gates and phase evidence. It informs, except that a missing gate
    exits 1 in strict mode (held_back()), and anything missing exits 1 with --strict."""
    files = changed_files(cfg["_repo_root"], base)
    if files is None:
        sys.exit(f"cannot compare with '{base}': fetch it first, or pass --base")
    spec = cfg["specs"]["root"].rstrip("/") + "/"
    names = sorted({m.group(1) for f in files if (m := re.match(re.escape(spec) + r"(\d{3}-[^/]+)/", f))})
    code = [f for f in files if not NOT_CODE.search(f)]
    print(f"# Before merging ({len(files)} changed files against {base})\n")
    missing = 0
    if code and not names:
        missing += 1
        print(f"{len(code)} code file(s) change, but no feature folder does. Which lane is this (framework section 9)? "
              "A small change has one story and one task; a bug fix has a DEF.\n")
    # A fast-lane page has no task list: code on its branch means it is being built
    done = lambda name: bool(code and aidlc_develop.is_fast(os.path.join(aidlc_config.specs_root(cfg), name))) or \
        any(t["status"] == "done" for t in S.tasks(os.path.join(aidlc_config.specs_root(cfg), name)))
    on_pr = aidlc_develop.review_source(cfg["_repo_root"], base, cfg) == "pull_request"
    if code and names and not any(done(n) for n in names):
        missing += 1
        planned = [n for n in names if S.tasks(os.path.join(aidlc_config.specs_root(cfg), n))]
        print(f"{len(code)} code file(s) change, but no task of {', '.join(n[:3] for n in names)} is done. "
              + ("Set the status in construction/tasks.md: the checks below only judge finished work.\n" if planned else
                 "They have no task list (construction/tasks.md), so nothing below can say whether the work is finished.\n"))
    local = re.sub(r"^origin/", "", base)
    where = aidlc_config.strict(cfg, base)
    unfiled = [r for r in aidlc_develop.lanes(cfg["_repo_root"], local, cfg) if r["why"]]
    if unfiled:
        missing += 1
        top = sum(r["tier"] >= 3 for r in unfiled)
        print(f"{len(unfiled)} commit(s) with product code are in no lane ({sum(r['lines'] for r in unfiled)} lines, {top} touching Tier 3), so no "
              f"gate covers them (R1, R12): `lane_check.py --base {local}` lists them. Once merged, no branch check sees them again.\n")
    for name in names:
        F = os.path.join(aidlc_config.specs_root(cfg), name)
        if not os.path.isdir(F):
            continue
        rows, lacks = S.gates(F, cfg["specs"]["gate_log"], base), []
        fast = aidlc_develop.is_fast(F)
        built = done(name)
        if built:
            lacks += [f"{g} {NAMES[g]} is {S.why_not(rows, g)}" for g in (("G1", "G2") if on_pr else ("G1", "G2", "G3")) if S.why_not(rows, g)]
        if built and not fast:  # the fast lane keeps its criteria and tests on its page; change_check.py judges them at G3
            cases, res = S.test_cases(F), S.results(F)
            not_run = [t["id"] for t in cases if t["id"] not in res]
            if not cases:
                lacks.append("no test cases (qa/test-cases.md)")
            elif not_run:
                lacks.append(f"{len(not_run)} of {len(cases)} test cases have no result (qa/results.csv)")
            if not os.path.isfile(os.path.join(F, "qa", "release-readiness.md")):
                lacks.append("no release readiness report")
            if os.path.isdir(os.path.join(F, "design", "html")) and not os.path.isfile(os.path.join(F, "qa", "design-review.md")):
                lacks.append("no design review of the build (qa/design-review.md)")
        missing += len(lacks)
        state = "no task done yet" if not built else ("complete" if not lacks else "built")
        print(f"- **{name}**: {state}" + "".join(f"\n  - {x}" for x in lacks))
    if not names and not code:
        print("No feature and no code changes.")
    if on_pr and names:
        print("\nG3 is read from the approval on the pull request (pr_review_check.py), so no G3 row is asked for here.")
    held = []
    if where:
        held = held_back(cfg, local, on_pr)
        print(f"\n## Strict mode is on (set in {where})\n")
        print("These stop the merge:\n\n" + "\n".join(f"- {x}" for x in held) if held else
              "No gate is missing for the product code in this branch's commits." + (" Only this is judged; the rest above informs." if missing else ""))
        if on_pr and code:
            print("\nThe review itself (G3) is held by branch protection: require an approving review there. This check cannot see it.")
        if uncommitted_code(cfg["_repo_root"]):
            print("\nCode that is not committed yet was not judged.")
    print("\n(Evidence only. A person decides whether to merge.)")
    return 1 if held or (strict and missing) else 0


def uncommitted_code(top):
    p = subprocess.run(["git", "-C", top, "status", "--porcelain", "-uall"], capture_output=True, text=True)
    return any(aidlc_develop.is_code(l[3:]) and not NOT_CODE.search(l[3:]) for l in p.stdout.splitlines())


def read_words(ap, a):
    """The gate, and the feature when it was not given with --root, from the words in either order: `G4 001`, `001 G4`."""
    a.gate = ""
    for w in a.words:
        if w.lower() in ("pack", "gate", "check"):
            continue
        if not a.gate and (w.upper() in NAMES or w.lower() in ("all", "merge")):
            a.gate = w.upper() if w.upper() in NAMES else w.lower()
        elif not a.root:
            a.root = w
        else:
            ap.error(f"'{w}' is not a gate (G1 to G5, all, merge), and the feature is already {a.root}")
    if not a.gate:
        ap.error(f"which gate? For example: aidlc_gate.py G4 --root {a.root or '001'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("words", nargs="+", metavar="gate", help="G1 to G5, all or merge; the feature's number may stand beside it")
    ap.add_argument("--root", help="feature folder, number (003) or name")
    ap.add_argument("--scope", default="", help="what is being approved, e.g. 'UOW-1' or 'T-012, PR #42'")
    ap.add_argument("--base", help="G3 and merge: git ref the change is compared with; G4/G5: the release base (default: last v* tag, else the default branch)")
    ap.add_argument("--strict", action="store_true", help="merge: exit 1 when anything is missing, evidence too, whether or not strict mode is on")
    ap.add_argument("--tests", nargs="*", default=[], help="G3: folder with the change's tests")
    ap.add_argument("--allow-open-tasks", action="store_true", help="G4/G5: releasing one unit while others are open")
    ap.add_argument("--format", default="md", choices=["md", "json"])
    a = ap.parse_args()
    cfg = aidlc_config.load()
    read_words(ap, a)
    if a.gate == "merge":
        sys.exit(before_merge(cfg, a.base or f"origin/{cfg['project'].get('default_branch') or 'main'}", a.strict))
    if not a.root:
        ap.error("--root is required")
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg))
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    rows = S.gates(F, cfg["specs"]["gate_log"])
    people = cfg.get("people", {})
    a._repo = cfg.get("_repo_root", ".")
    if a.gate == "all":
        sys.exit(every_open_gate(F, a, rows, people))
    fast = aidlc_develop.is_fast(F) and a.gate in ("G1", "G2")
    p = build(a.gate, F, a, rows)

    questions = S.open_questions(F)
    conditions = open_conditions(rows)
    crs = [r for r in S.change_requests(F) if r.get("status", "").lower().startswith("proposed")]
    who = [ONE_PERSON] if fast else approvers(a.gate, people)
    fails = [r for r in p.rows if r["result"] == "FAIL"]
    where = aidlc_config.strict(cfg)
    name = os.path.basename(os.path.normpath(F))
    if a.format == "json":
        print(json.dumps({"gate": a.gate, "feature": name, "checks": p.rows, "open_questions": questions,
                          "open_conditions": conditions, "proposed_change_requests": crs, "approvers": who,
                          "strict": bool(where), "ready": not fails}, indent=2))
        sys.exit(1 if fails else 0)
    print(f"# Gate pack: {a.gate} {NAMES[a.gate]} ({name})\n")
    print(f"Scope: {a.scope or 'the whole feature (say which unit if it is less)'}\n")
    if where:
        print(f"Strict mode is on (set in {where}): only a person's decision on this evidence counts, not one given in advance.\n")
    print("| Check | Result | Detail |\n|---|---|---|")
    for r in p.rows:
        print(f"| {r['check']} | {r['result']} | {r['detail']} |")
    print("\n## Open questions\n")
    print("\n".join(f"- {' | '.join(v for v in q.values() if v)}" for q in questions) or "None.")
    print("\n## Conditions still open from earlier gates\n")
    print("\n".join(f"- {c}" for c in conditions) or "None.")
    if crs:
        print("\n## Change requests waiting for a decision\n")
        print("\n".join(f"- {r.get('cr')}: {r.get('change', '')[:160]}" for r in crs))
    print(f"\n## Decision\n\nApprovers: {', '.join(who)}.")
    n = {k: sum(1 for r in p.rows if r["result"] == k) for k in ("PASS", "WARN", "FAIL", "MANUAL")}
    print(f"Evidence: {n['PASS']} pass, {n['WARN']} warn, {n['FAIL']} fail, {n['MANUAL']} to check by hand. "
          + ("**Not ready: fix the FAIL rows or have the approver accept them by name.**" if fails else
             f"Nothing failed. Before the decision, a person still checks the {n['MANUAL']} MANUAL row(s)." if n["MANUAL"] else "Ready to present."))
    print("\nRow to add to the gate log once a named person has decided (R4):\n")
    if fast:
        print("\n".join(fast_rows(F)))
        print("\n(Both rows in one edit, on one person's words. This pack is evidence, not an approval.)")
        sys.exit(1 if fails else 0)
    print(gate_row(a.gate, a.scope))
    print("\n(This pack is evidence. Only a row in the gate log is an approval.)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
