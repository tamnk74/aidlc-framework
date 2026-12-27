#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-requirements-extraction/scripts/source_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, glob, os, re, sys } = $.std;
const __doc__ = `Check a feature's source register, extracted statements and research synthesis (Phase 1 Analyze).

Usage: source_check.mjs --root aidlc/specs/NNN-slug

Reads inception/sources.md (SRC-nn), inception/extracted.md (EX-nnn) and, when present,
inception/research-synthesis.md (TH-n themes, CON-n contradictions). Formats:
.claude/skills/aidlc-requirements-extraction/references/templates.md
FAIL: duplicate IDs; a source with an unknown type or classification; a statement with no source or
      an unknown one; an unknown kind, stated, priority or confidence value; an implicit statement
      that names no explicit statement it follows from; a \`Used by\` ID the requirements do not define; a theme citing an unknown statement or
      claiming more strength than its distinct sources support; a contradiction with no owner;
      anything that looks like a secret or credential in these files or in inception/sources/.
WARN: a source no statement cites; a restricted source (it must not be read by a tool: register the
      redacted version); statements still \`pending\` once requirements exist; a need or requirement
      used by nothing; a \`low\` confidence or unconfirmed implicit statement used as an FR; a conflict
      question still pending; an open contradiction.
Exit 1 on any FAIL. The result is evidence for Gate G1, not an approval.
`;

// shared readers
export const KINDS = $.tuple([
  "need", "requirement", "constraint", "pain", "decision", "metric", "risk", "question",
  "out-of-scope", "assumption",
]);
export const CONFIDENCE = $.tuple(["high", "medium", "low"]);
export const PRIORITY = $.tuple(["must", "should", "could", "?"]);
export const TYPES = $.tuple([
  "conversation", "email", "notes", "chat", "document", "ticket", "support", "readme", "code",
  "knowledge-hub", "incident", "defect", "feedback", "monitoring", "constraint", "research", "competitor",
  "market", "other",
]);
export const CLASSES = $.tuple(["public", "internal", "confidential", "restricted"]);
export const STRENGTH = $.dict({ strong: 3, moderate: 2, weak: 1, hypothesis: 0 });
export const SECRETS = [
  $.tuple(["-----BEGIN [A-Z ]*PRIVATE KEY-----", "a private key"]),
  $.tuple([String.raw`\bAKIA[0-9A-Z]{16}\b`, "an AWS access key"]),
  $.tuple([String.raw`\bAIza[0-9A-Za-z_-]{35}\b`, "a Google API key"]),
  $.tuple([String.raw`\bgh[pousr]_[A-Za-z0-9]{30,}\b`, "a GitHub token"]),
  $.tuple([String.raw`\bxox[abprs]-[A-Za-z0-9-]{10,}`, "a Slack token"]),
  $.tuple([String.raw`\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}`, "a JWT"]),
  $.tuple([
    String.raw`(?i)\b(password|passwd|pwd|secret|token|api[_-]?key|client[_-]?secret)\b\s*[:=]\s*(?!\[redacted\])[\"']?[^\s\"'|]{8,}`,
    "a credential assignment",
  ]),
];
export function blank(v) {
  return (!$.T(v) || $.in_($.strip(v), $.tuple(["-", "—", "n/a", "N/A", "none", "TBD", "?"])) || $.startswith($.strip(v), "<"));
}

/** IDs a `Used by` cell may point at, from the requirements. */
export function defined_ids(F) {
  const req = S.requirements(F);
  const text = S.read(os.path.join(F, "inception", "requirements.md"));
  const assumptions = $.arr(S.table_rows(S.section(text, "assumptions"), String.raw`^A-\d+$`)).map((r) => $.at($.list($.values(r)), 0));
  return $.bitor($.bitor($.bitor($.set(req), $.set(S.question_ids(F))), $.set($.arr(S.risks(F)).map((r) => $.at($.list($.values(r)), 0)))), $.set(assumptions));
}

