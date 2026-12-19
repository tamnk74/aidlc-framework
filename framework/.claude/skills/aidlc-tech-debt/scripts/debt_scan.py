#!/usr/bin/env python3
"""Find and rank technical debt from evidence, weighted by risk tier.

Usage: debt_scan.py [--days 90] [--top 25] [--out aidlc/curate/debt.md] [--format md|json]

Signals (each item: what, where, evidence, points):
  coverage   a src/server or src/shared file under 80% lines (coverage/coverage-summary.json, from
             `pnpm test:coverage`; points grow with the gap)
  no-test    a server module src/server/**/x.ts without its sibling x.test.ts (CLAUDE.md: test-alongside)
  hotspot    a file changed often in the last --days days and large: churn x size, the top tenth only
  todo       a TODO/FIXME/HACK/XXX in src/ that names no ticket (T-nnn, DEF-nnnn, US-nnn)
  lint-off   an eslint-disable in src/
  skipped    a skipped or todo test (it.skip, describe.skip, test.todo)
  survivor   mutants that survived in a recorded mutation run (construction/evidence/*-mutation.json)
  flag       a rollout flag whose remove-by date has passed (operations/release/flags.md)
  adr        an ADR still `proposed` more than 30 days after its date
Points = base x tier (1-3, docs/aidlc/risk-tiers.md). Items whose file the improvement backlog already
names are marked `in backlog`. Writes nothing unless --out. Never FAILs: it ranks, the person chooses.
"""
import argparse, collections, datetime, glob, json, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D  # shared readers

BACKLOG = "docs/aidlc/improvement-backlog.md"
TICKET = re.compile(r"\b(T-\d+|DEF-\d+|US-\d+|NNN/T-\d+|\d{3}/T-\d+)")


