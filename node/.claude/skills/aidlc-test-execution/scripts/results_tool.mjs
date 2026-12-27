#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-test-execution/scripts/results_tool.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
const { argparse, csv, datetime, glob, os, re, sys } = $.std;
/*Record AI-DLC test results, log defects, and summarize a test run.

Usage:
  results_tool.mjs record aidlc/specs/NNN-slug/qa/results.csv --run R-2026-12-12 --build <sha|tag> --env local       TC-001=PASS TC-002=FAIL:DEF-0003 TC-004=BLOCKED "TC-005=SKIPPED:not in this build"
  results_tool.mjs defect aidlc/specs/NNN-slug/qa/defects "Order total ignores discount" --severity Major       --tc TC-002 --ac US-003.2 --build <sha> [--priority High]
  results_tool.mjs summary aidlc/specs/NNN-slug/qa/results.csv --cases aidlc/specs/NNN-slug/qa/test-cases.md --defects aidlc/specs/NNN-slug/qa/defects

Results: PASS, FAIL, BLOCKED, SKIPPED, ACCEPTED. After the colon: a DEF id for FAIL, otherwise a note.
Severity: Critical, Major, Minor, Trivial. Defect statuses: open, in-progress, fixed, reopened, closed, accepted.
The latest row per TC wins in the summary. */

export const RESULTS = $.tuple(["PASS", "FAIL", "BLOCKED", "SKIPPED", "ACCEPTED"]);
export const SEVERITIES = $.tuple(["Critical", "Major", "Minor", "Trivial"]);
export const OPEN = $.tuple(["open", "in-progress", "fixed", "reopened"]);
export const FIELDS = ["run", "date", "tc", "result", "build", "env", "defect", "note"];
export function test_cases(path) {
  let s, c;
  let [header, rows] = [null, $.dict()];
  if (!$.T(path) || !os.path.exists(path)) {
    return rows;
  }
  for (const ln of $.iter($.open(path, { encoding: "utf-8" }))) {
    s = $.strip(ln);
    if (!$.startswith(s, "|")) {
      continue;
    }
    c = $.split($.strip(s, "|"), "|").map((x) => $.strip(x));
    if ($.T(re.match(String.raw`^TC-\d+`, $.at(c, 0)))) {
      if ($.T(header)) {
        $.put(rows, $.at(c, 0), $.dict($.zip(header, c)));
      }
    } else if (!$.le($.set($.at(c, 0)), $.set("-: "))) {
      header = c.map((x) => $.lower(x));
    }
  }
  return rows;
}

export function latest(path) {
  const out = $.dict();
  if (os.path.exists(path)) {
    for (const r of $.iter(csv.DictReader($.open(path, { encoding: "utf-8" })))) {
      $.put(out, $.at(r, "tc"), r);
    }
  }
  return out;
}

export function defects(folder) {
  let t, g;
  const out = [];
  for (const f of $.iter($.sorted(glob.glob(os.path.join(folder, "DEF-*.md"))))) {
    t = $.open(f, { encoding: "utf-8" }).read();
    g = (k) => $.strip($.at($.or(re.search(`(?mi)^${$.str(k)}:\\s*(.+)$`, t), () => [null, ""]), 1));
    $.append(out, $.dict({
      id: $.slice(os.path.basename(f), null, 8), title: $.at($.or(re.search(String.raw`^#\s*(.+)`, t, re.M), () => [null, ""]), 1),
      severity: g("Severity"), status: $.lower(g("Status")), tc: g("Test case"),
    }));
  }
  return out;
}

