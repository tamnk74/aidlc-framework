#!/usr/bin/env python3
"""Check that a unit's spec can be built by an agent without a conversation.

Usage: spec_check.py --root aidlc/specs/NNN-slug --unit UOW-1 [--file construction/UOW-1/spec.md] [--repo .]

FAIL: no Status line; a required section (Goal, Context, Files, Interfaces, Acceptance criteria,
      Safety rules, Out of scope, Done when, Open questions) missing or empty; a `change` file that does
      not exist (unless another unit's spec creates it) or a `create` file that already does (unless this feature's own commit added it since the unit's G2); a new src/server/**/x.ts without x.test.ts in the
      table; a criterion of the unit's stories not in the spec; an operationId the unit's openapi.yaml
      does not have; a D-n that is not `chosen` in the design note; open questions other than `None.`;
      no command (in backticks) under Done when.
WARN: a `create` file that exists, when git cannot tell since when; a criterion with no TC-nnn; a contract operation the spec never mentions; a TC that is not in
      qa/test-cases.md; a file that matches a Tier 3 glob in docs/aidlc/risk-tiers.md.
Exit 1 on any FAIL. The result is evidence for Gate G2, not an approval.
"""
import argparse, fnmatch, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D  # shared readers

SECTIONS = ("Goal", "Context", "Files", "Interfaces", "Acceptance criteria", "Safety rules", "Out of scope",
            "Done when", "Open questions")


def h2(text, title):
    """Body of the `## <title>` section (exact heading, case ignored), or None when absent."""
    m = re.search(rf"(?ims)^##\s+{re.escape(title)}\s*$(.*?)(?=^##\s|\Z)", text)
    return m.group(1).strip() if m else None


def created_by(F, unit, path):
    """The other unit of this feature whose spec lists `path` as create, or ""."""
    built = os.path.join(F, "construction")
    for other in sorted(os.listdir(built)) if os.path.isdir(built) else []:
        if other != unit and re.match(r"UOW-\d+$", other):
            for r in S.table_rows(h2(S.read(os.path.join(built, other, "spec.md")), "Files") or "", D.FILE_CELL):
                if r.get("file", "").strip("` ") == path and r.get("action", "").strip().lower() == "create":
                    return other
    return ""


def tier3_globs(repo):
    rows = S.table_rows(S.read(os.path.join(repo, "docs", "aidlc", "risk-tiers.md")), r"^`[^`]+`$")
    out = []
    for r in rows:
        vals = list(r.values())
        if len(vals) > 1 and vals[1].strip() == "3":
            out.append(vals[0].strip("` "))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True, help="feature folder, number (003) or name")
    ap.add_argument("--unit", required=True, help="UOW-n")
    ap.add_argument("--file", default=None)
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = a.repo or cfg.get("_repo_root", ".")
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg))
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    path = os.path.join(F, a.file or os.path.join("construction", a.unit, "spec.md"))
    if not os.path.isfile(path):
        sys.exit(f"{path} not found: write it with the aidlc-agent-spec skill")
    text = S.read(path)
    fails, warns = [], []
    if not S.has_status_line(path):
        fails.append("no `Status:` line")
    body = {}
    for s in SECTIONS:
        b = h2(text, s)
        if b is None:
            fails.append(f"no `## {s}` section")
        elif not b:
            fails.append(f"`## {s}` is empty")
        body[s] = b or ""
    # Files
    files = S.table_rows(body["Files"], D.FILE_CELL)
    listed = {r.get("file", "").strip("` "): r.get("action", "").strip().lower() for r in files}
    if body["Files"] and not files:
        fails.append("the Files table has no rows (| `path` | create or change | what |)")
    for f, action in listed.items():
        exists = os.path.exists(os.path.join(repo, f))
        if action == "change" and not exists and (maker := created_by(F, a.unit, f)):
            warns.append(f"{f}: marked change and not there yet; {maker} creates it, so that unit is built first")
        elif action == "change" and not exists:
            fails.append(f"{f}: marked change, but it does not exist (mark it create)")
        elif action == "create" and exists and isinstance(built := D.built_since_g2(repo, F, a.unit, f, path), str):
            warns.append(f"{f}: marked create and it exists; {built}")
        elif action == "create" and exists and not built:
            fails.append(f"{f}: marked create, but it already exists (mark it change, and read it)")
        elif action not in ("create", "change", "delete"):
            fails.append(f"{f}: action '{action}' is not create, change or delete")
        if action == "create" and re.match(r"src/server/.+\.ts$", f) and not f.endswith(".test.ts"):
            if f[:-3] + ".test.ts" not in listed:
                must = D.tier_of(f, D.tier_rows(repo)) >= 3 or any(f.startswith(r.rstrip("/") + "/") for r in (cfg.get("debt") or {}).get("sibling_test_roots") or [])
                (fails if must else warns).append(f"{f}: a new server module needs its sibling {os.path.basename(f)[:-3]}.test.ts in the table"
                                                  + ("" if must else ", or a line under Done when that names the test which covers it"))
    for g in tier3_globs(repo):
        for f in listed:
            if fnmatch.fnmatch(f, g):
                warns.append(f"{f} is Tier 3 ({g}): threat model at G2 and a line-by-line human review at G3")
    # Criteria
    unit = S.units(F).get(a.unit)
    if not unit:
        fails.append(f"{a.unit} is not in inception/units-of-work.md")
    else:
        stories = S.stories(F)
        acs = [ac for sid in unit["stories"] for ac in stories.get(sid, {}).get("acs", {})]
        crit = S.table_rows(body["Acceptance criteria"], r"^US-\d+\.\d+$")
        have = {r.get("id", ""): r for r in crit}
        known_tc = {t["id"] for t in S.test_cases(F)}
        for ac in acs:
            if ac not in have and ac not in body["Acceptance criteria"]:
                fails.append(f"{ac} (of {a.unit}) is not in the spec's acceptance criteria")
        for ac, r in have.items():
            tcs = S.ids("tc", " ".join(r.values()))
            if not tcs:
                warns.append(f"{ac}: no test case named")
            for t in tcs:
                if known_tc and t not in known_tc:
                    warns.append(f"{ac}: {t} is not in qa/test-cases.md")
    # Contract
    ops = [o["id"] for o in S.operations(F) if os.path.basename(os.path.dirname(o["file"])) == a.unit]
    for op in ops:
        if op not in text:
            warns.append(f"contract operation {op} is not mentioned in the spec")
    if ops:
        for name in re.findall(r"`(\w+)`\s*\(contract", text):
            if name not in ops:
                fails.append(f"{name} is cited as a contract operation, but {a.unit}/openapi.yaml has no such operationId")
    # Decisions
    note = S.read(os.path.join(F, "construction", "design-note.md"))
    status = {r.get("id", ""): r.get("status", "").lower() for r in S.table_rows(S.section(note, "Decisions"), r"^D-\d+$")}
    for d in sorted(set(re.findall(r"\bD-\d+\b", text))):
        if status.get(d) != "chosen":
            fails.append(f"{d} is cited but is {status.get(d, 'not in the design note')}, not chosen")
    # Open questions and done
    oq = body["Open questions"]
    if oq and not re.fullmatch(r"(?i)none\.?", oq.strip()):
        fails.append("open questions remain: an agent cannot build this without a conversation (resolve them, R10)")
    if body["Done when"] and not re.search(r"`[^`]+`", body["Done when"]):
        fails.append("Done when names no command in backticks (the project's baseline, e2e, ...)")
    print(f"{os.path.relpath(path)}: {len(listed)} file(s), {len(ops)} contract operation(s)")
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
