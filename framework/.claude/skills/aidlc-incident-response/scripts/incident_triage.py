#!/usr/bin/env python3
"""Triage an incident: correlate the log anomalies around a time with what recently changed, and draft a summary.

Usage: incident_triage.py --log ~/kestrel.log --at "2026-12-17T10:00" [--window 2h] [--days 14]
                          [--title "500s on the overview"] [--write]

It compares the window before --at with the window after (log_scan.py's rules), lists the commits that reached
the default branch in the last --days days (ticket, tier of the files, agent or person, model), maps each
failing route to the modules its handler imports in routes.ts, and ranks the commits that touched those modules
first. It also lists the rollout flags that are on and the mitigations the Release Plans name.
The output is a DRAFT for a person to check against the evidence: it never mitigates, restarts or reverts.
--write saves it to <curate dir>/triage/<date>-<slug>.md. Paths, names and messages from the logs are never
copied: route templates, codes and src/ frames only. Read-only otherwise.
"""
import argparse, datetime, glob, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "aidlc-workflow-status", "scripts"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "aidlc-log-analysis", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D, aidlc_curate as C  # shared readers
import log_scan  # noqa: E402

IMPORT = re.compile(r"import\s+(?:type\s+)?(?:\{([^}]*)\}|\*\s+as\s+(\w+)|(\w+))\s+from\s+'([^']+)'")


