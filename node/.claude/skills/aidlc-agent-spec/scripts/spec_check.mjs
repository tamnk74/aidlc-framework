#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-agent-spec/scripts/spec_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, fnmatch, os, re, sys } = $.std;
const __doc__ = `Check that a unit's spec can be built by an agent without a conversation.

Usage: spec_check.mjs --root aidlc/specs/NNN-slug --unit UOW-1 [--file construction/UOW-1/spec.md] [--repo .]

FAIL: no Status line; a required section (Goal, Context, Files, Interfaces, Acceptance criteria,
      Safety rules, Out of scope, Done when, Open questions) missing or empty; a \`change\` file that does
      not exist (unless another unit's spec creates it) or a \`create\` file that already does (unless this feature's own commit added it since the unit's G2); a new src/server/**/x.ts without x.test.ts in the
      table; a criterion of the unit's stories not in the spec; an operationId the unit's openapi.yaml
      does not have; a D-n that is not \`chosen\` in the design note; open questions other than \`None.\`;
      no command (in backticks) under Done when.
WARN: a \`create\` file that exists, when git cannot tell since when; a criterion with no TC-nnn; a contract operation the spec never mentions; a TC that is not in
      qa/test-cases.md; a file that matches a Tier 3 glob in docs/aidlc/risk-tiers.md.
Exit 1 on any FAIL. The result is evidence for Gate G2, not an approval.
`;

// shared readers
export const SECTIONS = $.tuple([
  "Goal", "Context", "Files", "Interfaces", "Acceptance criteria", "Safety rules", "Out of scope",
  "Done when", "Open questions",
]);
/** Body of the `## <title>` section (exact heading, case ignored), or None when absent. */
export function h2(text, title) {
  const m = re.search(`(?ims)^##\\s+${re.escape(title)}\\s*$(.*?)(?=^##\\s|\\Z)`, text);
  return ($.T(m) ? $.strip(m.group(1)) : null);
}

/** The other unit of this feature whose spec lists `path` as create, or "". */
export function created_by(F, unit, path) {
  const built = os.path.join(F, "construction");
  for (const other of $.iter((os.path.isdir(built) ? $.sorted(os.listdir(built)) : []))) {
    if (!$.eq(other, unit) && $.T(re.match(String.raw`UOW-\d+$`, other))) {
      for (const r of $.iter(S.table_rows($.or(h2(S.read(os.path.join(built, other, "spec.md")), "Files"), () => ""), D.FILE_CELL))) {
        if ($.strip($.get(r, "file", ""), "` ") === path && $.lower($.strip($.get(r, "action", ""))) === "create") {
          return other;
        }
      }
    }
  }
  return "";
}

export function tier3_globs(repo) {
  let vals;
  const rows = S.table_rows(S.read(os.path.join(repo, "docs", "aidlc", "risk-tiers.md")), "^`[^`]+`$");
  const out = [];
  for (const r of $.iter(rows)) {
    vals = $.list($.values(r));
    if ($.len(vals) > 1 && $.strip($.at(vals, 1)) === "3") {
      $.append(out, $.strip($.at(vals, 0), "` "));
    }
  }
  return out;
}

