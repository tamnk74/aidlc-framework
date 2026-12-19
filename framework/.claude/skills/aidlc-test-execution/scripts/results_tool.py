#!/usr/bin/env python3
"""Record AI-DLC test results, log defects, and summarize a test run.

Usage:
  results_tool.py record aidlc/specs/NNN-slug/qa/results.csv --run R-2026-12-12 --build <sha|tag> --env local \
      TC-001=PASS TC-002=FAIL:DEF-0003 TC-004=BLOCKED "TC-005=SKIPPED:not in this build"
  results_tool.py defect aidlc/specs/NNN-slug/qa/defects "Order total ignores discount" --severity Major \
      --tc TC-002 --ac US-003.2 --build <sha> [--priority High]
  results_tool.py summary aidlc/specs/NNN-slug/qa/results.csv --cases aidlc/specs/NNN-slug/qa/test-cases.md --defects aidlc/specs/NNN-slug/qa/defects

Results: PASS, FAIL, BLOCKED, SKIPPED, ACCEPTED. After the colon: a DEF id for FAIL, otherwise a note.
Severity: Critical, Major, Minor, Trivial. Defect statuses: open, in-progress, fixed, reopened, closed, accepted.
The latest row per TC wins in the summary.
"""
import argparse, csv, datetime, glob, os, re, sys

RESULTS = ("PASS", "FAIL", "BLOCKED", "SKIPPED", "ACCEPTED")
SEVERITIES = ("Critical", "Major", "Minor", "Trivial")
OPEN = ("open", "in-progress", "fixed", "reopened")
FIELDS = ["run", "date", "tc", "result", "build", "env", "defect", "note"]


def test_cases(path):
    header, rows = None, {}
    if not path or not os.path.exists(path):
        return rows
    for ln in open(path, encoding="utf-8"):
        s = ln.strip()
        if not s.startswith("|"):
            continue
        c = [x.strip() for x in s.strip("|").split("|")]
        if re.match(r"^TC-\d+", c[0]):
            if header:
                rows[c[0]] = dict(zip(header, c))
        elif not set(c[0]) <= set("-: "):
            header = [x.lower() for x in c]
    return rows


def latest(path):
    out = {}
    if os.path.exists(path):
        for r in csv.DictReader(open(path, encoding="utf-8")):
            out[r["tc"]] = r
    return out


def defects(folder):
    out = []
    for f in sorted(glob.glob(os.path.join(folder, "DEF-*.md"))):
        t = open(f, encoding="utf-8").read()
        g = lambda k: (re.search(rf"(?mi)^{k}:\s*(.+)$", t) or [None, ""])[1].strip()
        out.append({"id": os.path.basename(f)[:8], "title": (re.search(r"^#\s*(.+)", t, re.M) or [None, ""])[1],
                    "severity": g("Severity"), "status": g("Status").lower(), "tc": g("Test case")})
    return out


