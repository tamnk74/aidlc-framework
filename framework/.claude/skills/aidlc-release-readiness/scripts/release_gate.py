#!/usr/bin/env python3
"""Evaluate AI-DLC release readiness (QA exit criteria) from the artifacts.

Usage:
  release_gate.py --root aidlc/specs/NNN-slug [--min-pass-must 100] [--min-pass-all 95]
      [--max-open-critical 0] [--max-open-major 0] [--allow-open-tasks]

Reads qa/test-cases.md, qa/results.csv (latest row per TC wins), qa/defects/DEF-*.md,
inception/user-stories.md, construction/tasks.md, qa/design-review.md (if present).
Prints the evidence and a PROPOSED recommendation: GO, GO with accepted risks, or NO-GO.
The recommendation in release-readiness.md and the G4 approval are human decisions.
Exit 1 when the proposal is NO-GO.
"""
import argparse, csv, glob, os, re, sys
import sys as _sys
_sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config  # project config: aidlc/config.toml

OPEN = ("open", "in-progress", "fixed", "reopened")


def rows(path, first):
    header, out = None, []
    if not os.path.exists(path):
        return out
    for ln in open(path, encoding="utf-8"):
        s = ln.strip()
        if not s.startswith("|"):
            continue
        c = [x.strip() for x in s.strip("|").split("|")]
        if re.match(first, c[0]):
            if header:
                out.append(dict(zip(header, c)))
        elif not set(c[0]) <= set("-: "):
            header = [x.lower() for x in c]
    return out


