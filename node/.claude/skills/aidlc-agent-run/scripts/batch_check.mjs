#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-agent-run/scripts/batch_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, os, re, sys } = $.std;
const __doc__ = `Check that a change is a small, traceable batch: under the size cap, off main, every commit naming its task and model.

Usage: batch_check.mjs [--root NNN --ticket T-003] [--base main] [--cap 400] [--total-cap 800] [--repo .]

Counts added + removed lines since the merge base with --base (default: [project] default_branch), plus
uncommitted and untracked files. Records and generated files do not count (aidlc/, lockfiles, snapshots).
Caps come from [develop] max_code_lines / max_diff_lines in aidlc/config.toml; a fast-lane page has its own, fast_max_code_lines.

FAIL: on the default branch; non-test code over the cap; everything over the total cap; a commit
      without a \`Task: NNN/T-nnn\` trailer (or \`Fixes: DEF-nnnn\` in the bug-fix lane);
      a commit whose code is filed under a task that does not exist or was already done at the base;
      with --ticket, a commit that names another task.
WARN: the branch is behind the base (branched from an older commit, or not rebased); a commit that states no model (\`Co-Authored-By: Claude <model>\` or \`Model:\` trailer: say "none"
      when a person wrote it); uncommitted changes; the plan says unattended but this is not a worktree.
Exit 1 on any FAIL. Evidence for Gate G3.
`;

