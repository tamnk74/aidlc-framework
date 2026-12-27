#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-product-requirements/scripts/product_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as P from "../../aidlc-workflow-status/scripts/aidlc_product.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, datetime, os, re, sys } = $.std;
const __doc__ = `Check the product documents above the features: market research, PRD, epics and roadmap (Phase 1 Analyze, product level).

Usage: product_check.mjs [--root <initiative>] [--only research|prd|epics|roadmap]

Without --root it checks every initiative in aidlc/product/ and the roadmap. Formats: the references/ folder of
aidlc-market-research, aidlc-product-requirements, aidlc-epic-breakdown and aidlc-roadmap-priorities.
All:      FAIL on a missing or empty section, template text left in, a \`Status:\` that is neither Draft nor \`Approved by
          <person> on <date>\`, an ID used twice, an ID that nothing defines, a question or assumption with no owner.
Research: FAIL on a source with no link or no date read, a finding with no source, a company's own claim called a fact,
          high confidence on fewer than two sources, a market figure with no working. WARN on old or undated sources.
PRD:      FAIL on an objective with no metric, no number in its target or no date, a capability that serves no objective
          or cites no evidence, an objective no capability serves, a first release that names no capability.
Epics:    FAIL on an epic with no outcome, no \`Done when\` or no story, a Must capability no epic serves, a dependency
          that is unknown or circular, an order that leaves one out or breaks a dependency, a feature folder that does not
          exist, and a feature that cites an epic or story this file does not have, or that its epic does not name. WARN on an
          epic of one story or too many, a story that is too big, one that names a layer of the system, one its feature never cites.
Roadmap:  FAIL on a wrong score, a higher place than a better score with no reason, an epic placed before one it depends on.
Nothing to read is a FAIL. Exit 1 on any FAIL. A PASS is evidence for the Product Owner, never an approval (R4).
`;

// shared readers
export const SECTIONS = $.dict({
  research: $.tuple(["research questions", "sources", "findings", "market size", "competitors", "assumptions", "not find", "recommendation"]),
  prd: $.tuple([
    "problem", "users", "objectives", "capabilities", "first release", "out of scope", "constraints", "assumptions",
    "open questions",
  ]),
});
export const HOME = $.dict({
  SRC: $.tuple(["sources", $.tuple(["research", "prd"])]), MF: $.tuple(["findings", $.tuple(["research"])]), OBJ: $.tuple(["objectives", $.tuple(["prd"])]),
  CAP: $.tuple(["capabilities", $.tuple(["prd"])]), A: $.tuple(["assumptions", $.tuple(["research", "prd", "epics"])]),
  OQ: $.tuple(["open questions", $.tuple(["prd", "epics"])]),
});
export const KINDS = $.tuple(["official", "research", "press", "vendor", "listing", "review", "interview", "internal"]);
export const DATED = $.tuple(["official", "research", "press"]);  // the others are live pages or conversations: the date read is what counts
export const INTERESTED = $.tuple(["vendor"]);
export const BASIS = $.tuple(["fact", "claim", "estimate", "inference"]);
export const PRIORITY = $.tuple(["must", "should", "could"]);
export const OLD_DAYS = 730;
export const IMPACT = $.tuple([3, 2, 1, 0.5, 0.25]);
export const CONFIDENCE = $.tuple([100, 80, 50]);
export const HORIZON = $.tuple(["now", "next", "later"]);
export const MAX_STORIES = 8;
export const AS_A = re.compile("(?i)^as an? .+ i want .+ so (that )?.+");
export const LAYER = re.compile(String.raw`(?i)\b(back-?end|front-?end|database|schema|apis?|infrastructure|set-?up|refactor\w*|testing|integration layer|ui)\b`);
export const TEMPLATE_TEXT = re.compile(String.raw`(?<![\w<])<(?!/|https?:|(?:a|img|details|summary|table|tr|td|th|div|span|br|p|b|i|em|strong|code|sub|sup)\b)[A-Za-z][^<>@\n]*>`);
export function blank(v) {
  return (!$.T(v) || $.in_($.lower($.strip(v)), $.tuple(["-", "—", "n/a", "none", "tbd", "?", "pending"])) || $.startswith($.strip(v), "<"));
}

export function number(v) {
  try {
    return $.float(re.sub(String.raw`[,\s_%x×]`, "", $.or(v, () => "")));
  } catch ($$e) {
    if ($.is_error($$e, $.ValueError)) {
      return null;
    } else {
      throw $$e;
    }
  }
}

/** A date from `2026-03-14`, `2026-03` or `2026`; None when it is none of these. */
export function date(v) {
  const m = re.match(String.raw`\s*(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?\s*$`, $.or(v, () => ""));
  try {
    return ($.T(m) ? datetime.date($.int(m.group(1)), $.int($.or(m.group(2), () => 1)), $.int($.or(m.group(3), () => 1))) : null);
  } catch ($$e) {
    if ($.is_error($$e, $.ValueError)) {
      return null;
    } else {
      throw $$e;
    }
  }
}

