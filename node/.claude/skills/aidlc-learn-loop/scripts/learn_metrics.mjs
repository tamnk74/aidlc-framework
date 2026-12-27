#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-learn-loop/scripts/learn_metrics.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as C from "../../aidlc-workflow-status/scripts/aidlc_curate.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, datetime, glob, json, os, re } = $.std;
const __doc__ = `Measure whether the learn loop works: recurrence of each defect class before and after its rule, and the
classes that keep coming back with no rule.

Usage: learn_metrics.mjs [--format md|json] [--out aidlc/curate/learn-metrics.md]

Defects come from every feature's defects/ folder (their \`Defect class:\` line, written by
results_tool.mjs defect --class). For each learned rule, it counts that class's defects per 30 days before
and after the rule's Added date, and how many of them escaped (Escaped: yes, or found on the default branch or in production).
It also checks that every skill the loop created (a SKILL.md with a \`Learned from:\` line) has evals.
WARN: an active rule whose class recurred after it was added (the rule does not catch it: sharpen it or add a
      test); a class with 2 or more defects and no rule (a candidate); defects with no class (they cannot be
      measured); a learned skill without an evals/ folder.
Never FAILs: these are signals for the person to review at the Curate review, not a gate.
`;

// shared readers
export function rate(n, days) {
  return ($.gt(days, 0) ? $.round($.over($.times(n, 30), days), 2) : null);
}

export function main() {
  let ds, r, added, same, before, after, d, k, m, has, text, L;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--format", { choices: $.tuple(["md", "json"]), default: "md" });
  ap.add_argument("--out");
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = $.or(a.repo, () => $.get(cfg, "_repo_root", "."));
  const today = datetime.date.today();
  const defects = C.all_defects(cfg);
  const rules = $.arr(C.learned_rules(repo)).filter((r) => $.at(r, "status") !== "retired");
  const dated = $.arr(defects).filter((d) => $.T($.at(d, "date"))).map((d) => datetime.date.fromisoformat($.at(d, "date")));
  const first = $.min(dated, { default: today });
  const [rows, warns] = [[], []];
  for (r of $.iter(rules)) {
    try {
      added = datetime.date.fromisoformat($.at(r, "added"));
    } catch ($$e) {
      if ($.is_error($$e, $.ValueError)) {
        $.append(warns, `${$.str($.at(r, "id"))}: Added '${$.str($.at(r, "added"))}' is not a date`);
        continue;
      } else {
        throw $$e;
      }
    }
    same = $.arr(defects).filter((d) => $.eq($.at(d, "class"), $.at(r, "class")) && $.T($.at(d, "date")));
    before = same.filter((d) => $.lt(datetime.date.fromisoformat($.at(d, "date")), added));
    after = same.filter((d) => $.ge(datetime.date.fromisoformat($.at(d, "date")), added));
    $.append(rows, $.dict({
      rule: $.at(r, "id"), class: $.at(r, "class"), status: $.at(r, "status"), added: $.at(r, "added"),
      before: $.len(before), after: $.len(after),
      before_per_30d: rate($.len(before), $.minus(added, first).days),
      after_per_30d: rate($.len(after), $.minus(today, added).days),
      escaped_after: $.sum(after.filter((d) => $.T($.at(d, "escaped"))).map((d) => 1)),
      recurred: after.map((d) => $.at(d, "id")),
    }));
    if (after.length > 0 && $.at(r, "status") === "active") {
      $.append(warns, `${$.str($.at(r, "id"))} (${$.str($.at(r, "class"))}) is active and the class recurred after it: ${$.join(", ", after.map((d) => $.at(d, "id")))}`);
    }
  }
  const ruled = $.set(rules.map((r) => $.at(r, "class")));
  const classes = $.dict();
  for (d of $.iter(defects)) {
    $.append($.setdefault(classes, $.or($.at(d, "class"), () => "(none)"), []), d);
  }
  for ([k, ds] of $.iter($.sorted($.items(classes)))) {
    if (k === "(none)") {
      $.append(warns, `${$.str($.len(ds))} defect(s) without a \`Defect class:\` line: ${$.join(", ", $.arr($.slice(ds, null, 8)).map((d) => $.at(d, "id")))}`);
    } else if ($.len(ds) >= 2 && !$.in_(k, ruled)) {
      $.append(warns, `class '${$.str(k)}' has ${$.str($.len(ds))} defects and no learned rule (a candidate for /aidlc-learn)`);
    }
  }
  const skills = [];
  for (const p of $.iter(glob.glob(os.path.join(repo, ".claude", "skills", "*", "SKILL.md")))) {
    m = re.search(String.raw`(?m)^Learned from:\s*(.+)$`, $.open(p, { encoding: "utf-8" }).read());
    if ($.T(m)) {
      has = os.path.isdir(os.path.join(os.path.dirname(p), "evals"));
      $.append(skills, $.dict({ skill: os.path.basename(os.path.dirname(p)), from: $.strip(m.group(1)), evals: has }));
      if (!has) {
        $.append(warns, `skill ${$.str($.at($.at(skills, -1), "skill"))} was learned from ${$.str($.at($.at(skills, -1), "from"))} and has no evals/`);
      }
    }
  }
  const esc = $.arr(defects).filter((d) => $.T($.at(d, "escaped")));
  const data = $.dict({
    date: $.str(today), defects: $.len(defects), escaped: $.len(esc),
    classes: $.dict($.arr($.items(classes)).map(([k, v]) => [k, $.len(v)])), rules: rows, learned_skills: skills, warnings: warns,
  });
  if ($.method(a, "format") === "json") {
    text = json.dumps(data, { indent: 2 });
  } else {
    L = [
      `# Learn loop metrics (${$.str(today)})`, "",
      `Defects: ${$.str($.len(defects))}, escaped: ${$.str($.len(esc))}. Rules: ${$.str($.len(rules))} (${$.str($.sum(rules.map((r) => $.at(r, "status") === "active")))} active).`, "",
      "| Rule | Class | Status | Added | Before | After | Per 30 days before → after | Escaped after |",
      "|---|---|---|---|---|---|---|---|",
    ];
    for (r of $.iter(rows)) {
      $.append(L, `| ${$.str($.at(r, "rule"))} | ${$.str($.at(r, "class"))} | ${$.str($.at(r, "status"))} | ${$.str($.at(r, "added"))} | ${$.str($.at(r, "before"))} | ${$.str($.at(r, "after"))} | ${$.str(($.at(r, "before_per_30d") != null ? $.at(r, "before_per_30d") : "n/a"))} → ${$.str(($.at(r, "after_per_30d") != null ? $.at(r, "after_per_30d") : "n/a"))} | ${$.str($.at(r, "escaped_after"))} |`);
    }
    L = $.iadd(L, ["", ("Defects by class: " + ($.join(", ", $.sorted($.items(classes)).map(([k, v]) => `${$.str(k)} ${$.str($.len(v))}`)) || "none recorded"))]);
    if (skills.length > 0) {
      L = $.iadd(L, ["", ("Learned skills: " + $.join(", ", skills.map((s) => `${$.str($.at(s, "skill"))} (from ${$.str($.at(s, "from"))}, evals ${($.T($.at(s, "evals")) ? "yes" : "NO")})`)))]);
    }
    L = $.iadd(L, $.plus([""], warns.map((w) => `- WARN: ${$.str(w)}`)));
    text = ($.join("\n", L) + "\n");
  }
  $.print(text);
  if ($.T(a.out)) {
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), { exist_ok: true });
    $.open(a.out, "w", { encoding: "utf-8" }).write(text);
  }
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
