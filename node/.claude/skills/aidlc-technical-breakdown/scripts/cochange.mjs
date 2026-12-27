#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-technical-breakdown/scripts/cochange.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
const { argparse, collections, itertools, subprocess, sys } = $.std;
const __doc__ = `List the files that change in the same commit most often: coupling the imports do not show.

Usage: cochange.mjs [PATH ...] [--since "12 months ago"] [--top 15] [--max-files 30] [--repo .]

PATH limits the pairs to those with at least one file under it. Commits that touch more than --max-files files (a rename,
a format run) say nothing about coupling and are left out, and so are merges and the first commit. The share is of the commits of the rarer file: 80% means that
four times out of five, changing it meant changing the other one too.
Exit 1 when there is no history to read. It judges nothing: a pair is a question to ask, not a fault.
`;

export function main() {
  let y, c, n, x, $$1;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("path", { nargs: "*" });
  ap.add_argument("--since", { default: "12 months ago" });
  ap.add_argument("--top", { type: $.int, default: 15 });
  ap.add_argument("--max-files", { type: $.int, default: 30 });
  ap.add_argument("--repo", { default: "." });
  const a = ap.parse_args();
  const p = subprocess.run([
    "git", "-C", a.repo, "-c", "core.quotepath=off", "log", `--since=${$.str(a.since)}`, "--min-parents=1", "--max-parents=1",
    "--format=%x1e", "--name-only",
  ], { capture_output: true, text: true });
  if ($.T(p.returncode)) {
    sys.exit(`git log failed: ${$.str($.slice($.strip(p.stderr), null, 200))}`);
  }
  let commits = $.split(p.stdout, "\u001e").map((c) => $.sorted($.minus($.set($.split(c, "\n")), $.set([""]))));
  const big = $.sum(commits.map((c) => $.gt($.len(c), a.max_files)));
  commits = commits.filter((c) => (0 < ($$1 = $.len(c)) && $.le($$1, a.max_files)));
  const under = $.arr(a.path).filter((x) => !$.in_($.strip(x, "/"), $.tuple(["", "."]))).map((x) => $.removeprefix($.strip(x, "/"), "./"));
  const ours = (f) => (!(under.length > 0) || under.some((u) => $.eq(f, u) || $.startswith(f, $.plus(u, "/"))));
  const [alone, pairs] = [collections.Counter(), collections.Counter()];
  for (c of $.iter(commits)) {
    $.update(alone, c);
    $.update(pairs, $.arr(itertools.combinations(c, 2)).filter((x) => $.T(ours($.at(x, 0))) || $.T(ours($.at(x, 1)))));
  }
  if (!($.arr(alone).some((f) => $.T(ours(f))))) {
    sys.exit(`no commit since ${$.str(a.since)} touches ${($.join(", ", a.path) || "anything")}: nothing to read`);
  }
  $.print((`${$.str($.len(commits))} commits since ${$.str(a.since)}` + ($.T(big) ? `; ${$.str(big)} with more than ${$.str(a.max_files)} files left out` : "")));
  const seen = $.slice($.arr($.most_common(pairs)).filter(([x, n]) => $.gt(n, 1)).map(([x, n]) => $.tuple([n, x])), null, a.top);
  for ([n, [x, y]] of $.iter(seen)) {
    $.print(`${$.fmt(n, "4")}x ${$.fmt($.floordiv($.times(n, 100), $.min($.at(alone, x), $.at(alone, y))), "3")}%  ${$.str(x)}  +  ${$.str(y)}`);
  }
  if (!$.T(seen)) {
    $.print("No two files changed together more than once.");
  }
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
