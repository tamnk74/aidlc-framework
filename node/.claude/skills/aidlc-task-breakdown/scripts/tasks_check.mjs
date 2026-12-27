#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-task-breakdown/scripts/tasks_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as aidlc_specs from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
const { argparse, collections, csv, re, sys } = $.std;
/*Validate and analyze an AI-DLC task breakdown.

Usage: tasks_check.mjs --root NNN [--csv out.csv], or tasks_check.mjs tasks.md [--stories user-stories.md] [--requirements requirements.md] [--csv out.csv]
Exit 1 on errors (duplicate IDs, unknown dependencies, cycles, Must story with no task). */

// shared readers
export const HOURS = $.dict({ S: 4, M: 8, L: 16, XL: 32 });
export function cells(line) {
  return $.split($.strip($.strip(line), "|"), "|").map((c) => $.strip(c));
}

export function split_list(v) {
  return re.split(String.raw`[,\s]+`, v).filter((x) => $.T(x) && x !== "-");
}

export function parse(path) {
  let c, low, row;
  const lines = $.splitlines($.open(path, { encoding: "utf-8" }).read());
  let [header, tasks] = [null, []];
  for (const ln of $.iter(lines)) {
    if (!$.startswith($.strip(ln), "|")) {
      continue;
    }
    c = cells(ln);
    low = $.arr(c).map((x) => $.lower(x));
    if ($.in_("id", low) && $.in_("depends", low) && $.in_("est", low)) {
      header = low;
      continue;
    }
    if ($.T(header) && $.T(re.match(String.raw`^T-\w+`, $.at(c, 0)))) {
      row = $.dict($.zip(header, c));
      $.append(tasks, row);
    }
  }
  return tasks;
}

export function hours(est) {
  const e = $.upper($.strip(est));
  if ($.in_(e, HOURS)) {
    return $.at(HOURS, e);
  }
  const m = re.match(String.raw`^([\d.]+)\s*h?$`, $.strip(est), re.I);
  return ($.T(m) ? $.float(m.group(1)) : null);
}

