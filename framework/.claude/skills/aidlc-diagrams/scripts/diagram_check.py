#!/usr/bin/env python3
"""Check that the Mermaid diagrams in a document name only things that exist, or mark them new.

Usage: diagram_check.py <file.md> [--root aidlc/specs/NNN-slug] [--repo .] [--routes path/to/routes-file]

For each ```mermaid block:
FAIL: no known diagram type on the first line; a `src/...` path that does not exist in the repo;
      an `/api/...` route not found in the routes file and not labelled `(new)` (the routes file is
      --routes, or `[diagrams] routes_file` in aidlc/config.toml, and `[diagrams] route_regex` is the
      regex whose first group captures a route path; with no routes file the route check is skipped);
      a D-n, US-nnn, FR-nnn or NFR-nnn that the feature does not have (when the feature is known).
WARN: a `(new)` or `(changed)` element with no `%%` trace comment just above it; more than 25 nodes.
The feature is --root, or else the NNN-slug folder the file sits in. Exit 1 on any FAIL.
"""
import argparse, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S  # shared readers

TYPES = ("flowchart", "graph", "sequenceDiagram", "stateDiagram", "stateDiagram-v2", "erDiagram", "classDiagram",
         "C4Context", "C4Container", "C4Component", "C4Dynamic", "journey", "gantt", "mindmap", "timeline", "block-beta")
SRC = re.compile(r"(?<![\w/.-])((?:src|test|e2e|scripts)/[\w./-]+\.\w+)")
API = re.compile(r"(?<![\w/])(/api/[\w/:{}.-]*[\w}])")
TRACE = re.compile(r"\b(D-\d+|US-\d+(?:\.\d+)?|N?FR-\d+)\b")


def blocks(text):
    """[(line number, [lines])] for each ```mermaid fenced block."""
    out, cur, start = [], None, 0
    for i, ln in enumerate(text.splitlines(), 1):
        if cur is None and re.match(r"^\s*```\s*mermaid\s*$", ln):
            cur, start = [], i
        elif cur is not None and re.match(r"^\s*```\s*$", ln):
            out.append((start, cur))
            cur = None
        elif cur is not None:
            cur.append(ln)
    return out


DEFAULT_ROUTE_REGEX = r"""['"`](/api/[^'"`\s]*)['"`]"""


def route_patterns(path, regex):
    """Regexes for every route path found in the routes file; `:name` segments match anything."""
    text = S.read(path)
    paths = set(re.findall(regex, text))
    return [re.compile("^" + re.sub(r":\w+", "[^/]+", p) + "/?$") for p in paths]


def normalise(route):
    """`/api/ctx/{context}/pods` and `/api/ctx/:context/pods` both become a concrete path."""
    return re.sub(r"\{\w+\}|:\w+|<[^>]+>", "x", route)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--root", help="feature folder, number (003) or name")
    ap.add_argument("--repo", default=None, help="repository root (default: found from the config)")
    ap.add_argument("--routes", default=None, help="file that declares the API routes (default: [diagrams] routes_file)")
    a = ap.parse_args()
    if not os.path.isfile(a.file):
        sys.exit(f"{a.file} not found: write it with the aidlc-diagrams skill")
    cfg = aidlc_config.load()
    repo = a.repo or cfg.get("_repo_root", ".")
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg)) if a.root else None
    if not F:
        m = re.search(r"(.*?/\d{3}-[\w-]+)/", os.path.abspath(a.file))
        F = m.group(1) if m else None
    known = set()
    if F:
        known |= set(S.requirements(F))
        for sid, st in S.stories(F).items():
            known |= {sid, *st["acs"]}
        known |= set(re.findall(r"(?m)^\|\s*(D-\d+)\s*\|", S.read(os.path.join(F, "construction", "design-note.md"))))
    dcfg = cfg.get("diagrams", {}) or {}
    routes_file = a.routes or dcfg.get("routes_file", "")
    routes = None
    if routes_file:
        rpath = routes_file if os.path.isabs(routes_file) else os.path.join(repo, routes_file)
        if os.path.isfile(rpath):
            routes = route_patterns(rpath, dcfg.get("route_regex", DEFAULT_ROUTE_REGEX))
        else:
            print(f"skipped: route check, routes file {routes_file} not found")
    else:
        print("skipped: route check, no routes file (set [diagrams] routes_file in aidlc/config.toml or pass --routes)")
    found = blocks(S.read(a.file))
    if not found:
        sys.exit(f"{a.file}: no ```mermaid blocks")
    fails, warns = [], []
    for start, lines in found:
        where = f"block at line {start}"
        first = next((l.strip() for l in lines if l.strip() and not l.strip().startswith("%%")), "")
        if first.split(" ")[0] not in TYPES:
            fails.append(f"{where}: first line '{first[:40]}' is not a Mermaid diagram type")
        nodes = set()
        for i, ln in enumerate(lines):
            body = ln.split("%%")[0]
            for p in SRC.findall(body):
                if not os.path.exists(os.path.join(repo, p)) and "(new)" not in ln:
                    fails.append(f"{where}: {p} does not exist (mark it `(new)` if this feature adds it)")
            for r in API.findall(body):
                if routes is not None and "(new)" not in ln and "(changed)" not in ln and not any(rx.match(normalise(r)) for rx in routes):
                    fails.append(f"{where}: route {r} is not in the routes file (mark it `(new)` if this feature adds it)")
            if F and known:
                for t in TRACE.findall(ln):
                    if t not in known:
                        fails.append(f"{where}: {t} is not in this feature's brief or design note")
            if re.search(r"\((new|changed)\)", body):
                prev = lines[i - 1] if i else ""
                if not (prev.strip().startswith("%%") and TRACE.search(prev)) and not TRACE.search(ln.split("%%", 1)[-1] if "%%" in ln else ""):
                    warns.append(f"{where}: '{body.strip()[:50]}' is new or changed but has no `%% D-n` / `%% US-nnn` trace")
            nodes |= set(re.findall(r"^\s*([A-Za-z][\w]*)\s*[\[\(\{>]", body))
            nodes |= set(re.findall(r"^\s*participant\s+(\w+)", body))
        if len(nodes) > 25:
            warns.append(f"{where}: {len(nodes)} nodes; split it so each diagram shows one idea")
    print(f"{len(found)} diagram(s) checked in {a.file}")
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
