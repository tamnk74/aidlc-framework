#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-audit/scripts/audit.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
import * as aidlc_develop from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as aidlc_metrics from "../../aidlc-workflow-status/scripts/aidlc_metrics.mjs";
const { argparse, collections, csv, datetime, glob, json, os, re, statistics, sys } = $.std;
const __file__ = $.file(import.meta.url);
const __doc__ = `Audit the AI-DLC framework itself: what each skill run cost, how it went, and what to improve.

Usage:
  audit.mjs collect [--transcripts DIR ...]      # read Claude Code transcripts into aidlc/audit/*.csv
  audit.mjs report [--root NNN] [--since DATE] [--out FILE] [--format md|json] [--check]
  audit.mjs review                               # start aidlc/audit/reviews/AR-<date>.md from the report
  audit.mjs review --check FILE                  # actions need an owner, done actions a place they landed

What it measures, and from where:
- Runs: one row per AI-DLC skill or /aidlc command run, read from Claude Code's session transcripts
  (projects/<project>/*.jsonl under $CLAUDE_CONFIG_DIR and ~/.claude). A run starts when a person types an AI-DLC command or the model
  calls an AI-DLC skill, and ends at the next one, at an idle gap (audit.idle_minutes) or at the end of the
  session. Subagents count towards the run that started them. A model that opens a skill's SKILL.md or runs its script
  without calling the skill has used it too: that is a run of kind "read", and it ends after READ_GAP tool calls in a
  row that touch nothing of AI-DLC, so the product work that follows is not counted with it. The status, doctor and gate
  scripts start no run. A status run ends the same way, and at once when it writes outside AI-DLC or starts an agent.
- Work on a spec folder outside every run ("Act as all roles and build it") is a run too, named "(no skill)":
  it is AI-DLC work, but no skill's instructions were loaded for it.
- A forked or resumed session starts with a copy of the old one. Each API message counts once, in one session.
- Cost: Claude Code's own cost per model for the session (its cost-state record), split over the messages
  by token weight. No price list lives here, so it stays right when prices change. Sessions without a
  cost-state record have tokens but no cost: they show as unpriced (with an estimate), never as $0.00, and while there
  are any the AI-DLC share of the work is measured in output tokens instead.
- Worktrees: sessions and spec folders of every git worktree of this repository count.
- Outcomes: the spec folders, through aidlc_metrics.mjs (stories, test cases, tasks, gates, change requests).

Privacy: prompts, answers and arguments are never stored; only names, counts, times and the feature number.
Standard library only.
`;

export const AIDLC = re.compile("^(aidlc[a-z-]*|design-hub-[a-z-]+)$");
// Slash commands are entry points; the phase is the one they route to.
export const COMMAND_PHASE = $.dict({
  "aidlc-new": "1 Analyze", "aidlc-analyze": "1 Analyze", "aidlc-ideate": "2 Ideate",
  "aidlc-develop": "3 Develop", "aidlc-fix": "3 Develop", "aidlc-launch": "4 Launch",
  "aidlc-curate": "5 Curate", "aidlc-audit": "Framework",
});
// Token weights relative to plain input, the shape of Anthropic's prices: they only split a cost that
// Claude Code already computed, so the absolute price never matters.
export const WEIGHT = $.dict({ input: $.float(1.0), cache_write_5m: 1.25, cache_write_1h: $.float(2.0), cache_read: 0.1, output: $.float(5.0) });
export const RUN_FIELDS = [
  "run", "session", "start", "end", "active_min", "kind", "name", "feature", "phase", "model",
  "api_calls", "input_tokens", "cache_write_tokens", "cache_read_tokens", "output_tokens",
  "cost_usd", "cost_est_usd", "subagents", "tool_calls", "tool_errors", "user_turns", "files_changed", "turns_left_out",
];
export const SESSION_FIELDS = [
  "session", "start", "end", "cost_usd", "aidlc_cost_usd", "framework_cost_usd", "output_tokens",
  "aidlc_output_tokens", "framework_output_tokens", "runs",
];
// Work on the framework itself is neither product work inside AI-DLC nor product work outside it (AR-5).
export const FRAMEWORK_PATHS = [".claude/", ".aidlc/", "aidlc/audit/", "aidlc/knowledge/", "aidlc/config.toml", "CLAUDE.md"];
// A turn whose tools touch none of these did other work, even inside a skill run (AR-1).
export const AIDLC_PATH = re.compile(String.raw`aidlc/|aidlc-docs/|\.claude/(?:skills|commands|agents)/(?:aidlc|design-hub)|\.aidlc/|design-hub/`);
// Running the tests is AI-DLC work too (test execution, release readiness, the bug-fix lane).
export const TEST_RUN = re.compile(String.raw`scripts/smoke|smoke[-\w]*\.sh|playwright|npm (?:run )?test|test:e2e|vitest|results_tool|release_gate|predeploy_check`);
// A prompt that names an AI-DLC ID is about AI-DLC work, whatever its tools touch.
export const AIDLC_ID = re.compile(String.raw`\b(?:DEF-\d{4}|TC-\d{3}|US-\d{3}|NFR-\d{3}|FR-\d{3}|T-\d{3}|UOW-\d+|CR-\d{3}|AR-\d+|G[1-5])\b`);
// Opening a skill's instructions, or running one of its scripts (not: editing them, or searching in them).
export const SKILL_DOC = re.compile(String.raw`\.claude/skills/((?:aidlc|design-hub)-[a-z-]+)/SKILL\.md$`);
export const SKILL_RUN = re.compile(String.raw`\b(?:python3?(?:\.\d+)?|node)\s+[\"']?[^\s\"';|&]*/((?:aidlc|design-hub)-[a-z-]+)/scripts/\w+\.(?:py|mjs)`);
export const SKILL_CAT = re.compile(String.raw`\b(?:cat|head|sed -n \S+)\s+[^;|&]*?/((?:aidlc|design-hub)-[a-z-]+)/SKILL\.md`);
export const READ_GAP = 12;
export const ACTIVE_GAP_MIN = 5;  // a pause longer than this is not counted as active time
// Read-only status runs never wait for an answer, so the next prompt starts something else.
export const ONE_TURN = $.set(["aidlc", "aidlc-workflow-status"]);
// These look across features: only an explicit number in their arguments ties a run to one.
export const CROSS_FEATURE = $.set(["aidlc-audit", "aidlc-retrospective"]);
export const NO_SKILL = "(no skill)";
export const SPEC_PATH = re.compile(String.raw`specs/(\d{3})-`);
export const HARNESS = $.tuple([
  "<task-notification>", "<ide_opened_file>", "<ide_selection>", "<local-command-", "<system-reminder>",
  "This session is being continued", "[Request interrupted",
]);
// ---------- collect ----------
/** Claude Code keeps a project's sessions under projects/<path with every symbol as '-'> in its config folder:
 * $CLAUDE_CONFIG_DIR when set, else ~/.claude. Both are read, for a person who works with more than one. */
export function transcript_dirs(root) {
  const name = re.sub("[^A-Za-z0-9]", "-", root);
  const homes = [$.or($.get(os.environ, "CLAUDE_CONFIG_DIR"), () => ""), os.path.join("~", ".claude")];
  return $.list($.fromkeys(homes.filter((h) => $.T(h)).map((h) => os.path.realpath(os.path.expanduser(os.path.join(h, "projects", name))))));
}

export function load(path) {
  let f;
  const out = [];
  const $$1 = $.open(path, { encoding: "utf-8", errors: "replace" });
  f = $.enter($$1);
  try {
    for (const line of $.iter(f)) {
      try {
        $.append(out, json.loads(line));
      } catch ($$e) {
        if ($.is_error($$e, $.ValueError)) {
          // nothing to do
        } else {
          throw $$e;
        }
      }
    }
  } finally {
    $.exit($$1);
  }
  return out;
}

export function when(rec) {
  try {
    return datetime.datetime.fromisoformat($.replace($.at(rec, "timestamp"), "Z", "+00:00"));
  } catch ($$e) {
    if ($.is_error($$e, $.KeyError, $.ValueError, $.AttributeError)) {
      return null;
    } else {
      throw $$e;
    }
  }
}

export function text_of(content) {
  if ($.isinstance(content, $.str)) {
    return content;
  }
  if ($.isinstance(content, $.list)) {
    return $.join("\n", $.arr(content).filter((b) => $.isinstance(b, $.dict) && $.get(b, "type") === "text").map((b) => $.get(b, "text", "")));
  }
  return "";
}

/** A user record a person typed (not a tool result, not a reminder the harness added). */
export function is_prompt(rec) {
  if ($.get(rec, "type") !== "user" || $.T($.get(rec, "isSidechain")) || $.T($.get(rec, "isMeta"))) {
    return false;
  }
  const c = $.get($.or($.get(rec, "message"), () => $.dict()), "content");
  if ($.isinstance(c, $.list) && $.arr(c).some((b) => $.isinstance(b, $.dict) && $.get(b, "type") === "tool_result")) {
    return false;
  }
  const t = $.strip(text_of(c));
  // Text the harness adds on the person's behalf is not a turn they took.
  return ($.bool(t) && !$.startswith(t, HARNESS));
}

