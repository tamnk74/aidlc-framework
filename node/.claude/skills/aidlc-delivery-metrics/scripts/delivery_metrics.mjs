#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-delivery-metrics/scripts/delivery_metrics.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as C from "../../aidlc-workflow-status/scripts/aidlc_curate.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as L from "../../aidlc-workflow-status/scripts/aidlc_launch.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, datetime, glob, json, os, re, statistics, sys } = $.std;
const __doc__ = `Measure delivery from git and the AI-DLC records: deployment frequency, change failure rate, mutation score, cycle time.

Usage: delivery_metrics.mjs [--weeks 12] [--branch main] [--fail-window 14] [--format md|json]

Default reading: a deploy is a commit that reaches the default branch with a code change (subject
feat/fix/perf/refactor, Conventional Commits) plus each v* tag. A project that deploys differently says
so in its deployment plan and reads the numbers with that in mind.
- Deployment frequency: deploys per week in the window, and the weekly series (flat frequency with rising
  output means a queue).
- Change failure rate: deploys followed within --fail-window days by a revert of them or by a fix that
  names a defect (\`Fixes: DEF-nnnn\`) = strict; plus a \`fix:\` within the window that changes the same code
  files = loose. Both are shown, labelled; the loose one over-counts (a fix may serve another feature).
- Mutation score: the latest recorded score per critical module, from construction/evidence/*-mutation.json
  and operations/release/mutation.json in every feature.
- Cycle time, ticket to production: from the first commit that adds construction/tickets/T-nnn.md to the
  first commit on the default branch whose \`Task:\` trailer names it. Median and 90th percentile, in days.
Curate adds:
- Bug escape rate: defects found after release (\`Escaped: yes\`, or found on the default branch or in production) per 10 deploys, and
  their share of all defects in the window (defects carry a date).
- Defect fix time: from a defect's date to the first commit on the default branch with \`Fixes: DEF-nnnn\`.
  The slow tail of cycle time; compare its median with the ticket median.
- Agent share: the share of deploys and of failed (loose) deploys whose commit says \`Co-Authored-By: Claude\`.
  A failed share well above the overall share points at what review misses in agent-written code.
Read-only. Never fails on missing data: it says what it could not measure.
`;

// shared readers
export const DEPLOY = re.compile(String.raw`^(feat|fix|perf|refactor)(\(.+\))?!?:`);
export function day(s) {
  return datetime.date.fromisoformat($.slice(s, null, 10));
}

export function pct(values, p) {
  const v = $.sorted(values);
  return (v.length > 0 ? $.at(v, $.min(($.len(v) - 1), $.int($.round($.times($.over(p, 100), ($.len(v) - 1)))))) : null);
}

