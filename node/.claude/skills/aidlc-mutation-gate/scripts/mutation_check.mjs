#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-mutation-gate/scripts/mutation_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, datetime, glob, hashlib, json, os, re, shlex, shutil, subprocess, sys, tempfile, time } = $.std;
const __doc__ = `Mutation gate for critical modules: do the tests notice when the guard logic is broken on purpose?

Usage:
  mutation_check.mjs --files src/orders/guard.ts [--tests extra.test.ts] [--max 40] [--min 70]
  mutation_check.mjs --root NNN --ticket T-003 --base main          the critical files the change touches
  mutation_check.mjs --root NNN --ticket T-003 --base main --verify  read the recorded result only (Gate G3)

A critical module is a changed non-test source file, in any language, at [develop] critical_tier or above in
docs/aidlc/risk-tiers.md (Tier 3: the safety guards and other modules whose failure is costly). Tier 3 files that are
not program source, and migrations and infrastructure, are listed as not mutated.

The built-in tool covers .ts/.tsx files under src/ tested with Vitest. For any other stack set
  [develop] mutation_command = "sh scripts/mutate.sh {file}"
It runs once per critical module from the repository root and must exit 0 and print \`score: <percent>\`; when set, it is
used for every module. A critical module no tool covers FAILS: it is never passed in silence.

For each module the built-in tool copies src/, test/,
scripts/ and the config files to a temporary folder (node_modules linked, never the working tree, so a
running instance never sees a mutant), checks the sibling x.test.ts passes, then makes small mutants one at
a time (=== to !==, && to ||, < to <=, true to false, \`if (!x)\` to \`if (x)\`, \`throw\` to \`void\`) and runs
the tests against each. A mutant the tests fail on is killed; one they pass on survived. A timeout counts
as killed. Score = killed / mutants.

FAIL: a file named with --tests that does not exist or that Vitest does not run (its kills would silently not count);
      a critical module that no tool covers; one with no sibling test; its tests fail before any mutation; a score below
      [develop] mutation_min (default 70); --verify: no recorded result for a critical module, or the
      module changed since (sha256 differs; a later ticket's result for the module as it is now counts), or the recorded score is below the minimum.
Extra folder names to leave out of the copy go in \`[develop] mutation_ignore\` (a list).
With --root and --ticket the result is kept in construction/evidence/T-nnn-mutation.json (or in --out), survivors listed:
each survivor is a test to add (or an equivalent mutant to name in the review).
Exit 1 on any FAIL. Evidence for Gate G3 on Tier 3 changes.
`;

// shared readers
export const OPS = [
  $.tuple(["=== to !==", re.compile(String.raw`(?<=\s)===(?=\s)`), "!=="]),
  $.tuple(["!== to ===", re.compile(String.raw`(?<=\s)!==(?=\s)`), "==="]),
  $.tuple(["&& to ||", re.compile(String.raw`(?<=\s)&&(?=\s)`), "||"]),
  $.tuple(["|| to &&", re.compile(String.raw`(?<=\s)\|\|(?=\s)`), "&&"]),
  $.tuple(["< to <=", re.compile(String.raw`(?<=\s)<(?=\s)`), "<="]),
  $.tuple(["> to >=", re.compile(String.raw`(?<=\s)>(?=\s)`), ">="]),
  $.tuple(["<= to <", re.compile(String.raw`(?<=\s)<=(?=\s)`), "<"]),
  $.tuple([">= to >", re.compile(String.raw`(?<=\s)>=(?=\s)`), ">"]),
  $.tuple(["true to false", re.compile(String.raw`\btrue\b`), "false"]),
  $.tuple(["false to true", re.compile(String.raw`\bfalse\b`), "true"]),
  $.tuple(["drop !", re.compile(String.raw`(?<=if \()!(?=[\w(])`), ""]),
  $.tuple(["throw to void", re.compile(String.raw`\bthrow\s+(?=new\b)`), "void "]),
];
export const SKIP_LINE = re.compile(String.raw`^\s*(//|\*|/\*|import\b|export\s+(type|interface)\b|type\s|interface\s)`);
export const COPY_DIRS = $.tuple(["src", "test", "scripts", "e2e"]);
export const IGNORE = [];  // extra folder names left out of the temporary copy: [develop] mutation_ignore
export const COPY_FILES = $.tuple(["package.json", "vitest.config.ts", "tsconfig.json", "tsconfig.node.json", "tsconfig.server.json", "vite.config.ts"]);
export function sha(path) {
  let f;
  const $$1 = $.open(path, "rb");
  f = $.enter($$1);
  try {
    return hashlib.sha256(f.read()).hexdigest();
  } finally {
    $.exit($$1);
  }
}

