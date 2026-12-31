#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-tdd-acceptance/scripts/test_first.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, datetime, fnmatch, json, os, re, subprocess, sys } = $.std;
const __doc__ = `Prove tests came first: record the failing run before the code, then check each criterion has a test at its level.

Usage:
  test_first.mjs record-red   --root NNN --ticket T-003 -- pnpm exec vitest run --project unit src/x.test.ts
  test_first.mjs record-green --root NNN --ticket T-003 -- pnpm exec vitest run --project unit src/x.test.ts
  test_first.mjs check        --root NNN --ticket T-003 [--repo .]

record-red runs the command and keeps it as construction/evidence/T-nnn-red.json only when it FAILS:
  tests that pass before the implementation exists prove nothing (exit 1, nothing recorded).
record-green keeps T-nnn-green.json only when the same kind of command PASSES.
check FAIL: no ticket; a criterion with no test that names its ID in a file of its level ([develop.levels]
      in aidlc/config.toml; default unit src/**/*.test.ts, int test/*.int.test.ts, contract route tests,
      e2e e2e/features/*.feature); no red record; a red record that exited 0.
check WARN: the red run stopped before the tests ran (a missing module), or its output names none of the ticket's criterion IDs; no green record, or a green record
      older than the red one; a skipped or focused test (.skip, .only, @skip) in a file that names a criterion.
Exit 1 on any FAIL. Never edit an assertion to go green (R8).
`;

// shared readers
export const SKIP = re.compile(String.raw`\b(it|test|describe|Scenario)\.(skip|only|todo)\b|@skip\b|\bxit\(|\bfit\(`);
// The run stopped before any test did: a module that is not there yet makes every test file red, whatever it asserts.
export const NOT_LOADED = re.compile(String.raw`(?i)cannot find module|failed to resolve|ModuleNotFoundError|ImportError|No module named|cannot find symbol|cannot find package|unresolved import|undefined: \w+|was not able to start|error TS\d+`);
export const SKIP_DIRS = $.set(["node_modules", ".git", "dist", "coverage", ".astro", "runbook", "aidlc"]);
export function* walk(repo) {
  for (const [d, subs, files] of $.iter(os.walk(repo))) {
    $.refill(subs, $.arr(subs).filter((s) => !$.in_(s, SKIP_DIRS) && !$.startswith(s, ".")));
    for (const f of $.iter(files)) {
      yield os.path.relpath(os.path.join(d, f), repo);
    }
  }
}

export function tagged(cid, text) {
  const alt = $.replace($.replace(cid, "-", "_"), ".", "_");
  return re.search(`(?<![\\w.])${re.escape(cid)}(?![\\d])|${re.escape(alt)}(?!\\d)`, text) != null;
}

/** The output without the source lines a runner prints around an error: a test name in one of those did not run. */
export function results_only(output) {
  const plain = re.sub(String.raw`\x1b\[[0-9;]*m`, "", output);
  return $.join("\n", $.splitlines(plain).filter((ln) => !$.T(re.match(String.raw`\s*>?\s*\d+\s*[|│]`, ln))));
}

export function record(a, F, want_fail) {
  let f;
  if (!$.T(a.cmd)) {
    sys.exit("give the test command after --");
  }
  const cmd = a.cmd;
  const started = datetime.datetime.now().isoformat({ timespec: "seconds" });
  const p = subprocess.run(cmd, { capture_output: true, text: true, stdin: subprocess.DEVNULL });
  const out = $.plus(p.stdout, p.stderr);
  const tail = $.join("\n", $.slice($.splitlines(out), -40));
  const kind = ($.T(want_fail) ? "red" : "green");
  if ($.T(want_fail) && $.eq(p.returncode, 0)) {
    $.print(tail);
    $.print("Result: FAIL: the tests passed before the implementation exists; they do not prove the criteria. Nothing recorded.");
    sys.exit(1);
  }
  if (!$.T(want_fail) && !$.eq(p.returncode, 0)) {
    $.print(tail);
    $.print("Result: FAIL: the tests still fail. Nothing recorded.");
    sys.exit(1);
  }
  const path = D.evidence_path(F, a.ticket, kind);
  os.makedirs(os.path.dirname(path), { exist_ok: true });
  const $$1 = $.open(path, "w", { encoding: "utf-8" });
  f = $.enter($$1);
  try {
    json.dump($.dict({
      ticket: a.ticket, kind: kind, command: $.join(" ", cmd), exit: p.returncode,
      at: started, names: $.sorted($.set(re.findall(String.raw`US-\d+\.\d+`, $.replace($.replace(results_only(out), "_", "."), "US.", "US-")))),
      tail: tail,
    }), f, { indent: 2 });
  } finally {
    $.exit($$1);
  }
  $.print(tail);
  $.print(`Result: PASS: ${kind} run recorded in ${os.path.relpath(path)}`);
}

