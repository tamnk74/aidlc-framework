#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-agent-run/scripts/batch_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, re, sys } = $.std;
const __doc__ = `Check that a change is a small, traceable batch: under the size cap, off main, every commit naming its task and model.

Usage: batch_check.mjs [--root NNN --ticket T-003] [--base main] [--cap 400] [--total-cap 800] [--repo .]

Counts added + removed lines since the merge base with --base (default: [project] default_branch), plus
uncommitted and untracked files. With --ticket on a branch that holds several tickets, or once the ticket is merged, it counts the
commits that name the ticket and no others. Records and generated files do not count (aidlc/, lockfiles, snapshots).
Caps come from [develop] max_code_lines / max_diff_lines in aidlc/config.toml; a fast-lane page has its own, fast_max_code_lines.

FAIL: on the default branch; non-test code over the cap; everything over the total cap; a commit
      without a \`Task: NNN/T-nnn\` trailer (or \`Fixes: DEF-nnnn\` in the bug-fix lane), unless it changes records alone;
      a commit whose code is filed under a task that does not exist or was already done at the base;
      with --ticket, nothing found that belongs to it.
WARN: with --ticket, commits on the branch that belong to other tickets (each needs its own review); the branch is behind the base (branched from an older commit, or not rebased); a commit that states no model (\`Co-Authored-By: Claude <model>\` or \`Model:\` trailer: say "none"
      when a person wrote it); uncommitted changes; the plan says unattended but this is not a worktree.
Exit 1 on any FAIL. Evidence for Gate G3.
`;

// shared readers
export const TASK = re.compile(String.raw`(?im)^(Task|Tasks):\s*(\d{3}/)?T-\d+|^Fixes:\s*DEF-\d+`);
export const MODEL = re.compile(String.raw`(?im)^Co-Authored-By:\s*Claude\b.*|^Model:\s*\S+`);
export function main() {
  let big, n, files, msg, plan, x;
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
  const own = ($.T(lane) && $.T(a.ticket) ? D.ticket_change(repo, base, lane, a.ticket, cfg) : null);
  const merged = ($.bool(own) && $.at(own, "merged"));
  if (($.eq(br, base) || $.eq(br, $.get($.get(cfg, "project", $.dict()), "default_branch", "main"))) && !$.T(merged)) {
    $.append(fails, `on ${$.str(br)}: work on a branch of its own (feat/NNN-slug, fix/slug) or a worktree`);
  }
  const behind = $.strip(D.git(repo, "rev-list", "--count", `HEAD..${$.str(base)}`));
  if ($.isdigit(behind) && $.gt($.int(behind), 0) && !$.T(merged)) {
    $.append(warns, `${$.str(br)} is ${behind} commit(s) behind ${$.str(base)}: it was branched from, or has not been rebased onto, the current ${$.str(base)}; rebase before review and re-run the checks`);
  }
  const ch = ($.T(own) ? $.at(own, "files") : D.changed(repo, base));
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
  const cs = ($.T(merged) ? $.at(own, "commits") : D.commits(repo, base));
  if ($.T(own) && !$.T($.at(own, "how"))) {
    $.append(fails, D.nothing_to_review(lane, a.ticket, base));
  }
  for (const r of $.iter(($.T(merged) ? [] : D.lanes(repo, base, cfg)))) {
    if ($.T(re.search("already done|is not a task|there is no feature", $.at(r, "why")))) {
      $.append(fails, `commit ${$.str($.at(r, "sha"))} '${$.str($.slice($.at(r, "subject"), null, 50))}' is filed under the wrong task: ${$.str($.at(r, "why"))} (R12)`);
    }
  }
  if ($.T(own) && $.T($.at(own, "others")) && $.T($.at(own, "how"))) {
    n = $.sum($.values($.at(own, "others")));
    $.append(warns, `${$.str(n)} commit(s) of this branch belong to other work (${$.join(", ", $.slice($.list($.at(own, "others")), null, 6))}${($.len($.at(own, "others")) > 6 ? ", ..." : "")}) and were not counted: each needs a review of its own. When this branch is built on another that is not merged yet, pass --base <its branch>`);
  }
  for (const c of $.iter(cs)) {
    files = $.splitlines(D.git(repo, "show", "--format=", "--name-only", "--no-renames", $.at(c, "sha")));
    if (!files.some((p) => ($.T(p)) && ($.T(D.is_code(p))))) {
      continue;  // records alone: there is no task for it to name
    }
    msg = $.plus($.plus($.at(c, "subject"), "\n"), $.at(c, "body"));
    if (!$.T($.search(TASK, msg))) {
      $.append(fails, `commit ${$.str($.at(c, "sha"))} '${$.str($.slice($.at(c, "subject"), null, 50))}' has no \`Task: NNN/T-nnn\` trailer (R12)`);
    }
    if (!$.T($.search(MODEL, msg)) && (!$.T(own) || !$.T(D.named(c)) || $.in_($.at(c, "sha"), $.set($.arr($.at(own, "commits")).map((x) => $.at(x, "sha")))))) {
      $.append(warns, `commit ${$.str($.at(c, "sha"))} states no model (\`Co-Authored-By: Claude <model>\` or \`Model: none\`)`);
    }
  }
  const dirty = $.strip(D.git(repo, "status", "--porcelain"));
  if (dirty && !$.T(merged)) {
    $.append(warns, `${$.str($.len($.splitlines(dirty)))} uncommitted or untracked path(s) counted in the size`);
  }
  if ($.T(a.root) && $.T(a.ticket)) {
    plan = ($.T(lane) ? S.read(D.plan_path(lane, a.ticket)) : "");
    if ($.T(re.search("(?i)Agent:.*unattended", plan)) && !$.T(D.in_worktree(repo)) && !$.T(merged)) {
      $.append(warns, "the plan says unattended, but this checkout is not a git worktree");
    }
  }
  const where = ($.T(D.in_worktree(repo)) ? "worktree" : "checkout");
  $.print((`${$.str(br)} (${where}) vs ${$.str(base)}: ${$.str($.len(code))} file(s), ${$.str(n_src)} lines of code (cap ${$.str(cap)}), ${$.str(n_all)} in all (cap ${$.str(total_cap)}), ${$.str($.len(cs))} commit(s)` + ($.T(own) && $.T($.at(own, "how")) ? `; counted for ${$.str(a.ticket)}: ${$.str($.at(own, "how"))}` : "")));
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