export function weighted(u) {
  const cc = $.or($.get(u, "cache_creation"), () => $.dict());
  const w1h = $.get(cc, "ephemeral_1h_input_tokens", 0);
  const w5m = $.get(cc, "ephemeral_5m_input_tokens", $.minus($.get(u, "cache_creation_input_tokens", 0), w1h));
  return $.plus($.plus($.plus($.plus($.times($.get(u, "input_tokens", 0), $.at(WEIGHT, "input")), $.times(w5m, $.at(WEIGHT, "cache_write_5m"))), $.times(w1h, $.at(WEIGHT, "cache_write_1h"))), $.times($.get(u, "cache_read_input_tokens", 0), $.at(WEIGHT, "cache_read"))), $.times($.get(u, "output_tokens", 0), $.at(WEIGHT, "output")));
}

/** USD per weighted token, per model, from the session's last cost-state record. */
export function rates(records) {
  let w;
  const cs = $.arr(records).filter((r) => $.get(r, "type") === "cost-state");
  if (!(cs.length > 0)) {
    return $.dict();
  }
  const out = $.dict();
  for (const [model, m] of $.iter($.items($.or($.get($.at(cs, -1), "modelUsage"), () => $.dict())))) {
    w = weighted($.dict({
      input_tokens: $.get(m, "inputTokens", 0), output_tokens: $.get(m, "outputTokens", 0),
      cache_read_input_tokens: $.get(m, "cacheReadInputTokens", 0),
      cache_creation_input_tokens: $.get(m, "cacheCreationInputTokens", 0),
      cache_creation: $.dict({
        ephemeral_1h_input_tokens: $.get(m, "cacheCreationEphemeral1hInputTokens", 0),
        ephemeral_5m_input_tokens: $.get(m, "cacheCreationEphemeral5mInputTokens", 0),
      }),
    }));
    if ($.T(w)) {
      $.put(out, model, $.over($.get(m, "costUSD", 0), w));
    }
  }
  return out;
}

/** One entry per API message: a message split over several records carries the same id and usage. */
export function messages(records) {
  let m;
  const by = $.dict();
  for (const r of $.iter(records)) {
    m = ($.get(r, "type") === "assistant" ? $.get(r, "message") : null);
    if ($.T(m) && $.T($.get(m, "usage")) && $.T($.get(m, "id"))) {
      $.put(by, $.at(m, "id"), $.tuple([r, m]));
    }
  }
  return $.list($.values(by));
}

/** (kind, name, args) when this record starts an AI-DLC run. */
export function marker(rec) {
  let t, m, a, name;
  if ($.T($.get(rec, "isSidechain"))) {
    return null;
  }
  if ($.get(rec, "type") === "user") {
    t = text_of($.get($.or($.get(rec, "message"), () => $.dict()), "content"));
    m = re.search("<command-name>/?([^<]+)</command-name>", t);
    if ($.T(m) && $.T($.match(AIDLC, $.strip(m.group(1))))) {
      a = re.search("<command-args>(.*?)</command-args>", t, re.S);
      return $.tuple(["command", $.strip(m.group(1)), ($.T(a) ? a.group(1) : "")]);
    }
  }
  if ($.get(rec, "type") === "assistant") {
    for (const b of $.iter($.or($.get($.or($.get(rec, "message"), () => $.dict()), "content"), () => []))) {
      if ($.isinstance(b, $.dict) && $.get(b, "type") === "tool_use" && $.get(b, "name") === "Skill") {
        name = $.at($.split($.str($.get($.or($.get(b, "input"), () => $.dict()), "skill", "")), ":"), -1);
        if ($.T($.match(AIDLC, name))) {
          return $.tuple(["skill", name, $.str($.get($.or($.get(b, "input"), () => $.dict()), "args", ""))]);
        }
      }
    }
  }
  return null;
}

/** ("read", name, args) when this record opens an AI-DLC skill's instructions or runs its script without the Skill tool. */
export function quiet_marker(rec) {
  let inp, cmd, m, root;
  if ($.get(rec, "type") !== "assistant" || $.T($.get(rec, "isSidechain"))) {
    return null;
  }
  for (const b of $.iter($.or($.get($.or($.get(rec, "message"), () => $.dict()), "content"), () => []))) {
    if (!$.isinstance(b, $.dict) || $.get(b, "type") !== "tool_use") {
      continue;
    }
    inp = $.or($.get(b, "input"), () => $.dict());
    cmd = ($.get(b, "name") === "Bash" ? $.str($.get(inp, "command", "")) : "");
    m = ($.get(b, "name") === "Read" ? $.search(SKILL_DOC, $.str($.get(inp, "file_path", ""))) : $.or($.search(SKILL_CAT, cmd), () => $.search(SKILL_RUN, cmd)));
    if ($.T(m) && !$.in_(m.group(1), ONE_TURN)) {
      root = re.search(String.raw`--root\s+(\S+)`, cmd);
      return $.tuple(["read", m.group(1), ($.T(root) ? root.group(1) : "")]);
    }
  }
  return null;
}

/** This record writes outside AI-DLC's folders, or hands work to an agent: more than a status report does. */
export function builds(rec) {
  let inp;
  for (const b of $.iter(($.get(rec, "type") === "assistant" ? blocks(rec) : []))) {
    if ($.get(b, "type") !== "tool_use") {
      continue;
    }
    inp = $.or($.get(b, "input"), () => $.dict());
    if ($.in_($.get(b, "name"), $.tuple(["Write", "Edit", "NotebookEdit"])) && !$.T($.search(AIDLC_PATH, $.str($.get(inp, "file_path", ""))))) {
      return true;
    }
    if ($.in_($.get(b, "name"), $.tuple(["Agent", "Task"])) && $.get(inp, "subagent_type") !== "Explore") {
      return true;
    }
  }
  return false;
}

export function blocks(rec) {
  const c = $.get($.or($.get(rec, "message"), () => $.dict()), "content");
  return ($.isinstance(c, $.list) ? $.arr(c).filter((b) => $.isinstance(b, $.dict)) : []);
}

/** How many tool calls of this record had nothing to do with AI-DLC; -1 when one had. Running the tests does not count
 * here: people and agents do that all day, in a lane or not. */
export function touches(rec) {
  const ins = tool_inputs([rec]);
  return ($.arr(ins).some((i) => $.T($.search(AIDLC_PATH, i))) ? -1 : $.len(ins));
}

/** Skill name -> phase, read from the skill map (first row wins for a skill used in two phases). */
export function skill_phases(cfg) {
  let c;
  const path = os.path.join($.at(cfg, "_repo_root"), $.at($.at(cfg, "framework"), "skills_dir"), "aidlc-workflow-status", "references", "skill-map.md");
  const out = $.dict();
  for (const line of $.iter($.splitlines(S.read(path)))) {
    c = S.cells(line);
    if ($.len(c) >= 3 && $.T(re.match(String.raw`^\d|^After|^All`, $.at(c, 0)))) {
      for (const name of $.iter(re.findall(String.raw`\b((?:aidlc|design-hub)-[a-z-]+[a-z])\b`, $.at(c, 2)))) {
        $.setdefault(out, name, re.sub(String.raw`\s*·.*`, "", $.at(c, 0)));
      }
    }
  }
  return out;
}

/** The feature a run served: its arguments, else the spec folder it used most, else its git branch.
 * `features` maps a number to its folder slug ("003" -> "grpc-internal-calls"). `trees` maps worktree
 * folders to branches: a session started in the main checkout often works in another worktree, and then
 * that worktree's branch says what the work was, not the branch the session started on. */
