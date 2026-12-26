#!/usr/bin/env python3
"""Start a cycle retrospective with the facts already filled in, and check its actions later.

Usage:
  retro_new.py --root aidlc/specs/NNN-slug [--scope "UOW-1 release"] [--force]   # writes operations/retro.md
  retro_new.py --root aidlc/specs/NNN-slug --check                               # are the actions owned and routed?

The facts come from the feature's own files: lifecycle metrics, gates approved with conditions or
rejected, change requests, defects, postmortems, open questions. The script writes no opinion:
"what went well" and the actions are for the team to fill in.
--check fails on an action with no owner, or one marked done that names no task, ADR, CR or commit.
"""
import argparse, datetime, glob, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_metrics, aidlc_specs as S  # shared readers and metrics

KINDS = ("framework", "project", "spec", "tooling", "team")
STATES = ("proposed", "agreed", "done", "dropped")


def facts(F, cfg):
    m = aidlc_metrics.measure(F, cfg["specs"]["gate_log"])
    rows = S.gate_rows(F, cfg["specs"]["gate_log"])
    g, t, d, r = m["gates"], m["tests"], m["defects"], m["requirements"]
    show = lambda v, unit="": "n/a" if v is None else f"{v}{unit}"
    out = ["| Measure | Value |", "|---|---|",
           f"| Furthest gate approved | {g['furthest']} |",
           f"| Days G1 → G2 / G2 → G4 / G1 → G5 | {show(g['days_g1_to_g2'])} / {show(g['days_g2_to_g4'])} / {show(g['days_g1_to_g5'])} |",
           f"| Gates approved with conditions / rejected | {g['with_conditions']} / {g['rejected']} |",
           f"| Stories / criteria | {r['stories']} / {r['criteria']} |",
           f"| Change requests after freeze | {r['change_requests']} |",
           f"| Open questions left | {r['open_questions']} |",
           f"| Traceability links complete | {show(m['traceability']['complete_pct'], '%')} |",
           f"| Test cases / run / pass rate | {t['cases']} / {t['run']} / {show(t['pass_rate_pct'], '%')} |",
           f"| Skipped or blocked cases | {t['skipped_or_blocked']} |",
           f"| Defects total / still open | {d['total']} / {d['open']} |",
           f"| Tasks done | {m['build']['done']} / {m['build']['tasks']} |",
           f"| Code reviews recorded (G3) | {m['build']['code_reviews_g3']} |"]
    hard = [x for x in rows if x["decision"] in ("approved-with-conditions", "rejected")]
    gates = "\n".join(f"- {x['gate']} {x.get('date', '')}, {x['decision']}: {x.get('notes', '')[:300]}" for x in hard) or "- None"
    crs = "\n".join(f"- {c.get('cr')} ({c.get('status')}): {c.get('change', '')[:200]}" for c in S.change_requests(F)) or "- None"
    defs = "\n".join(f"- {x['id']} {x['severity']}, {x['status']}: {x['title'][:120]} "
                     f"(found by {', '.join(x['tcs']) or 'no test case'})" for x in S.defects(F)) or "- None"
    pms = "\n".join(f"- {os.path.basename(p)[:-3]}" for p in sorted(glob.glob(os.path.join(F, "operations", "postmortems", "PM-*.md")))) or "- None"
    oq = "\n".join(f"- {' | '.join(v for v in q.values() if v)[:200]}" for q in S.open_questions(F)) or "- None"
    return "\n".join(out), gates, crs, defs, pms, oq


def check(path):
    text = S.read(path)
    rows = S.table_rows(text, r"^RA-\d+$")
    fails, warns = [], []
    blank = lambda v: not v or v.strip() in ("-", "?", "TBD") or v.strip().startswith("<")
    for r in rows:
        rid, st = r.get("id", ""), r.get("status", "").lower()
        if st not in STATES:
            fails.append(f"{rid}: status '{r.get('status', '')}' is not one of {', '.join(STATES)}")
        if r.get("kind", "").lower() not in KINDS:
            warns.append(f"{rid}: kind '{r.get('kind', '')}' is not one of {', '.join(KINDS)}")
        if st in ("agreed", "done") and blank(r.get("owner", "")):
            fails.append(f"{rid}: {st}, but has no owner")
        if st == "done" and not re.search(r"T-\d+|ADR-\d+|CR-\d+|FB-\d+|\b[0-9a-f]{7,40}\b|#\d+", r.get("lands in", "")):
            fails.append(f"{rid}: done, but 'Lands in' names no task, ADR, CR, feedback item, commit or PR")
        if st == "proposed":
            warns.append(f"{rid}: still proposed; the team agrees or drops it")
    if not rows:
        warns.append("no action rows (| RA-1 | ...). A retrospective with no action changes nothing")
    print(f"# Retrospective check ({os.path.relpath(path)})\n\n{len(rows)} action(s); document status: {S.doc_state(path)}")
    for title, items in (("Failures", fails), ("Warnings", warns)):
        print(f"\n## {title}\n\n" + ("\n".join(f"- {x}" for x in items) or "- None"))
    print(f"\nResult: {'FAIL' if fails else 'PASS'}")
    sys.exit(1 if fails else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True, help="feature folder, number (003) or name")
    ap.add_argument("--scope", default="", help="what the retrospective covers, e.g. 'UOW-1 release'")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--force", action="store_true", help="overwrite an existing retro.md")
    a = ap.parse_args()
    cfg = aidlc_config.load()
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg))
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    path = os.path.join(F, "operations", "retro.md")
    if a.check:
        if not os.path.isfile(path):
            sys.exit(f"{path} not found: start it with retro_new.py --root {a.root}")
        return check(path)
    if os.path.isfile(path) and not a.force:
        sys.exit(f"{path} exists; edit it, or pass --force to start again")
    tpl = S.read(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references", "retro-template.md"))
    table, gates, crs, defs, pms, oq = facts(F, cfg)
    name = os.path.basename(os.path.normpath(F))
    for key, val in (("{feature}", name), ("{scope}", a.scope or "the whole cycle"), ("{date}", datetime.date.today().isoformat()),
                     ("{facts}", table), ("{gates}", gates), ("{change_requests}", crs), ("{defects}", defs),
                     ("{postmortems}", pms), ("{open_questions}", oq)):
        tpl = tpl.replace(key, val)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    S.write(path, tpl)
    print(f"wrote {os.path.relpath(path)} with the facts filled in. The team writes sections 3 to 5.")


if __name__ == "__main__":
    main()
