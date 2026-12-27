#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-requirements-brief/scripts/brief_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, os, re, sys } = $.std;
const __doc__ = `Check a feature's Requirements Brief and its stakeholder validation record (Phase 1 Analyze).

Usage: brief_check.mjs --root aidlc/specs/NNN-slug [--validation]

Brief (inception/requirements-brief.md, format in
.claude/skills/aidlc-requirements-brief/references/brief-template.md):
FAIL: no brief; no \`Status:\` line; a required section missing; a Must story or one of its acceptance
      criteria not in the brief; an open question or a risk with high likelihood or impact left out;
      an ID (FR, NFR, US, US.n, OQ, RK, DEC, TH, SRC) that the feature does not define; a Sign-off or
      \`Validated\` status with no approved G1 row in gates.md (R4).
WARN: a criterion in the brief not written as Given / When / Then; no data classification stated.
Validation (inception/validation.md, format in
.claude/skills/aidlc-stakeholder-validation/references/validation-template.md), checked in both modes:
FAIL: a decision with no decider or date; a decision citing a CON or OQ that does not exist; a
      contradiction marked decided by a decision that is not recorded.
WARN: no validation record; a read-back still pending; an open contradiction.
\`--validation\` checks only the validation record. Exit 1 on any FAIL. Evidence for Gate G1, not an approval.
`;

// shared readers
export const SECTIONS = $.tuple([
  "problem statement", "users", "scope", "acceptance criteria", "constraints", "decisions",
  "open questions", "risks", "readiness", "sign-off",
]);
export function blank(v) {
  return (!$.T(v) || $.in_($.strip(v), $.tuple(["-", "—", "n/a", "N/A", "none", "TBD", "?"])) || $.startswith($.strip(v), "<"));
}

export function check_validation(F, fails, warns) {
  let cid, r, did, conflict, st;
  const first = (r) => $.at($.list($.values(r)), 0);
  const path = os.path.join(F, "inception", "validation.md");
  if (!os.path.isfile(path)) {
    $.append(warns, "no inception/validation.md: run the human review and read-backs (aidlc-stakeholder-validation)");
    return;
  }
  const text = S.read(path);
  const cons = $.dict($.arr(S.contradictions(F)).map((r) => [first(r), r]));
  const oqs = $.set(S.question_ids(F));
  const decs = S.decisions(F);
  const dec_ids = $.set($.arr(decs).map((r) => first(r)));
  for (r of $.iter(decs)) {
    did = first(r);
    if ($.T(blank($.get(r, "decided by", "")))) {
      $.append(fails, `${$.str(did)}: no decider (R4: a named person decides)`);
    }
    if (!$.T(re.search(String.raw`\d{4}-\d{2}-\d{2}`, $.get(r, "date", "")))) {
      $.append(fails, `${$.str(did)}: no date`);
    }
    conflict = $.get(r, "conflict or question", "");
    for (const c of $.iter(S.ids("con", conflict))) {
      if (!$.in_(c, cons)) {
        $.append(fails, `${$.str(did)}: decides ${$.str(c)}, which research-synthesis.md does not define`);
      }
    }
    for (const q of $.iter(S.ids("oq", conflict))) {
      if (!$.in_(q, oqs)) {
        $.append(fails, `${$.str(did)}: decides ${$.str(q)}, which requirements.md does not define`);
      }
    }
  }
  for ([cid, r] of $.iter($.items(cons))) {
    st = $.lower($.strip($.get(r, "status", "")));
    for (const d of $.iter(S.ids("dec", $.get(r, "status", "")))) {
      if (!$.in_(d, dec_ids)) {
        $.append(fails, `${$.str(cid)}: marked decided by ${$.str(d)}, which validation.md does not record`);
      }
    }
    if ($.startswith(st, "open") || $.T(blank(st))) {
      $.append(warns, `${$.str(cid)}: contradiction still open; decide it in validation`);
    }
  }
  for (r of $.iter(S.table_rows(S.section(text, "read-backs"), String.raw`^(?!Stakeholder$)(?!:?-+:?$)\S.*`))) {
    if ($.T(re.match(String.raw`(?i)^\s*pending`, $.get(r, "reply", ""))) || $.T(blank($.get(r, "reply", "")))) {
      $.append(warns, `read-back to ${$.str($.at($.list($.values(r)), 0))} still pending`);
    }
  }
}