export function main() {
  let i, r, f, c, wk, later, x, ev, added, $$1;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--weeks", { type: $.int, default: 12 });
  ap.add_argument("--branch", { default: null });
  ap.add_argument("--fail-window", { type: $.int, default: 14 });
  ap.add_argument("--format", { default: "md", choices: ["md", "json"] });
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = $.or(a.repo, () => $.get(cfg, "_repo_root", "."));
  const br = $.or(a.branch, () => $.get($.get(cfg, "project", $.dict()), "default_branch", "main"));
  if (!$.T(D.is_git(repo))) {
    sys.exit(`${$.str(repo)} is not a git repository`);
  }
  if (!$.T(D.base_ref(repo, br))) {
    sys.exit(`cannot measure '${$.str(br)}': no branch named ${$.str(br)} or origin/${$.str(br)} here. Fetch it, or pass --branch`);
  }
  const since = $.minus(datetime.date.today(), datetime.timedelta({ weeks: a.weeks }));
  const raw = D.git(repo, "log", "--first-parent", "--format=%H%x1f%aI%x1f%s%x1f%b%x1e", D.base_ref(repo, br));
  const commits = [];
  for (const rec of $.iter($.split(raw, "\u001e"))) {
    f = $.split($.strip(rec, "\n"), "\u001f");
    if ($.len(f) === 4) {
      $.append(commits, $.dict({ sha: $.at(f, 0), date: day($.at(f, 1)), subject: $.at(f, 2), body: $.at(f, 3) }));
    }
  }
  $.reverse(commits);
  const deploys = commits.filter((c) => $.T($.match(DEPLOY, $.at(c, "subject"))) && $.ge($.at(c, "date"), since));
  const tags = $.splitlines(D.git(repo, "tag", "--list", "v*", "--format=%(refname:short)%09%(creatordate:short)")).filter((t) => $.T(t));
  const tags_in = tags.filter((t) => $.ge($.at($.split(t, "\t"), -1), since.isoformat()));
  const weeks = $.dict();
  for (c of $.iter(deploys)) {
    wk = $.minus($.at(c, "date"), datetime.timedelta({ days: $.at(c, "date").weekday() }));
    $.put(weeks, wk.isoformat(), $.plus($.get(weeks, wk.isoformat(), 0), 1));
  }
  // change failure
  let [strict, loose] = [$.set(), $.set()];
  const touched = $.dict();
  function files(sha) {
    if (!$.in_(sha, touched)) {
      $.put(touched, sha, $.set($.split(D.git(repo, "show", "--name-only", "--format=", sha)).filter((f) => $.T(D.is_code(f)) && !$.endswith(f, ".md") && !$.T(D.is_test(f)))));
    }
    return $.at(touched, sha);
  }
  for ([i, c] of $.iter($.enumerate(deploys))) {
    later = commits.filter((x) => ($.le($.at(c, "date"), ($$1 = $.at(x, "date"))) && $.le($$1, $.plus($.at(c, "date"), datetime.timedelta({ days: a.fail_window })))) && !$.eq($.at(x, "sha"), $.at(c, "sha")) && $.gt($.index(commits, x), $.index(commits, c)));
    for (x of $.iter(later)) {
      if ($.startswith($.lower($.at(x, "subject")), "revert") && ($.in_($.slice($.at(c, "sha"), null, 7), $.at(x, "body")) || $.in_($.at(c, "subject"), $.at(x, "subject")))) {
        $.add(strict, $.at(c, "sha"));
      }
      if ($.startswith($.at(x, "subject"), "fix") && $.startswith($.at(c, "subject"), "feat") && $.T($.bitand(files($.at(c, "sha")), files($.at(x, "sha"))))) {
        $.add(loose, $.at(c, "sha"));
        if ($.T(re.search(String.raw`(?im)^Fixes:\s*DEF-\d+`, $.at(x, "body")))) {
          $.add(strict, $.at(c, "sha"));
        }
      }
    }
  }
  loose = $.ior(loose, strict);
  // mutation
  const root = aidlc_config.specs_root(cfg);
  const scores = $.dict();
  for (const path of $.iter($.plus(glob.glob(os.path.join(root, "*", "construction", "evidence", "*-mutation.json")), glob.glob(os.path.join(root, "*", "operations", "release", "mutation.json"))))) {
    ev = $.or(L.read_json(path), () => $.dict());
    for ([f, r] of $.iter($.items($.get(ev, "files", $.dict())))) {
      if (!$.in_(f, scores) || $.gt($.get(ev, "at", ""), $.at($.at(scores, f), 1))) {
        $.put(scores, f, $.tuple([$.get(r, "score"), $.get(ev, "at", ""), $.len($.get(r, "survived", []))]));
      }
    }
  }
  // cycle time
  const on_main = $.dict();
  for (c of $.iter(commits)) {
    for (const line of $.iter(re.findall(String.raw`(?im)^Tasks?:\s*(.+)$`, $.at(c, "body")))) {
      for (const m of $.iter(re.finditer(String.raw`(\d{3})/(T-\d+)`, line))) {
        $.setdefault(on_main, `${$.str(m.group(1))}/${$.str(m.group(2))}`, $.at(c, "date"));
      }
    }
  }
  const cycle = [];
  const pages = glob.glob(os.path.join(root, "*", "change.md")).map((p) => $.tuple([p, `${$.str($.slice(os.path.basename(os.path.dirname(p)), null, 3))}/${$.str(D.FAST_TASK)}`]));
  const tickets = glob.glob(os.path.join(root, "*", "construction", "tickets", "T-*.md")).map((p) => $.tuple([p, `${$.str($.slice(os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(p)))), null, 3))}/${$.str($.slice(os.path.basename(p), null, -3))}`]));
  for (const [path, key] of $.iter($.plus(tickets, pages))) {
    // a fast-lane page is a ticket too
    added = $.split(D.git(repo, "log", "--diff-filter=A", "--format=%aI", "--", os.path.relpath(path, repo)));
    if (added.length > 0 && $.in_(key, on_main)) {
      $.append(cycle, $.minus($.at(on_main, key), day($.at(added, -1))).days);
    }
  }
  // curate: escapes, defect fix time, agent share
  const defects = $.arr(C.all_defects(cfg)).filter((d) => $.T($.at(d, "date")) && $.ge(day($.at(d, "date")), since));
  const escaped = defects.filter((d) => $.T($.at(d, "escaped")));
  const fixed_on = $.dict();
  for (c of $.iter(commits)) {
    for (const m of $.iter(re.finditer(String.raw`(?im)^Fixes:\s*(DEF-\d+)`, $.at(c, "body")))) {
      $.setdefault(fixed_on, m.group(1), $.at(c, "date"));
    }
  }
  const fix_days = defects.filter((d) => $.in_($.at(d, "id"), fixed_on)).map((d) => $.minus($.at(fixed_on, $.at(d, "id")), day($.at(d, "date"))).days);
  const agent = (c) => $.bool(re.search(String.raw`(?im)^Co-Authored-By:\s*Claude`, $.at(c, "body")));
  const failed = deploys.filter((c) => $.in_($.at(c, "sha"), loose));
  const out = $.dict({
    window: $.dict({ weeks: a.weeks, since: since.isoformat(), branch: br }),
    deployment_frequency: $.dict({ deploys: $.len(deploys), per_week: $.round($.over($.len(deploys), a.weeks), 2), tags: $.len(tags_in), by_week: weeks }),
    change_failure_rate: $.dict({
      strict: (deploys.length > 0 ? $.round($.over((100 * $.len(strict)), $.len(deploys)), 1) : null),
      loose: (deploys.length > 0 ? $.round($.over((100 * $.len(loose)), $.len(deploys)), 1) : null),
      window_days: a.fail_window,
    }),
    mutation: $.dict($.sorted($.items(scores)).map(([f, [s, at, n]]) => [f, $.dict({ score: s, at: at, survivors: n })])),
    cycle_time_days: $.dict({ tickets: $.len(cycle), median: (cycle.length > 0 ? statistics.median(cycle) : null), p90: pct(cycle, 90) }),
    bug_escape: $.dict({
      defects: $.len(defects), escaped: $.len(escaped),
      per_10_deploys: (deploys.length > 0 ? $.round($.over((10 * $.len(escaped)), $.len(deploys)), 2) : null),
      share: (defects.length > 0 ? $.round($.over((100 * $.len(escaped)), $.len(defects)), 1) : null),
    }),
    defect_fix_days: $.dict({ fixed: $.len(fix_days), median: (fix_days.length > 0 ? statistics.median(fix_days) : null), p90: pct(fix_days, 90) }),
    agent_share: $.dict({
      deploys: (deploys.length > 0 ? $.round($.over($.times(100, $.sum($.map(agent, deploys))), $.len(deploys)), 1) : null),
      failed: (failed.length > 0 ? $.round($.over($.times(100, $.sum($.map(agent, failed))), $.len(failed)), 1) : null),
    }),
  });
  if ($.method(a, "format") === "json") {
    $.print(json.dumps(out, { indent: 2 }));
    return;
  }
  const [df, cf, ct] = [$.at(out, "deployment_frequency"), $.at(out, "change_failure_rate"), $.at(out, "cycle_time_days")];
  $.print(`# Delivery metrics: last ${$.str(a.weeks)} weeks on ${$.str(br)} (since ${$.str(since)})\n`);
  $.print("| Metric | Value | How it is counted |\n|---|---|---|");
  $.print(`| Deployment frequency | ${$.str($.at(df, "per_week"))} per week (${$.str($.at(df, "deploys"))} deploys, ${$.str($.at(df, "tags"))} v* tags) | feat/fix/perf/refactor commits reaching ${$.str(br)} |`);
  const none = "no deploy in the window";
  $.print(`| Change failure rate | ${($.at(cf, "strict") == null ? none : ((($.str($.at(cf, "strict")) + "% strict, ") + $.str($.at(cf, "loose"))) + "% loose"))} | strict: reverted, or a \`Fixes: DEF\` within ${$.str(a.fail_window)} days; loose: a fix touching the same code files |`);
  const ms = $.at(out, "mutation");
  const mtext = ($.join(", ", $.arr($.items(ms)).map(([f, v]) => `${os.path.basename(f)} ${$.str($.at(v, "score"))}%`)) || "not measured yet");
  $.print(`| Mutation score | ${mtext} | latest recorded per critical module |`);
  $.print(`| Cycle time, ticket to production | ${($.T($.at(ct, "tickets")) ? (((("median " + $.str($.at(ct, "median"))) + " d, p90 ") + $.str($.at(ct, "p90"))) + " d") : "not measured yet")} | ticket file added → first commit on ${$.str(br)} naming it (${$.str($.at(ct, "tickets"))} tickets) |`);
  const [be, fx, ag] = [$.at(out, "bug_escape"), $.at(out, "defect_fix_days"), $.at(out, "agent_share")];
  $.print(`| Bug escape rate | ${(!$.T($.at(be, "defects")) ? "no defects recorded" : ((($.T($.at(df, "deploys")) ? ($.str($.at(be, "per_10_deploys")) + " per 10 deploys, ") : (none + ", ")) + $.str($.at(be, "share"))) + "% of defects"))} | defects with \`Escaped: yes\` or found on ${$.str(br)} or in production (${$.str($.at(be, "escaped"))} of ${$.str($.at(be, "defects"))}) |`);
  $.print(`| Defect fix time | ${($.T($.at(fx, "fixed")) ? (((("median " + $.str($.at(fx, "median"))) + " d, p90 ") + $.str($.at(fx, "p90"))) + " d") : "not measured yet")} | defect date → first \`Fixes: DEF\` on ${$.str(br)} (${$.str($.at(fx, "fixed"))} fixed) |`);
  $.print(`| Agent share | ${($.at(ag, "deploys") == null ? none : (($.str($.at(ag, "deploys")) + "% of deploys") + ($.at(ag, "failed") == null ? "" : ((", " + $.str($.at(ag, "failed"))) + "% of failed deploys"))))} | commits with \`Co-Authored-By: Claude\` |`);
  if ($.T(weeks)) {
    $.print(("\nDeploys per week: " + $.join(", ", $.sorted($.items(weeks)).map(([k, v]) => `${$.str(k)} ${$.str(v)}`))));
  }
  const missing = $.arr($.tuple([$.tuple(["mutation", ms]), $.tuple(["cycle time", $.at(ct, "tickets")])])).filter(([n, v]) => !$.T(v)).map(([n, v]) => n);
  if (missing.length > 0) {
    $.print(`\nNot measured yet: ${$.join(", ", missing)} (no tickets or mutation evidence recorded on ${$.str(br)}).`);
  }
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
