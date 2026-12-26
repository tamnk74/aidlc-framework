#!/usr/bin/env python3
"""Check a design critique: every screen looked at, every finding evidenced, nothing serious left undecided.

Usage: critique_check.py --root aidlc/specs/NNN-slug [--file qa/design-critique.md]

Reads design/critique.md (or --file, relative to the feature folder).
FAIL: a screen of design/html/ missing from `## Seen`, or a screen there that nobody designed; a named picture that does
      not exist; a finding with no evidence, no description, or an unknown principle, basis, severity or decision; an
      opinion marked blocker; a duplicate ID; a blocker or major still open or not fixed; an acceptance or rejection
      with no reason or no (name); no Findings section.
WARN: screens judged from HTML only; more than twelve findings; no `## Keep`; minor findings still open.
Exit 1 on any FAIL. It checks the record. Whether the design is good is what the record is about.
"""
import argparse, collections, glob, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S  # shared readers

BASIS, SEVERITY = ("measured", "seen", "opinion"), ("blocker", "major", "minor")
PICTURE = re.compile(r"[\w./-]+\.(?:png|jpe?g|webp)\b", re.I)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True, help="feature folder, number (003) or name")
    ap.add_argument("--file", default="design/critique.md")
    a = ap.parse_args()
    F = S.resolve_feature(a.root, aidlc_config.specs_root(aidlc_config.load()))
    if not F:
        sys.exit(f"no feature {a.root}")
    text = re.sub(r"(?s)<!--.*?-->", "", S.read(os.path.join(F, a.file)))
    if not text:
        sys.exit(f"{a.file} not found in {F}: write it with the aidlc-design-critique skill")
    fails, warns = [], []

    def picture(cell):
        """The first picture the cell names, and whether it exists (from the feature folder, or beside the record)."""
        m = PICTURE.search(cell)
        near = (F, os.path.dirname(os.path.join(F, a.file)), os.path.join(F, "design", "critique"), os.path.join(F, "qa"))
        return (m.group(0), any(os.path.isfile(os.path.join(d, m.group(0))) for d in near)) if m else (None, False)

    designed = {m.group(0) for f in glob.glob(os.path.join(F, "design", "html", "SCR-*.html"))
                for m in [re.match(r"SCR-\d+", os.path.basename(f))] if m}
    seen = S.table_rows(S.section(text, "Seen"), r"^SCR-\d+$")
    screens = {r["screen"] for r in seen if "screen" in r}
    for s in sorted(designed - screens):
        fails.append(f"{s} is designed but not in `## Seen`")
    for s in sorted(screens - designed) if designed else []:
        fails.append(f"{s} is in `## Seen`, but design/html/ has no such screen")
    blind = set()
    for r in seen:
        cell = r.get("seen as", "")
        name, there = picture(cell)
        if name and not there:
            fails.append(f"{r.get('screen')}: {name} does not exist")
        elif not name and "html only" in cell.lower():
            blind.add(r.get("screen"))
        elif not name:
            fails.append(f"{r.get('screen')}: `Seen as` names a picture or says `html only`")
    if blind:
        warns.append(f"{', '.join(sorted(blind))}: judged from HTML only, not seen rendered")

    body = S.section(text, "Findings")
    rows = S.table_rows(body, r"^DC-\d+$")
    if not body:
        fails.append("no `## Findings` section")
    elif not rows and not re.search(r"(?m)^None\.?\s*$", body):
        fails.append("no DC-n row under `## Findings`: write `None.` when there is nothing to report")
    for i, n in collections.Counter(r["id"] for r in rows).items():
        if n > 1:
            fails.append(f"{i} is used {n} times")
    counts, minor_open = collections.Counter(), []
    for r in rows:
        i = r["id"]
        get = lambda k: r.get(k, "").strip()
        basis, severity, decision = get("basis").lower(), get("severity").lower(), get("decision")
        counts[severity] += 1
        if not re.fullmatch(r"C([1-9]|10)", get("principle")):
            fails.append(f"{i}: principle `{get('principle')}` is not C1 to C10")
        if basis not in BASIS:
            fails.append(f"{i}: basis `{basis}` is not one of {', '.join(BASIS)}")
        if severity not in SEVERITY:
            fails.append(f"{i}: severity `{severity}` is not one of {', '.join(SEVERITY)}")
        if basis == "opinion" and severity == "blocker":
            fails.append(f"{i}: an opinion is never a blocker; show what stops a person, or lower it")
        for k in ("what the person meets", "evidence"):
            if get(k) in ("", "-"):
                fails.append(f"{i}: no {k}")
        name, there = picture(get("evidence"))
        if name and not there:
            fails.append(f"{i}: its evidence {name} does not exist")
        for s in S.ids("scr", get("screens")) if designed else []:
            if s not in designed:
                fails.append(f"{i}: {s} is not a designed screen")
        word = re.match(r"[a-z]*", decision.lower()).group(0)
        if word in ("accepted", "rejected"):
            if not re.fullmatch(r"\w+:\s*\S.*\([^()]*[^\W\d_][^()]*\)\.?", decision):
                fails.append(f"{i}: `{word}` needs a reason and the name of who said so: `{word}: <reason> (<name>)` (R4)")
        elif word in ("open", "fix", ""):
            if severity == "minor":
                minor_open.append(i)
            else:
                fails.append(f"{i}: a {severity or 'finding'} is still `{decision or 'undecided'}`")
        elif word != "fixed":
            fails.append(f"{i}: decision `{decision[:40]}` is not open, fix, fixed, accepted or rejected")
    if minor_open:
        warns.append(f"minor findings not settled: {', '.join(minor_open)}")
    if len(rows) > 12:
        warns.append(f"{len(rows)} findings: keep the twelve that matter most")
    if not re.search(r"(?m)^[-*] +[^\s<]", S.section(text, "Keep")):
        warns.append("no `## Keep` list: say what works, so the fixes don't remove it")
    print(f"{len(screens)} screen(s) seen, {len(rows)} finding(s): " + ", ".join(f"{counts[s]} {s}" for s in SEVERITY))
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