export function check(a, F, repo, cfg) {
  let c, cid, globs, other, hits, p, g, stop;
  const [fails, warns] = [[], []];
  const t = D.ticket(F, a.ticket);
  if (!$.T(t)) {
    $.print(`FAIL: ${os.path.relpath(D.ticket_path(F, a.ticket))} not found`);
    $.print("Result: FAIL");
    sys.exit(1);
  }
  const levels = $.at(D.settings(cfg), "levels");
  const files = $.list(walk(repo));
  const texts = $.dict();
  function text(p) {
    if (!$.in_(p, texts)) {
      $.put(texts, p, S.read(os.path.join(repo, p)));
    }
    return $.at(texts, p);
  }
  const found = $.dict();
  for ([cid, c] of $.iter($.items($.at(t, "criteria")))) {
    globs = $.get(levels, $.at(c, "level"), []);
    // `test/*.test.ts` also matches `test/pay.int.test.ts`, which proves the integration level and not this one
    other = ($.at(c, "level") === "unit" ? $.get(levels, "int", []) : []);
    hits = files.filter((p) => $.arr(globs).some((g) => $.T(fnmatch.fnmatch(p, g))) && !($.arr(other).some((g) => $.T(fnmatch.fnmatch(p, g)))) && $.T(tagged(cid, text(p))));
    if (!$.T(hits) && $.at(c, "level") === "e2e") {
      hits = files.filter((p) => $.startswith(p, "e2e/") && $.T(tagged(cid, text(p))));
    }
    $.put(found, cid, hits);
    if (!$.T(hits)) {
      $.append(fails, `${$.str(cid)}: no ${$.str($.at(c, "level"))} test names it (looked in ${($.join(", ", globs) || "no globs")})`);
    }
    for (p of $.iter(hits)) {
      for (const line of $.iter($.splitlines(text(p)))) {
        if ($.T($.search(SKIP, line)) && ($.T(tagged(cid, line)) || $.in_("only", line))) {
          $.append(warns, `${$.str(p)}: skipped or focused test near ${$.str(cid)}: ${$.str($.slice($.strip(line), null, 80))}`);
          break;
        }
      }
    }
  }
  const red = S.read(D.evidence_path(F, a.ticket, "red"));
  const green = S.read(D.evidence_path(F, a.ticket, "green"));
  const r = ($.T(red) ? json.loads(red) : null);
  g = ($.T(green) ? json.loads(green) : null);
  if (!$.T(r)) {
    $.append(fails, `no red run recorded: run the new tests before the code with \`test_first.mjs record-red --ticket ${$.str(a.ticket)} -- <cmd>\``);
  } else if ($.eq($.get(r, "exit"), 0)) {
    $.append(fails, "the recorded red run exited 0");
  } else if (!($.arr($.at(t, "criteria")).some((cid) => $.in_(cid, $.get(r, "names", [])) || $.T(tagged(cid, results_only($.get(r, "tail", ""))))))) {
    stop = $.search(NOT_LOADED, $.get(r, "tail", ""));
    $.append(warns, ($.T(stop) ? `the red run stopped before the tests ran ('${$.str(stop.group(0))}'): any test would be red, so it proves nothing about these. Add an empty stub of the new module and record the run again, so each test fails on what it asserts` : "the red run's output names none of the ticket's criteria; put the ID in each test name"));
  }
  if (!$.T(g)) {
    $.append(warns, `no green run recorded (\`test_first.mjs record-green --ticket ${$.str(a.ticket)} -- <cmd>\`)`);
  } else if ($.T(r) && $.lt($.get(g, "at", ""), $.get(r, "at", ""))) {
    $.append(warns, "the green run is older than the red run");
  }
  $.print(`${$.str(a.ticket)}: ${$.str($.sum($.arr($.values(found)).filter((v) => $.T(v)).map((v) => 1)))}/${$.str($.len(found))} criteria have a test at their level; red ${($.T(r) ? $.plus("recorded ", $.at(r, "at")) : "missing")}; green ${($.T(g) ? $.plus("recorded ", $.at(g, "at")) : "missing")}`);
  for ([cid, hits] of $.iter($.items(found))) {
    $.print(`  ${$.str(cid)} (${$.str($.at($.at($.at(t, "criteria"), cid), "level"))}): ${($.join(", ", $.slice(hits, null, 3)) || "-")}`);
  }
  for (const x of $.iter(fails)) {
    $.print("FAIL:", x);
  }
  for (const x of $.iter(warns)) {
    $.print("WARN:", x);
  }
  $.print("Result:", (fails.length > 0 ? "FAIL" : "PASS"));
  sys.exit((fails.length > 0 ? 1 : 0));
}

export function main() {
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("action", { choices: ["record-red", "record-green", "check"] });
  ap.add_argument("--root", { required: true, help: "feature folder, number (003) or name" });
  ap.add_argument("--ticket", { required: true, help: "T-nnn" });
  ap.add_argument("--repo", { default: null });
  const argv = $.slice(sys.argv, 1);
  const cmd = ($.in_("--", argv) ? $.slice(argv, $.plus($.index(argv, "--"), 1)) : []);
  const a = ap.parse_args(($.in_("--", argv) ? $.slice(argv, null, $.index(argv, "--")) : argv));
  a.cmd = cmd;
  const cfg = aidlc_config.load();
  const repo = $.or(a.repo, () => $.get(cfg, "_repo_root", "."));
  const F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg));
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  if (a.action === "check") {
    check(a, F, repo, cfg);
  } else {
    record(a, F, a.action === "record-red");
  }
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
