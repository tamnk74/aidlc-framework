#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-diagrams/scripts/diagram_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, os, re, sys } = $.std;
const __doc__ = `Check that the Mermaid diagrams in a document name only things that exist, or mark them new.

Usage: diagram_check.mjs <file.md> [--root aidlc/specs/NNN-slug] [--repo .] [--routes path/to/routes-file]

For each \`\`\`mermaid block:
FAIL: no known diagram type on the first line; a \`src/...\` path that does not exist in the repo;
      an \`/api/...\` route not found in the routes file and not labelled \`(new)\` (the routes file is
      --routes, or \`[diagrams] routes_file\` in aidlc/config.toml, and \`[diagrams] route_regex\` is the
      regex whose first group captures a route path; with no routes file the route check is skipped);
      a D-n, US-nnn, FR-nnn or NFR-nnn that the feature does not have (when the feature is known).
WARN: a \`(new)\` or \`(changed)\` element with no \`%%\` trace comment just above it; more than 25 nodes.
The feature is --root, or else the NNN-slug folder the file sits in. Exit 1 on any FAIL.
`;

// shared readers
export const TYPES = $.tuple([
  "flowchart", "graph", "sequenceDiagram", "stateDiagram", "stateDiagram-v2", "erDiagram", "classDiagram",
  "C4Context", "C4Container", "C4Component", "C4Dynamic", "journey", "gantt", "mindmap", "timeline", "block-beta",
]);
export const SRC = re.compile(String.raw`(?<![\w/.-])((?:src|test|e2e|scripts)/[\w./-]+\.\w+)`);
export const API = re.compile(String.raw`(?<![\w/])(/api/[\w/:{}.-]*[\w}])`);
export const TRACE = re.compile(String.raw`\b(D-\d+|US-\d+(?:\.\d+)?|N?FR-\d+)\b`);
/** [(line number, [lines])] for each ```mermaid fenced block. */
export function blocks(text) {
  let [out, cur, start] = [[], null, 0];
  for (const [i, ln] of $.iter($.enumerate($.splitlines(text), 1))) {
    if (cur == null && $.T(re.match("^\\s*```\\s*mermaid\\s*$", ln))) {
      [cur, start] = [[], i];
    } else if (cur != null && $.T(re.match("^\\s*```\\s*$", ln))) {
      $.append(out, $.tuple([start, cur]));
      cur = null;
    } else if (cur != null) {
      $.append(cur, ln);
    }
  }
  return out;
}

export const DEFAULT_ROUTE_REGEX = "['\"`](/api/[^'\"`\\s]*)['\"`]";
/** Regexes for every route path found in the routes file; `:name` segments match anything. */
export function route_patterns(path, regex) {
  const text = S.read(path);
  const paths = $.set(re.findall(regex, text));
  return $.arr(paths).map((p) => re.compile((("^" + re.sub(String.raw`:\w+`, "[^/]+", p)) + "/?$")));
}

/** `/api/ctx/{context}/pods` and `/api/ctx/:context/pods` both become a concrete path. */
export function normalise(route) {
  return re.sub(String.raw`\{\w+\}|:\w+|<[^>]+>`, "x", route);
}

