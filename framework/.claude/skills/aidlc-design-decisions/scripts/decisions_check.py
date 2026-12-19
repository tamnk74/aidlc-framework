#!/usr/bin/env python3
"""Check a feature's design note: every decision has real options, a challenge, a person's choice and its ADR.

Usage: decisions_check.py --root aidlc/specs/NNN-slug [--file construction/design-note.md]

Reads the `## Decisions` table (rows start with `| D-n`) and one `## D-n:` section per decision.
FAIL: duplicate IDs; unknown status; a Drives ID that is not in the brief (requirements, stories);
      a decision past `open` with fewer than two options; a rejected option with no reason;
      a `chosen` decision with no `Chosen by:` line; a chosen decision with `ADR needed: yes` and no
      ADR, or an ADR that does not exist; a Tier 3 decision and no construction/threat-model.md.
WARN: decisions still `open` or `proposed` (G2 cannot freeze them); a decision past `open` with no
      `Against the favourite` text; an ADR still `proposed`; a Drives cell that names no ID.
Exit 1 on any FAIL. The result is evidence for Gate G2, not an approval.
"""
import argparse, glob, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S  # shared readers

STATUSES = ("open", "proposed", "chosen", "deferred")
DRIVE_ID = r"(?:N?FR-\d+|US-\d+(?:\.\d+)?)"


def yes(v):
    return v.strip().lower() in ("yes", "y", "true")


def decision_sections(text):
    """{D-1: body} for each `## D-n` heading."""
    out = {}
    for part in re.split(r"(?m)^## (?=D-\d+\b)", text)[1:]:
        out[re.match(r"D-\d+", part).group(0)] = part
    return out


def sub(body, title):
    """The text under `### <title>` inside one decision section."""
    m = re.search(rf"(?ms)^###\s+{title}\s*$(.*?)(?=^###\s|\Z)", body)
    return m.group(1).strip() if m else ""


def adr_file(adr_dir, adr_id):
    num = adr_id.split("-")[1]
    hits = glob.glob(os.path.join(adr_dir, f"{num}-*.md")) + glob.glob(os.path.join(adr_dir, f"{int(num):04d}-*.md"))
    return hits[0] if hits else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True, help="feature folder, number (003) or name")
    ap.add_argument("--file", default=os.path.join("construction", "design-note.md"))
    a = ap.parse_args()
    cfg = aidlc_config.load()
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg))
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    path = os.path.join(F, a.file)
    if not os.path.isfile(path):
        sys.exit(f"{path} not found: write it with the aidlc-design-decisions skill")
    text = S.read(path)
    rows = S.table_rows(S.section(text, "Decisions"), r"^D-\d+$")
    if not rows:
        sys.exit("No decision rows found (the `## Decisions` table needs rows starting with | D-n)")
    sections = decision_sections(text)
    known = set(S.requirements(F))
    for sid, st in S.stories(F).items():
        known |= {sid, *st["acs"]}
    adr_dir = aidlc_config.adr_dir(F, cfg)
    threat_model = os.path.isfile(os.path.join(F, "construction", "threat-model.md"))
    fails, warns, seen = [], [], set()
    for r in rows:
        did, status = r.get("id", ""), r.get("status", "").strip().lower()
        if did in seen:
            fails.append(f"{did}: duplicate ID")
        seen.add(did)
        if status not in STATUSES:
            fails.append(f"{did}: status '{status}' is not one of {', '.join(STATUSES)}")
            continue
        drives = re.findall(DRIVE_ID, r.get("drives", ""))
        if not drives:
            warns.append(f"{did}: Drives names no FR, NFR or US ID; a decision no requirement forces may not be needed")
        if known:
            for d in drives:
                if d not in known:
                    fails.append(f"{did}: Drives cites {d}, which is not in the brief")
        if yes(r.get("tier 3", "")) and not threat_model:
            fails.append(f"{did}: Tier 3 decision but no construction/threat-model.md (run aidlc-threat-model)")
        if status in ("open", "proposed"):
            warns.append(f"{did}: still {status}; G2 cannot freeze a spec with it")
        if status == "open":
            continue
        body = sections.get(did, "")
        if not body:
            fails.append(f"{did}: no `## {did}:` section with the options")
            continue
        options = S.table_rows(sub(body, "Options"), r"^[A-Z]$")
        if status != "deferred" and len(options) < 2:
            fails.append(f"{did}: {len(options)} option(s); write at least two viable ones")
        for o in options:
            verdict = o.get("verdict", "").strip()
            if verdict.lower().startswith("rejected") and len(verdict.split(":", 1)[-1].strip()) < 3 \
                    or verdict.lower() == "rejected":
                fails.append(f"{did}: option {o.get('option', '?')} is rejected without a reason")
        if not sub(body, "Against the favourite"):
            warns.append(f"{did}: no `Against the favourite` (dispatch aidlc-design-critic-agent in challenge mode)")
        if status == "chosen":
            choice = sub(body, "Choice")
            if not re.search(r"Chosen by:\s*\S", choice) or re.search(r"Chosen by:\s*<", choice):
                fails.append(f"{did}: chosen, but no `Chosen by: <name> on <date>` line (R4: a person chooses)")
            adrs = re.findall(r"ADR-\d+", r.get("adr", ""))
            if yes(r.get("adr needed", "")) and not adrs:
                fails.append(f"{did}: chosen with ADR needed: yes, but no ADR (run aidlc-adr-records)")
            for adr in adrs:
                f = adr_file(adr_dir, adr)
                if not f:
                    fails.append(f"{did}: {adr} has no file in {os.path.relpath(adr_dir)}")
                elif re.search(r"(?mi)^\**Status:?\**:?\s*proposed", S.read(f)):
                    warns.append(f"{did}: {adr} is still proposed; the Architect accepts it")
    print(f"{len(rows)} decisions: " + ", ".join(f"{sum(1 for r in rows if r.get('status','').lower()==s)} {s}" for s in STATUSES))
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