export function feature_of(args, inputs, branches, features, trees = null) {
  let name;
  const m = re.search(String.raw`\b(\d{3})(?:-[a-z0-9-]+)?\b`, $.or(args, () => ""));
  if ($.T(m) && $.in_(m.group(1), features)) {
    return m.group(1);
  }
  const text = $.join(" ", inputs);
  const seen = collections.Counter($.findall(SPEC_PATH, text).filter((n) => $.in_(n, features)));
  if ($.T(seen)) {
    return $.max(seen, { key: $.method(seen, "get") });
  }
  // The main checkout is listed first and changes branch over time, so it keeps the branch the session recorded.
  const linked = $.slice($.list($.or(trees, () => $.dict())), 1);
  const used = $.dict($.arr(linked).map((t) => [t, $.len(re.findall((re.escape(t) + String.raw`(?![\w-])`), text))]));
  if ($.any($.values(used))) {
    branches = [$.at(trees, $.max(used, { key: $.method(used, "get") }))];
  }
  for (const [branch, _] of $.iter($.most_common(collections.Counter($.arr(branches).filter((b) => $.T(b)))))) {
    // The whole name first: branches and folders are numbered apart (branch feat/004-x can belong to folder 003-x).
    name = re.sub(String.raw`^\d{3}-`, "", $.at($.split(branch, "/"), -1));
    for (const [nnn, slug] of $.iter($.items(features))) {
      if ($.T(slug) && slug === name) {
        return nnn;
      }
    }
    for (const nnn of $.iter(features)) {
      if ($.T(re.search(`(?<!\\d)${$.str(nnn)}-`, branch))) {
        return nnn;
      }
    }
    for (const [nnn, slug] of $.iter($.sorted($.items(features), { key: (x) => $.neg($.len($.or($.at(x, 1), () => ""))) }))) {
      if ($.T(slug) && $.in_(`-${$.str(slug)}-`, `-${name}-`)) {
        return nnn;
      }
    }
  }
  return "";
}

/** Turns outside every run that worked on one feature's spec: at least one tool call used its spec
 * folder, and at least `share` of them used that folder or the feature's own worktree (one long "build it
 * to the end" turn is mostly code). Joined into one run per stretch of the same feature. Turns that
 * mostly touch the framework itself (`fw`) are framework work. */
export function no_skill_runs(main, in_run, share, trees, fw) {
  let m, ins, named, nnn, hits;
  const own = $.dict();  // feature number -> its worktrees, from their branch names (feature/015-slug)
  for (const t of $.iter($.slice($.list($.or(trees, () => $.dict())), 1))) {
    m = re.search(String.raw`(?<!\d)(\d{3})-`, $.at(trees, t));
    if ($.T(m)) {
      $.append($.setdefault(own, m.group(1), []), re.compile((re.escape(t) + String.raw`(?![\w-])`)));
    }
  }
  let [turns, cur] = [[], []];
  for (const r of $.iter(main)) {
    if ($.in_($.id(r), in_run)) {
      if (cur.length > 0) {
        $.append(turns, cur);
        cur = [];
      }
      $.append(turns, null);  // a skill run ends the stretch
      continue;
    }
    if (cur.length > 0 && $.T(is_prompt(r))) {
      $.append(turns, cur);
      cur = [];
    }
    $.append(cur, r);
  }
  if (cur.length > 0) {
    $.append(turns, cur);
  }
  let [runs, last] = [[], null];
  for (const t of $.iter(turns)) {
    if (t == null) {
      last = null;
      continue;
    }
    ins = tool_inputs(t);
    named = collections.Counter($.arr(ins).flatMap((i) => $.list($.set($.findall(SPEC_PATH, i)))));
    nnn = ($.T(named) ? $.at($.at($.most_common(named, 1), 0), 0) : "");
    hits = ($.T(nnn) ? $.sum($.arr(ins).map((i) => ($.in_(`specs/${$.str(nnn)}-`, i) || $.arr($.get(own, nnn, [])).some((w) => $.T($.search(w, i)))))) : 0);
    if (!$.T(hits) || $.lt($.over(hits, $.len(ins)), share) || $.gt($.sum($.arr(ins).map((i) => $.bool($.search(fw, i)))), hits)) {
      last = null;
      continue;
    }
    if ($.T(last) && $.eq($.at(last, "args"), nnn)) {
      $.put(last, "recs", $.iadd($.at(last, "recs"), t));
    } else {
      last = $.dict({ kind: "none", name: NO_SKILL, args: nnn, recs: $.list(t), left_out: 0 });
      $.append(runs, last);
    }
  }
  return runs;
}

export function tool_inputs(recs) {
  return $.arr(recs).flatMap((r) => $.arr($.or($.get($.or($.get(r, "message"), () => $.dict()), "content"), () => [])).filter((b) => $.isinstance(b, $.dict) && $.get(b, "type") === "tool_use").map((b) => json.dumps($.or($.get(b, "input"), () => $.dict()))));
}

/** Keep the turns that served the run: the first one, plain conversation (answering the skill's
 * questions), turns whose prompt names an AI-DLC ID, and turns where at least `min_share` of the tool
 * calls touch AI-DLC files or run the tests. A share, not "any": other work often reads one AI-DLC
 * file on the way. Returns (kept records, turns left out). */
export function trim(recs, min_share) {
  let ins, prompt, hits;
  let [turns, cur] = [[], []];
  for (const r of $.iter(recs)) {
    if (cur.length > 0 && $.T(is_prompt(r))) {
      $.append(turns, cur);
      cur = [];
    }
    $.append(cur, r);
  }
  if (cur.length > 0) {
    $.append(turns, cur);
  }
  let [kept, out] = [$.list($.at(turns, 0)), 0];
  for (const t of $.iter($.slice(turns, 1))) {
    ins = tool_inputs(t);
    prompt = text_of($.get($.or($.get($.at(t, 0), "message"), () => $.dict()), "content"));
    hits = $.sum($.arr(ins).map((i) => $.bool($.or($.search(AIDLC_PATH, i), () => $.search(TEST_RUN, i)))));
    if (!$.T(ins) || $.T($.search(AIDLC_ID, prompt)) || $.ge($.over(hits, $.len(ins)), min_share)) {
      kept = $.iadd(kept, t);
    } else {
      out += 1;
    }
  }
  return $.tuple([kept, out]);
}

/** `claimed` holds the message ids other sessions already counted; this session adds its own.
 * `known` is a rate per model from sessions that have a cost record, to estimate the ones without. */
