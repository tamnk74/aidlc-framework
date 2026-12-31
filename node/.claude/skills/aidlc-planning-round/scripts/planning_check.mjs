#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-planning-round/scripts/planning_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as P from "../../aidlc-workflow-status/scripts/aidlc_product.mjs";
import * as R from "../../aidlc-workflow-status/scripts/aidlc_planning.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
import * as product_check from "../../aidlc-product-requirements/scripts/product_check.mjs";
const { argparse, datetime, os, re, sys } = $.std;
const __file__ = $.file(import.meta.url);
const __doc__ = `Check a planning round: the PRD, technical assessment and business alignment of each item, then capacity and readiness.

Usage: planning_check.mjs [--round <name>] [--step prd|assessment|alignment|capacity|readiness] [--item <initiative>] [--today YYYY-MM-DD]

Without --round it checks the open rounds in aidlc/product/planning/ (or the last one, when all are closed). \`--item\` with
\`--step\` checks one document and needs no round. Formats: the references/ folder of aidlc-planning-round,
aidlc-technical-assessment, aidlc-business-alignment and aidlc-capacity-check. It prints how far each item is in each step.
Round:      FAIL on a step with no deadline or nobody named, deadlines out of order, an item with no owner.
PRD:        FAIL on no business value, proposed solution, systems or timeline. product_check.mjs checks the rest of it.
Assessment: FAIL on a check point left out, a period with no year, not exactly one recommended option, a dependency with no owner.
Alignment:  FAIL on a Must capability with no decision, an MVP that no quarter delivers, an open decision with no owner.
Capacity:   FAIL on a wrong sum, no time kept for support, a team with more work than time, an item that starts before it can.
            WARN on a dependency nobody agreed to, and on effort far from the assessment's.
Readiness:  FAIL on an item with no verdict, one called ready with a step unfinished, a condition with no owner or date.
A missed deadline is a WARN. Nothing to read is a FAIL. Exit 1 on any FAIL. A PASS is evidence, never an approval (R4).
`;

export const HERE = os.path.dirname(os.path.abspath(__file__));
// shared readers
export const SECTIONS = $.dict({
  prd: $.tuple(["business value", "proposed solution", "systems and integrations", "timeline"]),
  assessment: $.tuple(["summary", "architecture outline", "options", "dependencies", "estimate", "constraints"]),
  alignment: $.tuple([
    "solution", "scope", "business rules", "constraints and alternatives", "priority and timeline",
    "quarterly deliverables", "decisions still open",
  ]),
  capacity: $.tuple(["capacity", "demand", "dependencies", "milestones", "roadmap"]),
  readiness: $.tuple(["verdicts", "conditions", "decisions needed"]),
});
export const POINTS = $.tuple(["technical feasibility", "complexity", "estimated development", "dependency", "earliest start", "expected go-live", "key constraint"]);
export const FEASIBLE = re.compile(String.raw`(?i)^(feasible|not feasible|unknown)\b`);
export const LEVELS = $.tuple(["low", "medium", "high"]);
export const READY = $.tuple(["ready", "agreed", "asked", "unknown"]);
export const VERDICTS = $.tuple(["ready", "ready with conditions", "not ready"]);
export const FAR = 0.25;  // how far the effort may move from the assessment before somebody has to look
export const [blank, number] = [product_check.blank, product_check.number];
/** (first day, last day) of `2027-02-15`, `2027-02`, `2027`, `Q2 2027` or `2027-Q2`; None when no year is given. */
export function period(v) {
  let a, b, year, month, last, m, one;
  v = $.or(v, () => "");
  const q = $.or(re.search(String.raw`\bQ([1-4])[ -]?(\d{4})\b`, v, re.I), () => re.search(String.raw`\b(\d{4})[ -]?Q([1-4])\b`, v, re.I));
  if ($.T(q)) {
    [a, b] = [$.int(q.group(1)), $.int(q.group(2))];
    [year, month, last] = [$.max(a, b), $.minus($.times($.min(a, b), 3), 2), $.times($.min(a, b), 3)];
  } else {
    m = re.search(String.raw`\b(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?\b`, v);
    if (!$.T(m)) {
      return null;
    }
    if ($.T(m.group(3))) {
      one = R.day(m.group(0));
      return ($.T(one) ? $.tuple([one, one]) : null);
    }
    [year, month, last] = [$.int(m.group(1)), $.int($.or(m.group(2), () => 1)), $.int($.or(m.group(2), () => 12))];
    if (!(($.le(1, month) && $.le(month, 12)))) {
      return null;
    }
  }
  const after = ($.eq(last, 12) ? datetime.date($.plus(year, 1), 1, 1) : datetime.date(year, $.plus(last, 1), 1));
  return $.tuple([datetime.date(year, month, 1), $.minus(after, datetime.timedelta({ days: 1 }))]);
}

