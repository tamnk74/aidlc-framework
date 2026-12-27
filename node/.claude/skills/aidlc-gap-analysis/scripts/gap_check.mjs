#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-gap-analysis/scripts/gap_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, glob, os, re, sys } = $.std;
const __doc__ = `Lint a feature's Phase 1 requirements and gaps, and measure ambiguity (Phase 1 Analyze).

Usage: gap_check.mjs --root aidlc/specs/NNN-slug [--max-ambiguity 10]

Reads inception/requirements.md (FR, NFR, Open questions OQ-n, Assumptions A-n, risk IDs RK-nn),
inception/gap-analysis.md (GAP-nn) when present, and every other inception/*.md for cited IDs.
Formats: .claude/skills/aidlc-gap-analysis/references/gap-lenses.md (the risk register itself is
checked by risk_check.mjs in aidlc-risk-identification)
FAIL: no requirements; an FR with no Source; a Source citing an EX, SRC or OQ that does not exist;
      an ID (FR, NFR, US, UOW, OQ, RK, EX, SRC, TH, CON, GAP) cited in inception/ but defined nowhere,
      once the file that defines that kind exists (DEC too, once validation.md exists); a gap with an
      unknown severity or status, a route to an unknown ID, a high gap still open or unrouted, or an
      \`accepted\` gap without a name.
WARN: vague words with no number in an FR or NFR; an NFR with no number; TBD cells; ambiguity
      (open questions / requirements) at or above the target; no gap analysis yet; assumptions not
      yet validated.
Exit 1 on any FAIL. The result is evidence for Gate G1, not an approval.
`;

// shared readers
export const LEVELS = $.tuple(["low", "medium", "high"]);
export const GAP_STATUS = $.tuple(["open", "routed", "closed", "accepted"]);
export const VAGUE = [
  "fast", "quick", "quickly", "slow", "easy", "easily", "simple", "intuitive", "user-friendly", "friendly",
  "seamless", "seamlessly", "robust", "scalable", "efficient", "flexible", "secure", "reliable", "appropriate",
  "appropriately", "adequate", "reasonable", "as needed", "as appropriate", "if possible", "etc", "and/or",
  "minimal", "optimal", "modern", "better", "improved", "enhanced", "some", "several", "many", "few", "large",
  "small", "real-time", "instant", "instantly", "tbd",
];
export function blank(v) {
  return (!$.T(v) || $.in_($.strip(v), $.tuple(["-", "—", "n/a", "N/A", "none", "TBD", "?"])) || $.startswith($.strip(v), "<"));
}

/** `accepted (Lan, 2026-01-02)` names someone; bare `accepted` does not. */
export function named(status) {
  return $.bool(re.search(String.raw`accepted\s*[(:,-]\s*\w`, status, re.I));
}

