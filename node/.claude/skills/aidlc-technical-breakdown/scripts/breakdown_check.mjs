#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-technical-breakdown/scripts/breakdown_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, os, re, sys } = $.std;
const __doc__ = `Check a technical breakdown: components with one owner per piece of data, a seam per dependency, steps in a workable order.

Usage: breakdown_check.mjs --root aidlc/specs/NNN-slug [--file construction/breakdown.md] [--repo .]

Reads the \`## Components\` (CMP-n), \`## Seams\` (SEAM-n) and \`## Steps\` (STEP-n) tables, and construction/tasks.md once it exists.
FAIL: no Status line; an Outcome, Today or Cuts not made section missing or empty; no component row; a duplicate or unknown ID;
      an empty Responsibility; a component that serves no requirement and does not say what it \`keeps:\`; data with two owners; a dependency cycle; a dependency with no seam; a seam with no contract, failure
      behaviour or proof; a file that does not exist and is not marked \`(new)\`; an unknown with no SPK-n;
      a component in no step; a step that needs itself or a later one; a step with no Verify or Undo;
      tasks planned with no steps; a step with no task; a task that depends on a task of a later step.
WARN: a file or folder in two components; a file named under Today that is in no component; a Must story or FR no component
      serves; an SPK-n with no row in spikes.md yet, still open once there are steps, or already answered; more than nine
      components; no steps yet; a seam nobody depends on; a component built before one it depends on; a one-way step, and one with
      steps after it that go both ways; a task that names no step.
Exit 1 on any FAIL. It shows the breakdown is consistent, not that the cuts are good: a person judges that.
`;

// shared readers
export const SERVED = String.raw`(?<![\w-])(?:N?FR-\d+|US-\d+(?:\.\d+)?)`;
export const ONE_WAY = re.compile(String.raw`(?i)^one-way\b\W*`);
export const NEVER = re.compile(String.raw`(?i)^(it |this |that )?(won't|will not|can't|cannot|can not|never|does not|doesn't)( ever)?( fails?| happens?)?\W*$`);
export function empty(v) {
  return ($.in_($.lower($.strip($.strip(v), ".")), $.tuple(["", "-", "–", "—", "none", "n/a", "tbd", "todo", "?"])) || $.bool(re.fullmatch("<[^>]*>", $.strip(v))));
}

/** Every ID of one kind in a cell, in order, without repeats. */
export function cids(kind, text) {
  return $.list($.fromkeys(re.findall(`(?<![\\w-])${$.str(kind)}-\\d+\\b`, text)));
}

/** One dependency cycle as a list of IDs, or []. */
export function cycle(graph) {
  let c;
  const done = $.set();
  function walk(n, path) {
    let found;
    if ($.in_(n, path)) {
      return $.plus($.slice(path, $.index(path, n)), [n]);
    }
    if ($.in_(n, done)) {
      return [];
    }
    for (const m of $.iter($.get(graph, n, $.tuple([])))) {
      if ($.T((found = walk(m, $.plus(path, [n]))))) {
        return found;
      }
    }
    $.add(done, n);
    return [];
  }
  return $.first(graph, (n) => ($.T((c = walk(n, [])))), (n) => c, []);
}

/** {normal form: as written} of an Owns cell. Brackets hold parts of the data: `products` (sku, price) is products.sku and products.price. */
export function owned(cell) {
  let head, _, parts, name, key;
  const out = $.dict();
  const plain = (v) => $.join(" ", $.split($.lower($.replace(v, "`", ""))));
  for (const d of $.iter(($.T(empty(cell)) ? [] : re.split(String.raw`,(?![^()]*\))`, cell)))) {
    [head, _, parts] = $.unpack($.partition(d, "("), 3);
    name = ($.ge($.count(head, "`"), 2) ? $.at($.split(head, "`"), 1) : head);  // `refunds` table: what is in backticks is the name
    key = re.sub(" (tables?|columns?|files?|topics?|caches?|queues?|buckets?)$", "", plain(name));
    if (key) {
      $.update(out, $.or($.dict(re.split("[,;]", $.rstrip(parts, ") ")).filter((p) => $.T(plain(p))).map((p) => [`${key}.${$.str(plain(p))}`, $.strip(d)])), () => $.dict([[key, $.strip(d)]])));
    }
  }
  return out;
}