def handler_modules(repo, tpl):
    """Source files a route's handler calls, from routes.ts's imports. Best effort; routes.ts itself always."""
    path = os.path.join(repo, "src", "server", "http", "routes.ts")
    text = S.read(path)
    names = {}
    for m in IMPORT.finditer(text):
        target = os.path.normpath(os.path.join("src/server/http", m.group(4))) if m.group(4).startswith(".") else None
        if not target:
            continue
        for n in ([x.split(" as ")[-1].strip() for x in m.group(1).split(",")] if m.group(1) else [m.group(2) or m.group(3)]):
            if n:
                names[n] = target
    out = ["src/server/http/routes.ts"]
    i = text.find(f"path: '{tpl}'")
    if i < 0:
        return out
    j = text.find("method:", i + 1)  # the next route starts with its method
    block = text[max(0, text.rfind("{", 0, i)):(j if j > 0 else i + 600)]
    for ident in re.findall(r"\b([A-Za-z_]\w*)\s*[.(]", block):
        if ident in names and names[ident] not in out:
            out.append(names[ident])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--log", nargs="+", required=True)
    ap.add_argument("--at", default="now")
    ap.add_argument("--window", default="2h")
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--title", default="incident")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = a.repo or cfg.get("_repo_root", ".")
    at, span = C.parse_when(a.at), C.parse_span(a.window)
    table = C.routes(repo)
    before, _ = C.parse_logs(a.log, C.iso(at - span), C.iso(at))
    after, _ = C.parse_logs(a.log, C.iso(at), C.iso(at + span))
    sb, sa = log_scan.summarize(before, table), log_scan.summarize(after, table)
    found = log_scan.anomalies(sa, sb if before else None)
    failing = [k for k, r in sa["routes"].items() if r["errors5xx"] or (r["p95"] and sb["routes"].get(k, {}).get("p95") and
               r["p95"] > 1.5 * sb["routes"][k]["p95"])]
    failing = [k.split(" ", 1)[-1] for k in failing] + [k.split(" at ")[0] for k in sa["unhandled"]]
    failing = [k for k in dict.fromkeys(failing) if k.startswith("/api/")]
    modules = []
    for k in failing:
        for f in handler_modules(repo, k.split(" ", 1)[-1]):
            if f not in modules:
                modules.append(f)
    frames = [k.split(" at ")[-1].split(":")[0] for k in sa["unhandled"]]
    br = cfg.get("project", {}).get("default_branch", "main")
    since = (at - datetime.timedelta(days=a.days)).strftime("%Y-%m-%d")
    raw = D.git(repo, "log", br, f"--since={since}", f"--until={C.iso(at)}",
                "--format=%x1eSTART%H%x1f%aI%x1f%s%x1f%b%x1f", "--name-only")
    rows = D.tier_rows(repo)
    commits = []
    for rec in raw.split("\x1eSTART")[1:]:
        parts = rec.split("\x1f")
        if len(parts) < 5:
            continue
        sha, date, subj, msg = parts[0].strip(), parts[1], parts[2], parts[3]
        files = [f.strip() for f in parts[4].splitlines() if f.strip()]
        model = re.search(r"(?im)^Co-Authored-By:\s*(Claude[^<\n]*)", msg)
        human = re.search(r"(?im)^Model:\s*none", msg)
        task = re.findall(r"(?im)^Tasks?:\s*(.+)$", msg)
        hit = [f for f in files if f in modules[1:] or f in frames]
        commits.append({"sha": sha[:9], "date": date[:16], "subject": subj, "task": task[0].strip() if task else "-",
                        "by": model.group(1).strip() if model else ("person" if human else "unknown"),
                        "tier": max([D.tier_of(f, rows) for f in files if D.is_code(f)] or [1]), "hits": hit})
    commits.sort(key=lambda c: c["date"], reverse=True)  # newest first, then those touching the failing path
    commits.sort(key=lambda c: 0 if c["hits"] else 1)
    flags = []
    for p in glob.glob(os.path.join(aidlc_config.specs_root(cfg), "*", "operations", "release", "flags.md")):
        for r in S.table_rows(S.read(p), r"^`[^`]+`$"):
            if r.get("state", "").lower() in ("partial", "full"):
                flags.append(f"{r.get('flag')} ({r.get('state')}, {os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(p))))})")
    L = [f"# Triage: {a.title}", "Status: draft (a person checks it against the evidence before acting)", "",
         f"Incident time: {C.iso(at)}Z · window ±{a.window} · log events {len(before)} before, {len(after)} after", "",
         "## What the logs show", ""]
    L += [f"- **{l}**: {w}" for l, w in found] or ["- No anomaly after the incident time compared with the window before it."]
    L += ["", "## What it affects", ""]
    L += [f"- `{k}`" for k in dict.fromkeys(failing)] or ["- No failing route found in the logs."]
    if modules:
        L += ["", "Modules behind those routes: " + ", ".join(f"`{m}`" for m in modules)]
    L += ["", f"## What changed (commits on {br} in the last {a.days} days, those touching the failing path first, newest first)", "",
          "| Commit | Date | Subject | Ticket | Written by | Tier | Touches the failing path |", "|---|---|---|---|---|---|---|"]
    for c in commits[:15]:
        L.append(f"| `{c['sha']}` | {c['date']} | {c['subject'][:60]} | {c['task']} | {c['by']} | {c['tier']} | {', '.join(c['hits']) or '-'} |")
    if not commits:
        L.append("| - | - | no commits in the window | - | - | - | - |")
    L += ["", "## Flags that are on", ""] + ([f"- {f}" for f in flags] or ["- None recorded."])
    L += ["", "## Mitigation options (the person decides and runs them)", "",
          "1. Turn the rollout flag off and restart, when the change sits behind one.",
          f"2. Revert the suspect commit on {br} (`git revert <sha>`) and restart; or roll back to the previous image tag.",
          "3. Restart with `--read-only` while the cause is found, when the failure is on a write path.",
          "", "Restore service first; the root cause comes after (`/aidlc-rca`)."]
    text = "\n".join(L) + "\n"
    print(text)
    if a.write:
        slug = re.sub(r"[^a-z0-9]+", "-", a.title.lower()).strip("-")[:40] or "incident"
        out = C.curate_dir(cfg, "triage", f"{at.strftime('%Y-%m-%d')}-{slug}.md")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"Saved {os.path.relpath(out)}")


if __name__ == "__main__":
    main()
