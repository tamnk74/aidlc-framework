#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-test-case-design/scripts/tc_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
const { argparse, csv, os, re, sys } = $.std;
const __file__ = $.file(import.meta.url);
/*Check AI-DLC test cases against acceptance criteria and NFRs, and export a CSV.

Usage:
  tc_check.mjs --root NNN [--csv aidlc/specs/NNN-slug/qa/test-cases.csv]
  tc_check.mjs aidlc/specs/NNN-slug/qa/test-cases.md --stories aidlc/specs/NNN-slug/inception/user-stories.md       [--requirements aidlc/specs/NNN-slug/inception/requirements.md] [--csv aidlc/specs/NNN-slug/qa/test-cases.csv]

test-cases.md holds a table whose rows start with "| TC-". Required columns: ID, Covers, Title,
Type, Priority, Expected. Covers (or Proves) lists AC IDs (US-001.2) and/or NFR IDs.
FAIL: duplicate TC IDs, unknown AC/NFR IDs, a TC that covers nothing, a TC with no expected result,
      a Must-story AC with no test case (a story with no priority counts as Must); no criterion that can be read.
WARN: Should/Could AC with no test case, Must story with no negative or boundary case, NFR with no case; no "Often missed" table
      (references/often-missed.md), or a situation in it with neither a known test case nor a reason (`none: ...`).
Exit 1 on any FAIL. */

