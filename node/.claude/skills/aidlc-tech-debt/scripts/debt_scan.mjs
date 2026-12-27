#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-tech-debt/scripts/debt_scan.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, collections, datetime, glob, json, os, re } = $.std;
const __doc__ = `Find and rank technical debt from evidence, weighted by risk tier.

Usage: debt_scan.mjs [--days 90] [--top 25] [--out aidlc/curate/debt.md] [--format md|json]

Signals (each item: what, where, evidence, points):
  coverage   a file under the [debt] coverage_roots under 80% lines (coverage/coverage-summary.json, from the
             project's coverage command; points grow with the gap)
  no-test    a file under [debt] sibling_test_roots without its sibling test (x.ts -> x.test.ts; the
             test suffix is [debt] test_suffix, default \`.test\`); skipped when sibling_test_roots is unset
  hotspot    a file changed often in the last --days days and large: churn x size, the top tenth only
  todo       a TODO/FIXME/HACK/XXX in the source roots that names no ticket (T-nnn, DEF-nnnn, US-nnn)
  lint-off   a lint-suppression comment (eslint-disable) in the source roots
  skipped    a skipped or todo test (it.skip, describe.skip, test.todo)
  survivor   mutants that survived in a recorded mutation run (construction/evidence/*-mutation.json)
  flag       a rollout flag whose remove-by date has passed (operations/release/flags.md)
  adr        an ADR still \`proposed\` more than 30 days after its date
Source roots, extensions and the roots above come from the optional \`[debt]\` table of aidlc/config.toml
(\`source_roots\`, default ["src"]; \`extensions\`, default .ts .tsx .js .jsx .py).
Points = base x tier (1-3, docs/aidlc/risk-tiers.md). Items whose file the improvement backlog already
names are marked \`in backlog\`. Writes nothing unless --out. Never FAILs: it ranks, the person chooses.
`;

// shared readers
export const BACKLOG = "docs/aidlc/improvement-backlog.md";
export const TICKET = re.compile(String.raw`\b(T-\d+|DEF-\d+|US-\d+|NNN/T-\d+|\d{3}/T-\d+)`);
export function src_files(repo, roots, exts) {
  return $.split(D.git(repo, "ls-files", ...$.arr(roots)), "\n").filter((f) => $.endswith(f, exts));
}

