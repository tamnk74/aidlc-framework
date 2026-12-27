#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-release-assurance/scripts/assurance_run.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as L from "../../aidlc-workflow-status/scripts/aidlc_launch.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, datetime, glob, os, re, subprocess, sys, time } = $.std;
const __file__ = $.file(import.meta.url);
const __doc__ = `Run the full suite against the release candidate and re-check mutation on the critical modules it touches.

Usage: assurance_run.mjs --root NNN [--base v1.2.0|main] [--rc HEAD] [--steps baseline,test_int,e2e,scans]
                        [--mutation] [--dry-run]

The RC must be checked out (HEAD is the RC) with no modified tracked files: the result is evidence about
one commit. Steps are commands from aidlc/config.toml [commands]; \`scans\` is the security-scan command.
Without --steps, the required ones run: baseline always ([commands] baseline, else lint, typecheck, test and
build joined); test_int, e2e and scans when [commands] defines
them (test_int and e2e only when the range touches the [release] integration_paths / e2e_paths prefixes,
if those lists are set). A step with no command prints "skipped: <step>".
--mutation runs mutation_check.mjs on every critical module the range touches, writes
operations/release/mutation.json, and lists NEW survivors: ones no ticket's Develop run already recorded.
Results go to operations/release/assurance.json, keyed by the RC's commit; a re-run of one step keeps the
others when the commit is the same. It never edits code or tests. Exit 1 when a step or the re-check fails.
`;

// shared readers
export const MUTATION = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-mutation-gate", "scripts", "mutation_check.mjs");
/** Steps the range needs. test_int and e2e run when their [commands] entry exists and the change touches
 * the path prefixes in [release] integration_paths / e2e_paths (all changes when those are not set). */
export function required(files, cfg = null) {
  let paths;
  cfg = $.or(cfg, () => aidlc_config.load());
  const [cmds, rel] = [$.get(cfg, "commands", $.dict()), ($.isinstance($.get(cfg, "release"), $.dict) ? $.get(cfg, "release", $.dict()) : $.dict())];
  const steps = ["baseline"];
  for (const [step, key] of $.iter($.tuple([$.tuple(["test_int", "integration_paths"]), $.tuple(["e2e", "e2e_paths"])]))) {
    if (!$.in_(step, cmds)) {
      $.print(`skipped: ${$.str(step)} (no [commands] ${$.str(step)} in aidlc/config.toml)`);
      continue;
    }
    paths = $.tuple($.arr($.get(rel, key, [])).filter((p) => $.isinstance(p, $.str)));
    if (!$.T(paths) || $.arr(files).some((f) => $.startswith(f, paths))) {
      $.append(steps, step);
    }
  }
  if ($.in_("scans", cmds)) {
    $.append(steps, "scans");
  } else {
    $.print("skipped: scans (no [commands] scans in aidlc/config.toml)");
  }
  return steps;
}

export function command(cfg, step) {
  const cmd = (step === "baseline" ? D.baseline(cfg) : $.get($.get(cfg, "commands", $.dict()), step));
  if (!$.T(cmd) && step === "baseline") {
    sys.exit("no [commands] baseline or test in aidlc/config.toml: set the command every change must pass (/aidlc-adopt)");
  }
  if (!$.T(cmd)) {
    sys.exit(`no [commands] ${$.str(step)} in aidlc/config.toml`);
  }
  return cmd;
}

export function survivors_key(s, f) {
  return $.tuple([f, $.get(s, "op", ""), $.strip(re.sub(String.raw`\s+`, " ", $.get(s, "after", "")))]);
}

