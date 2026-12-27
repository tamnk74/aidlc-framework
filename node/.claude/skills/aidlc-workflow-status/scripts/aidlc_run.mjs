#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-workflow-status/scripts/aidlc_run.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "./aidlc_rt.mjs";
import * as D from "./aidlc_develop.mjs";
import * as S from "./aidlc_specs.mjs";
import * as aidlc_config from "./aidlc_config.mjs";
const { argparse, datetime, json, os, re, subprocess, sys } = $.std;
const __file__ = $.file(import.meta.url);
const __doc__ = `Plan a run: every step from here to the next gate (G1 or G2), and the few places where a person must answer.

Usage:
  aidlc_run.mjs plan     --root NNN [--lane feature|small] [--ui yes|no] [--format md|json]
  aidlc_run.mjs asked    --root NNN --round questions|review|decisions|extra --items "8 questions, CON-1"
  aidlc_run.mjs answered --root NNN --round questions|review|decisions|extra --by "<name>"

A run (/aidlc-run) does the steps one after another and keeps its questions for a round, instead of stopping after each
step. The rounds, and what a person settles in each:
  questions   before the requirements are drafted: what the intent leaves open (a small change skips it)
  review      before the brief: the draft itself, contradictions, high gaps, risks to accept
  decisions   before the design is written: every D-n, whether there is a UI, and what the design, test and contract steps would ask
  extra       anything that cannot wait (framework section 3, Runs)
\`plan\` reads the feature's files, so a run can stop and go on in another session. A step is done when its file is written;
it stays a draft until its gate. When all steps are done it runs the gate pack and lists the FAIL rows still to fix.
\`asked\` and \`answered\` keep run.md in the feature folder, with times, so the waiting can be measured. \`answered\` is for a
person's words in the conversation (R4): it refuses an AI's name and records no approval.
Exit 0 with a plan; 1 when the arguments or the feature are wrong.
`;

export const ROUNDS = $.tuple(["questions", "review", "decisions", "extra"]);
export const HEAD = `# Run log

| Round | Asked | Items | Answered by | Answered |
|---|---|---|---|---|
`;
export function log_path(F) {
  return os.path.join(F, "run.md");
}

export function log_rows(F) {
  return S.table_rows(S.read(log_path(F)), `^(${$.join("|", ROUNDS)})$`);
}

export function setting(F, name) {
  return $.lower(D.field(S.read(log_path(F)), name));
}

export function set_setting(F, name, value) {
  let text = $.or(S.read(log_path(F)), () => HEAD);
  const line = `${$.str(name)}: ${$.str(value)}`;
  text = ($.T(re.search(`(?m)^${$.str(name)}:`, text)) ? re.sub(`(?m)^${$.str(name)}:.*$`, line, text) : $.replace(text, "# Run log\n", `# Run log\n${line}\n`, 1));
  S.write(log_path(F), text);
}

export function waiting(F) {
  return $.arr(log_rows(F)).filter((r) => !$.T($.get(r, "answered by")));
}

/** (rounds asked, hours a person was waited for), for aidlc_metrics.mjs. None when no run was logged. */
export function stops(F) {
  let a, b;
  let [rows, hours] = [log_rows(F), $.float(0.0)];
  for (const r of $.iter(rows)) {
    try {
      [a, b] = $.unpack($.arr($.tuple(["asked", "answered"])).map((k) => datetime.datetime.fromisoformat($.at(r, k))), 2);
      hours = $.iadd(hours, $.over($.max($.minus(b, a).total_seconds(), 0), 3600));
    } catch ($$e) {
      if ($.is_error($$e, $.KeyError, $.ValueError)) {
        // nothing to do
      } else {
        throw $$e;
      }
    }
  }
  return ($.T(rows) ? $.tuple([$.len(rows), $.round(hours, 1)]) : null);
}

// --- the steps --------------------------------------------------------------------------------------------------
export function step(name, done, skill, role, note = "", check = "") {
  return $.dict({ kind: "step", name: name, done: $.bool(done), skill: skill, role: role, note: note, check: check });
}

