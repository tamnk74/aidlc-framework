#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-threat-model/scripts/threat_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, os, re, sys } = $.std;
const __doc__ = `Check a feature's threat model: every threat has a control, a proof and a status.

Usage: threat_check.mjs --root aidlc/specs/NNN-slug [--file construction/threat-model.md]

Reads the table whose rows start with \`| TM-\`. Columns: ID, Threat, STRIDE, Component, Risk,
Mitigation, Verified by, Owner, Status.
FAIL: duplicate IDs, unknown status or risk, a \`mitigated\` row with no Verified by, a Verified by
      ID (TC-nnn, T-nnn) that does not exist in the feature, an \`accepted\` row with no owner,
      a High risk still \`open\`.
WARN: a STRIDE category with no row and no "not applicable" note, a Medium risk still \`open\`,
      a mitigation whose test case last FAILED.
Exit 1 on any FAIL. The result is evidence for Gates G2 and G5, not an approval.
`;

// shared readers
export const STATUSES = $.tuple(["open", "mitigated", "accepted", "transferred"]);
export const RISKS = $.tuple(["high", "medium", "low"]);
export const STRIDE = $.dict({
  S: "spoofing", T: "tampering", R: "repudiation", I: "information disclosure",
  D: "denial of service", E: "elevation of privilege",
});
/** STRIDE letters from a cell written as `S, T`, `ST` or full words. */
export function letters(cell) {
  const found = $.set($.arr($.items(STRIDE)).filter(([k, word]) => $.in_(word, $.lower(cell))).map(([k, word]) => k));
  return $.bitor(found, $.set($.arr(re.sub("[^A-Z]", "", ($.len(cell) <= 12 ? cell : ""))).filter((c) => $.in_(c, STRIDE))));
}

export function blank(v) {
  return (!$.T(v) || $.in_($.strip(v), $.tuple(["-", "—", "n/a", "N/A", "none", "TBD", "?"])) || $.startswith($.strip(v), "<"));
}

export function main() {
  let r, tid, status, risk, proof;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { required: true, help: "feature folder, number (003) or name" });
  ap.add_argument("--file", { default: os.path.join("construction", "threat-model.md") });
  const a = ap.parse_args();
  const F = S.resolve_feature(a.root, aidlc_config.specs_root());
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  const path = os.path.join(F, a.file);
  if (!os.path.isfile(path)) {
    sys.exit(`${path} not found: write it with the aidlc-threat-model skill`);
  }
  const text = S.read(path);
  const rows = S.table_rows(text, String.raw`^TM-\d+$`);
  if (!$.T(rows)) {
    sys.exit("No threat rows found (rows must start with | TM-)");
  }
  const [tcs, tasks, res] = [$.set($.arr(S.test_cases(F)).map((t) => $.at(t, "id"))), $.set($.arr(S.tasks(F)).map((t) => $.at(t, "id"))), S.results(F)];
  let [fails, warns, seen, covered] = [[], [], $.set(), $.set()];
  for (r of $.iter(rows)) {
    [tid, status, risk] = [$.get(r, "id", ""), $.lower($.get(r, "status", "")), $.lower($.get(r, "risk", ""))];
    if ($.in_(tid, seen)) {
      $.append(fails, `${$.str(tid)}: duplicate ID`);
    }
    $.add(seen, tid);
    covered = $.ior(covered, letters($.get(r, "stride", "")));
    if (!$.T(letters($.get(r, "stride", "")))) {
      $.append(fails, `${$.str(tid)}: STRIDE cell names no category`);
    }
    if (!$.in_(status, STATUSES)) {
      $.append(fails, `${$.str(tid)}: status '${$.str($.get(r, "status", ""))}' is not one of ${$.join(", ", STATUSES)}`);
    }
    if (!$.in_(risk, RISKS)) {
      $.append(fails, `${$.str(tid)}: risk '${$.str($.get(r, "risk", ""))}' is not High, Medium or Low`);
    }
    proof = $.plus(S.ids("tc", $.get(r, "verified by", "")), S.ids("task", $.get(r, "verified by", "")));
    for (const pid of $.iter(proof)) {
      if (!$.in_(pid, tcs) && !$.in_(pid, tasks)) {
        $.append(fails, `${$.str(tid)}: Verified by ${$.str(pid)}, which is not in this feature's test cases or tasks`);
      } else if ($.upper($.get($.get(res, pid, $.dict()), "result", "")) === "FAIL") {
        $.append(warns, `${$.str(tid)}: its test case ${$.str(pid)} last FAILED`);
      }
    }
    if (status === "mitigated") {
      if ($.T(blank($.get(r, "mitigation", "")))) {
        $.append(fails, `${$.str(tid)}: mitigated, but the Mitigation cell is empty`);
      }
      if (!$.T(proof)) {
        $.append(fails, `${$.str(tid)}: mitigated, but nothing proves it (Verified by needs a TC or T id)`);
      }
    }
    if (status === "accepted" && $.T(blank($.get(r, "owner", "")))) {
      $.append(fails, `${$.str(tid)}: accepted, but no owner is named (R4: a person accepts a risk)`);
    }
    if (status === "open" && risk === "high") {
      $.append(fails, `${$.str(tid)}: High risk still open`);
    }
    if (status === "open" && risk === "medium") {
      $.append(warns, `${$.str(tid)}: Medium risk still open`);
    }
  }
  const na = $.join("\n", $.splitlines(text).filter((l) => $.T(re.search("(?i)not applicable", l))));
  for (const [k, word] of $.iter($.items(STRIDE))) {
    if (!$.in_(k, covered) && !$.T(re.search(`(?i)not applicable[^\\n]*\\b(${$.str(k)}\\b|${$.str(word)})`, na))) {
      $.append(warns, `no threat considers ${$.str(word)} (${$.str(k)}); add a row or a 'not applicable' reason`);
    }
  }
  const by = (key, val) => $.sum($.arr(rows).filter((r) => $.lower($.get(r, key, "")) === val).map((r) => 1));
  $.print(`# Threat model check (${os.path.relpath(path)})\n`);
  $.print((((`${$.str($.len(rows))} threats: ` + $.join(", ", $.arr(STATUSES).map((s) => `${$.str(by("status", s))} ${$.str(s)}`))) + "; ") + $.join(", ", $.arr(RISKS).map((r) => `${$.str(by("risk", r))} ${$.str(r)}`))));
  $.print(`Document status: ${$.str(S.doc_state(path))}`);
  for (const [title, items] of $.iter($.tuple([$.tuple(["Failures", fails]), $.tuple(["Warnings", warns])]))) {
    $.print((`\n## ${$.str(title)}\n\n` + ($.join("\n", $.arr(items).map((x) => `- ${$.str(x)}`)) || "- None")));
  }
  $.print(`\nResult: ${(fails.length > 0 ? "FAIL" : "PASS")}`);
  sys.exit((fails.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
