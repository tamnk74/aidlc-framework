#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-risk-identification/scripts/risk_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, os, re, sys } = $.std;
const __doc__ = `Check a feature's risk register and rank it (Phase 1 Analyze).

Usage: risk_check.mjs --root aidlc/specs/NNN-slug [--top 5]

Reads the RK-nn rows of the Risks section of inception/requirements.md. Columns: ID, Risk,
Category (optional), Likelihood, Impact, Mitigation, Owner, Status, Rests on (optional).
Format: .claude/skills/aidlc-risk-identification/references/risk-catalog.md
FAIL: duplicate IDs; an unknown category, likelihood, impact or status; no owner; no mitigation when
      likelihood or impact is high; \`accepted\` without a name (R4); a \`Rests on\` or mitigation citing
      an FR, NFR, US, OQ, EX, CON or TH that the feature does not define.
WARN: no register yet; an open blocker; a high x high risk still open.
Prints the register ranked by likelihood x impact and the top N. Exit 1 on any FAIL.
The result is evidence for Gate G1, not an approval.
`;

// shared readers
export const SCORE = $.dict({ low: 1, medium: 2, high: 3 });
export const STATUS = $.tuple(["open", "mitigated", "accepted", "closed"]);
export const CATEGORIES = $.tuple(["technical", "dependency", "blocker", "security", "compliance", "operational", "schedule", "people"]);
export function blank(v) {
  return (!$.T(v) || $.in_($.strip(v), $.tuple(["-", "—", "n/a", "N/A", "none", "TBD", "?"])) || $.startswith($.strip(v), "<"));
}