export function cmd_record(a) {
  let m, res, extra, is_def, f, w;
  const new_ = !os.path.exists(a.file);
  os.makedirs((os.path.dirname(a.file) || "."), { exist_ok: true });
  const today = datetime.date.today().isoformat();
  const rows = [];
  for (const item of $.iter($.method(a, "items"))) {
    m = re.match(String.raw`^(TC-\d+)=(\w+)(?::(.*))?$`, item);
    if (!$.T(m) || !$.in_($.upper(m.group(2)), RESULTS)) {
      sys.exit(`Bad item '${$.str(item)}'. Use TC-001=PASS or TC-002=FAIL:DEF-0003`);
    }
    [res, extra] = [$.upper(m.group(2)), $.strip($.or(m.group(3), () => ""))];
    is_def = $.bool(re.match(String.raw`^DEF-\d+$`, extra));
    if (res === "FAIL" && !is_def) {
      $.print(`warning: ${$.str(m.group(1))} FAIL without a DEF id; log the defect and record it`, { file: sys.stderr });
    }
    $.append(rows, $.dict({
      run: $.bound(a, "run"), date: today, tc: m.group(1), result: res, build: a.build, env: a.env,
      defect: (is_def ? extra : ""), note: (is_def ? "" : extra),
    }));
  }
  const $$1 = $.open(a.file, "a", { newline: "", encoding: "utf-8" });
  f = $.enter($$1);
  try {
    w = csv.DictWriter(f, { fieldnames: FIELDS });
    if (new_) {
      w.writeheader();
    }
    w.writerows(rows);
  } finally {
    $.exit($$1);
  }
  $.print(`Recorded ${$.str($.len(rows))} results in ${$.str(a.file)} (run ${$.str($.bound(a, "run"))}, build ${$.str(a.build)})`);
}

export function cmd_defect(a) {
  if (!$.in_(a.severity, SEVERITIES)) {
    sys.exit(`--severity must be one of ${$.join(", ", SEVERITIES)}`);
  }
  os.makedirs(a.folder, { exist_ok: true });
  const nums = glob.glob(os.path.join(a.folder, "DEF-[0-9][0-9][0-9][0-9]-*.md")).map((f) => $.int($.slice(os.path.basename(f), 4, 8)));
  const n = $.plus($.max(nums, { default: 0 }), 1);
  const slug = $.slice($.strip(re.sub("[^a-z0-9]+", "-", $.lower($.method(a, "title"))), "-"), null, 50);
  const path = os.path.join(a.folder, `DEF-${$.fmt(n, "04d")}-${$.str(slug)}.md`);
  $.open(path, "w", { encoding: "utf-8" }).write(`# DEF-${$.fmt(n, "04d")}: ${$.str($.method(a, "title"))}
Status: open
Severity: ${$.str(a.severity)}
Priority: ${$.str($.or(a.priority, () => "set by Product Owner"))}
Test case: ${$.str($.or(a.tc, () => "-"))}
Acceptance criterion: ${$.str($.or(a.ac, () => "-"))}
Defect class: ${$.str($.or(a.defect_class, () => "-"))}
Escaped: ${($.T(a.escaped) ? "yes" : "no")}
Found in build: ${$.str($.or(a.build, () => "-"))} | Environment: ${$.str($.or(a.env, () => "-"))} | Date: ${$.str(datetime.date.today())}
Reported by: QA

## Steps to reproduce
1.

## Expected (from the acceptance criterion or test case)

## Actual

## Evidence
<screenshot, response body, log line, trace id>

## History
| Date | Status | By | Note |
|---|---|---|---|
| ${$.str(datetime.date.today())} | open | QA | logged |
`);
  $.print(`DEF-${$.fmt(n, "04d")} ${path}`);
}

