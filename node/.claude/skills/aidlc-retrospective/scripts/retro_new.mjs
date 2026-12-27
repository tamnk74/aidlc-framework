#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-retrospective/scripts/retro_new.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
import * as aidlc_metrics from "../../aidlc-workflow-status/scripts/aidlc_metrics.mjs";
const { argparse, datetime, glob, os, re, sys } = $.std;
const __file__ = $.file(import.meta.url);
const __doc__ = `Start a cycle retrospective with the facts already filled in, and check its actions later.

Usage:
  retro_new.mjs --root aidlc/specs/NNN-slug [--scope "UOW-1 release"] [--force]   # writes operations/retro.md
  retro_new.mjs --root aidlc/specs/NNN-slug --check                               # are the actions owned and routed?

The facts come from the feature's own files: lifecycle metrics, gates approved with conditions or
rejected, change requests, defects, postmortems, open questions. The script writes no opinion:
"what went well" and the actions are for the team to fill in.
--check fails on an action with no owner, or one marked done that names no task, ADR, CR or commit.
`;

// shared readers and metrics
export const KINDS = $.tuple(["framework", "project", "spec", "tooling", "team"]);
export const STATES = $.tuple(["proposed", "agreed", "done", "dropped"]);
export function facts(F, cfg) {
  const m = aidlc_metrics.measure(F, $.at($.at(cfg, "specs"), "gate_log"));
  const rows = S.gate_rows(F, $.at($.at(cfg, "specs"), "gate_log"));
  const [g, t, d, r] = [$.at(m, "gates"), $.at(m, "tests"), $.at(m, "defects"), $.at(m, "requirements")];
  const show = (v, unit = "") => (v == null ? "n/a" : `${$.str(v)}${$.str(unit)}`);
  const out = [
    "| Measure | Value |", "|---|---|",
    `| Furthest gate approved | ${$.str($.at(g, "furthest"))} |`,
    `| Days G1 → G2 / G2 → G4 / G1 → G5 | ${$.str(show($.at(g, "days_g1_to_g2")))} / ${$.str(show($.at(g, "days_g2_to_g4")))} / ${$.str(show($.at(g, "days_g1_to_g5")))} |`,
    `| Gates approved with conditions / rejected | ${$.str($.at(g, "with_conditions"))} / ${$.str($.at(g, "rejected"))} |`,
    `| Stories / criteria | ${$.str($.at(r, "stories"))} / ${$.str($.at(r, "criteria"))} |`,
    `| Change requests after freeze | ${$.str($.at(r, "change_requests"))} |`,
    `| Open questions left | ${$.str($.at(r, "open_questions"))} |`,
    `| Traceability links complete | ${$.str(show($.at($.at(m, "traceability"), "complete_pct"), "%"))} |`,
    `| Test cases / run / pass rate | ${$.str($.at(t, "cases"))} / ${$.str($.at(t, "run"))} / ${$.str(show($.at(t, "pass_rate_pct"), "%"))} |`,
    `| Skipped or blocked cases | ${$.str($.at(t, "skipped_or_blocked"))} |`,
    `| Defects total / still open | ${$.str($.at(d, "total"))} / ${$.str($.at(d, "open"))} |`,
    `| Tasks done | ${$.str($.at($.at(m, "build"), "done"))} / ${$.str($.at($.at(m, "build"), "tasks"))} |`,
    `| Code reviews recorded (G3) | ${$.str($.at($.at(m, "build"), "code_reviews_g3"))} |`,
  ];
  const hard = $.arr(rows).filter((x) => $.in_($.at(x, "decision"), $.tuple(["approved-with-conditions", "rejected"])));
  const gates = ($.join("\n", hard.map((x) => `- ${$.str($.at(x, "gate"))} ${$.str($.get(x, "date", ""))}, ${$.str($.at(x, "decision"))}: ${$.str($.slice($.get(x, "notes", ""), null, 300))}`)) || "- None");
  const crs = ($.join("\n", $.arr(S.change_requests(F)).map((c) => `- ${$.str($.get(c, "cr"))} (${$.str($.get(c, "status"))}): ${$.str($.slice($.get(c, "change", ""), null, 200))}`)) || "- None");
  const defs = ($.join("\n", $.arr(S.defects(F)).map((x) => `- ${$.str($.at(x, "id"))} ${$.str($.at(x, "severity"))}, ${$.str($.at(x, "status"))}: ${$.str($.slice($.at(x, "title"), null, 120))} (found by ${($.join(", ", $.at(x, "tcs")) || "no test case")})`)) || "- None");
  const pms = ($.join("\n", $.sorted(glob.glob(os.path.join(F, "operations", "postmortems", "PM-*.md"))).map((p) => `- ${$.str($.slice(os.path.basename(p), null, -3))}`)) || "- None");
  const oq = ($.join("\n", $.arr(S.open_questions(F)).map((q) => `- ${$.str($.slice($.join(" | ", $.arr($.values(q)).filter((v) => $.T(v))), null, 200))}`)) || "- None");
  return $.tuple([$.join("\n", out), gates, crs, defs, pms, oq]);
}