/** `Q2 2027` for either way of writing it, or "". */
export function quarter(v) {
  const q = re.match(String.raw`\s*(?:Q([1-4])[ -]?(\d{4})|(\d{4})[ -]?Q([1-4]))\s*$`, $.or(v, () => ""), re.I);
  return ($.T(q) ? `Q${$.str($.or(q.group(1), () => q.group(4)))} ${$.str($.or(q.group(2), () => q.group(3)))}` : "");
}

export function say(name) {
  return ($.T(re.match(String.raw`[\w-]+$`, name)) ? name : `'${$.str(name)}'`);
}

export function told(row, col) {
  return $.strip($.get(row, col, ""));
}

export class Plan extends product_check.Check {
  /** The rows of a table with the cells in `need` filled in; a row is called by its first cell. */
  named(where, text, title, need = $.tuple([])) {
    const self = this;
    let r;
    const found = $.arr(P.rows(text, title)).filter((r) => !$.T(blank(P.first(r))));
    for (r of $.iter(found)) {
      for (const col of $.iter(need)) {
        if ($.T(blank(told(r, col)))) {
          self.fail(`${$.str(where)}: ${$.str(say(P.first(r)))} has no ${$.str(col)}`);
        }
      }
    }
    return found;
  }

  one_of(where, what, value, allowed) {
    const self = this;
    const ok = $.in_($.lower(value), allowed);
    if (!ok) {
      self.fail(`${$.str(where)}: ${$.str(what)} '${$.str(value)}' is not ${$.join(", ", $.slice(allowed, null, -1))} or ${$.str($.at(allowed, -1))}`);
    }
    return ok;
  }

  /** Both periods name a year, and the go-live does not come first. */
  span(where, who, start, live) {
    const self = this;
    const [a, b] = [period(start), period(live)];
    for (const [what, v, p] of $.iter($.tuple([$.tuple(["start", start, a]), $.tuple(["go-live", live, b])]))) {
      if (!$.T(p)) {
        self.fail(`${$.str(where)}: ${$.str(who)} ${$.str(what)} '${$.str(v)}' names no year (2027-02, Q2 2027)`);
      }
    }
    if ($.T(a) && $.T(b) && $.lt($.at(b, 1), $.at(a, 0))) {
      self.fail(`${$.str(where)}: ${$.str(who)} goes live before it starts`);
    }
  }

  resolved(where, name, text) {
    const self = this;
    const d = os.path.join(P.folder(self.cfg), name);
    const known = $.bitor(self.defined(d), $.set($.arr(P.epics(d)).map((e) => $.at(e, "id"))));
    const lost = $.arr($.tuple([...$.arr(product_check.HOME), "EP"])).flatMap((prefix) => $.arr(P.ids(prefix, text)).filter((i) => !$.in_(i, known)));
    if (lost.length > 0) {
      self.fail(`${$.str(where)} cites ${$.join(", ", lost)}, which nothing in ${$.str(name)}/ defines`);
    }
  }