export function collect_session(path, cfg, phases, features, trees = null, claimed = null, known = null) {
  let r, t, mk, quiet, n, moved, run, kept, rest, calls, i, b, msgs, tok, cost, priced, models, guess, _, m, u, r_est, tools, errors, files, inputs, inp, times, active, name, turns, ins, $$2, $$3;
  let recs = load(path);
  const session = $.slice(os.path.basename(path), null, -6);
  const rate = rates(recs);
  let main = $.arr(recs).filter((r) => $.in_($.get(r, "type"), $.tuple(["user", "assistant"])) && !$.T($.get(r, "isSidechain")) && $.T(when(r)));
  $.sort(main, { key: when });
  // A fork starts with a copy of its parent: skip everything up to the last message already counted.
  claimed = (claimed == null ? $.set() : claimed);
  const ids = $.minus($.set($.arr(recs).filter((r) => $.get(r, "type") === "assistant").map((r) => $.get($.or($.get(r, "message"), () => $.dict()), "id"))), $.set([null]));
  const copied = main.filter((r) => $.get(r, "type") === "assistant" && $.in_($.get($.or($.get(r, "message"), () => $.dict()), "id"), claimed)).map((r) => when(r));
  const was_copied = $.bool(copied);  // then its cost record also covers work another session has already paid for
  if (copied.length > 0) {
    main = main.filter((r) => $.gt(when(r), $.max(copied)));
    recs = $.arr(recs).filter((r) => !$.T(when(r)) || $.get(r, "type") === "cost-state" || $.gt(when(r), $.max(copied)));
    if (!main.some((r) => $.get(r, "type") === "assistant")) {
      return $.tuple([[], null]);  // nothing of its own
    }
  }
  claimed = $.ior(claimed, ids);
  const idle = datetime.timedelta({ minutes: $.float($.get($.get(cfg, "audit", $.dict()), "idle_minutes", 60)) });
  // 1. cut the main thread into runs
  const phase_of = (name) => $.or($.get(phases, name), () => $.get(COMMAND_PHASE, name, "Orchestration"));
  let [runs, cur, last_t] = [[], null, null];
  for (r of $.iter(main)) {
    [t, mk] = [when(r), marker(r)];
    quiet = ($.T(mk) ? null : quiet_marker(r));
    // Inside a run that was called by name, opening another skill or running its checker is part of that run.
    if ($.T(quiet) && (!$.T(cur) || ($.at(cur, "kind") === "read" && !$.eq($.at(cur, "name"), $.at(quiet, 1))))) {
      mk = quiet;
    }
    if ($.T(cur) && $.in_($.at(cur, "name"), ONE_TURN) && !$.T(mk) && $.T(builds(r))) {
      $.append(runs, cur);
      cur = null;
    }
    if ($.T(cur) && ($.at(cur, "kind") === "read" || $.in_($.at(cur, "name"), ONE_TURN)) && !$.T(mk)) {
      n = touches(r);
      $.put(cur, "idle", ($.lt(n, 0) ? 0 : $.plus($.at(cur, "idle"), n)));
      $.put(cur, "useful", ($.lt(n, 0) ? ($.len($.at(cur, "recs")) + 1) : $.at(cur, "useful")));
      if ($.ge($.at(cur, "idle"), READ_GAP)) {
        $.put(cur, "cut", true);
        $.append(runs, cur);
        cur = null;
      }
    }
    // Build work lives outside aidlc/, so a Develop run ends when the branch changes instead of being trimmed.
    moved = $.and(cur, () => (phase_of($.at(cur, "name")) === "3 Develop" && $.and($.get(r, "gitBranch"), () => $.and($.at(cur, "branch"), () => !$.eq($.at(r, "gitBranch"), $.at(cur, "branch"))))));
    if ($.T(cur) && ($.T(mk) || ($.T(last_t) && $.gt($.minus(t, last_t), idle)) || $.T(moved) || ($.in_($.at(cur, "name"), ONE_TURN) && $.T(is_prompt(r))))) {
      $.append(runs, cur);
      cur = null;
    }
    if ($.T(mk)) {
      cur = $.dict({ kind: $.at(mk, 0), name: $.at(mk, 1), args: $.at(mk, 2), recs: [], branch: $.get(r, "gitBranch"), idle: 0, useful: 1 });
    }
    if ($.T(cur)) {
      $.append($.at(cur, "recs"), r);
    }
    last_t = t;
  }
  if ($.T(cur)) {
    $.append(runs, cur);
  }
  for (run of $.iter(runs)) {
    $.put(run, "left_out", 0);
    if ($.at(run, "kind") === "read" || ($.T($.get(run, "cut")) && $.in_($.at(run, "name"), ONE_TURN))) {
      [kept, rest] = [$.slice($.at(run, "recs"), null, $.at(run, "useful")), $.slice($.at(run, "recs"), $.at(run, "useful"))];
      calls = $.set($.arr(kept).flatMap((r) => $.arr(blocks(r)).filter((b) => $.get(b, "type") === "tool_use").map((b) => $.get(b, "id"))));
      $.put(run, "recs", $.plus(kept, $.arr(rest).filter((r) => $.arr(blocks(r)).some((b) => $.get(b, "type") === "tool_result" && $.in_($.get(b, "tool_use_id"), calls)))));
    }
    if (phase_of($.at(run, "name")) !== "3 Develop") {
      [$$3, $$2] = $.unpack(trim($.at(run, "recs"), $.float($.get($.get(cfg, "audit", $.dict()), "min_turn_share", 0.25))), 2);
      $.put(run, "recs", $$3);
      $.put(run, "left_out", $$2);
    }
  }
  const share = $.float($.get($.get(cfg, "audit", $.dict()), "min_turn_share", 0.25));
  const fw = re.compile($.join("|", $.arr($.or($.get($.get(cfg, "audit", $.dict()), "framework_paths"), () => FRAMEWORK_PATHS)).map((p) => re.escape(p))));
  runs = $.iadd(runs, no_skill_runs(main, $.set($.arr(runs).flatMap((run) => $.arr($.at(run, "recs")).map((r) => $.id(r)))), share, trees, fw));
  $.sort(runs, { key: (run) => when($.at($.at(run, "recs"), 0)) });
  // 2. subagents belong to the run whose Agent call started them
  const tool_run = $.dict();
  for ([i, run] of $.iter($.enumerate(runs))) {
    for (r of $.iter($.at(run, "recs"))) {
      for (b of $.iter($.or($.get($.or($.get(r, "message"), () => $.dict()), "content"), () => []))) {
        if ($.isinstance(b, $.dict) && $.get(b, "type") === "tool_use") {
          $.put(tool_run, $.get(b, "id"), i);
        }
      }
    }
  }
  const sub_msgs = collections.defaultdict($.list);
  for (const meta of $.iter(glob.glob(os.path.join(os.path.dirname(path), session, "subagents", "*.meta.json")))) {
    try {
      i = $.get(tool_run, $.get(json.load($.open(meta)), "toolUseId"));
    } catch ($$e) {
      if ($.is_error($$e, $.ValueError)) {
        i = null;
      } else {
        throw $$e;
      }
    }
    if (i != null) {
      $.append($.at(sub_msgs, i), messages(load($.plus($.slice(meta, null, $.neg($.len(".meta.json"))), ".jsonl"))));
    }
  }
  // 3. measure each run
  const rows = [];
  for ([i, run] of $.iter($.enumerate(runs))) {
    msgs = $.plus(messages($.at(run, "recs")), $.arr($.at(sub_msgs, i)).flatMap((sub) => $.list(sub)));
    tok = collections.Counter();
    [cost, priced, models] = [$.float(0.0), true, collections.Counter()];
    guess = $.float(0.0);  // None once a model has no known rate
    for ([_, m] of $.iter(msgs)) {
      u = $.at(m, "usage");
      $.put(tok, "in", $.iadd($.at(tok, "in"), $.get(u, "input_tokens", 0)));
      $.put(tok, "cw", $.iadd($.at(tok, "cw"), $.get(u, "cache_creation_input_tokens", 0)));
      $.put(tok, "cr", $.iadd($.at(tok, "cr"), $.get(u, "cache_read_input_tokens", 0)));
      $.put(tok, "out", $.iadd($.at(tok, "out"), $.get(u, "output_tokens", 0)));
      $.put(models, $.get(m, "model", ""), $.iadd($.at(models, $.get(m, "model", "")), $.get(u, "output_tokens", 0)));
      if ($.in_($.get(m, "model"), rate)) {
        cost = $.iadd(cost, $.times(weighted(u), $.at(rate, $.at(m, "model"))));
      } else if ($.T($.get(u, "output_tokens"))) {
        priced = false;
      }
      r_est = $.or($.get(rate, $.get(m, "model")), () => $.get($.or(known, () => $.dict()), $.get(m, "model")));
      if (guess != null && ($.T(r_est) || !$.T($.get(u, "output_tokens")))) {
        guess = $.iadd(guess, $.times(weighted(u), $.or(r_est, () => 0)));
      } else {
        guess = null;
      }
    }
    [tools, errors, files, inputs] = [0, 0, $.set(), []];
    for (r of $.iter($.at(run, "recs"))) {
      for (b of $.iter($.or($.get($.or($.get(r, "message"), () => $.dict()), "content"), () => []))) {
        if (!$.isinstance(b, $.dict)) {
          continue;
        }
        if ($.get(b, "type") === "tool_use") {
          tools += 1;
          inp = $.or($.get(b, "input"), () => $.dict());
          $.append(inputs, json.dumps(inp));
          if ($.in_($.get(b, "name"), $.tuple(["Write", "Edit", "NotebookEdit"])) && $.T($.get(inp, "file_path"))) {
            $.add(files, $.at(inp, "file_path"));
          }
        } else if ($.get(b, "type") === "tool_result" && $.T($.get(b, "is_error"))) {
          errors += 1;
        }
      }
    }
    times = $.arr($.at(run, "recs")).map((r) => when(r));
    active = $.over($.sum($.arr($.zip(times, $.slice(times, 1))).map(([a, b]) => $.min($.minus(b, a).total_seconds(), (ACTIVE_GAP_MIN * 60)))), 60);
    name = $.at(run, "name");
    $.append(rows, $.dict({
      run: `${$.str($.slice(session, null, 8))}-${$.str($.plus(i, 1))}`, session: session,
      start: $.at(times, 0).isoformat({ timespec: "seconds" }), end: $.at(times, -1).isoformat({ timespec: "seconds" }),
      active_min: $.round(active, 1), kind: $.at(run, "kind"), name: name,
      feature: ($.in_(name, CROSS_FEATURE) ? feature_of($.at(run, "args"), [], [], features) : feature_of($.at(run, "args"), inputs, $.arr($.at(run, "recs")).map((r) => $.get(r, "gitBranch")), features, trees)),
      phase: (name === NO_SKILL ? "No skill" : phase_of(name)),
      model: ($.T(models) ? $.at($.at($.most_common(models, 1), 0), 0) : ""),
      api_calls: $.len(msgs), input_tokens: $.at(tok, "in"), cache_write_tokens: $.at(tok, "cw"),
      cache_read_tokens: $.at(tok, "cr"), output_tokens: $.at(tok, "out"),
      cost_usd: ($.T(rate) && priced ? $.round(cost, 4) : ""),
      cost_est_usd: (($.T(rate) && priced) || guess == null ? "" : $.round(guess, 4)),
      subagents: $.len($.at(sub_msgs, i)), tool_calls: tools, tool_errors: errors,
      user_turns: $.sum($.arr($.slice($.at(run, "recs"), 1)).map((r) => is_prompt(r))), files_changed: $.len(files),
      turns_left_out: $.at(run, "left_out"),
    }));
  }
  // 4. turns outside every run that worked on the framework itself (.claude/, aidlc tooling): their cost
  // is left out of the AI-DLC share, so the share measures product work only
  const in_run = $.set($.arr(runs).flatMap((run) => $.arr($.at(run, "recs")).map((r) => $.id(r))));
  [turns, cur] = [[], []];
  for (r of $.iter(main)) {
    if ($.in_($.id(r), in_run)) {
      if ($.T(cur)) {
        $.append(turns, cur);
        cur = [];
      }
      continue;
    }
    if ($.T(cur) && $.T(is_prompt(r))) {
      $.append(turns, cur);
      cur = [];
    }
    $.append(cur, r);
  }
  if ($.T(cur)) {
    $.append(turns, cur);
  }
  let [framework, framework_out] = [$.float(0.0), 0];
  for (t of $.iter(turns)) {
    ins = tool_inputs(t);
    if ($.T(ins) && $.ge($.over($.sum($.arr(ins).map((i) => $.bool($.search(fw, i)))), $.len(ins)), share)) {
      framework = $.iadd(framework, $.sum($.arr(messages(t)).map(([_, m]) => $.times(weighted($.at(m, "usage")), $.get(rate, $.get(m, "model"), 0)))));
      framework_out = $.iadd(framework_out, $.sum($.arr(messages(t)).map(([_, m]) => $.get($.at(m, "usage"), "output_tokens", 0))));
    }
  }
  // 5. the session as a whole, so the AI-DLC share of all AI work is known
  let total = ($.T(rate) ? $.sum($.arr($.values($.get($.at($.or($.slice($.arr(recs).filter((r) => $.get(r, "type") === "cost-state"), -1), () => [$.dict()]), 0), "modelUsage", $.dict()))).map((v) => $.get(v, "costUSD", 0))) : "");
  const subs = glob.glob(os.path.join(os.path.dirname(path), session, "subagents", "*.jsonl")).flatMap((f) => $.list(messages(load(f))));
  if ($.T(rate)) {
    // An open session's cost record lags its messages: never report less than the messages add up to.
    total = $.max((was_copied ? 0 : total), $.sum($.plus(messages(recs), subs).map(([_, m]) => $.times(weighted($.at(m, "usage")), $.get(rate, $.get(m, "model"), 0)))));
  }
  const stamps = main.map((r) => when(r));
  const sess = $.dict({
    session: session, start: (stamps.length > 0 ? $.at(stamps, 0).isoformat({ timespec: "seconds" }) : ""),
    end: (stamps.length > 0 ? $.at(stamps, -1).isoformat({ timespec: "seconds" }) : ""),
    cost_usd: (total !== "" ? $.round(total, 4) : ""),
    aidlc_cost_usd: ($.T(rate) ? $.round($.sum(rows.filter((r) => $.at(r, "name") !== NO_SKILL).map((r) => $.or($.at(r, "cost_usd"), () => 0))), 4) : ""),
    framework_cost_usd: ($.T(rate) ? $.round(framework, 4) : ""),
    output_tokens: $.sum($.plus(messages(recs), subs).map(([_, m]) => $.get($.at(m, "usage"), "output_tokens", 0))),
    aidlc_output_tokens: $.sum(rows.filter((r) => $.at(r, "name") !== NO_SKILL).map((r) => $.at(r, "output_tokens"))), framework_output_tokens: framework_out, runs: $.len(rows),
  });
  return $.tuple([rows, sess]);
}

