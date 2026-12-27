#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-workflow-status/scripts/aidlc_trace.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "./aidlc_rt.mjs";
import * as S from "./aidlc_specs.mjs";
import * as aidlc_config from "./aidlc_config.mjs";
const { argparse, json, os, re, sys } = $.std;
const __doc__ = `One traceability view of a feature, from requirement to test result, and impact of one ID.

Usage:
  aidlc_trace.mjs --root aidlc/specs/NNN-slug [--tests e2e services ...] [--gaps-only] [--strict]
                 [--format md|json] [--out construction/trace.md]
  aidlc_trace.mjs --root 003 --id US-004.2        # impact: everything that cites this ID

The per-link checkers (tc_check, tasks_check, design_trace, openapi_check) each prove one link.
This script joins them: one row per acceptance criterion and per NFR, with what covers it at every
step, and the share of links that are complete (the guide's target is 100%).

--root takes a folder, a feature number (003) or a folder name. --tests names code folders to search
for AC IDs in test files; an ID counts for the feature its line or the lines above name (\`025/US-001.2\`). --strict exits 1 when a Must item has a gap. Impact mode is what a change
request needs (rule R3): the artifacts to re-check when an ID changes.
`;

export function build(feature, test_dirs = $.tuple([])) {
  let sid, s, s_tasks, s_ops, covering, open_defs, gaps, n_tasks, n_units;
  const [st, req, un] = [S.stories(feature), S.requirements(feature), S.units(feature)];
  const [tcs, res, defs, tasks] = [S.test_cases(feature), S.results(feature), S.defects(feature), S.tasks(feature)];
  const [scr, ops] = [S.screens(feature), S.operations(feature)];
  const na = S.not_applicable(feature);  // owners' "no story" / "no UI" / "no API" notes: n/a, not a gap
  const weak = $.set();
  const code = ($.T(test_dirs) ? S.code_tests(test_dirs, feature, undefined, weak) : $.dict());
  const [has_ui, has_tc, has_tasks, has_res] = [$.bool(scr), $.bool(tcs), $.bool(tasks), $.bool(res)];
  const unit_of = $.dict($.arr($.items(un)).flatMap(([u, d]) => $.arr($.at(d, "stories")).map((s) => [s, u])));
  function tc_cell(covering) {
    let r;
    const out = [];
    for (const t of $.iter(covering)) {
      r = $.get(res, $.at(t, "id"));
      $.append(out, $.dict({ id: $.at(t, "id"), result: ($.T(r) ? $.upper($.at(r, "result")) : null) }));
    }
    return out;
  }
  const rows = [];
  for ([sid, s] of $.iter($.items(st))) {
    s_tasks = $.arr(tasks).filter((t) => $.in_(sid, $.at(t, "stories")));
    s_ops = $.arr(ops).filter((o) => $.in_(sid, $.at(o, "stories"))).map((o) => $.at(o, "id"));
    for (const [ac, text] of $.iter($.items($.at(s, "acs")))) {
      covering = $.arr(tcs).filter((t) => $.in_(ac, $.at(t, "covers")));
      open_defs = $.arr(defs).filter((d) => $.in_(ac, $.at(d, "acs")) && $.in_($.at(d, "status"), S.OPEN_DEFECT)).map((d) => $.at(d, "id"));
      gaps = [];
      if (has_tc && !(covering.length > 0)) {
        $.append(gaps, "no test case");
      }
      if (has_tasks && !(s_tasks.length > 0)) {
        $.append(gaps, "no task");
      }
      if ($.T(test_dirs) && !$.in_(ac, code)) {
        $.append(gaps, "no test in code");
      }
      if (has_res && covering.length > 0 && !covering.some((t) => $.T($.get(res, $.at(t, "id"))))) {
        $.append(gaps, "not run");
      }
      if (covering.some((t) => $.upper($.get($.or($.get(res, $.at(t, "id")), () => $.dict()), "result", "")) === "FAIL")) {
        $.append(gaps, "failing");
      }
      $.append(rows, $.dict({
        id: ac, kind: "AC", priority: $.at(s, "priority"), unit: $.get(unit_of, sid, ""),
        text: text, screens: $.or($.arr($.items(scr)).filter(([k, v]) => $.in_(ac, $.at(v, "acs"))).map(([k, v]) => k), () => ($.in_(sid, $.at(na, "screen")) ? ["n/a"] : [])),
        operations: $.or(s_ops, () => ($.in_(sid, $.at(na, "operation")) ? ["n/a"] : [])), test_cases: tc_cell(covering),
        tasks: s_tasks.map((t) => $.dict({ id: $.at(t, "id"), status: $.at(t, "status") })),
        code_tests: $.sorted($.set($.arr($.get(code, ac, [])).map((ref) => $.at($.rsplit(ref, ":", 1), 0)))), open_defects: open_defs, gaps: gaps,
      }));
    }
  }
  for (const [nid, n] of $.iter($.items(req))) {
    if (!$.startswith(nid, "NFR")) {
      continue;
    }
    covering = $.arr(tcs).filter((t) => $.in_(nid, $.at(t, "covers")));
    n_tasks = $.arr(tasks).filter((t) => $.in_(nid, $.at(t, "nfrs")));
    n_units = $.arr($.items(un)).filter(([u, d]) => $.in_(nid, $.at(d, "nfrs"))).map(([u, d]) => u);
    gaps = [];
    if (has_tc && !(covering.length > 0)) {
      $.append(gaps, "no test case");
    }
    if (has_tasks && !(n_tasks.length > 0)) {
      $.append(gaps, "no task");
    }
    if (covering.some((t) => $.upper($.get($.or($.get(res, $.at(t, "id")), () => $.dict()), "result", "")) === "FAIL")) {
      $.append(gaps, "failing");
    }
    $.append(rows, $.dict({
      id: nid, kind: "NFR", priority: ($.at(n, "priority") !== "?" ? $.at(n, "priority") : "Must"),
      unit: $.join(", ", n_units), text: $.at(n, "text"), screens: [], operations: [],
      test_cases: tc_cell(covering), tasks: n_tasks.map((t) => $.dict({ id: $.at(t, "id"), status: $.at(t, "status") })),
      code_tests: [], open_defects: [], gaps: gaps,
    }));
  }
  // Share of complete links. A link is only counted once its downstream artifact exists.
  const frs = $.arr(req).filter((k) => $.startswith(k, "FR"));
  const acs = rows.filter((r) => $.at(r, "kind") === "AC");
  const nfrs = rows.filter((r) => $.at(r, "kind") === "NFR");
  const traced_fr = $.set($.arr($.values(st)).flatMap((s) => $.list($.at(s, "traces"))));
  const links = [];
  function link(name, items, ok, counted = true) {
    let done;
    if ($.T(counted) && $.T(items)) {
      done = $.sum($.arr(items).filter((i) => $.T(ok(i))).map((i) => 1));
      $.append(links, $.dict({ link: name, done: done, total: $.len(items), pct: $.round($.over($.times(100, done), $.len(items))) }));
    }
  }
  link("FR → story", frs.filter((f) => !$.in_(f, $.at(na, "story")) || $.in_(f, traced_fr)), (f) => $.in_(f, traced_fr), $.bool(st));
  link("story → unit", $.list(st), (s) => $.in_(s, unit_of), $.bool(un));
  link("AC → screen", acs.filter((r) => !$.eq($.at(r, "screens"), ["n/a"])), (r) => $.at(r, "screens"), has_ui);
  link("story → API operation", $.arr(st).filter((s) => !$.in_(s, $.at(na, "operation")) || $.arr(ops).some((o) => $.in_(s, $.at(o, "stories")))), (s) => $.arr(ops).some((o) => $.in_(s, $.at(o, "stories"))), $.bool(ops));
  link("AC → test case", acs, (r) => $.at(r, "test_cases"), has_tc);
  link("NFR → test case", nfrs, (r) => $.at(r, "test_cases"), has_tc);
  link("story → task", $.list(st), (s) => $.arr(tasks).some((t) => $.in_(s, $.at(t, "stories"))), has_tasks);
  link("AC → test in code", acs, (r) => $.at(r, "code_tests"), $.bool(test_dirs));
  link("test case → result", tcs, (t) => $.in_($.at(t, "id"), res), has_res);
  return $.dict({
    feature: os.path.basename(os.path.normpath(feature)), rows: rows, links: links,
    not_applicable: $.dict({
      story: $.sorted($.at(na, "story")), screen: $.sorted($.at(na, "screen")),
      operation: $.sorted($.at(na, "operation")),
    }),
    unnamed_tests: $.sorted(acs.filter((r) => $.in_($.at(r, "id"), weak)).map((r) => $.at(r, "id"))),
    must_gaps: rows.filter((r) => $.T($.at(r, "gaps")) && $.at(r, "priority") === "Must").map((r) => $.at(r, "id")),
  });
}

