#!/usr/bin/env python3
"""Collect the merged work in a release candidate, and check it is ready to launch (the Launch entry criteria).

Usage:
  release_manifest.py build --root NNN [--base v1.2.0|main] [--rc HEAD] [--version v1.3.0]
  release_manifest.py check --root NNN [--base ...] [--rc HEAD]

build writes <feature>/operations/release/manifest.md: the commits in base..rc with the tickets they name,
each ticket's tier, flag and rollback, its G3 row and review record, and a draft of the release notes made
from the tickets' titles (what the user can now do). It also creates operations/release/flags.md, where a
person keeps each rollout flag's state (off, partial, full); build never overwrites that file.

check FAIL: a feat/fix/refactor/perf commit naming no ticket (`Task:`) or defect (`Fixes:`); a named ticket
      with no ticket file, or one missing its tier, flag or rollback; a ticket with no approved G3 row naming
      it in gates.md; a ticket with no review record signed `Reviewed by:` (construction/reviews/T-nnn.md);
      a rollout flag without an owner or a removal date; a rollout flag that is `full` in flags.md with no
      removal task in construction/tasks.md; a commit filed under another feature that does not exist, has no such
      task, or has no approved G3 naming it (it ships with this release too).
check WARN: a docs/chore/test commit naming no ticket; a rollout flag past its removal date; commits that name
      another feature (their tickets are checked with that feature's --root, never read as this one's).
Base defaults to the last v* tag before the RC, else [project] default_branch, else (all of it merged, nothing tagged) the commit
that brought the framework in. An empty release FAILS: it proves nothing. Exit 1 on any FAIL.
"""
import argparse, datetime, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D, aidlc_launch as L  # shared readers

CODE_KINDS = re.compile(r"^(feat|fix|refactor|perf)(\(.+\))?!?:")


def flag_info(flag):
    """{name, kind, owner, remove_by} from 'Flag: `--x` · rollout · owner Tam · remove by 2027-03-01'."""
    if not flag or re.match(r"(?i)none\b", flag):
        return None
    name = re.search(r"`([^`]+)`", flag)
    kind = "rollout" if re.search(r"(?i)\brollout\b", flag) else ("permanent" if re.search(r"(?i)\bpermanent\b", flag) else "")
    owner = re.search(r"(?i)\bowner:?\s+([^·,;]+?)\s*(?:[·,;]|$)", flag)
    rb = re.search(r"(?i)remove(?:\s+by)?:?\s+(\d{4}-\d{2}-\d{2})", flag)
    return {"name": name.group(1) if name else flag.split()[0], "kind": kind, "owner": owner.group(1).strip() if owner else "",
            "remove_by": rb.group(1) if rb else ""}


def flag_states(F):
    out = {}
    for r in S.table_rows(S.read(L.release_dir(F, "flags.md")), r"^`[^`]+`$"):
        out[r.get("flag", "").strip("` ")] = r.get("state", "").strip().lower()
    return out


def collect(F, repo, base, rc):
    num = os.path.basename(F)[:3]
    commits = L.range_commits(repo, base, rc)
    tids = []
    for c in commits:
        for t in L.own_tasks(c, F):
            if t not in tids:
                tids.append(t)
    tickets = {t: D.ticket(F, t) for t in tids}
    g3 = [g for g in S.gates(F) if g["gate"] == "G3" and g["decision"].startswith("approved")]
    reviews = {}
    for t in tids:
        text = S.read(os.path.join(F, "construction", "reviews", f"{t}.md"))
        m = re.search(r"(?m)^\s*Reviewed by:\s*([^,\n]+?)\s+on\s+(\d{4}-\d{2}-\d{2})", text)
        reviews[t] = (m.group(1).strip(), m.group(2)) if m else None
    return num, commits, tids, tickets, g3, reviews