export function read_csv(path) {
  let f;
  if (!os.path.exists(path)) {
    return [];
  }
  const $$4 = $.open(path, { newline: "", encoding: "utf-8" });
  f = $.enter($$4);
  try {
    return $.list(csv.DictReader(f));
  } finally {
    $.exit($$4);
  }
}

export function write_csv(path, fields, rows) {
  let f, w;
  os.makedirs(os.path.dirname(path), { exist_ok: true });
  const $$5 = $.open(path, "w", { newline: "", encoding: "utf-8" });
  f = $.enter($$5);
  try {
    w = csv.DictWriter(f, { fieldnames: fields });
    w.writeheader();
    w.writerows(rows);
  } finally {
    $.exit($$5);
  }
}

export function audit_dir(cfg) {
  return os.path.join($.at(cfg, "_repo_root"), $.get($.get(cfg, "audit", $.dict()), "dir", "aidlc/audit"));
}

/** This folder and the other worktrees of the repository: a session started in one of them is this project's too. */
export function checkouts(root) {
  const listed = $.splitlines(aidlc_develop.git(root, "worktree", "list", "--porcelain")).filter((ln) => $.startswith(ln, "worktree ")).map((ln) => $.slice(ln, 9));
  return $.list($.fromkeys([root, ...$.arr(listed)]));
}

export function cmd_collect(cfg, a) {
  let recs, model, r, f, rows, sess;
  const trees = S.worktrees($.at(cfg, "_repo_root"));
  const own = $.get($.get(cfg, "audit", $.dict()), "transcripts_dir");
  const dirs = $.or($.arr($.or(a.transcripts, () => [])).flatMap((group) => $.list(group)), () => ($.T(own) ? [own] : $.arr($.dict([[$.at(cfg, "_repo_root"), ""], ...$.items(trees)])).flatMap((t) => $.list(transcript_dirs(t)))));
  const files = $.sorted($.set(dirs.flatMap((d) => $.list(glob.glob(os.path.join(os.path.expanduser(d), "*.jsonl"))))));
  if (!(files.length > 0)) {
    sys.exit(`no transcripts in ${$.join(", ", dirs)} (pass --transcripts DIR)`);
  }
  const phases = skill_phases(cfg);
  // Features of every worktree: most are built on a branch this checkout does not have.
  const features = $.dict([...$.arr(trees), $.at(cfg, "_repo_root")].flatMap((t) => $.arr(S.feature_folders(os.path.join(t, $.at($.at(cfg, "specs"), "root")))).map((f) => [$.slice(os.path.basename(f), null, 3), $.slice(os.path.basename(f), 4)])));
  const out = audit_dir(cfg);
  const [runs_path, sess_path] = [os.path.join(out, "runs.csv"), os.path.join(out, "sessions.csv")];
  let [new_runs, new_sess, claimed] = [[], [], $.set()];
  // Of copies of one session, the one with the largest cost record counts: that is where the work was paid.
  const loaded = $.dict(files.map((f) => [f, load(f)]));
  const seen = collections.defaultdict($.list);
  for (recs of $.iter($.values(loaded))) {
    for ([model, r] of $.iter($.items(rates(recs)))) {
      $.append($.at(seen, model), r);
    }
  }
  const known = $.dict($.arr($.items(seen)).map(([model, rs]) => [model, statistics.median(rs)]));
  const paid = $.dict($.arr($.items(loaded)).map(([f, recs]) => [f, $.max($.or($.arr(recs).filter((r) => $.get(r, "type") === "cost-state").map((r) => $.sum($.arr($.values($.or($.get(r, "modelUsage"), () => $.dict()))).map((m) => $.get(m, "costUSD", 0)))), () => [0]))]));
  for (f of $.iter($.sorted(files, { key: (f) => $.tuple([$.neg($.at(paid, f)), f]) }))) {
    [rows, sess] = $.unpack(collect_session(f, cfg, phases, features, trees, claimed, known), 2);
    new_runs = $.iadd(new_runs, rows);
    if ($.T(sess)) {
      $.append(new_sess, sess);
    }
  }
  // Keep rows of sessions this machine no longer has (another person's laptop, cleaned-up transcripts).
  const here = $.set(files.map((f) => $.slice(os.path.basename(f), null, -6)));
  const runs = $.plus($.arr(read_csv(runs_path)).filter((r) => !$.in_($.at(r, "session"), here)), new_runs);
  sess = $.plus($.arr(read_csv(sess_path)).filter((s) => !$.in_($.at(s, "session"), here)), new_sess);
  $.sort(runs, { key: (r) => $.at(r, "start") });
  $.sort(sess, { key: (s) => $.at(s, "start") });
  write_csv(runs_path, RUN_FIELDS, runs);
  write_csv(sess_path, SESSION_FIELDS, sess);
  const copies = ($.len(files) - $.len(new_sess));
  $.print(((`${$.str($.len(files))} session(s) read` + (copies ? ` (${$.str(copies)} only copies of another, skipped)` : "")) + `, ${$.str($.len(new_runs))} AI-DLC run(s) found; ${$.str($.len(runs))} run(s) in ${os.path.relpath(runs_path, $.at(cfg, "_repo_root"))}`));
}

// ---------- report ----------
export function num(v) {
  try {
    return $.float(v);
  } catch ($$e) {
    if ($.is_error($$e, $.TypeError, $.ValueError)) {
      return $.float(0.0);
    } else {
      throw $$e;
    }
  }
}

export function money(v) {
  return `$${$.fmt(v, ",.2f")}`;
}

export function table(head, rows) {
  let out = [(("| " + $.join(" | ", head)) + " |"), ("|" + $.times("---|", $.len(head)))];
  out = $.iadd(out, $.arr(rows).map((r) => (("| " + $.join(" | ", $.arr(r).map((c) => $.str(c)))) + " |")));
  return $.join("\n", out);
}