  // ---- the round itself
  round_file(d) {
    const self = this;
    let n, due, r;
    const [where, path] = [`planning/${os.path.basename(d)}/round.md`, os.path.join(d, "round.md")];
    self.document(path, $.tuple(["steps", "items"]));
    let [before, seen] = [null, []];
    for (const s of $.iter(R.steps(d))) {
      [n, due] = [P.first(s), R.day($.get(s, "deadline"))];
      if (!$.in_($.at(s, "key"), R.STEPS)) {
        self.fail(`${where}: step ${$.str(n)} document '${$.str($.at(s, "key"))}' is not one of ${$.join(", ", R.STEPS)}`);
      }
      $.append(seen, $.at(s, "key"));
      if ($.T(blank(told(s, "who")))) {
        self.fail(`${where}: step ${$.str(n)} names nobody`);
      }
      if (!$.T(due)) {
        self.fail(`${where}: step ${$.str(n)} has no deadline (YYYY-MM-DD)`);
      } else if ($.T(before) && $.lt(due, $.at(before, 1))) {
        self.fail(`${where}: step ${$.str(n)} is due before step ${$.str($.at(before, 0))}`);
      }
      before = ($.T(due) ? $.tuple([n, due]) : before);
    }
    for (const key of $.iter(R.STEPS)) {
      if (!$.in_(key, seen)) {
        self.fail(`${where}: no step for ${$.str(key)}`);
      }
    }
    const names = $.arr(R.items(d, true)).map((r) => R.item(r));
    for (const i of $.iter($.sorted($.set(names.filter((i) => $.gt($.count(names, i), 1)))))) {
      self.fail(`${where}: ${$.str(i)} is listed twice`);
    }
    if (!$.T(R.items(d))) {
      self.fail(`${where}: no item is in the round`);
    }
    for (r of $.iter(R.items(d, true))) {
      if (!$.T(re.match(String.raw`(?i)(yes\b|no\b.*\w{3})`, told(r, "in round")))) {
        self.fail(`${where}: ${$.str(R.item(r))} is out of the round with no reason (\`yes\`, or \`no: why\`)`);
      }
    }
    self.named(where, P.text_of(path), "items", $.tuple(["owner", "business owner"]));
  }

  late(d, today) {
    const self = this;
    let due, left;
    for (const s of $.iter(R.steps(d))) {
      due = R.day($.get(s, "deadline"));
      if ($.in_($.at(s, "key"), R.STEPS) && $.T(due) && $.lt(due, today)) {
        left = $.arr($.map(R.item, R.items(d))).flatMap((i) => [R.progress(d, $.at(s, "key"), i, self.cfg)].filter((at) => at !== "done").map((at) => `${$.str(i)} is ${$.str(at)}`));
        if (left.length > 0) {
          self.warn(`${os.path.basename(d)}: step ${$.str(P.first(s))} (${$.str($.at(s, "key"))}) was due ${$.str(due.isoformat())}: ${$.join(", ", left)}`);
        }
      }
    }
  }

  // ---- the documents of one item
  assessment(name, where, text) {
    const self = this;
    let r, low, likely, high;
    const said = $.dict($.arr(P.rows(text, "summary")).map((r) => [$.lower(P.first(r)), $.strip($.at($.plus($.list($.values(r)), [""]), 1))]));
    for (const point of $.iter(POINTS)) {
      if ($.T(blank($.get(said, point, "")))) {
        self.fail(`${$.str(where)}: the summary has no '${$.capitalize(point)}'`);
        $.put(said, point, "");
      }
    }
    if ($.T($.at(said, "technical feasibility")) && !$.T($.match(FEASIBLE, $.at(said, "technical feasibility")))) {
      self.fail(`${$.str(where)}: technical feasibility starts with feasible, not feasible or unknown, then says why`);
    }
    if ($.T($.at(said, "complexity"))) {
      self.one_of(where, "complexity", $.at(said, "complexity"), LEVELS);
    }
    if ($.T($.at(said, "estimated development")) && !$.T(re.search(String.raw`\d.*(day|week|month|bolt|sprint)`, $.at(said, "estimated development"), re.I))) {
      self.fail(`${$.str(where)}: estimated development '${$.str($.at(said, "estimated development"))}' has no number and unit`);
    }
    if ($.T($.at(said, "earliest start")) && $.T($.at(said, "expected go-live"))) {
      self.span(where, "expected", $.at(said, "earliest start"), $.at(said, "expected go-live"));
    }
    const picks = $.arr(self.named(where, text, "options", $.tuple(["costs", "effort"]))).filter((r) => $.startswith($.lower(told(r, "recommended")), "yes"));
    if ($.len(picks) !== 1) {
      self.fail(`${$.str(where)}: ${$.str($.len(picks))} options are recommended; recommend one`);
    }
    for (r of $.iter(self.named(where, text, "dependencies", $.tuple(["what we need", "owner", "ready by"])))) {
      self.one_of(where, `${$.str(say(P.first(r)))} state`, told(r, "state"), READY);
    }
    const parts = self.named(where, text, "estimate", $.tuple(["based on"]));
    if (!$.T(parts)) {
      self.fail(`${$.str(where)}: no part of the estimate can be read`);
    }
    for (r of $.iter(parts)) {
      [low, likely, high] = $.unpack($.arr($.tuple(["low", "likely", "high"])).map((c) => number($.get(r, c))), 3);
      if (low == null || likely == null || high == null || !(($.le(low, likely) && $.le(likely, high)))) {
        self.fail(`${$.str(where)}: ${$.str(say(P.first(r)))} needs low, likely and high in that order, as numbers`);
      }
    }
  }

