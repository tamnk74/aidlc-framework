#!/usr/bin/env python3
"""Check a ticket contract (construction/tickets/T-nnn.md): criteria, data touched, tier, flag, rollback.

Usage:
  ticket_check.py --root aidlc/specs/NNN-slug --ticket T-003 [--entry] [--repo .]
  ticket_check.py --root NNN --all            every ticket of the feature, plus criteria no ticket covers

FAIL: no ticket file or no Status line; a required section (Acceptance criteria, Data touched, Files,
      Risk tier, Flag, Rollback) missing or empty; T-nnn not in construction/tasks.md; a criterion that
      is not in inception/user-stories.md, or whose text differs from it; a level other than unit, int,
      contract or e2e; a data class not in the list; secret-values on a ticket below Tier 3; a cloud-write
      (a write to an external cloud service) whose Data text matches none of the regexes in
      `[develop] allowed_cloud_writes` of aidlc/config.toml (default: none, so every cloud-write needs the
      owner's decision first); a declared tier lower than the
      highest tier of its files; no `Flag:` line, or `none` without a reason; a `change` file that does
      not exist, a `create` file that already does (unless this feature's own commit added it since the unit's G2).
      --all: a criterion of a task's stories that no ticket covers.
      --entry (Develop entry criteria): G2 not approved for the ticket's unit; Status is not Ready;
      no spec for the unit.
WARN: a criterion not in Given/When/Then form; a platform-write, cloud-write or local-state criterion tested
      only at unit level; a file not in the unit's spec; a task estimated L or XL (slice it thinner);
      a local-state write whose rollback does not mention the state file (the file name pattern is
      `[develop] state_file_pattern`; without it the rollback is only checked for "state file" or ".json").
Exit 1 on any FAIL. The result is evidence for Develop entry and Gate G3, not an approval.
"""
import argparse, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D  # shared readers

SECTIONS = ("Acceptance criteria", "Data touched", "Files", "Risk tier", "Flag", "Rollback")
CLASSES = ("none", "local-state", "platform-read", "platform-write", "secret-metadata", "secret-values", "cloud-read", "cloud-write")
BOUNDARY = ("platform-write", "cloud-write", "local-state", "platform-read", "cloud-read")
LEGACY = {"cluster-read": "platform-read", "cluster-write": "platform-write", "gcp-read": "cloud-read", "gcp-write": "cloud-write"}  # names before 0.2


def norm(s):
    return re.sub(r"[\s*_`]+", " ", s or "").strip().lower()