export function analyse(cfg, a) {
  let v, F, r, tools, reads, inputs, per_feature, priced, f, made, s, n, folder, m, g, tp;
  const out = audit_dir(cfg);
  let [runs, sess] = [read_csv(os.path.join(out, "runs.csv")), read_csv(os.path.join(out, "sessions.csv"))];
  if (!$.T(runs) && !$.T(sess)) {
    sys.exit("no audit data yet: run `audit.mjs collect` first");
  }
  if ($.T(a.since)) {
    runs = $.arr(runs).filter((r) => $.ge($.slice($.at(r, "start"), null, 10), a.since));
    sess = $.arr(sess).filter((s) => $.ge($.slice($.at(s, "start"), null, 10), a.since));
  }
  const root = aidlc_config.specs_root(cfg);
  let feats = S.feature_folders(root);
  if ($.T(a.root)) {
    F = S.resolve_feature(a.root, root);
    if (!$.T(F)) {
      sys.exit(`no feature folder for ${$.str(a.root)}`);
    }
    feats = [F];
    runs = $.arr(runs).filter((r) => $.eq($.at(r, "feature"), $.slice(os.path.basename(F), null, 3)));
  }
  const lim = $.dict({
    budget_usd_per_feature: 0, max_cost_per_run_usd: 0, max_reruns: 3,
    max_tool_error_rate: 0.1, max_user_turns: 8, min_aidlc_share: 0.5,
  });
  $.update(lim, $.get(cfg, "audit", $.dict()));
  const outcomes = $.dict($.arr(feats).map((F) => [$.slice(os.path.basename(F), null, 3), $.tuple([os.path.basename(F), aidlc_metrics.measure(F, $.at($.at(cfg, "specs"), "gate_log"))])]));
  const by_skill = collections.defaultdict($.list);
  for (r of $.iter(runs)) {
    $.append($.at(by_skill, $.at(r, "name")), r);
  }
  const skills = [];
  for (const [name, rs] of $.iter($.sorted($.items(by_skill), { key: (kv) => $.neg($.sum($.arr($.at(kv, 1)).map((r) => num($.at(r, "cost_usd"))))) }))) {
    tools = $.sum($.arr(rs).map((r) => num($.at(r, "tool_calls"))));
    reads = $.sum($.arr(rs).map((r) => num($.at(r, "cache_read_tokens"))));
    inputs = $.plus(reads, $.sum($.arr(rs).map((r) => $.plus(num($.at(r, "input_tokens")), num($.at(r, "cache_write_tokens"))))));
    per_feature = collections.Counter($.arr(rs).filter((r) => $.T($.at(r, "feature"))).map((r) => $.at(r, "feature")));
    $.append(skills, $.dict({
      name: name, phase: $.at($.at(rs, 0), "phase"), runs: $.len(rs), cost: $.sum($.arr(rs).map((r) => num($.at(r, "cost_usd")))),
      median_cost: ($.T((priced = $.arr(rs).filter((r) => $.at(r, "cost_usd") !== "").map((r) => num($.at(r, "cost_usd"))))) ? statistics.median(priced) : null),
      median_min: $.round(statistics.median($.arr(rs).map((r) => num($.at(r, "active_min")))), 1),
      unpriced: $.sum($.arr(rs).map((r) => $.at(r, "cost_usd") === "")),
      output: $.sum($.arr(rs).map((r) => num($.at(r, "output_tokens")))),
      user_turns: $.over($.sum($.arr(rs).map((r) => num($.at(r, "user_turns")))), $.len(rs)),
      error_rate: ($.T(tools) ? $.over($.sum($.arr(rs).map((r) => num($.at(r, "tool_errors")))), tools) : $.float(0.0)),
      cache_hit: ($.T(inputs) ? $.over(reads, inputs) : $.float(0.0)),
      reruns: $.dict($.arr($.items(per_feature)).filter(([f, n]) => $.gt(n, 1)).map(([f, n]) => [f, n])),
    }));
  }
  const by_feature = collections.defaultdict(() => collections.defaultdict($.float));
  for (r of $.iter(runs)) {
    f = $.or($.at(r, "feature"), () => "-");
    $.put($.at(by_feature, f), $.at(r, "phase"), $.iadd($.at($.at(by_feature, f), $.at(r, "phase")), num($.at(r, "cost_usd"))));
    $.put($.at(by_feature, f), "_total", $.iadd($.at($.at(by_feature, f), "_total"), num($.at(r, "cost_usd"))));
    $.put($.at(by_feature, f), "_min", $.iadd($.at($.at(by_feature, f), "_min"), num($.at(r, "active_min"))));
    $.put($.at(by_feature, f), "_runs", $.iadd($.at($.at(by_feature, f), "_runs"), 1));
    $.put($.at(by_feature, f), "_est", $.iadd($.at($.at(by_feature, f), "_est"), num($.get(r, "cost_est_usd"))));
    $.put($.at(by_feature, f), "_unpriced", $.iadd($.at($.at(by_feature, f), "_unpriced"), ($.at(r, "cost_usd") === "" && !$.T($.get(r, "cost_est_usd")))));
  }
  const total = $.sum($.arr(sess).map((s) => num($.at(s, "cost_usd"))));
  const aidlc = $.sum($.arr(sess).map((s) => num($.at(s, "aidlc_cost_usd"))));
  const framework = $.sum($.arr(sess).map((s) => num($.get(s, "framework_cost_usd"))));
  const no_skill = $.arr(runs).filter((r) => $.at(r, "name") === NO_SKILL);
  const product = $.minus(total, framework);  // the share counts product work only: framework work has no lane to skip
  const unpriced = $.arr(sess).filter((s) => $.at(s, "cost_usd") === "" && $.T(num($.at(s, "output_tokens"))));
  let [inside, basis] = [($.gt(product, 0) ? $.over(aidlc, product) : null), "AI spend"];
  const known = $.arr(sess).filter((s) => !$.in_($.get(s, "aidlc_output_tokens"), $.tuple([null, ""])));
  if (unpriced.length > 0 && ($.len(known) === $.len(sess) || inside == null)) {
    // part of the money is unknown: compare tokens. Not when
    // older rows have no token columns: then the money is what most sessions have in common.
    made = $.sum(known.map((s) => $.minus(num($.at(s, "output_tokens")), num($.at(s, "framework_output_tokens")))));
    [inside, basis] = [($.gt(made, 0) ? $.over($.sum(known.map((s) => num($.at(s, "aidlc_output_tokens")))), made) : null), "output tokens"];
  }
  const findings = [];
  function find(signal, evidence, kind, target) {
    $.append(findings, $.dict({ id: `F-${$.str(($.len(findings) + 1))}`, signal: signal, evidence: evidence, kind: kind, target: target }));
  }
  for (s of $.iter(skills)) {
    if ($.T($.at(lim, "max_cost_per_run_usd")) && $.gt($.or($.at(s, "median_cost"), () => 0), num($.at(lim, "max_cost_per_run_usd")))) {
      find("costly skill", `${$.str($.at(s, "name"))}: median ${$.str(money($.at(s, "median_cost")))} a run over ${$.str($.at(s, "runs"))} runs (limit ${$.str(money(num($.at(lim, "max_cost_per_run_usd"))))})`, "framework", `${$.str($.at(s, "name"))}/SKILL.md: load less context, split the step`);
    }
    for ([f, n] of $.iter(($.at(s, "name") !== NO_SKILL ? $.items($.at(s, "reruns")) : $.tuple([])))) {
      if ($.ge(n, $.int($.at(lim, "max_reruns")))) {
        find("rework", `${$.str($.at(s, "name"))} ran ${$.str(n)} times on feature ${$.str(f)}`, "framework", `${$.str($.at(s, "name"))}: what did the first run miss? A question or a check to add`);
      }
    }
    if ($.gt($.at(s, "error_rate"), num($.at(lim, "max_tool_error_rate"))) && $.ge($.at(s, "runs"), 2)) {
      find("tool errors", `${$.str($.at(s, "name"))}: ${$.fmt($.at(s, "error_rate"), ".0%")} of tool calls failed`, "framework", `${$.str($.at(s, "name"))}: wrong script paths, flags or permissions in its instructions`);
    }
    if ($.gt($.at(s, "user_turns"), num($.at(lim, "max_user_turns")))) {
      find("back-and-forth", `${$.str($.at(s, "name"))}: ${$.fmt($.at(s, "user_turns"), ".1f")} user turns a run`, "framework", `${$.str($.at(s, "name"))}: ask fewer, better questions up front, or offer defaults`);
    }
  }
  for ([f, v] of $.iter($.items(by_feature))) {
    if (f !== "-" && $.T($.at(lim, "budget_usd_per_feature")) && $.gt($.at(v, "_total"), num($.at(lim, "budget_usd_per_feature")))) {
      find("over budget", `feature ${$.str(f)}: ${$.str(money($.at(v, "_total")))} (budget ${$.str(money(num($.at(lim, "budget_usd_per_feature"))))})`, "project", "the feature's scope or units; the costliest skills above");
    }
  }
  for ([f, [folder, m]] of $.iter($.items(outcomes))) {
    g = $.at(m, "gates");
    if ($.T($.at(g, "with_conditions")) || $.T($.at(g, "rejected"))) {
      find("gate not clean", `${$.str(folder)}: ${$.str($.at(g, "with_conditions"))} gate(s) approved with conditions, ${$.str($.at(g, "rejected"))} rejected`, "framework", "the gate pack: a check that would have caught it before the meeting");
    }
    if ($.T($.at($.at(m, "requirements"), "change_requests"))) {
      find("spec changed after freeze", `${$.str(folder)}: ${$.str($.at($.at(m, "requirements"), "change_requests"))} change request(s)`, "framework", "aidlc-requirements-analysis question bank, or the G2 checks");
    }
    tp = $.at($.at(m, "traceability"), "complete_pct");
    if (tp != null && $.lt(tp, 100) && $.in_($.at(g, "furthest"), $.tuple(["G2", "G3", "G4", "G5"]))) {
      find("trace gap after freeze", `${$.str(folder)}: traceability ${$.str(tp)}% after ${$.str($.at(g, "furthest"))}`, "project", "the missing links in aidlc_trace.mjs");
    }
  }
  // Built before the spec was approved (R1), and built without the skills that hold the questions and checks
  const early = $.arr($.values(outcomes)).filter(([folder, m]) => $.T($.at($.at(m, "build"), "done")) && $.T($.at($.at(m, "gates"), "built_before_freeze"))).map(([folder, m]) => folder);
  if (early.length > 0) {
    find("built before spec freeze", (`${$.str($.len(early))} feature(s) have finished tasks and no G2 dated before the results: ` + $.join(", ", early)), "team", "R1: ask for G1 and G2 before the first task, also when asked to build to the end");
  }
  const skipped = $.sorted($.set(no_skill.filter((r) => $.T($.at(r, "feature")) && !($.arr(runs).some((o) => $.eq($.at(o, "feature"), $.at(r, "feature")) && $.in_($.slice($.at(o, "phase"), null, 1), "234")))).map((r) => $.at(r, "feature"))));
  if (skipped.length > 0) {
    find("skills not loaded", `features ${$.join(", ", skipped)}: spec work, but no Ideate, Develop or Launch skill ran`, "framework", "aidlc-workflow-status: call each phase's skill, so its questions and checks are used");
  }
  if (inside != null && $.lt(inside, num($.at(lim, "min_aidlc_share"))) && !$.T(a.root)) {
    find("work outside AI-DLC", `${$.fmt(inside, ".0%")} of product ${basis} ran inside AI-DLC skills or commands`, "team", "lane_check.mjs for the commits it left in no lane; small changes and fixes go through /aidlc-fast and /aidlc-fix");
  }
  for ([f, [folder, m]] of $.iter($.items(outcomes))) {
    if ($.T($.at($.at(m, "gates"), "delegated"))) {
      find("gate read by nobody", `${$.str(folder)}: ${$.str($.at($.at(m, "gates"), "delegated"))} gate(s) approved by delegation`, "team", "who reads what before the next gate, Tier 3 first");
    }
    if ($.T($.at($.at(m, "build"), "done")) && !$.T($.at($.at(m, "build"), "code_reviews_g3"))) {
      find("no code review", `${$.str(folder)}: ${$.str($.at($.at(m, "build"), "done"))} task(s) done, no G3 recorded`, "team", "/aidlc-gate G3 per change (R6)");
    }
  }
  return $.dict({
    runs: runs, sessions: sess, skills: skills, by_feature: by_feature, outcomes: outcomes,
    total: total, aidlc: aidlc, framework: framework, product: product, inside: inside, basis: basis,
    unpriced: $.len(unpriced), no_skill: $.sum(no_skill.map((r) => num($.at(r, "cost_usd")))), findings: findings, limits: lim,
  });
}