  alignment(name, where, text) {
    const self = this;
    let r, i;
    const caps = P.rows(P.text_of(os.path.join(P.folder(self.cfg), name, "prd.md")), "capabilities", "CAP");
    const [scope, mvp] = [$.dict(), []];
    for (r of $.iter(P.rows(text, "scope"))) {
      for (i of $.iter(P.ids("CAP", P.first(r)))) {
        $.put(scope, i, $.lower(told(r, "in")));
        if ($.T(self.one_of(where, `${$.str(i)} in`, told(r, "in"), $.tuple(["mvp", "later", "out"]))) && $.at(scope, i) !== "mvp" && $.T(blank(told(r, "why")))) {
          self.fail(`${$.str(where)}: ${$.str(i)} is left out with no reason`);
        }
        if ($.at(scope, i) === "mvp") {
          $.append(mvp, i);
        }
      }
    }
    const silent = $.arr(caps).filter((r) => !$.in_(P.first(r), scope)).map((r) => P.first(r));
    if (silent.length > 0) {
      self.fail(`${$.str(where)}: the scope says nothing about ${$.join(", ", silent)}`);
    }
    if (!(mvp.length > 0)) {
      self.fail(`${$.str(where)}: nothing is in the MVP`);
    }
    self.named(where, text, "business rules", $.tuple(["decided by"]));
    let shown = [];
    for (r of $.iter(self.named(where, text, "quarterly deliverables", $.tuple(["deliverable", "shown by"])))) {
      shown = $.iadd(shown, P.ids("CAP", told(r, "covers")));
      if (!$.T(quarter(P.first(r)))) {
        self.fail(`${$.str(where)}: quarter '${$.str(P.first(r))}' is not written like Q2 2027`);
      }
    }
    const lost = mvp.filter((i) => !$.in_(i, shown));
    if (lost.length > 0) {
      self.fail(`${$.str(where)}: no quarter delivers ${$.join(", ", lost)}`);
    }
    self.named(where, text, "decisions still open", $.tuple(["owner", "needed by", "if nobody decides"]));
  }

