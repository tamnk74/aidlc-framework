#!/usr/bin/env python3
"""Lifecycle metrics measured from the spec folders (framework section 8).

Usage:
  aidlc_metrics.py                       # one column per feature
  aidlc_metrics.py --root 001            # one feature
  aidlc_metrics.py --format json

Everything here is counted from files a gate approved or a script wrote: requirements, the gate
log, change requests, test cases, results, defects, tasks. Nothing is estimated. An empty cell
means the artifact does not exist yet. Delivery metrics (deployment frequency, lead time for
changes, change failure rate, time to restore) come from the project's own DORA tooling.
"""
import argparse, datetime, json, os, sys

import aidlc_config, aidlc_run, aidlc_specs as S, aidlc_trace


def day(s):
    try:
        return datetime.date.fromisoformat((s or "").strip()[:10])
    except ValueError:
        return None


def pct(done, total):
    return round(100 * done / total) if total else None


def measure(F, gate_log="gates.md"):
    st, req = S.stories(F), S.requirements(F)
    acs = sum(len(d["acs"]) for d in st.values())
    rows = S.gate_rows(F, gate_log)            # history: what was written, in strict mode too
    first = {}
    for r in rows:
        if r["decision"].startswith("approved") and r["gate"] not in first and day(r.get("date")):
            first[r["gate"]] = day(r.get("date"))
    span = lambda a, b: (first[b] - first[a]).days if a in first and b in first else None
    crs = S.change_requests(F)
    tr = aidlc_trace.build(F)
    done = sum(l["done"] for l in tr["links"])
    total = sum(l["total"] for l in tr["links"])
    tcs, res, defs, tasks = S.test_cases(F), S.results(F), S.defects(F), S.tasks(F)
    latest = [res[t["id"]]["result"].upper() for t in tcs if t["id"] in res]
    judged = [r for r in latest if r in ("PASS", "FAIL", "BLOCKED")]
    must = [res[t["id"]]["result"].upper() for t in tcs if t["id"] in res and t["priority"] == "Must"]
    must_j = [r for r in must if r in ("PASS", "FAIL", "BLOCKED")]
    open_d = [d for d in defs if d["status"] in S.OPEN_DEFECT]
    th = sum(S.hours(t["est"]) for t in tasks)
    dh = sum(S.hours(t["est"]) for t in tasks if t["status"] == "done")
    g3 = [r for r in rows if r["gate"] == "G3"]
    threats = S.threats(F)
    return {
        "feature": os.path.basename(os.path.normpath(F)),
        "requirements": {"fr": sum(k.startswith("FR") for k in req), "nfr": sum(k.startswith("NFR") for k in req),
                         "stories": len(st), "criteria": acs, "open_questions": len(S.open_questions(F)),
                         "change_requests": len(crs), "change_rate_pct": pct(len(crs), acs)},
        "traceability": {"complete_pct": pct(done, total), "links": tr["links"], "must_gaps": len(tr["must_gaps"])},
        "tests": {"cases": len(tcs), "run": len(latest), "pass_rate_pct": pct(judged.count("PASS"), len(judged)),
                  "must_pass_rate_pct": pct(must_j.count("PASS"), len(must_j)),
                  "skipped_or_blocked": sum(1 for r in latest if r in ("SKIPPED", "BLOCKED")),
                  "automated_pct": pct(sum(1 for t in tcs if t["auto"] and t["auto"].lower() not in ("-", "no", "manual")), len(tcs))},
        "defects": {"total": len(defs), "open": len(open_d),
                    "open_critical": sum(d["severity"] == "Critical" for d in open_d),
                    "open_major": sum(d["severity"] == "Major" for d in open_d),
                    "accepted": sum(d["status"] == "accepted" for d in defs)},
        "build": {"tasks": len(tasks), "done": sum(t["status"] == "done" for t in tasks),
                  "blocked": sum(t["status"] == "blocked" for t in tasks), "effort_done_pct": pct(dh, th),
                  "code_reviews_g3": len(g3)},
        "security": {"threats": len(threats), "open": sum(t.get("status", "").lower() == "open" for t in threats)},
        "gates": {"furthest": max(first, default="none"),
                  "with_conditions": sum(r["decision"] == "approved-with-conditions" for r in rows),
                  "built_before_freeze": S.built_before_freeze(F, gate_log),
                  "delegated": len(S.unread(rows)),
                  "rejected": sum(r["decision"] == "rejected" for r in rows),
                  "days_g1_to_g2": span("G1", "G2"), "days_g2_to_g4": span("G2", "G4"),
                  "days_g4_to_g5": span("G4", "G5"), "days_g1_to_g5": span("G1", "G5")},
        "runs": dict(zip(("rounds", "hours_waited"), aidlc_run.stops(F) or (None, None))),
    }