export function mutants(text, cap) {
  let s, code, m, new_, step;
  let out = [];
  const lines = $.split(text, "\n");
  let in_block = false;
  for (const [i, line] of $.iter($.enumerate(lines))) {
    s = $.strip(line);
    if ($.startswith(s, "/*")) {
      in_block = !$.in_("*/", s);
      continue;
    }
    if (in_block) {
      in_block = !$.in_("*/", s);
      continue;
    }
    if ($.T($.match(SKIP_LINE, line)) || !s) {
      continue;
    }
    code = re.sub("(['\\\"`])(?:\\\\.|(?!\\1).)*\\1", (m) => $.times(" ", $.len(m.group(0))), line);  // ignore strings
    code = $.at($.split(code, "//"), 0);
    for (const [name, rx, rep] of $.iter(OPS)) {
      for (m of $.iter($.finditer(rx, code))) {
        new_ = $.plus($.plus($.slice(line, null, m.start()), rep), $.slice(line, m.end()));
        $.append(out, $.dict({ line: $.plus(i, 1), op: name, before: $.strip(line), after: $.strip(new_), _new: new_ }));
      }
    }
  }
  if ($.gt($.len(out), cap)) {
    step = $.over($.len(out), cap);
    out = $.arr($.range(cap)).map((k) => $.at(out, $.int($.times(k, step))));
  }
  return out;
}

export function mirror(repo, own_modules = false) {
  const tmp = tempfile.mkdtemp({ prefix: "aidlc-mutation-" });
  for (const d of $.iter(COPY_DIRS)) {
    if (os.path.isdir(os.path.join(repo, d))) {
      shutil.copytree(os.path.join(repo, d), os.path.join(tmp, d), { ignore: shutil.ignore_patterns(".git", "node_modules", "dist", "coverage", ...$.arr(IGNORE)) });
    }
  }
  for (const f of $.iter(COPY_FILES)) {
    if (os.path.isfile(os.path.join(repo, f))) {
      shutil.copy2(os.path.join(repo, f), os.path.join(tmp, f));
    }
  }
  const [src, dst] = [os.path.join(os.path.abspath(repo), "node_modules"), os.path.join(tmp, "node_modules")];
  if (!($.T(own_modules) && $.T(clone(src, dst)))) {
    os.symlink(src, dst);
  }
  return tmp;
}

/** A copy-on-write copy, or False where the disk cannot make one. A test that starts a process allowed to read only its
 * own folder cannot follow a link out of it. */
export function clone(src, dst) {
  const how = (sys.platform === "darwin" ? ["cp", "-Rc"] : ["cp", "-R", "--reflink=always"]);
  try {
    if ($.eq(subprocess.run([...$.arr(how), src, dst], { capture_output: true, timeout: 300 }).returncode, 0)) {
      return true;
    }
  } catch ($$e) {
    if ($.is_error($$e, $.OSError, subprocess.SubprocessError)) {
      // nothing to do
    } else {
      throw $$e;
    }
  }
  shutil.rmtree(dst, { ignore_errors: true });
  return false;
}

/** (exit code, seconds, output). `ran`, a list, receives the test files that were really run. */
export function run_tests(where, tests, timeout, ran = null) {
  let p, root;
  const vitest = os.path.join(where, "node_modules", ".bin", "vitest");
  // The sibling tests are the unit project's. A test named with --tests may be in any project, and `--project unit` would drop it.
  const only_unit = ($.arr(tests).every((t) => $.T($.match(BUILT_IN, t))) ? ["--project", "unit"] : []);
  const report = os.path.join(where, ".mutation-report.json");
  const cmd = [vitest, "run", ...$.arr(only_unit), ...$.arr((ran != null ? ["--reporter=json", `--outputFile=${report}`] : ["--reporter", "dot"])), ...$.arr(tests)];
  const t0 = time.time();
  try {
    p = subprocess.run(cmd, { cwd: where, capture_output: true, text: true, timeout: timeout, stdin: subprocess.DEVNULL });
    if (ran != null) {
      root = os.path.realpath(where);
      ran = $.iadd(ran, $.arr($.get(json.loads($.or(S.read(report), () => "{}")), "testResults", [])).map((r) => $.replace(os.path.relpath(os.path.realpath($.get(r, "name", "")), root), os.sep, "/")));
    }
    return $.tuple([p.returncode, $.minus(time.time(), t0), $.slice($.plus(p.stdout, p.stderr), -2000)]);
  } catch ($$e) {
    if ($.is_error($$e, subprocess.TimeoutExpired)) {
      return $.tuple([124, $.minus(time.time(), t0), "timeout"]);
    } else {
      throw $$e;
    }
  }
}

