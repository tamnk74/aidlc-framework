#!/usr/bin/env python3
"""Pre-deploy gate across AI-DLC artifacts.

Usage: predeploy_check.py --root aidlc/specs/NNN-slug [--allow-open-tasks]
Checks: tasks done, QA recommendation GO and fresh, no open Critical/Major defects,
deployment plan sections, runbooks and SLO doc present, ADR status.
Exit 1 if any FAIL.
"""
import argparse, glob, os, re, sys
import sys as _sys
_sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config  # project config: aidlc/config.toml


adr_dir = aidlc_config.adr_dir


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def tasks(path):
    header, out = None, []
    for ln in open(path, encoding="utf-8"):
        if ln.strip().startswith("|"):
            c = cells(ln)
            low = [x.lower() for x in c]
            if "id" in low and "depends" in low and "est" in low:
                header = low
            elif header and re.match(r"^T-\w+", c[0]):
                out.append(dict(zip(header, c)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, help="feature spec folder, e.g. aidlc/specs/001-order-cancellation")
    ap.add_argument("--allow-open-tasks", action="store_true")
    a = ap.parse_args()
    R = a.root
    res = []  # (level, name, detail)

    def add(level, name, detail=""):
        res.append((level, name, detail))

    tp = os.path.join(R, "construction", "tasks.md")
    if os.path.exists(tp):
        ts = tasks(tp)
        openx = [t["id"] for t in ts if t.get("status", "todo").strip().lower().replace(" ", "-") != "done"]
        if openx and not a.allow_open_tasks:
            add("FAIL", "All tasks done", f"{len(openx)} open: {', '.join(openx[:10])}")
        elif openx:
            add("WARN", "Open tasks allowed by flag", f"{len(openx)} open")
        else:
            add("PASS", "All tasks done", f"{len(ts)} tasks")
    else:
        add("WARN", "Tasks file", "construction/tasks.md not found")

    rp = os.path.join(R, "qa", "release-readiness.md")
    if os.path.exists(rp):
        t = open(rp, encoding="utf-8").read()
        m = re.search(r"Recommendation:\s*(GO(?: with accepted risks)?|NO-GO)", t)
        ok = bool(m) and not m.group(1).startswith("NO-GO")
        add("PASS" if ok else "FAIL", "QA release readiness", m.group(1) if m else "no recommendation found")
        resf = os.path.join(R, "qa", "results.csv")
        if os.path.exists(resf) and os.path.getmtime(resf) > os.path.getmtime(rp) + 1:
            add("WARN", "QA report freshness", "results.csv is newer than release-readiness.md; re-run the gate")
    else:
        add("FAIL", "QA release readiness", "qa/release-readiness.md not found")

    bad = []
    for f in glob.glob(os.path.join(R, "qa", "defects", "DEF-*.md")):
        t = open(f, encoding="utf-8").read()
        sev = re.search(r"^Severity:\s*(\w+)", t, re.M)
        st = re.search(r"^Status:\s*(\S+)", t, re.M)
        if sev and st and sev.group(1).lower() in ("critical", "major") and st.group(1).lower() in ("open", "in-progress", "fixed", "reopened"):
            bad.append(os.path.basename(f)[:8])
    add("FAIL" if bad else "PASS", "No open Critical/Major defects", ", ".join(bad) or "none")

    dp = os.path.join(R, "operations", "deployment-plan.md")
    if os.path.exists(dp):
        t = open(dp, encoding="utf-8").read().lower()
        missing = [s for s in ["environments", "pipeline", "release strategy", "migration", "configuration", "rollback",
                               "verification", "monitoring", "approvals", "risks"] if not re.search(rf"^#+\s*{s}", t, re.M)]
        add("FAIL" if missing else "PASS", "Deployment plan sections", ("missing: " + ", ".join(missing)) if missing else "complete")
        if re.search(r"^Status:\s*Draft", open(dp, encoding="utf-8").read(), re.M | re.I):
            add("WARN", "Deployment plan status", "still Draft; needs validation")
    else:
        add("FAIL", "Deployment plan", "operations/deployment-plan.md not found")

    rb = glob.glob(os.path.join(R, "operations", "runbooks", "*.md"))
    add("PASS" if rb else "WARN", "Runbooks", f"{len(rb)} found" if rb else "none; on-call has nothing to follow")
    add("PASS" if os.path.exists(os.path.join(R, "operations", "observability.md")) else "WARN", "Observability / SLO document",
        "present" if os.path.exists(os.path.join(R, "operations", "observability.md")) else "operations/observability.md not found")

    prop = []
    for f in glob.glob(os.path.join(adr_dir(R), "[0-9][0-9][0-9][0-9]-*.md")):
        t = open(f, encoding="utf-8").read()
        s = re.search(r"^Status:\s*(\w+)", t, re.M)
        if s and s.group(1).lower() == "proposed":
            prop.append(os.path.basename(f)[:4])
    if prop:
        add("WARN", "ADRs still proposed", "ADR-" + ", ADR-".join(prop))

    print("# Pre-deploy check\n\n| Check | Result | Detail |\n|---|---|---|")
    for l, n, d in res:
        print(f"| {n} | {l} | {d} |")
    fails = [r for r in res if r[0] == "FAIL"]
    print(f"\nResult: {'NOT READY - ' + str(len(fails)) + ' check(s) failed' if fails else 'READY for approval'}")
    print("(Production deployment still requires explicit human approval.)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