/** a and b are the same thing, or one is part of the other (`products` and `products.on_hand`, `src/` and `src/a.py`). */
export function inside(a, b, sep) {
  [a, b] = [$.rstrip(a, sep), $.rstrip(b, sep)];
  return ($.eq(a, b) || $.startswith(a, $.plus(b, sep)) || $.startswith(b, $.plus(a, sep)));
}

/** [(path, is new)] from a Files cell: `a/b.ts` (new), `src/c/` */
export function files(cell) {
  return re.findall("`([^`]+)`(\\s*\\(new\\))?", cell).map(([p, new_]) => $.tuple([$.strip(p), $.bool(new_)]));
}

/** The rows keyed by their ID, with a FAIL for each ID used twice. */
export function by_id(rows, col, fails) {
  let i;
  const out = $.dict();
  for (const r of $.iter(rows)) {
    i = $.or($.get(r, col), () => $.next($.iter($.values(r))));
    if ($.in_(i, out)) {
      $.append(fails, `${$.str(i)}: duplicate ID`);
    }
    $.setdefault(out, i, r);
  }
  return out;
}

export function components(text, F, repo, fails, warns) {
  let c, r, ids, asked, s, loop;
  const rows = by_id(S.table_rows(S.section(text, "Components"), String.raw`^CMP-\d+$`), "id", fails);
  const stories = S.stories(F);
  const known = $.bitor($.bitor($.set(S.requirements(F)), $.set(stories)), $.set($.arr($.values(stories)).flatMap((s) => $.list($.at(s, "acs")))));
  const spikes = $.dict($.arr(S.table_rows(S.read(os.path.join(F, "construction", "spikes.md")), String.raw`^SPK-\d+$`)).map((r) => [$.get(r, "id"), $.lower($.strip($.get(r, "status", "")))]));
  const ordered = $.bool(S.table_rows(S.section(text, "Steps"), String.raw`^STEP-\d+$`));
  let [owner, at, served, graph] = [$.dict(), $.dict(), $.set(), $.dict()];
  for ([c, r] of $.iter($.items(rows))) {
    if ($.T(empty($.get(r, "responsibility", "")))) {
      $.append(fails, `${$.str(c)}: no Responsibility: say in one sentence what it does`);
    }
    ids = re.findall(SERVED, $.get(r, "serves", ""));
    served = $.ior(served, $.set(ids.map((i) => $.at($.split(i, "."), 0))));
    if (!(ids.length > 0) && !$.T(re.search(String.raw`(?i)\bkeeps:\s*\w`, $.get(r, "serves", "")))) {
      $.append(fails, `${$.str(c)}: Serves names no FR, NFR or US ID. New work needs one (R1); for something that only has to go on working, write \`keeps: <what>\``);
    }
    fails = $.iadd(fails, ids.filter((i) => !$.in_(i, known)).map((i) => `${$.str(c)}: Serves cites ${$.str(i)}, which this feature does not have`));
    for (const [key, said] of $.iter($.items(owned($.get(r, "owns", ""))))) {
      for (const [other, [who, theirs]] of $.iter($.items(owner))) {
        if (!$.eq(who, c) && $.T(inside(key, other, "."))) {
          $.append(fails, (`${$.str(c)}: owns ${$.str(said)}, and ${$.str(who)} owns ${$.str(theirs)}: one of them is the only writer, the other asks it` + ($.eq(key, other) ? "" : ". If each owns some columns, name them: `table` (a, b)")));
          break;
        }
      }
      $.setdefault(owner, key, $.tuple([c, said]));
    }
    for (const [path, new_] of $.iter(files($.get(r, "files", "")))) {
      if (!$.T(new_) && !os.path.exists(os.path.join(repo, path))) {
        $.append(fails, `${$.str(c)}: ${$.str(path)} does not exist (mark it \`(new)\`, or correct the path)`);
      }
      for (const [other, who] of $.iter($.items(at))) {
        if (!$.eq(who, c) && $.T(inside(path, other, "/"))) {
          $.append(warns, `${$.str(path)} (${$.str(c)}) and ${$.str(other)} (${$.str(who)}) overlap: they cannot be built at the same time`);
        }
      }
      $.setdefault(at, path, c);
    }
    $.put(graph, c, cids("CMP", $.get(r, "depends on", "")));
    fails = $.iadd(fails, $.arr($.at(graph, c)).filter((d) => !$.in_(d, rows)).map((d) => `${$.str(c)}: depends on ${$.str(d)}, which is not in the table`));
    if (!$.T(empty($.get(r, "unknowns", "")))) {
      asked = cids("SPK", $.at(r, "unknowns"));
      if (!$.T(asked)) {
        $.append(fails, `${$.str(c)}: the unknown '${$.str($.slice($.at(r, "unknowns"), null, 60))}' has no SPK-n (run aidlc-spike)`);
      }
      for (s of $.iter(asked)) {
        if (!$.in_(s, spikes)) {
          $.append((ordered ? fails : warns), (`${$.str(c)}: ${$.str(s)} has no row in construction/spikes.md` + (ordered ? "" : " yet: aidlc-spike is next")));
        } else if ($.in_($.at(spikes, s), $.tuple(["planned", "running"]))) {
          if (ordered) {
            $.append(warns, `${$.str(c)}: ${$.str(s)} is not answered, and its answer can change the order of the steps`);
          }
        } else {
          $.append(warns, `${$.str(c)}: ${$.str(s)} is ${$.str($.at(spikes, s))}: take it out of Unknowns, and check what the answer changes here`);
        }
      }
    }
  }
  if ($.T((loop = cycle(graph)))) {
    $.append(fails, (("dependency cycle: " + $.join(" -> ", loop)) + " (merge them, or turn one dependency round with an event or a callback)"));
  }
  if ($.len(rows) > 9) {
    $.append(warns, `${$.str($.len(rows))} components: probably more than one feature; propose separate feature folders`);
  }
  // served by its own ID or by an FR it traces to. An NFR is shared by many stories, so it does not count
  let left = $.arr($.items(stories)).filter(([s, d]) => $.T(S.is_must(d)) && !$.in_(s, served) && !$.T($.bitand(served, $.set($.arr($.at(d, "traces")).filter((t) => $.startswith(t, "FR")))))).map(([s, d]) => s);
  left = $.iadd(left, $.arr($.items(S.requirements(F))).filter(([i, d]) => $.startswith(i, "FR") && $.at(d, "priority") === "Must" && !$.in_(i, served) && !($.arr($.items(stories)).some(([k, s]) => ($.in_(k, served)) && ($.in_(i, $.at(s, "traces")))))).map(([i, d]) => i));
  if ($.T(rows) && left.length > 0) {
    $.append(warns, `no component serves ${$.join(", ", left)}: add it, or say under \`## Outcome\` that it is outside this breakdown`);
  }
  const here = S.section(text, "Components");  // a line below the table may say why a file belongs to nobody
  const seen = $.arr($.fromkeys(re.findall("`([\\w./-]+\\.\\w+)(?::[\\d,-]+)?`", S.section(text, "Today")))).filter((p) => os.path.isfile(os.path.join(repo, p)) && !$.endswith(p, ".md") && !$.T(D.is_test(p)));
  const loose = seen.filter((p) => !$.in_(`\`${$.str(p)}\``, here) && !($.arr(at).some((f) => $.T(inside(p, f, "/")))));
  if ($.T(rows) && loose.length > 0) {
    $.append(warns, `named under Today, but in no component: ${$.join(", ", loose)}. Who changes them, or why do they not change?`);
  }
  return $.tuple([rows, graph]);
}