export function main() {
  let r, fid, src, text, hits, gid, sev, st, route;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { required: true, help: "feature folder, number (003) or name" });
  ap.add_argument("--max-ambiguity", { type: $.float, default: $.float(10.0), help: "target in percent (default 10)" });
  const a = ap.parse_args();
  const F = S.resolve_feature(a.root, aidlc_config.specs_root());
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  const J = (...x) => os.path.join(F, "inception", ...$.arr(x));
  const req_path = J("requirements.md");
  if (!os.path.isfile(req_path)) {
    sys.exit(`${$.str(req_path)} not found: draft the requirements with aidlc-requirements-analysis first`);
  }
  const [fails, warns] = [[], []];
  const first = (r) => $.at($.list($.values(r)), 0);
  const req = S.requirements(F);
  if (!$.T(req)) {
    $.append(fails, "requirements.md has no FR or NFR rows");
  }
  const req_text = S.read(req_path);
  const fr_rows = S.table_rows(S.section(req_text, "functional requirements"), String.raw`^FR-\d+$`);
  const [srcs, exs] = [$.set($.arr(S.sources(F)).map((r) => first(r))), $.set($.arr(S.extracted(F)).map((r) => first(r)))];
  const oqs = $.set(S.question_ids(F));
  const assumptions = $.set($.arr(S.table_rows(S.section(req_text, "assumptions"), String.raw`^A-\d+$`)).map((r) => first(r)));
  const [risks, gaps] = [S.risks(F), S.gaps(F)];
  // 1. requirements text
  for (r of $.iter(fr_rows)) {
    [fid, src] = [first(r), $.get(r, "source", "")];
    if ($.in_("source", r) && $.T(blank(src))) {
      $.append(fails, `${$.str(fid)}: no Source (cite the intent, a question, or the statements it came from)`);
    }
    for (const [kind, known, where] of $.iter($.tuple([$.tuple(["ex", exs, "extracted.md"]), $.tuple(["src", srcs, "sources.md"]), $.tuple(["oq", oqs, "Open questions"])]))) {
      for (const i of $.iter(S.ids(kind, src))) {
        if (!$.in_(i, known)) {
          $.append(fails, `${$.str(fid)}: Source cites ${$.str(i)}, which is not in ${$.str(where)}`);
        }
      }
    }
  }
  for (const [rid, d] of $.iter($.items(req))) {
    text = $.at(d, "text");
    hits = VAGUE.filter((w) => $.T(re.search(`(?i)(?<![\\w-])${re.escape(w)}(?![\\w-])`, text)));
    if (hits.length > 0 && !$.T(re.search(String.raw`\d`, text))) {
      $.append(warns, `${$.str(rid)}: vague without a number (${$.join(", ", $.slice(hits, null, 4))}): ${$.str($.slice(text, null, 70))}`);
    }
    if ($.startswith(rid, "NFR") && !$.T(re.search(String.raw`\d`, text))) {
      $.append(warns, `${$.str(rid)}: no number or check to measure it against`);
    }
  }
  const tbd = $.len(re.findall(String.raw`(?i)\bTBD\b`, req_text));
  if (tbd) {
    $.append(warns, `requirements.md: ${$.str(tbd)} TBD cell(s); each is a question or an assumption`);
  }
  // 2. dangling IDs across inception/
  const defined = $.dict({
    fr: $.tuple([$.set($.arr(req).filter((k) => $.startswith(k, "FR"))), "requirements.md"]),
    nfr: $.tuple([$.set($.arr(req).filter((k) => $.startswith(k, "NFR"))), "requirements.md"]),
    us: $.tuple([$.set(S.stories(F)), "user-stories.md"]),
    uow: $.tuple([$.set(S.units(F)), "units-of-work.md"]),
    oq: $.tuple([oqs, "requirements.md"]),
    rk: $.tuple([$.set($.arr(risks).map((r) => first(r))), "requirements.md"]),
    ex: $.tuple([exs, "extracted.md"]),
    src: $.tuple([srcs, "sources.md"]),
    th: $.tuple([$.set($.arr(S.themes(F)).map((r) => first(r))), "research-synthesis.md"]),
    con: $.tuple([$.set($.arr(S.contradictions(F)).map((r) => first(r))), "research-synthesis.md"]),
    gap: $.tuple([$.set($.arr(gaps).map((r) => first(r))), "gap-analysis.md"]),
    dec: $.tuple([$.set($.arr(S.decisions(F)).map((r) => first(r))), "validation.md"]),
  });
  for (const path of $.iter($.sorted(glob.glob(J("*.md"))))) {
    text = S.read(path);
    for (const [kind, [known, home]] of $.iter($.items(defined))) {
      if (!os.path.isfile(J(home))) {
        continue;
      }
      for (const i of $.iter(S.ids(kind, text))) {
        if (!$.in_(i, known)) {
          $.append(fails, `${os.path.basename(path)} cites ${$.str(i)}, which ${$.str(home)} does not define`);
        }
      }
    }
  }
  // 4. gaps
  if (!os.path.isfile(J("gap-analysis.md"))) {
    $.append(warns, "no gap-analysis.md yet: walk the lenses with the aidlc-gap-analysis skill");
  }
  const unvalidated = S.unvalidated(F);
  if ($.T(unvalidated)) {
    $.append(warns, `assumptions not yet validated: ${$.join(", ", unvalidated)} (confirm with the owner, or keep them as accepted risks)`);
  }
  const targets = $.dict({ fr: $.at($.at(defined, "fr"), 0), nfr: $.at($.at(defined, "nfr"), 0), oq: oqs, rk: $.at($.at(defined, "rk"), 0) });
  for (r of $.iter(gaps)) {
    [gid, sev, st, route] = [first(r), $.lower($.strip($.get(r, "severity", ""))), $.lower($.strip($.get(r, "status", ""))), $.get(r, "route", "")];
    if (!$.in_(sev, LEVELS)) {
      $.append(fails, `${$.str(gid)}: severity '${$.str($.get(r, "severity", ""))}' is not low, medium or high`);
    }
    if (!$.in_($.strip($.at($.split(st, " "), 0), "("), GAP_STATUS)) {
      $.append(fails, `${$.str(gid)}: status '${$.str($.get(r, "status", ""))}' is not one of ${$.join(", ", GAP_STATUS)}`);
    } else if ($.startswith(st, "accepted") && !$.T(named(st))) {
      $.append(fails, `${$.str(gid)}: accepted, but by nobody named (R4)`);
    }
    for (const [kind, known] of $.iter($.items(targets))) {
      for (const i of $.iter(S.ids(kind, route))) {
        if (!$.in_(i, known)) {
          $.append(fails, `${$.str(gid)}: routed to ${$.str(i)}, which requirements.md does not define`);
        }
      }
    }
    for (const i of $.iter(re.findall(String.raw`(?<![\w/])A-\d+\b`, route))) {
      if (!$.in_(i, assumptions)) {
        $.append(fails, `${$.str(gid)}: routed to ${$.str(i)}, which is not in Assumptions`);
      }
    }
    if (sev === "high" && ($.startswith(st, "open") || $.T(blank(route)))) {
      $.append(fails, `${$.str(gid)}: high gap still open (${$.str($.slice($.get(r, "gap", ""), null, 60))})`);
    }
  }
  // 5. ambiguity
  const [n_req, n_oq] = [$.len(req), $.len(S.open_questions(F))];
  const amb = (n_req ? $.over($.times($.float(100.0), n_oq), n_req) : $.float(0.0));
  if (n_req && $.ge(amb, a.max_ambiguity)) {
    $.append(warns, `ambiguity ${$.fmt(amb, ".0f")}% is at or above the ${$.fmt(a.max_ambiguity, ".0f")}% target: answer questions, or record which the PO accepts as open`);
  }
  sev = (s) => $.sum($.arr(gaps).filter((r) => $.lower($.strip($.get(r, "severity", ""))) === s).map((r) => 1));
  $.print(`# Gap check (${os.path.relpath(F)})\n`);
  $.print(`${$.str($.sum($.arr(req).map((k) => $.startswith(k, "FR"))))} FR, ${$.str($.sum($.arr(req).map((k) => $.startswith(k, "NFR"))))} NFR; ${$.str($.len(assumptions))} assumptions; ${$.str($.len(gaps))} gaps (${$.str(sev("high"))} high, ${$.str(sev("medium"))} medium, ${$.str(sev("low"))} low)`);
  for (const [title, items] of $.iter($.tuple([$.tuple(["Failures", fails]), $.tuple(["Warnings", warns])]))) {
    $.print((`\n## ${$.str(title)}\n\n` + ($.join("\n", $.arr(items).map((x) => `- ${$.str(x)}`)) || "- None")));
  }
  $.print(`\nAmbiguity: ${$.str(n_oq)} open questions / ${$.str(n_req)} requirements = ${$.fmt(amb, ".0f")}% (target under ${$.fmt(a.max_ambiguity, ".0f")}%)`);
  $.print(`Result: ${(fails.length > 0 ? "FAIL" : "PASS")} (${$.str($.len(fails))} error(s), ${$.str($.len(warns))} warning(s))`);
  sys.exit((fails.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