export function main() {
  let l, r, i, d, h, n, base, pd, end, st, sid, pr, s, nfrs, f, w;
  const ap = argparse.ArgumentParser();
  ap.add_argument("tasks", { nargs: "?" });
  ap.add_argument("--root", { help: "feature folder, number (003) or name; fills in the paths below" });
  ap.add_argument("--stories");
  ap.add_argument("--requirements");
  ap.add_argument("--csv");
  const a = ap.parse_args();
  aidlc_specs.root_defaults(ap, a, $.dict({
    tasks: $.tuple(["construction/tasks.md", true]), stories: $.tuple(["inception/user-stories.md", false]),
    requirements: $.tuple(["inception/requirements.md", false]),
  }));
  const rows = parse(a.tasks);
  const [errors, warns] = [[], []];
  if (!$.T(rows)) {
    sys.exit("No task rows found (rows must start with | T-)");
  }
  const ids = $.dict();
  for (r of $.iter(rows)) {
    i = $.at(r, "id");
    if ($.in_(i, ids)) {
      $.append(errors, `duplicate task ID ${$.str(i)}`);
    }
    $.put(ids, i, r);
  }
  const deps = $.dict($.arr($.items(ids)).map(([i, r]) => [i, split_list($.get(r, "depends", ""))]));
  const hrs = $.dict();
  for ([i, r] of $.iter($.items(ids))) {
    for (d of $.iter($.at(deps, i))) {
      if (!$.in_(d, ids)) {
        $.append(errors, `${$.str(i)} depends on unknown task ${$.str(d)}`);
      }
    }
    h = hours($.get(r, "est", ""));
    if (h == null) {
      $.append(errors, `${$.str(i)} has no valid estimate ('${$.str($.get(r, "est", ""))}')`);
      h = 0;
    } else if ($.gt(h, 16)) {
      $.append(warns, `${$.str(i)} is larger than L (${$.str($.get(r, "est"))}), split it`);
    }
    $.put(hrs, i, h);
    if (!$.T(split_list($.get(r, "stories", ""))) && !$.T(split_list($.get(r, "nfrs", ""))) && !$.in_($.lower($.get(r, "type", "")), $.tuple(["setup", "spike", "ops", "docs", "security"]))) {
      $.append(warns, `${$.str(i)} traces to no story or NFR (enabler? say which tasks it unblocks)`);
    }
  }
  // cycle detection + levels (Kahn)
  const indeg = $.dict($.arr(ids).map((i) => [i, $.sum($.arr($.at(deps, i)).filter((d) => $.in_(d, ids)).map((d) => 1))]));
  const children = collections.defaultdict($.list);
  for (i of $.iter(ids)) {
    for (d of $.iter($.at(deps, i))) {
      if ($.in_(d, ids)) {
        $.append($.at(children, d), i);
      }
    }
  }
  const [level, queue, order] = [$.dict(), $.arr(ids).filter((i) => $.eq($.at(indeg, i), 0)), []];
  for (i of $.iter(queue)) {
    $.put(level, i, 1);
  }
  while (queue.length > 0) {
    n = $.pop(queue, 0);
    $.append(order, n);
    for (const c of $.iter($.at(children, n))) {
      $.put(level, c, $.max($.get(level, c, 1), $.plus($.at(level, n), 1)));
      $.put(indeg, c, $.isub($.at(indeg, c), 1));
      if ($.eq($.at(indeg, c), 0)) {
        $.append(queue, c);
      }
    }
  }
  if ($.len(order) !== $.len(ids)) {
    $.append(errors, ("dependency cycle among: " + $.join(", ", $.sorted($.minus($.set(ids), $.set(order))))));
  }
  // critical path
  const [best, prev] = [$.dict(), $.dict()];
  for (n of $.iter(order)) {
    base = $.max($.arr($.at(deps, n)).filter((d) => $.in_(d, best)).map((d) => $.at(best, d)), { default: 0 });
    pd = $.max($.arr($.at(deps, n)).filter((d) => $.in_(d, best)), { key: (d) => $.at(best, d), default: null });
    $.put(best, n, $.plus(base, $.at(hrs, n)));
    $.put(prev, n, pd);
  }
  const crit = [];
  if ($.T(best) && $.len(order) === $.len(ids)) {
    end = $.max(best, { key: $.method(best, "get") });
    n = end;
    while ($.T(n)) {
      $.append(crit, n);
      n = $.at(prev, n);
    }
    $.reverse(crit);
  }
  // coverage
  const stories_cov = $.set($.arr($.values(ids)).flatMap((r) => $.list(split_list($.get(r, "stories", "")))));
  const nfr_cov = $.set($.arr($.values(ids)).flatMap((r) => $.list(split_list($.get(r, "nfrs", "")))));
  if ($.T(a.stories)) {
    st = $.dict();
    for (const p of $.iter($.slice(re.split(String.raw`(?m)^##\s+(?=US-\d+)`, $.open(a.stories, { encoding: "utf-8" }).read()), 1))) {
      sid = re.match(String.raw`US-\d+`, p).group(0);
      pr = re.search(String.raw`\*\*Priority:\*\*\s*(\w+)`, p);
      $.put(st, sid, ($.T(pr) ? $.lower(pr.group(1)) : "?"));
    }
    for ([s, pr] of $.iter($.items(st))) {
      if (!$.in_(s, stories_cov)) {
        $.append((pr === "must" ? errors : warns), `story ${$.str(s)} (${$.str(pr)}) has no task`);
      }
    }
    for (s of $.iter(stories_cov)) {
      if (!$.in_(s, st)) {
        $.append(warns, `tasks reference unknown story ${$.str(s)}`);
      }
    }
  }
  if ($.T(a.requirements)) {
    nfrs = $.set(re.findall(String.raw`NFR-\d+`, $.open(a.requirements, { encoding: "utf-8" }).read()));
    for (n of $.iter($.sorted($.minus(nfrs, nfr_cov)))) {
      $.append(warns, `${$.str(n)} has no task (verification/implementation missing?)`);
    }
  }
  const total = $.sum($.values(hrs));
  let out = [
    "# Task breakdown check", "",
    `Tasks: ${$.str($.len(ids))} | Total effort: ${$.fmt(total, "g")}h (~${$.fmt($.over(total, 8), ".1f")} person-days) | Critical path: ${$.fmt($.sum(crit.map((i) => $.at(hrs, i))), "g")}h`,
    "", "## Bolt waves (tasks that can run in parallel at each level)", "",
  ];
  const waves = collections.defaultdict($.list);
  for ([i, l] of $.iter($.items(level))) {
    $.append($.at(waves, l), i);
  }
  for (const l of $.iter($.sorted(waves))) {
    $.append(out, (`- Wave ${$.str(l)}: ` + $.join(", ", $.arr($.at(waves, l)).map((i) => `${$.str(i)} (${$.str($.get($.at(ids, i), "est"))})`))));
  }
  out = $.iadd(out, ["", "## Critical path", "", (crit.length > 0 ? $.join(" -> ", crit) : "n/a"), "", "## Effort by unit", ""]);
  const byu = collections.defaultdict($.float);
  for ([i, r] of $.iter($.items(ids))) {
    $.put(byu, $.get(r, "unit", "-"), $.iadd($.at(byu, $.get(r, "unit", "-")), $.at(hrs, i)));
  }
  out = $.iadd(out, $.sorted($.items(byu)).map(([u, h]) => `- ${$.str(u)}: ${$.fmt(h, "g")}h`));
  out = $.iadd(out, $.plus(["", "## Errors", ""], $.or(errors.map((e) => `- ${$.str(e)}`), () => ["- None"])));
  out = $.iadd(out, $.plus(["", "## Warnings", ""], $.or(warns.map((w) => `- ${$.str(w)}`), () => ["- None"])));
  $.print($.join("\n", out));
  if ($.T(a.csv)) {
    const $$1 = $.open(a.csv, "w", { newline: "", encoding: "utf-8" });
    f = $.enter($$1);
    try {
      w = csv.writer(f);
      w.writerow(["ID", "Title", "Unit", "Stories", "NFRs", "Depends", "Estimate", "Hours", "Type", "Wave", "Refs"]);
      for ([i, r] of $.iter($.items(ids))) {
        w.writerow([
          i, $.get(r, "title", ""), $.get(r, "unit", ""), $.get(r, "stories", ""), $.get(r, "nfrs", ""), $.get(r, "depends", ""),
          $.get(r, "est", ""), $.at(hrs, i), $.get(r, "type", ""), $.get(level, i, ""), $.get(r, "refs", ""),
        ]);
      }
    } finally {
      $.exit($$1);
    }
    $.print(`\nCSV written to ${$.str(a.csv)}`);
  }
  sys.exit((errors.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
