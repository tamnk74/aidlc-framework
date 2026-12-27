#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-adr-records/scripts/adr_new.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, datetime, os, re, sys } = $.std;
/*Create a numbered ADR and rebuild the index.

Usage:
  adr_new.mjs <adr_dir> "Title" [--status proposed] [--supersedes N]
  adr_new.mjs <adr_dir> --reindex

The number is the next one free in every worktree and branch, not only in this folder. */

export const TEMPLATE = `# ADR-{num}: {title}

Status: {status}
Date: {date}
Supersedes: {sup}
Related: <requirement IDs, units, other ADRs>

## Context
<What problem forces a decision? Cite the NFRs/stories that drive it.>

## Options considered
1. <Option A> - pro: ... / con: ...
2. <Option B> - pro: ... / con: ...

## Decision
We will <chosen option>, because <main reason>.

## Consequences
- Positive: ...
- Negative / trade-offs accepted: ...
- Follow-ups (tasks, risks to monitor): ...
`;
export function slug(t) {
  return $.slice($.strip(re.sub("[^a-z0-9]+", "-", $.lower(t)), "-"), null, 60);
}

export function entries(d) {
  let m, t, title, status;
  const out = [];
  for (const f of $.iter($.sorted(os.listdir(d)))) {
    m = re.match(String.raw`^(\d{4})-.*\.md$`, f);
    if (!$.T(m)) {
      continue;
    }
    t = $.open(os.path.join(d, f), { encoding: "utf-8" }).read();
    title = re.search(String.raw`^#\s*ADR-\d+:\s*(.*)$`, t, re.M);
    status = re.search(String.raw`^Status:\s*(.*)$`, t, re.M);
    $.append(out, $.tuple([m.group(1), ($.T(title) ? $.strip(title.group(1)) : f), ($.T(status) ? $.strip(status.group(1)) : "?"), f]));
  }
  return out;
}

export function reindex(d) {
  let rows = ["# Architecture decision records", "", "| ADR | Title | Status |", "|---|---|---|"];
  rows = $.iadd(rows, $.arr(entries(d)).map(([n, t, s, f]) => `| [${$.str(n)}](${$.str(f)}) | ${$.str(t)} | ${$.str(s)} |`));
  $.open(os.path.join(d, "README.md"), "w", { encoding: "utf-8" }).write(($.join("\n", rows) + "\n"));
}

export function main() {
  let old, p, txt;
  const ap = argparse.ArgumentParser();
  ap.add_argument("dir");
  ap.add_argument("title", { nargs: "?" });
  ap.add_argument("--status", { default: "proposed" });
  ap.add_argument("--supersedes");
  ap.add_argument("--reindex", { action: "store_true" });
  const a = ap.parse_args();
  os.makedirs(a.dir, { exist_ok: true });
  if ($.T(a.reindex)) {
    reindex(a.dir);
    $.print("index rebuilt");
    return;
  }
  if (!$.T($.method(a, "title"))) {
    sys.exit("title required");
  }
  const cfg = aidlc_config.load(a.dir);
  const num = aidlc_config.next_number(os.path.relpath(os.path.realpath(a.dir), os.path.realpath($.at(cfg, "_repo_root"))), 4, cfg);
  let sup = "-";
  if ($.T(a.supersedes)) {
    old = `${$.fmt($.int(a.supersedes), "04d")}`;
    for (const [n, t, s, f] of $.iter(entries(a.dir))) {
      if (n === old) {
        p = os.path.join(a.dir, f);
        txt = re.sub("^Status:.*$", `Status: Superseded by ADR-${$.str(num)}`, $.open(p, { encoding: "utf-8" }).read(), { flags: re.M });
        $.open(p, "w", { encoding: "utf-8" }).write(txt);
        sup = `ADR-${old}`;
      }
    }
    if (sup === "-") {
      sys.exit(`ADR-${old} not found`);
    }
  }
  const fn = `${$.str(num)}-${$.str(slug($.method(a, "title")))}.md`;
  $.open(os.path.join(a.dir, fn), "w", { encoding: "utf-8" }).write($.format(TEMPLATE, { num: num, title: $.method(a, "title"), status: a.status, date: datetime.date.today().isoformat(), sup: sup }));
  reindex(a.dir);
  $.print(`created ${os.path.join(a.dir, fn)}`);
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
