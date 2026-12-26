#!/usr/bin/env python3
"""Plan a run: every step from here to the next gate (G1 or G2), and the few places where a person must answer.

Usage:
  aidlc_run.py plan     --root NNN [--lane feature|small] [--ui yes|no] [--format md|json]
  aidlc_run.py asked    --root NNN --round questions|review|decisions|extra --items "8 questions, CON-1"
  aidlc_run.py answered --root NNN --round questions|review|decisions|extra --by "<name>"

A run (/aidlc-run) does the steps one after another and keeps its questions for a round, instead of stopping after each
step. The rounds, and what a person settles in each:
  questions   before the requirements are drafted: what the intent leaves open (a small change skips it)
  review      before the brief: the draft itself, contradictions, high gaps, risks to accept
  decisions   before the design is written: every D-n, whether there is a UI, and what the design, test and contract steps would ask
  extra       anything that cannot wait (framework section 3, Runs)
`plan` reads the feature's files, so a run can stop and go on in another session. A step is done when its file is written;
it stays a draft until its gate. When all steps are done it runs the gate pack and lists the FAIL rows still to fix.
`asked` and `answered` keep run.md in the feature folder, with times, so the waiting can be measured. `answered` is for a
person's words in the conversation (R4): it refuses an AI's name and records no approval.
Exit 0 with a plan; 1 when the arguments or the feature are wrong.
"""
import argparse, datetime, glob, json, os, re, subprocess, sys

import aidlc_config, aidlc_develop as D, aidlc_specs as S

ROUNDS = ("questions", "review", "decisions", "extra")
HEAD = "# Run log\n\n| Round | Asked | Items | Answered by | Answered |\n|---|---|---|---|---|\n"


def log_path(F):
    return os.path.join(F, "run.md")


def log_rows(F):
    return S.table_rows(S.read(log_path(F)), rf"^({'|'.join(ROUNDS)})$")


def setting(F, name):
    return D.field(S.read(log_path(F)), name).lower()


def set_setting(F, name, value):
    text = S.read(log_path(F)) or HEAD
    line = f"{name}: {value}"
    text = re.sub(rf"(?m)^{name}:.*$", line, text) if re.search(rf"(?m)^{name}:", text) else text.replace("# Run log\n", f"# Run log\n{line}\n", 1)
    S.write(log_path(F), text)


def waiting(F):
    return [r for r in log_rows(F) if not r.get("answered by")]


def stops(F):
    """(rounds asked, hours a person was waited for), for aidlc_metrics.py. None when no run was logged."""
    rows, hours = log_rows(F), 0.0
    for r in rows:
        try:
            a, b = (datetime.datetime.fromisoformat(r[k]) for k in ("asked", "answered"))
            hours += max((b - a).total_seconds(), 0) / 3600
        except (KeyError, ValueError):
            pass
    return (len(rows), round(hours, 1)) if rows else None


# --- the steps --------------------------------------------------------------------------------------------------
def step(name, done, skill, role, note="", check=""):
    return {"kind": "step", "name": name, "done": bool(done), "skill": skill, "role": role, "note": note, "check": check}


def round_(F, name, settled, ask):
    """settled: later work shows the round happened, for a feature that began without a run. An open row always waits."""
    rows = [r for r in log_rows(F) if r["round"] == name]
    is_open = any(not r.get("answered by") for r in rows)
    return {"kind": "round", "name": name, "done": not is_open and (bool(rows) or settled), "waiting": is_open, "ask": ask}