export function main() {
  let f, n, sc, fr, data, k, v, rel, pct, base, ext, size, lines, p, res, _, surv, m, t, st, dt, it, path, text, L;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--days", { type: $.int, default: 90 });
  ap.add_argument("--top", { type: $.int, default: 25 });
  ap.add_argument("--out");
  ap.add_argument("--format", { choices: $.tuple(["md", "json"]), default: "md" });
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = $.or(a.repo, () => $.get(cfg, "_repo_root", "."));
  const rows = D.tier_rows(repo);
  const items = [];
  function add(kind, where, evidence, base) {
    const path = $.at($.split(where, ":"), 0);
    const tier = ($.in_("/", path) ? D.tier_of(path, rows) : 1);
    $.append(items, $.dict({ kind: kind, where: where, evidence: evidence, tier: tier, points: $.round($.times(base, tier), 1) }));
  }
  const dc = ($.isinstance($.get(cfg, "debt"), $.dict) ? $.get(cfg, "debt", $.dict()) : $.dict());
  const roots = $.arr($.or($.get(dc, "source_roots"), () => ["src"])).filter((x) => $.isinstance(x, $.str));
  const exts = $.tuple($.or($.get(dc, "extensions"), () => $.tuple([".ts", ".tsx", ".js", ".jsx", ".py"])));
  const cov_roots = $.tuple($.or($.get(dc, "coverage_roots"), () => roots));
  const sib_roots = $.tuple($.or($.get(dc, "sibling_test_roots"), () => $.tuple([])));
  const suffix = $.get(dc, "test_suffix", ".test");
  const files = src_files(repo, roots, exts);
  // coverage
  const cov = os.path.join(repo, "coverage", "coverage-summary.json");
  let cov_note = "skipped: coverage/coverage-summary.json not found (run the project's coverage command first)";
  if (os.path.isfile(cov)) {
    data = json.load($.open(cov, { encoding: "utf-8" }));
    cov_note = `coverage from ${$.str(datetime.date.fromtimestamp(os.path.getmtime(cov)))}`;
    for ([k, v] of $.iter($.items(data))) {
      if (k === "total") {
        continue;
      }
      rel = ($.T(os.path.isabs(k)) ? os.path.relpath(k, os.path.abspath(repo)) : k);
      pct = $.get($.get(v, "lines", $.dict()), "pct", 100);
      if ($.startswith(rel, cov_roots) && $.isinstance(pct, $.tuple([$.int, $.float])) && $.lt(pct, 80)) {
        add("coverage", rel, `${$.fmt(pct, ".1f")}% lines, ${$.fmt($.get($.get(v, "branches", $.dict()), "pct", 0), ".1f")}% branches`, $.over($.minus(80, pct), 10));
      }
    }
  }
  // no sibling test
  const have = $.set(files);
  if (!$.T(sib_roots)) {
    $.print("skipped: no-test (set [debt] sibling_test_roots in aidlc/config.toml)");
  }
  for (const f of $.iter(files)) {
    [base, ext] = $.unpack(os.path.splitext(f), 2);
    if ($.T(sib_roots) && $.startswith(f, sib_roots) && !$.endswith(base, suffix) && !$.endswith(f, ".d.ts")) {
      if (!$.in_($.plus($.plus(base, suffix), ext), have)) {
        add("no-test", f, `no sibling ${os.path.basename(base)}${$.str(suffix)}${$.str(ext)}`, 3);
      }
    }
  }
  // hotspots
  const since = $.minus(datetime.date.today(), datetime.timedelta({ days: a.days })).isoformat();
  const churn = collections.Counter($.split(D.git(repo, "log", `--since=${$.str(since)}`, "--format=", "--name-only", "--", ...$.arr(roots)), "\n").filter((p) => $.T(p)));
  const scores = [];
  for (const [f, n] of $.iter($.items(churn))) {
    if ($.in_(f, have) && !$.endswith($.at(os.path.splitext(f), 0), suffix)) {
      size = $.sum($.arr($.open(os.path.join(repo, f), { encoding: "utf-8", errors: "replace" })).map((_) => 1));
      $.append(scores, $.tuple([$.times(n, size), f, n, size]));
    }
  }
  $.sort(scores, { reverse: true });
  for ([sc, f, n, size] of $.iter($.slice(scores, null, $.max(1, $.floordiv($.len(scores), 10))))) {
    if ($.ge(size, 300)) {
      add("hotspot", f, `${$.str(n)} changes in ${$.str(a.days)} days, ${$.str(size)} lines`, $.min(6, $.over(sc, 5000)));
    }
  }
  // markers
  for (const f of $.iter(files)) {
    try {
      lines = $.splitlines($.open(os.path.join(repo, f), { encoding: "utf-8" }).read());
    } catch ($$e) {
      if ($.is_error($$e, $.OSError, $.UnicodeDecodeError)) {
        continue;
      } else {
        throw $$e;
      }
    }
    for (const [i, ln] of $.iter($.enumerate(lines, 1))) {
      if ($.T(re.search(String.raw`\b(TODO|FIXME|HACK|XXX)\b`, ln)) && !$.T($.search(TICKET, ln))) {
        add("todo", `${$.str(f)}:${$.str(i)}`, "TODO names no ticket", 1);
      }
      if ($.in_("eslint-disable", ln)) {
        add("lint-off", `${$.str(f)}:${$.str(i)}`, $.strip(re.sub(String.raw`.*(eslint-disable[\w-]*\s*[\w/@,-]*).*`, String.raw`\1`, ln)), 1);
      }
      if ($.T(re.search(String.raw`\b(it|test|describe)\.(skip|todo)\(`, ln))) {
        add("skipped", `${$.str(f)}:${$.str(i)}`, "skipped or todo test", 2);
      }
    }
  }
  const root = aidlc_config.specs_root(cfg);
  // mutation survivors: the newest record of each module, for a later ticket measured it again
  const newest = $.dict();
  for (p of $.iter(glob.glob(os.path.join(root, "*", "construction", "evidence", "*-mutation.json")))) {
    try {
      res = json.load($.open(p, { encoding: "utf-8" }));
    } catch ($$e) {
      if ($.is_error($$e, $.OSError, $.ValueError)) {
        continue;
      } else {
        throw $$e;
      }
    }
    for (const [f, fr] of $.iter($.items($.or($.get(res, "files"), () => $.dict())))) {
      if (!$.in_(f, newest) || $.gt($.str($.get(res, "at", "")), $.at($.at(newest, f), 0))) {
        $.put(newest, f, $.tuple([$.str($.get(res, "at", "")), fr, p]));
      }
    }
  }
  for ([f, [_, fr, p]] of $.iter($.items(newest))) {
    surv = $.or($.get(fr, "survived"), () => []);
    if ($.T(surv)) {
      lines = $.join(", ", $.arr($.slice(surv, null, 6)).map((s) => $.str($.get(s, "line", "?"))));
      add("survivor", f, `${$.str($.len(surv))} surviving mutant(s) at lines ${$.str(lines)}, score ${$.str($.get(fr, "score"))}% (${os.path.relpath(p, repo)})`, $.over($.len(surv), 2));
    }
  }
  // flags past remove-by
  const today = datetime.date.today();
  for (p of $.iter(glob.glob(os.path.join(root, "*", "operations", "release", "flags.md")))) {
    for (const r of $.iter(S.table_rows(S.read(p), "^`[^`]+`$"))) {
      m = re.search(String.raw`\d{4}-\d{2}-\d{2}`, $.get(r, "remove by", $.get(r, "remove-by", "")));
      if ($.T(m) && $.lt(datetime.date.fromisoformat(m.group(0)), today) && $.lower($.get(r, "state", "")) !== "removed") {
        add("flag", os.path.relpath(p, repo), `${$.str($.get(r, "flag"))} was to be removed by ${$.str(m.group(0))}`, 3);
      }
    }
  }
  // proposed ADRs
  for (p of $.iter($.sorted(glob.glob(os.path.join(root, "system", "adr", "*.md"))))) {
    t = S.read(p);
    st = re.search(String.raw`(?mi)^Status:\s*(\w+)`, t);
    dt = re.search(String.raw`(?mi)^Date:\s*(\d{4}-\d{2}-\d{2})`, t);
    if ($.T(st) && $.lower(st.group(1)) === "proposed" && $.T(dt) && $.gt($.minus(today, datetime.date.fromisoformat(dt.group(1))).days, 30)) {
      add("adr", os.path.relpath(p, repo), `proposed since ${$.str(dt.group(1))}`, 1);
    }
  }
  const backlog = S.read(os.path.join(repo, BACKLOG));
  for (it of $.iter(items)) {
    path = $.at($.split($.at(it, "where"), ":"), 0);
    $.put(it, "in_backlog", $.bool($.and(path, () => $.in_(`\`${$.str(path)}\``, backlog))));
  }
  $.sort(items, { key: (x) => $.tuple([$.neg($.at(x, "points")), $.at(x, "kind"), $.at(x, "where")]) });
  for ([n, it] of $.iter($.enumerate(items, 1))) {
    $.put(it, "id", `DEBT-${$.str(n)}`);
  }
  const by_kind = collections.Counter(items.map((it) => $.at(it, "kind")));
  if ($.method(a, "format") === "json") {
    text = json.dumps($.dict({ date: $.str(today), coverage: cov_note, by_kind: by_kind, items: items }), { indent: 2 });
  } else {
    L = [
      `# Technical debt (${$.str(today)})`, "",
      ((`${$.str($.len(items))} item(s): ` + $.join(", ", $.arr($.most_common(by_kind)).map(([k, v]) => `${$.str(k)} ${$.str(v)}`))) + `. ${cov_note}.`), "",
      "Points = base x risk tier. Ranked, not decided: the person picks what enters the improvement backlog.", "",
      "| ID | Kind | Where | Evidence | Tier | Points | Backlog |", "|---|---|---|---|---|---|---|",
    ];
    for (it of $.iter($.slice(items, null, a.top))) {
      $.append(L, `| ${$.str($.at(it, "id"))} | ${$.str($.at(it, "kind"))} | \`${$.str($.at(it, "where"))}\` | ${$.str($.at(it, "evidence"))} | ${$.str($.at(it, "tier"))} | ${$.str($.at(it, "points"))} | ${($.T($.at(it, "in_backlog")) ? "in backlog" : "-")} |`);
    }
    if ($.gt($.len(items), a.top)) {
      $.append(L, `\n${$.str($.minus($.len(items), a.top))} more below the top ${$.str(a.top)} (\`--top\`).`);
    }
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
