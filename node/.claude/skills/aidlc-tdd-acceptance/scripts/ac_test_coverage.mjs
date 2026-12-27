#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-tdd-acceptance/scripts/ac_test_coverage.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
const { argparse, os, re, sys } = $.std;
/*Report which AI-DLC acceptance criteria have tests (found by ID in test files).

Usage: ac_test_coverage.mjs --stories aidlc/specs/NNN-slug/inception/user-stories.md --tests DIR [DIR ...] [--tasks tasks.md --task T-003 | --story US-001]
Criterion IDs look like US-001.2 (also matched as US_001_2). IDs repeat across features: `025/US-001.2`, or a
`(025)` above it, says whose it is; one that names no feature counts, with a warning. Exit 1 if any criterion in scope is untested, or none can be read. */

// shared readers
export function task_stories(path, tid) {
  let c, low;
  const lines = $.splitlines($.open(path, { encoding: "utf-8" }).read());
  let header = null;
  for (const ln of $.iter(lines)) {
    if ($.startswith($.strip(ln), "|")) {
      c = $.split($.strip($.strip(ln), "|"), "|").map((x) => $.strip(x));
      low = c.map((x) => $.lower(x));
      if ($.in_("id", low) && $.in_("depends", low)) {
        header = low;
      } else if ($.T(header) && $.eq($.at(c, 0), tid)) {
        return re.findall(String.raw`US-\d+`, $.get($.dict($.zip(header, c)), "stories", ""));
      }
    }
  }
  sys.exit(`task ${$.str(tid)} not found`);
}

export function main() {
  let text, ac, refs;
  const ap = argparse.ArgumentParser();
  ap.add_argument("--stories", { required: true });
  ap.add_argument("--tests", { required: true, nargs: "+" });
  ap.add_argument("--tasks");
  ap.add_argument("--task");
  ap.add_argument("--story", { action: "append" });
  const a = ap.parse_args();
  S.need_folders(ap, a.tests);
  const st = S.stories_in(a.stories);
  const scope = $.or(a.story, () => ($.T(a.tasks) && $.T(a.task) ? task_stories(a.tasks, a.task) : $.list(st)));
  const feature = os.path.dirname(os.path.dirname(os.path.abspath(a.stories)));
  const weak = $.set();
  const found = S.code_tests(a.tests, ($.T(re.match(String.raw`\d{3}-`, os.path.basename(feature))) ? feature : null), undefined, weak);
  let [miss, tot] = [[], 0];
  $.print("# Acceptance criteria test coverage\n");
  for (const sid of $.iter(scope)) {
    if (!$.in_(sid, st)) {
      $.print(`- ${$.str(sid)}: not found in stories file`);
      continue;
    }
    $.print(`## ${$.str(sid)} (${$.str($.or($.at($.at(st, sid), "priority"), () => "?"))})`);
    for ([ac, text] of $.iter($.items($.at($.at(st, sid), "acs")))) {
      tot += 1;
      refs = $.get(found, ac, []);
      if ($.T(refs)) {
        $.print((`- [x] ${$.str(ac)} ${$.str($.slice(text, null, 70))} -> ${$.join(", ", $.slice(refs, null, 3))}` + ($.in_(ac, weak) ? " (names no feature)" : "")));
      } else {
        $.print(`- [ ] ${$.str(ac)} ${$.str($.slice(text, null, 70))} -> NO TEST`);
        $.append(miss, ac);
      }
    }
  }
  const known = $.set($.arr($.values(st)).flatMap((s) => $.list($.at(s, "acs"))));
  const unknown = $.sorted($.minus($.set(found), known));
  if (unknown.length > 0) {
    $.print(("\nTests referencing unknown criteria: " + $.join(", ", unknown)));
  }
  const unsure = $.sorted($.bitand(weak, known));
  if (unsure.length > 0) {
    $.print(("\nWarning, tests that name no feature may belong to another one: " + $.join(", ", unsure)));
  }
  $.print(`\nCovered ${$.str((tot - $.len(miss)))}/${$.str(tot)} criteria in scope.`);
  if (!tot) {
    // nothing read is not nothing missing
    $.print(`FAIL: no criterion in scope could be read from ${$.str(a.stories)}`);
  }
  sys.exit((miss.length > 0 || !tot ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