export function check(path) {
  let rid, st;
  const text = S.read(path);
  const rows = S.table_rows(text, String.raw`^RA-\d+$`);
  const [fails, warns] = [[], []];
  const blank = (v) => (!$.T(v) || $.in_($.strip(v), $.tuple(["-", "?", "TBD"])) || $.startswith($.strip(v), "<"));
  for (const r of $.iter(rows)) {
    [rid, st] = [$.get(r, "id", ""), $.lower($.get(r, "status", ""))];
    if (!$.in_(st, STATES)) {
      $.append(fails, `${$.str(rid)}: status '${$.str($.get(r, "status", ""))}' is not one of ${$.join(", ", STATES)}`);
    }
    if (!$.in_($.lower($.get(r, "kind", "")), KINDS)) {
      $.append(warns, `${$.str(rid)}: kind '${$.str($.get(r, "kind", ""))}' is not one of ${$.join(", ", KINDS)}`);
    }
    if ($.in_(st, $.tuple(["agreed", "done"])) && $.T(blank($.get(r, "owner", "")))) {
      $.append(fails, `${$.str(rid)}: ${st}, but has no owner`);
    }
    if (st === "done" && !$.T(re.search(String.raw`T-\d+|ADR-\d+|CR-\d+|FB-\d+|\b[0-9a-f]{7,40}\b|#\d+`, $.get(r, "lands in", "")))) {
      $.append(fails, `${$.str(rid)}: done, but 'Lands in' names no task, ADR, CR, feedback item, commit or PR`);
    }
    if (st === "proposed") {
      $.append(warns, `${$.str(rid)}: still proposed; the team agrees or drops it`);
    }
  }
  if (!$.T(rows)) {
    $.append(warns, "no action rows (| RA-1 | ...). A retrospective with no action changes nothing");
  }
  $.print(`# Retrospective check (${os.path.relpath(path)})\n\n${$.str($.len(rows))} action(s); document status: ${$.str(S.doc_state(path))}`);
  for (const [title, items] of $.iter($.tuple([$.tuple(["Failures", fails]), $.tuple(["Warnings", warns])]))) {
    $.print((`\n## ${$.str(title)}\n\n` + ($.join("\n", $.arr(items).map((x) => `- ${$.str(x)}`)) || "- None")));
  }
  $.print(`\nResult: ${(fails.length > 0 ? "FAIL" : "PASS")}`);
  sys.exit((fails.length > 0 ? 1 : 0));
}

export function main() {
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { required: true, help: "feature folder, number (003) or name" });
  ap.add_argument("--scope", { default: "", help: "what the retrospective covers, e.g. 'UOW-1 release'" });
  ap.add_argument("--check", { action: "store_true" });
  ap.add_argument("--force", { action: "store_true", help: "overwrite an existing retro.md" });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg));
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  const path = os.path.join(F, "operations", "retro.md");
  if ($.T(a.check)) {
    if (!os.path.isfile(path)) {
      sys.exit(`${path} not found: start it with retro_new.mjs --root ${$.str(a.root)}`);
    }
    return check(path);
  }
  if (os.path.isfile(path) && !$.T(a.force)) {
    sys.exit(`${path} exists; edit it, or pass --force to start again`);
  }
  let tpl = S.read(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references", "retro-template.md"));
  const [table, gates, crs, defs, pms, oq] = $.unpack(facts(F, cfg), 6);
  const name = os.path.basename(os.path.normpath(F));
  for (const [key, val] of $.iter($.tuple([
    $.tuple(["{feature}", name]), $.tuple(["{scope}", $.or(a.scope, () => "the whole cycle")]), $.tuple(["{date}", datetime.date.today().isoformat()]),
    $.tuple(["{facts}", table]), $.tuple(["{gates}", gates]), $.tuple(["{change_requests}", crs]), $.tuple(["{defects}", defs]),
    $.tuple(["{postmortems}", pms]), $.tuple(["{open_questions}", oq]),
  ]))) {
    tpl = $.replace(tpl, key, val);
  }
  os.makedirs(os.path.dirname(path), { exist_ok: true });
  S.write(path, tpl);
  $.print(`wrote ${os.path.relpath(path)} with the facts filled in. The team writes sections 3 to 5.`);
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
