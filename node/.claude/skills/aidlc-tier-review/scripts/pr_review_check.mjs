#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-tier-review/scripts/pr_review_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, json, os, re, subprocess, sys, urllib } = $.std;
const __doc__ = `Read the G3 approval from the GitHub pull request: did a person who did not write the change approve the code as it is now?

Usage: pr_review_check.mjs [--pr 42] [--base main] [--repo .]

Used when [review] source = "pull_request" in aidlc/config.toml (gate G3 runs it). Without --pr it takes the pull request of
the current branch. It asks GitHub through the \`gh\` command line (installed and signed in), and only reads.

An approval counts when all of these hold:
  - it is that reviewer's latest verdict, and the reviewer has write access to the repository;
  - the reviewer is a person, not a bot, and neither opened the pull request nor is an author or co-author of a commit in it (R6);
  - no code changed after it: later commits may touch only the specs folder (the gate row, the review record).
FAIL: GitHub cannot be read; the pull request is closed, a draft, or aimed at another branch; the checkout is not what was
      pushed; someone's latest verdict asks for changes; no approval counts.
WARN: the base branch is not protected on GitHub; an author or co-author who is not tied to a GitHub account.
Exit 1 on any FAIL. Evidence for Gate G3; the approver's name goes in the gate log only on their word (R4).
`;

// shared readers
export const API = "repos/{owner}/{repo}";  // gh fills these in from the checkout's remote (or GH_REPO)
export const CO_AUTHOR = re.compile(String.raw`(?im)^Co-authored-by:\s*(.+?)\s*<([^>]*)>\s*$`);
export const NOREPLY = re.compile(String.raw`(?i)^(?:\d+\+)?([^@]+)@users\.noreply\.github\.com$`);
export class Unreadable extends $.Exception {
}

export function gh(repo, ...args) {
  let p;
  try {
    p = subprocess.run(["gh", ...$.arr(args)], { cwd: repo, capture_output: true, text: true, timeout: 60, stdin: subprocess.DEVNULL });
  } catch ($$e) {
    if ($.is_error($$e, $.FileNotFoundError)) {
      throw $.error(new Unreadable("the GitHub command line `gh` is not installed: install it and run `gh auth login`"));
    } else if ($.is_error($$e, subprocess.TimeoutExpired)) {
      throw $.error(new Unreadable("GitHub did not answer within a minute"));
    } else {
      throw $$e;
    }
  }
  if (!$.eq(p.returncode, 0)) {
    throw $.error(new Unreadable($.slice($.at($.splitlines(($.strip(p.stderr) || ($.strip(p.stdout) || `gh exited ${$.str(p.returncode)}`))), 0), null, 200)));
  }
  try {
    return json.loads(p.stdout);
  } catch ($$e) {
    if ($.is_error($$e, $.ValueError)) {
      throw $.error(new Unreadable("gh did not answer with JSON"));
    } else {
      throw $$e;
    }
  }
}

export function pages(repo, path, most = 5) {
  let got;
  let out = [];
  for (const n of $.iter($.range(1, $.plus(most, 1)))) {
    got = gh(repo, "api", `${$.str(path)}?per_page=100&page=${$.str(n)}`);
    out = $.iadd(out, got);
    if ($.len(got) < 100) {
      break;
    }
  }
  return out;
}