def cmd_record(a):
    new = not os.path.exists(a.file)
    os.makedirs(os.path.dirname(a.file) or ".", exist_ok=True)
    today = datetime.date.today().isoformat()
    rows = []
    for item in a.items:
        m = re.match(r"^(TC-\d+)=(\w+)(?::(.*))?$", item)
        if not m or m.group(2).upper() not in RESULTS:
            sys.exit(f"Bad item '{item}'. Use TC-001=PASS or TC-002=FAIL:DEF-0003")
        res, extra = m.group(2).upper(), (m.group(3) or "").strip()
        is_def = bool(re.match(r"^DEF-\d+$", extra))
        if res == "FAIL" and not is_def:
            print(f"warning: {m.group(1)} FAIL without a DEF id; log the defect and record it", file=sys.stderr)
        rows.append({"run": a.run, "date": today, "tc": m.group(1), "result": res, "build": a.build, "env": a.env,
                     "defect": extra if is_def else "", "note": "" if is_def else extra})
    with open(a.file, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerows(rows)
    print(f"Recorded {len(rows)} results in {a.file} (run {a.run}, build {a.build})")


def cmd_defect(a):
    if a.severity not in SEVERITIES:
        sys.exit(f"--severity must be one of {', '.join(SEVERITIES)}")
    os.makedirs(a.folder, exist_ok=True)
    nums = [int(os.path.basename(f)[4:8]) for f in glob.glob(os.path.join(a.folder, "DEF-[0-9][0-9][0-9][0-9]-*.md"))]
    n = max(nums, default=0) + 1
    slug = re.sub(r"[^a-z0-9]+", "-", a.title.lower()).strip("-")[:50]
    path = os.path.join(a.folder, f"DEF-{n:04d}-{slug}.md")
    open(path, "w", encoding="utf-8").write(f"""# DEF-{n:04d}: {a.title}
Status: open
Severity: {a.severity}
Priority: {a.priority or 'set by Product Owner'}
Test case: {a.tc or '-'}
Acceptance criterion: {a.ac or '-'}
Defect class: {a.defect_class or '-'}
Escaped: {'yes' if a.escaped else 'no'}
Found in build: {a.build or '-'} | Environment: {a.env or '-'} | Date: {datetime.date.today()}
Reported by: QA

## Steps to reproduce
1.

## Expected (from the acceptance criterion or test case)

## Actual

## Evidence
<screenshot, response body, log line, trace id>

## History
| Date | Status | By | Note |
|---|---|---|---|
| {datetime.date.today()} | open | QA | logged |
""")
    print(f"DEF-{n:04d} {path}")


def cmd_summary(a):
    L = latest(a.file)
    cases = test_cases(a.cases)
    counts = {r: 0 for r in RESULTS}
    for r in L.values():
        counts[r["result"]] = counts.get(r["result"], 0) + 1
    must = {k for k, v in cases.items() if v.get("priority", "").lower().startswith("must")}
    not_run = sorted(set(cases) - set(L))
    passed = lambda ids: sum(1 for i in ids if L.get(i, {}).get("result") in ("PASS", "ACCEPTED"))
    print(f"# Test run summary ({a.file})\n")
    print("| Result | Cases |\n|---|---|")
    for k, v in counts.items():
        print(f"| {k} | {v} |")
    print(f"| NOT RUN | {len(not_run)} |")
    if cases:
        print(f"\nPass rate, all cases: {passed(cases)}/{len(cases)} ({round(100 * passed(cases) / len(cases))}%)")
        if must:
            print(f"Pass rate, Must cases: {passed(must)}/{len(must)} ({round(100 * passed(must) / len(must))}%)")
    if not_run:
        print("Not run: " + ", ".join(not_run[:30]) + (" ..." if len(not_run) > 30 else ""))
    failing = sorted(k for k, r in L.items() if r["result"] in ("FAIL", "BLOCKED"))
    if failing:
        print("Failing or blocked: " + ", ".join(f"{k} ({L[k]['result']}{', ' + L[k]['defect'] if L[k]['defect'] else ''})" for k in failing))
    if a.defects:
        D = defects(a.defects)
        op = [d for d in D if d["status"] in OPEN]
        print(f"\nDefects: {len(D)} total, {len(op)} open")
        for sev in SEVERITIES:
            n = sum(1 for d in op if d["severity"].lower() == sev.lower())
            if n:
                print(f"- {sev}: {n} open ({', '.join(d['id'] for d in op if d['severity'].lower() == sev.lower())})")
        retest = [d["id"] for d in D if d["status"] == "fixed"]
        if retest:
            print(f"Fixed, waiting for QA retest: {', '.join(retest)}")


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("record")
    r.add_argument("file"); r.add_argument("--run", required=True); r.add_argument("--build", required=True)
    r.add_argument("--env", default="local"); r.add_argument("items", nargs="+")
    d = sp.add_parser("defect")
    d.add_argument("folder"); d.add_argument("title"); d.add_argument("--severity", required=True)
    d.add_argument("--priority"); d.add_argument("--tc"); d.add_argument("--ac"); d.add_argument("--build"); d.add_argument("--env")
    d.add_argument("--class", dest="defect_class", help="defect class, e.g. logging, gcp-scope (the learn loop counts recurrence by it)")
    d.add_argument("--escaped", action="store_true", help="found after release (on main, the user's 7420 instance)")
    s = sp.add_parser("summary")
    s.add_argument("file"); s.add_argument("--cases"); s.add_argument("--defects")
    a = ap.parse_args()
    {"record": cmd_record, "defect": cmd_defect, "summary": cmd_summary}[a.cmd](a)


if __name__ == "__main__":
    main()
