#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-spike/scripts/spike_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, os, re, sys } = $.std;
const __doc__ = `Check a feature's spikes: a real question with a pass mark and a time box, and an answer that rests on evidence.

Usage: spike_check.mjs --root aidlc/specs/NNN-slug [--file construction/spikes.md]

Reads the \`## Spikes\` table (rows start with \`| SPK-n\`) and one \`## SPK-n:\` section per spike.
FAIL: no spike row; a duplicate ID; an unknown status; a question that does not end in \`?\`; no pass mark, method or owner;
      no time box in hours, or more than 16; nothing under Blocks, or an ID there that does not exist (\`intent\` is allowed,
      for a spike in its own lane); no \`If yes\` or \`If no\`; an answered or inconclusive spike with no Evidence or Answer, and
      an answered one with nothing under What it changes; a dropped one with no reason; a decision already \`chosen\`
      while a spike that blocks it is open.
WARN: spikes not answered yet (G2 cannot freeze what they block); evidence with no block that shows a command and its output;
      an answer that is not yes, no or a number.
Exit 1 on any FAIL. The result is evidence for Gate G2, not an approval.
`;

// shared readers
export const STATUSES = $.tuple(["planned", "running", "answered", "inconclusive", "dropped"]);
export const MAX_HOURS = 16;
export const BLOCKED = String.raw`(?<![\w-])(?:N?FR-\d+|US-\d+(?:\.\d+)?|RK-\d+|OQ-\d+|CMP-\d+|UOW-\d+|D-\d+|A-\d+)`;
export function empty(v) {
  return ($.in_($.lower($.strip($.strip(v), ".")), $.tuple(["", "-", "–", "—", "none", "n/a", "tbd", "todo", "?"])) || $.bool(re.fullmatch("<[^>]*>", $.strip(v))));
}

/** The text under `### <title>` inside one spike's section. */
export function sub(body, title) {
  const m = re.search(`(?ims)^###\\s+${$.str(title)}\\s*$(.*?)(?=^###\\s|\\Z)`, body);
  return ($.T(m) ? $.strip(m.group(1)) : "");
}

/** `6h`, `90 min`, `1 day` as hours; None when it is no length of time. */
export function hours(v) {
  const m = re.match(String.raw`^\s*(\d+(?:\.\d+)?)\s*(h|hours?|m|min|minutes?|d|days?)\b`, v, re.I);
  return ($.T(m) ? $.times($.float(m.group(1)), $.at($.dict({ h: 1, m: $.over(1, 60), d: 8 }), $.lower($.at(m.group(2), 0)))) : null);
}

