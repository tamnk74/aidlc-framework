#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-change-request/scripts/cr_tool.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
import * as aidlc_trace from "../../aidlc-workflow-status/scripts/aidlc_trace.mjs";
const { argparse, datetime, os, re, sys } = $.std;
const __doc__ = `Change requests after Spec Freeze (rule R3): log one, see its impact, track it to verified.

Usage:
  cr_tool.mjs impact --root aidlc/specs/NNN-slug --ids US-004.2 NFR-003      # before writing the CR
  cr_tool.mjs new    --root aidlc/specs/NNN-slug "What changes" --driver "Why" --ids US-004.2 [--contract]
  cr_tool.mjs status --root aidlc/specs/NNN-slug CR-002 approved --by "Lan (PO)" [--note "text"]
  cr_tool.mjs list   --root aidlc/specs/NNN-slug
  cr_tool.mjs check  --root aidlc/specs/NNN-slug          # exit 1 on a broken row or work left undone

The log is inception/change-requests.md, one row per CR:
  | CR | Date | Change | Driver | Affects | Status | Approved by | Notes |
Status moves proposed -> approved | rejected -> built -> verified. \`approved\` and \`rejected\` need
--by with the person's name: the tool records a decision, it never makes one (R4).
\`check\` lists, for each approved or built CR, the test cases whose last result is older than the CR:
those results no longer prove the changed spec.
`;

// shared readers and the impact view
export const STATUSES = $.tuple(["proposed", "approved", "rejected", "built", "verified"]);
export const HEADER = `# Change requests
Changes to acceptance criteria, contracts or screens after Gate G2 (framework rule R3). The Product
Owner approves each one, plus the Architect when a contract changes.

| CR | Date | Change | Driver | Affects | Status | Approved by | Notes |
|---|---|---|---|---|---|---|---|
`;
export const ANY_ID = $.join("|", $.arr($.tuple(["ac", "us", "nfr", "fr", "tc", "scr", "tm"])).map((k) => $.at(S.ID, k)));
export function log_path(F) {
  return os.path.join(F, "inception", "change-requests.md");
}

/** First known status word in the cell: `approved, built` counts as built (the furthest one). */
export function state(row) {
  const words = re.findall("[a-z]+", $.lower($.get(row, "status", ""))).filter((w) => $.in_(w, STATUSES));
  return (words.length > 0 ? $.max(words, { key: $.method(STATUSES, "index") }) : "");
}

export function cited(row) {
  const text = $.plus($.plus($.get(row, "affects", ""), " "), $.get(row, "change", ""));
  let out = [];
  for (const kind of $.iter($.tuple(["ac", "us", "nfr", "fr", "scr", "tm"]))) {
    out = $.iadd(out, $.arr(S.ids(kind, text)).filter((i) => !$.in_(i, out)));
  }
  return out;
}

export function affected_cases(F, id_list) {
  const out = [];
  for (const i of $.iter(id_list)) {
    for (const tc of $.iter($.at($.at(aidlc_trace.impact(F, i), "structured"), "test cases"))) {
      if (!$.in_(tc, out)) {
        $.append(out, tc);
      }
    }
  }
  return out;
}

export function cmd_impact(F, a) {
  let i;
  for (i of $.iter(a.ids)) {
    $.print($.plus(aidlc_trace.impact_md(aidlc_trace.impact(F, i)), "\n"));
  }
  $.print("## Checks to run again after the change\n");
  const kinds = $.set($.arr(a.ids).map((i) => re.match("[A-Z]+", i).group(0)));
  $.print("- `tc_check.mjs` (test cases still cover every criterion)\n- `tasks_check.mjs` (a task builds the change)");
  if (os.path.isdir(os.path.join(F, "design")) && $.T($.bitand(kinds, $.set(["US", "SCR"])))) {
    $.print("- `design_trace.mjs` (screens still show every criterion)");
  }
  if ($.T(a.contract)) {
    $.print("- `openapi_check.mjs` per changed contract; the Architect co-approves (R3)");
  }
  if (os.path.isfile(os.path.join(F, "construction", "threat-model.md"))) {
    $.print("- `threat_check.mjs` (a changed flow can open a threat)");
  }
  $.print("- `aidlc_trace.mjs --strict`, then `aidlc_status.mjs` for anything it marks stale");
}