def analyze(F, lane):
    has = lambda *p: os.path.isfile(os.path.join(F, "inception", *p))
    many = len(S.sources(F)) > 1
    out = [step("Restate the intent; register, classify and extract its material when it has any", has("intent.md") and (has("extracted.md") or not has("sources.md")),
                "aidlc-requirements-analysis stage 1, aidlc-requirements-extraction", "Analyst", "Material: conversations, documents, tickets, code",
                "source_check.py, when there is material")]
    if many and lane != "small":
        out.append(step("Compare the sources", has("research-synthesis.md"), "aidlc-research-synthesis", "Analyst", "", "source_check.py"))
    if lane != "small":
        out.append(round_(F, "questions", has("requirements.md"),
                          "What the intent leaves open: the clarifying questions of aidlc-requirements-analysis stage 2 and of aidlc-question-sweep, "
                          "merged and ranked, at most 8, each with options and a suggested default"))
    out += [
        step("Draft the requirements", has("requirements.md"), "aidlc-requirements-analysis stage 3", "Analyst",
             "Small change: draft from the intent; each default is an assumption (A-n)" if lane == "small" else ""),
        step("Risks, dependencies and blockers", S.risks(F), "aidlc-risk-identification", "Analyst", "", "risk_check.py"),
        step("Stories and units, as drafts", S.stories(F) and S.units(F), "aidlc-requirements-analysis stage 4", "Analyst"),
        step("Gaps, on the requirements and the stories", has("gap-analysis.md"), "aidlc-gap-analysis, aidlc-question-sweep", "Analyst",
             "Small change: the \"always\" lenses only" if lane == "small" else "", "gap_check.py"),
        round_(F, "review", has("validation.md"),
               "The draft, to strike or correct (weakest sources first); contradictions to decide; high gaps and their questions; assumptions; high risks to accept by name"),
        step("Record the review and correct what it changed", has("validation.md"), "aidlc-stakeholder-validation", "Analyst",
             "Read-backs to people who are not here become messages to send", "brief_check.py --validation"),
        step("Requirements brief", has("requirements-brief.md"), "aidlc-requirements-brief", "Analyst", "", "brief_check.py"),
    ]
    return out


def ideate(F, _lane):
    J = lambda *p: os.path.join(F, *p)
    note = S.read(J("construction", "design-note.md"))
    rows = S.table_rows(S.section(note, "Decisions"), r"^D-\d+$")
    status = lambda r: r.get("status", "").strip().lower()
    yes = lambda v: v.strip().lower() in ("yes", "y", "true")
    units = [u for u in S.units(F) if u not in S.not_applicable(F)["units"]]
    lacks = lambda name: [u for u in units if not os.path.isfile(J("construction", u, name))]
    no_adr = [r["id"] for r in rows if status(r) == "chosen" and yes(r.get("adr needed", "")) and not re.search(r"ADR-\d+", r.get("adr", ""))]
    designed = any(fs for _, _, fs in os.walk(J("design")))
    ui = setting(F, "UI") or ("yes" if designed else "")
    out = [step("List every open decision, with options and the critic's case", rows and all(status(r) != "open" for r in rows) or "no open decision" in note.lower(),
                "aidlc-design-decisions steps 1-3", "Architect", "One critic per decision, in parallel. None to make: write \"No open decision\" in the design note",
                "decisions_check.py"),
           round_(F, "decisions", bool(note) and all(status(r) in ("chosen", "deferred") for r in rows) and bool(ui),
                  "Every D-n: the recommendation, the critic's strongest point, what would make it wrong. Whether the feature has a UI. "
                  "And, with defaults, what the design brief, architecture, contract and test strategy steps would ask"),
           step("Record the choices and their ADRs", rows and all(status(r) in ("chosen", "deferred") for r in rows) and not no_adr or (note and not rows),
                "aidlc-design-decisions steps 4-5, aidlc-adr-records", "Architect", "ADR missing for " + ", ".join(no_adr) if no_adr else "", "decisions_check.py")]
    if ui != "no":
        out.append(step("Design: brief, flows and screens, HTML, traceability" + ("" if ui else " (only when there is a UI)"),
                        "Result: PASS" in S.read(J("design", "traceability.md")),
                        "aidlc-design-brief, aidlc-screen-specs, aidlc-html-design, aidlc-design-traceability", "Designer",
                        "With no design system, aidlc-visual-direction comes first and its choice is an extra round. So is a prototype that real users must try",
                        "design_trace.py"))
        out.append(step("Critique of the rendered screens" + ("" if ui else " (only when there is a UI)"), os.path.isfile(J("design", "critique.md")),
                        "aidlc-design-critique", "Designer", "Fix what is measured or seen; leave opinions open for the G2 pack", "critique_check.py"))
    tier3 = [r["id"] for r in rows if yes(r.get("tier 3", ""))]
    parts = S.read(J("construction", "breakdown.md"))
    if parts:      # only a complex change has one
        out.append(step("Technical breakdown: components, seams, spikes, steps", S.table_rows(parts, r"^STEP-\d+$"),
                        "aidlc-technical-breakdown, aidlc-spike, aidlc-build-sequence", "Architect", "", "breakdown_check.py"))
    out.append(step("Domain model and contract, per unit", units and not lacks("domain-model.md") or not units, "aidlc-domain-api-design", "Architect",
                    "Architecture document and diagrams only when the system's shape changes; a change too complex to slice into tasks gets aidlc-technical-breakdown first" + (f". To do: {', '.join(lacks('domain-model.md'))}" if units else ""),
                    "openapi_check.py"))
    if tier3 or os.path.isfile(J("construction", "threat-model.md")):
        out.append(step("Threat model", os.path.isfile(J("construction", "threat-model.md")), "aidlc-threat-model", "Architect",
                        "Tier 3: " + ", ".join(tier3) if tier3 else "", "threat_check.py"))
    out += [
        step("Test plan", os.path.isfile(J("qa", "test-plan.md")), "aidlc-test-strategy", "QA"),
        step("Test cases", S.test_cases(F), "aidlc-test-case-design", "QA", "", "tc_check.py"),
        step("One spec per unit", not lacks("spec.md"), "aidlc-agent-spec", "Architect", "To do: " + ", ".join(lacks("spec.md")) if units else "", "spec_check.py"),
        step("Task breakdown", S.tasks(F), "aidlc-task-breakdown", "Architect", "", "tasks_check.py"),
    ]
    return out