/** settled: later work shows the round happened, for a feature that began without a run. An open row always waits. */
export function round_(F, name, settled, ask) {
  const rows = $.arr(log_rows(F)).filter((r) => $.eq($.at(r, "round"), name));
  const is_open = rows.some((r) => !$.T($.get(r, "answered by")));
  return $.dict({ kind: "round", name: name, done: (!is_open && ($.bool(rows) || settled)), waiting: is_open, ask: ask });
}

export function analyze(F, lane) {
  const has = (...p) => os.path.isfile(os.path.join(F, "inception", ...$.arr(p)));
  const many = $.len(S.sources(F)) > 1;
  let out = [step("Restate the intent; register, classify and extract its material when it has any", $.and(has("intent.md"), () => $.or(has("extracted.md"), () => !$.T(has("sources.md")))), "aidlc-requirements-analysis stage 1, aidlc-requirements-extraction", "Analyst", "Material: conversations, documents, tickets, code", "source_check.mjs, when there is material")];
  if (many && lane !== "small") {
    $.append(out, step("Compare the sources", has("research-synthesis.md"), "aidlc-research-synthesis", "Analyst", "", "source_check.mjs"));
  }
  if (lane !== "small") {
    $.append(out, round_(F, "questions", has("requirements.md"), "What the intent leaves open: the clarifying questions of aidlc-requirements-analysis stage 2 and of aidlc-question-sweep, merged and ranked, at most 8, each with options and a suggested default"));
  }
  out = $.iadd(out, [
    step("Draft the requirements", has("requirements.md"), "aidlc-requirements-analysis stage 3", "Analyst", (lane === "small" ? "Small change: draft from the intent; each default is an assumption (A-n)" : "")),
    step("Risks, dependencies and blockers", S.risks(F), "aidlc-risk-identification", "Analyst", "", "risk_check.mjs"),
    step("Stories and units, as drafts", $.and(S.stories(F), () => S.units(F)), "aidlc-requirements-analysis stage 4", "Analyst"),
    step("Gaps, on the requirements and the stories", has("gap-analysis.md"), "aidlc-gap-analysis, aidlc-question-sweep", "Analyst", (lane === "small" ? "Small change: the \"always\" lenses only" : ""), "gap_check.mjs"),
    round_(F, "review", has("validation.md"), "The draft, to strike or correct (weakest sources first); contradictions to decide; high gaps and their questions; assumptions; high risks to accept by name"),
    step("Record the review and correct what it changed", has("validation.md"), "aidlc-stakeholder-validation", "Analyst", "Read-backs to people who are not here become messages to send", "brief_check.mjs --validation"),
    step("Requirements brief", has("requirements-brief.md"), "aidlc-requirements-brief", "Analyst", "", "brief_check.mjs"),
  ]);
  return out;
}

