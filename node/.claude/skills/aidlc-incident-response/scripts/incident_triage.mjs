#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-incident-response/scripts/incident_triage.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as C from "../../aidlc-workflow-status/scripts/aidlc_curate.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
import * as log_scan from "../../aidlc-log-analysis/scripts/log_scan.mjs";
const { argparse, datetime, glob, os, re, subprocess } = $.std;
const __file__ = $.file(import.meta.url);
const __doc__ = `Triage an incident: correlate the log anomalies around a time with what recently changed, and draft a summary.

Usage: incident_triage.mjs --log ~/app.log --at "2026-12-17T10:00" [--window 2h] [--days 14]
                          [--title "500s on the orders list"] [--write]

It compares the window before --at with the window after (log_scan.mjs's rules), lists the commits that reached
the default branch in the last --days days (ticket, tier of the files, agent or person, model), maps each
failing route to the source files that mention its path (git grep), and ranks the commits that touched those modules
first. It also lists the rollout flags that are on and the mitigations the Release Plans name.
The output is a DRAFT for a person to check against the evidence: it never mitigates, restarts or reverts.
--write saves it to <curate dir>/triage/<date>-<slug>.md. Paths, names and messages from the logs are never
copied: route templates, codes and file:line frames only. Read-only otherwise.
`;

export const HERE = os.path.dirname(os.path.abspath(__file__));
// shared readers
/** Source files that mention the route's literal prefix (the part before the first `:id`), via git grep.
 * Best effort: tests, docs and generated files are left out. */
export function handler_modules(repo, tpl) {
  const lit = ($.rstrip($.at($.split(tpl, ":id"), 0), "/") || tpl);
  if ($.len(lit) < 2) {
    return [];
  }
  const r = subprocess.run([
    "git", "-C", repo, "grep", "--untracked", "-l", "-F", "-e", lit, "--", ".",
    ":(exclude)*test*", ":(exclude)*.md", ":(exclude)aidlc/*", ":(exclude).claude/*",
    ":(exclude)docs/*", ":(exclude)*lock*",
  ], { capture_output: true, text: true });
  return $.slice($.splitlines(r.stdout).filter((x) => $.T(x)), null, 5);
}