// shared readers
/** The names in the first column of often-missed.md. */
export function situations() {
  const text = S.read(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references", "often-missed.md"));
  return re.findall(String.raw`(?m)^\| \*\*(.+?)\*\* \|`, text);
}

export function main() {
  let r, tid, cov, acs, ns, ac, sid, s, must, bare, f, w;
  const ap = argparse.ArgumentParser();
  ap.add_argument("cases", { nargs: "?" });
  ap.add_argument("--root", { help: "feature folder, number (003) or name; fills in the paths below" });
  ap.add_argument("--stories");
  ap.add_argument("--requirements");
  ap.add_argument("--csv");
  const a = ap.parse_args();
  S.root_defaults(ap, a, $.dict({
    cases: $.tuple(["qa/test-cases.md", true]), stories: $.tuple(["inception/user-stories.md", true]),
    requirements: $.tuple(["inception/requirements.md", false]),
  }));
  const stories = S.stories_in(a.stories);
  const ac_story = $.dict($.arr($.items(stories)).flatMap(([sid, s]) => $.arr($.at(s, "acs")).map((ac) => [ac, sid])));
  const nfrs = ($.T(a.requirements) ? $.set(re.findall(String.raw`NFR-\d+`, $.open(a.requirements, { encoding: "utf-8" }).read())) : $.set());
  const rows = S.test_case_rows(a.cases);
  const header = $.list($.fromkeys($.arr(rows).flatMap((r) => $.list(r))));
  const [fails, warns] = [[], []];
  if (!$.T(ac_story)) {
    $.append(fails, `${$.str(a.stories)}: no acceptance criterion can be read (a numbered list under **Acceptance criteria**, or items starting US-001.1)`);
  }
  for (const col of $.iter($.tuple(["id", "covers", "expected"]))) {
    if (!$.in_(col, header) && !(col === "covers" && $.in_("proves", header))) {
      $.append(fails, `test-cases table has no '${$.str(col)}' column (found: ${($.join(", ", header) || "no table")})`);
    }
  }
  let [seen, covered, nfr_cov, neg] = [$.set(), $.dict(), $.dict(), $.set()];
  for (r of $.iter(rows)) {
    tid = $.get(r, "id", "");
    if ($.in_(tid, seen)) {
      $.append(fails, `${$.str(tid)}: duplicate ID`);
    }
    $.add(seen, tid);
    cov = S.covered(r);
    acs = $.arr(cov).filter((x) => $.startswith(x, "US-"));
    ns = $.arr(cov).filter((x) => $.startswith(x, "NFR-"));
    if (!(acs.length > 0) && !(ns.length > 0)) {
      $.append(fails, `${$.str(tid)}: covers no acceptance criterion or NFR`);
    }
    for (ac of $.iter(acs)) {
      if (!$.in_(ac, ac_story)) {
        $.append(fails, `${$.str(tid)}: unknown acceptance criterion ${$.str(ac)}`);
      }
      $.append($.setdefault(covered, ac, []), tid);
    }
    for (const n of $.iter(ns)) {
      if ($.T(nfrs) && !$.in_(n, nfrs)) {
        $.append(fails, `${$.str(tid)}: unknown ${$.str(n)}`);
      }
      $.append($.setdefault(nfr_cov, n, []), tid);
    }
    if ($.in_("expected", header) && !$.strip($.get(r, "expected", ""), "- ")) {
      $.append(fails, `${$.str(tid)}: no expected result`);
    }
    if ($.T(re.search("negative|boundary|error|security", $.get(r, "type", ""), re.I))) {
      neg = $.ior(neg, $.set(acs.map((ac) => $.get(ac_story, ac))));
    }
  }
  for ([sid, s] of $.iter($.sorted($.items(stories), { key: (kv) => $.int($.slice($.at(kv, 0), 3)) }))) {
    must = S.is_must(s);
    for (ac of $.iter($.at(s, "acs"))) {
      if (!$.in_(ac, covered)) {
        $.append(($.T(must) ? fails : warns), `${$.str(ac)} (${$.str($.at(s, "priority"))}): no test case`);
      }
    }
    if ($.T(must) && $.T($.at(s, "acs")) && !$.in_(sid, neg)) {
      $.append(warns, `${$.str(sid)} (Must): no negative, boundary, error or security case`);
    }
  }
  for (const n of $.iter($.sorted($.minus(nfrs, $.set(nfr_cov)), { key: (x) => $.int($.slice(x, 4)) }))) {
    $.append(warns, `${$.str(n)}: no test case (fine only if verified another way; say how in test-plan.md)`);
  }
  const asked = situations();
  const said = $.dict($.arr(S.table_rows(S.section(S.read(a.cases), "often missed"), "^(?!Situation$)[A-Z*]")).map((r) => [$.lower($.strip($.get(r, "situation", ""), "* ")), $.first($.items(r), ([k, v]) => ($.startswith(k, "cases")), ([k, v]) => v, "")]));
  if (!$.T(said)) {
    $.append(warns, `no "Often missed" table: say for each of ${$.str($.len(asked))} situations which case covers it, or why none does (references/often-missed.md)`);
  } else {
    bare = $.arr(asked).filter((s) => !$.T(re.match(String.raw`(?i)none\s*:\s*\S`, $.get(said, $.lower(s), ""))) && !$.T($.bitand($.set(re.findall(String.raw`TC-\d+`, $.get(said, $.lower(s), ""))), seen)));
    if (bare.length > 0) {
      $.append(warns, `often missed, with no case and no reason: ${$.join(", ", bare)}`);
    }
  }
  const n_ac = $.sum($.arr($.values(stories)).map((s) => $.len($.at(s, "acs"))));
  $.print(`# Test case check\n\n${$.str($.len(rows))} test cases; ${$.str($.len($.bitand($.set(covered), $.set(ac_story))))}/${$.str(n_ac)} acceptance criteria covered; ${$.str(($.T(nfrs) ? $.len($.bitand($.set(nfr_cov), nfrs)) : $.len(nfr_cov)))}/${$.str(($.len(nfrs) || "?"))} NFRs covered\n`);
  for (const [title, items] of $.iter($.tuple([$.tuple(["FAIL", fails]), $.tuple(["WARN", warns])]))) {
    if ($.T(items)) {
      $.print(`## ${$.str(title)} (${$.str($.len(items))})`);
      $.print(($.join("\n", $.arr(items).map((x) => `- ${$.str(x)}`)) + "\n"));
    }
  }
  if ($.T(a.csv) && $.T(rows)) {
    const $$1 = $.open(a.csv, "w", { newline: "", encoding: "utf-8" });
    f = $.enter($$1);
    try {
      w = csv.DictWriter(f, { fieldnames: header, extrasaction: "ignore" });
      w.writeheader();
      w.writerows(rows);
    } finally {
      $.exit($$1);
    }
    $.print(`Wrote ${$.str(a.csv)}`);
  }
  $.print(`Result: ${(fails.length > 0 ? "FAIL" : "PASS")}`);
  sys.exit((fails.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
