#!/usr/bin/env python3
"""One traceability view of a feature, from requirement to test result, and impact of one ID.

Usage:
  aidlc_trace.py --root aidlc/specs/NNN-slug [--tests e2e services ...] [--gaps-only] [--strict]
                 [--format md|json] [--out construction/trace.md]
  aidlc_trace.py --root 003 --id US-004.2        # impact: everything that cites this ID

The per-link checkers (tc_check, tasks_check, design_trace, openapi_check) each prove one link.
This script joins them: one row per acceptance criterion and per NFR, with what covers it at every
step, and the share of links that are complete (the guide's target is 100%).

--root takes a folder, a feature number (003) or a folder name. --tests names code folders to search
for AC IDs in test files; an ID counts for the feature its line or the lines above name (`025/US-001.2`). --strict exits 1 when a Must item has a gap. Impact mode is what a change
request needs (rule R3): the artifacts to re-check when an ID changes.
"""
import argparse, json, os, re, sys

import aidlc_config, aidlc_specs as S


def build(feature, test_dirs=()):
    st, req, un = S.stories(feature), S.requirements(feature), S.units(feature)
    tcs, res, defs, tasks = S.test_cases(feature), S.results(feature), S.defects(feature), S.tasks(feature)
    scr, ops = S.screens(feature), S.operations(feature)
    na = S.not_applicable(feature)  # owners' "no story" / "no UI" / "no API" notes: n/a, not a gap
    weak = set()
    code = S.code_tests(test_dirs, feature, weak=weak) if test_dirs else {}
    has_ui, has_tc, has_tasks, has_res = bool(scr), bool(tcs), bool(tasks), bool(res)
    unit_of = {s: u for u, d in un.items() for s in d["stories"]}

    def tc_cell(covering):
        out = []
        for t in covering:
            r = res.get(t["id"])
            out.append({"id": t["id"], "result": r["result"].upper() if r else None})
        return out

    rows = []
    for sid, s in st.items():
        s_tasks = [t for t in tasks if sid in t["stories"]]
        s_ops = [o["id"] for o in ops if sid in o["stories"]]
        for ac, text in s["acs"].items():
            covering = [t for t in tcs if ac in t["covers"]]
            open_defs = [d["id"] for d in defs if ac in d["acs"] and d["status"] in S.OPEN_DEFECT]
            gaps = []
            if has_tc and not covering:
                gaps.append("no test case")
            if has_tasks and not s_tasks:
                gaps.append("no task")
            if test_dirs and ac not in code:
                gaps.append("no test in code")
            if has_res and covering and not any(res.get(t["id"]) for t in covering):
                gaps.append("not run")
            if any((res.get(t["id"]) or {}).get("result", "").upper() == "FAIL" for t in covering):
                gaps.append("failing")
            rows.append({"id": ac, "kind": "AC", "priority": s["priority"], "unit": unit_of.get(sid, ""),
                         "text": text, "screens": [k for k, v in scr.items() if ac in v["acs"]] or (["n/a"] if sid in na["screen"] else []),
                         "operations": s_ops or (["n/a"] if sid in na["operation"] else []), "test_cases": tc_cell(covering),
                         "tasks": [{"id": t["id"], "status": t["status"]} for t in s_tasks],
                         "code_tests": sorted({ref.rsplit(":", 1)[0] for ref in code.get(ac, [])}), "open_defects": open_defs, "gaps": gaps})
    for nid, n in req.items():
        if not nid.startswith("NFR"):
            continue
        covering = [t for t in tcs if nid in t["covers"]]
        n_tasks = [t for t in tasks if nid in t["nfrs"]]
        n_units = [u for u, d in un.items() if nid in d["nfrs"]]
        gaps = []
        if has_tc and not covering:
            gaps.append("no test case")
        if has_tasks and not n_tasks:
            gaps.append("no task")
        if any((res.get(t["id"]) or {}).get("result", "").upper() == "FAIL" for t in covering):
            gaps.append("failing")
        rows.append({"id": nid, "kind": "NFR", "priority": n["priority"] if n["priority"] != "?" else "Must",
                     "unit": ", ".join(n_units), "text": n["text"], "screens": [], "operations": [],
                     "test_cases": tc_cell(covering), "tasks": [{"id": t["id"], "status": t["status"]} for t in n_tasks],
                     "code_tests": [], "open_defects": [], "gaps": gaps})

    # Share of complete links. A link is only counted once its downstream artifact exists.
    frs = [k for k in req if k.startswith("FR")]
    acs = [r for r in rows if r["kind"] == "AC"]
    nfrs = [r for r in rows if r["kind"] == "NFR"]
    traced_fr = {f for s in st.values() for f in s["traces"]}
    links = []

    def link(name, items, ok, counted=True):
        if counted and items:
            done = sum(1 for i in items if ok(i))
            links.append({"link": name, "done": done, "total": len(items), "pct": round(100 * done / len(items))})

    link("FR → story", [f for f in frs if f not in na["story"] or f in traced_fr], lambda f: f in traced_fr, bool(st))
    link("story → unit", list(st), lambda s: s in unit_of, bool(un))
    link("AC → screen", [r for r in acs if r["screens"] != ["n/a"]], lambda r: r["screens"], has_ui)
    link("story → API operation", [s for s in st if s not in na["operation"] or any(s in o["stories"] for o in ops)],
         lambda s: any(s in o["stories"] for o in ops), bool(ops))
    link("AC → test case", acs, lambda r: r["test_cases"], has_tc)
    link("NFR → test case", nfrs, lambda r: r["test_cases"], has_tc)
    link("story → task", list(st), lambda s: any(s in t["stories"] for t in tasks), has_tasks)
    link("AC → test in code", acs, lambda r: r["code_tests"], bool(test_dirs))
    link("test case → result", tcs, lambda t: t["id"] in res, has_res)
    return {"feature": os.path.basename(os.path.normpath(feature)), "rows": rows, "links": links,
            "not_applicable": {"story": sorted(na["story"]), "screen": sorted(na["screen"]),
                               "operation": sorted(na["operation"])},
            "unnamed_tests": sorted(r["id"] for r in acs if r["id"] in weak),
            "must_gaps": [r["id"] for r in rows if r["gaps"] and r["priority"] == "Must"]}


