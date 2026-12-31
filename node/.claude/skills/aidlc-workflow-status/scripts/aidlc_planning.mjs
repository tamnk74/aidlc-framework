#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-workflow-status/scripts/aidlc_planning.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "./aidlc_rt.mjs";
import * as P from "./aidlc_product.mjs";
import * as S from "./aidlc_specs.mjs";
const { datetime, os, re } = $.std;
/*Read a planning round: which initiatives are planned together, through which steps, by when, and how far each one is.

aidlc/product/planning/<round>/ holds round.md (steps, deadlines, items), capacity.md and readiness.md; each item is an
initiative folder of aidlc/product/ with its prd.md, assessment.md and alignment.md. Shared by planning_check.mjs and
aidlc_status.mjs, so both read a round the same way. No output of its own: import it. A missing file reads as empty. */

// step -> (its document, the command that writes it, whether one document covers every item)
export const STEPS = $.dict({
  prd: $.tuple(["prd.md", "/aidlc-prd", false]), assessment: $.tuple(["assessment.md", "/aidlc-assess", false]),
  alignment: $.tuple(["alignment.md", "/aidlc-align", false]), capacity: $.tuple(["capacity.md", "/aidlc-capacity", true]),
  readiness: $.tuple(["readiness.md", "/aidlc-planning-review", true]),
});
export const STATES = $.dict({ missing: "not started", draft: "draft", unclear: "draft", approved: "done" });
export const LISTS = $.dict({ capacity: "roadmap", readiness: "verdicts" });  // where a shared document names each item
/** The round folders, oldest name first. */
export function rounds(cfg) {
  const root = os.path.join(P.folder(cfg), "planning");
  const names = (os.path.isdir(root) ? $.sorted(os.listdir(root)) : []);
  return names.filter((n) => os.path.isfile(os.path.join(root, n, "round.md"))).map((n) => os.path.join(root, n));
}

export function is_open(d) {
  return P.state(os.path.join(d, "readiness.md")) !== "approved";
}

export function item(row) {
  return $.strip($.get(row, "item", ""), "` ");
}

/** The rows of the round's Steps table, each with its step as `key`. */
export function steps(d) {
  const found = S.table_rows(S.section(P.text_of(os.path.join(d, "round.md")), "steps"), String.raw`^\d+$`);
  return $.arr(found).map((r) => $.dict([...$.items(r), ["key", $.removesuffix($.lower($.strip($.get(r, "document", ""), "` ")), ".md")]]));
}

/** The items of the round; with `every`, also those taken out of it. */
export function items(d, every = false) {
  const found = $.arr(P.rows(P.text_of(os.path.join(d, "round.md")), "items")).filter((r) => $.T(item(r)));
  return found.filter((r) => $.T(every) || $.startswith($.lower($.strip($.get(r, "in round", ""))), "yes"));
}

export function path_of(d, key, name, cfg) {
  return os.path.join(($.T($.at($.at(STEPS, key), 2)) ? d : os.path.join(P.folder(cfg), name)), $.at($.at(STEPS, key), 0));
}

/** A `Reviewed with: <person> on <date>` line: a draft PRD that the business owner has seen. */
export function reviewed(path) {
  const m = re.search(String.raw`(?mi)^Reviewed with:[ \t]*(\S.*?) on \d{4}-\d{2}-\d{2}\b`, S.read(path));
  return ($.bool(m) && !$.T($.search(P.NOT_A_PERSON, m.group(1))));
}

/** How far one item is in one step: not started, draft or done. */
export function progress(d, key, name, cfg) {
  const path = path_of(d, key, name, cfg);
  if ($.in_(key, LISTS) && !$.in_(name, $.arr(P.rows(P.text_of(path), $.at(LISTS, key))).map((r) => item(r)))) {
    return "not started";
  }
  return (key === "prd" && $.T(reviewed(path)) ? "done" : $.at(STATES, P.state(path)));
}

/** A full date (2027-01-12), or None. */
export function day(v) {
  try {
    return ($.T(re.match(String.raw`\s*\d{4}-\d{2}-\d{2}\s*$`, $.or(v, () => ""))) ? datetime.date.fromisoformat($.strip($.or(v, () => ""))) : null);
  } catch ($$e) {
    if ($.is_error($$e, $.ValueError)) {
      return null;
    } else {
      throw $$e;
    }
  }
}

/** One line for each open round: the first step that is not finished, what is late, and what comes next. */
export function summary(cfg, today = null) {
  let out, name, listed, plan, said, late, step, s, left, due, doc, command, shared, new_, at;
  [today, out] = [$.or(today, () => datetime.date.today()), []];
  for (const d of $.iter(rounds(cfg))) {
    if (!$.T(is_open(d))) {
      continue;
    }
    [name, listed, plan] = [os.path.basename(d), $.arr(items(d)).map((r) => item(r)), $.arr(steps(d)).filter((s) => $.in_($.at(s, "key"), STEPS))];
    [said, late, step] = [`planning ${name}: ${$.str($.len(listed))} item(s)`, [], ""];
    for (s of $.iter(plan)) {
      left = listed.flatMap((i) => [progress(d, $.at(s, "key"), i, cfg)].filter((at) => at !== "done").map((at) => $.tuple([i, at])));
      due = day($.get(s, "deadline"));
      if (left.length > 0 && $.T(due) && $.lt(due, today)) {
        $.append(late, `step ${$.str(P.first(s))} (${$.str($.at(s, "key"))})`);
      }
      if (left.length > 0 && !step) {
        [doc, command, shared] = $.unpack($.at(STEPS, $.at(s, "key")), 3);
        said += `; step ${$.str(P.first(s))} of ${$.str($.len(plan))} (${$.str($.at(s, "key"))}) ${$.str(($.len(listed) - $.len(left)))} done, due ${$.str($.get(s, "deadline", ""))}`;
        new_ = left.filter(([i, at]) => at === "not started").map(([i, at]) => i);
        at = $.replace(os.path.relpath(path_of(d, $.at(s, "key"), $.at($.at(left, 0), 0), cfg), P.folder(cfg)), os.sep, "/");
        step = (new_.length > 0 ? `${$.str(command)} ${$.str(($.T(shared) ? name : $.at(new_, 0)))}` : `${at}, for review by ${$.str($.get(s, "who", ""))}`);
      }
    }
    if (!(listed.length > 0) || !(plan.length > 0)) {
      step = `/aidlc-planning ${name}, to fill in its steps and items`;
    }
    $.append(out, ((said + (late.length > 0 ? `. Late: ${$.join(", ", late)}` : "")) + (step ? `. Next: ${step}` : "")));
  }
  return out;
}