export function cmd_new(F, a) {
  const path = log_path(F);
  if (!os.path.isfile(path)) {
    os.makedirs(os.path.dirname(path), { exist_ok: true });
    S.write(path, HEADER);
  }
  const rows = S.change_requests(F);
  const num = $.plus($.max($.arr(rows).map((r) => $.int($.at($.split($.at(r, "cr"), "-"), 1))), { default: 0 }), 1);
  const cases = affected_cases(F, a.ids);
  const tasks = $.sorted($.set($.arr(a.ids).flatMap((i) => $.arr($.at($.at(aidlc_trace.impact(F, i), "structured"), "tasks")).map((t) => $.at($.split(t), 0)))));
  const affects = ($.join("; ", $.arr($.tuple([
    $.join(", ", a.ids), ($.T(cases) ? `test cases ${$.join(", ", cases)}` : ""), (tasks.length > 0 ? `tasks ${$.join(", ", tasks)}` : ""),
    ($.T(a.contract) ? "contract (Architect co-approves)" : ""),
  ])).filter((x) => $.T(x))) || "-");
  const clean = (s) => $.strip($.replace($.replace(s, "|", "/"), "\n", " "));
  const row = `| CR-${$.fmt(num, "03d")} | ${$.str(datetime.date.today().isoformat())} | ${$.str(clean(a.change))} | ${$.str(clean(a.driver))} | ${affects} | proposed | - | |\n`;
  const text = S.read(path);
  S.write(path, ($.plus(text, ($.endswith(text, "\n") ? "" : "\n")) + row));
  const who = ($.T(a.contract) ? "the Product Owner and the Architect" : "the Product Owner");
  $.print(`added CR-${$.fmt(num, "03d")} as proposed to ${os.path.relpath(path)}\nWaiting for ${who}. Nothing changes in the spec until then.`);
}

export function cmd_status(F, a) {
  let ln, c;
  if ($.in_(a.status, $.tuple(["approved", "rejected"])) && !$.T(a.by)) {
    sys.exit(`${$.str(a.status)} needs --by "<name (role)>": a person decides a change request (R4)`);
  }
  let [path, done, out] = [log_path(F), false, []];
  for (ln of $.iter($.splitlines(S.read(path)))) {
    c = ($.startswith($.strip(ln), "|") ? S.cells(ln) : []);
    if ($.T(c) && $.eq($.at(c, 0), a.cr) && $.len(c) >= 8) {
      if ($.in_(a.status, $.tuple(["built", "verified"])) && !$.in_(state($.dict({ status: $.at(c, 5) })), $.tuple(["approved", "built"]))) {
        sys.exit(`${$.str(a.cr)} is '${$.str($.at(c, 5))}': it must be approved before it is ${$.str(a.status)}`);
      }
      $.put(c, 5, a.status);
      if ($.T(a.by)) {
        $.put(c, 6, `${$.str(a.by)}, ${$.str(datetime.date.today().isoformat())}`);
      }
      if ($.T($.bound(a, "note"))) {
        $.put(c, 7, (($.T($.at(c, 7)) ? $.plus($.at(c, 7), " ") : "") + $.replace($.bound(a, "note"), "|", "/")));
      }
      [ln, done] = [(("| " + $.join(" | ", c)) + " |"), true];
    }
    $.append(out, ln);
  }
  if (!done) {
    sys.exit(`${$.str(a.cr)} not found in ${$.str(path)}`);
  }
  S.write(path, ($.join("\n", out) + "\n"));
  $.print((`${$.str(a.cr)} is now ${$.str(a.status)}` + ($.T(a.by) ? ` (by ${$.str(a.by)})` : "")));
}

export function cmd_list(F, a) {
  let r;
  const rows = S.change_requests(F);
  $.print("| CR | Date | Status | Approved by | Change |\n|---|---|---|---|---|");
  for (r of $.iter(rows)) {
    $.print(`| ${$.str($.get(r, "cr"))} | ${$.str($.get(r, "date"))} | ${$.str($.get(r, "status"))} | ${$.str($.get(r, "approved by"))} | ${$.str($.slice($.get(r, "change", ""), null, 100))} |`);
  }
  $.print((`\n${$.str($.len(rows))} change request(s); ` + $.join(", ", $.arr(STATUSES).map((s) => `${$.str($.sum($.arr(rows).filter((r) => $.eq(state(r), s)).map((r) => 1)))} ${$.str(s)}`))));
}