export function render(cfg, a, d) {
  let v, folder, m, part, cash, f, total, cost, per;
  const [runs, out] = [$.at(d, "runs"), []];
  const dates = $.or($.sorted($.arr(runs).map((r) => $.slice($.at(r, "start"), null, 10))), () => ["-"]);
  $.append(out, `# AI-DLC audit (${$.str(datetime.date.today().isoformat())})\n`);
  $.append(out, ((`Period ${$.str($.at(dates, 0))} to ${$.str($.at(dates, -1))}` + ($.T(a.root) ? `, feature ${$.str(a.root)}` : "")) + `. ${$.str($.len($.at(d, "sessions")))} session(s), ${$.str($.len(runs))} AI-DLC run(s). Data: \`aidlc/audit/runs.csv\`.\n`));
  if (!$.T(a.root)) {
    part = ($.at(d, "inside") == null ? "" : `${$.fmt($.at(d, "inside"), ".0%")} of product ${$.str($.at(d, "basis"))}`);
    cash = (x) => ($.T($.at(d, "unpriced")) && !$.T(x) ? "unpriced" : money(x));
    if ($.T($.at(d, "total"))) {
      $.append(out, `All AI spend: **${$.str(money($.at(d, "total")))}**; on the framework itself: ${$.str(cash($.at(d, "framework")))}; product work inside AI-DLC skills and commands: **${$.str(cash($.at(d, "aidlc")))}**${(part ? ` (${part})` : "")}; on spec folders without a skill: ${$.str(cash($.at(d, "no_skill")))}.\n`);
    } else if (part) {
      $.append(out, `Product work inside AI-DLC skills and commands: **${part}**.\n`);
    }
    if ($.T($.at(d, "unpriced"))) {
      $.append(out, (`${$.str($.at(d, "unpriced"))} of ${$.str($.len($.at(d, "sessions")))} session(s) have no cost record, so what they cost is not known: any amount here leaves them out, and ` + ($.at(d, "basis") === "output tokens" ? "the share is in output tokens.\n" : "the share leaves them out too.\n")));
    }
  }
  $.append(out, "## 1. Spend by feature and phase\n");
  const phases = $.sorted($.set($.arr(runs).map((r) => $.at(r, "phase"))));
  let rows = [];
  for ([f, v] of $.iter($.sorted($.items($.at(d, "by_feature"))))) {
    total = ($.T($.at(v, "_total")) || $.T($.at(v, "_est")) || !$.T($.at(v, "_unpriced")) ? $.plus(($.T($.at(v, "_est")) ? "~" : ""), money($.plus($.at(v, "_total"), $.at(v, "_est")))) : "unpriced");
    if ($.T($.at(v, "_unpriced")) && total !== "unpriced") {
      total += " +";
    }
    $.append(rows, [f, ...$.arr(phases.map((p) => ($.T($.at(v, p)) ? money($.at(v, p)) : ""))), total, `${$.fmt($.over($.at(v, "_min"), 60), ".1f")}`, $.int($.at(v, "_runs"))]);
  }
  $.append(out, $.plus(table(["Feature", ...$.arr(phases), "Total", "Active h", "Runs"], rows), "\n"));
  const blank = $.arr(runs).filter((r) => !$.T($.at(r, "feature")));
  if ($.T(runs)) {
    cost = $.sum($.arr(runs).map((r) => num($.at(r, "cost_usd"))));
    $.append(out, ((`Runs without a feature: ${$.str($.len(blank))} of ${$.str($.len(runs))}` + ($.T(cost) ? ` (${$.fmt($.over($.sum(blank.map((r) => num($.at(r, "cost_usd")))), cost), ".0%")} of AI-DLC cost)` : "")) + `. Turns left out of runs because they did other work: ${$.str($.sum($.arr(runs).map((r) => $.int(num($.get(r, "turns_left_out"))))))}.\n`));
  }
  const unpriced = $.sum($.arr(runs).map((r) => $.at(r, "cost_usd") === ""));
  if ($.T(unpriced)) {
    $.append(out, `${$.str(unpriced)} run(s) have no cost record yet (for example a session still open). In Total, ~ means part is estimated from what the same model cost per token in other sessions, + means a run is missing because its model has no known rate. Every other cost cell holds recorded cost only.\n`);
  }
  $.append(out, "## 2. Per skill and command\n");
  $.append(out, $.plus(table([
    "Skill / command", "Phase", "Runs", "Cost", "Median $/run", "Median min", "Output tokens",
    "User turns/run", "Tool errors", "Cache hit", "Re-runs (feature×n)",
  ], $.arr($.at(d, "skills")).map((s) => [
    $.at(s, "name"), $.at(s, "phase"), $.at(s, "runs"), ($.eq($.at(s, "unpriced"), $.at(s, "runs")) ? "unpriced" : $.plus(money($.at(s, "cost")), ($.T($.at(s, "unpriced")) ? ` (${$.str($.at(s, "unpriced"))} unpriced)` : ""))),
    ($.at(s, "median_cost") == null ? "" : money($.at(s, "median_cost"))), $.at(s, "median_min"),
    `${$.fmt($.int($.at(s, "output")), ",")}`, `${$.fmt($.at(s, "user_turns"), ".1f")}`, `${$.fmt($.at(s, "error_rate"), ".0%")}`, `${$.fmt($.at(s, "cache_hit"), ".0%")}`,
    $.join(", ", $.arr($.items($.at(s, "reruns"))).map(([f, n]) => `${$.str(f)}×${$.str(n)}`)),
  ])), "\n"));
  $.append(out, "## 3. What the spend produced\n");
  rows = [];
  for ([f, [folder, m]] of $.iter($.sorted($.items($.at(d, "outcomes"))))) {
    cost = $.get($.get($.at(d, "by_feature"), f, $.dict()), "_total", 0);
    per = (n) => ($.T(cost) && $.T(n) ? money($.over(cost, n)) : "");
    $.append(rows, [
      folder, ($.T(cost) ? money(cost) : ""), $.at($.at(m, "requirements"), "stories"), per($.at($.at(m, "requirements"), "stories")),
      $.at($.at(m, "tests"), "cases"), per($.at($.at(m, "tests"), "cases")), `${$.str($.at($.at(m, "build"), "done"))}/${$.str($.at($.at(m, "build"), "tasks"))}`,
      per($.at($.at(m, "build"), "done")), $.at($.at(m, "gates"), "furthest"),
      `${$.str($.at($.at(m, "gates"), "with_conditions"))}/${$.str($.at($.at(m, "gates"), "rejected"))}`, $.at($.at(m, "requirements"), "change_requests"),
      ($.at($.at(m, "traceability"), "complete_pct") == null ? "" : `${$.str($.at($.at(m, "traceability"), "complete_pct"))}%`),
    ]);
  }
  $.append(out, $.plus(table([
    "Feature", "Cost", "Stories", "$/story", "Test cases", "$/case", "Tasks done", "$/task",
    "Gate", "Conditions/rejected", "CRs", "Trace",
  ], rows), "\n"));
  const top = $.slice($.sorted(runs, { key: (r) => $.tuple([$.neg(num($.at(r, "cost_usd"))), $.neg(num($.at(r, "output_tokens")))]) }), null, 5);
  $.append(out, "## 4. Costliest runs\n");
  $.append(out, $.plus(table(["Run", "Date", "Skill / command", "Feature", "Cost", "Active min", "API calls", "Subagents", "Files"], $.arr(top).map((r) => [
    $.at(r, "run"), $.slice($.at(r, "start"), null, 10), $.at(r, "name"), $.at(r, "feature"), ($.at(r, "cost_usd") !== "" ? money(num($.at(r, "cost_usd"))) : "unpriced"), $.at(r, "active_min"),
    $.at(r, "api_calls"), $.at(r, "subagents"), $.at(r, "files_changed"),
  ])), "\n"));
  $.append(out, "## 5. Findings\n");
  if ($.T($.at(d, "findings"))) {
    $.append(out, $.plus(table(["ID", "Signal", "Evidence", "Kind", "Where to look"], $.arr($.at(d, "findings")).map((f) => [$.at(f, "id"), $.at(f, "signal"), $.at(f, "evidence"), $.at(f, "kind"), $.at(f, "target")])), "\n"));
  } else {
    $.append(out, "None against the limits in `aidlc/config.toml` `[audit]`.\n");
  }
  $.append(out, "Findings are signals, not verdicts: the review (`audit.mjs review`) decides with the people which ones become actions. Costs split Claude Code's own session cost by token weight.");
  return ($.join("\n", out) + "\n");
}

