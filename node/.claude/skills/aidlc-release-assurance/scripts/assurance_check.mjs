#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-release-assurance/scripts/assurance_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as L from "../../aidlc-workflow-status/scripts/aidlc_launch.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
import * as assurance_run from "./assurance_run.mjs";
const { argparse, os, re, sys } = $.std;
const __doc__ = `Check the release assurance evidence: full suite green on THIS release candidate, mutation re-check clean, every gap closed.

Usage: assurance_check.mjs --root NNN [--base v1.2.0|main] [--rc HEAD]

FAIL: no operations/release/assurance.json, or it is for another commit than the RC; a required step
      (baseline; and scans, test_int, e2e when configured in [commands] and, for the last two, when the
      range touches the [release] integration_paths / e2e_paths) not run or not green; a critical module touched with no mutation
      re-check, or a NEW survivor; a gap in operations/release/gaps.md with no test, with a failing test but
      no DEF-nnnn in qa/defects/, or with outcome other than DEF-nnnn or \`kept\`; a gap test that changes
      existing lines of a test file (gaps add tests; they never edit existing ones).
WARN: no critic report (operations/release/critic.md); a gap test file that does not exist yet.
Exit 1 on any FAIL. Evidence for Gate G4.
`;

// shared readers
export function main() {
  let r, crit, _, m, gid, test, res, out, num, defs, d;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { required: true });
  ap.add_argument("--base", { default: null });
  ap.add_argument("--rc", { default: "HEAD" });
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = os.path.abspath($.or(a.repo, () => $.get(cfg, "_repo_root", ".")));
  const F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg));
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  const base = $.or(a.base, () => L.default_base(repo, cfg, a.rc));
  const rc = L.sha(repo, a.rc);
  const [fails, warns] = [[], []];
  const ev = L.read_json(L.release_dir(F, "assurance.json"));
  const files = ($.T(rc) ? L.changed_files(repo, base, rc) : []);
  if (!$.T(ev)) {
    $.append(fails, "no assurance run recorded: run assurance_run.mjs on the checked-out RC");
  } else if (!$.eq($.get(ev, "rc"), rc)) {
    $.append(fails, `the assurance run is for ${$.str($.slice($.get(ev, "rc", "?"), null, 12))}, the RC is ${$.str($.slice(rc, null, 12))}: run it again on this commit`);
  } else {
    for (const s of $.iter(assurance_run.required(files, aidlc_config.load()))) {
      r = $.get($.get(ev, "steps", $.dict()), s);
      if (!$.T(r)) {
        $.append(fails, `step ${$.str(s)} was not run on the RC`);
      } else if (!$.eq($.get(r, "exit"), 0)) {
        $.append(fails, `step ${$.str(s)} failed (${$.str($.get(r, "command"))})`);
      }
    }
    [crit, _] = $.unpack(D.critical_modules(repo, files, cfg), 2);
    m = $.get(ev, "mutation");
    if ($.T(crit) && !$.T(m)) {
      $.append(fails, `critical module(s) ${$.join(", ", crit)} touched, but no mutation re-check (assurance_run.mjs --mutation)`);
    } else if ($.T(m)) {
      if (!$.in_($.get(m, "exit"), $.tuple([0, null]))) {
        $.append(fails, "the mutation re-check failed (score below the minimum)");
      }
      for (const s of $.iter($.get(m, "new_survivors", []))) {
        $.append(fails, `new mutation survivor ${$.str($.get(s, "file"))}:${$.str($.get(s, "line"))} (${$.str($.get(s, "op"))}): write a test (a gap)`);
      }
    }
  }
  // gaps
  const gaps = S.table_rows(S.read(L.release_dir(F, "gaps.md")), String.raw`^RG-\d+$`);
  const defects = $.set($.arr(S.defects(F)).map((d) => $.at(d, "id")));
  for (const g of $.iter(gaps)) {
    [gid, test, res, out] = [$.get(g, "id", ""), $.strip($.get(g, "test", ""), "` "), $.lower($.get(g, "result", "")), $.strip($.get(g, "outcome", ""))];
    if (!test || test === "-") {
      $.append(fails, `${$.str(gid)}: no test written for the gap`);
      continue;
    }
    if (!os.path.isfile(os.path.join(repo, test))) {
      $.append(warns, `${$.str(gid)}: test file ${test} does not exist yet`);
    } else if ($.T(rc)) {
      num = $.split(D.git(repo, "diff", "--numstat", rc, "--", test));
      if (num.length > 0 && $.isdigit($.at(num, 1)) && $.gt($.int($.at(num, 1)), 0)) {
        $.append(fails, `${$.str(gid)}: ${test} changes ${$.str($.at(num, 1))} existing line(s); a gap adds a test, it never edits one (R8)`);
      }
    }
    defs = re.findall(String.raw`DEF-\d+`, out);
    if ($.in_("fail", res)) {
      if (!(defs.length > 0)) {
        $.append(fails, `${$.str(gid)}: the test fails but no defect is filed (log it for Develop: aidlc-test-execution)`);
      }
      for (d of $.iter(defs)) {
        if ($.T(defects) && !$.in_(d, defects)) {
          $.append(fails, `${$.str(gid)}: ${$.str(d)} is not in qa/defects/`);
        }
      }
    } else if (!(defs.length > 0) && $.lower(out) !== "kept") {
      $.append(fails, `${$.str(gid)}: outcome must be DEF-nnnn (fails, goes to Develop) or \`kept\` (passes, stays as a test)`);
    }
  }
  if (!os.path.isfile(L.release_dir(F, "critic.md"))) {
    $.append(warns, "no critic report (operations/release/critic.md): dispatch aidlc-release-critic-agent");
  }
  const steps = $.join(", ", $.arr($.items($.get($.or(ev, () => $.dict()), "steps", $.dict()))).map(([k, v]) => `${$.str(k)} ${($.eq($.get(v, "exit"), 0) ? "ok" : "FAILED")}`));
  $.print(`RC ${$.str(($.T(rc) ? $.slice(rc, null, 12) : "?"))}: ${(steps || "no steps")}; ${$.str($.len(gaps))} gap(s)`);
  for (const x of $.iter(fails)) {
    $.print("FAIL:", x);
  }
  for (const x of $.iter(warns)) {
    $.print("WARN:", x);
  }
  $.print("Result:", (fails.length > 0 ? "FAIL" : "PASS"));
  sys.exit((fails.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