export function ideate(F, _lane) {
  const J = (...p) => os.path.join(F, ...$.arr(p));
  const note = S.read(J("construction", "design-note.md"));
  const rows = S.table_rows(S.section(note, "Decisions"), String.raw`^D-\d+$`);
  const status = (r) => $.lower($.strip($.get(r, "status", "")));
  const yes = (v) => $.in_($.lower($.strip(v)), $.tuple(["yes", "y", "true"]));
  const units = $.arr(S.units(F)).filter((u) => !$.in_(u, $.at(S.not_applicable(F), "units")));
  const lacks = (name) => units.filter((u) => !os.path.isfile(J("construction", u, name)));
  const no_adr = $.arr(rows).filter((r) => status(r) === "chosen" && $.T(yes($.get(r, "adr needed", ""))) && !$.T(re.search(String.raw`ADR-\d+`, $.get(r, "adr", "")))).map((r) => $.at(r, "id"));
  const designed = $.arr(os.walk(J("design"))).some(([, _, fs]) => $.T(fs));
  const ui = $.or(setting(F, "UI"), () => (designed ? "yes" : ""));
  let out = [
    step("List every open decision, with options and the critic's case", $.or($.and(rows, () => $.arr(rows).every((r) => status(r) !== "open")), () => $.in_("no open decision", $.lower(note))), "aidlc-design-decisions steps 1-3", "Architect", "One critic per decision, in parallel. None to make: write \"No open decision\" in the design note", "decisions_check.mjs"),
    round_(F, "decisions", ($.bool(note) && $.arr(rows).every((r) => $.in_(status(r), $.tuple(["chosen", "deferred"]))) && $.bool(ui)), "Every D-n: the recommendation, the critic's strongest point, what would make it wrong. Whether the feature has a UI. And, with defaults, what the design brief, architecture, contract and test strategy steps would ask"),
    step("Record the choices and their ADRs", $.or($.and(rows, () => ($.arr(rows).every((r) => $.in_(status(r), $.tuple(["chosen", "deferred"]))) && !(no_adr.length > 0))), () => $.and(note, () => !$.T(rows))), "aidlc-design-decisions steps 4-5, aidlc-adr-records", "Architect", (no_adr.length > 0 ? ("ADR missing for " + $.join(", ", no_adr)) : ""), "decisions_check.mjs"),
  ];
  if (ui !== "no") {
    $.append(out, step(("Design: brief, flows and screens, HTML, traceability" + ($.T(ui) ? "" : " (only when there is a UI)")), $.in_("Result: PASS", S.read(J("design", "traceability.md"))), "aidlc-design-brief, aidlc-screen-specs, aidlc-html-design, aidlc-design-traceability", "Designer", "With no design system, aidlc-visual-direction comes first and its choice is an extra round. So is a prototype that real users must try", "design_trace.mjs"));
    $.append(out, step(("Critique of the rendered screens" + ($.T(ui) ? "" : " (only when there is a UI)")), os.path.isfile(J("design", "critique.md")), "aidlc-design-critique", "Designer", "Fix what is measured or seen; leave opinions open for the G2 pack", "critique_check.mjs"));
  }
  const tier3 = $.arr(rows).filter((r) => $.T(yes($.get(r, "tier 3", "")))).map((r) => $.at(r, "id"));
  const parts = S.read(J("construction", "breakdown.md"));
  if ($.T(parts)) {
    // only a complex change has one
    $.append(out, step("Technical breakdown: components, seams, spikes, steps", S.table_rows(parts, String.raw`^STEP-\d+$`), "aidlc-technical-breakdown, aidlc-spike, aidlc-build-sequence", "Architect", "", "breakdown_check.mjs"));
  }
  $.append(out, step("Domain model and contract, per unit", $.or($.and(units, () => !$.T(lacks("domain-model.md"))), () => !(units.length > 0)), "aidlc-domain-api-design", "Architect", ("Architecture document and diagrams only when the system's shape changes; a change too complex to slice into tasks gets aidlc-technical-breakdown first" + (units.length > 0 ? `. To do: ${$.join(", ", lacks("domain-model.md"))}` : "")), "openapi_check.mjs"));
  if (tier3.length > 0 || os.path.isfile(J("construction", "threat-model.md"))) {
    $.append(out, step("Threat model", os.path.isfile(J("construction", "threat-model.md")), "aidlc-threat-model", "Architect", (tier3.length > 0 ? ("Tier 3: " + $.join(", ", tier3)) : ""), "threat_check.mjs"));
  }
  out = $.iadd(out, [
    step("Test plan", os.path.isfile(J("qa", "test-plan.md")), "aidlc-test-strategy", "QA"),
    step("Test cases", S.test_cases(F), "aidlc-test-case-design", "QA", "", "tc_check.mjs"),
    step("One spec per unit", !$.T(lacks("spec.md")), "aidlc-agent-spec", "Architect", (units.length > 0 ? ("To do: " + $.join(", ", lacks("spec.md"))) : ""), "spec_check.mjs"),
    step("Task breakdown", S.tasks(F), "aidlc-task-breakdown", "Architect", "", "tasks_check.mjs"),
  ]);
  return out;
}

/** The gate pack's FAIL rows, or None when it could not run. */
export function pack(F, gate) {
  const here = os.path.dirname(os.path.abspath(__file__));
  const p = subprocess.run([sys.executable, os.path.join(here, "aidlc_gate.mjs"), gate, "--root", F, "--format", "json"], { capture_output: true, text: true });
  try {
    return $.arr($.at(json.loads(p.stdout), "checks")).filter((r) => $.at(r, "result") === "FAIL").map((r) => `${$.str($.at(r, "check"))}: ${$.str($.at(r, "detail"))}`);
  } catch ($$e) {
    if ($.is_error($$e, $.ValueError, $.KeyError)) {
      return null;
    } else {
      throw $$e;
    }
  }
}