export function cmd_summary(a) {
  let r, k, v, D, op, n, retest;
  const L = latest(a.file);
  const cases = test_cases(a.cases);
  const counts = $.dict($.arr(RESULTS).map((r) => [r, 0]));
  for (r of $.iter($.values(L))) {
    $.put(counts, $.at(r, "result"), $.plus($.get(counts, $.at(r, "result"), 0), 1));
  }
  const must = $.set($.arr($.items(cases)).filter(([k, v]) => $.startswith($.lower($.get(v, "priority", "")), "must")).map(([k, v]) => k));
  const not_run = $.sorted($.minus($.set(cases), $.set(L)));
  const passed = (ids) => $.sum($.arr(ids).filter((i) => $.in_($.get($.get(L, i, $.dict()), "result"), $.tuple(["PASS", "ACCEPTED"]))).map((i) => 1));
  $.print(`# Test run summary (${$.str(a.file)})\n`);
  $.print("| Result | Cases |\n|---|---|");
  for ([k, v] of $.iter($.items(counts))) {
    $.print(`| ${$.str(k)} | ${$.str(v)} |`);
  }
  $.print(`| NOT RUN | ${$.str($.len(not_run))} |`);
  if ($.T(cases)) {
    $.print(`\nPass rate, all cases: ${$.str(passed(cases))}/${$.str($.len(cases))} (${$.str($.round($.over($.times(100, passed(cases)), $.len(cases))))}%)`);
    if ($.T(must)) {
      $.print(`Pass rate, Must cases: ${$.str(passed(must))}/${$.str($.len(must))} (${$.str($.round($.over($.times(100, passed(must)), $.len(must))))}%)`);
    }
  }
  if (not_run.length > 0) {
    $.print((("Not run: " + $.join(", ", $.slice(not_run, null, 30))) + ($.len(not_run) > 30 ? " ..." : "")));
  }
  const failing = $.sorted($.arr($.items(L)).filter(([k, r]) => $.in_($.at(r, "result"), $.tuple(["FAIL", "BLOCKED"]))).map(([k, r]) => k));
  if (failing.length > 0) {
    $.print(("Failing or blocked: " + $.join(", ", failing.map((k) => `${$.str(k)} (${$.str($.at($.at(L, k), "result"))}${($.T($.at($.at(L, k), "defect")) ? $.plus(", ", $.at($.at(L, k), "defect")) : "")})`))));
  }
  if ($.T(a.defects)) {
    D = defects(a.defects);
    op = $.arr(D).filter((d) => $.in_($.at(d, "status"), OPEN));
    $.print(`\nDefects: ${$.str($.len(D))} total, ${$.str($.len(op))} open`);
    for (const sev of $.iter(SEVERITIES)) {
      n = $.sum(op.filter((d) => $.lower($.at(d, "severity")) === $.lower(sev)).map((d) => 1));
      if ($.T(n)) {
        $.print(`- ${$.str(sev)}: ${$.str(n)} open (${$.join(", ", op.filter((d) => $.lower($.at(d, "severity")) === $.lower(sev)).map((d) => $.at(d, "id")))})`);
      }
    }
    retest = $.arr(D).filter((d) => $.at(d, "status") === "fixed").map((d) => $.at(d, "id"));
    if (retest.length > 0) {
      $.print(`Fixed, waiting for QA retest: ${$.join(", ", retest)}`);
    }
  }
}

export function main() {
  const ap = argparse.ArgumentParser();
  const sp = ap.add_subparsers({ dest: "cmd", required: true });
  const r = sp.add_parser("record");
  r.add_argument("file");
  r.add_argument("--run", { required: true });
  r.add_argument("--build", { required: true });
  r.add_argument("--env", { default: "local" });
  r.add_argument("items", { nargs: "+" });
  const d = sp.add_parser("defect");
  d.add_argument("folder");
  d.add_argument("title");
  d.add_argument("--severity", { required: true });
  d.add_argument("--priority");
  d.add_argument("--tc");
  d.add_argument("--ac");
  d.add_argument("--build");
  d.add_argument("--env");
  d.add_argument("--class", { dest: "defect_class", help: "defect class, e.g. logging, scope (the learn loop counts recurrence by it)" });
  d.add_argument("--escaped", { action: "store_true", help: "found after release (on the main branch or in production)" });
  const s = sp.add_parser("summary");
  s.add_argument("file");
  s.add_argument("--cases");
  s.add_argument("--defects");
  const a = ap.parse_args();
  ($.at($.dict({ record: cmd_record, defect: cmd_defect, summary: cmd_summary }), a.cmd))(a);
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
