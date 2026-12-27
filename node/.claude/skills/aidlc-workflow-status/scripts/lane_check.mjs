#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-workflow-status/scripts/lane_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "./aidlc_rt.mjs";
import * as D from "./aidlc_develop.mjs";
import * as aidlc_config from "./aidlc_config.mjs";
const { argparse, sys } = $.std;
const __doc__ = `Is every commit with product code inside a lane? (rules R1 and R12, framework section 9)

Usage: lane_check.mjs [--base main] [--head HEAD] [--repo .]
       lane_check.mjs --merged [--repo .]      # what is already on the default branch, since the framework came in

A commit is in a lane when its trailer names work that was approved and still open when the change began:
  Task: NNN/T-nnn     a task of a feature (or of a fast-lane page) with an approved G2, not already done at the base
  Fixes: DEF-nnnn     a logged defect, not already closed then (NNN/DEF-nnnn when two features use the number)
  a plain \`git revert\` that takes back exactly what one commit changed

Product code is any changed file at Tier 2 or above in docs/aidlc/risk-tiers.md that is not a test, a record or an
npm or pnpm lockfile, so documents, tests and the framework itself need no lane. Merge commits are skipped.
Commits already in <base> or origin/<base> are left out. On the base branch itself it checks what origin does not have yet.

batch_check.mjs asks the same of one ticket at G3. This asks it of a whole branch, with no ticket named, because work that
never had a ticket never reaches G3. aidlc_doctor.mjs and aidlc_status.mjs report it too: as a warning, or as an error with
\`[develop] lane = "fail"\` or strict mode (\`[gates] strict = true\`) in aidlc/config.toml.
Exit 1 when a commit is in no lane, or when it cannot be checked (no base, a shallow clone). It reads the trailers, not the truth of them: a person still reviews at G3.
`;

export function main() {
  let start, refs, problem, r, $$1;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--base", { default: null, help: "default: [project] default_branch" });
  ap.add_argument("--head", { default: "HEAD" });
  ap.add_argument("--merged", { action: "store_true", help: "the default branch's own history, from `[develop] lane_since` or the commit that brought the framework" });
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = $.or(a.repo, () => $.get(cfg, "_repo_root", "."));
  if (!$.T(D.is_git(repo))) {
    sys.exit(`${$.str(repo)} is not a git repository`);
  }
  const wanted = $.or(a.base, () => $.get($.get(cfg, "project", $.dict()), "default_branch", "main"));
  if ($.T(a.merged)) {
    [$$1, start] = [wanted, D.adopted(repo, cfg)];
    a.head = $$1;
    [refs, problem] = [[$.slice(start, null, 9)], ($.T(start) && $.T(D.sha_of(repo, wanted)) ? "" : "no commit brought aidlc/config.toml: set [develop] lane_since")];
  } else {
    [refs, problem] = $.unpack(D.lane_range(repo, wanted, a.head), 2);
  }
  if ($.T(problem)) {
    sys.exit(`not checked: ${$.str(problem)}. Fetch it, or pass --base`);
  }
  const rows = D.lanes(repo, wanted, cfg, a.head, a.merged);
  const out = $.arr(rows).filter((r) => $.T($.at(r, "why")));
  $.print(`${$.str($.len(rows))} commit(s) with product code since ${$.join(" and ", refs)}, ${$.str($.sum($.arr(rows).map((r) => $.at(r, "lines"))))} changed lines; ${$.str($.len(out))} in no lane (${$.str($.sum(out.map((r) => $.at(r, "lines"))))} lines, ${$.str($.sum(out.map((r) => $.ge($.at(r, "tier"), 3))))} touching Tier 3)`);
  for (r of $.iter(out)) {
    $.print(`FAIL: ${$.str($.at(r, "sha"))} '${$.str($.slice($.at(r, "subject"), null, 60))}' (Tier ${$.str($.at(r, "tier"))}): ${$.str($.at(r, "why"))}`);
  }
  const late = $.arr(rows).filter((r) => $.T($.at(r, "late")));
  if (late.length > 0) {
    $.print(`${$.str($.len(late))} name a task that was already done: follow-ups, or new work under an old name. A person can tell which:`);
    for (r of $.iter(late)) {
      $.print(`LOOK: ${$.str($.at(r, "sha"))} '${$.str($.slice($.at(r, "subject"), null, 60))}' (Tier ${$.str($.at(r, "tier"))}, ${$.str($.at(r, "lines"))} lines): ${$.str($.at(r, "late"))}`);
    }
  }
  if (out.length > 0) {
    $.print("Next: a person says what to do with them. New work: name the lane and create the folder before the code (/aidlc-new, /aidlc-fast, /aidlc-fix). Work already written: scope and G3 are still theirs to give, on what was built.");
  }
  $.print("Result:", (out.length > 0 ? "FAIL" : "PASS"));
  sys.exit((out.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