export function make_plan(F, gate_log) {
  let r, i;
  const ok = $.set($.arr(S.gates(F, gate_log)).filter((r) => $.startswith($.at(r, "decision"), "approved")).map((r) => $.at(r, "gate")));
  const lane = $.or(setting(F, "Lane"), () => "feature");
  const num = $.slice(os.path.basename(os.path.normpath(F)), null, 3);
  if ($.T(D.is_fast(F))) {
    return $.dict({ gate: null, state: "beyond", say: `This is a fast-lane page, with no run of its own. Type /aidlc-fast ${$.str(num)}` });
  }
  if ($.in_("G2", ok)) {
    return $.dict({ gate: null, state: "beyond", say: `G2 is approved. A run ends here: each ticket has its own two human steps. Type /aidlc-develop ${$.str(num)}` });
  }
  const gate = ($.in_("G1", ok) ? "G2" : "G1");
  const items = ((gate === "G2" ? ideate : analyze))(F, lane);
  const late = $.arr(waiting(F)).filter((r) => !$.in_($.at(r, "round"), $.arr(items).filter((i) => $.at(i, "kind") === "round").map((i) => $.at(i, "name"))));
  const out = $.dict({ gate: gate, lane: lane, done: $.arr(items).filter((i) => $.T($.at(i, "done"))).map((i) => $.at(i, "name")), now: [], stop: null, fix: [] });
  const open_round = $.first(items, (i) => ($.at(i, "kind") === "round" && $.T($.at(i, "waiting"))), (i) => i, null);
  if (late.length > 0 || $.T(open_round)) {
    r = (late.length > 0 ? $.at(late, 0) : $.first(waiting(F), (x) => ($.eq($.at(x, "round"), $.at(open_round, "name"))), (x) => x));
    $.update(out, { state: "waiting", stop: $.or(open_round, () => $.dict({ kind: "round", name: $.at(r, "round"), ask: $.get(r, "items", "") })), say: `Waiting for a person: round \`${$.str($.at(r, "round"))}\`, asked ${$.str($.get(r, "asked", "?"))} (${$.str($.get(r, "items", ""))})` });
    return out;
  }
  for (i of $.iter(items)) {
    if ($.T($.at(i, "done"))) {
      continue;
    }
    if ($.at(i, "kind") === "round") {
      $.put(out, "stop", i);
      break;
    }
    $.append($.at(out, "now"), i);
  }
  if ($.T($.at(out, "now")) || $.T($.at(out, "stop"))) {
    $.update(out, { state: "run", say: (`${$.str($.len($.at(out, "now")))} step(s) to run now, then ` + ($.T($.at(out, "stop")) ? `stop for round \`${$.str($.at($.at(out, "stop"), "name"))}\`` : `the ${gate} pack`)) });
    return out;
  }
  $.put(out, "fix", pack(F, gate));
  if ($.at(out, "fix") == null) {
    $.update(out, { state: "fix", fix: ["the gate pack could not run"], say: `Run aidlc_gate.mjs ${gate} by hand and read its error` });
  } else if ($.T($.at(out, "fix"))) {
    $.update(out, { state: "fix", say: `Every step is written; ${$.str($.len($.at(out, "fix")))} FAIL row(s) in the ${gate} pack to fix` });
  } else {
    $.update(out, { state: "ready", say: `${gate} is ready to present. A person types /aidlc-gate ${gate} ${$.str(num)}` });
  }
  const last = $.slice($.arr(S.gates(F, gate_log)).filter((r) => $.at(r, "gate") === gate), -1);
  if ($.T(last) && $.at($.at(last, 0), "decision") === "rejected") {
    $.put(out, "say", $.iadd($.at(out, "say"), `. It was rejected on ${$.str($.get($.at(last, 0), "date", "?"))} (${$.str($.or($.get($.at(last, 0), "notes"), () => $.or($.get($.at(last, 0), "evidence"), () => "no reason recorded")))}): say what changed since`));
  }
  return out;
}

