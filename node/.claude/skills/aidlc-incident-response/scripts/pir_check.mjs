#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-incident-response/scripts/pir_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as C from "../../aidlc-workflow-status/scripts/aidlc_curate.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, datetime, os, re, sys } = $.std;
const __doc__ = `Check post-incident reviews: the AI checklist when an agent was involved, a person-accepted root cause, and
actions that close the learn loop.

Usage: pir_check.mjs [--pm aidlc/specs/NNN-slug/operations/postmortems/PM-0001-x.md] [--repo .]
       (default: every PM-*.md of every feature)

AI involvement is assumed when the review names a commit (7-40 hex chars in backticks) whose message says
\`Co-Authored-By: Claude\`, or when its \`## AI involvement\` section names an agent.
FAIL: no \`## Root cause\` or \`## Action items\` section; a status past draft without \`Root cause accepted by:
      <name> on <date>\` from a person (R4); AI involved and \`## AI involvement\` missing or a field (Agent, Model,
      Task source, Review, What review missed, What a human verified) empty or a placeholder; AI involved and no
      action of type rule, skill, instruction or eval; an action without owner or due date, or with an unknown
      type; a \`rule\` action naming an LR-n that is not in the learned-rules library (status done); an \`eval\`
      action naming a fixture path that does not exist (status done).
WARN: a \`rule\` action with no LR-n yet (draft); a review still draft more than 14 days after the incident.
Exit 1 on any FAIL.
`;