export function main() {
  let m, rpath, where, first, nodes, body, prev;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("file");
  ap.add_argument("--root", { help: "feature folder, number (003) or name" });
  ap.add_argument("--repo", { default: null, help: "repository root (default: found from the config)" });
  ap.add_argument("--routes", { default: null, help: "file that declares the API routes (default: [diagrams] routes_file)" });
  const a = ap.parse_args();
  if (!os.path.isfile(a.file)) {
    sys.exit(`${$.str(a.file)} not found: write it with the aidlc-diagrams skill`);
  }
  const cfg = aidlc_config.load();
  const repo = $.or(a.repo, () => $.get(cfg, "_repo_root", "."));
  let F = ($.T(a.root) ? S.resolve_feature(a.root, aidlc_config.specs_root(cfg)) : null);
  if (!$.T(F)) {
    m = re.search(String.raw`(.*?/\d{3}-[\w-]+)/`, os.path.abspath(a.file));
    F = ($.T(m) ? m.group(1) : null);
  }
  let known = $.set();
  if ($.T(F)) {
    known = $.ior(known, $.set(S.requirements(F)));
    for (const [sid, st] of $.iter($.items(S.stories(F)))) {
      known = $.ior(known, $.set([sid, ...$.arr($.at(st, "acs"))]));
    }
    known = $.ior(known, $.set(re.findall(String.raw`(?m)^\|\s*(D-\d+)\s*\|`, S.read(os.path.join(F, "construction", "design-note.md")))));
  }
  const dcfg = $.or($.get(cfg, "diagrams", $.dict()), () => $.dict());
  const routes_file = $.or(a.routes, () => $.get(dcfg, "routes_file", ""));
  let routes = null;
  if ($.T(routes_file)) {
    rpath = ($.T(os.path.isabs(routes_file)) ? routes_file : os.path.join(repo, routes_file));
    if (os.path.isfile(rpath)) {
      routes = route_patterns(rpath, $.get(dcfg, "route_regex", DEFAULT_ROUTE_REGEX));
    } else {
      $.print(`skipped: route check, routes file ${$.str(routes_file)} not found`);
    }
  } else {
    $.print("skipped: route check, no routes file (set [diagrams] routes_file in aidlc/config.toml or pass --routes)");
  }
  const found = blocks(S.read(a.file));
  if (!$.T(found)) {
    sys.exit(`${$.str(a.file)}: no \`\`\`mermaid blocks`);
  }
  const [fails, warns] = [[], []];
  for (const [start, lines] of $.iter(found)) {
    where = `block at line ${$.str(start)}`;
    first = $.first(lines, (l) => ($.strip(l) && !$.startswith($.strip(l), "%%")), (l) => $.strip(l), "");
    if (!$.in_($.at($.split(first, " "), 0), TYPES)) {
      $.append(fails, `${where}: first line '${$.str($.slice(first, null, 40))}' is not a Mermaid diagram type`);
    }
    nodes = $.set();
    for (const [i, ln] of $.iter($.enumerate(lines))) {
      body = $.at($.split(ln, "%%"), 0);
      for (const p of $.iter($.findall(SRC, body))) {
        if (!os.path.exists(os.path.join(repo, p)) && !$.in_("(new)", ln)) {
          $.append(fails, `${where}: ${$.str(p)} does not exist (mark it \`(new)\` if this feature adds it)`);
        }
      }
      for (const r of $.iter($.findall(API, body))) {
        if (routes != null && !$.in_("(new)", ln) && !$.in_("(changed)", ln) && !($.arr(routes).some((rx) => $.T($.match(rx, normalise(r)))))) {
          $.append(fails, `${where}: route ${$.str(r)} is not in the routes file (mark it \`(new)\` if this feature adds it)`);
        }
      }
      if ($.T(F) && $.T(known)) {
        for (const t of $.iter($.findall(TRACE, ln))) {
          if (!$.in_(t, known)) {
            $.append(fails, `${where}: ${$.str(t)} is not in this feature's brief or design note`);
          }
        }
      }
      if ($.T(re.search(String.raw`\((new|changed)\)`, body))) {
        prev = ($.T(i) ? $.at(lines, $.minus(i, 1)) : "");
        if (!($.startswith($.strip(prev), "%%") && $.T($.search(TRACE, prev))) && !$.T($.search(TRACE, ($.in_("%%", ln) ? $.at($.split(ln, "%%", 1), -1) : "")))) {
          $.append(warns, `${where}: '${$.str($.slice($.strip(body), null, 50))}' is new or changed but has no \`%% D-n\` / \`%% US-nnn\` trace`);
        }
      }
      nodes = $.ior(nodes, $.set(re.findall(String.raw`^\s*([A-Za-z][\w]*)\s*[\[\(\{>]`, body)));
      nodes = $.ior(nodes, $.set(re.findall(String.raw`^\s*participant\s+(\w+)`, body)));
    }
    if ($.len(nodes) > 25) {
      $.append(warns, `${where}: ${$.str($.len(nodes))} nodes; split it so each diagram shows one idea`);
    }
  }
  $.print(`${$.str($.len(found))} diagram(s) checked in ${$.str(a.file)}`);
  for (const x of $.iter(fails)) {
    $.print("FAIL:", x);
  }
  for (const x of $.iter(warns)) {
    $.print("WARN:", x);
  }
  $.print("Result:", (fails.length > 0 ? "FAIL" : "PASS"));
  sys.exit((fails.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