def src_files(repo):
    return [f for f in D.git(repo, "ls-files", "src").split("\n") if f.endswith((".ts", ".tsx"))]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, default=90)
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--out")
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = a.repo or cfg.get("_repo_root", ".")
    rows = D.tier_rows(repo)
    items = []

    def add(kind, where, evidence, base):
        path = where.split(":")[0]
        tier = D.tier_of(path, rows) if "/" in path else 1
        items.append({"kind": kind, "where": where, "evidence": evidence, "tier": tier, "points": round(base * tier, 1)})

    files = src_files(repo)
    # coverage
    cov = os.path.join(repo, "coverage", "coverage-summary.json")
    cov_note = "coverage/coverage-summary.json not found: run `pnpm test:coverage` first"
    if os.path.isfile(cov):
        data = json.load(open(cov, encoding="utf-8"))
        cov_note = f"coverage from {datetime.date.fromtimestamp(os.path.getmtime(cov))}"
        for k, v in data.items():
            if k == "total":
                continue
            rel = os.path.relpath(k, os.path.abspath(repo)) if os.path.isabs(k) else k
            pct = v.get("lines", {}).get("pct", 100)
            if rel.startswith(("src/server", "src/shared")) and isinstance(pct, (int, float)) and pct < 80:
                add("coverage", rel, f"{pct:.1f}% lines, {v.get('branches', {}).get('pct', 0):.1f}% branches", (80 - pct) / 10)
    # no sibling test
    have = set(files)
    for f in files:
        if f.startswith("src/server/") and f.endswith(".ts") and not f.endswith((".test.ts", ".d.ts")):
            if f[:-3] + ".test.ts" not in have:
                add("no-test", f, "no sibling .test.ts", 3)
    # hotspots
    since = (datetime.date.today() - datetime.timedelta(days=a.days)).isoformat()
    churn = collections.Counter(p for p in D.git(repo, "log", f"--since={since}", "--format=", "--name-only", "--", "src").split("\n") if p)
    scores = []
    for f, n in churn.items():
        if f in have and not f.endswith(".test.ts"):
            size = sum(1 for _ in open(os.path.join(repo, f), encoding="utf-8", errors="replace"))
            scores.append((n * size, f, n, size))
    scores.sort(reverse=True)
    for sc, f, n, size in scores[:max(1, len(scores) // 10)]:
        if size >= 300:
            add("hotspot", f, f"{n} changes in {a.days} days, {size} lines", min(6, sc / 5000))
    # markers
    for f in files:
        try:
            lines = open(os.path.join(repo, f), encoding="utf-8").read().splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        for i, ln in enumerate(lines, 1):
            if re.search(r"\b(TODO|FIXME|HACK|XXX)\b", ln) and not TICKET.search(ln):
                add("todo", f"{f}:{i}", "TODO names no ticket", 1)
            if "eslint-disable" in ln:
                add("lint-off", f"{f}:{i}", re.sub(r".*(eslint-disable[\w-]*\s*[\w/@,-]*).*", r"\1", ln).strip(), 1)
            if re.search(r"\b(it|test|describe)\.(skip|todo)\(", ln):
                add("skipped", f"{f}:{i}", "skipped or todo test", 2)
    root = aidlc_config.specs_root(cfg)
    # mutation survivors
    for p in glob.glob(os.path.join(root, "*", "construction", "evidence", "*-mutation.json")):
        try:
            res = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for f, fr in (res.get("files") or {}).items():
            surv = fr.get("survived") or []
            if surv:
                lines = ", ".join(str(s.get("line", "?")) for s in surv[:6])
                add("survivor", f, f"{len(surv)} surviving mutant(s) at lines {lines}, score {fr.get('score')}% "
                    f"({os.path.relpath(p, repo)})", len(surv) / 2)
    # flags past remove-by
    today = datetime.date.today()
    for p in glob.glob(os.path.join(root, "*", "operations", "release", "flags.md")):
        for r in S.table_rows(S.read(p), r"^`[^`]+`$"):
            m = re.search(r"\d{4}-\d{2}-\d{2}", r.get("remove by", r.get("remove-by", "")))
            if m and datetime.date.fromisoformat(m.group(0)) < today and r.get("state", "").lower() != "removed":
                add("flag", os.path.relpath(p, repo), f"{r.get('flag')} was to be removed by {m.group(0)}", 3)
    # proposed ADRs
    for p in sorted(glob.glob(os.path.join(root, "system", "adr", "*.md"))):
        t = S.read(p)
        st = re.search(r"(?mi)^Status:\s*(\w+)", t)
        dt = re.search(r"(?mi)^Date:\s*(\d{4}-\d{2}-\d{2})", t)
        if st and st.group(1).lower() == "proposed" and dt and (today - datetime.date.fromisoformat(dt.group(1))).days > 30:
            add("adr", os.path.relpath(p, repo), f"proposed since {dt.group(1)}", 1)
    backlog = S.read(os.path.join(repo, BACKLOG))
    for it in items:
        path = it["where"].split(":")[0]
        it["in_backlog"] = bool(path and f"`{path}`" in backlog)
    items.sort(key=lambda x: (-x["points"], x["kind"], x["where"]))
    for n, it in enumerate(items, 1):
        it["id"] = f"DEBT-{n}"
    by_kind = collections.Counter(it["kind"] for it in items)
    if a.format == "json":
        text = json.dumps({"date": str(today), "coverage": cov_note, "by_kind": by_kind, "items": items}, indent=2)
    else:
        L = [f"# Technical debt ({today})", "",
             f"{len(items)} item(s): " + ", ".join(f"{k} {v}" for k, v in by_kind.most_common()) + f". {cov_note}.", "",
             "Points = base x risk tier. Ranked, not decided: the person picks what enters the improvement backlog.", "",
             "| ID | Kind | Where | Evidence | Tier | Points | Backlog |", "|---|---|---|---|---|---|---|"]
        for it in items[:a.top]:
            L.append(f"| {it['id']} | {it['kind']} | `{it['where']}` | {it['evidence']} | {it['tier']} | {it['points']} | "
                     f"{'in backlog' if it['in_backlog'] else '-'} |")
        if len(items) > a.top:
            L.append(f"\n{len(items) - a.top} more below the top {a.top} (`--top`).")
        text = "\n".join(L) + "\n"
    print(text)
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        open(a.out, "w", encoding="utf-8").write(text)


if __name__ == "__main__":
    main()