def check_one(F, tid, repo, entry, fails, warns, cfg=None):
    t = D.ticket(F, tid)
    if not t:
        fails.append(f"{tid}: {os.path.relpath(D.ticket_path(F, tid))} not found (write it with aidlc-ticket-contract)")
        return None
    if not S.has_status_line(t["path"]):
        fails.append(f"{tid}: no `Status:` line")
    for s in SECTIONS:
        b = D.h2(t["text"], s)
        if b is None:
            fails.append(f"{tid}: no `## {s}` section")
        elif not re.sub(r"(?s)<!--.*?-->", "", b).strip():
            fails.append(f"{tid}: `## {s}` is empty")
    task = {x["id"]: x for x in S.tasks(F)}.get(tid)
    if not task:
        fails.append(f"{tid} is not in construction/tasks.md")
    elif task["est"].upper() in ("L", "XL"):
        warns.append(f"{tid} is estimated {task['est']}: slice it thinner so it merges and reverts on its own")
    # criteria
    stories = S.stories(F)
    known = {ac: txt for d in stories.values() for ac, txt in d["acs"].items()}
    if not t["criteria"]:
        fails.append(f"{tid}: the Acceptance criteria table has no US-n.m rows")
    for d in t["data"]:
        d["class"] = LEGACY.get(d["class"], d["class"])
    classes = {d["class"] for d in t["data"]}
    dev = (cfg or {}).get("develop", {}) or {}
    allowed_writes = dev.get("allowed_cloud_writes", []) or []
    state_rx = "(?i)state file|\\.json" + ("|" + dev["state_file_pattern"] if dev.get("state_file_pattern") else "")
    for cid, c in t["criteria"].items():
        if cid not in known:
            fails.append(f"{tid}: {cid} is not in inception/user-stories.md")
            continue
        if c["text"] and norm(c["text"]) not in norm(known[cid]) and norm(known[cid]) not in norm(c["text"]):
            fails.append(f"{tid}: {cid} is reworded; copy it from user-stories.md (a change to it is a CR, R3)")
        if not re.search(r"(?i)\bgiven\b.*\bwhen\b.*\bthen\b", known[cid]):
            warns.append(f"{tid}: {cid} is not in Given/When/Then form")
        if c["level"] not in D.LEVELS:
            fails.append(f"{tid}: {cid} level '{c['level']}' is not unit, int, contract or e2e")
    if classes & set(BOUNDARY) and t["criteria"] and all(c["level"] == "unit" for c in t["criteria"].values()):
        warns.append(f"{tid}: it touches {', '.join(sorted(classes & set(BOUNDARY)))}, yet every criterion is unit-level;"
                     " a boundary needs an int, contract or e2e test")
    # data
    if not t["data"]:
        fails.append(f"{tid}: Data touched has no rows (write `| none | - | none |` when it touches nothing)")
    for d in t["data"]:
        if d["class"] not in CLASSES:
            fails.append(f"{tid}: data class '{d['class']}' is not one of {', '.join(CLASSES)}")
        if d["class"] == "cloud-write" and not any(re.search(rx, d["data"], re.I) for rx in allowed_writes):
            fails.append(f"{tid}: '{d['data']}' is a cloud-service write that is not in [develop] allowed_cloud_writes;"
                         " it needs the owner's explicit decision before a ticket (Forbidden)")
    if "local-state" in classes and any(d["access"] == "write" for d in t["data"] if d["class"] == "local-state") \
            and not re.search(state_rx, t["rollback"]):
        warns.append(f"{tid}: it writes local state; say in Rollback what happens to the state file after a revert")
    # files and tier
    rows = D.tier_rows(repo)
    spec = S.read(os.path.join(F, "construction", t["unit"], "spec.md")) if t["unit"] else ""
    top = 1
    for f, action in t["files"].items():
        exists = os.path.exists(os.path.join(repo, f))
        if action == "change" and not exists:
            fails.append(f"{tid}: {f} is marked change, but it does not exist")
        elif action == "create" and exists and (built := D.built_since_g2(repo, F, t["unit"], f)) is None:
            warns.append(f"{tid}: {f} is marked create and it exists; git cannot tell since when (a shallow clone, or the file is ignored)")
        elif action == "create" and exists and not built:
            fails.append(f"{tid}: {f} is marked create, but it already exists")
        if spec and f not in spec:
            warns.append(f"{tid}: {f} is not in {t['unit']}'s spec; update the spec or drop it")
        top = max(top, D.tier_of(f, rows))
    if not t["files"] and D.h2(t["text"], "Files"):
        fails.append(f"{tid}: the Files table has no rows")
    if "secret-values" in classes:
        top = 3
    if t["tier"] is None:
        fails.append(f"{tid}: Risk tier has no `Tier: 1|2|3` line")
    elif t["tier"] < top:
        fails.append(f"{tid}: declared Tier {t['tier']}, but its files or data make it Tier {top}")
    # flag
    if not t["flag"]:
        fails.append(f"{tid}: no `Flag:` line under ## Flag")
    elif re.match(r"(?i)none\b", t["flag"]) and not re.match(r"(?i)none\s*[:,-]\s*\S", t["flag"]):
        fails.append(f"{tid}: `Flag: none` needs a reason (`none: <why it ships whole>`)")
    # entry criteria
    if entry:
        if t["status"] != "ready":
            fails.append(f"{tid}: Status is '{t['status'] or 'missing'}', not Ready")
        g2 = [g for g in S.gates(F) if g["gate"] == "G2" and g["decision"].startswith("approved")
              and (not t["unit"] or t["unit"] in g.get("scope", "") or not S.ids("uow", g.get("scope", "")))]
        if not g2:
            fails.append(f"{tid}: G2 (spec and contract) is not approved for {t['unit'] or 'its unit'} in gates.md (R1)"
                         + (": it was given in advance, and strict mode is on" if any(g["gate"] == "G2" and g["decision"] == S.IN_ADVANCE for g in S.gates(F)) else ""))
        if t["unit"] and not os.path.isfile(os.path.join(F, "construction", t["unit"], "spec.md")):
            fails.append(f"{tid}: {t['unit']} has no spec.md (aidlc-agent-spec)")
    return t


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True, help="feature folder, number (003) or name")
    ap.add_argument("--ticket", help="T-nnn")
    ap.add_argument("--all", action="store_true", help="every ticket, and criteria no ticket covers")
    ap.add_argument("--entry", action="store_true", help="also the Develop entry criteria")
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = a.repo or cfg.get("_repo_root", ".")
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg))
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    if not a.ticket and not a.all:
        sys.exit("name a --ticket T-nnn or pass --all")
    fails, warns = [], []
    if a.all:
        tdir = os.path.join(F, "construction", "tickets")
        ids = sorted(f[:-3] for f in os.listdir(tdir) if re.match(r"T-\d+\.md$", f)) if os.path.isdir(tdir) else []
        if not ids:
            fails.append("no tickets in construction/tickets/ (slice the spec with aidlc-ticket-contract)")
        got = [check_one(F, i, repo, a.entry, fails, warns, cfg) for i in ids]
        covered = {c for t in got if t for c in t["criteria"]}
        stories = S.stories(F)
        need = {ac for task in S.tasks(F) for sid in task["stories"] for ac in stories.get(sid, {}).get("acs", {})}
        for ac in sorted(need - covered):
            fails.append(f"{ac} is in a task's story but in no ticket")
        print(f"{len(ids)} ticket(s), {len(covered)}/{len(need)} criteria covered")
    else:
        t = check_one(F, a.ticket, repo, a.entry, fails, warns, cfg)
        if t:
            print(f"{os.path.relpath(t['path'])}: {len(t['criteria'])} criteria, {len(t['files'])} file(s), Tier {t['tier']}")
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
