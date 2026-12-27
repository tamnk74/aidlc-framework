#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-design-critique/scripts/critique_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, collections, glob, os, re, sys } = $.std;
const __doc__ = `Check a design critique: every screen looked at, every finding evidenced, nothing serious left undecided.

Usage: critique_check.mjs --root aidlc/specs/NNN-slug [--file qa/design-critique.md]

Reads design/critique.md (or --file, relative to the feature folder).
FAIL: a screen of design/html/ missing from \`## Seen\`, or a screen there that nobody designed; a named picture that does
      not exist; a finding with no evidence, no description, or an unknown principle, basis, severity or decision; an
      opinion marked blocker; a duplicate ID; a blocker or major still open or not fixed; an acceptance or rejection
      with no reason or no (name); no Findings section.
WARN: screens judged from HTML only; more than twelve findings; no \`## Keep\`; minor findings still open.
Exit 1 on any FAIL. It checks the record. Whether the design is good is what the record is about.
`;

// shared readers
export const [BASIS, SEVERITY] = [$.tuple(["measured", "seen", "opinion"]), $.tuple(["blocker", "major", "minor"])];
export const PICTURE = re.compile(String.raw`[\w./-]+\.(?:png|jpe?g|webp)\b`, re.I);
export function main() {
  let n, s, r, cell, name, there, i, get, basis, severity, decision, k, word;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { required: true, help: "feature folder, number (003) or name" });
  ap.add_argument("--file", { default: "design/critique.md" });
  const a = ap.parse_args();
  const F = S.resolve_feature(a.root, aidlc_config.specs_root(aidlc_config.load()));
  if (!$.T(F)) {
    sys.exit(`no feature ${$.str(a.root)}`);
  }
  const text = re.sub("(?s)<!--.*?-->", "", S.read(os.path.join(F, a.file)));
  if (!text) {
    sys.exit(`${$.str(a.file)} not found in ${$.str(F)}: write it with the aidlc-design-critique skill`);
  }
  const [fails, warns] = [[], []];
  /** The first picture the cell names, and whether it exists (from the feature folder, or beside the record). */
  function picture(cell) {
    const m = $.search(PICTURE, cell);
    const near = $.tuple([F, os.path.dirname(os.path.join(F, a.file)), os.path.join(F, "design", "critique"), os.path.join(F, "qa")]);
    return ($.T(m) ? $.tuple([m.group(0), $.arr(near).some((d) => os.path.isfile(os.path.join(d, m.group(0))))]) : $.tuple([null, false]));
  }
  const designed = $.set(glob.glob(os.path.join(F, "design", "html", "SCR-*.html")).flatMap((f) => [re.match(String.raw`SCR-\d+`, os.path.basename(f))].filter((m) => $.T(m)).map((m) => m.group(0))));
  const seen = S.table_rows(S.section(text, "Seen"), String.raw`^SCR-\d+$`);
  const screens = $.set($.arr(seen).filter((r) => $.in_("screen", r)).map((r) => $.at(r, "screen")));
  for (s of $.iter($.sorted($.minus(designed, screens)))) {
    $.append(fails, `${$.str(s)} is designed but not in \`## Seen\``);
  }
  for (s of $.iter(($.T(designed) ? $.sorted($.minus(screens, designed)) : []))) {
    $.append(fails, `${$.str(s)} is in \`## Seen\`, but design/html/ has no such screen`);
  }
  const blind = $.set();
  for (r of $.iter(seen)) {
    cell = $.get(r, "seen as", "");
    [name, there] = $.unpack(picture(cell), 2);
    if ($.T(name) && !$.T(there)) {
      $.append(fails, `${$.str($.get(r, "screen"))}: ${$.str(name)} does not exist`);
    } else if (!$.T(name) && $.in_("html only", $.lower(cell))) {
      $.add(blind, $.get(r, "screen"));
    } else if (!$.T(name)) {
      $.append(fails, `${$.str($.get(r, "screen"))}: \`Seen as\` names a picture or says \`html only\``);
    }
  }
  if ($.T(blind)) {
    $.append(warns, `${$.join(", ", $.sorted(blind))}: judged from HTML only, not seen rendered`);
  }
  const body = S.section(text, "Findings");
  const rows = S.table_rows(body, String.raw`^DC-\d+$`);
  if (!$.T(body)) {
    $.append(fails, "no `## Findings` section");
  } else if (!$.T(rows) && !$.T(re.search(String.raw`(?m)^None\.?\s*$`, body))) {
    $.append(fails, "no DC-n row under `## Findings`: write `None.` when there is nothing to report");
  }
  for ([i, n] of $.iter($.items(collections.Counter($.arr(rows).map((r) => $.at(r, "id")))))) {
    if ($.gt(n, 1)) {
      $.append(fails, `${$.str(i)} is used ${$.str(n)} times`);
    }
  }
  const [counts, minor_open] = [collections.Counter(), []];
  for (r of $.iter(rows)) {
    i = $.at(r, "id");
    get = (k) => $.strip($.get(r, k, ""));
    [basis, severity, decision] = [$.lower(get("basis")), $.lower(get("severity")), get("decision")];
    $.put(counts, severity, $.iadd($.at(counts, severity), 1));
    if (!$.T(re.fullmatch("C([1-9]|10)", get("principle")))) {
      $.append(fails, `${$.str(i)}: principle \`${$.str(get("principle"))}\` is not C1 to C10`);
    }
    if (!$.in_(basis, BASIS)) {
      $.append(fails, `${$.str(i)}: basis \`${basis}\` is not one of ${$.join(", ", BASIS)}`);
    }
    if (!$.in_(severity, SEVERITY)) {
      $.append(fails, `${$.str(i)}: severity \`${severity}\` is not one of ${$.join(", ", SEVERITY)}`);
    }
    if (basis === "opinion" && severity === "blocker") {
      $.append(fails, `${$.str(i)}: an opinion is never a blocker; show what stops a person, or lower it`);
    }
    for (k of $.iter($.tuple(["what the person meets", "evidence"]))) {
      if ($.in_(get(k), $.tuple(["", "-"]))) {
        $.append(fails, `${$.str(i)}: no ${$.str(k)}`);
      }
    }
    [name, there] = $.unpack(picture(get("evidence")), 2);
    if ($.T(name) && !$.T(there)) {
      $.append(fails, `${$.str(i)}: its evidence ${$.str(name)} does not exist`);
    }
    for (s of $.iter(($.T(designed) ? S.ids("scr", get("screens")) : []))) {
      if (!$.in_(s, designed)) {
        $.append(fails, `${$.str(i)}: ${$.str(s)} is not a designed screen`);
      }
    }
    word = re.match("[a-z]*", $.lower(decision)).group(0);
    if ($.in_(word, $.tuple(["accepted", "rejected"]))) {
      if (!$.T(re.fullmatch(String.raw`\w+:\s*\S.*\([^()]*[^\W\d_][^()]*\)\.?`, decision))) {
        $.append(fails, `${$.str(i)}: \`${$.str(word)}\` needs a reason and the name of who said so: \`${$.str(word)}: <reason> (<name>)\` (R4)`);
      }
    } else if ($.in_(word, $.tuple(["open", "fix", ""]))) {
      if (severity === "minor") {
        $.append(minor_open, i);
      } else {
        $.append(fails, `${$.str(i)}: a ${(severity || "finding")} is still \`${$.str($.or(decision, () => "undecided"))}\``);
      }
    } else if (word !== "fixed") {
      $.append(fails, `${$.str(i)}: decision \`${$.str($.slice(decision, null, 40))}\` is not open, fix, fixed, accepted or rejected`);
    }
  }
  if (minor_open.length > 0) {
    $.append(warns, `minor findings not settled: ${$.join(", ", minor_open)}`);
  }
  if ($.len(rows) > 12) {
    $.append(warns, `${$.str($.len(rows))} findings: keep the twelve that matter most`);
  }
  if (!$.T(re.search(String.raw`(?m)^[-*] +[^\s<]`, S.section(text, "Keep")))) {
    $.append(warns, "no `## Keep` list: say what works, so the fixes don't remove it");
  }
  $.print((`${$.str($.len(screens))} screen(s) seen, ${$.str($.len(rows))} finding(s): ` + $.join(", ", $.arr(SEVERITY).map((s) => `${$.str($.at(counts, s))} ${$.str(s)}`))));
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