  // ---- the documents of the whole round
  capacity(d, where, text) {
    const self = this;
    let r, at, n, left, i, team, size, what, live, ready;
    if (!$.T(re.search(String.raw`(?m)^Unit:[ \t]*\w`, text))) {
      self.fail(`${$.str(where)}: no \`Unit:\` line (person-weeks, bolts)`);
    }
    const [room, need] = [$.dict(), $.dict()];
    for (r of $.iter(self.named(where, text, "capacity"))) {
      at = `${$.str(P.first(r))} ${$.str($.or(quarter($.get(r, "quarter")), () => told(r, "quarter")))}`;
      n = $.arr($.tuple(["people", "weeks", "time off", "ongoing work", "support and bau", "available"])).map((c) => number($.get(r, c)));
      if ($.in_(null, n) || !$.T(quarter($.get(r, "quarter")))) {
        self.fail(`${$.str(where)}: ${$.str(at)} needs a quarter (Q2 2027) and a number in every column`);
        continue;
      }
      left = $.minus($.minus($.minus($.times($.at(n, 0), $.at(n, 1)), $.at(n, 2)), $.at(n, 3)), $.at(n, 4));
      if ($.gt($.abs($.minus(left, $.at(n, 5))), 0.05)) {
        self.fail(`${$.str(where)}: ${$.str(at)} has ${$.fmt(left, "g")} available, not ${$.fmt($.at(n, 5), "g")}`);
      }
      if ($.le($.at(n, 4), 0)) {
        self.fail(`${$.str(where)}: ${$.str(at)} keeps nothing for support and daily work; no team has none`);
      }
      $.put(room, at, left);
    }
    const plan = $.dict($.arr(P.rows(text, "roadmap")).map((r) => [R.item(r), r]));
    const chosen = $.arr($.items(plan)).filter(([i, r]) => $.lower(told(r, "decision")) === "in").map(([i, r]) => i);
    const effort = $.dict();
    for (r of $.iter(P.rows(text, "demand"))) {
      [i, team, size] = [R.item(r), told(r, "team"), number($.get(r, "effort"))];
      at = `${$.str(team)} ${$.str($.or(quarter($.get(r, "quarter")), () => told(r, "quarter")))}`;
      if (!$.in_(i, chosen)) {
        continue;
      }
      if (size == null || $.le(size, 0)) {
        self.fail(`${$.str(where)}: ${$.str(i)} effort for ${$.str(at)} is not a number above 0`);
        continue;
      }
      if (!$.in_(at, room)) {
        self.fail(`${$.str(where)}: no capacity row for ${$.str(at)}, which ${$.str(i)} needs`);
      }
      if ($.T(blank(told(r, "confirmed by")))) {
        self.fail(`${$.str(where)}: nobody from ${$.str(team)} confirmed the effort of ${$.str(i)}`);
      }
      $.put(need, at, $.plus($.get(need, at, 0), size));
      $.put(effort, i, $.plus($.get(effort, i, 0), size));
    }
    for ([at, size] of $.iter($.items(need))) {
      if ($.in_(at, room) && $.gt(size, $.plus($.at(room, at), 0.05))) {
        self.fail(`${$.str(where)}: ${$.str(at)} is over by ${$.fmt($.minus(size, $.at(room, at)), "g")}: ${$.fmt(size, "g")} wanted, ${$.fmt($.at(room, at), "g")} available`);
      }
    }
    const dated = $.arr(P.rows(text, "milestones")).filter((r) => $.T(quarter($.get(r, "quarter"))) && !$.T(blank(told(r, "milestone")))).map((r) => R.item(r));
    for (i of $.iter($.map(R.item, R.items(d)))) {
      if (!$.in_(i, plan)) {
        self.fail(`${$.str(where)}: ${$.str(i)} is not in the roadmap`);
        continue;
      }
      r = $.at(plan, i);
      if (!$.T(self.one_of(where, `${$.str(i)} decision`, told(r, "decision"), $.tuple(["in", "later", "drop"])))) {
        continue;
      }
      if (!$.in_(i, chosen)) {
        if ($.T(blank(told(r, "why")))) {
          self.fail(`${$.str(where)}: ${$.str(i)} is '${$.str(told(r, "decision"))}' with no reason`);
        }
        continue;
      }
      self.span(where, i, told(r, "start"), told(r, "go-live"));
      if (!$.in_(i, effort)) {
        self.fail(`${$.str(where)}: ${$.str(i)} is in, with no demand on any team`);
      }
      if (!$.in_(i, dated)) {
        self.fail(`${$.str(where)}: ${$.str(i)} is in, with no milestone in a quarter`);
      }
      self.against_assessment(where, i, r, $.get(effort, i));
    }
    for (r of $.iter(self.named(where, text, "dependencies", $.tuple(["needs", "from", "ready by"])))) {
      [i, what, live] = [R.item(r), told(r, "needs"), period(told($.get(plan, R.item(r), $.dict()), "go-live"))];
      if ($.T(self.one_of(where, `'${$.str(what)}' state`, told(r, "state"), READY)) && $.in_(i, chosen)) {
        if ($.in_($.lower(told(r, "state")), $.tuple(["asked", "unknown"]))) {
          self.warn(`${$.str(where)}: '${$.str(what)}' is not agreed yet, and ${$.str(i)} is in`);
        }
        ready = period(told(r, "ready by"));
        if ($.T(ready) && $.T(live) && $.gt($.at(ready, 0), $.at(live, 1))) {
          self.fail(`${$.str(where)}: '${$.str(what)}' is ready after ${$.str(i)} goes live`);
        }
      }
    }
  }