export const BUILT_IN = re.compile(String.raw`^src/.+\.tsx?$`);
export const NO_TOOL = "no mutation tool covers it (the built-in one covers .ts/.tsx under src/ with Vitest): set [develop] mutation_command in aidlc/config.toml, or the approver accepts this by name (R4)";
export const SCORE = re.compile(String.raw`(?im)^\s*score:\s*(\d+(?:\.\d+)?)\s*%?\s*$`);
/** (result or None, why not) of the project's own mutation tool on one file. */
export function external(command, repo, f) {
  let p;
  const path = os.path.join(repo, f);
  const before = sha(path);
  try {
    p = subprocess.run($.replace(command, "{file}", shlex.quote(f)), { shell: true, cwd: repo, capture_output: true, text: true, timeout: 3600, stdin: subprocess.DEVNULL });
  } catch ($$e) {
    if ($.is_error($$e, subprocess.TimeoutExpired)) {
      return $.tuple([null, "mutation_command ran for over an hour"]);
    } else {
      throw $$e;
    }
  }
  if (!os.path.isfile(path) || !$.eq(sha(path), before)) {
    return $.tuple([null, "mutation_command left the file changed: restore it, and make the tool work on a copy"]);
  }
  const out = $.plus(p.stdout, p.stderr);
  if (!$.eq(p.returncode, 0)) {
    return $.tuple([null, `mutation_command exited ${$.str(p.returncode)}\n${$.str($.slice(out, -600))}`]);
  }
  const found = $.findall(SCORE, out);
  if (!(found.length > 0) || $.gt($.float($.at(found, -1)), 100)) {
    return $.tuple([null, "mutation_command printed no `score: <percent>` line"]);
  }
  return $.tuple([$.dict({ sha256: before, tool: command, score: $.float($.at(found, -1)), survived: [] }), ""]);
}

/** The result another ticket recorded for this module as it is now, or None. A later ticket that changed the module again
 * was measured on today's code, and that is the score that counts. */
export function newer(specs_root, f, now) {
  let r;
  for (const path of $.iter($.sorted(glob.glob(os.path.join(specs_root, "*", "construction", "evidence", "*-mutation.json"))))) {
    try {
      r = $.or($.get($.or($.get(json.loads($.or(S.read(path), () => "{}")), "files"), () => $.dict()), f), () => $.dict());
    } catch ($$e) {
      if ($.is_error($$e, $.ValueError)) {
        continue;
      } else {
        throw $$e;
      }
    }
    if ($.eq($.get(r, "sha256"), now)) {
      return r;
    }
  }
  return null;
}

