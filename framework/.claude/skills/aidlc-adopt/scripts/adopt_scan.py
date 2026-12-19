#!/usr/bin/env python3
"""List what in an installed AI-DLC framework still describes the project it was written in (Kestrel).

Usage: adopt_scan.py [--format md|json] [--terms extra,regex] [--lines 6]

The framework was written for a project called Kestrel. Its skills, commands and personas keep that project's
examples ("Kestrel's reading", KESTREL_*_FILE, ports 7420/7421, guardWrite...). After installing it in another
project, this scan lists the files and lines to retarget so `/aidlc-adopt` can rewrite them for the host project.

It scans .claude/skills/aidlc-*, .claude/agents/aidlc-*, .claude/commands/aidlc-*, docs/aidlc/COMMANDS.md and
aidlc/knowledge/roles, never tests or evals. A file is `prose` (Markdown: reword it) or `code` (a script
that reads a Kestrel-shaped input: configure it, or leave it unused). Files already adapted are listed as `done` when
docs/aidlc/adoption.md names them. Read-only; always exits 0 (it ranks work, it does not gate).
"""
import argparse, glob, json, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S  # shared readers

TERMS = [r"\bKestrel", r"\bKESTREL_", r"\b742[01]\b", r"\bguard(?:Write|Delete|CloudWrite)\b", r"\bisProduction\b",
         r"\broutes\.ts\b", r"\bk3s\b", r"\bkubeconfig\b", r"\bGKE\b", r"\bkubectl\b", r"\bKubernetes\b",
         r"\bgcloud\b|\bGoogle Cloud\b", r"\btokens\.css\b", r"\bpnpm\b"]
GLOBS = [".claude/skills/aidlc-*/**/*", ".claude/skills/design-hub-*/**/*", ".claude/agents/aidlc-*.md",
         ".claude/commands/aidlc-*.md", "docs/aidlc/COMMANDS.md", "docs/aidlc/README.md", "aidlc/knowledge/roles/*.md"]
SKIP = re.compile(r"(/tests?/|/evals?/|__pycache__|\.pyc$|learned-rules\.md$|adopt_scan\.py$|/aidlc-adopt/)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--terms", default="", help="more regexes, comma-separated, for what else is yours to retarget")
    ap.add_argument("--lines", type=int, default=6, help="sample lines shown per file")
    a = ap.parse_args()
    cfg = aidlc_config.load()
    root = cfg["_repo_root"]
    if cfg.get("project", {}).get("name", "").lower() == "kestrel":
        print("This is Kestrel, the project the framework was written in: nothing to retarget.")
        return
    rx = re.compile("|".join(TERMS + [t for t in a.terms.split(",") if t]))
    done = S.read(os.path.join(root, "docs", "aidlc", "adoption.md"))
    files, seen = [], set()
    for g in GLOBS:
        for p in sorted(glob.glob(os.path.join(root, g), recursive=True)):
            rel = os.path.relpath(p, root)
            if not os.path.isfile(p) or SKIP.search("/" + rel) or rel in seen:
                continue
            seen.add(rel)
            try:
                lines = open(p, encoding="utf-8").read().splitlines()
            except UnicodeDecodeError:
                continue
            hits = [(i, ln.strip()) for i, ln in enumerate(lines, 1) if rx.search(ln)]
            if hits:
                files.append({"file": rel, "kind": "code" if rel.endswith(".py") else "prose", "hits": len(hits),
                              "done": f"`{rel}`" in done, "sample": [{"line": i, "text": t[:160]} for i, t in hits[:a.lines]]})
    files.sort(key=lambda f: (f["done"], f["kind"] != "prose", -f["hits"]))
    todo = [f for f in files if not f["done"]]
    if a.format == "json":
        print(json.dumps({"project": cfg.get("project", {}).get("name"), "todo": len(todo), "files": files}, indent=2))
        return
    print(f"# Retarget the framework for {cfg.get('project', {}).get('name') or 'this project'}\n")
    print(f"{len(todo)} of {len(files)} file(s) still describe Kestrel. Prose first (reword it), then code (configure or skip).\n")
    print("| File | Kind | Hits | State |\n|---|---|---|---|")
    for f in files:
        print(f"| `{f['file']}` | {f['kind']} | {f['hits']} | {'adapted' if f['done'] else 'to do'} |")
    for f in todo[:12]:
        print(f"\n## {f['file']}\n")
        for s in f["sample"]:
            print(f"- line {s['line']}: {s['text']}")
    if len(todo) > 12:
        print(f"\n...and {len(todo) - 12} more; run with --format json for all of them.")


if __name__ == "__main__":
    main()