/** The numbers in a text that can be read only one way: no `42.000`, `1.2M` or `30 million`. [] when any cannot. */
export function plain_numbers(v) {
  if ($.T(re.search(String.raw`\d{1,3}(\.\d{3})+(?!\d)|\d\s*(k|m|bn|b|thousand|million|billion)\b`, v, re.I))) {
    return [];
  }
  return re.findall(String.raw`(\d[\d,]*(?:\.\d+)?)\s*(%?)`, v).map(([n, pc]) => $.over($.float($.replace(n, ",", "")), ($.T(pc) ? 100 : 1)));
}

/** The product of a working such as `120,000 shops x 35% that sell online`; None when it is any other kind of sum. */
export function worked(v) {
  let p;
  const parts = re.split(String.raw`\s+[xX*]\s+|\s*×\s*`, v).map((p) => plain_numbers(p));
  if ($.len(parts) < 2 || parts.some((p) => $.len(p) !== 1)) {
    return null;
  }
  let out = 1;
  for (p of $.iter(parts)) {
    out = $.times(out, $.at(p, 0));
  }
  return out;
}

export class Check {
  constructor(cfg) {
    const self = this;
    let $$1, $$2, $$3, $$4, $$5;
    [$$5, $$4, $$3, $$2, $$1] = [cfg, [], 0, 0, []];
    self.cfg = $$5;
    self.found = $$4;
    self.fails = $$3;
    self.warns = $$2;
    self.read = $$1;
  }

  fail(msg) {
    const self = this;
    $.append(self.found, `FAIL: ${$.str(msg)}`);
    self.fails = $.iadd(self.fails, 1);
  }

  warn(msg) {
    const self = this;
    $.append(self.found, `WARN: ${$.str(msg)}`);
    self.warns = $.iadd(self.warns, 1);
  }

  /** What was not checked, and why. Not a fault, but never silent. */
  note(msg) {
    const self = this;
    $.append(self.found, `NOTE: ${$.str(msg)}`);
  }

  // ---- what every document has
  /** The document's text after the checks all of them share, or "" when there is nothing to read. */
  document(path, sections = $.tuple([])) {
    const self = this;
    let part;
    const [rel, text] = [os.path.relpath(path, P.folder(self.cfg)), P.text_of(path)];
    $.append(self.read, rel);
    if (!$.strip(text)) {
      self.fail(`${rel} is empty`);
      return "";
    }
    if (P.state(path) === "unclear") {
      self.fail(`${rel}: write \`Status: Draft\`, or \`Status: Approved by <person> on <YYYY-MM-DD>\` once that person said so (R4)`);
    }
    for (const title of $.iter(sections)) {
      part = S.section(text, title);
      if (!$.T(part)) {
        self.fail(`${rel}: no \`## \` section on '${$.str(title)}'`);
      } else if (!$.strip($.join("", $.slice($.splitlines(part), 1)))) {
        self.fail(`${rel}: the section on '${$.str(title)}' is empty; one line saying why is enough`);
      }
    }
    const left = $.findall(TEMPLATE_TEXT, text);
    if (left.length > 0) {
      self.fail(`${rel}: template text is still there: ${$.join(", ", $.slice(left, null, 3))}`);
    }
    return text;
  }

  /** Rows with a unique id, each with the cells in `need` filled in. */
  table(where, text, title, prefix, need = $.tuple([])) {
    const self = this;
    let i;
    const [rows, seen] = [P.rows(text, title, prefix), $.set()];
    for (const r of $.iter(rows)) {
      i = P.first(r);
      if ($.in_(i, seen)) {
        self.fail(`${$.str(where)}: ${$.str(i)} is defined twice`);
      }
      $.add(seen, i);
      for (const col of $.iter(need)) {
        if ($.T(blank($.get(r, col, "")))) {
          self.fail(`${$.str(where)}: ${$.str(i)} has no ${$.str(col)}`);
        }
      }
    }
    return rows;
  }

  /** Every id a document cites is defined in this initiative, and in one place only. */
  ids_resolve(initiative, texts, only) {
    const self = this;
    let docs, at, i, lost;
    const known = $.dict();
    for (const [prefix, [title, homes]] of $.iter($.items(HOME))) {
      at = $.dict();
      for (const doc of $.iter(homes)) {
        for (const r of $.iter(P.rows($.at(texts, doc), title, prefix))) {
          $.add($.setdefault(at, P.first(r), $.set()), $.at(P.DOCS, doc));
        }
      }
      for ([i, docs] of $.iter($.items(at))) {
        if ($.len(docs) > 1) {
          self.fail(`${$.str(initiative)}: ${$.str(i)} is defined in ${$.join(" and ", $.sorted(docs))}; numbers run on across an initiative's files`);
        }
      }
      $.put(known, prefix, $.set(at));
    }
    $.put(known, "EP", $.set($.arr(P.epics(os.path.join(P.folder(self.cfg), initiative))).map((e) => $.at(e, "id"))));
    for (const [doc, text] of $.iter($.items(texts))) {
      if ($.in_(only, $.tuple([null, doc]))) {
        for (const [prefix, defined] of $.iter($.items(known))) {
          lost = $.arr(P.ids(prefix, text)).filter((i) => !$.in_(i, defined));
          if (lost.length > 0) {
            self.fail(`${$.str(initiative)}/${$.str($.at(P.DOCS, doc))} cites ${$.join(", ", lost)}, which nothing in ${$.str(initiative)}/ defines`);
          }
        }
      }
    }
  }