// shared readers
export const TYPES = $.tuple(["prevent", "detect", "mitigate", "process", "rule", "skill", "instruction", "eval", "doc", "backlog"]);
export const FIELDS = $.tuple(["Agent", "Model", "Task source", "Review", "What review missed", "What a human verified"]);
export const LEARN = $.tuple(["rule", "skill", "instruction", "eval"]);
export function check(path, repo, rules, fails, warns) {
  let age, body, m, r, aid, typ, text, lrs;
  const name = $.slice(os.path.basename(path), null, 7);
  const t = S.read(path);
  const status = $.lower($.at($.or(re.search(String.raw`(?m)^Status:\s*(\S+)`, t), () => [null, "draft"]), 1));
  const date = re.search(String.raw`(?m)^Incident date:\s*(\d{4}-\d{2}-\d{2})`, t);
  for (const sec of $.iter($.tuple(["Root cause and contributing factors", "Action items"]))) {
    if (D.h2(t, sec) == null) {
      $.append(fails, `${$.str(name)}: no \`## ${$.str(sec)}\` section`);
    }
  }
  const acc = re.search(String.raw`(?m)^Root cause accepted by:\s*([^<\n]+?)\s+on\s+(\d{4}-\d{2}-\d{2})`, t);
  if (status !== "draft" && (!$.T(acc) || $.T(D.is_ai(acc.group(1))))) {
    $.append(fails, `${$.str(name)}: status ${status}, but no \`Root cause accepted by: <name> on <date>\` from a person (R4)`);
  }
  if (status === "draft" && $.T(date)) {
    age = $.minus(datetime.date.today(), datetime.date.fromisoformat(date.group(1))).days;
    if ($.gt(age, 14)) {
      $.append(warns, `${$.str(name)}: still draft ${$.str(age)} days after the incident`);
    }
  }
  // AI involvement
  const ai_sec = D.h2(t, "AI involvement");
  const ai_body = $.strip(re.sub("(?s)<!--.*?-->", "", $.or(ai_sec, () => "")));
  const agent_commits = [];
  if ($.T(D.is_git(repo))) {
    for (const sha of $.iter($.fromkeys(re.findall("`([0-9a-f]{7,40})`", t)))) {
      body = D.git(repo, "show", "-s", "--format=%B", sha);
      if ($.T(re.search(String.raw`(?im)^Co-Authored-By:\s*Claude`, body))) {
        $.append(agent_commits, sha);
      }
    }
  }
  const ag = re.search(String.raw`(?im)^\s*-\s*Agent:\s*(.*)$`, ai_body);
  const named_agent = $.bool($.and(ag, () => ($.strip(ag.group(1)) && !$.startswith($.strip(ag.group(1)), "<"))));
  const involved = ($.bool(agent_commits) || named_agent);
  if (agent_commits.length > 0 && (ai_sec == null || $.T(re.fullmatch(String.raw`(?i)none\.?`, ai_body)))) {
    $.append(fails, `${$.str(name)}: agent-written commit(s) ${$.join(", ", agent_commits)} named, but \`## AI involvement\` is missing or says None`);
  } else if (involved) {
    for (const fld of $.iter(FIELDS)) {
      m = re.search(`(?im)^\\s*-\\s*${re.escape(fld)}:\\s*(.*)$`, ai_body);
      if (!$.T(m) || !$.strip(m.group(1)) || $.startswith($.strip(m.group(1)), "<")) {
        $.append(fails, `${$.str(name)}: AI involvement: \`${$.str(fld)}\` is empty`);
      }
    }
  }
  // actions
  const acts = S.table_rows($.or(D.h2(t, "Action items"), () => ""), String.raw`^A-\d+$`);
  const known = $.set($.arr(rules).map((r) => $.at(r, "id")));
  for (r of $.iter(acts)) {
    [aid, typ] = [$.get(r, "id", ""), $.lower($.strip($.get(r, "type", "")))];
    if (!$.in_(typ, TYPES)) {
      $.append(fails, `${$.str(name)} ${$.str(aid)}: type '${typ}' is not one of ${$.join(", ", TYPES)}`);
    }
    if ($.in_($.strip($.get(r, "owner", "")), $.tuple(["", "-"])) || $.startswith($.get(r, "owner", ""), "<")) {
      $.append(fails, `${$.str(name)} ${$.str(aid)}: no owner`);
    }
    if ($.in_($.strip($.get(r, "due", "")), $.tuple(["", "-"])) || $.startswith($.get(r, "due", ""), "<")) {
      $.append(fails, `${$.str(name)} ${$.str(aid)}: no due date`);
    }
    text = $.join(" ", $.values(r));
    if (typ === "rule") {
      lrs = re.findall(String.raw`LR-\d+`, text);
      if (!(lrs.length > 0)) {
        $.append((status === "done" ? fails : warns), `${$.str(name)} ${$.str(aid)}: a rule action names no LR-n yet`);
      }
      for (const lr of $.iter(lrs)) {
        if (!$.in_(lr, known) && status === "done") {
          $.append(fails, `${$.str(name)} ${$.str(aid)}: ${$.str(lr)} is not in the learned-rules library`);
        }
      }
    }
    if (typ === "eval") {
      for (const p of $.iter(re.findall("`([\\w./-]+)`", text))) {
        if ($.in_("/", p) && !os.path.exists(os.path.join(repo, p)) && status === "done") {
          $.append(fails, `${$.str(name)} ${$.str(aid)}: eval fixture ${$.str(p)} does not exist`);
        }
      }
    }
  }
  if (involved && !($.arr(acts).some((r) => $.in_($.lower($.strip($.get(r, "type", ""))), LEARN)))) {
    $.append(fails, `${$.str(name)}: AI was involved, but no action adds a rule, skill, instruction change or eval`);
  }
  return involved;
}

export function main() {
  let p;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--pm", { nargs: "*", default: null });
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = $.or(a.repo, () => $.get(cfg, "_repo_root", "."));
  const paths = ($.T(a.pm) ? a.pm : $.arr(C.postmortems(cfg)).map(([_, p]) => p));
  const rules = C.learned_rules(repo);
  let [fails, warns, ai] = [[], [], 0];
  for (p of $.iter(paths)) {
    if (!os.path.isfile(p)) {
      $.append(fails, `${$.str(p)} not found`);
      continue;
    }
    ai = $.iadd(ai, check(p, repo, rules, fails, warns));
  }
  $.print(`${$.str($.len(paths))} post-incident review(s), ${$.str(ai)} with AI involvement`);
  for (const x of $.iter(fails)) {
    $.print("FAIL:", x);
  }
  for (const x of $.iter(warns)) {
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