export function cmd_check(F, a) {
  let r, cr, st, by, old;
  const [rows, res] = [S.change_requests(F), S.results(F)];
  const [fails, todo, seen] = [[], [], $.set()];
  const g2 = $.arr(S.gate_rows(F)).filter((r) => $.at(r, "gate") === "G2" && $.startswith($.at(r, "decision"), "approved"));
  for (r of $.iter(rows)) {
    [cr, st] = [$.get(r, "cr", ""), state(r)];
    if ($.in_(cr, seen)) {
      $.append(fails, `${$.str(cr)}: duplicate ID`);
    }
    $.add(seen, cr);
    if (!$.T(st)) {
      $.append(fails, `${$.str(cr)}: status '${$.str($.get(r, "status", ""))}' has none of ${$.join(", ", STATUSES)}`);
    }
    by = $.strip($.get(r, "approved by", ""));
    if ($.in_(st, $.tuple(["approved", "built", "verified", "rejected"])) && (!by || $.in_(by, $.tuple(["-", "?", "TBD"])) || $.startswith(by, "<"))) {
      $.append(fails, `${$.str(cr)}: ${$.str(st)}, but nobody is named in Approved by (R4)`);
    }
    if (!$.T(re.match(String.raw`\d{4}-\d{2}-\d{2}$`, $.get(r, "date", "")))) {
      $.append(fails, `${$.str(cr)}: date '${$.str($.get(r, "date", ""))}' is not YYYY-MM-DD`);
    }
    if (st === "proposed") {
      $.append(todo, `${$.str(cr)}: waiting for a decision`);
    }
    if ($.in_(st, $.tuple(["approved", "built"]))) {
      old = $.arr(affected_cases(F, cited(r))).filter((tc) => $.in_(tc, res) && $.lt($.get($.at(res, tc), "date", ""), $.get(r, "date", "")) && $.upper($.get($.at(res, tc), "result", "")) === "PASS");
      if (st === "approved") {
        $.append(todo, `${$.str(cr)}: approved, not built yet`);
      }
      if (old.length > 0) {
        $.append(todo, (`${$.str(cr)}: ${$.str($.len(old))} test case(s) passed before the change and need a new run: ${$.join(", ", $.slice(old, null, 12))}` + ($.len(old) > 12 ? " ..." : "")));
      } else if (st === "built") {
        $.append(todo, `${$.str(cr)}: built; QA verifies it, then \`cr_tool.mjs status ${$.str(cr)} verified\``);
      }
    }
  }
  $.print(`# Change request check (${os.path.basename(os.path.normpath(F))})\n`);
  $.print((`${$.str($.len(rows))} change request(s)` + (g2.length > 0 || !$.T(rows) ? "" : "; note: no approved G2 yet, so the spec is not frozen and a plain edit by the owner would do")));
  for (const [title, items] of $.iter($.tuple([$.tuple(["Failures", fails]), $.tuple(["Still to do", todo])]))) {
    $.print((`\n## ${$.str(title)}\n\n` + ($.join("\n", $.arr(items).map((x) => `- ${$.str(x)}`)) || "- None")));
  }
  $.print(`\nResult: ${(fails.length > 0 ? "FAIL" : (todo.length > 0 ? "OPEN" : "PASS"))}`);
  sys.exit((fails.length > 0 ? 1 : 0));
}

export function main() {
  let p;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  const sp = ap.add_subparsers({ dest: "cmd", required: true });
  for (const name of $.iter($.tuple(["impact", "new", "status", "list", "check"]))) {
    p = sp.add_parser(name);
    p.add_argument("--root", { required: true, help: "feature folder, number (003) or name" });
    if (name === "new") {
      p.add_argument("change");
      p.add_argument("--driver", { required: true });
    }
    if ($.in_(name, $.tuple(["impact", "new"]))) {
      p.add_argument("--ids", { nargs: "+", required: true, help: "the IDs that change: US-004.2, NFR-003, SCR-002 ..." });
      p.add_argument("--contract", { action: "store_true", help: "an API contract changes: the Architect co-approves" });
    }
    if (name === "status") {
      p.add_argument("cr");
      p.add_argument("status", { choices: STATUSES });
      p.add_argument("--by");
      p.add_argument("--note");
    }
  }
  const a = ap.parse_args();
  const F = S.resolve_feature(a.root, aidlc_config.specs_root());
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  for (const i of $.iter($.getattr(a, "ids", []))) {
    if (!$.T(re.fullmatch(ANY_ID, i))) {
      sys.exit(`'${$.str(i)}' is not an ID this tool knows (US-004, US-004.2, NFR-003, FR-001, TC-018, SCR-002, TM-001)`);
    }
  }
  ($.at($.dict({ impact: cmd_impact, new: cmd_new, status: cmd_status, list: cmd_list, check: cmd_check }), a.cmd))(F, a);
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