  /** The final plan next to the first estimate: a start that was not possible, or an effort that moved a lot. */
  against_assessment(where, i, row, effort) {
    const self = this;
    const text = P.text_of(os.path.join(P.folder(self.cfg), i, "assessment.md"));
    const first = $.first(P.rows(text, "summary"), (r) => ($.lower(P.first(r)) === "earliest start" && $.len(r) > 1), (r) => $.at($.list($.values(r)), 1), "");
    const [can, does] = [period(first), period(told(row, "start"))];
    if ($.T(can) && $.T(does) && $.lt($.at(does, 1), $.at(can, 0))) {
      self.fail(`${$.str(where)}: ${$.str(i)} starts before its assessment says it can (${$.str(first)})`);
    }
    const likely = $.sum($.arr(P.rows(text, "estimate")).map((r) => $.or(number($.get(r, "likely")), () => 0)));
    if ($.T(likely) && $.T(effort) && $.gt($.abs($.minus(effort, likely)), $.times(FAR, likely)) && $.T(blank(told(row, "why")))) {
      self.warn(`${$.str(where)}: ${$.str(i)} needs ${$.fmt(effort, "g")} here and ${$.fmt(likely, "g")} in its assessment; say why in the roadmap`);
    }
  }

  readiness(d, where, text) {
    const self = this;
    let said, at, r;
    const verdict = $.dict($.arr(self.named(where, text, "verdicts", $.tuple(["verdict", "why"]))).map((r) => [R.item(r), r]));
    const terms = $.arr(P.rows(text, "conditions")).filter((r) => $.in_(R.item(r), verdict));
    for (const i of $.iter($.map(R.item, R.items(d)))) {
      said = $.lower(told($.get(verdict, i, $.dict()), "verdict"));
      if (!$.in_(i, verdict)) {
        self.fail(`${$.str(where)}: ${$.str(i)} has no verdict`);
      } else if (said && $.T(self.one_of(where, `${$.str(i)} verdict`, said, VERDICTS))) {
        if (said === "ready") {
          for (const key of $.iter($.tuple(["prd", "assessment", "alignment", "capacity"]))) {
            at = R.progress(d, key, i, self.cfg);
            if (at !== "done") {
              self.fail(`${$.str(where)}: ${$.str(i)} is called ready, but its ${$.str(key)} is ${$.str(at)}`);
            }
          }
        }
        if (said === "ready with conditions" && !$.in_(i, terms.map((r) => R.item(r)))) {
          self.fail(`${$.str(where)}: ${$.str(i)} is ready with conditions, and none is written`);
        }
      }
    }
    for (r of $.iter(terms)) {
      if ($.T(blank(told(r, "owner")))) {
        self.fail(`${$.str(where)}: the condition on ${$.str(R.item(r))} has no owner`);
      }
      if (!$.T(R.day(told(r, "due")))) {
        self.fail(`${$.str(where)}: the condition on ${$.str(R.item(r))} has no due date (YYYY-MM-DD)`);
      }
    }
  }

