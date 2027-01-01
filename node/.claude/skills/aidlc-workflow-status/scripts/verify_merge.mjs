#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-workflow-status/scripts/verify_merge.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "./aidlc_rt.mjs";
import * as D from "./aidlc_develop.mjs";
import * as aidlc_config from "./aidlc_config.mjs";
const { argparse, json, os, subprocess, sys, tomllib } = $.std;
const __doc__ = `Run the project's tests on the committed work branch and record that they passed, so the guard lets the agent merge it.

Usage: verify_merge.mjs            in the checkout of the work branch

For solo projects with \`[guard] agent_merge = true\` in aidlc/config.local.toml. It runs \`[commands] baseline\`, or \`test\`, as the
default branch's aidlc/config.toml has it, so a branch cannot loosen the command that judges it. Nothing is recorded unless the
command passes, everything is committed and the branch holds the whole default branch: then what was tested is what lands.
A record names one commit. A new commit needs a new run. It says the tests passed, not that a person reviewed the change.
`;

// shared readers
export function stop(why) {
  $.print(`FAIL: ${$.str(why)}\nResult: FAIL. Nothing recorded.`);
  sys.exit(1);
}

export function command_of(text) {
  let commands;
  try {
    commands = $.or($.get(tomllib.loads(text), "commands"), () => $.dict());
  } catch ($$e) {
    if ($.is_error($$e, $.ValueError)) {
      return "";
    } else {
      throw $$e;
    }
  }
  return $.str($.or($.get(commands, "baseline"), () => $.or($.get(commands, "test"), () => "")));
}

export function main() {
  let f;
  argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter }).parse_args();
  const cfg = aidlc_config.load();
  const repo = $.get(cfg, "_repo_root", ".");
  const base = $.get($.get(cfg, "project", $.dict()), "default_branch", "main");
  if ($.T(aidlc_config.strict(cfg))) {
    stop("strict or team mode is on: a person merges here");
  }
  const branch = D.branch(repo);
  if ($.eq(branch, base) || !$.T($.fullmatch(D.WORK_BRANCH, branch))) {
    stop(`on ${$.str($.or(branch, () => "no branch"))}: run this on a work branch such as feat/x or fix/y`);
  }
  const sha = $.strip(D.git(repo, "rev-parse", "HEAD"));
  if ($.strip(D.git(repo, "status", "--porcelain"))) {
    stop("there is work that is not committed, and the tests would see it");
  }
  if ($.strip(D.git(repo, "rev-list", "--count", `HEAD..refs/heads/${$.str(base)}`)) !== "0") {
    stop(`${$.str(branch)} is behind ${$.str(base)}: merge ${$.str(base)} into it first, then run this again`);
  }
  const command = command_of(D.git(repo, "show", `${$.str(base)}:./aidlc/config.toml`));
  if (!$.T(command)) {
    stop(`aidlc/config.toml on ${$.str(base)} names no [commands] baseline or test`);
  }
  $.print(`running on ${$.str(branch)} at ${$.str($.slice(sha, null, 9))}: ${$.str(command)}`, { flush: true });
  const code = subprocess.run(["sh", "-c", command], { cwd: repo, stdin: subprocess.DEVNULL }).returncode;
  if (!$.eq(code, 0)) {
    stop(`the command exited ${$.str(code)}`);
  }
  if ($.strip(D.git(repo, "rev-parse", "HEAD")) !== sha || $.strip(D.git(repo, "status", "--porcelain"))) {
    stop("the run changed the checkout: commit or ignore what it wrote, and run this again");
  }
  const common = os.path.realpath(os.path.join(repo, $.strip(D.git(repo, "rev-parse", "--git-common-dir"))));
  const folder = os.path.join(common, "aidlc", "verified");
  os.makedirs(folder, { exist_ok: true });
  const $$1 = $.open(os.path.join(folder, sha), "w", { encoding: "utf-8" });
  f = $.enter($$1);
  try {
    json.dump($.dict({ branch: branch, command: command }), f);
  } finally {
    $.exit($$1);
  }
  $.print(`Result: PASS: recorded. Merge with \`git checkout ${$.str(base)} && git merge --no-ff ${$.str(branch)}\`.`);
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