export function main() {
  let b, exists, maker, built, must, stories, acs, crit, have, known_tc, ac, r, tcs, t;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { required: true, help: "feature folder, number (003) or name" });
  ap.add_argument("--unit", { required: true, help: "UOW-n" });
  ap.add_argument("--file", { default: null });
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = $.or(a.repo, () => $.get(cfg, "_repo_root", "."));
  const F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg));
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  const path = os.path.join(F, $.or(a.file, () => os.path.join("construction", a.unit, "spec.md")));
  if (!os.path.isfile(path)) {
    sys.exit(`${path} not found: write it with the aidlc-agent-spec skill`);
  }
  const text = S.read(path);
  const [fails, warns] = [[], []];
  if (!$.T(S.has_status_line(path))) {
    $.append(fails, "no `Status:` line");
  }
  const body = $.dict();
  for (const s of $.iter(SECTIONS)) {
    b = h2(text, s);
    if (b == null) {
      $.append(fails, `no \`## ${$.str(s)}\` section`);
    } else if (!$.T(b)) {
      $.append(fails, `\`## ${$.str(s)}\` is empty`);
    }
    $.put(body, s, $.or(b, () => ""));
  }
  // Files
  const files = S.table_rows($.at(body, "Files"), D.FILE_CELL);
  const listed = $.dict($.arr(files).map((r) => [$.strip($.get(r, "file", ""), "` "), $.lower($.strip($.get(r, "action", "")))]));
  if ($.T($.at(body, "Files")) && !$.T(files)) {
    $.append(fails, "the Files table has no rows (| `path` | create or change | what |)");
  }
  for (const [f, action] of $.iter($.items(listed))) {
    exists = os.path.exists(os.path.join(repo, f));
    if (action === "change" && !exists && ($.T((maker = created_by(F, a.unit, f))))) {
      $.append(warns, `${$.str(f)}: marked change and not there yet; ${$.str(maker)} creates it, so that unit is built first`);
    } else if (action === "change" && !exists) {
      $.append(fails, `${$.str(f)}: marked change, but it does not exist (mark it create)`);
    } else if (action === "create" && exists && $.isinstance((built = D.built_since_g2(repo, F, a.unit, f, path)), $.str)) {
      $.append(warns, `${$.str(f)}: marked create and it exists; ${$.str(built)}`);
    } else if (action === "create" && exists && !$.T(built)) {
      $.append(fails, `${$.str(f)}: marked create, but it already exists (mark it change, and read it)`);
    } else if (!$.in_(action, $.tuple(["create", "change", "delete"]))) {
      $.append(fails, `${$.str(f)}: action '${$.str(action)}' is not create, change or delete`);
    }
    if (action === "create" && $.T(re.match(String.raw`src/server/.+\.ts$`, f)) && !$.endswith(f, ".test.ts")) {
      if (!$.in_($.plus($.slice(f, null, -3), ".test.ts"), listed)) {
        must = ($.ge(D.tier_of(f, D.tier_rows(repo)), 3) || $.arr($.or($.get($.or($.get(cfg, "debt"), () => $.dict()), "sibling_test_roots"), () => [])).some((r) => $.startswith(f, ($.rstrip(r, "/") + "/"))));
        $.append((must ? fails : warns), (`${$.str(f)}: a new server module needs its sibling ${$.str($.slice(os.path.basename(f), null, -3))}.test.ts in the table` + (must ? "" : ", or a line under Done when that names the test which covers it")));
      }
    }
  }
  for (const g of $.iter(tier3_globs(repo))) {
    for (const f of $.iter(listed)) {
      if ($.T(fnmatch.fnmatch(f, g))) {
        $.append(warns, `${$.str(f)} is Tier 3 (${$.str(g)}): threat model at G2 and a line-by-line human review at G3`);
      }
    }
  }
  // Criteria
  const unit = $.get(S.units(F), a.unit);
  if (!$.T(unit)) {
    $.append(fails, `${$.str(a.unit)} is not in inception/units-of-work.md`);
  } else {
    stories = S.stories(F);
    acs = $.arr($.at(unit, "stories")).flatMap((sid) => $.list($.get($.get(stories, sid, $.dict()), "acs", $.dict())));
    crit = S.table_rows($.at(body, "Acceptance criteria"), String.raw`^US-\d+\.\d+$`);
    have = $.dict($.arr(crit).map((r) => [$.get(r, "id", ""), r]));
    known_tc = $.set($.arr(S.test_cases(F)).map((t) => $.at(t, "id")));
    for (ac of $.iter(acs)) {
      if (!$.in_(ac, have) && !$.in_(ac, $.at(body, "Acceptance criteria"))) {
        $.append(fails, `${$.str(ac)} (of ${$.str(a.unit)}) is not in the spec's acceptance criteria`);
      }
    }
    for ([ac, r] of $.iter($.items(have))) {
      tcs = S.ids("tc", $.join(" ", $.values(r)));
      if (!$.T(tcs)) {
        $.append(warns, `${$.str(ac)}: no test case named`);
      }
      for (t of $.iter(tcs)) {
        if ($.T(known_tc) && !$.in_(t, known_tc)) {
          $.append(warns, `${$.str(ac)}: ${$.str(t)} is not in qa/test-cases.md`);
        }
      }
    }
  }
  // Contract
  const ops = $.arr(S.operations(F)).filter((o) => os.path.basename(os.path.dirname($.at(o, "file"))) === a.unit).map((o) => $.at(o, "id"));
  for (const op of $.iter(ops)) {
    if (!$.in_(op, text)) {
      $.append(warns, `contract operation ${$.str(op)} is not mentioned in the spec`);
    }
  }
  if (ops.length > 0) {
    for (const name of $.iter(re.findall("`(\\w+)`\\s*\\(contract", text))) {
      if (!$.in_(name, ops)) {
        $.append(fails, `${$.str(name)} is cited as a contract operation, but ${$.str(a.unit)}/openapi.yaml has no such operationId`);
      }
    }
  }
  // Decisions
  const note = S.read(os.path.join(F, "construction", "design-note.md"));
  const status = $.dict($.arr(S.table_rows(S.section(note, "Decisions"), String.raw`^D-\d+$`)).map((r) => [$.get(r, "id", ""), $.lower($.get(r, "status", ""))]));
  for (const d of $.iter($.sorted($.set(re.findall(String.raw`\bD-\d+\b`, text))))) {
    if ($.get(status, d) !== "chosen") {
      $.append(fails, `${$.str(d)} is cited but is ${$.str($.get(status, d, "not in the design note"))}, not chosen`);
    }
  }
  // Open questions and done
  const oq = $.at(body, "Open questions");
  if ($.T(oq) && !$.T(re.fullmatch(String.raw`(?i)none\.?`, $.strip(oq)))) {
    $.append(fails, "open questions remain: an agent cannot build this without a conversation (resolve them, R10)");
  }
  if ($.T($.at(body, "Done when")) && !$.T(re.search("`[^`]+`", $.at(body, "Done when")))) {
    $.append(fails, "Done when names no command in backticks (the project's baseline, e2e, ...)");
  }
  $.print(`${os.path.relpath(path)}: ${$.str($.len(listed))} file(s), ${$.str($.len(ops))} contract operation(s)`);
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