export function md(data, gaps_only = false, with_code = false) {
  let parts, ids, tc, tk, line;
  let out = [
    `# Traceability: ${$.str($.at(data, "feature"))}`, "",
    "Generated by `aidlc_trace.mjs`. Evidence for the gates, not an approval.", "",
    "## Link completeness", "", "| Link | Complete | Share |", "|---|---|---|",
  ];
  for (const l of $.iter($.at(data, "links"))) {
    $.append(out, `| ${$.str($.at(l, "link"))} | ${$.str($.at(l, "done"))}/${$.str($.at(l, "total"))} | ${$.str($.at(l, "pct"))}% |`);
  }
  if (!$.T($.at(data, "links"))) {
    $.append(out, "| (no stories found) | | |");
  }
  const na = $.or($.get(data, "not_applicable"), () => $.dict());
  if ($.T($.get(na, "story")) || $.T($.get(na, "screen")) || $.T($.get(na, "operation"))) {
    parts = [
      ($.T($.get(na, "story")) ? `no story: ${$.join(", ", $.at(na, "story"))}` : ""),
      ($.T($.get(na, "screen")) ? `no screen: ${$.join(", ", $.at(na, "screen"))}` : ""),
      ($.T($.get(na, "operation")) ? `no API: ${$.join(", ", $.at(na, "operation"))}` : ""),
    ];
    out = $.iadd(out, ["", (("Not applicable, by the owners' notes (left out of the shares above): " + $.join("; ", parts.filter((p) => $.T(p)))) + ".")]);
  }
  if ($.T($.get(data, "unnamed_tests"))) {
    ids = $.at(data, "unnamed_tests");
    out = $.iadd(out, ["", `Weak proof: ${$.str($.len(ids))} criteria are cited only by tests that name no feature, so the test may belong to another one. Write \`${$.str($.slice($.at(data, "feature"), null, 3))}/US-...\` in the test: ${$.join(", ", $.slice(ids, null, 12))}${($.len(ids) > 12 ? " ..." : "")}.`]);
  }
  let head = "| ID | Pri | Unit | Screens | Operations | Test cases (latest result) | Tasks |";
  head += ($.T(with_code) ? " Tests in code |" : "");
  head += " Open defects | Gaps |";
  out = $.iadd(out, ["", "## Matrix", "", head, ("|" + $.times("---|", $.minus($.count(head, "|"), 1)))]);
  for (const r of $.iter($.at(data, "rows"))) {
    if ($.T(gaps_only) && !$.T($.at(r, "gaps"))) {
      continue;
    }
    tc = ($.join(", ", $.arr($.at(r, "test_cases")).map((t) => $.plus($.at(t, "id"), ($.T($.at(t, "result")) ? ` ${$.str($.at(t, "result"))}` : "")))) || "-");
    tk = ($.join(", ", $.arr($.at(r, "tasks")).map((t) => $.plus($.at(t, "id"), ($.at(t, "status") === "done" ? "✓" : "")))) || "-");
    line = `| ${$.str($.at(r, "id"))} | ${$.str($.at(r, "priority"))} | ${$.str($.or($.at(r, "unit"), () => "-"))} | ${($.join(", ", $.at(r, "screens")) || "-")} | ${($.join(", ", $.at(r, "operations")) || "-")} | ${tc} | ${tk} |`;
    if ($.T(with_code)) {
      line += ($.T($.at(r, "code_tests")) ? ` ${$.str($.len($.at(r, "code_tests")))} file(s) |` : " - |");
    }
    line += ` ${($.join(", ", $.at(r, "open_defects")) || "-")} | ${($.join("; ", $.at(r, "gaps")) || "-")} |`;
    $.append(out, line);
  }
  const n = $.len($.at(data, "must_gaps"));
  out = $.iadd(out, [
    "", "✓ after a task means done.", "",
    ((`Result: ${(!n ? "PASS" : "GAPS")} (${$.str(n)} Must item(s) with a gap` + (n ? ((": " + $.join(", ", $.slice($.at(data, "must_gaps"), null, 20))) + (n > 20 ? " ..." : "")) : "")) + ")"),
  ]);
  return $.join("\n", out);
}