export function show(F, p) {
  $.print(((`# Run plan: ${os.path.basename(os.path.normpath(F))}` + ($.T($.at(p, "gate")) ? `, to ${$.str($.at(p, "gate"))} (${$.str($.at(p, "lane"))} lane)` : "")) + "\n"));
  if ($.T($.get(p, "done"))) {
    $.print((("Done: " + $.join("; ", $.at(p, "done"))) + ".\n"));
  }
  if ($.T($.get(p, "now"))) {
    $.print(`Run now, in this order, without stopping between them:

| # | Step | Skill | Role | Then check | Note |
|---|---|---|---|---|---|`);
    for (const [n, i] of $.iter($.enumerate($.at(p, "now"), 1))) {
      $.print(`| ${$.str(n)} | ${$.str($.at(i, "name"))} | ${$.str($.at(i, "skill"))} | ${$.str($.at(i, "role"))} | ${$.str($.or($.at(i, "check"), () => "-"))} | ${$.str($.at(i, "note"))} |`);
    }
    $.print();
  }
  if ($.T($.get(p, "stop")) && $.at(p, "state") === "run") {
    $.print(`Then stop: round \`${$.str($.at($.at(p, "stop"), "name"))}\`. Ask, all at once: ${$.str($.at($.at(p, "stop"), "ask"))}.\n`);
  }
  for (const x of $.iter($.or($.get(p, "fix"), () => []))) {
    $.print("FIX:", x);
  }
  $.print("Result:", $.at(p, "say"));
}

export function main() {
  let p, items;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("action", { choices: ["plan", "asked", "answered"] });
  ap.add_argument("--root", { required: true, help: "feature folder, number (003) or name" });
  ap.add_argument("--round", { choices: ROUNDS });
  ap.add_argument("--items", { default: "", help: "asked: what the round holds, in a few words" });
  ap.add_argument("--by", { default: "", help: "answered: the person who answered" });
  ap.add_argument("--lane", { choices: ["feature", "small"], help: "plan: remember the size; small shortens Analyze" });
  ap.add_argument("--ui", { choices: ["yes", "no"], help: "plan: remember whether the feature has a UI" });
  ap.add_argument("--format", { default: "md", choices: ["md", "json"] });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg));
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  if (a.action === "plan") {
    for (const [name, value] of $.iter($.tuple([$.tuple(["Lane", a.lane]), $.tuple(["UI", a.ui])]))) {
      if ($.T(value)) {
        set_setting(F, name, value);
      }
    }
    p = make_plan(F, $.at($.at(cfg, "specs"), "gate_log"));
    ($.method(a, "format") === "json" ? $.print(json.dumps(p, { indent: 2 })) : show(F, p));
    return;
  }
  if (!$.T(a.round)) {
    sys.exit("name the --round");
  }
  const now = datetime.datetime.now().isoformat({ timespec: "minutes" });
  const text = $.or(S.read(log_path(F)), () => HEAD);
  const unanswered = $.arr(waiting(F)).filter((r) => $.eq($.at(r, "round"), a.round));
  if (a.action === "asked") {
    if (!$.strip($.method(a, "items"))) {
      sys.exit("say what the round holds: --items \"8 questions, CON-1\"");
    }
    if ($.T(waiting(F))) {
      sys.exit(`round \`${$.str($.at($.at(waiting(F), 0), "round"))}\` is still waiting for an answer: one round at a time`);
    }
    items = $.strip($.replace(re.sub(String.raw`\s+`, " ", $.method(a, "items")), "|", String.raw`\|`));
    S.write(log_path(F), ($.rstrip(text, "\n") + `\n| ${$.str(a.round)} | ${$.str(now)} | ${items} | | |\n`));
    $.print(`Round \`${$.str(a.round)}\` asked at ${$.str(now)}. Stop here and wait for the person.`);
    return;
  }
  const by = $.strip($.replace(re.sub(String.raw`\s+`, " ", a.by), "|", "/"));
  if (!by || $.startswith(by, "<") || $.T(D.is_ai(by))) {
    sys.exit("--by names the person who answered in the conversation (R4); an AI never answers a round");
  }
  if (!(unanswered.length > 0)) {
    sys.exit(`round \`${$.str(a.round)}\` is not waiting for an answer`);
  }
  S.write(log_path(F), re.sub(`(?m)^(\\| ${$.str(a.round)} \\| [^|]* \\| .*?) \\| \\| \\|$`, (m) => `${$.str(m.group(1))} | ${by} | ${$.str(now)} |`, text, { count: 1 }));
  $.print(`Round \`${$.str(a.round)}\` answered by ${by}. Write the answers into their files, then plan again.`);
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