/** What the check needs, from GitHub's REST API (GraphQL is not open to every session). */
export function fetch(repo, number, base) {
  let found, user, $$1, $$2;
  if (!$.T(number)) {
    found = gh(repo, "api", `${API}/pulls?state=all&head={owner}:${$.str(urllib.parse.quote(D.branch(repo), { safe: "" }))}`);
    if (!$.T(found)) {
      throw $.error(new Unreadable(`branch ${$.str(D.branch(repo))} has no pull request: open one, or name it with --pr (gate scope 'T-003, PR #42')`));
    }
    number = $.at($.first(found, (p) => ($.at(p, "state") === "open"), (p) => p, $.at(found, 0)), "number");
  }
  const pr = gh(repo, "api", `${API}/pulls/${$.str(number)}`);
  const latest = $.dict();  // each person's last verdict; a comment does not replace one
  for (const r of $.iter(pages(repo, `${API}/pulls/${$.str(number)}/reviews`))) {
    if ($.in_($.at(r, "state"), $.tuple(["APPROVED", "CHANGES_REQUESTED", "DISMISSED"]))) {
      user = $.or($.get(r, "user"), () => $.dict());
      $.put(latest, $.lower($.or($.get(user, "login"), () => "(deleted account)")), $.dict({
        who: $.or($.get(user, "login"), () => "(deleted account)"), type: $.get(user, "type"),
        state: $.at(r, "state"), at: $.or($.get(r, "commit_id"), () => ""),
      }));
    }
  }
  for (const v of $.iter($.values(latest))) {
    if ($.at(v, "state") !== "DISMISSED" && $.at(v, "type") === "User") {
      $.put(v, "access", $.get(gh(repo, "api", `${API}/collaborators/${$.str($.at(v, "who"))}/permission`), "permission"));
    }
  }
  [$$2, $$1] = [$.list($.values(latest)), pages(repo, `${API}/pulls/${$.str(number)}/commits`)];
  $.put(pr, "_reviews", $$2);
  $.put(pr, "_commits", $$1);
  $.put(pr, "_protected", $.get(gh(repo, "api", `${API}/branches/${$.str(urllib.parse.quote(base, { safe: "" }))}`), "protected"));
  return pr;
}

/** ({login: what they wrote}, [names with no GitHub account]) of everyone behind the change. */
export function writers(pr) {
  let sha, m;
  const [out, unknown] = [$.dict([[$.lower($.or($.get($.or($.get(pr, "user"), () => $.dict()), "login"), () => "")), "opened the pull request"]]), []];
  for (const c of $.iter($.at(pr, "_commits"))) {
    sha = $.slice($.at(c, "sha"), null, 9);
    if ($.T($.get($.or($.get(c, "author"), () => $.dict()), "login"))) {
      $.setdefault(out, $.lower($.at($.at(c, "author"), "login")), `wrote commit ${$.str(sha)}`);
    } else {
      $.append(unknown, $.tuple([sha, $.at($.at($.at(c, "commit"), "author"), "name")]));
    }
    for (const [name, email] of $.iter($.findall(CO_AUTHOR, $.at($.at(c, "commit"), "message")))) {
      m = $.match(NOREPLY, email);
      if ($.T(m)) {
        $.setdefault(out, $.lower(m.group(1)), `co-wrote commit ${$.str(sha)}`);
      } else {
        $.append(unknown, $.tuple([sha, name]));
      }
    }
  }
  return $.tuple([out, unknown.filter(([s, n]) => !$.T(D.is_ai(n))).map(([s, n]) => $.tuple([s, n]))]);
}

/** Files outside the specs folder that differ between two commits; None when a commit is not in this checkout. */
export function code_since(repo, old, new_, specs) {
  if ($.eq(old, new_)) {
    return [];
  }
  const p = subprocess.run(["git", "-C", repo, "diff", "--name-only", "--no-renames", old, new_, "--"], { capture_output: true, text: true });
  return ($.eq(p.returncode, 0) ? $.splitlines(p.stdout).filter((f) => $.T(f) && !$.startswith(f, ($.strip(specs, "/") + "/"))) : null);
}