export function main() {
  let sid, path, text, first, heads, stories, req, d, missing, r, known, loose, signed, g1;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { required: true, help: "feature folder, number (003) or name" });
  ap.add_argument("--validation", { action: "store_true", help: "check only inception/validation.md" });
  const a = ap.parse_args();
  const F = S.resolve_feature(a.root, aidlc_config.specs_root());
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  const [fails, warns] = [[], []];
  check_validation(F, fails, warns);
  let title = "Validation check";
  if (!$.T(a.validation)) {
    title = "Requirements brief check";
    path = os.path.join(F, "inception", "requirements-brief.md");
    if (!os.path.isfile(path)) {
      sys.exit(`${path} not found: write it with the aidlc-requirements-brief skill`);
    }
    text = S.read(path);
    first = (r) => $.at($.list($.values(r)), 0);
    if (!$.T(S.has_status_line(path))) {
      $.append(fails, "no `Status:` line (Status: Draft until G1)");
    }
    heads = re.findall(String.raw`(?m)^##\s+(.+)$`, text).map((h) => $.lower($.strip(h)));
    for (const sec of $.iter(SECTIONS)) {
      if (!heads.some((h) => $.startswith(h, sec))) {
        $.append(fails, `section '## ${$.capitalize(sec)}' is missing`);
      }
    }
    [stories, req] = [S.stories(F), S.requirements(F)];
    for ([sid, d] of $.iter($.items(stories))) {
      if ($.lower($.at(d, "priority")) !== "must") {
        continue;
      }
      missing = $.arr($.at(d, "acs")).filter((ac) => !$.T(re.search(`(?<![\\w.])${re.escape(ac)}(?!\\d)`, text)));
      if (!$.T(re.search(`(?<![\\w/])${$.str(sid)}\\b`, text))) {
        $.append(fails, `${$.str(sid)} (Must) is not in the brief`);
      } else if (missing.length > 0) {
        $.append(fails, `${$.str(sid)} (Must): criteria ${$.join(", ", missing)} are not in the brief`);
      }
    }
    for (r of $.iter(S.open_questions(F))) {
      if (!$.T(re.search(`\\b${re.escape(first(r))}\\b`, text))) {
        $.append(fails, `open question ${$.str(first(r))} is not listed (an approver must see it)`);
      }
    }
    for (r of $.iter(S.risks(F))) {
      if ($.in_("high", $.tuple([$.lower($.get(r, "likelihood", "")), $.lower($.get(r, "impact", ""))])) && !$.in_(first(r), text)) {
        $.append(fails, `${$.str(first(r))} has high likelihood or impact and is not in the risk list`);
      }
    }
    known = $.dict({
      fr: $.set($.arr(req).filter((k) => $.startswith(k, "FR"))), nfr: $.set($.arr(req).filter((k) => $.startswith(k, "NFR"))),
      us: $.set(stories), ac: $.set($.arr($.values(stories)).flatMap((d) => $.list($.at(d, "acs")))),
      oq: $.set(S.question_ids(F)), rk: $.set($.arr(S.risks(F)).map((r) => first(r))),
      dec: $.set($.arr(S.decisions(F)).map((r) => first(r))), th: $.set($.arr(S.themes(F)).map((r) => first(r))),
      src: $.set($.arr(S.sources(F)).map((r) => first(r))),
    });
    for (const [kind, ids] of $.iter($.items(known))) {
      for (const i of $.iter(S.ids(kind, text))) {
        if (!$.in_(i, ids)) {
          $.append(fails, `the brief cites ${$.str(i)}, which the feature does not define`);
        }
      }
    }
    loose = $.arr(re.finditer(String.raw`(?m)^\s*\d+\.\s+(US-\d+\.\d+)\s+(.+)$`, text)).filter((m) => !$.T(re.search(String.raw`(?i)\bgiven\b.*\bwhen\b.*\bthen\b`, m.group(2)))).map((m) => m.group(1));
    if (loose.length > 0) {
      $.append(warns, `criteria not written as Given / When / Then: ${$.join(", ", $.slice(loose, null, 8))}`);
    }
    if (!$.T(re.search("(?i)classification", S.section(text, "constraints")))) {
      $.append(warns, "Constraints do not state the data classification of what the feature touches");
    }
    signed = S.section(text, "sign-off");
    g1 = $.arr(S.gate_rows(F)).some((r) => $.at(r, "gate") === "G1" && $.startswith($.at(r, "decision"), "approved"));
    if (($.T(re.search(String.raw`(?i)\b(approved|signed)\b`, $.join("\n", $.slice($.splitlines(signed), 1)))) || S.doc_state(path) === "validated") && !g1) {
      $.append(fails, "the brief records a sign-off, but gates.md has no approved G1 row (R4)");
    }
  }
  $.print(`# ${title} (${os.path.relpath(F)})`);
  for (const [t, items] of $.iter($.tuple([$.tuple(["Failures", fails]), $.tuple(["Warnings", warns])]))) {
    $.print((`\n## ${$.str(t)}\n\n` + ($.join("\n", $.arr(items).map((x) => `- ${$.str(x)}`)) || "- None")));
  }
  $.print(`\nResult: ${(fails.length > 0 ? "FAIL" : "PASS")} (${$.str($.len(fails))} error(s), ${$.str($.len(warns))} warning(s))`);
  sys.exit((fails.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