/** Everything in the feature that cites an ID. For a story, its criteria count too. */
export function impact(feature, target) {
  let n, t;
  const st = S.stories(feature);
  const wanted = $.bitor($.set([target]), ($.in_(target, st) ? $.set($.at($.at(st, target), "acs")) : $.set()));
  const story = ($.startswith(target, "US-") ? $.at($.split(target, "."), 0) : null);
  const cites = (text) => $.arr(wanted).some((w) => $.T(re.search(`(?<![\\w/])${re.escape(w)}(?![\\d.]*\\d)`, text)));
  const out = $.dict({ id: target, also: $.sorted($.minus(wanted, $.set([target]))), structured: $.dict(), files: [] });
  const s = $.at(out, "structured");
  $.put(s, "test cases", $.arr(S.test_cases(feature)).filter((t) => $.T($.bitand(wanted, $.set($.at(t, "covers"))))).map((t) => $.at(t, "id")));
  $.put(s, "tasks", $.arr(S.tasks(feature)).filter((t) => (($.T(story) ? $.in_(story, $.at(t, "stories")) : false)) || $.in_(target, $.at(t, "nfrs")) || $.T(cites($.plus($.plus($.at(t, "refs"), " "), $.at(t, "title"))))).map((t) => `${$.str($.at(t, "id"))} (${$.str($.at(t, "status"))})`));
  $.put(s, "screens", $.arr($.items(S.screens(feature))).filter(([k, v]) => $.T($.bitand(wanted, $.set($.at(v, "acs"))))).map(([k, v]) => k));
  $.put(s, "API operations", $.arr(S.operations(feature)).filter((o) => $.T(story) && $.in_(story, $.at(o, "stories"))).map((o) => $.at(o, "id")));
  $.put(s, "defects", $.arr(S.defects(feature)).filter((d) => $.T($.bitand(wanted, $.set($.at(d, "acs")))) || $.in_(target, $.at(d, "tcs"))).map((d) => `${$.str($.at(d, "id"))} (${$.str($.at(d, "status"))})`));
  $.put(s, "change requests", $.arr(S.change_requests(feature)).filter((r) => $.T(cites($.join(" ", $.values(r))))).map((r) => $.get(r, "cr", "")));
  $.put(s, "threats", $.arr(S.threats(feature)).filter((r) => $.T(cites($.join(" ", $.values(r))))).map((r) => $.get(r, "id", "")));
  const res = S.results(feature);
  $.put(s, "results on file", $.arr($.at(s, "test cases")).filter((t) => $.in_(t, res)).map((t) => `${$.str(t)} ${$.str($.at($.at(res, t), "result"))}`));
  for (const [base, sub, files] of $.iter(os.walk(feature))) {
    $.refill(sub, $.arr(sub).filter((x) => x !== "evidence"));
    for (const f of $.iter($.sorted(files))) {
      if ($.endswith(f, $.tuple([".md", ".yaml", ".yml", ".proto", ".html", ".csv"]))) {
        n = $.sum($.splitlines(S.read(os.path.join(base, f))).filter((ln) => $.T(cites(ln))).map((ln) => 1));
        if ($.T(n)) {
          $.append($.at(out, "files"), $.dict({ file: os.path.relpath(os.path.join(base, f), feature), lines: n }));
        }
      }
    }
  }
  const adr = aidlc_config.adr_dir(feature);
  const feat_no = $.slice(os.path.basename(os.path.normpath(feature)), null, 3);
  if (os.path.isdir(adr)) {
    for (const f of $.iter($.sorted(os.listdir(adr)))) {
      t = S.read(os.path.join(adr, f));
      if ($.isdigit($.slice(f, null, 4)) && ($.T(re.search(`${$.str(feat_no)}/${re.escape(target)}\\b`, t)) || ($.T(re.search(`(?i)feature\\W+${$.str(feat_no)}|${os.path.basename(os.path.normpath(feature))}`, t)) && $.T(cites(t))))) {
        $.append($.setdefault(s, "ADRs", []), $.plus("ADR-", $.slice(f, null, 4)));
      }
    }
  }
  return out;
}