  /** Every id the files of one initiative define. */
  defined(d) {
    const self = this;
    const texts = $.dict($.arr($.items(P.DOCS)).map(([k, f]) => [k, P.text_of(os.path.join(d, f))]));
    return $.set($.arr($.items(HOME)).flatMap(([prefix, [title, homes]]) => $.arr(homes).flatMap((doc) => $.arr(P.rows($.at(texts, doc), title, prefix)).map((r) => P.first(r)))));
  }

  // ---- the four documents
  research(name, text) {
    const self = this;
    let i, kind, read, published, basis, sure, cited, says, value;
    const where = `${$.str(name)}/market-research.md`;
    const sources = $.dict();
    for (const r of $.iter(self.table(where, text, "sources", "SRC", $.tuple(["source", "link"])))) {
      [i, kind] = [P.first(r), $.lower($.strip($.get(r, "kind", "")))];
      $.put(sources, i, kind);
      if (!$.in_(kind, KINDS)) {
        self.fail(`${where}: ${$.str(i)} kind '${kind}' is not one of ${$.join(", ", KINDS)}`);
      }
      [read, published] = [date($.get(r, "read")), date($.get(r, "published"))];
      if (!$.T(re.match(String.raw`\s*\d{4}-\d{2}-\d{2}\s*$`, $.get(r, "read", ""))) || !$.T(read)) {
        self.fail(`${where}: ${$.str(i)} has no date read (YYYY-MM-DD)`);
      }
      if (!$.T(published) && $.in_(kind, DATED)) {
        self.warn(`${where}: ${$.str(i)} has no publication date, so nobody can tell how old it is`);
      } else if ($.T(published) && $.T(read) && $.gt($.minus(read, published).days, OLD_DAYS)) {
        self.warn(`${where}: ${$.str(i)} was over two years old when it was read (${$.strip($.at(r, "published"))})`);
      }
      if (!$.in_(kind, $.tuple(["interview", "internal"])) && !$.T(re.search(String.raw`https?://\S+|\S+/\S+|\.\w{2,4}\b`, $.get(r, "link", "")))) {
        self.fail(`${where}: ${$.str(i)} needs the address or file it was read from`);
      }
    }
    const findings = self.table(where, text, "findings", "MF", $.tuple(["finding", "so what"]));
    if (!$.T(findings)) {
      self.fail(`${where}: no finding (MF-n) can be read, so there is nothing to decide on`);
    }
    for (const r of $.iter(findings)) {
      [i, basis, sure] = [P.first(r), $.lower($.strip($.get(r, "basis", ""))), $.lower($.strip($.get(r, "confidence", "")))];
      cited = P.ids("SRC", $.get(r, "sources", ""));
      if (!$.in_(basis, BASIS)) {
        self.fail(`${where}: ${$.str(i)} basis '${basis}' is not one of ${$.join(", ", BASIS)}`);
      }
      if (!$.T(cited) && !($.in_(basis, $.tuple(["inference", "estimate"])) && $.T($.arr(P.ids("MF", $.join(" ", $.values(r)))).filter((m) => !$.eq(m, i))))) {
        self.fail(`${where}: ${$.str(i)} cites no source; what nobody published or said is an assumption (A-n)`);
      }
      if (basis === "fact" && $.T(cited) && $.arr(cited).every((c) => $.in_($.get(sources, c), INTERESTED))) {
        self.fail(`${where}: ${$.str(i)} rests only on what a company says about itself: call it a claim, or find someone independent`);
      }
      if (!$.in_(sure, $.tuple(["high", "medium", "low"]))) {
        self.fail(`${where}: ${$.str(i)} confidence '${sure}' is not high, medium or low`);
      } else if (sure === "high" && ($.len(cited) < 2 || basis !== "fact")) {
        self.fail(`${where}: ${$.str(i)} is called high confidence; that takes a fact from two sources or more`);
      }
    }
    for (const r of $.iter(P.rows(text, "market size"))) {
      if ($.T(blank($.get(r, "how it is worked out", ""))) || !$.T(re.search(String.raw`\b(SRC|MF|A)-\d+`, $.get(r, "based on", "")))) {
        self.fail(`${where}: market figure '${$.str(P.first(r))}' needs its working and the SRC-n, MF-n or A-n it is based on`);
      } else if (($.T((says = worked($.at(r, "how it is worked out"))))) && ($.T((value = plain_numbers($.get(r, "value", ""))))) && $.len(value) === 1 && $.gt($.abs($.minus($.at(value, 0), says)), $.times(0.1, says))) {
        self.warn(`${where}: market figure '${$.str(P.first(r))}' says ${$.fmt($.at(value, 0), ",.0f")}, but its working comes to ${$.fmt(says, ",.0f")}`);
      }
    }
    const rivals = P.rows(text, "competitors");
    if (!$.T(rivals)) {
      self.fail(`${where}: no competitor or alternative; what people do today, by hand or not at all, is one`);
    }
    for (const r of $.iter(rivals)) {
      if (!$.T(re.search(String.raw`\b(SRC|MF|A)-\d+`, $.get(r, "based on", "")))) {
        self.fail(`${where}: '${$.str(P.first(r))}' is described with no source`);
      }
    }
    self.table(where, text, "assumptions", "A", $.tuple(["cheapest test", "owner"]));
    const advice = S.section(text, "recommendation");
    if ($.T(advice) && !($.T(re.search(String.raw`(?im)^[*\s]*Proposal:[*\s]*(go|no-go|learn more)\b`, advice)) && $.T(P.ids("MF", advice)))) {
      self.fail(`${where}: the recommendation starts \`Proposal: go\`, \`no-go\` or \`learn more\`, and cites the findings (MF-n) behind it`);
    }
  }

