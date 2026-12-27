#!/usr/bin/env python3
"""Check that every acceptance criterion lands on a screen spec and on an element of the HTML design.

Usage:
  design_trace.py --root NNN [--unit UOW-1] [--out ...]
  design_trace.py --stories aidlc/specs/NNN-slug/inception/user-stories.md --design aidlc/specs/NNN-slug/design \
      [--units aidlc/specs/NNN-slug/inception/units-of-work.md --unit UOW-1 ...] [--all-priorities] \
      [--out aidlc/specs/NNN-slug/design/traceability.md]

Reads: screen specs (design/screens/**/SCR-*.md), HTML (design/html/SCR-*.html, data-screen / data-ac
attributes), and "no screen" / "no UI" story notes in design/flows.md and design/design-brief.md.
A project that goes from the screen specs straight to code says so in one of those two files, with the reason:
`No HTML designs: <why>`. Then a criterion on a screen spec is enough, and the design lead accepts that at G2.
Scope: Must stories by default (--all-priorities for all), limited to --unit units if given.
Writes a matrix ending with "Result: PASS" or "Result: FAIL". Exit 1 on FAIL.
"""
import argparse, datetime, glob, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_specs as S  # shared readers


def unit_stories(path, units):
    keep = set()
    for block in re.split(r"(?m)^##\s+(?=UOW-\d+)", open(path, encoding="utf-8").read())[1:]:
        uid = re.match(r"UOW-\d+", block).group(0)
        if uid in units:
            m = re.search(r"\*\*Stories:\*\*([^\n]+)", block)
            keep |= set(re.findall(r"US-\d+", m.group(1) if m else ""))
    return keep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", help="feature folder, number (003) or name; fills in the paths below")
    ap.add_argument("--stories")
    ap.add_argument("--design")
    ap.add_argument("--units")
    ap.add_argument("--unit", action="append", default=[])
    ap.add_argument("--all-priorities", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    S.root_defaults(ap, a, {"stories": ("inception/user-stories.md", True), "design": ("design", True),
                                      "units": ("inception/units-of-work.md", False)})

    stories = S.stories_in(a.stories)
    known_acs = {ac for s in stories.values() for ac in s["acs"]}
    scope = {sid for sid, s in stories.items() if a.all_priorities or S.is_must(s)}
    if a.unit:
        if not a.units:
            sys.exit("--unit needs --units <units-of-work.md>")
        scope &= unit_stories(a.units, set(a.unit))

    no_ui, specs_only = {}, ""
    for f in ("flows.md", "design-brief.md"):
        p = os.path.join(a.design, f)
        if os.path.exists(p):
            for ln in open(p, encoding="utf-8"):
                said = re.match(r"(?i)[\s>*_-]*no html designs?[\s*_]*[:,][\s*_]*(\S.+)", ln)
                specs_only = specs_only or (said.group(1).strip() if said else "")
                if re.search(r"no (screen|ui)\b", ln, re.I):
                    for sid in re.findall(r"US-\d+", ln):
                        no_ui[sid] = ln.strip()[:80]

    spec_acs, spec_files = {}, {}  # ac -> set(SCR); SCR -> path
    for f in glob.glob(os.path.join(a.design, "screens", "**", "SCR-*.md"), recursive=True):
        scr = re.match(r"SCR-\d+", os.path.basename(f)).group(0)
        spec_files[scr] = f
        for ac in set(re.findall(r"US-\d+\.\d+", open(f, encoding="utf-8").read())):
            spec_acs.setdefault(ac, set()).add(scr)

    html_acs, html_files, warns = {}, {}, []  # ac -> set(SCR)
    for f in glob.glob(os.path.join(a.design, "html", "*.html")):
        if f.endswith("index.html"):
            continue
        t = open(f, encoding="utf-8").read()
        m = re.search(r'data-screen="(SCR-\d+)"', t)
        if not m:
            warns.append(f"{os.path.basename(f)}: no data-screen attribute")
            continue
        scr = m.group(1)
        html_files[scr] = f
        for attr in re.findall(r'data-ac="([^"]*)"', t):
            for ac in attr.split():
                html_acs.setdefault(ac, set()).add(scr)

    rows, fails = [], []
    for sid in sorted(scope, key=lambda x: int(x[3:])):
        for ac in stories[sid]["acs"]:
            if sid in no_ui:
                rows.append((ac, stories[sid]["priority"], "no UI", "-", "N/A"))
                continue
            scrs = sorted(spec_acs.get(ac, []))
            built = sorted(html_acs.get(ac, []))
            if not scrs:
                res = "FAIL: no screen spec"
            elif not built and specs_only:
                res = "PASS"
            elif not built:
                missing_html = [s for s in scrs if s not in html_files]
                res = "FAIL: screen not built" if missing_html else "FAIL: no data-ac element"
            else:
                res = "PASS"
            if res != "PASS":
                fails.append(f"{ac} {res[6:]}")
            rows.append((ac, stories[sid]["priority"], ", ".join(scrs) or "-", ", ".join(built) or "-", res))

    unknown = sorted((set(spec_acs) | set(html_acs)) - known_acs)
    for ac in unknown:
        fails.append(f"{ac} is referenced by the design but is not a known acceptance criterion")
    for scr, f in sorted(spec_files.items()):
        if not any(scr in v for v in spec_acs.values()):
            warns.append(f"{scr}: screen spec serves no acceptance criterion")

    if specs_only:
        warns.append(f"no HTML designs ({specs_only[:120]}): nobody has seen these screens before they are built, so the design lead accepts that by name")
    elif not html_files and spec_files:
        warns.append("no HTML design exists for any screen. Build them (aidlc-html-design), or write `No HTML designs: <why>` in design/design-brief.md")
    result = "FAIL" if fails else "PASS"
    out = [f"# Design traceability", f"Generated: {datetime.date.today()} by design_trace.py",
           f"Scope: {'all priorities' if a.all_priorities else 'Must stories'}" + (f", units {', '.join(a.unit)}" if a.unit else ""),
           "", "| AC | Priority | Screen spec | HTML | Result |", "|---|---|---|---|---|"]
    out += [f"| {' | '.join(r)} |" for r in rows]
    if fails:
        out += ["", "## Failures"] + [f"- {x}" for x in fails]
    if warns:
        out += ["", "## Warnings"] + [f"- {x}" for x in warns]
    total = len([r for r in rows if r[4] != "N/A"])
    ok = len([r for r in rows if r[4] == "PASS"])
    out += ["", f"Coverage: {ok}/{total} criteria traced to a {'screen spec' if specs_only else 'designed element'}", f"Result: {result}"]
    text = "\n".join(out) + "\n"
    if a.out:
        open(a.out, "w", encoding="utf-8").write(text)
    print(text)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