export function impact_md(d) {
  let out = [(`# Impact of ${$.str($.at(d, "id"))}` + ($.T($.at(d, "also")) ? ` (with ${$.join(", ", $.at(d, "also"))})` : "")), ""];
  for (const [k, v] of $.iter($.items($.at(d, "structured")))) {
    $.append(out, `- **${$.str(k)}:** ${($.T(v) ? $.join(", ", v) : "none")}`);
  }
  out = $.iadd(out, $.plus(["", "| File | Lines that cite it |", "|---|---|"], $.arr($.at(d, "files")).map((f) => `| ${$.str($.at(f, "file"))} | ${$.str($.at(f, "lines"))} |`)));
  out = $.iadd(out, ["", "Re-check each of these when the ID changes (rule R3). Passed results for the listed test cases no longer count until they are run again."]);
  return $.join("\n", out);
}

export function main() {
  let d, path;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { required: true, help: "feature folder, number (003) or name" });
  ap.add_argument("--id", { help: "impact mode: an ID such as US-004.2, US-004, NFR-003, TC-018" });
  ap.add_argument("--tests", { nargs: "*", default: [], help: "code folders to search for AC IDs in test files" });
  ap.add_argument("--gaps-only", { action: "store_true" });
  ap.add_argument("--strict", { action: "store_true", help: "exit 1 when a Must item has a gap" });
  ap.add_argument("--format", { default: "md", choices: ["md", "json"] });
  ap.add_argument("--out", { help: "also write the report to this file (relative to the feature folder)" });
  const a = ap.parse_args();
  S.need_folders(ap, a.tests);
  const feature = S.resolve_feature(a.root, aidlc_config.specs_root());
  if (!$.T(feature)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  if ($.T(a.id)) {
    d = impact(feature, a.id);
    $.print(($.method(a, "format") === "json" ? json.dumps(d, { indent: 2 }) : impact_md(d)));
    return;
  }
  const data = build(feature, a.tests);
  const text = ($.method(a, "format") === "json" ? json.dumps(data, { indent: 2 }) : md(data, a.gaps_only, $.bool(a.tests)));
  $.print(text);
  if ($.T(a.out)) {
    path = ($.T(os.path.isabs(a.out)) ? a.out : os.path.join(feature, a.out));
    S.write(path, $.plus(text, "\n"));
  }
  if ($.T(a.strict) && $.T($.at(data, "must_gaps"))) {
    sys.exit(1);
  }
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