  prd(name, text) {
    const self = this;
    let r, i, aims, why, whom;
    const where = `${$.str(name)}/prd.md`;
    const goals = self.table(where, text, "objectives", "OBJ", $.tuple(["outcome", "metric", "baseline", "target", "by when"]));
    if (!$.T(goals)) {
      self.fail(`${where}: no objective (OBJ-n) can be read, so no capability can be judged`);
    }
    for (r of $.iter(goals)) {
      if (!$.T(blank($.get(r, "target", ""))) && !$.T(re.search(String.raw`\d`, $.at(r, "target")))) {
        self.fail(`${where}: ${$.str(P.first(r))} target '${$.str($.at(r, "target"))}' has no number, so nobody can say it was met`);
      }
      if (!$.T(blank($.get(r, "by when", ""))) && !$.T(re.search(String.raw`\d{4}`, $.at(r, "by when")))) {
        self.fail(`${where}: ${$.str(P.first(r))} by when '${$.str($.at(r, "by when"))}' is not a date (2027-06, Q2 2027)`);
      }
      if (!$.T(blank($.get(r, "baseline", ""))) && !$.T(re.search(String.raw`\d`, $.at(r, "baseline")))) {
        self.warn(`${where}: ${$.str(P.first(r))} has no measured baseline; measure it before the first release, or the change cannot be shown`);
      }
    }
    const users = $.arr(P.rows(text, "users")).map((r) => $.lower(P.first(r)));
    if (!(users.length > 0)) {
      self.fail(`${where}: no user can be read in the Users table`);
    }
    const caps = self.table(where, text, "capabilities", "CAP", $.tuple(["capability", "for", "evidence"]));
    if (!$.T(caps)) {
      self.fail(`${where}: no capability (CAP-n) can be read`);
    }
    let served = $.set();
    for (r of $.iter(caps)) {
      [i, aims, why] = [P.first(r), P.ids("OBJ", $.get(r, "serves", "")), $.get(r, "evidence", "")];
      served = $.ior(served, $.set(aims));
      if (!$.T(blank(why)) && !$.T(re.search(String.raw`\b[A-Z]+-\d+`, why))) {
        self.fail(`${where}: ${$.str(i)} evidence '${$.str(why)}' cites nothing (MF-n, SRC-nn, A-n, or 003/FB-002)`);
      }
      if (!$.T(aims)) {
        self.fail(`${where}: ${$.str(i)} serves no objective; give it one, or move it out of scope`);
      }
      if (!$.in_($.lower($.strip($.get(r, "priority", ""))), PRIORITY)) {
        self.fail(`${where}: ${$.str(i)} priority '${$.str($.get(r, "priority", ""))}' is not Must, Should or Could`);
      } else if ($.lower($.strip($.at(r, "priority"))) === "must" && $.T(P.ids("A", why)) && !$.T(re.search(String.raw`\b(?!A-)[A-Z]{2,}-\d+`, why))) {
        self.warn(`${where}: ${$.str(i)} is a Must that rests only on an assumption; test ${$.join(", ", P.ids("A", why))} before building it`);
      }
      whom = $.lower($.get(r, "for", ""));
      if (users.length > 0 && whom && !$.T(re.search(String.raw`\b(all|every\w*)\b`, whom)) && !users.some((u) => $.in_(u, whom) || $.in_(whom, u))) {
        self.warn(`${where}: ${$.str(i)} is for '${$.str($.at(r, "for"))}', who is not in the Users table`);
      }
    }
    for (r of $.iter(goals)) {
      if (!$.in_(P.first(r), served)) {
        self.fail(`${where}: no capability serves ${$.str(P.first(r))}`);
      }
    }
    if ($.len(caps) > 3 && $.arr(caps).every((r) => $.lower($.strip($.get(r, "priority", ""))) === "must")) {
      self.warn(`${where}: every capability is a Must, so nothing is; which one would you ship without?`);
    }
    const slice_ = S.section(text, "first release");
    if ($.T(slice_) && !$.T(P.ids("CAP", slice_))) {
      self.fail(`${where}: the first release names no capability (CAP-n)`);
    }
    self.table(where, text, "assumptions", "A", $.tuple(["risk if wrong", "cheapest test", "owner"]));
    self.table(where, text, "open questions", "OQ", $.tuple(["question", "owner"]));
  }

