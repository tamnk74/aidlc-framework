#!/usr/bin/env python3
"""Rank and route production feedback for the next AI-DLC cycle.

Usage: feedback_triage.py feedback.csv [--out triage.md] [--top 5]
CSV columns: id,source,summary,type,reach,impact,confidence,effort (type: bug|enhancement|nfr|debt|question)
Score = reach * impact * confidence / effort.
"""
import argparse, csv, sys

ROUTE = {
    "bug": "Defect log + regression test case (aidlc-test-execution / aidlc-test-case-design)",
    "enhancement": "New story via requirements analysis (aidlc-requirements-analysis)",
    "nfr": "Requirements/NFR change + SLO update, ADR if architectural (aidlc-observability-slo / aidlc-adr-records)",
    "debt": "Task row in the breakdown (aidlc-task-breakdown)",
    "question": "Clarification / documentation (aidlc-requirements-analysis)",
}


def num(v, d):
    try:
        return float(v)
    except (TypeError, ValueError):
        return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--out")
    ap.add_argument("--top", type=int, default=5)
    a = ap.parse_args()
    items, warns = [], []
    for r in csv.DictReader(open(a.csv, encoding="utf-8")):
        t = (r.get("type") or "").strip().lower()
        if t not in ROUTE:
            warns.append(f"{r.get('id')}: unknown type '{t}', defaulting to question")
            t = "question"
        reach, impact = num(r.get("reach"), 1), num(r.get("impact"), 1)
        conf, eff = num(r.get("confidence"), 0.5), max(num(r.get("effort"), 3), 0.5)
        if not r.get("reach") or not r.get("impact"):
            warns.append(f"{r.get('id')}: reach/impact missing, defaults used (score is weak)")
        items.append({**r, "type": t, "score": reach * impact * conf / eff})
    items.sort(key=lambda x: -x["score"])
    out = ["# Feedback triage", "", "| Rank | ID | Type | Summary | Score | Source | Route |", "|---|---|---|---|---|---|---|"]
    for i, it in enumerate(items, 1):
        out.append(f"| {i} | {it.get('id')} | {it['type']} | {it.get('summary', '')} | {it['score']:.1f} | {it.get('source', '')} | {ROUTE[it['type']].split(' (')[0]} |")
    out += ["", "## Story skeletons for top enhancements", ""]
    enh = [i for i in items if i["type"] == "enhancement"][:a.top]
    for it in enh:
        out += [f"### {it.get('id')}: {it.get('summary', '')}",
                "**As a** <persona>, **I want** <capability> **so that** <outcome>.",
                f"Traces to feedback: {it.get('id')} | Priority: <Must/Should/Could> | Acceptance criteria: to be drafted in requirements analysis", ""]
    if not enh:
        out.append("None.\n")
    out += ["## Routing summary", ""]
    for t in ROUTE:
        n = sum(1 for i in items if i["type"] == t)
        if n:
            out.append(f"- {t}: {n} item(s) -> {ROUTE[t]}")
    if warns:
        out += ["", "## Data quality warnings", ""] + [f"- {w}" for w in warns]
    out += ["", "Ranking is advisory. Security, data-loss and legal items override the score. The product owner decides scope."]
    text = "\n".join(out) + "\n"
    print(text)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(text)


if __name__ == "__main__":
    main()