export function main() {
  let r, i, status, body, h, blocks, proof, n, x;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { required: true, help: "feature folder, number (003) or name" });
  ap.add_argument("--file", { default: os.path.join("construction", "spikes.md") });
  const a = ap.parse_args();
  const F = S.resolve_feature(a.root, aidlc_config.specs_root(aidlc_config.load()));
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  const path = os.path.join(F, a.file);
  if (!os.path.isfile(path)) {
    sys.exit(`${path} not found: write it with the aidlc-spike skill`);
  }
  const text = S.read(path);
  const rows = S.table_rows(S.section(text, "Spikes"), String.raw`^SPK-\d+$`);
  const bodies = $.dict($.arr($.slice(re.split(String.raw`(?m)^## (?=SPK-\d+\b)`, text), 1)).map((p) => [re.match(String.raw`SPK-\d+`, p).group(0), p]));
  const J = (...x) => os.path.join(F, ...$.arr(x));
  const chosen = $.dict($.arr(S.table_rows(S.section(S.read(J("construction", "design-note.md")), "Decisions"), String.raw`^D-\d+$`)).map((r) => [$.get(r, "id"), $.lower($.strip($.get(r, "status", "")))]));
  const stories = S.stories(F);
  const known = $.bitor($.bitor($.bitor($.bitor($.bitor($.bitor($.set(S.requirements(F)), $.set(stories)), $.set($.arr($.values(stories)).flatMap((s) => $.list($.at(s, "acs"))))), $.set(chosen)), $.set(S.units(F))), $.set($.arr(S.table_rows(S.section(S.read(J("construction", "breakdown.md")), "Components"), String.raw`^CMP-\d+$`)).map((r) => $.get(r, "id")))), $.set(re.findall(String.raw`(?<![\w-])(?:RK|OQ|A)-\d+\b`, S.read(J("inception", "requirements.md")))));
  let [fails, warns, seen] = [[], [], $.set()];
  if (!$.T(rows)) {
    $.append(fails, "no spike could be read (the `## Spikes` table needs rows starting with | SPK-n)");
  }
  for (r of $.iter(rows)) {
    [i, status, body] = [$.get(r, "id", ""), $.lower($.strip($.get(r, "status", ""))), $.get(bodies, $.get(r, "id", ""), "")];
    if ($.in_(i, seen)) {
      $.append(fails, `${$.str(i)}: duplicate ID`);
    }
    $.add(seen, i);
    if (!$.in_(status, STATUSES)) {
      $.append(fails, `${$.str(i)}: status '${status}' is not one of ${$.join(", ", STATUSES)}`);
    }
    if (status === "dropped") {
      if ($.T(empty($.get(r, "result", "")))) {
        $.append(fails, `${$.str(i)}: dropped with no reason in the Result cell`);
      }
      continue;
    }
    if (!$.endswith($.rstrip($.get(r, "question", ""), "*_` "), "?")) {
      $.append(fails, `${$.str(i)}: the question is not a question: ask one that yes, no or a number answers`);
    }
    for (const [col, ask] of $.iter($.tuple([
      $.tuple(["pass mark", "the number or observation that means yes, written before the run"]),
      $.tuple(["method", "the smallest experiment that could prove you wrong"]), $.tuple(["owner", "who runs it"]),
    ]))) {
      if ($.T(empty($.get(r, col, "")))) {
        $.append(fails, `${$.str(i)}: no ${$.capitalize(col)}: ${$.str(ask)}`);
      }
    }
    h = hours($.get(r, "time box", ""));
    if (h == null) {
      $.append(fails, `${$.str(i)}: no time box in hours`);
    } else if ($.gt(h, MAX_HOURS)) {
      $.append(fails, `${$.str(i)}: a time box of ${$.fmt(h, "g")} h is over ${$.str(MAX_HOURS)} h: split the question`);
    }
    blocks = re.findall(BLOCKED, $.get(r, "blocks", ""));
    if (!(blocks.length > 0) && !$.T(re.search(String.raw`(?i)\bintent\b`, $.get(r, "blocks", "")))) {
      $.append(fails, `${$.str(i)}: Blocks names nothing that waits for the answer, so there is no reason to run it`);
    }
    fails = $.iadd(fails, blocks.filter((b) => !$.in_(b, known)).map((b) => `${$.str(i)}: blocks ${$.str(b)}, which this feature does not have`));
    for (const word of $.iter($.tuple(["yes", "no"]))) {
      if (!$.T(re.search(`(?i)\\bif ${$.str(word)}\\b[\\s:*_]*\\w`, body))) {
        $.append(fails, `${$.str(i)}: its section does not say what the plan does \`If ${$.str(word)}\``);
      }
    }
    if ($.in_(status, $.tuple(["planned", "running"]))) {
      $.append(warns, `${$.str(i)}: ${status}; G2 cannot freeze what it blocks (${($.join(", ", blocks) || "the intent")})`);
      fails = $.iadd(fails, blocks.filter((b) => $.get(chosen, b) === "chosen").map((b) => `${$.str(b)} is chosen, but ${$.str(i)}, which it waits for, is not answered`));
    } else if ($.in_(status, $.tuple(["answered", "inconclusive"]))) {
      proof = sub(body, "Evidence");
      if ($.T(empty(proof))) {
        $.append(fails, `${$.str(i)}: ${status} with no \`### Evidence\`: what was run, and what came out`);
      } else if (!$.T(re.search("(?m)^(?: {4}|\\t)\\S|^\\s*```|^\\|", proof))) {
        $.append(warns, `${$.str(i)}: the evidence shows no command with its output (an indented or fenced block, or a table)`);
      }
      if (status === "answered" && !$.T(empty(sub(body, "Answer"))) && !$.T(re.search(String.raw`(?i)\b(yes|no)\b|\d`, sub(body, "Answer")))) {
        $.append(warns, `${$.str(i)}: the answer is not yes, no or a number`);
      }
      if ($.T(empty(sub(body, "Answer")))) {
        $.append(fails, (`${$.str(i)}: ${status} with no \`### Answer\`` + (status === "inconclusive" ? ": say what happens now without the answer" : "")));
      }
      if (status === "answered" && $.T(empty(sub(body, "What it changes")))) {
        $.append(fails, `${$.str(i)}: answered, but \`### What it changes\` names nothing: update what it blocked`);
      }
    }
  }
  $.print((`${$.str($.len(rows))} spike(s): ` + $.join(", ", $.arr(STATUSES).flatMap((s) => ($.T((n = $.sum($.arr(rows).map((r) => $.lower($.strip($.get(r, "status", ""))) === s))))) ? [`${$.str(n)} ${$.str(s)}`] : []))));
  for (x of $.iter(fails)) {
    $.print("FAIL:", x);
  }
  for (x of $.iter(warns)) {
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