// shared readers
export const TASK = re.compile(String.raw`(?im)^(Task|Tasks):\s*(\d{3}/)?T-\d+|^Fixes:\s*DEF-\d+`);
export const MODEL = re.compile(String.raw`(?im)^Co-Authored-By:\s*Claude\b.*|^Model:\s*\S+`);
export function main() {
  let big, c, msg, named, F, plan, x;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { default: null, help: "feature folder, number (003) or name" });
  ap.add_argument("--ticket", { default: null, help: "T-nnn" });
  ap.add_argument("--base", { default: null });
  ap.add_argument("--cap", { type: $.int, default: null, help: "max changed lines of non-test code" });
  ap.add_argument("--total-cap", { type: $.int, default: null, help: "max changed lines in all" });
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const st = D.settings(cfg);
  const repo = $.or(a.repo, () => $.get(cfg, "_repo_root", "."));
  const base = $.or(a.base, () => $.get($.get(cfg, "project", $.dict()), "default_branch", "main"));
  const lane = ($.T(a.root) ? S.resolve_feature(a.root, aidlc_config.specs_root(cfg)) : null);
  const fast = ($.bool(lane) && D.is_fast(lane));
  const [cap, total_cap] = [$.or(a.cap, () => $.at(st, ($.T(fast) ? "fast_max_code_lines" : "max_code_lines"))), $.or(a.total_cap, () => $.at(st, "max_diff_lines"))];
  if (!$.T(D.is_git(repo))) {
    sys.exit(`${$.str(repo)} is not a git repository`);
  }
  const [fails, warns] = [[], []];
  const br = D.branch(repo);
  if ($.eq(br, base) || $.eq(br, $.get($.get(cfg, "project", $.dict()), "default_branch", "main"))) {
    $.append(fails, `on ${$.str(br)}: work on a branch of its own (feat/NNN-slug, fix/slug) or a worktree`);
  }
  const behind = $.strip(D.git(repo, "rev-list", "--count", `HEAD..${$.str(base)}`));
  if ($.isdigit(behind) && $.gt($.int(behind), 0)) {
    $.append(warns, `${$.str(br)} is ${behind} commit(s) behind ${$.str(base)}: it was branched from, or has not been rebased onto, the current ${$.str(base)}; rebase before review and re-run the checks`);
  }
  const ch = D.changed(repo, base);
  const code = $.dict($.arr($.items(ch)).filter(([p, v]) => $.T(D.is_code(p))).map(([p, v]) => [p, v]));
  const src = $.dict($.arr($.items(code)).filter(([p, v]) => !$.T(D.is_test(p))).map(([p, v]) => [p, v]));
  const [n_src, n_all] = [$.sum($.arr($.values(src)).map(([x, y]) => $.plus(x, y))), $.sum($.arr($.values(code)).map(([x, y]) => $.plus(x, y)))];
  if ($.gt(n_src, cap)) {
    big = $.slice($.sorted($.items(src), { key: (kv) => $.neg($.plus($.at($.at(kv, 1), 0), $.at($.at(kv, 1), 1))) }), null, 3);
    $.append(fails, ((`${$.str(n_src)} changed lines of non-test code, over the cap of ${$.str(cap)}; biggest: ` + $.join(", ", $.arr(big).map(([p, [x, y]]) => `${$.str(p)} (${$.str($.plus(x, y))})`))) + ($.T(fast) ? ". It belongs in the feature lane." : ". Slice the ticket thinner.")));
  }
  if ($.gt(n_all, total_cap)) {
    $.append(fails, `${$.str(n_all)} changed lines in all, over the total cap of ${$.str(total_cap)}`);
  }
  const cs = D.commits(repo, base);
  const num = ($.T(a.root) ? $.slice(os.path.basename($.or(S.resolve_feature(a.root, aidlc_config.specs_root(cfg)), () => "")), null, 3) : "");
  for (const r of $.iter(D.lanes(repo, base, cfg))) {
    if ($.T(re.search("already done|is not a task|there is no feature", $.at(r, "why")))) {
      $.append(fails, `commit ${$.str($.at(r, "sha"))} '${$.str($.slice($.at(r, "subject"), null, 50))}' is filed under the wrong task: ${$.str($.at(r, "why"))} (R12)`);
    }
  }
  const ours = ($.T(a.ticket) ? re.compile(`(?im)^Tasks?:.*(?<![\\w-])${re.escape(a.ticket)}\\b`) : null);
  const foreign = $.arr(cs).filter((c) => $.T(ours) && !$.T($.search(ours, $.plus($.plus($.at(c, "subject"), "\n"), $.at(c, "body")))));
  if (foreign.length > 0 && $.len(foreign) < $.len(cs) && $.in_($.at(cs, 0), foreign)) {
    $.append(warns, `${$.str($.len(foreign))} of ${$.str($.len(cs))} commits do not name ${$.str(a.ticket)}. When this branch is built on another that is not merged yet, compare with that one: --base <its branch>`);
  }
  for (c of $.iter(cs)) {
    msg = $.plus($.plus($.at(c, "subject"), "\n"), $.at(c, "body"));
    if (!$.T($.search(TASK, msg))) {
      $.append(fails, `commit ${$.str($.at(c, "sha"))} '${$.str($.slice($.at(c, "subject"), null, 50))}' has no \`Task: NNN/T-nnn\` trailer (R12)`);
    } else if ($.T(a.ticket)) {
      named = re.findall(String.raw`(?im)^Tasks?:\s*(.+)$`, msg);
      if (named.length > 0 && !named.some((n) => $.T(re.search(`(?<![\\w-])${re.escape(a.ticket)}\\b`, n)))) {
        $.append(fails, `commit ${$.str($.at(c, "sha"))} names ${$.strip($.at(named, 0))}, not ${($.T(num) ? $.plus(num, "/") : "")}${$.str(a.ticket)}`);
      }
    }
    if (!$.T($.search(MODEL, msg))) {
      $.append(warns, `commit ${$.str($.at(c, "sha"))} states no model (\`Co-Authored-By: Claude <model>\` or \`Model: none\`)`);
    }
  }
  const dirty = $.strip(D.git(repo, "status", "--porcelain"));
  if (dirty) {
    $.append(warns, `${$.str($.len($.splitlines(dirty)))} uncommitted or untracked path(s) counted in the size`);
  }
  if ($.T(a.root) && $.T(a.ticket)) {
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg));
    plan = ($.T(F) ? S.read(D.plan_path(F, a.ticket)) : "");
    if ($.T(re.search("(?i)Agent:.*unattended", plan)) && !$.T(D.in_worktree(repo))) {
      $.append(warns, "the plan says unattended, but this checkout is not a git worktree");
    }
  }
  const where = ($.T(D.in_worktree(repo)) ? "worktree" : "checkout");
  $.print(`${$.str(br)} (${where}) vs ${$.str(base)}: ${$.str($.len(code))} file(s), ${$.str(n_src)} lines of code (cap ${$.str(cap)}), ${$.str(n_all)} in all (cap ${$.str(total_cap)}), ${$.str($.len(cs))} commit(s)`);
  for (x of $.iter(fails)) {
    $.print("FAIL:", x);
  }
  for (x of $.iter(warns)) {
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
