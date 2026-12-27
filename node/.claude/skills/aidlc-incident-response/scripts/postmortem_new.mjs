#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-incident-response/scripts/postmortem_new.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
const { argparse, datetime, os, re, sys } = $.std;
/*Create blameless postmortems, maintain an index, and turn action items into task rows.

Usage:
  postmortem_new.mjs <dir> "Title" --severity sev1|sev2|sev3 [--date YYYY-MM-DD]
  postmortem_new.mjs <dir> --reindex
  postmortem_new.mjs <dir> --actions <tasks.md> [--pm PM-0001]   # print proposed task rows from action tables
Action table rows look like: | A-1 | action text | owner | due | type | est | */

export const TEMPLATE = `# PM-{num}: {title}

Severity: {sev}
Incident date: {date}
Status: draft
Authors: <names>

## Summary
<2-3 sentences: what happened, impact, how it was resolved>

## Impact
Users affected: <...> | Duration: <start - end, minutes> | Data impact: <none | ...> | SLO/error budget consumed: <...>

## Timeline (UTC)
| Time | Event |
|---|---|
| hh:mm | Change or trigger |
| hh:mm | Detected by <alert/user report> |
| hh:mm | Mitigation started |
| hh:mm | Resolved |

Time to detect: <min> | Time to mitigate: <min>

## Root cause and contributing factors
<The system and process conditions that allowed this. Not individuals.>

Root cause accepted by: <name> on <YYYY-MM-DD>

## AI involvement
<!-- Fill this when an agent wrote, reviewed or ran any part of the change or the response; else write "None.".
     pir_check.mjs requires it when a commit named in this review was written by an agent. -->
- Agent: <e.g. Claude Code attended, aidlc-coder-agent in a worktree>
- Model: <model id and version, e.g. claude-opus-5-5>
- Task source: <the command, ticket and plan, e.g. /aidlc-build 003 T-004, construction/plans/T-004.md>
- Review: <the tier it was reviewed at, by whom, the G3 row>
- What review missed: <which checklist item, test level or gate let it through, and why>
- What a human verified: <what a person checked by hand, from the review record>

## What went well
-

## What went badly
-

## Action items
| ID | Action | Owner | Due | Type | Est |
|---|---|---|---|---|---|
| A-1 | <concrete change that removes the failure class> | <name> | <date> | prevent | M |
| A-2 | <detection or alert improvement> | <name> | <date> | detect | S |

Types: prevent, detect, mitigate, process, and the learn loop's: rule (a learned review rule LR-n), skill,
instruction (the repo instruction file), eval (a fixture that tests the rule), doc (runbook, README),
backlog (an item that re-enters Analyze). Related: <defects, ADRs, runbooks, requirements/NFR changes>
`;
export function entries(d) {
  let m, t, title, sev, st;
  const out = [];
  for (const f of $.iter($.sorted(os.listdir(d)))) {
    m = re.match(String.raw`^(PM-\d{4})-.*\.md$`, f);
    if ($.T(m)) {
      t = $.open(os.path.join(d, f), { encoding: "utf-8" }).read();
      title = re.search(String.raw`^#\s*PM-\d+:\s*(.*)$`, t, re.M);
      sev = re.search(String.raw`^Severity:\s*(\w+)`, t, re.M);
      st = re.search(String.raw`^Status:\s*(\S+)`, t, re.M);
      $.append(out, $.tuple([m.group(1), ($.T(title) ? $.strip(title.group(1)) : f), ($.T(sev) ? sev.group(1) : "?"), ($.T(st) ? st.group(1) : "?"), f]));
    }
  }
  return out;
}

export function reindex(d) {
  let rows = ["# Postmortems", "", "| ID | Title | Severity | Status |", "|---|---|---|---|"];
  rows = $.iadd(rows, $.arr(entries(d)).map(([i, t, s, st, f]) => `| [${$.str(i)}](${$.str(f)}) | ${$.str(t)} | ${$.str(s)} | ${$.str(st)} |`));
  $.open(os.path.join(d, "README.md"), "w", { encoding: "utf-8" }).write(($.join("\n", rows) + "\n"));
}