export function main() {
  let n, score, r, rid, lk, im, st, cat, cited;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { required: true, help: "feature folder, number (003) or name" });
  ap.add_argument("--top", { type: $.int, default: 5 });
  const a = ap.parse_args();
  const F = S.resolve_feature(a.root, aidlc_config.specs_root());
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  if (!os.path.isfile(os.path.join(F, "inception", "requirements.md"))) {
    sys.exit("inception/requirements.md not found: draft the requirements with aidlc-requirements-analysis first");
  }
  const first = (r) => $.at($.list($.values(r)), 0);
  const [rows, fails, warns, seen] = [S.risks(F), [], [], $.set()];
  const req = S.requirements(F);
  const known = $.dict({
    fr: $.set($.arr(req).filter((k) => $.startswith(k, "FR"))), nfr: $.set($.arr(req).filter((k) => $.startswith(k, "NFR"))),
    us: $.set(S.stories(F)), oq: $.set(S.question_ids(F)), ex: $.set($.arr(S.extracted(F)).map((r) => first(r))),
    con: $.set($.arr(S.contradictions(F)).map((r) => first(r))), th: $.set($.arr(S.themes(F)).map((r) => first(r))),
  });
  if (!$.T(rows)) {
    $.append(warns, "no risk register yet (Risks section of requirements.md, rows RK-nn)");
  }
  const ranked = [];
  for (r of $.iter(rows)) {
    rid = first(r);
    if ($.in_(rid, seen)) {
      $.append(fails, `${$.str(rid)}: duplicate ID`);
    }
    $.add(seen, rid);
    [lk, im] = [$.lower($.strip($.get(r, "likelihood", ""))), $.lower($.strip($.get(r, "impact", "")))];
    [st, cat] = [$.lower($.strip($.get(r, "status", ""))), $.lower($.strip($.get(r, "category", "")))];
    for (const [col, v] of $.iter($.tuple([$.tuple(["likelihood", lk]), $.tuple(["impact", im])]))) {
      if (!$.in_(v, SCORE)) {
        $.append(fails, `${$.str(rid)}: ${$.str(col)} '${$.str(v)}' is not low, medium or high`);
      }
    }
    if ($.in_("category", r) && !$.in_(cat, CATEGORIES)) {
      $.append(fails, `${$.str(rid)}: category '${$.str($.get(r, "category", ""))}' is not one of ${$.join(", ", CATEGORIES)}`);
    }
    if ($.T(blank($.get(r, "owner", "")))) {
      $.append(fails, `${$.str(rid)}: no owner`);
    }
    if ($.in_("high", $.tuple([lk, im])) && $.T(blank($.get(r, "mitigation", "")))) {
      $.append(fails, `${$.str(rid)}: ${(lk === "high" ? "likelihood" : "impact")} is high, but there is no mitigation`);
    }
    if (!$.in_($.strip($.at($.split(st, " "), 0), "("), STATUS)) {
      $.append(fails, `${$.str(rid)}: status '${$.str($.get(r, "status", ""))}' is not one of ${$.join(", ", STATUS)}`);
    } else if ($.startswith(st, "accepted") && !$.T(re.search(String.raw`accepted\s*[(:,-]\s*\w`, st))) {
      $.append(fails, `${$.str(rid)}: accepted, but by nobody named (R4)`);
    }
    cited = $.plus($.plus($.get(r, "rests on", ""), " "), $.get(r, "mitigation", ""));
    for (const [kind, ids] of $.iter($.items(known))) {
      for (const i of $.iter(S.ids(kind, cited))) {
        if (!$.in_(i, ids)) {
          $.append(fails, `${$.str(rid)}: cites ${$.str(i)}, which this feature does not define`);
        }
      }
    }
    if (cat === "blocker" && $.startswith(st, "open")) {
      $.append(warns, `${$.str(rid)}: open blocker (${$.str($.get(r, "owner", "?"))} can unblock it): ${$.str($.slice($.get(r, "risk", ""), null, 60))}`);
    }
    if ((lk === im && im === "high") && $.startswith(st, "open")) {
      $.append(warns, `${$.str(rid)}: high likelihood and high impact, still open`);
    }
    $.append(ranked, $.tuple([$.times($.get(SCORE, lk, 0), $.get(SCORE, im, 0)), rid, r]));
  }
  $.sort(ranked, { key: (x) => $.tuple([$.neg($.at(x, 0)), $.at(x, 1)]) });
  $.print(`# Risk check (${os.path.relpath(F)})\n`);
  const by = (c) => $.sum(ranked.filter(([, _, r]) => $.lower($.strip($.get(r, "category", ""))) === c).map(([, _, r]) => 1));
  $.print((`${$.str($.len(rows))} risks` + ($.arr(CATEGORIES).some((c) => $.T(by(c))) ? (": " + $.join(", ", $.arr(CATEGORIES).filter((c) => $.T(by(c))).map((c) => `${$.str(by(c))} ${$.str(c)}`))) : "")));
  if (ranked.length > 0) {
    $.print(`
## Top ${$.str($.min(a.top, $.len(ranked)))}

| Rank | ID | Score | Risk | Mitigation | Owner | Status |
|---|---|---|---|---|---|---|`);
    for ([n, [score, rid, r]] of $.iter($.enumerate($.slice(ranked, null, a.top), 1))) {
      $.print(`| ${$.str(n)} | ${$.str(rid)} | ${$.str(score)} | ${$.str($.slice($.get(r, "risk", ""), null, 80))} | ${$.str($.slice($.get(r, "mitigation", ""), null, 60))} | ${$.str($.get(r, "owner", ""))} | ${$.str($.get(r, "status", ""))} |`);
    }
  }
  for (const [title, items] of $.iter($.tuple([$.tuple(["Failures", fails]), $.tuple(["Warnings", warns])]))) {
    $.print((`\n## ${$.str(title)}\n\n` + ($.join("\n", $.arr(items).map((x) => `- ${$.str(x)}`)) || "- None")));
  }
  $.print(`\nResult: ${(fails.length > 0 ? "FAIL" : "PASS")} (${$.str($.len(fails))} error(s), ${$.str($.len(warns))} warning(s))`);
  sys.exit((fails.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