  /** One document: `name` is its initiative, or None for a document of the whole round `d`. */
  step(key, name, path, d, must) {
    const self = this;
    const where = $.replace(os.path.relpath(path, P.folder(self.cfg)), os.sep, "/");
    if (!os.path.isfile(path)) {
      if ($.T(must)) {
        self.fail(`${where} does not exist`);
      }
      return;
    }
    const there = (key === "alignment" ? re.search(String.raw`(?m)^Already aligned:[ \t]*(\S.*)$`, P.text_of(path)) : null);
    const text = self.document(path, ($.T(there) ? $.tuple([]) : $.at(SECTIONS, key)));
    if ($.T(there)) {
      if (P.state(path) !== "approved") {
        self.fail(`${where}: already aligned, but no business owner is named in \`Status: Approved by <person> on <date>\``);
      }
      self.note(`${where}: skipped: already aligned (${$.strip(there.group(1))})`);
    } else if ($.T(text) && $.T(name)) {
      self.resolved(where, name, text);
      if (key === "assessment") {
        self.assessment(name, where, text);
      } else if (key === "alignment") {
        self.alignment(name, where, text);
      }
    } else if ($.T(text) && key === "capacity") {
      self.capacity(d, where, text);
    } else if ($.T(text)) {
      self.readiness(d, where, text);
    }
  }

}

export function main() {
  let _, shared, d, names, key, i;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--round", { help: "one round: its folder name in aidlc/product/planning/" });
  ap.add_argument("--step", { choices: [...$.arr(R.STEPS)], help: "one step, whose documents must exist (default: every one that exists)" });
  ap.add_argument("--item", { help: "one initiative; with --step it needs no round" });
  ap.add_argument("--today", { help: "the date to compare deadlines with (default: today)" });
  const a = ap.parse_args();
  const today = ($.T(a.today) ? R.day(a.today) : datetime.date.today());
  if (!$.T(today)) {
    ap.error("--today is a date like 2027-01-12");
  }
  const c = new Plan(aidlc_config.load());
  let every = R.rounds(c.cfg);
  if ($.T(a.round)) {
    every = $.arr(every).filter((d) => os.path.basename(d) === a.round);
  } else {
    every = $.or($.arr(every).filter((d) => $.T(R.is_open(d))), () => $.slice(every, -1));
  }
  let grid = [];
  if ($.T(a.item) && $.T($.bound(a, "step")) && !$.T($.at($.at(R.STEPS, $.bound(a, "step")), 2))) {
    c.step($.bound(a, "step"), a.item, os.path.join(P.folder(c.cfg), a.item, $.at($.at(R.STEPS, $.bound(a, "step")), 0)), null, true);
    every = [];
  } else if (!$.T(every)) {
    c.fail(`no round.md in ${os.path.relpath(P.folder(c.cfg), $.at(c.cfg, "_repo_root"))}/planning/${$.str($.or(a.round, () => "<round>"))}/: start with /aidlc-planning`);
  }
  for (d of $.iter(every)) {
    c.round_file(d);
    names = $.arr($.map(R.item, R.items(d))).filter((i) => $.in_(a.item, $.tuple([null, i])));
    if ($.T(a.item) && !(names.length > 0)) {
      c.fail(`${$.str(a.item)} is not in the round ${os.path.basename(d)}`);
    }
    for ([key, [, _, shared]] of $.iter($.items(R.STEPS))) {
      if ($.in_($.bound(a, "step"), $.tuple([null, key]))) {
        for (i of $.iter(($.T(shared) ? [null] : names))) {
          c.step(key, i, R.path_of(d, key, $.or(i, () => ""), c.cfg), d, $.eq($.bound(a, "step"), key));
        }
      }
    }
    if (!$.T($.bound(a, "step"))) {
      c.late(d, today);
    }
    grid = $.iadd(grid, [`\n| ${os.path.basename(d)} | ${$.join(" | ", R.STEPS)} |`, ($.times("|---", ($.len(R.STEPS) + 1)) + "|")]);
    grid = $.iadd(grid, names.map((i) => `| ${$.str(i)} | ${$.join(" | ", $.arr(R.STEPS).map((key) => R.progress(d, key, i, c.cfg)))} |`));
  }
  $.print(`# Planning check (${($.join(", ", c.read) || "nothing read")})\n`);
  $.print(($.join("\n", c.found) || "No findings."));
  if (grid.length > 0) {
    $.print($.join("\n", grid));
  }
  $.print(`\nResult: ${($.T(c.fails) ? "FAIL" : "PASS")} (${$.str(c.fails)} error(s), ${$.str(c.warns)} warning(s))`);
  sys.exit(($.T(c.fails) ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