export function next_task_no(tasks) {
  const nums = re.findall(String.raw`\|\s*T-(\d+)\s*\|`, $.open(tasks, { encoding: "utf-8" }).read()).map((m) => $.int(m));
  return $.tuple([$.plus((nums.length > 0 ? $.max(nums) : 0), 1), $.max($.or(re.findall(String.raw`\|\s*T-(\d+)\s*\|`, $.open(tasks, { encoding: "utf-8" }).read()).map((m) => $.len(m)), () => [3]))]);
}

export function main() {
  let n, width, count, t, c, typ, est;
  const ap = argparse.ArgumentParser();
  ap.add_argument("dir");
  ap.add_argument("title", { nargs: "?" });
  ap.add_argument("--severity");
  ap.add_argument("--date", { default: datetime.date.today().isoformat() });
  ap.add_argument("--reindex", { action: "store_true" });
  ap.add_argument("--actions");
  ap.add_argument("--pm");
  const a = ap.parse_args();
  os.makedirs(a.dir, { exist_ok: true });
  if ($.T(a.reindex)) {
    reindex(a.dir);
    return $.print("index rebuilt");
  }
  if ($.T(a.actions)) {
    [n, width] = $.unpack(next_task_no(a.actions), 2);
    $.print("| ID | Title | Unit | Stories | NFRs | Depends | Est | Type | Refs |");
    $.print("|---|---|---|---|---|---|---|---|---|");
    count = 0;
    for (const [pid, title, sev, st, f] of $.iter(entries(a.dir))) {
      if ($.T(a.pm) && !$.eq(pid, a.pm)) {
        continue;
      }
      t = $.open(os.path.join(a.dir, f), { encoding: "utf-8" }).read();
      for (const ln of $.iter($.split(t, "\n"))) {
        c = $.split($.strip($.strip(ln), "|"), "|").map((x) => $.strip(x));
        if ($.startswith($.strip(ln), "|") && $.T(re.match(String.raw`^A-\d+$`, $.at(c, 0))) && $.len(c) >= 5 && !$.startswith($.at(c, 1), "<")) {
          typ = $.get($.dict({ prevent: "backend", detect: "ops", mitigate: "ops", process: "docs" }), $.lower($.at(c, 4)), "ops");
          est = ($.len(c) > 5 && $.T($.at(c, 5)) ? $.at(c, 5) : "M");
          $.print(`| T-${$.fmt(n, `0${$.str(width)}d`)} | ${$.str($.at(c, 1))} | OPS | - | - | - | ${$.str(est)} | ${$.str(typ)} | ${$.str(pid)} ${$.str($.at(c, 0))} |`);
          n = $.iadd(n, 1);
          count += 1;
        }
      }
    }
    $.print(`\n${$.str(count)} proposed task row(s); review owners, estimates and links before adding them to tasks.md.`);
    return;
  }
  if (!$.T($.method(a, "title")) || !$.in_(a.severity, $.tuple(["sev1", "sev2", "sev3"]))) {
    sys.exit("title and --severity sev1|sev2|sev3 required");
  }
  const nums = $.arr(entries(a.dir)).map((e) => $.int($.at($.split($.at(e, 0), "-"), 1)));
  const num = `${$.fmt((nums.length > 0 ? $.plus($.max(nums), 1) : 1), "04d")}`;
  const slug = $.slice($.strip(re.sub("[^a-z0-9]+", "-", $.lower($.method(a, "title"))), "-"), null, 50);
  const fn = `PM-${num}-${$.str(slug)}.md`;
  $.open(os.path.join(a.dir, fn), "w", { encoding: "utf-8" }).write($.format(TEMPLATE, { num: num, title: $.method(a, "title"), sev: a.severity, date: a.date }));
  reindex(a.dir);
  $.print(`created ${os.path.join(a.dir, fn)} (PM-${num})`);
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