def build(a, F, repo, base, rc):
    num, commits, tids, tickets, g3, reviews = collect(F, repo, base, rc)
    tasks = {t["id"]: t for t in S.tasks(F)}
    lines = [f"# Release manifest: {os.path.basename(F)}{(' ' + a.version) if a.version else ''}",
             "Status: Draft", "",
             f"Release candidate: `{rc}` = `{L.sha(repo, rc)[:12]}` · base `{base}` = `{L.sha(repo, base)[:12]}` · "
             f"built {datetime.date.today().isoformat()} by `release_manifest.py build`", "",
             "## Commits", "", "| Commit | Date | Subject | Tickets |", "|---|---|---|---|"]
    for c in commits:
        lines.append(f"| `{c['sha']}` | {c['date']} | {c['subject']} | {', '.join([(f'{n}/' if n and n != num else '') + t for n, t in c['refs']] + c['defects']) or '-'} |")
    lines += ["", "## Tickets", "", "| Ticket | Title | Tier | Flag | Rollback | G3 | Review |", "|---|---|---|---|---|---|---|"]
    for t in tids:
        tk = tickets[t]
        title = tasks.get(t, {}).get("title", "")
        if tk:
            head = re.search(r"(?m)^#\s*T-\d+:?\s*(.+)$", tk["text"])
            title = head.group(1).strip() if head else title
        rb = re.sub(r"\s+", " ", (tk or {}).get("rollback", "")).strip()[:70]
        has_g3 = any(re.search(rf"\b{t}\b", g.get("scope", "")) for g in g3)
        rv = reviews.get(t)
        lines.append(f"| {t} | {title} | {(tk or {}).get('tier') or '?'} | {(tk or {}).get('flag') or '?'} | {rb or '?'} | "
                     f"{'approved' if has_g3 else 'missing'} | {(rv[0] + ', ' + rv[1]) if rv else 'missing'} |")
    lines += ["", "## Release notes (draft)", "",
              "<!-- Drafted from the tickets: what the user can now do. The owner edits this before the tag. -->", ""]
    for t in tids:
        tk = tickets[t]
        head = re.search(r"(?m)^#\s*T-\d+:?\s*(.+)$", tk["text"]) if tk else None
        if head:
            lines.append(f"- {head.group(1).strip()} ({num}/{t})")
    for c in commits:
        if not c["tasks"] and c["subject"].startswith("fix"):
            what = re.sub(r"^fix(\(.+\))?!?:\s*", "", c["subject"])
            lines.append(f"- Fixed: {what}" + (f" ({', '.join(c['defects'])})" if c["defects"] else ""))
    path = L.release_dir(F, "manifest.md")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    fl = L.release_dir(F, "flags.md")
    if not os.path.isfile(fl):
        rows = []
        for t in tids:
            info = flag_info((tickets[t] or {}).get("flag", ""))
            if info and info["kind"] == "rollout":
                rows.append(f"| `{info['name']}` | {t} | {info['owner'] or '?'} | {info['remove_by'] or '?'} | off | |")
        with open(fl, "w", encoding="utf-8") as f:
            f.write("# Rollout flags\n\n<!-- A person sets State as the rollout widens: off, partial, full. "
                    "A full flag needs a removal task in construction/tasks.md. -->\n\n"
                    "| Flag | Ticket | Owner | Remove by | State | Removal task |\n|---|---|---|---|---|---|\n" + "\n".join(rows) + "\n")
    print(f"Wrote {os.path.relpath(path)}: {len(commits)} commit(s), {len(tids)} ticket(s)")
    print("Result: PASS")