export function seams(text, rows, graph, fails, warns) {
  let ends, back;
  const out = by_id(S.table_rows(S.section(text, "Seams"), String.raw`^SEAM-\d+$`), "id", fails);
  const joined = $.set();
  for (const [s, r] of $.iter($.items(out))) {
    ends = cids("CMP", $.get(r, "between", ""));
    if ($.len(ends) !== 2) {
      $.append(fails, `${$.str(s)}: Between must be \`CMP-a -> CMP-b\`, where CMP-a depends on CMP-b`);
    } else {
      $.add(joined, $.tuple(ends));
      fails = $.iadd(fails, $.arr(ends).filter((e) => !$.in_(e, rows)).map((e) => `${$.str(s)}: ${$.str(e)} is not in the components table`));
      if ($.arr(ends).every((e) => $.in_(e, rows)) && !$.in_($.at(ends, 1), $.at(graph, $.at(ends, 0)))) {
        back = $.in_($.at(ends, 0), $.at(graph, $.at(ends, 1)));
        $.append(warns, (`${$.str(s)}: ${$.str($.at(ends, 0))} does not say it depends on ${$.str($.at(ends, 1))}` + (back ? " (the arrow points the wrong way?)" : "")));
      }
    }
    for (const [col, ask] of $.iter($.tuple([
      $.tuple(["contract", "the function, route, event or table, by name"]),
      $.tuple(["when it fails", "what the caller does when the other side is slow, wrong or gone"]),
      $.tuple(["proved by", "the test that needs only one side"]),
    ]))) {
      if ($.T(empty($.get(r, col, "")))) {
        $.append(fails, `${$.str(s)}: no \`${$.capitalize(col)}\`: name ${$.str(ask)}`);
      } else if (col === "when it fails" && $.T($.match(NEVER, $.at(r, col)))) {
        $.append(fails, `${$.str(s)}: '${$.str($.at(r, col))}' is a hope: name ${$.str(ask)}`);
      }
    }
  }
  for (const [c, deps] of $.iter($.items(graph))) {
    fails = $.iadd(fails, $.arr(deps).filter((d) => $.in_(d, rows) && !$.in_($.tuple([c, d]), joined)).map((d) => `${$.str(c)} depends on ${$.str(d)}, but no seam says how they meet`));
  }
  return out;
}

