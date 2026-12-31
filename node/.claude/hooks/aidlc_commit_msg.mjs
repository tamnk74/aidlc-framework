#!/usr/bin/env node
// Made from framework/.claude/hooks/aidlc_commit_msg.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../skills/aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../skills/aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as aidlc_config from "../skills/aidlc-workflow-status/scripts/aidlc_config.mjs";
const { os, subprocess, sys } = $.std;
const __file__ = $.file(import.meta.url);
/*AI-DLC commit check: a git commit-msg hook that says so when product code is about to be committed in no lane (R1, R12).

git runs it for every commit in this repository and its worktrees, whatever folder or tool the session was started
from. That is where it differs from the guard and CLAUDE.md, which Claude Code loads only for a session started here.

It reads the staged files and the message, and asks what lane_check.mjs asks of commits already made: is there product
code, and does a `Task: NNN/T-nnn` or `Fixes: DEF-nnnn` line name approved, open work? Without one it prints why. The
commit goes on, or is refused with `[develop] lane = "fail"` or strict mode in aidlc/config.toml. Merge commits are left alone.
One case is let through: a `Built-ahead:` line, on a work branch, when the only thing missing is a G2 nobody has decided.

`install.mjs install|upgrade --commit-hook` puts it in .git/hooks/commit-msg. Hooks are not cloned: each clone needs it
once, and CI's doctor step stays the check that nobody can skip (`git commit --no-verify` skips this one).
A setup it cannot read never blocks a commit. It judges what is staged against HEAD, so `git commit --amend` with a new
message and no new code passes here; lane_check.mjs reads the commit itself. */
export let code, e;

export const REFUSED = 3;  // the hook in .git refuses on this code only, so a python3 that is missing or broken blocks nobody
export function main(path) {
  let f, message;
  const here = os.path.dirname(os.path.abspath(__file__));
  const top = os.path.dirname(os.path.dirname(here));  // the project, which may be a folder inside the repository
  const merging = $.eq(subprocess.run(["git", "rev-parse", "-q", "--verify", "MERGE_HEAD"], { capture_output: true }).returncode, 0);
  if (merging) {
    return 0;
  }
  const $$1 = $.open(path, { encoding: "utf-8", errors: "replace" });
  f = $.enter($$1);
  try {
    message = $.join("\n", $.splitlines($.at($.split(f.read(), "\n# ------------------------ >8"), 0)).filter((ln) => !$.startswith(ln, "#")));
  } finally {
    $.exit($$1);
  }
  os.chdir(top);  // the shared readers look for the configuration from here
  const cfg = aidlc_config.load(top);
  const [why, tier] = $.unpack(D.lane_of_staged(top, cfg, message), 2);
  if (!$.T(why)) {
    return 0;
  }
  if ($.T(D.built_ahead(top, cfg, message))) {
    $.print("AI-DLC: built ahead of G2: committed on this work branch. It stays in no lane, and cannot be merged in strict mode,\n  until a named person approves G2.", { file: sys.stderr });
    return 0;
  }
  const refuse = D.lane_blocks(cfg);
  $.print((`AI-DLC: this commit has product code (Tier ${$.str(tier)}) in no lane: ${$.str(why)}.\n  Name approved, open work in the message (\`Task: NNN/T-nnn\` or \`Fixes: DEF-nnnn\`). There is none yet? Name the lane first:\n  /aidlc-fast for a small change, /aidlc-new for a feature, /aidlc-fix for a bug.\n` + ($.T(refuse) ? `  Refused: ${$.str(refuse)}.` : "  Committed all the same: [develop] lane = \"warn\".")), { file: sys.stderr });
  return ($.T(refuse) ? REFUSED : 0);
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    try {
      code = main($.at(sys.argv, 1));
    } catch ($$e) {
      if ($.is_error($$e, $.Exception, $.SystemExit)) {
        e = $$e;
        // a hook that breaks must not stop people from committing
        $.print(`AI-DLC: the lane of this commit was not checked (${$.str($.type(e).__name__)}: ${$.str($.slice($.str(e), null, 200))})`, { file: sys.stderr });
        code = 0;
      } else {
        throw $$e;
      }
    }
    sys.exit(code);
  });
}