export function main() {
  let base, own, found, ev, f, r, why, sib, tests, ran, code, took, out, timeout, target, original, ms, killed, survived, lines, fh, rc, _, score;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--files", { nargs: "*", default: [] });
  ap.add_argument("--tests", { nargs: "*", default: [], help: "more test files to run with each module's sibling test" });
  ap.add_argument("--root", { default: null });
  ap.add_argument("--ticket", { default: null });
  ap.add_argument("--base", { default: null });
  ap.add_argument("--max", { type: $.int, default: null, help: "mutants per module" });
  ap.add_argument("--min", { type: $.float, default: null, help: "minimum score, in percent" });
  ap.add_argument("--verify", { action: "store_true", help: "check the recorded result; run nothing" });
  ap.add_argument("--out", { default: null, help: "write the result to this JSON file (Launch: the release re-check)" });
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const st = D.settings(cfg);
  $.extend(IGNORE, $.or($.get($.or($.get(cfg, "develop", $.dict()), () => $.dict()), "mutation_ignore", []), () => []));
  const repo = os.path.abspath($.or(a.repo, () => $.get(cfg, "_repo_root", ".")));
  const lo = (a.min != null ? a.min : $.float($.at(st, "mutation_min")));
  const cap = $.or(a.max, () => $.int($.at(st, "mutation_max_mutants")));
  const F = ($.T(a.root) ? S.resolve_feature(a.root, aidlc_config.specs_root(cfg)) : null);
  if ($.T(a.root) && !$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  const ev_path = $.or(a.out, () => ($.T(F) && $.T(a.ticket) ? D.evidence_path(F, a.ticket, "mutation") : null));
  let [files, left_out] = [a.files, []];
  if (!$.T(files) && $.T(D.is_git(repo))) {
    base = $.or(a.base, () => $.get($.get(cfg, "project", $.dict()), "default_branch", "main"));
    own = ($.T(F) && $.T(a.ticket) ? D.ticket_change(repo, base, F, a.ticket, cfg) : null);
    if ($.T(own) && !$.T($.at(own, "how"))) {
      $.print("FAIL:", D.nothing_to_review(F, a.ticket, base));
      $.print("Result: FAIL");
      sys.exit(1);
    }
    found = ($.T(own) ? $.at(own, "files") : D.changed(repo, base));
    if (!$.T(found)) {
      $.print(`Nothing changed against ${$.str(base)}, so nothing was measured. For work that is already merged, pass --root and --ticket`);
    }
    [files, left_out] = $.unpack(D.critical_modules(repo, found, cfg), 2);
  }
  const command = $.str($.or($.get(st, "mutation_command"), () => ""));
  let fails = [];
  if ($.T(left_out)) {
    $.print(`Not mutated (Tier ${$.str($.at(st, "critical_tier"))}, but not program source, or a migration or infrastructure step): ${$.join(", ", left_out)}`);
  }
  if (!$.T(files)) {
    $.print("No critical module in the change: the mutation gate does not apply.");
    $.print("Result: PASS");
    return;
  }
  if ($.T(a.verify)) {
    ev = ($.T(ev_path) ? json.loads($.or(S.read(ev_path), () => "{}")) : $.dict());
    for (f of $.iter(files)) {
      r = $.get($.get(ev, "files", $.dict()), f);
      if (!$.T(a.out) && (!$.T(r) || !$.eq($.get(r, "sha256"), sha(os.path.join(repo, f))))) {
        r = $.or(newer(aidlc_config.specs_root(cfg), f, sha(os.path.join(repo, f))), () => r);
      }
      if (!$.T(r) && !command && !$.T($.match(BUILT_IN, f))) {
        $.append(fails, `${$.str(f)}: ${NO_TOOL}`);
      } else if (!$.T(r)) {
        $.append(fails, `${$.str(f)}: no recorded mutation result; run \`mutation_check.mjs --root ${$.str(a.root)} --ticket ${$.str(a.ticket)} --base <base>\``);
      } else if (!$.eq($.get(r, "sha256"), sha(os.path.join(repo, f)))) {
        $.append(fails, `${$.str(f)}: changed since the mutation run on ${$.str($.get(ev, "at", "?"))}; run it again`);
      } else if ($.lt($.get(r, "score", 0), lo)) {
        $.append(fails, `${$.str(f)}: score ${$.str($.at(r, "score"))}% is below ${$.fmt(lo, "g")}%`);
      } else {
        $.print(((`${$.str(f)}: ` + ($.T($.get(r, "total")) ? `${$.str($.at(r, "killed"))}/${$.str($.at(r, "total"))} killed, ` : "")) + `${$.str($.at(r, "score"))}% (recorded ${$.str($.get(ev, "at", "?"))})`));
      }
    }
    for (const x of $.iter(fails)) {
      $.print("FAIL:", x);
    }
    $.print("Result:", (fails.length > 0 ? "FAIL" : "PASS"));
    sys.exit((fails.length > 0 ? 1 : 0));
  }
  const result = $.dict({ at: datetime.datetime.now().isoformat({ timespec: "seconds" }), min: lo, files: $.dict() });
  let built_in = [];
  for (f of $.iter(files)) {
    if (command) {
      [r, why] = $.unpack(external(command, repo, f), 2);
      if (!$.T(r)) {
        $.append(fails, `${$.str(f)}: ${$.str(why)}`);
        continue;
      }
      $.put($.at(result, "files"), f, r);
      $.print(`${$.str(f)}: ${$.str($.at(r, "score"))}% (min ${$.fmt(lo, "g")}%)`);
      if ($.lt($.at(r, "score"), lo)) {
        $.append(fails, `${$.str(f)}: score ${$.str($.at(r, "score"))}% is below ${$.fmt(lo, "g")}%: add tests that fail on the survivors`);
      }
    } else if ($.T($.match(BUILT_IN, f))) {
      $.append(built_in, f);
    } else {
      $.append(fails, `${$.str(f)}: ${NO_TOOL}`);
    }
  }
  if (built_in.length > 0 && !os.path.exists(os.path.join(repo, "node_modules", ".bin", "vitest"))) {
    fails = $.iadd(fails, built_in.map((f) => `${$.str(f)}: Vitest is not installed in node_modules: install the dependencies, or set [develop] mutation_command`));
    built_in = [];
  }
  if (command && $.T(a.tests)) {
    $.append(fails, "--tests only works with the built-in tool: name the tests in [develop] mutation_command instead");
  }
  const top = os.path.realpath(repo);
  a.tests = $.arr(a.tests).map((t) => $.replace(os.path.relpath(os.path.realpath(os.path.join(top, t)), top), os.sep, "/"));
  const absent = $.arr(a.tests).filter((t) => !os.path.isfile(os.path.join(repo, t)));
  if (absent.length > 0) {
    fails = $.iadd(fails, absent.map((t) => `--tests ${$.str(t)} does not exist`));
    built_in = [];
  }
  const tmp = (built_in.length > 0 ? mirror(repo, $.bool(a.tests)) : null);
  try {
    for (f of $.iter(built_in)) {
      sib = re.sub(String.raw`\.(tsx?)$`, String.raw`.test.\1`, f);
      if (!os.path.isfile(os.path.join(repo, sib))) {
        $.append(fails, `${$.str(f)}: no sibling test ${sib} to mutate against`);
        continue;
      }
      tests = $.plus([sib], a.tests);
      ran = [];
      [code, took, out] = $.unpack(run_tests(tmp, tests, 300, ran), 3);
      if ($.eq(code, 0) && $.T($.minus($.set(tests), $.set(ran)))) {
        fails = $.iadd(fails, $.sorted($.minus($.set(tests), $.set(ran))).map((t) => `${$.str(f)}: ${$.str(t)} was not run: no Vitest project includes it, so the score would not count it`));
        continue;
      }
      if (!$.eq(code, 0)) {
        $.append(fails, `${$.str(f)}: its tests fail before any mutation; fix them first\n${$.str($.slice(out, -600))}`);
        continue;
      }
      timeout = $.max(30, $.int($.times(took, 4)));
      target = os.path.join(tmp, f);
      original = S.read(target);
      ms = mutants(original, cap);
      [killed, survived] = [0, []];
      for (const m of $.iter(ms)) {
        lines = $.split(original, "\n");
        $.put(lines, $.minus($.at(m, "line"), 1), $.at(m, "_new"));
        const $$2 = $.open(target, "w", { encoding: "utf-8" });
        fh = $.enter($$2);
        try {
          fh.write($.join("\n", lines));
        } finally {
          $.exit($$2);
        }
        [rc, , _] = $.unpack(run_tests(tmp, tests, timeout), 3);
        if (!$.eq(rc, 0)) {
          killed += 1;
        } else {
          $.append(survived, $.dict($.arr($.items(m)).filter(([k, v]) => !$.startswith(k, "_")).map(([k, v]) => [k, v])));
        }
      }
      const $$3 = $.open(target, "w", { encoding: "utf-8" });
      fh = $.enter($$3);
      try {
        fh.write(original);
      } finally {
        $.exit($$3);
      }
      score = ($.T(ms) ? $.round($.over($.times($.float(100.0), killed), $.len(ms)), 1) : $.float(100.0));
      $.put($.at(result, "files"), f, $.dict({
        sha256: sha(os.path.join(repo, f)), tests: tests, total: $.len(ms),
        killed: killed, score: score, survived: survived,
      }));
      $.print(`${$.str(f)}: ${$.str(killed)}/${$.str($.len(ms))} mutants killed, ${$.str(score)}% (min ${$.fmt(lo, "g")}%)`);
      for (const s of $.iter($.slice(survived, null, 15))) {
        $.print(`  survived line ${$.str($.at(s, "line"))} (${$.str($.at(s, "op"))}): ${$.str($.slice($.at(s, "after"), null, 100))}`);
      }
      if ($.lt(score, lo)) {
        $.append(fails, `${$.str(f)}: score ${$.str(score)}% is below ${$.fmt(lo, "g")}%: add tests that fail on the survivors`);
      }
    }
  } finally {
    if ($.T(tmp)) {
      shutil.rmtree(tmp, { ignore_errors: true });
    }
  }
  if ($.T(ev_path) && $.T($.at(result, "files"))) {
    os.makedirs(os.path.dirname(ev_path), { exist_ok: true });
    const $$4 = $.open(ev_path, "w", { encoding: "utf-8" });
    fh = $.enter($$4);
    try {
      json.dump(result, fh, { indent: 2 });
    } finally {
      $.exit($$4);
    }
    $.print(`Recorded in ${os.path.relpath(ev_path)}`);
  }
  for (const x of $.iter(fails)) {
    $.print("FAIL:", x);
  }
  $.print("Result:", (fails.length > 0 ? "FAIL" : "PASS"));
  sys.exit((fails.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