export function cmd_report(cfg, a) {
  let text;
  let d = analyse(cfg, a);
  if ($.method(a, "format") === "json") {
    d = $.dict([
      ...$.items(d), ["by_feature", $.dict($.arr($.items($.at(d, "by_feature"))).map(([k, v]) => [k, $.dict(v)]))],
      ["outcomes", $.dict($.arr($.items($.at(d, "outcomes"))).map(([k, v]) => [k, $.at(v, 1)]))],
    ]);
    $.pop(d, "runs");
    $.pop(d, "sessions");
    $.print(json.dumps(d, { indent: 2, default: $.str }));
  } else {
    text = render(cfg, a, d);
    if ($.T(a.out)) {
      os.makedirs(os.path.dirname(os.path.abspath(a.out)), { exist_ok: true });
      S.write(a.out, text);
      $.print(`wrote ${$.str(a.out)}`);
    } else {
      $.print(text, { end: "" });
    }
  }
  if ($.T(a.check) && $.arr($.at(d, "findings")).some((f) => $.in_($.at(f, "signal"), $.tuple(["over budget", "costly skill"])))) {
    sys.exit(1);
  }
}

// ---------- review ----------
export function cmd_review(cfg, a) {
  let text, problems, c, owner, landed, status, rows;
  const rdir = os.path.join(audit_dir(cfg), "reviews");
  if ($.T(a.check)) {
    text = S.read(a.check);
    problems = [];
    for (const line of $.iter($.splitlines(S.section(text, "5. Actions")))) {
      c = S.cells(line);
      if ($.len(c) >= 6 && $.T(re.match(String.raw`^AR-\d+`, $.at(c, 0)))) {
        [owner, landed, status] = [$.at(c, 3), $.at(c, 4), $.lower($.at(c, 5))];
        if ($.in_(status, $.tuple(["agreed", "done"])) && $.in_(owner, $.tuple(["", "-", "<name>"]))) {
          $.append(problems, `${$.str($.at(c, 0))}: ${status}, but has no owner`);
        }
        if (status === "done" && ($.in_(landed, $.tuple(["", "-"])) || $.in_("<", landed))) {
          $.append(problems, `${$.str($.at(c, 0))}: done, but names nowhere it landed`);
        }
      }
    }
    $.print(($.join("\n", problems) || "review actions OK"));
    sys.exit((problems.length > 0 ? 1 : 0));
  }
  const path = os.path.join(rdir, `AR-${$.str(datetime.date.today().isoformat())}.md`);
  if (os.path.exists(path)) {
    sys.exit(`${os.path.relpath(path, $.at(cfg, "_repo_root"))} exists: edit it, or remove it first`);
  }
  const d = analyse(cfg, a);
  const report = render(cfg, a, d);
  const prev = $.sorted(glob.glob(os.path.join(rdir, "AR-*.md")));
  let held = "";
  if (prev.length > 0) {
    rows = $.splitlines(S.section(S.read($.at(prev, -1)), "5. Actions")).filter((l) => $.T(re.match(String.raw`^\|\s*AR-\d+`, l)));
    held = (`From ${os.path.basename($.at(prev, -1))}:

| Action | Held? (yes / no / partly, with evidence) |
|---|---|
` + $.join("\n", rows.map((l) => `| ${$.str($.at(S.cells(l), 0))}: ${$.str($.at(S.cells(l), 1))} | |`)));
  }
  const tpl = S.read(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references", "review-template.md"));
  const findings = ($.join("\n", $.arr($.at(d, "findings")).map((f) => `| ${$.str($.at(f, "id"))} | ${$.str($.at(f, "signal"))}: ${$.str($.at(f, "evidence"))} | ${$.str($.at(f, "kind"))} | |`)) || "| - | no findings | | |");
  text = $.replace($.replace($.replace($.replace(tpl, "{date}", datetime.date.today().isoformat()), "{report}", $.replace($.strip($.at($.split(report, "\n", 1), 1)), "\n## ", "\n### ")), "{findings}", findings), "{previous}", (held || "First review: nothing to follow up."));
  os.makedirs(rdir, { exist_ok: true });
  S.write(path, text);
  $.print(`wrote ${os.path.relpath(path, $.at(cfg, "_repo_root"))}`);
}

export function main() {
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  const sp = ap.add_subparsers({ dest: "cmd", required: true });
  const c = sp.add_parser("collect");
  c.add_argument("--transcripts", { nargs: "*", action: "append", help: "folders of *.jsonl session files" });
  const r = sp.add_parser("report");
  r.add_argument("--root", { help: "one feature: folder, number (003) or name" });
  r.add_argument("--since", { help: "only runs from this date (YYYY-MM-DD)" });
  r.add_argument("--out");
  r.add_argument("--format", { default: "md", choices: ["md", "json"] });
  r.add_argument("--check", { action: "store_true", help: "exit 1 on a budget finding" });
  const v = sp.add_parser("review");
  v.add_argument("--check", { metavar: "FILE" });
  v.add_argument("--since");
  v.add_argument("--root");
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  ($.at($.dict({ collect: cmd_collect, report: cmd_report, review: cmd_review }), a.cmd))(cfg, a);
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
