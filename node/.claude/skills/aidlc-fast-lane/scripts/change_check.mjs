#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-fast-lane/scripts/change_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, hashlib, os, re, sys } = $.std;
const __doc__ = `Check a fast-lane change page (change.md): it is complete, small and low-risk enough, and approved as it now reads.

Usage: change_check.mjs --root NNN [--require-approved] [--base main] [--repo .]

FAIL: a section missing, empty or still the template's; no criterion, more than five, one not in Given/When/Then form or
      with a level other than unit, int, contract or e2e; a file with no tier, or below its tier; a Tier 3 file; more files than
      [develop] fast_max_files (10); a \`Fits the fast lane\` line missing or not ticked; \`Flag: none\` without a reason; no Agent line.
      --require-approved: no approved G1 and G2 row by a named person, or the page changed after it was approved (the rows
      hold the page's fingerprint: \`page <12 hex digits>\`).
      --base: a changed code file that is not on the page, or is Tier 3; a commit that changes code dated before the first approval.
A FAIL about the lane's limits means the change belongs in the feature lane, not that the limit should move (R8).
Exit 1 on any FAIL. Evidence for G1 and G2 together, and again for G3.
`;

// shared readers
export const SECTIONS = $.tuple(["Story", "Acceptance criteria", "Files", "Approach", "Fits the fast lane", "Risk tier", "Flag", "Rollback", "Assumptions", "Agent"]);
export const FITS = 4;
export const PLACEHOLDER = re.compile(String.raw`<(what the user can do|who|what|outcome|the highest tier|why it ships whole|model id)\b[^>\n]*>|\| \.\.\. \||Given \.\.\. When`);
export const LEAVE = "it belongs in the feature lane";
/** The page without its comments and its Status line: what a person approves. */
export function bare(text) {
  text = re.sub("(?s)<!--.*?-->", "", text);
  return $.join("\n", $.splitlines(text).filter((ln) => $.strip(ln) && !$.T(re.match("(?i)^Status:", ln))).map((ln) => $.rstrip(ln)));
}

export function fingerprint(text) {
  return $.slice(hashlib.sha256($.encode(bare(text))).hexdigest(), null, 12);
}

/** (date of the first approval, last approver, fingerprint they approved), or (None, why, None).
 * The last decisions say whether the page is approved; the first date says whether code came before any approval. */
export function approval(F, gate_log) {
  let g, r, early, who;
  const rows = S.gates(F, gate_log);
  const last = $.dict($.arr($.tuple(["G1", "G2"])).map((g) => [g, $.slice($.arr(rows).filter((r) => $.eq($.at(r, "gate"), g)), -1)]));
  for ([g, r] of $.iter($.items(last))) {
    if (!$.T(r) || !$.startswith($.at($.at(r, 0), "decision"), "approved")) {
      early = $.and(r, () => $.eq($.at($.at(r, 0), "decision"), S.IN_ADVANCE));
      return $.tuple([
        null, (`no approved ${$.str(g)} row in ${$.str(gate_log)}: ` + ($.T(early) ? "it was given in advance, which strict mode does not accept (R4)" : "one person approves the page for both, before any code (R1, R4)")), null,
      ]);
    }
    who = $.strip($.get($.at(r, 0), "approver", ""));
    if (!who || $.startswith(who, "<") || $.T(D.is_ai(who))) {
      return $.tuple([null, `${$.str(g)} is approved by '${who}', not by a named person (R4)`, null]);
    }
  }
  const marks = $.dict($.arr($.items(last)).map(([g, r]) => [g, $.at($.or(re.search(String.raw`\bpage ([0-9a-f]{12})\b`, $.get($.at(r, 0), "evidence", "")), () => [null, ""]), 1)]));
  if (!$.T($.at(marks, "G2")) || !$.eq($.at(marks, "G1"), $.at(marks, "G2"))) {
    return $.tuple([null, "the G1 and G2 rows do not both name the page they approve (`page <fingerprint>` in Evidence)", null]);
  }
  const first = $.min($.arr(rows).filter((r) => $.at(r, "gate") === "G2" && $.startswith($.at(r, "decision"), "approved")).map((r) => $.get(r, "date", "")));
  return $.tuple([first, $.get($.at($.at(last, "G2"), 0), "approver", ""), $.at(marks, "G2")]);
}