def pack(F, gate):
    """The gate pack's FAIL rows, or None when it could not run."""
    here = os.path.dirname(os.path.abspath(__file__))
    p = subprocess.run([sys.executable, os.path.join(here, "aidlc_gate.py"), gate, "--root", F, "--format", "json"], capture_output=True, text=True)
    try:
        return [f"{r['check']}: {r['detail']}" for r in json.loads(p.stdout)["checks"] if r["result"] == "FAIL"]
    except (ValueError, KeyError):
        return None


def make_plan(F, gate_log):
    ok = {r["gate"] for r in S.gates(F, gate_log) if r["decision"].startswith("approved")}
    lane = setting(F, "Lane") or "feature"
    num = os.path.basename(os.path.normpath(F))[:3]
    if D.is_fast(F):
        return {"gate": None, "state": "beyond", "say": f"This is a fast-lane page, with no run of its own. Type /aidlc-fast {num}"}
    if "G2" in ok:
        return {"gate": None, "state": "beyond", "say": f"G2 is approved. A run ends here: each ticket has its own two human steps. Type /aidlc-develop {num}"}
    gate = "G2" if "G1" in ok else "G1"
    items = (ideate if gate == "G2" else analyze)(F, lane)
    late = [r for r in waiting(F) if r["round"] not in [i["name"] for i in items if i["kind"] == "round"]]
    out = {"gate": gate, "lane": lane, "done": [i["name"] for i in items if i["done"]], "now": [], "stop": None, "fix": []}
    open_round = next((i for i in items if i["kind"] == "round" and i["waiting"]), None)
    if late or open_round:
        r = late[0] if late else next(x for x in waiting(F) if x["round"] == open_round["name"])
        out.update(state="waiting", stop=open_round or {"kind": "round", "name": r["round"], "ask": r.get("items", "")},
                   say=f"Waiting for a person: round `{r['round']}`, asked {r.get('asked', '?')} ({r.get('items', '')})")
        return out
    for i in items:
        if i["done"]:
            continue
        if i["kind"] == "round":
            out["stop"] = i
            break
        out["now"].append(i)
    if out["now"] or out["stop"]:
        out.update(state="run", say=f"{len(out['now'])} step(s) to run now, then " + (f"stop for round `{out['stop']['name']}`" if out["stop"] else f"the {gate} pack"))
        return out
    out["fix"] = pack(F, gate)
    if out["fix"] is None:
        out.update(state="fix", fix=["the gate pack could not run"], say=f"Run aidlc_gate.py {gate} by hand and read its error")
    elif out["fix"]:
        out.update(state="fix", say=f"Every step is written; {len(out['fix'])} FAIL row(s) in the {gate} pack to fix")
    else:
        out.update(state="ready", say=f"{gate} is ready to present. A person types /aidlc-gate {gate} {num}")
    last = [r for r in S.gates(F, gate_log) if r["gate"] == gate][-1:]
    if last and last[0]["decision"] == "rejected":
        out["say"] += f". It was rejected on {last[0].get('date', '?')} ({last[0].get('notes') or last[0].get('evidence') or 'no reason recorded'}): say what changed since"
    return out


