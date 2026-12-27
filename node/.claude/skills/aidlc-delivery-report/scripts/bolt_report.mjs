#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-delivery-report/scripts/bolt_report.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
const { argparse, collections, re, sys } = $.std;
/*Progress report for an AI-DLC tasks.md, optionally setting a task's status.

Usage: bolt_report.mjs tasks.md [--set T-003 done|in-progress|blocked|todo [--note "text"]]
Reads optional Status and Notes columns (status defaults to todo). Est: S=4h, M=8h, L=16h, XL=32h or a number. */

// shared readers
export const HOURS = $.dict({ S: 4, M: 8, L: 16, XL: 32 });
export const STATUSES = ["todo", "in-progress", "done", "blocked"];
export function cells(line) {
  return $.split($.strip($.strip(line), "|"), "|").map((c) => $.strip(c));
}

export function fmt(cs) {
  return (("| " + $.join(" | ", cs)) + " |");
}

export function load(path) {
  let low;
  const lines = $.split($.open(path, { encoding: "utf-8" }).read(), "\n");
  for (const [i, ln] of $.iter($.enumerate(lines))) {
    if ($.startswith($.strip(ln), "|")) {
      low = $.arr(cells(ln)).map((c) => $.lower(c));
      if ($.in_("id", low) && $.in_("depends", low) && $.in_("est", low)) {
        return $.tuple([lines, i]);
      }
    }
  }
  sys.exit("No task table found");
}

export function table(lines, h) {
  let c, r;
  const header = $.arr(cells($.at(lines, h))).map((c) => $.lower(c));
  let [rs, k] = [[], $.plus(h, 2)];
  while ($.lt(k, $.len(lines)) && $.startswith($.strip($.at(lines, k)), "|")) {
    c = cells($.at(lines, k));
    if ($.T(re.match(String.raw`^T-\w+`, $.at(c, 0)))) {
      r = $.dict($.zip(header, c));
      $.put(r, "_line", k);
      $.append(rs, r);
    }
    k = $.iadd(k, 1);
  }
  return $.tuple([header, rs, k]);
}

export function hrs(e) {
  e = $.upper($.strip(e));
  if ($.in_(e, HOURS)) {
    return $.at(HOURS, e);
  }
  const m = re.match(String.raw`^([\d.]+)`, e);
  return ($.T(m) ? $.float(m.group(1)) : 0);
}

export function st(r) {
  const s = S.task_status($.get(r, "status"));
  return ($.in_(s, STATUSES) ? s : "todo");
}

export function set_status(path, tid, status, note) {
  let c;
  if (!$.in_(status, STATUSES)) {
    sys.exit(`status must be one of ${$.str(STATUSES)}`);
  }
  const [lines, h] = $.unpack(load(path), 2);
  const [header, rs, _] = $.unpack(table(lines, h), 3);
  if (!$.in_("status", header)) {
    $.put(lines, h, fmt($.plus(cells($.at(lines, h)), ["Status"])));
    $.put(lines, $.plus(h, 1), fmt($.plus(cells($.at(lines, $.plus(h, 1))), ["---"])));
    for (const r of $.iter(rs)) {
      $.put(lines, $.at(r, "_line"), fmt($.plus(cells($.at(lines, $.at(r, "_line"))), ["todo"])));
    }
    $.append(header, "status");
  }
  if ($.T(note) && !$.in_("notes", header)) {
    $.put(lines, h, fmt($.plus(cells($.at(lines, h)), ["Notes"])));
    $.put(lines, $.plus(h, 1), fmt($.plus(cells($.at(lines, $.plus(h, 1))), ["---"])));
    for (const r of $.iter(rs)) {
      $.put(lines, $.at(r, "_line"), fmt($.plus(cells($.at(lines, $.at(r, "_line"))), [""])));
    }
    $.append(header, "notes");
  }
  let hit = false;
  for (const r of $.iter(rs)) {
    if ($.eq($.at(r, "id"), tid)) {
      c = cells($.at(lines, $.at(r, "_line")));
      while ($.len(c) < $.len(header)) {
        $.append(c, "");
      }
      $.put(c, $.index(header, "status"), status);
      if ($.T(note)) {
        $.put(c, $.index(header, "notes"), note);
      }
      $.put(lines, $.at(r, "_line"), fmt(c));
      hit = true;
    }
  }
  if (!hit) {
    sys.exit(`${$.str(tid)} not found`);
  }
  $.open(path, "w", { encoding: "utf-8" }).write($.join("\n", lines));
  $.print(`${$.str(tid)} -> ${$.str(status)}\n`);
}