  epics(name, text, prd) {
    const self = this;
    let priority, i, e, f, told, seen, sid, told_as, size, quiet, c, path, todo, n, left, early;
    const here = os.path.join(P.folder(self.cfg), name);
    const [where, found] = [`${$.str(name)}/epics.md`, P.epics(here)];
    if (!$.T(found)) {
      self.fail(`${where}: no epic can be read (a heading \`## EP-1: name\`)`);
      return;
    }
    const listed = $.arr(found).map((e) => $.at(e, "id"));
    for (i of $.iter($.sorted($.set(listed.filter((i) => $.gt($.count(listed, i), 1)))))) {
      self.fail(`${where}: ${$.str(i)} is defined twice`);
    }
    const caps = $.dict($.arr(P.rows(prd, "capabilities", "CAP")).map((r) => [P.first(r), $.lower($.strip($.get(r, "priority", "")))]));
    const source = $.at($.or(re.search(String.raw`(?m)^From:[ \t]*(\S.*)$`, text), () => [null, ""]), 1);
    if (!$.T(source) || $.startswith(source, "<")) {
      self.fail(`${where}: no \`From:\` line; write prd.md, or the request itself in one or two sentences`);
    } else if (!$.T(caps) && $.T(re.match("`?(\\S*/)?prd\\.md", source))) {
      self.fail(`${where}: comes from prd.md, but no capability (CAP-n) can be read there`);
    } else if (!$.T(caps)) {
      self.note(`${where}: skipped: there is no PRD, so nothing here says whether the epics cover the whole request; read them against it`);
    }
    const folders = $.dict($.arr(S.feature_folders(aidlc_config.specs_root(self.cfg))).map((f) => [os.path.basename(f), f]));
    for (e of $.iter(found)) {
      i = $.at(e, "id");
      for (const [key, label] of $.iter($.tuple([$.tuple(["outcome", "Outcome"]), $.tuple(["done", "Done when"]), $.tuple(["depends", "Depends on"]), $.tuple(["feature", "Feature"])]))) {
        if (!$.T($.at(e, key)) || $.startswith($.at(e, key), "<")) {
          self.fail(`${where}: ${$.str(i)} has no **${$.str(label)}:**`);
        }
      }
      if (!$.in_($.lower($.at(e, "priority")), PRIORITY)) {
        self.fail(`${where}: ${$.str(i)} priority '${$.str($.at(e, "priority"))}' is not Must, Should or Could`);
      }
      if ($.T(caps) && !$.T($.at(e, "serves"))) {
        self.fail(`${where}: ${$.str(i)} serves no capability (CAP-n)`);
      }
      if ($.T($.search(LAYER, $.at(e, "title")))) {
        self.warn(`${where}: ${$.str(i)} '${$.str($.at(e, "title"))}' names a layer or an activity; an epic is something a user can do when it is finished`);
      }
      for (f of $.iter($.at(e, "features"))) {
        if (!$.in_(f, folders)) {
          self.fail(`${where}: ${$.str(i)} points at the feature ${$.str(f)}, which has no folder`);
        }
      }
      if (!$.T($.at(e, "stories"))) {
        self.fail(`${where}: ${$.str(i)} has no story (${$.str(i)}.1, ${$.str(i)}.2, ... in a table)`);
      } else if ($.len($.at(e, "stories")) === 1) {
        self.warn(`${where}: ${$.str(i)} has one story: make it part of another epic, or build it as a small change`);
      }
      if ($.len($.at(e, "stories")) > MAX_STORIES) {
        self.warn(`${where}: ${$.str(i)} has ${$.str($.len($.at(e, "stories")))} stories; over ${$.str(MAX_STORIES)}, split the epic`);
      }
      [told, seen] = [$.set(), $.set()];
      for (const s of $.iter($.at(e, "stories"))) {
        sid = P.first(s);
        told = $.ior(told, $.set(P.ids("CAP", $.get(s, "serves", ""))));
        if (!$.startswith(sid, $.plus(i, "."))) {
          self.fail(`${where}: ${$.str(sid)} is listed under ${$.str(i)}`);
        }
        if ($.in_(sid, seen)) {
          self.fail(`${where}: ${$.str(sid)} is defined twice`);
        }
        $.add(seen, sid);
        for (const col of $.iter($.tuple(["story", "shown by"]))) {
          if ($.T(blank($.get(s, col, "")))) {
            self.fail(`${where}: ${$.str(sid)} has no ${$.str(col)}`);
          }
        }
        told_as = $.strip($.get(s, "story", ""));
        if (told_as && !$.T($.match(AS_A, told_as)) && ($.isascii(told_as) || $.T($.search(LAYER, told_as)))) {
          self.warn((`${where}: ${$.str(sid)} does not say who wants it and why (As a ..., I want ... so that ...)` + ($.T($.search(LAYER, told_as)) ? ", and it names a layer of the system" : "")));
        }
        if (!$.in_($.lower($.strip($.get(s, "priority", ""))), PRIORITY)) {
          self.fail(`${where}: ${$.str(sid)} priority '${$.str($.get(s, "priority", ""))}' is not Must, Should or Could`);
        }
        size = $.upper($.strip($.get(s, "size", "")));
        if (!$.in_(size, $.tuple(["S", "M", "L"]))) {
          self.fail(`${where}: ${$.str(sid)} size '${$.str($.get(s, "size", ""))}' is not S, M or L`);
        } else if (size === "L") {
          self.warn(`${where}: ${$.str(sid)} is L; split it before its feature starts`);
        }
      }
      quiet = $.arr($.at(e, "serves")).filter((c) => $.T(caps) && !$.in_(c, told));
      if ($.T($.at(e, "stories")) && quiet.length > 0) {
        self.warn(`${where}: ${$.str(i)} serves ${$.join(", ", quiet)}, but none of its stories does`);
      }
    }
    const covered = $.set($.arr(found).flatMap((e) => $.list($.at(e, "serves"))));
    for ([c, priority] of $.iter($.items(caps))) {
      if (!$.in_(c, covered)) {
        ((priority === "must" ? $.bound(self, "fail") : $.bound(self, "warn")))(`${where}: no epic serves ${$.str(c)} (${$.str($.or(priority, () => "no priority"))})`);
      }
    }
    const needs = $.dict($.arr(found).map((e) => [$.at(e, "id"), P.ids("EP", $.at(e, "depends"))]));
    for (i of $.iter(needs)) {
      [path, todo] = [$.set(), $.list($.at(needs, i))];
      while ($.T(todo)) {
        n = $.pop(todo);
        if (!$.in_(n, path)) {
          $.add(path, n);
          todo = $.iadd(todo, $.get(needs, n, []));
        }
      }
      if ($.in_(i, path)) {
        self.fail(`${where}: ${$.str(i)} depends on itself through ${$.join(", ", $.sorted(path))}; one of them has to be split`);
      }
    }
    const turn = P.order(here);
    if ($.len(found) > 1) {
      left = $.arr($.fromkeys(listed)).filter((i) => !$.in_(i, turn));
      if (left.length > 0) {
        self.fail(`${where}: ${$.join(", ", left)} not in the numbered list under \`## Order\` (1. EP-2: why it comes first)`);
      }
      for (i of $.iter(turn)) {
        early = $.arr($.get(needs, i, [])).filter((n) => $.in_(n, turn) && $.gt($.index(turn, n), $.index(turn, i)));
        if (early.length > 0 && !$.in_(i, $.get(needs, $.at(early, 0), []))) {
          self.fail(`${where}: ${$.str(i)} comes before ${$.join(", ", early)} in the order, and depends on it`);
        }
      }
    }
    self.table(where, text, "assumptions", "A", $.tuple(["assumption", "cheapest test", "owner"]));
    self.table(where, text, "open questions", "OQ", $.tuple(["question", "owner"]));
    self.handed_over(name, where, found, folders);
  }

