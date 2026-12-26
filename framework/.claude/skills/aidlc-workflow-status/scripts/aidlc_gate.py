#!/usr/bin/env python3
"""Prepare the evidence pack for one gate: run that gate's checks and print them in one table.

Usage:
  aidlc_gate.py G2 --root aidlc/specs/NNN-slug [--scope "UOW-1"] [--base main] [--tests e2e services/orders]
                   [--allow-open-tasks] [--format md|json]

G1 Requirements Signoff, G2 Spec Freeze, G3 Code Review, G4 Release Readiness, G5 Deployment Approval
(framework section 3). The pack lists each check as PASS, WARN or FAIL, then the open questions, the
conditions still open from earlier gates, who has to approve, and a gate row to fill in.

In the fast lane (a feature folder with change.md) one approval of the page covers G1 and G2: either pack checks the page and
prints both rows.

It never writes to gates.md. A PASS here is evidence; the approval is a named person saying so (R4).
Exit 1 when a check fails, so CI or a hook can stop on it.
"""
import argparse, datetime, glob, json, os, re, subprocess, sys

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
    adr = aidlc_config.adr_dir(F)
    proposed = [f[:4] for f in sorted(os.listdir(adr)) if f[:4].isdigit()
                and re.search(r"(?mi)^Status:\s*proposed", S.read(os.path.join(adr, f)))] if os.path.isdir(adr) else []
    p.ok("No ADR still proposed", not proposed, "proposed: " + ", ".join("ADR-" + n for n in proposed) if proposed else "", warn=True)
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
        t = S.read(J("design", "traceability.md"))
        p.ok("Design traceability", "Result: PASS" in t, "design/traceability.md " + ("Result: PASS" if "Result: PASS" in t
             else "missing or FAIL; run design_trace.py"))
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


def g3(p, F, a):
    args = ["--base", a.base] if a.base else []
    root = ["--root", F]
    tid = aidlc_develop.task_from_scope(F, a.scope)
    fast = aidlc_develop.is_fast(F)
    if fast:
        p.run("Page approved before the code, unchanged since; diff inside it", "aidlc-fast-lane", "change_check.py", root + ["--require-approved"] + args)
    if tid:
        tk = ["--ticket", tid]
        if fast:
            pass                                      # the page is the ticket and the plan
        elif os.path.isfile(aidlc_develop.ticket_path(F, tid)):
            p.run(f"Ticket contract ({tid})", "aidlc-ticket-contract", "ticket_check.py", root + tk)
        else:
            p.add(f"Ticket contract ({tid})", "WARN", f"no construction/tickets/{tid}.md (aidlc-ticket-contract); light lanes may skip it")
        if not fast:
            p.run("Plan approved by a person before the code", "aidlc-task-plan", "plan_check.py", root + tk + ["--require-approved"] + args)
        p.run("Tests first, at each criterion's level", "aidlc-tdd-acceptance", "test_first.py", ["check"] + root + tk)
        p.run("Small batch: size cap, task and model trailers", "aidlc-agent-run", "batch_check.py", root + tk + args)
        rec = os.path.join(F, "construction", "reviews", f"{tid}.md")
        if os.path.isfile(rec):
            p.run("Review at the risk tier", "aidlc-tier-review", "tier_check.py", root + tk + args + ["--review"])
        else:
            p.run("Risk tier of the change", "aidlc-tier-review", "tier_check.py", args)
            p.add("Review record at the tier", "MANUAL", f"construction/reviews/{tid}.md: a person who did not write it ticks the checklist (R6)")
        p.run("Mutation gate on critical modules", "aidlc-mutation-gate", "mutation_check.py", root + tk + args + ["--verify"])
    else:
        p.add("Ticket, plan, tests first, batch, tier, mutation", "WARN",
              "name the ticket in --scope (e.g. 'T-003, PR #42') to run the Phase 3 checks")
    p.run("Diff guard (secrets, debug code, conflict markers)", "aidlc-code-review", "diff_guard.py", args)
    if fast:
        pass                                          # test_first.py has matched each criterion to its tests
    elif a.tests:
        p.run("Criteria have tests in code", "aidlc-tdd-acceptance", "ac_test_coverage.py",
              ["--stories", os.path.join(F, "inception", "user-stories.md"), "--tests", a.tests[0]], warn=True)
    else:
        p.add("Criteria have tests in code", "WARN", "pass --tests <folder> to run ac_test_coverage.py")
    doing = [t["id"] for t in S.tasks(F) if t["status"] == "in-progress"]
    p.ok("The change names its task", bool(doing) or bool(a.scope) or fast, f"in progress: {', '.join(doing)}" if doing else
         "no task is in progress; say which task or defect this change serves (R12)", warn=True)
    p.add("Reviewer sub-agent report", "MANUAL", "aidlc-code-review dispatches aidlc-reviewer-agent; attach its findings")
    p.add("Project checks (build, tests, lint, CI)", "MANUAL", "paste the results; this script does not run them")
    base = a.base or aidlc_config.load().get("project", {}).get("default_branch", "main")
    if aidlc_develop.review_source(a._repo, base, aidlc_config.load()) == "pull_request":
        pr = re.search(r"(?i)\bPR\s*#?(\d+)|#(\d+)", a.scope or "")
        p.run("Approved on the pull request by someone who did not write it", "aidlc-tier-review", "pr_review_check.py",
              ["--base", base] + (["--pr", pr.group(1) or pr.group(2)] if pr else []))
    else:
        p.add("Human reviewer is not the author", "MANUAL",
              "rule R6. `Reviewed by:` is typed text, which no script can verify; a team sets [review] source = \"pull_request\"")


