#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-workflow-status/scripts/aidlc_launch.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "./aidlc_rt.mjs";
import * as D from "./aidlc_develop.mjs";
const { json, os, re } = $.std;
/*Shared readers for the Phase 4 (Launch) checkers: the release range, its tickets, and release evidence.

Not a command. Imported by release_manifest.mjs, assurance_run.mjs, assurance_check.mjs, migration_check.mjs,
rollback_rehearse.mjs, smoke.mjs and delivery_metrics.mjs. Standard library only.

The framework's reading of a release: the release candidate (RC) is a git ref, normally the feature branch with
every ticket merged into it; the base is the last `v*` tag before it, else the default branch, else (the work is
already merged and nothing was ever tagged) the commit that brought the framework in. The release is the
merge or deploy the owner asks for (G5), then optionally a `v*` tag. Evidence for
one release lives in `<feature>/operations/release/`, keyed by the RC's commit so a stale result shows. */

export const TRAILER = re.compile(String.raw`(?im)^Tasks?:\s*(.+)$`);
export const FIXES = re.compile(String.raw`(?im)^Fixes:\s*(DEF-\d+)`);
export function release_dir(feature, ...parts) {
  return os.path.join(feature, "operations", "release", ...$.arr(parts));
}

/** The newest v* tag; with `rc`, the newest one that is not the release candidate itself. */
export function last_tag(repo, rc = null) {
  const tip = ($.T(rc) ? sha(repo, rc) : "");
  return $.first($.split(D.git(repo, "tag", "--list", "v*", "--sort=-v:refname")), (t) => (!$.T(tip) || !$.eq(sha(repo, t), tip)), (t) => t, null);
}

/** What the release is compared with. Once the work is merged, the default branch differs from the release in nothing,
 * and every check of an empty release passes: then it is everything since the framework came in. */
export function default_base(repo, cfg, rc = "HEAD") {
  const main = $.get($.get($.or(cfg, () => $.dict()), "project", $.dict()), "default_branch", "main");
  const ref = D.base_ref(repo, main);
  const ahead = ($.T(ref) ? $.strip(D.git(repo, "rev-list", "--count", `${$.str(ref)}..${$.str(rc)}`)) : "0");
  return $.or(last_tag(repo, rc), () => (!$.in_(ahead, $.tuple(["", "0"])) ? ref : $.or(D.adopted(repo, cfg), () => $.or(ref, () => main))));
}

/** Why there is nothing to release between base and rc, or "". */
export function empty_release(repo, base, rc) {
  if ($.T(sha(repo, base)) && $.T(sha(repo, rc)) && $.strip(D.git(repo, "rev-list", "--count", `${$.str(base)}..${$.str(rc)}`)) === "0") {
    return `no commits in ${$.str(base)}..${$.str(rc)}: there is nothing in this release to check. Pass --base with the version it is compared with`;
  }
  return "";
}

export function sha(repo, ref) {
  return $.strip(D.git(repo, "rev-parse", "--verify", "--quiet", `${$.str(ref)}^{commit}`));
}

/** [{sha, author, date, subject, body, tasks: [T-nnn], feature: 'NNN' or '', refs: [('NNN' or '', T-nnn)], defects: [DEF-n]}] in base..rc, oldest first. */
export function range_commits(repo, base, rc) {
  let f, msg, tasks, feats, refs;
  const raw = D.git(repo, "log", "--reverse", "--format=%H%x1f%an%x1f%aI%x1f%s%x1f%b%x1e", `${$.str(base)}..${$.str(rc)}`);
  const out = [];
  for (const rec of $.iter($.split(raw, "\u001e"))) {
    f = $.split($.strip(rec, "\n"), "\u001f");
    if ($.len(f) !== 5) {
      continue;
    }
    msg = $.plus($.plus($.at(f, 3), "\n"), $.at(f, 4));
    [tasks, feats, refs] = [[], [], []];
    for (const line of $.iter($.findall(TRAILER, msg))) {
      for (const m of $.iter(re.finditer(String.raw`(?:(\d{3})/)?(T-\d+)`, line))) {
        $.append(tasks, m.group(2));
        $.append(refs, $.tuple([$.or(m.group(1), () => ""), m.group(2)]));
        if ($.T(m.group(1))) {
          $.append(feats, m.group(1));
        }
      }
    }
    $.append(out, $.dict({
      sha: $.slice($.at(f, 0), null, 9), full: $.at(f, 0), author: $.at(f, 1), date: $.slice($.at(f, 2), null, 10), subject: $.at(f, 3), body: $.at(f, 4),
      tasks: tasks, features: feats, refs: refs, defects: $.findall(FIXES, msg),
    }));
  }
  return out;
}

/** The tasks of this feature that a commit names. Task numbers start again in each feature: 007/T-002 is not our T-002. */
export function own_tasks(commit, feature) {
  const num = $.slice(os.path.basename(os.path.normpath(feature)), null, 3);
  return $.arr($.at(commit, "refs")).filter(([nnn, t]) => $.in_(nnn, $.tuple(["", num]))).map(([nnn, t]) => t);
}

export function changed_files(repo, base, rc) {
  return $.splitlines(D.git(repo, "diff", "--name-only", `${$.str(base)}...${$.str(rc)}`)).filter((p) => $.T(p));
}

export function write_json(path, data) {
  let f;
  os.makedirs(os.path.dirname(path), { exist_ok: true });
  const $$1 = $.open(path, "w", { encoding: "utf-8" });
  f = $.enter($$1);
  try {
    json.dump(data, f, { indent: 2 });
  } finally {
    $.exit($$1);
  }
}

export function read_json(path) {
  let f;
  try {
    const $$2 = $.open(path, { encoding: "utf-8" });
    f = $.enter($$2);
    try {
      return json.load(f);
    } finally {
      $.exit($$2);
    }
  } catch ($$e) {
    if ($.is_error($$e, $.OSError, $.ValueError)) {
      return null;
    } else {
      throw $$e;
    }
  }
}