def stories(path):
    out = {}
    if not os.path.exists(path):
        return out
    for p in re.split(r"(?m)^##\s+(?=US-\d+)", open(path, encoding="utf-8").read())[1:]:
        sid = re.match(r"US-\d+", p).group(0)
        pr = re.search(r"\*\*Priority:\*\*\s*(\w+)", p)
        acs, on = [], False
        for line in p.splitlines():
            if re.search(r"acceptance criteria", line, re.I):
                on = True
                continue
            if on:
                m = re.match(r"^\s*(\d+)\.\s+(.+)", line)
                if m:
                    acs.append(f"{sid}.{m.group(1)}")
                elif line.startswith("**") and acs:
                    on = False
        out[sid] = {"priority": pr.group(1) if pr else "?", "acs": acs}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, help="feature spec folder, e.g. aidlc/specs/001-order-cancellation")
    QA = aidlc_config.load()["qa"]  # defaults from aidlc/config.toml [qa]
    ap.add_argument("--min-pass-must", type=float, default=QA["min_pass_must"])
    ap.add_argument("--min-pass-all", type=float, default=QA["min_pass_all"])
    ap.add_argument("--max-open-critical", type=int, default=QA["max_open_critical"])
    ap.add_argument("--max-open-major", type=int, default=QA["max_open_major"])
    ap.add_argument("--allow-open-tasks", action="store_true")
    a = ap.parse_args()
    J = lambda *p: os.path.join(a.root, *p)
    res = []  # (level, check, detail)  level: PASS, RISK (acceptable with sign-off), FAIL

    cases = {r["id"]: r for r in rows(J("qa", "test-cases.md"), r"^TC-\d+")}
    latest = {}
    if os.path.exists(J("qa", "results.csv")):
        for r in csv.DictReader(open(J("qa", "results.csv"), encoding="utf-8")):
            latest[r["tc"]] = r
    ok = lambda i: latest.get(i, {}).get("result") in ("PASS", "ACCEPTED")
    if not cases:
        res.append(("FAIL", "Test cases", "qa/test-cases.md has no TC rows"))
    else:
        must = [k for k, v in cases.items() if v.get("priority", "").lower().startswith("must")]
        pm = 100 * sum(map(ok, must)) / len(must) if must else 100
        pa = 100 * sum(map(ok, cases)) / len(cases)
        res.append(("PASS" if pm >= a.min_pass_must else "FAIL", f"Must cases pass >= {a.min_pass_must:g}%",
                    f"{sum(map(ok, must))}/{len(must)} ({pm:.0f}%)"))
        res.append(("PASS" if pa >= a.min_pass_all else "RISK", f"All cases pass >= {a.min_pass_all:g}%",
                    f"{sum(map(ok, cases))}/{len(cases)} ({pa:.0f}%)"))
        accepted = [k for k in cases if latest.get(k, {}).get("result") == "ACCEPTED"]
        if accepted:
            res.append(("RISK", "Cases accepted without passing", ", ".join(accepted)))
        not_run = [k for k in must if k not in latest]
        if not_run:
            res.append(("FAIL", "Must cases not run", ", ".join(not_run[:20])))

    S = stories(J("inception", "user-stories.md"))
    must_acs = [ac for s in S.values() if s["priority"].lower().startswith("must") for ac in s["acs"]]
    proven = set()
    for k, v in cases.items():
        if ok(k):
            proven |= set(re.findall(r"US-\d+\.\d+", v.get("covers", "")))
    gap = [ac for ac in must_acs if ac not in proven]
    if must_acs:
        res.append(("PASS" if not gap else "FAIL", "Every Must AC proven by a passing case",
                    f"{len(must_acs) - len(gap)}/{len(must_acs)}" + (f"; missing {', '.join(gap[:15])}" if gap else "")))

    op = {"critical": [], "major": [], "minor": [], "trivial": []}
    for f in glob.glob(J("qa", "defects", "DEF-*.md")):
        t = open(f, encoding="utf-8").read()
        sev = (re.search(r"(?mi)^Severity:\s*(\w+)", t) or [None, ""])[1].lower()
        st = (re.search(r"(?mi)^Status:\s*(\S+)", t) or [None, ""])[1].lower()
        if st in OPEN and sev in op:
            op[sev].append(os.path.basename(f)[:8])
    res.append(("PASS" if len(op["critical"]) <= a.max_open_critical else "FAIL", f"Open Critical <= {a.max_open_critical}",
                ", ".join(op["critical"]) or "none"))
    res.append(("PASS" if len(op["major"]) <= a.max_open_major else "FAIL", f"Open Major <= {a.max_open_major}",
                ", ".join(op["major"]) or "none"))
    if op["minor"] or op["trivial"]:
        res.append(("RISK", "Open Minor/Trivial (known issues)", ", ".join(op["minor"] + op["trivial"])))

    tasks = rows(J("construction", "tasks.md"), r"^T-\w+")
    if tasks:
        openx = [t["id"] for t in tasks if t.get("status", "todo").lower().replace(" ", "-") != "done"]
        res.append(("PASS" if not openx else ("RISK" if a.allow_open_tasks else "FAIL"), "All tasks done",
                    f"{len(openx)} open: {', '.join(openx[:10])}" if openx else f"{len(tasks)} tasks"))

    dr = J("qa", "design-review.md")
    if os.path.exists(dr):
        t = open(dr, encoding="utf-8").read()
        mism = len(re.findall(r"\|\s*MISMATCH\s*\|", t))
        res.append(("PASS" if not mism else "RISK", "Design review of the build", f"{mism} mismatches" if mism else "all MATCH"))

    for up in (J("inception", "user-stories.md"), J("qa", "test-cases.md")):
        if os.path.exists(up) and os.path.exists(J("qa", "results.csv")) and os.path.getmtime(up) > os.path.getmtime(J("qa", "results.csv")) + 1:
            res.append(("RISK", "Freshness", f"{os.path.basename(up)} changed after the last recorded result; re-run affected cases"))

    print("# Release readiness evidence\n\n| Check | Result | Detail |\n|---|---|---|")
    for l, n, d in res:
        print(f"| {n} | {l} | {d} |")
    fails = [r for r in res if r[0] == "FAIL"]
    risks = [r for r in res if r[0] == "RISK"]
    prop = "NO-GO" if fails else ("GO with accepted risks" if risks else "GO")
    print(f"\nProposed recommendation: {prop}")
    print("(QA writes the recommendation in release-readiness.md; PO and QA lead approve G4. Risks need a named owner.)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