export function steps(text, rows, graph, fails, warns) {
  let s, r, names, c, n, undo, after;
  const out = by_id(S.table_rows(S.section(text, "Steps"), String.raw`^STEP-\d+$`), "step", fails);
  const [order, built] = [$.dict($.arr($.enumerate(out)).map(([n, s]) => [s, n])), $.dict()];
  for ([s, r] of $.iter($.items(out))) {
    names = cids("CMP", $.get(r, "components", ""));
    if (!$.T(names)) {
      $.append(fails, `${$.str(s)}: names no CMP-n`);
    }
    for (c of $.iter(names)) {
      if (!$.in_(c, rows)) {
        $.append(fails, `${$.str(s)}: ${$.str(c)} is not in the components table`);
      }
      $.setdefault(built, c, s);
    }
    for (n of $.iter(cids("STEP", $.get(r, "needs", "")))) {
      if (!$.in_(n, order)) {
        $.append(fails, `${$.str(s)}: needs ${$.str(n)}, which is not in the table`);
      } else if ($.ge($.at(order, n), $.at(order, s))) {
        $.append(fails, `${$.str(s)}: needs ${$.str(n)}, which comes ${(!$.eq(n, s) ? "later" : "at the same time: itself")}`);
      }
    }
    if ($.T(empty($.get(r, "true when it is done", "")))) {
      $.append(fails, `${$.str(s)}: does not say what is true when it is done`);
    }
    if ($.T(empty($.get(r, "verify", "")))) {
      $.append(fails, `${$.str(s)}: no Verify: how does someone see that it worked?`);
    }
    undo = $.get(r, "undo", "");
    if ($.T(empty(undo)) || $.T(empty($.sub(ONE_WAY, "", undo)))) {
      $.append(fails, `${$.str(s)}: no Undo: say how to go back, or \`one-way: <why>\``);
    } else if ($.T($.match(ONE_WAY, undo))) {
      $.append(warns, `${$.str(s)} is one-way: it needs a backup, a rehearsal and a named person's decision (aidlc-state-migration)`);
    }
  }
  const both_ways = $.arr($.items(out)).filter(([s, r]) => !$.T($.match(ONE_WAY, $.get(r, "undo", "")))).map(([s, r]) => s);
  for (s of $.iter(out)) {
    after = both_ways.filter((x) => $.gt($.at(order, x), $.at(order, s)));
    if (!$.in_(s, both_ways) && after.length > 0) {
      $.append(warns, `${$.str(s)} cannot be undone, and ${$.join(", ", after)} still ${($.len(after) === 1 ? "comes" : "come")} after it: put it last`);
    }
  }
  fails = $.iadd(fails, $.arr(rows).filter((c) => $.T(out) && !$.in_(c, built)).map((c) => `${$.str(c)}: no step builds it`));
  for ([c, s] of $.iter($.items(built))) {
    for (const d of $.iter($.get(graph, c, $.tuple([])))) {
      if ($.in_(d, built) && $.gt($.at(order, $.at(built, d)), $.at(order, s))) {
        $.append(warns, `${$.str(c)} is built in ${$.str(s)}, before ${$.str(d)} (${$.str($.at(built, d))}), which it depends on: ${$.str(s)} needs a stub for it`);
      }
    }
  }
  return $.tuple([out, order]);
}