def md(data, gaps_only=False, with_code=False):
    out = [f"# Traceability: {data['feature']}", "",
           "Generated by `aidlc_trace.py`. Evidence for the gates, not an approval.", "",
           "## Link completeness", "", "| Link | Complete | Share |", "|---|---|---|"]
    for l in data["links"]:
        out.append(f"| {l['link']} | {l['done']}/{l['total']} | {l['pct']}% |")
    if not data["links"]:
        out.append("| (no stories found) | | |")
    na = data.get("not_applicable") or {}
    if na.get("story") or na.get("screen") or na.get("operation"):
        parts = [f"no story: {', '.join(na['story'])}" if na.get("story") else "",
                 f"no screen: {', '.join(na['screen'])}" if na.get("screen") else "",
                 f"no API: {', '.join(na['operation'])}" if na.get("operation") else ""]
        out += ["", "Not applicable, by the owners' notes (left out of the shares above): "
                + "; ".join(p for p in parts if p) + "."]
    if data.get("unnamed_tests"):
        ids = data["unnamed_tests"]
        out += ["", f"Weak proof: {len(ids)} criteria are cited only by tests that name no feature, so the test may belong to "
                f"another one. Write `{data['feature'][:3]}/US-...` in the test: {', '.join(ids[:12])}{' ...' if len(ids) > 12 else ''}."]
    head = "| ID | Pri | Unit | Screens | Operations | Test cases (latest result) | Tasks |"
    head += " Tests in code |" if with_code else ""
    head += " Open defects | Gaps |"
    out += ["", "## Matrix", "", head, "|" + "---|" * (head.count("|") - 1)]
    for r in data["rows"]:
        if gaps_only and not r["gaps"]:
            continue
        tc = ", ".join(t["id"] + (f" {t['result']}" if t["result"] else "") for t in r["test_cases"]) or "-"
        tk = ", ".join(t["id"] + ("✓" if t["status"] == "done" else "") for t in r["tasks"]) or "-"
        line = (f"| {r['id']} | {r['priority']} | {r['unit'] or '-'} | {', '.join(r['screens']) or '-'} | "
                f"{', '.join(r['operations']) or '-'} | {tc} | {tk} |")
        if with_code:
            line += f" {len(r['code_tests'])} file(s) |" if r["code_tests"] else " - |"
        line += f" {', '.join(r['open_defects']) or '-'} | {'; '.join(r['gaps']) or '-'} |"
        out.append(line)
    n = len(data["must_gaps"])
    out += ["", "✓ after a task means done.", "",
            f"Result: {'PASS' if not n else 'GAPS'} ({n} Must item(s) with a gap"
            + (": " + ", ".join(data["must_gaps"][:20]) + (" ..." if n > 20 else "") if n else "") + ")"]
    return "\n".join(out)