def show(F, p):
    print(f"# Run plan: {os.path.basename(os.path.normpath(F))}" + (f", to {p['gate']} ({p['lane']} lane)" if p["gate"] else "") + "\n")
    if p.get("done"):
        print("Done: " + "; ".join(p["done"]) + ".\n")
    if p.get("now"):
        print("Run now, in this order, without stopping between them:\n\n| # | Step | Skill | Role | Then check | Note |\n|---|---|---|---|---|---|")
        for n, i in enumerate(p["now"], 1):
            print(f"| {n} | {i['name']} | {i['skill']} | {i['role']} | {i['check'] or '-'} | {i['note']} |")
        print()
    if p.get("stop") and p["state"] == "run":
        print(f"Then stop: round `{p['stop']['name']}`. Ask, all at once: {p['stop']['ask']}.\n")
    for x in p.get("fix") or []:
        print("FIX:", x)
    print("Result:", p["say"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["plan", "asked", "answered"])
    ap.add_argument("--root", required=True, help="feature folder, number (003) or name")
    ap.add_argument("--round", choices=ROUNDS)
    ap.add_argument("--items", default="", help="asked: what the round holds, in a few words")
    ap.add_argument("--by", default="", help="answered: the person who answered")
    ap.add_argument("--lane", choices=["feature", "small"], help="plan: remember the size; small shortens Analyze")
    ap.add_argument("--ui", choices=["yes", "no"], help="plan: remember whether the feature has a UI")
    ap.add_argument("--format", default="md", choices=["md", "json"])
    a = ap.parse_args()
    cfg = aidlc_config.load()
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg))
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    if a.action == "plan":
        for name, value in (("Lane", a.lane), ("UI", a.ui)):
            if value:
                set_setting(F, name, value)
        p = make_plan(F, cfg["specs"]["gate_log"])
        print(json.dumps(p, indent=2)) if a.format == "json" else show(F, p)
        return
    if not a.round:
        sys.exit("name the --round")
    now = datetime.datetime.now().isoformat(timespec="minutes")
    text = S.read(log_path(F)) or HEAD
    unanswered = [r for r in waiting(F) if r["round"] == a.round]
    if a.action == "asked":
        if not a.items.strip():
            sys.exit("say what the round holds: --items \"8 questions, CON-1\"")
        if waiting(F):
            sys.exit(f"round `{waiting(F)[0]['round']}` is still waiting for an answer: one round at a time")
        items = re.sub(r"\s+", " ", a.items).replace("|", "\\|").strip()
        S.write(log_path(F), text.rstrip("\n") + f"\n| {a.round} | {now} | {items} | | |\n")
        print(f"Round `{a.round}` asked at {now}. Stop here and wait for the person.")
        return
    by = re.sub(r"\s+", " ", a.by).replace("|", "/").strip()
    if not by or by.startswith("<") or D.is_ai(by):
        sys.exit("--by names the person who answered in the conversation (R4); an AI never answers a round")
    if not unanswered:
        sys.exit(f"round `{a.round}` is not waiting for an answer")
    S.write(log_path(F), re.sub(rf"(?m)^(\| {a.round} \| [^|]* \| .*?) \| \| \|$", lambda m: f"{m.group(1)} | {by} | {now} |", text, count=1))
    print(f"Round `{a.round}` answered by {by}. Write the answers into their files, then plan again.")


if __name__ == "__main__":
    main()