export function main() {
  let line, b, f, r, need, got, mark, who, own, p;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { required: true, help: "feature folder, number (003) or name" });
  ap.add_argument("--require-approved", { action: "store_true" });
  ap.add_argument("--base", { default: null });
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const st = D.settings(cfg);
  const repo = $.or(a.repo, () => $.get(cfg, "_repo_root", "."));
  const F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg));
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  if (!$.T(D.is_fast(F))) {
    sys.exit(`${os.path.relpath(F)} has no change.md: it is not in the fast lane`);
  }
  const text = S.read(D.change_path(F));
  const [fails, warns] = [[], []];
  const body = $.dict();
  for (const s of $.iter(SECTIONS)) {
    b = D.h2(text, s);
    $.put(body, s, $.strip(re.sub("(?s)<!--.*?-->", "", $.or(b, () => ""))));
    if (b == null) {
      $.append(fails, `no \`## ${$.str(s)}\` section`);
    } else if (!$.T($.at(body, s))) {
      $.append(fails, `\`## ${$.str(s)}\` is empty`);
    } else if ($.T($.search(PLACEHOLDER, $.at(body, s)))) {
      $.append(fails, `\`## ${$.str(s)}\` still holds the template's text`);
    }
  }
  if ($.T($.search(PLACEHOLDER, ($.T(text) ? $.at($.splitlines(text), 0) : "")))) {
    $.append(fails, "the title still holds the template's text");
  }
  const page = D.ticket(F, D.FAST_TASK);
  const crit = $.at(page, "criteria");
  if (!$.T(crit)) {
    $.append(fails, "the Acceptance criteria table has no US-001.n rows");
  }
  if ($.len(crit) > 5) {
    $.append(fails, `${$.str($.len(crit))} criteria, over the fast lane's five: ${LEAVE}`);
  }
  for (const [cid, c] of $.iter($.items(crit))) {
    if (!$.T(re.search(String.raw`(?i)\bgiven\b.*\bwhen\b.*\bthen\b`, $.at(c, "text")))) {
      $.append(fails, `${$.str(cid)} is not in Given / When / Then form`);
    }
    if (!$.in_($.at(c, "level"), D.LEVELS)) {
      $.append(fails, `${$.str(cid)}: level '${$.str($.at(c, "level"))}' is not unit, int, contract or e2e`);
    }
  }
  const rows = D.tier_rows(repo);
  const files = $.dict($.arr(S.table_rows($.at(body, "Files"), D.FILE_CELL)).map((r) => [$.strip($.get(r, "file", ""), "` "), r]));
  if ($.T($.at(body, "Files")) && !$.T(files)) {
    $.append(fails, "the Files table has no rows");
  }
  if ($.gt($.len(files), $.int($.at(st, "fast_max_files")))) {
    $.append(fails, `${$.str($.len(files))} files, over [develop] fast_max_files = ${$.str($.at(st, "fast_max_files"))}: ${LEAVE}`);
  }
  for ([f, r] of $.iter($.items(files))) {
    [need, got] = [D.tier_of(f, rows), $.strip($.get(r, "tier", ""))];
    if ($.ge(need, 3)) {
      $.append(fails, `${$.str(f)} is Tier 3 (${$.str(D.tier_reason(f, rows))}): ${LEAVE}, with a threat model and a line-by-line review`);
    } else if (!$.isdigit(got) || $.lt($.int(got), need)) {
      $.append(fails, `${$.str(f)}: Tier ${(got || "?")} on the page, Tier ${$.str(need)} in risk-tiers.md (${$.str(D.tier_reason(f, rows))})`);
    }
  }
  if ($.T(files) && !($.arr(files).some((f) => $.T(D.is_test(f))))) {
    $.append(warns, "no test file on the page");
  }
  const ticks = re.findall(String.raw`(?m)^\s*- \[([ xX])\]\s*(.+)$`, $.at(body, "Fits the fast lane"));
  for ([mark, line] of $.iter(ticks)) {
    if (mark === " ") {
      $.append(fails, `not ticked: ${$.strip(line)}: ${LEAVE} unless it is true`);
    }
  }
  if ($.len(ticks) < FITS) {
    $.append(fails, `\`## Fits the fast lane\` has ${$.str($.len(ticks))} of its ${$.str(FITS)} lines: keep them all`);
  }
  if (!$.T($.at(page, "tier"))) {
    $.append(fails, "Risk tier has no `Tier: 1|2` line");
  } else if ($.T(files) && $.lt($.at(page, "tier"), $.max($.arr(files).map((f) => D.tier_of(f, rows))))) {
    $.append(fails, `declared Tier ${$.str($.at(page, "tier"))}, but its files make it Tier ${$.str($.max($.arr(files).map((f) => D.tier_of(f, rows))))}`);
  }
  if (!$.T($.at(page, "flag")) || $.T(re.match(String.raw`(?i)none\b(?!\s*[:,-]\s*\S)`, $.at(page, "flag")))) {
    $.append(fails, "Flag: name one, or `none: <why it ships whole>`");
  }
  if (!$.T(D.field($.at(body, "Agent"), "Agent"))) {
    $.append(fails, "no `Agent:` line");
  }
  let [now, date] = [fingerprint(text), null];
  if ($.T(a.require_approved)) {
    [date, who, mark] = $.unpack(approval(F, $.at($.at(cfg, "specs"), "gate_log")), 3);
    if (!$.T(date)) {
      $.append(fails, who);
    } else if (!$.eq(mark, now)) {
      $.append(fails, `the page changed after ${$.str(who)} approved it (approved ${$.str(mark)}, now ${$.str(now)}): show what changed and ask again`);
    }
  }
  if ($.T(a.base) && $.T(D.is_git(repo))) {
    own = D.ticket_change(repo, a.base, F, D.FAST_TASK, cfg);
    for (p of $.iter($.sorted($.arr($.at(own, "files")).filter((p) => $.T(D.is_code(p)))))) {
      if ($.ge(D.tier_of(p, rows), 3)) {
        $.append(fails, `${$.str(p)} (Tier 3) changed: ${LEAVE}`);
      } else if (!$.in_(p, files)) {
        $.append(fails, `${$.str(p)} changed but is not on the page: take it out, or add it and ask for approval again`);
      }
    }
    for (const c of $.iter(($.T(date) ? $.at(own, "commits") : []))) {
      if ($.lt($.at(c, "date"), date) && $.split(D.git(repo, "show", "--name-only", "--format=", $.at(c, "sha"))).some((p) => $.T(D.is_code(p)))) {
        $.append(fails, `commit ${$.str($.at(c, "sha"))} (${$.str($.at(c, "date"))}) changes code before the approval on ${$.str(date)}`);
      }
    }
  }
  $.print(`${os.path.relpath(D.change_path(F))}: ${$.str($.len(crit))} criteria, ${$.str($.len(files))} file(s), Tier ${$.str($.or($.at(page, "tier"), () => "?"))}, page ${$.str(now)}`);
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