export function main() {
  let line, seen, r, sid, typ, cls, eid, kind, conf, cites, c, stated, prio, used, why, tid, ev, e, distinct, strength, cid, status, decs, n;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { required: true, help: "feature folder, number (003) or name" });
  const a = ap.parse_args();
  const F = S.resolve_feature(a.root, aidlc_config.specs_root());
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  const J = (...x) => os.path.join(F, "inception", ...$.arr(x));
  if (!os.path.isfile(J("sources.md"))) {
    sys.exit(`${$.str(J("sources.md"))} not found: register the sources with the aidlc-requirements-extraction skill`);
  }
  const [fails, warns] = [[], []];
  const [srcs, exs, ths, cons] = [S.sources(F), S.extracted(F), S.themes(F), S.contradictions(F)];
  const first = (r) => $.at($.list($.values(r)), 0);
  for (const [label, rows] of $.iter($.tuple([$.tuple(["source", srcs]), $.tuple(["statement", exs]), $.tuple(["theme", ths]), $.tuple(["contradiction", cons])]))) {
    seen = $.set();
    for (r of $.iter(rows)) {
      if ($.in_(first(r), seen)) {
        $.append(fails, `${$.str(first(r))}: duplicate ${$.str(label)} ID`);
      }
      $.add(seen, first(r));
    }
  }
  const src_ids = $.set($.arr(srcs).map((r) => first(r)));
  for (r of $.iter(srcs)) {
    [sid, typ] = [first(r), $.lower($.strip($.get(r, "type", "")))];
    cls = $.lower($.strip($.or($.get(r, "classification"), () => $.or($.get(r, "sensitivity"), () => ""))));
    if (!$.in_(typ, TYPES)) {
      $.append(fails, `${$.str(sid)}: type '${$.str($.get(r, "type", ""))}' is not one of ${$.join(", ", TYPES)}`);
    }
    if (!$.in_(cls, CLASSES)) {
      $.append(fails, `${$.str(sid)}: classification '${cls}' is not public, internal, confidential or restricted (classify a source before a tool reads it)`);
    } else if (cls === "restricted") {
      $.append(warns, `${$.str(sid)}: restricted; no tool may read it, so cite only a redacted copy or the owner's summary`);
    }
  }
  const ex_by_id = $.dict($.arr(exs).map((r) => [first(r), r]));
  const has_req = os.path.isfile(J("requirements.md"));
  const known = (has_req ? defined_ids(F) : $.set());
  let cited_src = $.set();
  for (r of $.iter(exs)) {
    [eid, kind, conf] = [first(r), $.lower($.strip($.get(r, "kind", ""))), $.lower($.strip($.get(r, "confidence", "")))];
    cites = S.ids("src", $.get(r, "source", ""));
    cited_src = $.ior(cited_src, $.set(cites));
    if (!$.T(cites)) {
      $.append(fails, `${$.str(eid)}: cites no source (Source needs an SRC-nn)`);
    }
    for (c of $.iter(cites)) {
      if (!$.in_(c, src_ids)) {
        $.append(fails, `${$.str(eid)}: cites ${$.str(c)}, which is not in sources.md`);
      }
    }
    if (!$.in_(kind, KINDS)) {
      $.append(fails, `${$.str(eid)}: kind '${$.str($.get(r, "kind", ""))}' is not one of ${$.join(", ", KINDS)}`);
    }
    if (!$.in_(conf, CONFIDENCE)) {
      $.append(fails, `${$.str(eid)}: confidence '${$.str($.get(r, "confidence", ""))}' is not high, medium or low`);
    }
    stated = $.lower($.strip($.get(r, "stated", "explicit")));
    if (!$.startswith(stated, $.tuple(["explicit", "implicit"]))) {
      $.append(fails, `${$.str(eid)}: stated '${$.str($.get(r, "stated", ""))}' is not explicit or implicit`);
    } else if ($.startswith(stated, "implicit") && !$.T($.arr(S.ids("ex", $.get(r, "stated", ""))).filter((x) => $.in_(x, ex_by_id) && !$.eq(x, eid)))) {
      $.append(fails, `${$.str(eid)}: implicit, but it names no explicit statement it follows from (implicit (from EX-nnn))`);
    }
    prio = $.lower($.strip($.get(r, "priority", "?")));
    if (!$.in_(prio, PRIORITY)) {
      $.append(fails, `${$.str(eid)}: priority '${$.str($.get(r, "priority", ""))}' is not Must, Should, Could or ?`);
    }
    used = $.strip($.get(r, "used by", ""));
    if (has_req) {
      for (const i of $.iter($.plus($.plus($.plus($.plus(S.ids("fr", used), S.ids("nfr", used)), S.ids("oq", used)), S.ids("rk", used)), re.findall(String.raw`(?<![\w/])A-\d+\b`, used)))) {
        if (!$.in_(i, known)) {
          $.append(fails, `${$.str(eid)}: used by ${$.str(i)}, which requirements.md does not define`);
        }
      }
      for (const d of $.iter(S.ids("ex", used))) {
        if (!$.in_(d, ex_by_id) || $.eq(d, eid)) {
          $.append(fails, `${$.str(eid)}: duplicate of ${$.str(d)}, which is not another statement`);
        }
      }
      if ($.T(blank(used)) || $.lower(used) === "pending") {
        $.append(warns, `${$.str(eid)}: still pending; give it an FR, NFR, OQ or RK, or say out of scope or rejected`);
      } else if ($.in_(kind, $.tuple(["need", "requirement"])) && !$.T(re.search(String.raw`(?i)\b(FR|NFR|OQ|US)-\d|out of scope|rejected|duplicate`, used))) {
        $.append(warns, `${$.str(eid)}: a ${kind} used by nothing that delivers it (${$.str(used)})`);
      }
      if ((conf === "low" || $.startswith(stated, "implicit")) && $.T(S.ids("fr", used))) {
        why = (conf === "low" ? "low confidence" : "implicit");
        $.append(warns, `${$.str(eid)}: ${why}, yet it is the source of ${$.join(", ", S.ids("fr", used))}; have the person confirm it`);
      }
    }
    if (kind === "question" && $.in_("conflict", $.lower($.get(r, "statement", ""))) && ($.T(blank(used)) || $.lower(used) === "pending")) {
      $.append(warns, `${$.str(eid)}: conflict not yet routed to a question or decision (${$.str($.slice($.get(r, "statement", ""), null, 60))})`);
    }
  }
  for (sid of $.iter($.sorted($.minus(src_ids, cited_src)))) {
    $.append(warns, `${$.str(sid)}: no statement cites it (extract from it, or note why it yielded nothing)`);
  }
  for (r of $.iter(ths)) {
    [tid, ev] = [first(r), S.ids("ex", $.get(r, "evidence", ""))];
    if (!$.T(ev)) {
      $.append(fails, `${$.str(tid)}: cites no statement as evidence`);
    }
    for (e of $.iter(ev)) {
      if (!$.in_(e, ex_by_id)) {
        $.append(fails, `${$.str(tid)}: evidence ${$.str(e)} is not in extracted.md`);
      }
    }
    distinct = $.set($.arr(ev).filter((e) => $.in_(e, ex_by_id)).flatMap((e) => $.list(S.ids("src", $.get($.at(ex_by_id, e), "source", "")))));
    strength = $.lower($.strip($.get(r, "strength", "")));
    if (!$.in_(strength, STRENGTH)) {
      $.append(fails, `${$.str(tid)}: strength '${$.str($.get(r, "strength", ""))}' is not one of ${$.join(", ", STRENGTH)}`);
    } else if ($.lt($.len(distinct), $.at(STRENGTH, strength))) {
      $.append(fails, `${$.str(tid)}: called ${strength}, but its statements come from ${$.str($.len(distinct))} source(s) (needs ${$.str($.at(STRENGTH, strength))})`);
    }
  }
  const decisions = $.set($.arr(S.decisions(F)).map((r) => first(r)));
  for (r of $.iter(cons)) {
    [cid, status] = [first(r), $.lower($.strip($.get(r, "status", "")))];
    if ($.T(blank($.get(r, "owner to decide", "")))) {
      $.append(fails, `${$.str(cid)}: no owner to decide it (R10: a question has an owner)`);
    }
    decs = S.ids("dec", $.get(r, "status", ""));
    if ($.T(decs)) {
      for (const d of $.iter(decs)) {
        if (!$.in_(d, decisions)) {
          $.append(fails, `${$.str(cid)}: decided by ${$.str(d)}, which validation.md does not record`);
        }
      }
    } else if ($.startswith(status, "open") || $.T(blank(status))) {
      $.append(warns, `${$.str(cid)}: contradiction still open (${$.str($.get(r, "topic", ""))})`);
    }
  }
  const files = $.plus($.arr($.tuple(["sources.md", "extracted.md", "research-synthesis.md"])).map((n) => J(n)), glob.glob(J("sources", "**", "*"), { recursive: true }));
  for (const path of $.iter(files)) {
    if (!os.path.isfile(path)) {
      continue;
    }
    for ([n, line] of $.iter($.enumerate($.splitlines(S.read(path)), 1))) {
      for (const [pat, what] of $.iter(SECRETS)) {
        if ($.T(re.search(pat, line))) {
          $.append(fails, `${os.path.relpath(path, F)} line ${$.str(n)}: looks like ${$.str(what)}; replace it with [redacted]`);
        }
      }
    }
  }
  const count = (k) => $.sum($.arr(exs).filter((r) => $.lower($.strip($.get(r, "kind", ""))) === k).map((r) => 1));
  used = $.sum($.arr(exs).filter((r) => !$.T(blank($.get(r, "used by", ""))) && $.lower($.strip($.get(r, "used by", ""))) !== "pending").map((r) => 1));
  $.print(`# Source check (${os.path.relpath(F)})\n`);
  $.print((((`${$.str($.len(srcs))} sources, ${$.str($.len(exs))} statements (` + $.join(", ", $.arr(KINDS).filter((k) => $.T(count(k))).map((k) => `${$.str(count(k))} ${$.str(k)}`))) + ")") + (os.path.isfile(J("research-synthesis.md")) ? `; ${$.str($.len(ths))} themes, ${$.str($.len(cons))} contradictions` : "")));
  for (const [title, items] of $.iter($.tuple([$.tuple(["Failures", fails]), $.tuple(["Warnings", warns])]))) {
    $.print((`\n## ${$.str(title)}\n\n` + ($.join("\n", $.arr(items).map((x) => `- ${$.str(x)}`)) || "- None")));
  }
  $.print(`\nStatements used: ${$.str(used)}/${$.str($.len(exs))}`);
  $.print(`Result: ${(fails.length > 0 ? "FAIL" : "PASS")} (${$.str($.len(fails))} error(s), ${$.str($.len(warns))} warning(s))`);
  sys.exit((fails.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