export function main() {
  let t, r, u, d, ds;
  const ap = argparse.ArgumentParser();
  ap.add_argument("tasks");
  ap.add_argument("--set", { nargs: 2, metavar: $.tuple(["ID", "STATUS"]) });
  ap.add_argument("--note");
  const a = ap.parse_args();
  if ($.T(a.set)) {
    set_status(a.tasks, $.at(a.set, 0), $.at(a.set, 1), $.bound(a, "note"));
  }
  const [lines, h] = $.unpack(load(a.tasks), 2);
  let [, rs, _] = $.unpack(table(lines, h), 3);
  const by = $.dict($.arr(rs).map((r) => [$.at(r, "id"), r]));
  const total = $.sum($.arr(rs).map((r) => hrs($.at(r, "est"))));
  const done = $.sum($.arr(rs).filter((r) => st(r) === "done").map((r) => hrs($.at(r, "est"))));
  const counts = collections.defaultdict($.int);
  for (r of $.iter(rs)) {
    $.put(counts, st(r), $.iadd($.at(counts, st(r)), 1));
  }
  const pct = ($.T(total) ? $.over($.times(100, done), total) : 0);
  $.print("# Bolt progress\n");
  $.print(`Tasks: ${$.str($.len(rs))} | done ${$.str($.at(counts, "done"))}, in progress ${$.str($.at(counts, "in-progress"))}, blocked ${$.str($.at(counts, "blocked"))}, todo ${$.str($.at(counts, "todo"))}`);
  $.print(`Effort: ${$.fmt(done, "g")}h done of ${$.fmt(total, "g")}h (${$.fmt(pct, ".0f")}%), ${$.fmt($.minus(total, done), "g")}h remaining (~${$.fmt($.over($.minus(total, done), 8), ".1f")} person-days)\n`);
  $.print("## By unit");
  const units = collections.defaultdict(() => [0, 0]);
  for (r of $.iter(rs)) {
    u = $.get(r, "unit", "-");
    $.put($.at(units, u), 1, $.iadd($.at($.at(units, u), 1), hrs($.at(r, "est"))));
    if (st(r) === "done") {
      $.put($.at(units, u), 0, $.iadd($.at($.at(units, u), 0), hrs($.at(r, "est"))));
    }
  }
  for ([u, [d, t]] of $.iter($.sorted($.items(units)))) {
    $.print(`- ${$.str(u)}: ${$.fmt(d, "g")}/${$.fmt(t, "g")}h (${$.fmt(($.T(t) ? $.over($.times(100, d), t) : 0), ".0f")}%)`);
  }
  $.print("\n## Blocked");
  const bl = $.arr(rs).filter((r) => st(r) === "blocked");
  $.print(($.join("\n", bl.map((r) => `- ${$.str($.at(r, "id"))} ${$.str($.get(r, "title"))}: ${$.str($.or($.get(r, "notes", ""), () => "no note"))}`)) || "- None"));
  $.print("\n## In progress");
  const ip = $.arr(rs).filter((r) => st(r) === "in-progress");
  $.print(($.join("\n", ip.map((r) => `- ${$.str($.at(r, "id"))} ${$.str($.get(r, "title"))} (${$.str($.get(r, "est"))})`)) || "- None"));
  $.print("\n## Ready next (dependencies done)");
  const ready = [];
  for (r of $.iter(rs)) {
    if (st(r) === "todo") {
      ds = re.split(String.raw`[,\s]+`, $.get(r, "depends", "")).filter((x) => $.T(x) && x !== "-");
      if (ds.every((d) => $.in_(d, by) && st($.at(by, d)) === "done")) {
        $.append(ready, r);
      }
    }
  }
  $.print(($.join("\n", ready.map((r) => `- ${$.str($.at(r, "id"))} ${$.str($.get(r, "title"))} (${$.str($.get(r, "est"))})`)) || "- None"));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