ROWS = [
    ("Requirements", None),
    ("FR / NFR", lambda m: f"{m['requirements']['fr']} / {m['requirements']['nfr']}"),
    ("Stories / criteria", lambda m: f"{m['requirements']['stories']} / {m['requirements']['criteria']}"),
    ("Open questions", lambda m: m["requirements"]["open_questions"]),
    ("Change requests after freeze", lambda m: m["requirements"]["change_requests"]),
    ("Traceability", None),
    ("Links complete (target 100%)", lambda m: p(m["traceability"]["complete_pct"])),
    ("Must items with a gap", lambda m: m["traceability"]["must_gaps"]),
    ("Testing", None),
    ("Cases / run", lambda m: f"{m['tests']['cases']} / {m['tests']['run']}" if m["tests"]["cases"] else ""),
    ("Pass rate (target > 95%)", lambda m: p(m["tests"]["pass_rate_pct"])),
    ("Must pass rate", lambda m: p(m["tests"]["must_pass_rate_pct"])),
    ("Skipped or blocked", lambda m: m["tests"]["skipped_or_blocked"] if m["tests"]["run"] else ""),
    ("Cases with automation named", lambda m: p(m["tests"]["automated_pct"])),
    ("Defects", None),
    ("Open / total", lambda m: f"{m['defects']['open']} / {m['defects']['total']}" if m["defects"]["total"] else ""),
    ("Open Critical / Major", lambda m: f"{m['defects']['open_critical']} / {m['defects']['open_major']}" if m["defects"]["total"] else ""),
    ("Build", None),
    ("Tasks done", lambda m: f"{m['build']['done']} / {m['build']['tasks']}" if m["build"]["tasks"] else ""),
    ("Effort done", lambda m: p(m["build"]["effort_done_pct"])),
    ("Code reviews recorded (G3) / tasks done", lambda m: f"{m['build']['code_reviews_g3']} / {m['build']['done']}"
     if m["build"]["done"] or m["build"]["code_reviews_g3"] else ""),
    ("Security", None),
    ("Threats open / total", lambda m: f"{m['security']['open']} / {m['security']['threats']}" if m["security"]["threats"] else ""),
    ("Gates", None),
    ("Furthest gate approved", lambda m: m["gates"]["furthest"]),
    ("Approved with conditions / rejected", lambda m: f"{m['gates']['with_conditions']} / {m['gates']['rejected']}"),
    ("Built before Spec Freeze (R1)", lambda m: m["gates"]["built_before_freeze"] or ("no" if m["build"]["done"] else "")),
    ("Approved by delegation, read by nobody", lambda m: m["gates"]["delegated"]),
    ("Days G1 → G2 (spec)", lambda m: d(m["gates"]["days_g1_to_g2"])),
    ("Days G2 → G4 (build and test)", lambda m: d(m["gates"]["days_g2_to_g4"])),
    ("Days G1 → G5 (intent to deploy approval)", lambda m: d(m["gates"]["days_g1_to_g5"])),
    ("Rounds asked in runs / hours waited for a person", lambda m: f"{m['runs']['rounds']} / {m['runs']['hours_waited']}" if m["runs"]["rounds"] else ""),
]
p = lambda v: "" if v is None else f"{v}%"
d = lambda v: "" if v is None else str(v)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", help="one feature: folder, number (003) or name. Default: every feature")
    ap.add_argument("--format", default="md", choices=["md", "json"])
    a = ap.parse_args()
    cfg = aidlc_config.load()
    root = aidlc_config.specs_root(cfg)
    feats = [S.resolve_feature(a.root, root)] if a.root else S.feature_folders(root)
    if not feats or not feats[0]:
        sys.exit(f"no feature folder found ({a.root or root})")
    data = [measure(F, cfg["specs"]["gate_log"]) for F in feats]
    if a.format == "json":
        print(json.dumps({"date": datetime.date.today().isoformat(), "features": data}, indent=2))
        return
    print(f"# AI-DLC lifecycle metrics ({datetime.date.today().isoformat()})\n")
    print("| Metric | " + " | ".join(m["feature"] for m in data) + " |")
    print("|---|" + "---|" * len(data))
    for name, fn in ROWS:
        if fn is None:
            print(f"| **{name}** |" + " |" * len(data))
        else:
            print(f"| {name} | " + " | ".join(str(fn(m)) for m in data) + " |")
    print("\nCounted from the spec folders; an empty cell means that artifact does not exist yet. "
          "Deployment frequency, lead time, change failure rate and time to restore come from the project's DORA tooling.")


if __name__ == "__main__":
    main()