def check(a, F, repo, base, rc):
    num, commits, tids, tickets, g3, reviews = collect(F, repo, base, rc)
    fails, warns = [], []
    if not commits:
        fails.append(L.empty_release(repo, base, rc) or f"no commits in {base}..{rc}")
    for c in commits:
        if not c["tasks"] and not c["defects"]:
            (fails if CODE_KINDS.match(c["subject"]) else warns).append(
                f"commit {c['sha']} '{c['subject'][:60]}' names no ticket (`Task: {num}/T-nnn`) or defect (`Fixes: DEF-nnnn`)")
    for f in sorted({f for c in commits for f in c["features"] if f != num}):
        theirs = [c["sha"] for c in commits if f in c["features"]]
        warns.append(f"{len(theirs)} commit(s) name feature {f}, not {num} ({', '.join(theirs[:3])}{', ...' if len(theirs) > 3 else ''}): "
                     f"they ship too, so check them with --root {f}")
    for f, t in dict.fromkeys(r for c in commits for r in c["refs"] if r[0] not in ("", num)):
        O = D.by_number(os.path.dirname(os.path.abspath(F))).get(f)
        if not O:
            fails.append(f"{f}/{t}: there is no feature {f}")
        elif t not in ([D.FAST_TASK] if D.is_fast(O) else [x["id"] for x in S.tasks(O)]):
            fails.append(f"{f}/{t}: not a task of {os.path.basename(O)}")
        elif not any(g["gate"] == "G3" and g["decision"].startswith("approved") and re.search(rf"\b{t}\b", g.get("scope", "")) for g in S.gates(O)):
            fails.append(f"{f}/{t}: no approved G3 row naming it in {os.path.basename(O)}/gates.md, and it ships with this release")
    tasks = S.tasks(F)
    states = flag_states(F)
    today = datetime.date.today().isoformat()
    for t in tids:
        tk = tickets[t]
        if not tk:
            fails.append(f"{t}: no ticket contract (construction/tickets/{t}.md): its tier, flag and rollback are unknown")
            continue
        if not tk["tier"]:
            fails.append(f"{t}: no risk tier")
        if not tk["flag"]:
            fails.append(f"{t}: no `Flag:` line")
        if not re.sub(r"(?s)<!--.*?-->", "", tk["rollback"]).strip():
            fails.append(f"{t}: no rollback plan")
        if not any(re.search(rf"\b{t}\b", g.get("scope", "")) for g in g3):
            fails.append(f"{t}: no approved G3 row naming it in gates.md (reviewed at its tier before merge)")
        if not reviews.get(t):
            fails.append(f"{t}: no review record signed `Reviewed by:` (construction/reviews/{t}.md)")
        info = flag_info(tk["flag"])
        if info and info["kind"] != "permanent":
            if info["kind"] != "rollout":
                warns.append(f"{t}: flag {info['name']} is neither `rollout` nor `permanent`; say which")
            if not info["owner"] or not info["remove_by"]:
                fails.append(f"{t}: rollout flag {info['name']} needs an owner and a removal date (`owner X · remove by YYYY-MM-DD`)")
            elif info["remove_by"] < today:
                warns.append(f"{t}: rollout flag {info['name']} was due for removal on {info['remove_by']} (stale flags are debt)")
            if states.get(info["name"]) == "full":
                rm = [x for x in tasks if re.search(r"(?i)\bremove\b", x["title"]) and
                      (info["name"].lstrip("-") in x["title"] or info["name"] in x.get("refs", ""))]
                if not rm:
                    fails.append(f"{t}: flag {info['name']} is fully on but no task in tasks.md removes it")
    print(f"{base}..{rc}: {len(commits)} commit(s), {len(tids)} ticket(s): {', '.join(tids) or '-'}")
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["build", "check"])
    ap.add_argument("--root", required=True)
    ap.add_argument("--base", default=None)
    ap.add_argument("--rc", default="HEAD")
    ap.add_argument("--version", default="")
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = a.repo or cfg.get("_repo_root", ".")
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg))
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    if not D.is_git(repo):
        sys.exit(f"{repo} is not a git repository")
    base = a.base or L.default_base(repo, cfg, a.rc)
    if not L.sha(repo, a.rc) or not L.sha(repo, base):
        sys.exit(f"unknown ref: {a.rc if not L.sha(repo, a.rc) else base}")
    (build if a.action == "build" else check)(a, F, repo, base, a.rc)


if __name__ == "__main__":
    main()