export function main() {
  let after, k, parts, sha, date, subj, msg, files, model, human, task, hit, r, c, slug, out;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--log", { nargs: "+", required: true });  // JSON-lines log file(s)
  ap.add_argument("--at", { default: "now" });
  ap.add_argument("--window", { default: "2h" });
  ap.add_argument("--days", { type: $.int, default: 14 });
  ap.add_argument("--title", { default: "incident" });
  ap.add_argument("--write", { action: "store_true" });
  ap.add_argument("--repo", { default: null });
  for (const name of $.iter($.tuple(["ts", "level", "msg", "path", "method", "status", "code", "ms", "error"]))) {
    ap.add_argument(`--${$.str(name)}-field`, { default: name });
  }
  ap.add_argument("--request-msg", { default: "request" });
  ap.add_argument("--high-pattern", { default: "(?i)unhandled|panic|fatal" });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = $.or(a.repo, () => $.get(cfg, "_repo_root", "."));
  const [at, span] = [C.parse_when(a.at), C.parse_span(a.window)];
  let f = $.dict($.arr($.tuple(["ts", "level", "msg", "path", "method", "status", "code", "ms", "error"])).map((k) => [k, $.getattr(a, `${$.str(k)}_field`)]));
  const hi = re.compile(a.high_pattern);
  let [before, _] = $.unpack(log_scan.read_events(a.log, f, C.iso($.minus(at, span)), C.iso(at)), 2);
  [after, _] = $.unpack(log_scan.read_events(a.log, f, C.iso(at), C.iso($.plus(at, span))), 2);
  if (!$.T(before) && !$.T(after)) {
    $.print("skipped: no log events around the incident time (check --at, --window and the --*-field names)");
  }
  const [sb, sa] = [log_scan.summarize(before, a.request_msg, hi), log_scan.summarize(after, a.request_msg, hi)];
  const found = log_scan.anomalies(sa, ($.T(before) ? sb : null));
  let failing = $.arr($.items($.at(sa, "routes"))).filter(([k, r]) => $.T($.at(r, "errors5xx")) || ($.T($.at(r, "p95")) && $.T($.get($.get($.at(sb, "routes"), k, $.dict()), "p95")) && $.gt($.at(r, "p95"), $.times(1.5, $.at($.at($.at(sb, "routes"), k), "p95"))))).map(([k, r]) => k);
  failing = failing.map((k) => $.at($.split(k, " ", 1), -1));
  failing = $.arr($.fromkeys(failing)).filter((k) => $.startswith(k, "/"));
  const modules = [];
  for (k of $.iter(failing)) {
    for (f of $.iter(handler_modules(repo, $.at($.split(k, " ", 1), -1)))) {
      if (!$.in_(f, modules)) {
        $.append(modules, f);
      }
    }
  }
  const frames = $.arr($.at(sa, "high_events")).map((k) => $.at($.split($.at($.split(k, " at "), -1), ":"), 0));
  const br = $.get($.get(cfg, "project", $.dict()), "default_branch", "main");
  const since = $.minus(at, datetime.timedelta({ days: a.days })).strftime("%Y-%m-%d");
  const raw = D.git(repo, "log", br, `--since=${$.str(since)}`, `--until=${$.str(C.iso(at))}`, "--format=%x1eSTART%H%x1f%aI%x1f%s%x1f%b%x1f", "--name-only");
  const rows = D.tier_rows(repo);
  const commits = [];
  for (const rec of $.iter($.slice($.split(raw, "\u001eSTART"), 1))) {
    parts = $.split(rec, "\u001f");
    if ($.len(parts) < 5) {
      continue;
    }
    [sha, date, subj, msg] = [$.strip($.at(parts, 0)), $.at(parts, 1), $.at(parts, 2), $.at(parts, 3)];
    files = $.splitlines($.at(parts, 4)).filter((f) => $.strip(f)).map((f) => $.strip(f));
    model = re.search(String.raw`(?im)^Co-Authored-By:\s*(Claude[^<\n]*)`, msg);
    human = re.search(String.raw`(?im)^Model:\s*none`, msg);
    task = re.findall(String.raw`(?im)^Tasks?:\s*(.+)$`, msg);
    hit = files.filter((x) => $.in_(x, modules) || $.in_(x, frames));
    $.append(commits, $.dict({
      sha: $.slice(sha, null, 9), date: $.slice(date, null, 16), subject: subj, task: (task.length > 0 ? $.strip($.at(task, 0)) : "-"),
      by: ($.T(model) ? $.strip(model.group(1)) : ($.T(human) ? "person" : "unknown")),
      tier: $.max($.or(files.filter((f) => $.T(D.is_code(f))).map((f) => D.tier_of(f, rows)), () => [1])), hits: hit,
    }));
  }
  $.sort(commits, { key: (c) => $.at(c, "date"), reverse: true });  // newest first, then those touching the failing path
  $.sort(commits, { key: (c) => ($.T($.at(c, "hits")) ? 0 : 1) });
  const flags = [];
  for (const p of $.iter(glob.glob(os.path.join(aidlc_config.specs_root(cfg), "*", "operations", "release", "flags.md")))) {
    for (r of $.iter(S.table_rows(S.read(p), "^`[^`]+`$"))) {
      if ($.in_($.lower($.get(r, "state", "")), $.tuple(["partial", "full"]))) {
        $.append(flags, `${$.str($.get(r, "flag"))} (${$.str($.get(r, "state"))}, ${os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(p))))})`);
      }
    }
  }
  let L = [
    `# Triage: ${$.str($.method(a, "title"))}`, "Status: draft (a person checks it against the evidence before acting)", "",
    `Incident time: ${$.str(C.iso(at))}Z · window ±${$.str(a.window)} · log events ${$.str($.len(before))} before, ${$.str($.len(after))} after`, "",
    "## What the logs show", "",
  ];
  L = $.iadd(L, $.or($.arr(found).map(([l, w]) => `- **${$.str(l)}**: ${$.str(w)}`), () => ["- No anomaly after the incident time compared with the window before it."]));
  L = $.iadd(L, ["", "## What it affects", ""]);
  L = $.iadd(L, $.or($.arr($.fromkeys(failing)).map((k) => `- \`${$.str(k)}\``), () => ["- No failing route found in the logs."]));
  if (modules.length > 0) {
    L = $.iadd(L, ["", ("Modules behind those routes: " + $.join(", ", modules.map((m) => `\`${$.str(m)}\``)))]);
  }
  L = $.iadd(L, [
    "", `## What changed (commits on ${$.str(br)} in the last ${$.str(a.days)} days, those touching the failing path first, newest first)`, "",
    "| Commit | Date | Subject | Ticket | Written by | Tier | Touches the failing path |", "|---|---|---|---|---|---|---|",
  ]);
  for (c of $.iter($.slice(commits, null, 15))) {
    $.append(L, `| \`${$.str($.at(c, "sha"))}\` | ${$.str($.at(c, "date"))} | ${$.str($.slice($.at(c, "subject"), null, 60))} | ${$.str($.at(c, "task"))} | ${$.str($.at(c, "by"))} | ${$.str($.at(c, "tier"))} | ${($.join(", ", $.at(c, "hits")) || "-")} |`);
  }
  if (!(commits.length > 0)) {
    $.append(L, "| - | - | no commits in the window | - | - | - | - |");
  }
  L = $.iadd(L, $.plus(["", "## Flags that are on", ""], $.or(flags.map((f) => `- ${$.str(f)}`), () => ["- None recorded."])));
  L = $.iadd(L, [
    "", "## Mitigation options (the person decides and runs them)", "",
    "1. Turn the rollout flag off and restart, when the change sits behind one.",
    `2. Revert the suspect commit on ${$.str(br)} (\`git revert <sha>\`) and restart; or roll back to the previous image tag.`,
    "3. Switch the failing path to a degraded or read-only mode, when the product has one and the failure is on a write path.",
    "", "Restore service first; the root cause comes after (`/aidlc-rca`).",
  ]);
  const text = ($.join("\n", L) + "\n");
  $.print(text);
  if ($.T(a.write)) {
    slug = $.or($.slice($.strip(re.sub("[^a-z0-9]+", "-", $.lower($.method(a, "title"))), "-"), null, 40), () => "incident");
    out = C.curate_dir(cfg, "triage", `${$.str(at.strftime("%Y-%m-%d"))}-${$.str(slug)}.md`);
    os.makedirs(os.path.dirname(out), { exist_ok: true });
    const $$1 = $.open(out, "w", { encoding: "utf-8" });
    f = $.enter($$1);
    try {
      f.write(text);
    } finally {
      $.exit($$1);
    }
    $.print(`Saved ${os.path.relpath(out)}`);
  }
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