def launch_args(a):
    return ["--root", a._F] + (["--base", a.base] if a.base else [])


def g4(p, F, a):
    J = lambda *x: os.path.join(F, *x)
    a._F = F
    if aidlc_develop.is_git(a._repo):
        p.run("Release candidate: merged, reviewed at tier, flags and rollbacks", "aidlc-release-candidate",
              "release_manifest.py", ["check"] + launch_args(a))
        p.run("Full suite green on this RC, mutation re-checked, gaps closed", "aidlc-release-assurance",
              "assurance_check.py", launch_args(a))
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
    rb = glob.glob(J("operations", "runbooks", "*.md"))
    p.ok("Runbooks written", bool(rb), f"{len(rb)} runbook(s)", warn=True)
    p.ok("Observability plan written", os.path.isfile(J("operations", "observability.md")), "operations/observability.md", warn=True)
    high = [t.get("id", "") for t in S.threats(F) if t.get("status", "").lower() == "open" and t.get("risk", "").lower() == "high"]
    p.ok("No open High threat", not high, ", ".join(high), warn=False)
    envs = [e for e in aidlc_config.load().get("environments", []) if e.get("ai_may_deploy")]
    p.ok("The AI does not deploy (R9)", not envs, "ai_may_deploy is true for: " + ", ".join(e["name"] for e in envs) if envs
         else "a person runs the deploy command after approval")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("gate", choices=list(NAMES))
    ap.add_argument("--root", required=True, help="feature folder, number (003) or name")
    ap.add_argument("--scope", default="", help="what is being approved, e.g. 'UOW-1' or 'T-012, PR #42'")
    ap.add_argument("--base", help="G3: git ref the change is compared with; G4/G5: the release base (default: last v* tag, else the default branch)")
    ap.add_argument("--tests", nargs="*", default=[], help="G3: folder with the change's tests")
    ap.add_argument("--allow-open-tasks", action="store_true", help="G4/G5: releasing one unit while others are open")
    ap.add_argument("--format", default="md", choices=["md", "json"])
    a = ap.parse_args()
    cfg = aidlc_config.load()
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg))
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    rows = S.gates(F, cfg["specs"]["gate_log"])
    p = Pack()
    fast = aidlc_develop.is_fast(F) and a.gate in ("G1", "G2")
    prior = None if fast else PRIOR.get(a.gate)
    if prior:
        got = approved(rows, prior)
        p.ok(f"{prior} {NAMES[prior]} approved", bool(got),
             f"{got[-1].get('date', '')} by {got[-1].get('approver', '?')}" if got else f"no approved {prior} row in the gate log")
    unread = sorted({r["gate"] for r in S.unread(rows) if r["gate"] < a.gate})
    if unread:
        p.add("Earlier gates read by a person", "WARN", f"{', '.join(unread)} approved by delegation: no person read it. Whoever approves "
              f"{a.gate} is the first to see what they cover: show it to them")
    a._repo = aidlc_config.load().get("_repo_root", ".")
    (fast_page if fast else {"G1": g1, "G2": g2, "G3": g3, "G4": g4, "G5": g5}[a.gate])(p, F, a)

    questions = S.open_questions(F)
    conditions = open_conditions(rows)
    crs = [r for r in S.change_requests(F) if r.get("status", "").lower().startswith("proposed")]
    people = cfg.get("people", {})
    who = ["one named person, for G1 and G2 together"] if fast else [f"{k.replace('_', ' ')}" + (f" ({people[k]})" if people.get(k) else "") for k in APPROVERS[a.gate]] or \
          ["a developer who did not write the change"]
    fails = [r for r in p.rows if r["result"] == "FAIL"]
    name = os.path.basename(os.path.normpath(F))
    if a.format == "json":
        print(json.dumps({"gate": a.gate, "feature": name, "checks": p.rows, "open_questions": questions,
                          "open_conditions": conditions, "proposed_change_requests": crs, "approvers": who,
                          "ready": not fails}, indent=2))
        sys.exit(1 if fails else 0)
    print(f"# Gate pack: {a.gate} {NAMES[a.gate]} ({name})\n")
    print(f"Scope: {a.scope or 'the whole feature (say which unit if it is less)'}\n")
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
        page = subprocess.run([sys.executable, os.path.join(SKILLS, "aidlc-fast-lane", "scripts", "change_check.py"), "--root", F], capture_output=True, text=True)
        mark = (re.search(r"page [0-9a-f]{12}", page.stdout) or ["page ?"])[0]
        for g in ("G1", "G2"):
            print(f"| {g} | {datetime.date.today().isoformat()} | <approved / approved-with-conditions / rejected> | <name (role)> | "
                  f"fast lane, T-001 | change.md, {mark} | <conditions> |")
        print("\n(Both rows in one edit, on one person's words. This pack is evidence, not an approval.)")
        sys.exit(1 if fails else 0)
    print(f"| {a.gate} | {datetime.date.today().isoformat()} | <approved / approved-with-conditions / rejected> | <name (role)> | "
          f"{a.scope or '<scope>'} | <evidence from the table above> | <conditions, accepted risks> |")
    print("\n(This pack is evidence. Only a row in the gate log is an approval.)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