def impact(feature, target):
    """Everything in the feature that cites an ID. For a story, its criteria count too."""
    st = S.stories(feature)
    wanted = {target} | (set(st[target]["acs"]) if target in st else set())
    story = target.split(".")[0] if target.startswith("US-") else None
    cites = lambda text: any(re.search(rf"(?<![\w/]){re.escape(w)}(?![\d.]*\d)", text) for w in wanted)
    out = {"id": target, "also": sorted(wanted - {target}), "structured": {}, "files": []}
    s = out["structured"]
    s["test cases"] = [t["id"] for t in S.test_cases(feature) if wanted & set(t["covers"])]
    s["tasks"] = [f"{t['id']} ({t['status']})" for t in S.tasks(feature)
                  if (story in t["stories"] if story else False) or target in t["nfrs"] or cites(t["refs"] + " " + t["title"])]
    s["screens"] = [k for k, v in S.screens(feature).items() if wanted & set(v["acs"])]
    s["API operations"] = [o["id"] for o in S.operations(feature) if story and story in o["stories"]]
    s["defects"] = [f"{d['id']} ({d['status']})" for d in S.defects(feature) if wanted & set(d["acs"]) or target in d["tcs"]]
    s["change requests"] = [r.get("cr", "") for r in S.change_requests(feature) if cites(" ".join(r.values()))]
    s["threats"] = [r.get("id", "") for r in S.threats(feature) if cites(" ".join(r.values()))]
    res = S.results(feature)
    s["results on file"] = [f"{t} {res[t]['result']}" for t in s["test cases"] if t in res]
    for base, sub, files in os.walk(feature):
        sub[:] = [x for x in sub if x != "evidence"]
        for f in sorted(files):
            if f.endswith((".md", ".yaml", ".yml", ".proto", ".html", ".csv")):
                n = sum(1 for ln in S.read(os.path.join(base, f)).splitlines() if cites(ln))
                if n:
                    out["files"].append({"file": os.path.relpath(os.path.join(base, f), feature), "lines": n})
    adr = aidlc_config.adr_dir(feature)
    feat_no = os.path.basename(os.path.normpath(feature))[:3]
    if os.path.isdir(adr):
        for f in sorted(os.listdir(adr)):
            t = S.read(os.path.join(adr, f))
            if f[:4].isdigit() and (re.search(rf"{feat_no}/{re.escape(target)}\b", t) or
                                    (re.search(rf"(?i)feature\W+{feat_no}|{os.path.basename(os.path.normpath(feature))}", t) and cites(t))):
                s.setdefault("ADRs", []).append("ADR-" + f[:4])
    return out


def impact_md(d):
    out = [f"# Impact of {d['id']}" + (f" (with {', '.join(d['also'])})" if d["also"] else ""), ""]
    for k, v in d["structured"].items():
        out.append(f"- **{k}:** {', '.join(v) if v else 'none'}")
    out += ["", "| File | Lines that cite it |", "|---|---|"] + [f"| {f['file']} | {f['lines']} |" for f in d["files"]]
    out += ["", "Re-check each of these when the ID changes (rule R3). Passed results for the listed test "
                "cases no longer count until they are run again."]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True, help="feature folder, number (003) or name")
    ap.add_argument("--id", help="impact mode: an ID such as US-004.2, US-004, NFR-003, TC-018")
    ap.add_argument("--tests", nargs="*", default=[], help="code folders to search for AC IDs in test files")
    ap.add_argument("--gaps-only", action="store_true")
    ap.add_argument("--strict", action="store_true", help="exit 1 when a Must item has a gap")
    ap.add_argument("--format", default="md", choices=["md", "json"])
    ap.add_argument("--out", help="also write the report to this file (relative to the feature folder)")
    a = ap.parse_args()
    S.need_folders(ap, a.tests)
    feature = S.resolve_feature(a.root, aidlc_config.specs_root())
    if not feature:
        sys.exit(f"no feature folder matches '{a.root}'")
    if a.id:
        d = impact(feature, a.id)
        print(json.dumps(d, indent=2) if a.format == "json" else impact_md(d))
        return
    data = build(feature, a.tests)
    text = json.dumps(data, indent=2) if a.format == "json" else md(data, a.gaps_only, bool(a.tests))
    print(text)
    if a.out:
        path = a.out if os.path.isabs(a.out) else os.path.join(feature, a.out)
        S.write(path, text + "\n")
    if a.strict and data["must_gaps"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