/** (approvers, fails, warns) */
export function judge(pr, repo, base, specs) {
  let who, at, later;
  const [fails, warns, good, why_not] = [[], [], [], []];
  const head = $.at($.at(pr, "head"), "sha");
  if ($.at(pr, "state") === "closed" && !$.T($.get(pr, "merged"))) {
    $.append(fails, "the pull request is closed without a merge");
  }
  if ($.T($.get(pr, "draft"))) {
    $.append(fails, "the pull request is still a draft");
  }
  if (!$.eq($.at($.at(pr, "base"), "ref"), base)) {
    $.append(fails, `it merges into ${$.str($.at($.at(pr, "base"), "ref"))}, not ${$.str(base)}`);
  }
  const moved = code_since(repo, $.strip(D.git(repo, "rev-parse", "HEAD")), head, specs);
  if (moved == null) {
    $.append(fails, `the pull request's last commit ${$.str($.slice(head, null, 9))} is not in this checkout: fetch it`);
  } else if ($.T(moved)) {
    $.append(fails, `this checkout is not what the pull request holds (${$.join(", ", $.slice(moved, null, 3))}): push or pull, then check again`);
  }
  if ($.gt($.get(pr, "commits", 0), $.len($.at(pr, "_commits")))) {
    $.append(fails, `GitHub lists only ${$.str($.len($.at(pr, "_commits")))} of its ${$.str($.at(pr, "commits"))} commits, so its authors cannot all be known: slice it thinner`);
  }
  const [wrote, unknown] = $.unpack(writers(pr), 2);
  for (const [sha, name] of $.iter(unknown)) {
    $.append(warns, `commit ${$.str(sha)}: ${$.str(name)} is not tied to a GitHub account, so check that this is not the reviewer`);
  }
  for (const r of $.iter($.at(pr, "_reviews"))) {
    [who, at] = [$.at(r, "who"), $.at(r, "at")];
    if ($.at(r, "state") === "DISMISSED") {
      $.append(why_not, `${$.str(who)}'s review was dismissed`);
    } else if ($.at(r, "type") !== "User") {
      $.append(why_not, `${$.str(who)} is not a person`);
    } else if (!$.in_($.get(r, "access"), $.tuple(["admin", "write"]))) {
      $.append(why_not, `${$.str(who)} has no write access`);
    } else if ($.at(r, "state") === "CHANGES_REQUESTED") {
      $.append(fails, `${$.str(who)} asked for changes: answer them, and ${$.str(who)} reviews again`);
    } else if ($.in_($.lower(who), wrote)) {
      $.append(why_not, `${$.str(who)} ${$.str($.at(wrote, $.lower(who)))} (R6)`);
    } else {
      later = ($.T(at) ? code_since(repo, at, head, specs) : null);
      if (later == null) {
        $.append(why_not, `${$.str(who)} approved ${$.str($.or($.slice(at, null, 9), () => "an unknown commit"))}, which is not in this checkout, so what changed since cannot be told`);
      } else if ($.T(later)) {
        $.append(why_not, `${$.str(who)} approved ${$.str($.slice(at, null, 9))}, and code changed since (${$.join(", ", $.slice(later, null, 3))}${($.len(later) > 3 ? " ..." : "")})`);
      } else {
        $.append(good, `${$.str(who)} at ${$.str($.slice(at, null, 9))}`);
      }
    }
  }
  if (!(good.length > 0)) {
    $.append(fails, (("no approval counts" + (why_not.length > 0 ? (": " + $.join("; ", why_not)) : " yet: nobody has approved it")) + ". Someone who did not write the change reviews it on GitHub"));
  }
  if (!$.T($.at(pr, "_protected"))) {
    $.append(warns, `GitHub does not report ${$.str(base)} as protected: require a review there, so the merge button waits for one too`);
  }
  return $.tuple([good, fails, $.list($.fromkeys(warns))]);
}

export function main() {
  let pr, e;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--pr", { type: $.int, default: null, help: "its number (default: the pull request of the current branch)" });
  ap.add_argument("--base", { default: null });
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = os.path.abspath($.or(a.repo, () => $.get(cfg, "_repo_root", ".")));
  let base = $.or(a.base, () => $.get($.get(cfg, "project", $.dict()), "default_branch", "main"));
  base = ($.startswith(base, "origin/") ? $.slice(base, $.len("origin/")) : base);
  try {
    pr = fetch(repo, a.pr, base);
  } catch ($$e) {
    if ($.is_error($$e, Unreadable)) {
      e = $$e;
      $.print(`FAIL: the review cannot be read from GitHub: ${$.str(e)}`);
      $.print("Result: FAIL");
      sys.exit(1);
    } else {
      throw $$e;
    }
  }
  const [good, fails, warns] = $.unpack(judge(pr, repo, base, $.at($.at(cfg, "specs"), "root")), 3);
  $.print(`PR #${$.str($.at(pr, "number"))} ${$.str($.at(pr, "html_url"))}: ${$.str(($.T($.get(pr, "merged")) ? "merged" : $.at(pr, "state")))}, last commit ${$.str($.slice($.at($.at(pr, "head"), "sha"), null, 9))}`);
  for (const x of $.iter(fails)) {
    $.print("FAIL:", x);
  }
  for (const x of $.iter(warns)) {
    $.print("WARN:", x);
  }
  $.print(($.T(fails) ? "Result: FAIL" : `Result: PASS, approved by ${$.join(", ", good)}`));
  sys.exit(($.T(fails) ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