export function main() {
  let c, s, t0, log, lf, p, tail, out, ran, known, new_;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { required: true });
  ap.add_argument("--base", { default: null });
  ap.add_argument("--rc", { default: "HEAD" });
  ap.add_argument("--steps", { default: "" });
  ap.add_argument("--mutation", { action: "store_true" });
  ap.add_argument("--dry-run", { action: "store_true", help: "say what would run; run nothing" });
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = os.path.abspath($.or(a.repo, () => $.get(cfg, "_repo_root", ".")));
  const F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg));
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  const base = $.or(a.base, () => L.default_base(repo, cfg, a.rc));
  const rc = L.sha(repo, a.rc);
  if (!$.T(rc)) {
    sys.exit(`unknown ref ${$.str(a.rc)}`);
  }
  const files = L.changed_files(repo, base, rc);
  const steps = $.or($.split(a.steps, ",").filter((s) => $.strip(s)).map((s) => $.strip(s)), () => required(files, cfg));
  const plan = $.arr(steps).map((s) => $.tuple([s, command(cfg, s)]));
  $.print(`RC ${$.str($.slice(rc, null, 12))} vs ${$.str(base)}: ${$.str($.len(files))} changed file(s); steps: ${$.join(", ", steps)}`);
  if ($.T(a.dry_run)) {
    for ([s, c] of $.iter(plan)) {
      $.print(`  would run ${$.str(s)}: ${$.str(c)}`);
    }
    $.print("Result: PASS (dry run)");
    return;
  }
  if (!$.eq(L.sha(repo, "HEAD"), rc)) {
    sys.exit(`check out the RC first: HEAD is ${$.str($.slice(L.sha(repo, "HEAD"), null, 12))}, the RC is ${$.str($.slice(rc, null, 12))}`);
  }
  const dirty = $.splitlines(D.git(repo, "status", "--porcelain", "--untracked-files=no")).filter((l) => $.strip(l));
  if (dirty.length > 0) {
    sys.exit(`${$.str($.len(dirty))} modified tracked file(s): commit or stash them; assurance is about one commit`);
  }
  const path = L.release_dir(F, "assurance.json");
  const old = $.or(L.read_json(path), () => $.dict());
  const result = ($.eq($.get(old, "rc"), rc) ? old : $.dict({ rc: rc, base: base, steps: $.dict() }));
  $.put(result, "at", datetime.datetime.now().isoformat({ timespec: "seconds" }));
  let failed = false;
  for ([s, c] of $.iter(plan)) {
    t0 = time.time();
    // stream to a log file so a stopped run keeps what it printed (the JSON below keeps finished steps)
    log = L.release_dir(F, `assurance-${$.str(s)}.log`);
    os.makedirs(os.path.dirname(log), { exist_ok: true });
    const $$1 = $.open(log, "w", { encoding: "utf-8" });
    lf = $.enter($$1);
    try {
      p = subprocess.run(c, { shell: true, cwd: repo, stdout: lf, stderr: subprocess.STDOUT, stdin: subprocess.DEVNULL });
    } finally {
      $.exit($$1);
    }
    const $$2 = $.open(log, { encoding: "utf-8", errors: "replace" });
    lf = $.enter($$2);
    try {
      tail = $.join("\n", $.slice($.splitlines(lf.read()), -25));
    } finally {
      $.exit($$2);
    }
    $.put($.at(result, "steps"), s, $.dict({
      command: c, exit: p.returncode, seconds: $.round($.minus(time.time(), t0)), tail: tail,
      log: os.path.relpath(log, F),
    }));
    $.print(`${($.eq(p.returncode, 0) ? "PASS" : "FAIL")}  ${$.str(s)}: ${$.str(c)} (${$.str($.round($.minus(time.time(), t0)))}s)`);
    if (!$.eq(p.returncode, 0)) {
      failed = true;
      $.print(tail);
    }
    L.write_json(path, result);
  }
  if ($.T(a.mutation)) {
    out = L.release_dir(F, "mutation.json");
    p = subprocess.run([sys.executable, MUTATION, "--base", base, "--out", out], { cwd: repo, capture_output: true, text: true });
    $.print($.strip(p.stdout));
    ran = (os.path.isfile(out) ? L.read_json(out) : null);
    known = $.set();
    for (const ev of $.iter(glob.glob(os.path.join(F, "construction", "evidence", "*-mutation.json")))) {
      for (const [f, r] of $.iter($.items($.get($.or(L.read_json(ev), () => $.dict()), "files", $.dict())))) {
        known = $.ior(known, $.set($.arr($.get(r, "survived", [])).map((s) => survivors_key(s, f))));
      }
    }
    new_ = [];
    if ($.T(ran) && $.ge($.get(ran, "at", ""), $.slice($.at(result, "at"), null, 10))) {
      for (const [f, r] of $.iter($.items($.get(ran, "files", $.dict())))) {
        new_ = $.iadd(new_, $.arr($.get(r, "survived", [])).filter((s) => !$.in_(survivors_key(s, f), known)).map((s) => $.dict(s, { file: f })));
      }
    }
    $.put(result, "mutation", $.dict({
      exit: p.returncode, applies: !$.in_("does not apply", p.stdout),
      new_survivors: new_, file: os.path.relpath(out, F),
    }));
    for (s of $.iter(new_)) {
      $.print(`NEW SURVIVOR ${$.str($.at(s, "file"))}:${$.str($.at(s, "line"))} (${$.str($.at(s, "op"))}): ${$.str($.slice($.at(s, "after"), null, 90))}`);
    }
    if (!$.eq(p.returncode, 0) || new_.length > 0) {
      failed = true;
    }
    L.write_json(path, result);
  }
  $.print(`Recorded in ${os.path.relpath(path)}`);
  $.print("Result:", (failed ? "FAIL" : "PASS"));
  sys.exit((failed ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