  /** Each epic and the feature it became still name each other, story by story. */
  handed_over(name, where, found, folders) {
    const self = this;
    let path, f, cites, lost, mine, quiet;
    const known = $.bitor($.set($.arr(found).map((e) => $.at(e, "id"))), $.set($.arr(found).flatMap((e) => $.arr($.at(e, "stories")).map((s) => P.first(s)))));
    const named = $.arr(found).flatMap((e) => $.list($.at(e, "features")));
    for ([f, path] of $.iter($.items(folders))) {
      cites = P.cited(path, name, named);
      lost = $.sorted($.minus(cites, known));
      if (lost.length > 0) {
        self.fail(`${$.str(where)}: the feature ${$.str(f)} cites ${$.join(", ", lost)}, which is not here`);
      }
      for (const i of $.iter($.sorted($.bitand($.set($.arr(cites).filter((c) => !$.in_(f, named)).map((c) => $.at($.split(c, "."), 0))), known)))) {
        if ($.T(re.search(`(?m)^From:.*\\b${re.escape(name)}/${$.str(i)}\\b`, S.read(os.path.join(path, "inception", "intent.md"))))) {
          self.fail(`${$.str(where)}: the feature ${$.str(f)} was started from ${$.str(i)}, but its **Feature:** field does not say so`);
        }
      }
      mine = $.arr(found).filter((e) => $.in_(f, $.at(e, "features")));
      if ($.len(mine) > 1) {
        self.warn(`${$.str(where)}: ${$.join(", ", mine.map((e) => $.at(e, "id")))} point at one feature, ${$.str(f)}; an epic is one feature`);
      }
      if (mine.length > 0 && $.T(S.stories(path))) {
        quiet = mine.flatMap((e) => $.arr($.at(e, "stories")).filter((s) => $.len($.at(e, "features")) === 1 && !$.in_(P.first(s), cites)).map((s) => P.first(s)));
        if (quiet.length > 0) {
          self.warn(`${$.str(where)}: the feature ${$.str(f)} never cites ${$.join(", ", quiet)}; trace a story to it, or say in Out of scope why it was dropped`);
        }
      }
    }
  }