export function tasks(F, rows, order, fails, warns) {
  let cited;
  const listed = S.tasks(F);
  if (!$.T(listed)) {
    return;
  }
  if (!$.T(order)) {
    $.append(fails, "tasks.md has tasks, but the components have no `## Steps`: put them in order first (aidlc-build-sequence)");
    return;
  }
  const [at, loose] = [$.dict(), []];
  for (const t of $.iter(listed)) {
    cited = cids("STEP", $.at(t, "refs"));
    $.extend(fails, $.arr($.plus(cited, cids("CMP", $.at(t, "refs")))).filter((i) => !$.in_(i, order) && !$.in_(i, rows)).map((i) => `${$.str($.at(t, "id"))}: Refs cites ${$.str(i)}, which is not in the breakdown`));
    cited = $.arr(cited).filter((i) => $.in_(i, order));
    if ($.T(cited)) {
      $.put(at, $.at(t, "id"), $.min(cited, { key: $.method(order, "get") }));
    } else {
      $.append(loose, $.at(t, "id"));
    }
  }
  fails = $.iadd(fails, $.arr(order).filter((s) => !$.in_(s, $.values(at))).map((s) => `${$.str(s)}: no task builds it (name it in the task's Refs)`));
  for (const t of $.iter(listed)) {
    for (const d of $.iter($.at(t, "depends"))) {
      if ($.in_($.at(t, "id"), at) && $.in_(d, at) && $.gt($.at(order, $.at(at, d)), $.at(order, $.at(at, $.at(t, "id"))))) {
        $.append(fails, `${$.str($.at(t, "id"))} (${$.str($.at(at, $.at(t, "id")))}) depends on ${$.str(d)}, which is in a later step (${$.str($.at(at, d))})`);
      }
    }
  }
  if (loose.length > 0) {
    $.append(warns, `${$.str($.len(loose))} task(s) name no STEP-n in Refs: ${$.join(", ", $.slice(loose, null, 8))}${($.len(loose) > 8 ? " ..." : "")}`);
  }
}

export function main() {
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { required: true, help: "feature folder, number (003) or name" });
  ap.add_argument("--file", { default: os.path.join("construction", "breakdown.md") });
  ap.add_argument("--repo", { default: null, help: "repository root (default: found from the config)" });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg));
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  const path = os.path.join(F, a.file);
  if (!os.path.isfile(path)) {
    sys.exit(`${path} not found: write it with the aidlc-technical-breakdown skill`);
  }
  const [text, fails, warns] = [S.read(path), [], []];
  if (!$.T(S.has_status_line(path))) {
    $.append(fails, "no `Status:` line");
  }
  for (const title of $.iter($.tuple(["Outcome", "Today", "Cuts not made"]))) {
    if ($.T(empty($.at($.partition(S.section(text, title), "\n"), 2)))) {
      $.append(fails, `\`## ${$.str(title)}\` is missing or empty`);
    }
  }
  const [rows, graph] = $.unpack(components(text, F, $.or(a.repo, () => $.get(cfg, "_repo_root", ".")), fails, warns), 2);
  if (!$.T(rows)) {
    $.append(fails, "no component could be read (the `## Components` table needs rows starting with | CMP-n)");
  }
  const joints = seams(text, rows, graph, fails, warns);
  const [order_rows, order] = $.unpack(steps(text, rows, graph, fails, warns), 2);
  if ($.T(rows) && !$.T(order_rows) && !$.T(S.tasks(F))) {
    $.append(warns, "no steps yet: put the components in order with aidlc-build-sequence");
  }
  if ($.T(rows)) {
    tasks(F, rows, order, fails, warns);
  }
  $.print(`${os.path.relpath(path)}: ${$.str($.len(rows))} component(s), ${$.str($.len(joints))} seam(s), ${$.str($.len(order_rows))} step(s)`);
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