  roadmap() {
    const self = this;
    let item, where, home, cites, lost, horizon, reach, impact, sure, effort, score, said, e, other;
    const path = os.path.join(P.folder(self.cfg), "roadmap.md");
    if (!$.T(self.document(path))) {
      return;
    }
    const rows = P.roadmap(self.cfg);
    if (!$.T(re.search(String.raw`(?m)^Reach:[ \t]*[^<\s]`, P.text_of(path)))) {
      self.fail("roadmap.md: no `Reach:` line; every row counts the same thing (Reach: orders per quarter), or the scores cannot be compared");
    }
    if (!$.T(rows)) {
      self.fail("roadmap.md: no ranked item can be read (a table whose first column is the rank)");
    }
    const known = $.dict($.arr(P.initiatives(self.cfg)).flatMap((d) => $.arr(P.epics(d)).map((e) => [`${os.path.basename(d)}/${$.str($.at(e, "id"))}`, e])));
    const defined = $.dict($.arr(P.initiatives(self.cfg)).map((d) => [os.path.basename(d), self.defined(d)]));
    const backlog = S.read(os.path.join($.at(self.cfg, "_repo_root"), "docs", "aidlc", "improvement-backlog.md"));
    let [place, last] = [$.dict(), null];
    for (const [at, r] of $.iter($.enumerate(rows, 1))) {
      [item, where] = [$.strip($.get(r, "item", ""), "` "), `roadmap.md: ${$.str($.get(r, "rank", "?"))} ${$.strip($.get(r, "item", ""), "` ")}`];
      if (!$.eq(number($.get(r, "rank")), at)) {
        self.fail(`${where}: ranks run 1, 2, 3 from the top; this row is number ${$.str(at)}`);
      }
      if ($.in_(item, place)) {
        self.fail(`${where}: is on the roadmap twice`);
      }
      if ($.startswith(item, "backlog:")) {
        if (!$.in_($.lower($.strip($.slice(item, 8))), $.lower(backlog)) || !$.strip($.slice(item, 8))) {
          self.fail(`${where}: is not a row of docs/aidlc/improvement-backlog.md`);
        }
      } else if (!$.in_(item, known)) {
        self.fail(`${where}: is neither <initiative>/EP-n nor \`backlog: <item>\``);
      } else {
        home = $.at($.split(item, "/"), 0);
        cites = $.plus($.arr(HOME).flatMap((p) => $.arr(P.ids(p, $.get(r, "evidence", ""))).map((i) => $.tuple([home, i]))), re.findall($.mod(String.raw`([\w-]+)/((?:%s)-\d+)\b`, $.join("|", HOME)), $.get(r, "evidence", "")).filter((c) => $.in_($.at(c, 0), defined)));
        lost = cites.filter(([d, i]) => !$.in_(i, $.at(defined, d))).map(([d, i]) => `${$.str(d)}/${$.str(i)}`);
        if (lost.length > 0) {
          self.fail(`${where}: evidence ${$.join(", ", lost)} is not defined there`);
        }
      }
      horizon = $.lower($.strip($.get(r, "horizon", "")));
      if (!$.in_(horizon, HORIZON)) {
        self.fail(`${where}: horizon '${horizon}' is not now, next or later`);
      }
      $.put(place, item, $.tuple([($.in_(horizon, HORIZON) ? $.index(HORIZON, horizon) : 0), at]));
      [reach, impact, sure, effort] = $.unpack($.arr($.tuple(["reach", "impact", "confidence", "effort"])).map((k) => number($.get(r, k))), 4);
      if (!$.in_(impact, IMPACT)) {
        self.fail(`${where}: impact '${$.str($.get(r, "impact", ""))}' is not one of ${$.join(", ", $.arr(IMPACT).map((x) => `${$.fmt(x, "g")}`))}`);
      }
      if (!$.in_(sure, CONFIDENCE)) {
        self.fail(`${where}: confidence '${$.str($.get(r, "confidence", ""))}' is not 100%, 80% or 50%`);
      } else if ($.gt(sure, 50) && $.T(blank($.get(r, "evidence", "")))) {
        self.fail(`${where}: confidence ${$.fmt(sure, "g")}% with no evidence; without any it is 50%`);
      }
      if (reach == null || !$.T(effort) || $.lt(effort, 0)) {
        self.fail(`${where}: reach and effort must be numbers, and effort more than 0`);
      }
      if ($.in_(null, $.tuple([reach, impact, sure])) || !$.T(effort) || $.lt(effort, 0)) {
        continue;
      }
      [score, said] = [$.over($.over($.times($.times(reach, impact), sure), 100), effort), number($.get(r, "score"))];
      if (said == null || $.gt($.abs($.minus(said, score)), $.max(0.05, $.times(score, 0.01)))) {
        self.fail(`${where}: the score is ${$.fmt(score, ".4g")} (reach x impact x confidence / effort), not '${$.str($.get(r, "score", ""))}'`);
      }
      if (last != null && $.gt(score, $.at(last, 0)) && $.T(blank($.get($.at(last, 1), "why this place", "")))) {
        self.fail(`roadmap.md: ${$.strip($.get($.at(last, 1), "item", ""), "` ")} is placed above ${$.str(item)}, which scores higher; say why in \`Why this place\``);
      }
      last = $.tuple([score, r]);
    }
    for ([item, e] of $.iter($.items(known))) {
      if (!$.in_(item, place)) {
        self.warn(`roadmap.md: ${$.str(item)} is not on the roadmap`);
        continue;
      }
      for (const dep of $.iter(P.ids("EP", $.at(e, "depends")))) {
        other = `${$.str($.at($.split(item, "/"), 0))}/${$.str(dep)}`;
        if ($.in_(other, place) && $.gt($.at(place, other), $.at(place, item))) {
          self.fail(`roadmap.md: ${$.str(item)} comes before ${other}, which it depends on`);
        }
      }
    }
    if ($.gt($.sum($.arr($.values(place)).map((p) => $.eq($.at(p, 0), 0))), 3)) {
      self.warn("roadmap.md: more than three items are 'now'; what is really being worked on?");
    }
  }

  initiative(d, only) {
    const self = this;
    let k, f, path;
    const name = os.path.basename(d);
    const texts = $.dict($.arr($.items(P.DOCS)).map(([k, f]) => [k, P.text_of(os.path.join(d, f))]));
    for ([k, f] of $.iter($.items(P.DOCS))) {
      path = os.path.join(d, f);
      if (!$.in_(only, $.tuple([null, k]))) {
        continue;
      }
      if (!os.path.isfile(path)) {
        if ($.eq(only, k)) {
          self.fail(`${name}/${$.str(f)} does not exist`);
        }
        continue;
      }
      if ($.T(self.document(path, $.get(SECTIONS, k, $.tuple([]))))) {
        ($.at($.dict({
          research: (t) => self.research(name, t), prd: (t) => self.prd(name, t),
          epics: (t) => self.epics(name, t, $.at(texts, "prd")),
        }), k))($.at(texts, k));
      }
    }
    self.ids_resolve(name, texts, only);
  }

}

export function main() {
  let d;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { help: "one initiative: its folder name in aidlc/product/, or a path" });
  ap.add_argument("--only", { choices: [...$.arr(P.DOCS), "roadmap"], help: "one document (default: every one that exists)" });
  const a = ap.parse_args();
  const c = new Check(aidlc_config.load());
  const root = P.folder(c.cfg);
  let dirs = P.initiatives(c.cfg);
  if ($.T(a.root)) {
    d = os.path.normpath((os.path.isdir(a.root) ? a.root : os.path.join(root, a.root)));
    dirs = $.arr(dirs).filter((x) => os.path.realpath(x) === os.path.realpath(d));
    if (!$.T(dirs) && a.only !== "roadmap") {
      c.fail(`no market-research.md, prd.md or epics.md in ${os.path.relpath(d, $.at(c.cfg, "_repo_root"))}`);
    }
  }
  if (a.only !== "roadmap") {
    for (d of $.iter(dirs)) {
      c.initiative(d, a.only);
    }
  }
  if (a.only === "roadmap" || (!$.T(a.only) && !$.T(a.root) && os.path.isfile(os.path.join(root, "roadmap.md")))) {
    if (os.path.isfile(os.path.join(root, "roadmap.md"))) {
      c.roadmap();
    } else {
      c.fail("roadmap.md does not exist");
    }
  }
  if (!$.T(c.read) && !$.T(c.fails)) {
    c.fail(`nothing to check in ${os.path.relpath(root, $.at(c.cfg, "_repo_root"))}: start with /aidlc-product`);
  }
  $.print(`# Product check (${($.join(", ", c.read) || "nothing read")})\n`);
  $.print(($.join("\n", c.found) || "No findings."));
  $.print(`\nResult: ${($.T(c.fails) ? "FAIL" : "PASS")} (${$.str(c.fails)} error(s), ${$.str(c.warns)} warning(s))`);
  sys.exit(($.T(c.fails) ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
