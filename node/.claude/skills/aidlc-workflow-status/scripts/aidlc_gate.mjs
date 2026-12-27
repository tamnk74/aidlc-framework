#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-workflow-status/scripts/aidlc_gate.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "./aidlc_rt.mjs";
import * as S from "./aidlc_specs.mjs";
import * as aidlc_config from "./aidlc_config.mjs";
import * as aidlc_develop from "./aidlc_develop.mjs";
import * as aidlc_launch from "./aidlc_launch.mjs";
import * as aidlc_trace from "./aidlc_trace.mjs";
const { argparse, concurrent, datetime, glob, json, os, re, subprocess, sys } = $.std;
const __file__ = $.file(import.meta.url);
const __doc__ = `Prepare the evidence pack for one gate: run that gate's checks and print them in one table.

Usage:
  aidlc_gate.mjs G2 --root aidlc/specs/NNN-slug [--scope "UOW-1"] [--base main] [--tests e2e services/orders]
                   [--allow-open-tasks] [--format md|json]
  aidlc_gate.mjs merge [--base origin/main] [--strict]   # what the features this branch touches still lack: in strict mode a
                                      # missing gate exits 1; --strict also fails on missing evidence, in either mode
  aidlc_gate.mjs all --root NNN        # every gate still open up to G4, in one page: only what needs attention
The feature may also stand beside the gate, in either order: aidlc_gate.mjs G4 001.
G3 without a ticket in --scope checks every finished task that no approved G3 row names, one row per check. A ticket that shares its
branch with others, or is merged already, is judged by its own commits.

G1 Requirements Signoff, G2 Spec Freeze, G3 Code Review, G4 Release Readiness, G5 Deployment Approval
(framework section 3). The pack lists each check as PASS, WARN or FAIL, then the open questions, the
conditions still open from earlier gates, who has to approve, and a gate row to fill in.

In the fast lane (a feature folder with change.md) one approval of the page covers G1 and G2: either pack checks the page and
prints both rows.

In strict mode (\`[gates] strict\` in aidlc/config.toml) an approval given in advance does not count: the gate after it fails
until a named person approves.

It never writes to gates.md. A PASS here is evidence; the approval is a named person saying so (R4).
Exit 1 when a check fails, so CI or a hook can stop on it.
`;

export const SKILLS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."));
export const NAMES = $.dict({
  G1: "Requirements Signoff", G2: "Spec Freeze", G3: "Code Review",
  G4: "Release Readiness", G5: "Deployment Approval",
});
export const APPROVERS = $.dict({
  G1: ["product_owner"], G2: ["architect", "product_owner", "qa_lead", "design_lead"],
  G3: [], G4: ["product_owner", "qa_lead"], G5: ["release_approver"],
});
export const PRIOR = $.dict({ G2: "G1", G3: "G2", G4: "G2", G5: "G4" });
export const UI_FILE = re.compile(String.raw`\.(tsx|jsx|vue|svelte|astro|html|css|scss|less)$`);
export class Pack {
  constructor() {
    const self = this;
    self.rows = [];
  }

  add(name, level, detail = "") {
    const self = this;
    $.append(self.rows, $.dict({ check: name, result: level, detail: detail }));
  }

  ok(name, passed, detail = "", warn = false) {
    const self = this;
    self.add(name, ($.T(passed) ? "PASS" : ($.T(warn) ? "WARN" : "FAIL")), detail);
  }

  /** Run another skill's checker. Its exit code decides; its last line is the detail. */
  run(name, skill, script, args, warn = false) {
    const self = this;
    let after, end, listed;
    const path = os.path.join(SKILLS, skill, "scripts", script);
    if (!os.path.isfile(path)) {
      return self.add(name, "WARN", `${$.str(skill)}/scripts/${$.str(script)} is not installed; do this check by hand`);
    }
    const p = subprocess.run($.plus([sys.executable, path], args), { capture_output: true, text: true });
    const lines = $.splitlines($.plus($.plus(p.stdout, "\n"), p.stderr)).filter((l) => $.strip(l)).map((l) => $.strip(l));
    const key = lines.filter((l) => $.T(re.match(String.raw`(?i)(result|proposed recommendation|.*\bcovered\b|.*blocker)`, l)));
    let detail = $.slice((key.length > 0 ? $.at(key, -1) : (lines.length > 0 ? $.at(lines, -1) : "")), null, 200);
    const first_fail = lines.filter((l) => $.startswith(l, "FAIL:"));
    if ($.in_("## Blockers", lines)) {
      // diff_guard.mjs lists them under a heading, which itself says nothing
      detail = ($.T(p.returncode) ? $.slice($.lstrip($.at(lines, $.plus($.index(lines, "## Blockers"), 1)), "- "), null, 200) : "no blockers");
    } else if ($.in_("## Failures", lines) && $.T(p.returncode)) {
      after = $.slice(lines, $.plus($.index(lines, "## Failures"), 1));
      end = $.first($.enumerate(after), ([i, l]) => ($.startswith(l, "#") || $.startswith(l, "Coverage:")), ([i, l]) => i, $.len(after));
      listed = $.arr($.slice(after, null, end)).filter((l) => $.startswith(l, "- "));
      detail = (listed.length > 0 ? $.slice(($.lstrip($.at(listed, 0), "- ") + ($.len(listed) > 1 ? ` (+${$.str(($.len(listed) - 1))} more)` : "")), null, 200) : detail);
    }
    const nothing = $.first(lines, (l) => ($.startswith(l, "Nothing to scan")), (l) => l, "");
    if ($.T(nothing) && $.eq(p.returncode, 0)) {
      return self.add(name, "WARN", $.slice(`\`${$.str(script)}\`: ${$.str(nothing)}`, null, 200));
    }
    if (!$.eq(p.returncode, 0) && first_fail.length > 0) {
      detail = $.slice($.plus($.at(first_fail, 0), ($.len(first_fail) > 1 ? ` (+${$.str(($.len(first_fail) - 1))} more)` : "")), null, 200);
    }
    if ($.eq(p.returncode, 0) && !(key.length > 0)) {
      detail = "clean";
    }
    self.add(name, ($.eq(p.returncode, 0) ? "PASS" : ($.T(warn) ? "WARN" : "FAIL")), `\`${$.str(script)}\`: ${$.str(detail)}`);
  }

}

export function approved(rows, gate) {
  return $.arr(rows).filter((r) => $.eq($.at(r, "gate"), gate) && $.startswith($.at(r, "decision"), "approved"));
}

/** Notes of approved-with-conditions rows. A later row clears one by naming it in its notes. */
export function open_conditions(rows) {
  let later;
  const out = [];
  for (const [i, r] of $.iter($.enumerate(rows))) {
    if ($.at(r, "decision") === "approved-with-conditions" && $.T($.get(r, "notes"))) {
      later = $.join(" ", $.arr($.slice(rows, $.plus(i, 1))).map((x) => $.get(x, "notes", "")));
      if (!$.T(re.search(`(?i)conditions? (of|from) ${$.str($.at(r, "gate"))}[^.|]*(met|cleared|closed)`, later))) {
        $.append(out, `${$.str($.at(r, "gate"))} ${$.str($.get(r, "date", ""))}: ${$.str($.at(r, "notes"))}`);
      }
    }
  }
  return out;
}

export function g1(p, F, a) {
  const [st, req, un] = [S.stories(F), S.requirements(F), S.units(F)];
  const J = (...x) => os.path.join(F, "inception", ...$.arr(x));
  p.ok("Requirements written", $.bool(req), `${$.str($.sum($.arr(req).map((k) => $.startswith(k, "FR"))))} FR, ${$.str($.sum($.arr(req).map((k) => $.startswith(k, "NFR"))))} NFR`);
  const no_ac = $.arr($.items(st)).filter(([s, d]) => !$.T($.at(d, "acs"))).map(([s, d]) => s);
  p.ok("Every story has acceptance criteria", ($.bool(st) && !(no_ac.length > 0)), (`${$.str($.len(st))} stories, ${$.str($.sum($.arr($.values(st)).map((d) => $.len($.at(d, "acs")))))} criteria` + (no_ac.length > 0 ? `; none in ${$.join(", ", no_ac)}` : "")));
  const loose = $.arr($.values(st)).flatMap((d) => $.arr($.items($.at(d, "acs"))).filter(([ac, t]) => !$.T(re.search(String.raw`(?i)\bgiven\b.*\bwhen\b.*\bthen\b`, t))).map(([ac, t]) => ac));
  p.ok("Criteria are Given / When / Then", !(loose.length > 0), (loose.length > 0 ? `not in that form: ${$.join(", ", $.slice(loose, null, 8))}` : ""), true);
  p.ok("Units of work defined", $.bool(un), `${$.str($.len(un))} units`);
  const open_a = S.unvalidated(F);
  if ($.T(open_a)) {
    $.add(p, "Assumptions confirmed", "MANUAL", `${$.str($.len(open_a))} nobody has confirmed: ${$.join(", ", $.slice(open_a, null, 12))}${($.len(open_a) > 12 ? " ..." : "")}. Read them out: approving G1 accepts them, or names the ones to change`);
  }
  for (const l of $.iter($.at(aidlc_trace.build(F), "links"))) {
    if ($.in_($.at(l, "link"), $.tuple(["FR → story", "story → unit"]))) {
      p.ok(`Traceability: ${$.str($.at(l, "link"))}`, $.eq($.at(l, "pct"), 100), `${$.str($.at(l, "done"))}/${$.str($.at(l, "total"))}`, true);
    }
  }
  const nfr_free = $.arr(req).filter((k) => $.startswith(k, "NFR") && !($.arr($.values(un)).some((d) => $.in_(k, $.at(d, "nfrs")))) && !($.arr($.values(st)).some((d) => $.in_(k, $.at(d, "traces")))));
  p.ok("Every NFR lands on a unit or story", !(nfr_free.length > 0), $.join(", ", nfr_free), true);
  const vague = $.arr($.items(req)).filter(([k, d]) => $.startswith(k, "NFR") && !$.T(re.search(String.raw`\d`, $.at(d, "text")))).map(([k, d]) => k);
  p.ok("NFRs carry a number or a check", !(vague.length > 0), (vague.length > 0 ? `no number in: ${$.join(", ", vague)}` : ""), true);
  const oq = S.open_questions(F);
  p.ok("Open questions closed or accepted", !$.T(oq), `${$.str($.len(oq))} open (listed below)`, true);
  p.ok("Intent recorded", os.path.isfile(J("intent.md")), "inception/intent.md", true);
  if (os.path.isfile(J("sources.md"))) {
    p.run("Sources classified, cited and used", "aidlc-requirements-extraction", "source_check.mjs", ["--root", F]);
  }
  if ($.T(S.risks(F))) {
    p.run("Risks owned and mitigated", "aidlc-risk-identification", "risk_check.mjs", ["--root", F]);
  } else {
    p.ok("Risk register written", false, "no RK-nn rows in requirements.md (aidlc-risk-identification)", true);
  }
  if (os.path.isfile(J("gap-analysis.md"))) {
    p.run("Gaps routed, IDs resolve, ambiguity", "aidlc-gap-analysis", "gap_check.mjs", ["--root", F]);
  } else {
    p.ok("Gap analysis done", false, "no inception/gap-analysis.md (aidlc-gap-analysis)", true);
  }
  if (os.path.isfile(J("requirements-brief.md"))) {
    p.run("Requirements brief complete; validation recorded", "aidlc-requirements-brief", "brief_check.mjs", ["--root", F]);
  } else {
    p.ok("Requirements brief written", false, "no inception/requirements-brief.md (aidlc-requirements-brief)", true);
  }
}

export function g2(p, F, a) {
  let waiting, f, u, untraced, ui;
  const J = (...x) => os.path.join(F, ...$.arr(x));
  const [stories, reqs] = [J("inception", "user-stories.md"), J("inception", "requirements.md")];
  const arch = $.arr($.tuple(["architecture.md", "design-note.md"])).filter((f) => os.path.isfile(J("construction", f)));
  p.ok("Architecture written", $.bool(arch), ("construction/" + (arch.length > 0 ? $.join(" + ", arch) : "architecture.md or design-note.md (a design note is enough when the system's shape does not change)")));
  if (os.path.isfile(J("construction", "design-note.md"))) {
    p.run("Design decisions chosen, challenged, recorded", "aidlc-design-decisions", "decisions_check.mjs", ["--root", F]);
  } else {
    $.add(p, "Design decisions chosen, challenged, recorded", "WARN", "no construction/design-note.md; run aidlc-design-decisions (/aidlc-decisions)");
  }
  if (os.path.isfile(J("construction", "diagrams.md"))) {
    p.run("Diagrams name only what exists or is new", "aidlc-diagrams", "diagram_check.mjs", [J("construction", "diagrams.md"), "--root", F]);
  }
  if (os.path.isfile(J("construction", "breakdown.md"))) {
    p.run("Technical breakdown: owners, seams and steps hold together", "aidlc-technical-breakdown", "breakdown_check.mjs", ["--root", F]);
  }
  if (os.path.isfile(J("construction", "spikes.md"))) {
    p.run("Spikes answered with evidence", "aidlc-spike", "spike_check.mjs", ["--root", F]);
    waiting = $.arr(S.table_rows(S.read(J("construction", "spikes.md")), String.raw`^SPK-\d+$`)).filter((r) => $.in_($.lower($.strip($.get(r, "status", ""))), $.tuple(["planned", "running"]))).map((r) => $.get(r, "id", "?"));
    p.ok("No spike still open", !(waiting.length > 0), (waiting.length > 0 ? `${$.join(", ", waiting)}: answer or drop it, or leave what it blocks out of this freeze` : ""), true);
  }
  const adr = aidlc_config.adr_dir(F);
  const proposed = (os.path.isdir(adr) ? $.sorted(os.listdir(adr)).filter((f) => $.isdigit($.slice(f, null, 4)) && $.T(re.search(String.raw`(?mi)^Status:\s*proposed`, S.read(os.path.join(adr, f))))).map((f) => $.slice(f, null, 4)) : []);
  // The ADR log is shared: this gate accepts the ones this feature cites, not another feature's.
  const cited = $.set(glob.glob(J("**", "*.md"), { recursive: true }).flatMap((f) => $.arr(S.ids("adr", S.read(f))).map((i) => $.slice(i, 4))));
  const mine = proposed.filter((n) => $.in_(n, cited));
  p.ok("No ADR of this feature still proposed", !(mine.length > 0), (mine.length > 0 ? ("proposed: " + $.join(", ", mine.map((n) => $.plus("ADR-", n)))) : ""), true);
  const un = S.units(F);
  const missing = $.arr(un).filter((u) => !os.path.isfile(J("construction", u, "domain-model.md")));
  p.ok("Every unit has a design", !(missing.length > 0), (missing.length > 0 ? `no domain model for ${$.join(", ", missing)}` : `${$.str($.len(un))} units`), true);
  for (f of $.iter($.sorted(glob.glob(J("construction", "*", "openapi.y*ml"))))) {
    p.run(`Contract ${os.path.relpath(f, J("construction"))}`, "aidlc-domain-api-design", "openapi_check.mjs", [f, "--stories", stories]);
    for (const skill of $.iter($.get($.get(aidlc_config.load(), "contract", $.dict()), "checks", []))) {
      // a profile's own contract rules
      if (os.path.isfile(os.path.join(SKILLS, skill, "scripts", "contract_check.mjs"))) {
        p.run(`${$.str(skill)} ${os.path.relpath(f, J("construction"))}`, skill, "contract_check.mjs", [f]);
      }
    }
  }
  const scoped = $.or(S.ids("uow", $.or(a.scope, () => "")), () => $.list(un));
  for (u of $.iter(scoped)) {
    if (os.path.isfile(J("construction", u, "spec.md"))) {
      p.run(`Spec ${$.str(u)} buildable without a conversation`, "aidlc-agent-spec", "spec_check.mjs", ["--root", F, "--unit", u]);
    } else {
      $.add(p, `Spec ${$.str(u)} buildable without a conversation`, "WARN", `no construction/${$.str(u)}/spec.md; run aidlc-agent-spec (/aidlc-spec)`);
    }
  }
  const protos = glob.glob(J("construction", "*", "*.proto"));
  if (protos.length > 0) {
    untraced = $.arr(S.operations(F)).filter((o) => $.endswith($.at(o, "file"), ".proto") && !$.T($.at(o, "stories"))).map((o) => $.at(o, "id"));
    p.ok(`gRPC contracts name their stories (${$.str($.len(protos))} .proto)`, !(untraced.length > 0), (untraced.length > 0 ? `no story for: ${$.join(", ", $.slice(untraced, null, 10))}` : ""), true);
  }
  if (os.path.isdir(J("design")) && $.T(os.listdir(J("design")))) {
    p.run("Design traceability", "aidlc-design-traceability", "design_trace.mjs", ["--root", F]);  // the file may be older than the design
    if (os.path.isfile(J("design", "visual-direction.md"))) {
      p.run("Visual direction chosen by a person, contrast checked", "aidlc-visual-direction", "direction_check.mjs", ["--root", F]);
    }
    if (os.path.isfile(J("design", "critique.md"))) {
      p.run("Design critique: nothing serious left undecided", "aidlc-design-critique", "critique_check.mjs", ["--root", F]);
    } else {
      $.add(p, "Design critique: nothing serious left undecided", "WARN", "no design/critique.md; run aidlc-design-critique (/aidlc-critique)");
    }
  } else {
    ui = $.arr(scoped).flatMap((u) => $.arr(aidlc_develop.files_table(aidlc_develop.h2(S.read(J("construction", u, "spec.md")), "Files"))).filter((f) => $.T($.search(UI_FILE, f)) && !$.T(aidlc_develop.is_test(f))));
    $.add(p, "Design traceability", (ui.length > 0 ? "WARN" : "N/A"), (ui.length > 0 ? `no design/ folder, but the spec changes screens (${$.join(", ", $.slice(ui, null, 3))}): design them, or have the design lead say none is needed` : "no design/ folder and no screen in the specs"));
  }
  for (const d of $.iter($.sorted(glob.glob(J("design", "prototypes", "P-*"))))) {
    if (os.path.isdir(d)) {
      p.run(`Prototype ${os.path.basename(d)}`, "aidlc-prototype", "prototype_check.mjs", [d, "--root", F]);
    }
  }
  p.ok("Test plan written", os.path.isfile(J("qa", "test-plan.md")), "qa/test-plan.md");
  if (os.path.isfile(J("qa", "test-cases.md"))) {
    p.run("Test cases cover every criterion", "aidlc-test-case-design", "tc_check.mjs", [J("qa", "test-cases.md"), "--stories", stories, "--requirements", reqs]);
  } else {
    $.add(p, "Test cases cover every criterion", "FAIL", "qa/test-cases.md is missing");
  }
  if (os.path.isfile(J("construction", "tasks.md"))) {
    p.run("Task breakdown", "aidlc-task-breakdown", "tasks_check.mjs", [J("construction", "tasks.md"), "--stories", stories, "--requirements", reqs]);
  } else {
    $.add(p, "Task breakdown", "FAIL", "construction/tasks.md is missing");
  }
  if (os.path.isfile(J("construction", "threat-model.md"))) {
    p.run("Threat model", "aidlc-threat-model", "threat_check.mjs", ["--root", F]);
  } else {
    $.add(p, "Threat model", "WARN", "no construction/threat-model.md; run aidlc-threat-model or say why none is needed");
  }
  const tr = aidlc_trace.build(F);
  p.ok("End-to-end trace has no Must gap", ($.bool(S.stories(F)) && !$.T($.at(tr, "must_gaps"))), (!$.T(S.stories(F)) ? "no stories, so nothing to trace" : ($.join(", ", $.slice($.at(tr, "must_gaps"), null, 10)) || $.join("; ", $.arr($.at(tr, "links")).map((l) => `${$.str($.at(l, "link"))} ${$.str($.at(l, "pct"))}%`)))));
}

export function fast_page(p, F, a) {
  p.run("One page: complete, small, Tier 1-2", "aidlc-fast-lane", "change_check.mjs", ["--root", F]);
}

/** The Phase 3 checks of one ticket: (rows, the ticket's own change). */
export function ticket_checks(F, tid, a, base, fast) {
  const [p, root, tk, args] = [new Pack(), ["--root", os.path.basename(os.path.normpath(F))], ["--ticket", tid], ["--base", base]];
  const own = ($.T(aidlc_develop.is_git(a._repo)) ? aidlc_develop.ticket_change(a._repo, base, F, tid, aidlc_config.load()) : null);
  if ($.T(fast)) {
    p.run("Page approved before the code, unchanged since; diff inside it", "aidlc-fast-lane", "change_check.mjs", $.plus($.plus(root, ["--require-approved"]), args));
  }
  if (own != null) {
    p.ok("There is a change to review", $.bool($.at(own, "how")), $.or($.at(own, "how"), () => aidlc_develop.nothing_to_review(F, tid, base)));
  }
  if ($.T(fast)) {

  } else if (os.path.isfile(aidlc_develop.ticket_path(F, tid))) {
    p.run("Ticket contract", "aidlc-ticket-contract", "ticket_check.mjs", $.plus(root, tk));
  } else {
    $.add(p, "Ticket contract", "WARN", `no construction/tickets/${$.str(tid)}.md (aidlc-ticket-contract); light lanes may skip it`);
  }
  if (!$.T(fast)) {
    p.run("Plan approved by a person before the code", "aidlc-task-plan", "plan_check.mjs", $.plus($.plus($.plus(root, tk), ["--require-approved"]), args));
  }
  p.run("Tests first, at each criterion's level", "aidlc-tdd-acceptance", "test_first.mjs", $.plus($.plus(["check"], root), tk));
  if (own == null || $.T($.at(own, "how"))) {
    // with nothing to review these say so once more each
    p.run("Small batch: size cap, task and model trailers", "aidlc-agent-run", "batch_check.mjs", $.plus($.plus(root, tk), args));
    if (os.path.isfile(os.path.join(F, "construction", "reviews", `${$.str(tid)}.md`))) {
      p.run("Review at the risk tier", "aidlc-tier-review", "tier_check.mjs", $.plus($.plus($.plus(root, tk), args), ["--review"]));
    } else {
      p.run("Risk tier of the change", "aidlc-tier-review", "tier_check.mjs", $.plus($.plus(root, tk), args));
      $.add(p, "Review record at the tier", "MANUAL", `construction/reviews/${$.str(tid)}.md: a person who did not write it ticks the checklist (R6)`);
    }
    p.run("Mutation gate on critical modules", "aidlc-mutation-gate", "mutation_check.mjs", $.plus($.plus($.plus(root, tk), args), ["--verify"]));
  }
  return $.tuple([p.rows, own]);
}

/** The finished tasks that no approved G3 row names. */
export function unreviewed(F, rows) {
  const named = $.join(" ", $.arr(approved(rows, "G3")).map((r) => $.get(r, "scope", "")));
  return $.arr(S.tasks(F)).filter((t) => $.at(t, "status") === "done" && !$.T(re.search(`\\b${$.str($.at(t, "id"))}\\b`, named))).map((t) => $.at(t, "id"));
}

/** One row per check for several tickets: the worst result, and which tickets have it. */
export function merge_rows(found) {
  let r, worst, who, first, detail;
  const [order, out] = [$.tuple(["FAIL", "WARN", "MANUAL", "PASS", "N/A"]), $.dict()];
  for (const [tid, rows] of $.iter(found)) {
    for (r of $.iter(rows)) {
      $.append($.setdefault(out, $.at(r, "check"), []), $.tuple([tid, r]));
    }
  }
  const merged = [];
  for (const [check, got] of $.iter($.items(out))) {
    worst = $.min($.arr(got).map(([_, r]) => $.at(r, "result")), { key: $.method(order, "index") });
    who = $.arr(got).filter(([t, r]) => $.eq($.at(r, "result"), worst)).map(([t, r]) => t);
    first = $.first(got, ([_, r]) => ($.eq($.at(r, "result"), worst)), ([_, r]) => $.at(r, "detail"));
    detail = (worst === "PASS" ? `all ${$.str($.len(got))} tickets` : `${$.str($.len(who))} of ${$.str($.len(found))} (${$.join(", ", $.slice(who, null, 8))}${($.len(who) > 8 ? ", ..." : "")}), e.g. ${$.str($.at(who, 0))}: ${$.str(first)}`);
    $.append(merged, $.dict({ check: check, result: worst, detail: $.slice(detail, null, 320) }));
  }
  return merged;
}

export function g3(p, F, a) {
  let rows, change, pool, found, pr;
  const cfg = aidlc_config.load();
  let base = $.or(a.base, () => $.get($.get(cfg, "project", $.dict()), "default_branch", "main"));
  const tid = aidlc_develop.task_from_scope(F, a.scope);
  const fast = aidlc_develop.is_fast(F);
  const git_here = aidlc_develop.is_git(a._repo);
  const ref = ($.T(git_here) ? aidlc_develop.base_ref(a._repo, base) : base);
  if ($.T(git_here) && !$.T(ref)) {
    $.add(p, "The change can be compared with its base", "FAIL", `no commit named ${$.str(base)} or origin/${$.str(base)} here, so nothing about the change was checked: fetch it, or pass --base <ref>`);
    return;
  }
  base = ref;  // a fresh clone may know only origin/main
  let [todo, own] = [[], []];
  if ($.T(tid)) {
    [rows, change] = $.unpack(ticket_checks(F, tid, a, base, fast), 2);
    p.rows = $.iadd(p.rows, $.arr(rows).map((r) => $.dict([...$.items(r), ["check", ($.at(r, "check") === "Ticket contract" ? `${$.str($.at(r, "check"))} (${$.str(tid)})` : $.at(r, "check"))]])));
    own = ($.T(change) ? [change] : []);
  } else {
    // No ticket named: every finished task that nobody has reviewed yet, on one page.
    todo = unreviewed(F, S.gates(F, $.at($.at(cfg, "specs"), "gate_log")));
    if ($.T(todo)) {
      const $$1 = concurrent.futures.ThreadPoolExecutor({ max_workers: 4 });
      pool = $.enter($$1);
      try {
        found = $.list(pool.map((t) => ticket_checks(F, t, a, base, fast), todo));
      } finally {
        $.exit($$1);
      }
      $.add(p, "Finished tasks without a review", "WARN", `${$.join(", ", todo)}: a G3 row names each task it approves in its scope`);
      p.rows = $.iadd(p.rows, merge_rows($.arr($.zip(todo, found)).map(([t, [rows, _]]) => $.tuple([t, rows]))));
      own = found.filter(([_, c]) => $.T(c)).map(([_, c]) => c);
    } else {
      $.add(p, "Ticket, plan, tests first, batch, tier, mutation", "WARN", "no finished task is waiting for a review: name the ticket in --scope (e.g. 'T-003, PR #42') to run the Phase 3 checks on one");
    }
  }
  const merged = $.list($.fromkeys(own.filter((o) => $.T($.at(o, "merged"))).flatMap((o) => $.arr($.at(o, "commits")).map((c) => $.at(c, "sha")))));
  p.run("Diff guard (secrets, debug code, conflict markers)", "aidlc-code-review", "diff_guard.mjs", $.plus(["--repo", a._repo, "--base", base], (merged.length > 0 ? ["--commits", ...$.arr(merged)] : [])));
  const files = $.bitor($.set(own.flatMap((o) => $.list($.at(o, "files")))), ($.T(git_here) ? $.set(aidlc_develop.changed(a._repo, base)) : $.set()));
  const ui = $.sorted($.arr(files).filter((f) => $.endswith($.lower(f), aidlc_develop.UI_FILES) && os.path.isfile(os.path.join(a._repo, f))));
  if (ui.length > 0) {
    p.run("UI code: names, labels, focus, motion", "aidlc-ui-quality", "ui_check.mjs", (merged.length > 0 ? ui.map((f) => os.path.join(a._repo, f)) : ["--base", base]), true);
  }
  const tests = $.or(a.tests, () => $.arr(aidlc_develop.test_folders(a._repo)).map((d) => os.path.join(a._repo, d)));
  if ($.T(fast)) {

  } else if ($.T(tests)) {
    // All folders together: a criterion is often proven in another component than the one that changed most
    p.run("Criteria have tests in code", "aidlc-tdd-acceptance", "ac_test_coverage.mjs", ["--stories", os.path.join(F, "inception", "user-stories.md"), "--tests", ...$.arr(tests)], true);
  } else {
    $.add(p, "Criteria have tests in code", "WARN", "no test file is tracked in this repository; pass --tests with every folder that holds this change's tests");
  }
  const doing = $.arr(S.tasks(F)).filter((t) => $.at(t, "status") === "in-progress").map((t) => $.at(t, "id"));
  p.ok("The change names its task", $.bool($.or(tid, () => $.or(doing, () => $.or(a.scope, () => todo)))), (doing.length > 0 ? `in progress: ${$.join(", ", doing)}` : ($.T(a.scope) ? `scope: ${$.str(a.scope)}` : $.or(tid, () => ($.T(todo) ? ("finished, not reviewed: " + $.join(", ", todo)) : "no task is in progress; say which task or defect this change serves (R12)")))), true);
  $.add(p, "Reviewer sub-agent report", "MANUAL", "aidlc-code-review dispatches aidlc-reviewer-agent; attach its findings");
  $.add(p, "Project checks (build, tests, lint, CI)", "MANUAL", "paste the results; this script does not run them");
  if (aidlc_develop.review_source(a._repo, base, cfg) === "pull_request") {
    pr = re.search(String.raw`(?i)\bPR\s*#?(\d+)|#(\d+)`, $.or(a.scope, () => ""));
    p.run("Approved on the pull request by someone who did not write it", "aidlc-tier-review", "pr_review_check.mjs", $.plus(["--base", base], ($.T(pr) ? ["--pr", $.or(pr.group(1), () => pr.group(2))] : [])));
  } else {
    $.add(p, "Human reviewer is not the author", "MANUAL", "rule R6. `Reviewed by:` is typed text, which no script can verify; a team sets [review] source = \"pull_request\"");
  }
}

export function launch_args(a) {
  return $.plus(["--root", a._F], ($.T(a.base) ? ["--base", a.base] : []));
}

export const NOT_CODE = re.compile(String.raw`^(aidlc|docs|\.claude)/|\.md$`);
/** (ok, detail): were the latest results taken from the code this checkout has? The build cell starts with a commit. */
export function results_match_code(F) {
  const rows = $.values(S.results(F));
  if (!$.T(rows)) {
    return $.tuple([false, "no results"]);
  }
  const build = $.get($.max(rows, { key: (r) => $.get(r, "date", "") }), "build", "");
  const m = re.search(String.raw`\b[0-9a-f]{7,40}\b`, build);
  if (!$.T(m)) {
    return $.tuple([false, `the build '${$.str(build)}' names no commit`]);
  }
  const git = (...x) => subprocess.run(["git", "-C", F, ...$.arr(x)], { capture_output: true, text: true });
  if ($.T(git("merge-base", "--is-ancestor", m.group(0), "HEAD").returncode)) {
    return $.tuple([false, `build ${$.str(build)} is not in this branch's history (rebased?): run the tests again`]);
  }
  if ($.in_("uncommitted", build)) {
    return $.tuple([false, `build ${$.str(build)}: tested before the commit; confirm the commit holds the same code`]);
  }
  const since = $.splitlines(git("diff", "--name-only", "--no-relative", m.group(0), "HEAD").stdout).filter((f) => !$.T($.search(NOT_CODE, f)));
  return $.tuple([!(since.length > 0), (since.length > 0 ? `${$.str($.len(since))} code file(s) changed since build ${$.str(build)}` : `build ${$.str(build)}`)]);
}

export function g4(p, F, a) {
  let dr, mism;
  const J = (...x) => os.path.join(F, ...$.arr(x));
  a._F = F;
  if ($.T(aidlc_develop.is_git(a._repo))) {
    p.run("Release candidate: merged, reviewed at tier, flags and rollbacks", "aidlc-release-candidate", "release_manifest.mjs", $.plus(["check"], launch_args(a)));
    p.run("Full suite green on this RC, mutation re-checked, gaps closed", "aidlc-release-assurance", "assurance_check.mjs", launch_args(a));
  }
  if ($.T(a.allow_open_tasks)) {
    $.add(p, "Nothing let through by a flag", "WARN", "run with --allow-open-tasks: open tasks do not fail this pack. Name them to the approver");
  }
  p.run("Exit criteria", "aidlc-release-readiness", "release_gate.mjs", $.plus(["--root", F], ($.T(a.allow_open_tasks) ? ["--allow-open-tasks"] : [])));
  const rr = S.read(J("qa", "release-readiness.md"));
  const m = re.search(String.raw`Recommendation:\s*(GO(?: with accepted risks)?|NO-GO)`, rr);
  p.ok("QA recommendation written", ($.bool(m) && !$.startswith(m.group(1), "NO")), ($.T(m) ? m.group(1) : "qa/release-readiness.md has none"));
  if (os.path.isdir(J("design")) && $.T(os.listdir(J("design")))) {
    dr = S.read(J("qa", "design-review.md"));
    mism = $.len(re.findall(String.raw`\|\s*MISMATCH\s*\|`, dr));
    p.ok("Design review of the build", ($.bool(dr) && !mism), ($.T(dr) ? `${$.str(mism)} MISMATCH row(s)` : "qa/design-review.md is missing"), $.bool(dr));
  }
  const have = $.arr($.tuple(["results.csv", "release-readiness.md"])).map((x) => os.path.isfile(J("qa", x)));
  const [res_t, rr_t] = $.unpack($.arr($.tuple([J("qa", "results.csv"), J("qa", "release-readiness.md")])).map((x) => (os.path.isfile(x) ? os.path.getmtime(x) : 0)), 2);
  p.ok("Readiness report is newer than the results", ($.all(have) && $.ge(rr_t, $.minus(res_t, 1))), (!$.all(have) ? "nothing to compare: qa/results.csv or qa/release-readiness.md is missing" : ($.ge(rr_t, $.minus(res_t, 1)) ? "" : "results changed after the report")), true);
  p.ok(...$.place(["Results are from this code", ...$.arr(results_match_code(F))], { 3: true }));
  const accepted = $.arr(S.defects(F)).filter((d) => $.at(d, "status") === "accepted").map((d) => $.at(d, "id"));
  if (accepted.length > 0) {
    $.add(p, "Accepted defects have a named owner", "MANUAL", ($.join(", ", accepted) + ": check each names who accepted it (R4)"));
  }
}

export function g5(p, F, a) {
  let base, rc, v;
  const J = (...x) => os.path.join(F, ...$.arr(x));
  a._F = F;
  if ($.T(aidlc_develop.is_git(a._repo))) {
    base = $.or(a.base, () => aidlc_launch.default_base(a._repo, aidlc_config.load()));
    p.run("Pipeline least-privilege, changes read by a person", "aidlc-pipeline-change", "pipeline_check.mjs", ["--root", F, "--base", base]);
    p.run("Data steps labelled, irreversible ones decided", "aidlc-state-migration", "migration_check.mjs", launch_args(a));
    p.run("Rollback rehearsed on this RC", "aidlc-deployment-plan", "rollback_rehearse.mjs", $.plus(launch_args(a), ["--verify"]));
    rc = aidlc_launch.sha(a._repo, "HEAD");
    v = aidlc_launch.read_json(aidlc_launch.release_dir(F, "validation-preview.json"));
    p.ok("Preview ring validated (smoke.mjs --ring preview)", ($.bool(v) && $.and($.get(v, "passed"), () => $.eq($.get(v, "rc"), rc))), ($.T(v) && $.T($.get(v, "passed")) && $.eq($.get(v, "rc"), rc) ? "passed on this RC" : ($.T(v) ? "for another commit" : "no record: /aidlc-smoke <url> <NNN> preview")), true);
  }
  p.run("Pre-deploy check", "aidlc-deployment-plan", "predeploy_check.mjs", $.plus(["--root", F], ($.T(a.allow_open_tasks) ? ["--allow-open-tasks"] : [])));
  const plan = S.read(J("operations", "deployment-plan.md"));
  p.ok("Deployment plan has a rollback", $.bool(re.search("(?i)rollback|roll back|roll-forward", plan)), "operations/deployment-plan.md");
  const rb = S.runbooks(F);
  p.ok("Runbooks written", $.bool(rb), `${$.str($.len(rb))} runbook(s)`, true);
  p.ok("Observability plan written", os.path.isfile(J("operations", "observability.md")), "operations/observability.md", true);
  const high = $.arr(S.threats(F)).filter((t) => $.lower($.get(t, "status", "")) === "open" && $.lower($.get(t, "risk", "")) === "high").map((t) => $.get(t, "id", ""));
  p.ok("No open High threat", !(high.length > 0), $.join(", ", high), false);
  const envs = $.arr($.get(aidlc_config.load(), "environments", [])).filter((e) => $.T($.get(e, "ai_may_deploy")));
  p.ok("The AI does not deploy (R9)", !(envs.length > 0), (envs.length > 0 ? ("ai_may_deploy is true for: " + $.join(", ", envs.map((e) => $.at(e, "name")))) : "a person runs the deploy command after approval"));
}

/** The finished evidence pack of one gate. */
export function build(gate, F, a, rows) {
  let got;
  a._repo = $.or($.getattr(a, "_repo", null), () => $.get(aidlc_config.load(), "_repo_root", "."));
  const fast = $.and(aidlc_develop.is_fast(F), () => $.in_(gate, $.tuple(["G1", "G2"])));  // one page, one approval for both
  const [p, prior] = [new Pack(), ($.T(fast) ? null : $.get(PRIOR, gate))];
  let early = $.arr(rows).filter((r) => $.eq($.at(r, "decision"), S.IN_ADVANCE));  // strict mode is on: they do not count
  if ($.T(prior)) {
    got = approved(rows, prior);
    p.ok(`${$.str(prior)} ${$.str($.at(NAMES, prior))} approved`, $.bool(got), ($.T(got) ? `${$.str($.get($.at(got, -1), "date", ""))} by ${$.str($.get($.at(got, -1), "approver", "?"))}` : ($.arr(early).some((r) => $.eq($.at(r, "gate"), prior)) ? S.why_not(rows, prior) : `no approved ${$.str(prior)} row in the gate log`)));
  }
  if ($.arr(early).some((r) => $.eq($.at(r, "gate"), gate))) {
    $.add(p, "Approved in advance", "MANUAL", `${$.str(S.why_not(rows, gate))} below`);
  }
  let unread = $.sorted($.set($.arr(S.unread(rows)).filter((r) => $.lt($.at(r, "gate"), gate)).map((r) => $.at(r, "gate"))));
  if ($.T(early)) {
    unread = unread.filter((g) => !$.eq(g, prior));  // that one has its own row
    if (unread.length > 0) {
      $.add(p, READ, "FAIL", `${$.join(", ", unread)} approved in advance, which strict mode does not accept: a named person decides on them first`);
    }
  } else if (unread.length > 0) {
    $.add(p, READ, "WARN", `${$.join(", ", unread)} approved by delegation: no person read it. Whoever approves ${$.str(gate)} is the first to see what they cover: show it to them`);
  }
  (($.T(fast) ? fast_page : $.at($.dict({ G1: g1, G2: g2, G3: g3, G4: g4, G5: g5 }), gate)))(p, F, a);
  if ($.in_(gate, $.tuple(["G1", "G2"]))) {
    early = aidlc_develop.built_early(F, aidlc_config.load());
    if ($.T(early) && !$.T(approved(rows, gate))) {
      $.add(p, "Decided before the build (R1)", "WARN", `${$.str(early)}: it is already built. Say so when presenting, and note it in the row`);
    }
  }
  return p;
}

export const READ = "Earlier gates read by a person";
export const ONE_PERSON = "one named person, for G1 and G2 together";
/** The two rows of a fast-lane page. They carry the page's fingerprint, so a later edit voids the approval. */
export function fast_rows(F) {
  const page = subprocess.run([sys.executable, os.path.join(SKILLS, "aidlc-fast-lane", "scripts", "change_check.mjs"), "--root", F], { capture_output: true, text: true });
  const mark = $.at($.or(re.search("page [0-9a-f]{12}", page.stdout), () => ["page ?"]), 0);
  return $.arr($.tuple(["G1", "G2"])).map((g) => `| ${$.str(g)} | ${$.str(datetime.date.today().isoformat())} | <approved / approved-with-conditions / rejected> | <name (role)> | fast lane, T-001 | change.md, ${$.str(mark)} | <conditions> |`);
}

export function approvers(gate, people) {
  return $.or($.arr($.at(APPROVERS, gate)).map((k) => ($.replace(k, "_", " ") + ($.T($.get(people, k)) ? ` (${$.str($.at(people, k))})` : ""))), () => ["a developer who did not write the change"]);
}

export function gate_row(gate, scope, notes = "<conditions, accepted risks>") {
  return `| ${$.str(gate)} | ${$.str(datetime.date.today().isoformat())} | <approved / approved-with-conditions / rejected> | <name (role)> | ${$.str($.or(scope, () => "<scope>"))} | <evidence from the table above> | ${$.str(notes)} |`;
}

/** One page for a feature that reached the end with its gates still open. Each gate stays its own decision:
 * a person may approve the first and reject the second. G5 is left out: it needs a release and a build. */
export function every_open_gate(F, a, rows, people) {
  let g, p, n, one, rest, qs;
  const name = os.path.basename(os.path.normpath(F));
  let todo = $.arr($.tuple(["G1", "G2", "G3", "G4"])).filter((g) => !$.T(approved(rows, g)));
  const page = $.and(aidlc_develop.is_fast(F), () => $.in_("G2", todo));  // the fast lane's page is approved once, for both gates
  if ($.T(page)) {
    todo = todo.filter((g) => g !== "G1");
  }
  $.print(`# Open gates: ${name}\n`);
  if (!(todo.length > 0)) {
    $.print("G1 to G4 are approved. Next: aidlc_gate.mjs G5");
    return 0;
  }
  const early = aidlc_develop.built_early(F, aidlc_config.load());
  if ($.T(early)) {
    $.print(`Built before Spec Freeze (R1): ${$.str(early)}. The spec is already code, so rejecting G1 or G2 means rework, not redrafting.\n`);
  }
  let bad = 0;
  for (g of $.iter(todo)) {
    p = build(g, F, a, rows);
    // An earlier gate on this same page is decided first: its missing row is not a second problem.
    p.rows = $.arr(p.rows).filter((r) => !($.in_($.get(PRIOR, g), todo) && $.startswith($.at(r, "check"), `${$.str($.at(PRIOR, g))} `)) && !($.at(r, "check") === READ && $.at(r, "result") === "FAIL"));
    n = $.dict($.arr($.tuple(["PASS", "WARN", "FAIL", "MANUAL"])).map((k) => [k, $.sum($.arr(p.rows).map((r) => $.eq($.at(r, "result"), k)))]));
    bad = $.iadd(bad, $.at(n, "FAIL"));
    one = $.and(page, () => g === "G2");
    $.print(`## ${($.T(one) ? "G1 and G2 Change page" : `${$.str(g)} ${$.str($.at(NAMES, g))}`)}\n\nDecides: ${($.T(one) ? ONE_PERSON : $.join(", ", approvers(g, people)))}. ${$.str($.at(n, "PASS"))} pass, ${$.str($.at(n, "WARN"))} warn, ${$.str($.at(n, "FAIL"))} fail, ${$.str($.at(n, "MANUAL"))} to check by hand.\n`);
    rest = $.arr(p.rows).filter((r) => !$.in_($.at(r, "result"), $.tuple(["PASS", "N/A"])));
    if (rest.length > 0) {
      $.print("| Needs attention | Result | Detail |\n|---|---|---|");
      $.print(($.join("\n", rest.map((r) => `| ${$.str($.at(r, "check"))} | ${$.str($.at(r, "result"))} | ${$.str($.at(r, "detail"))} |`)) + "\n"));
    }
    if (g === "G1") {
      qs = S.open_questions(F);
      $.print((("Open questions: " + ($.join("; ", $.arr(qs).map((q) => $.join(" | ", $.arr($.values(q)).filter((v) => $.T(v))))) || "none")) + ".\n"));
    }
  }
  $.print("## Rows for the gate log, once a named person has decided each one (R4)\n");
  const late = "after the build; <conditions, accepted risks>";
  let out = ($.T(page) ? fast_rows(F) : []);
  out = $.iadd(out, todo.filter((g) => !($.T(page) && g === "G2")).map((g) => gate_row(g, a.scope, ($.T(early) && $.in_(g, $.tuple(["G1", "G2"])) ? late : "<conditions, accepted risks>"))));
  $.print($.join("\n", out));
  $.print("\n(Evidence only. One message may decide several gates, but it has to name them.)");
  return ($.T(bad) ? 1 : 0);
}

/** Files this branch changes against `base`, committed or not. None when git can't compare them. */
export function changed_files(top, base) {
  const git = (...x) => subprocess.run(["git", "-C", top, ...$.arr(x)], { capture_output: true, text: true });
  const diff = git("diff", "--name-only", `${$.str(base)}...HEAD`);
  if ($.T(diff.returncode)) {
    return null;
  }
  // -uall: a new folder is listed file by file; the first three characters are the state
  return $.sorted($.bitor($.set($.splitlines(diff.stdout)), $.set($.splitlines(git("status", "--porcelain", "-uall").stdout).map((l) => $.slice(l, 3)))));
}

/** Why `gate` does not hold in these rows, or "". The last decision counts: a rejection takes an earlier approval back. */
export function last_word(rows, gate) {
  const said = $.arr(rows).filter((r) => $.eq($.at(r, "gate"), gate) && !$.eq($.at(r, "decision"), S.IN_ADVANCE));
  if (said.length > 0 && !$.startswith($.at($.at(said, -1), "decision"), "approved")) {
    return `${$.str($.or($.at($.at(said, -1), "decision"), () => "no decision"))} on ${$.str($.get($.at(said, -1), "date", "?"))} by ${$.str($.get($.at(said, -1), "approver", "?"))}`;
  }
  return S.why_not(rows, gate);
}

/** What strict mode stops at the merge: product code on this branch that lacks a gate. [sentence]
 * Code in no lane has no gate at all. Code of a task needs G1, G2 for its unit and a G3 that names the task; a defect's fix
 * needs a G3 that names the defect. A branch with documents only is never stopped, so a spec can land gate by gate. */
export function held_back(cfg, base, on_pr) {
  let units, logged, tasks, fixes, rows, name, mine, i;
  const [repo, out] = [$.at(cfg, "_repo_root"), []];
  const problem = $.at(aidlc_develop.lane_range(repo, base), 1);
  if ($.T(problem)) {
    return [`the commits of this branch could not be read: ${$.str(problem)}`];
  }
  const commits = aidlc_develop.lanes(repo, base, cfg);
  const loose = $.arr(commits).filter((c) => $.T($.at(c, "why")));
  if (loose.length > 0) {
    $.append(out, `${$.str($.len(loose))} commit(s) with product code are in no lane: \`lane_check.mjs --base ${$.str(base)}\` lists them`);
  }
  const features = aidlc_develop.by_number(aidlc_config.specs_root(cfg));
  const named = $.fromkeys($.arr(commits).filter((c) => !$.T($.at(c, "why"))).flatMap((c) => $.list($.at(c, "names"))));
  for (const [nnn, F] of $.iter($.sorted($.items(features)))) {
    units = $.dict($.arr(S.tasks(F)).map((t) => [$.at(t, "id"), S.ids("uow", $.at(t, "unit"))]));
    if ($.T(aidlc_develop.is_fast(F))) {
      units = $.dict([[aidlc_develop.FAST_TASK, []]]);
    }
    logged = $.arr(S.defects(F)).map((d) => $.at(d, "id"));
    tasks = $.arr(named).filter(([n, i]) => $.eq(n, nnn) && $.in_(i, units)).map(([n, i]) => i);
    fixes = $.arr(named).filter(([n, i]) => $.in_(n, $.tuple(["", nnn])) && $.in_(i, logged)).map(([n, i]) => i);
    [rows, name] = [S.gates(F, $.at($.at(cfg, "specs"), "gate_log"), base), os.path.basename(F)];
    if (tasks.length > 0 && $.T(last_word(rows, "G1"))) {
      $.append(out, `${name}: G1 ${$.str($.at(NAMES, "G1"))}: ${$.str(last_word(rows, "G1"))}`);
    }
    for (const unit of $.iter($.fromkeys(tasks.flatMap((i) => $.list($.or($.at(units, i), () => [""])))))) {
      mine = $.arr(rows).filter((r) => !$.T(unit) || $.in_(unit, $.or(S.ids("uow", $.get(r, "scope", "")), () => [unit])));
      if ($.T(last_word(mine, "G2"))) {
        $.append(out, `${name}: G2 ${$.str($.at(NAMES, "G2"))}${($.T(unit) ? ` of ${$.str(unit)}` : "")}: ${$.str(last_word(mine, "G2"))}`);
      }
    }
    for (i of $.iter(($.T(on_pr) ? [] : $.plus(tasks, fixes)))) {
      mine = $.arr(rows).filter((r) => $.T(re.search(`\\b${$.str(i)}\\b`, $.get(r, "scope", ""))));
      if ($.T(last_word(mine, "G3"))) {
        $.append(out, `${name}: G3 ${$.str($.at(NAMES, "G3"))} of ${$.str(i)}: ${$.str(last_word(mine, "G3"))} (the row names ${$.str(i)} in its scope)`);
      }
    }
  }
  return out;
}

/** What each feature this branch touches still lacks: gates and phase evidence. It informs, except that a missing gate
 * exits 1 in strict mode (held_back()), and anything missing exits 1 with --strict. */
export function before_merge(cfg, base, strict) {
  let m, planned, top, name, F, rows, lacks, fast, built, cases, res, not_run, state;
  const files = changed_files($.at(cfg, "_repo_root"), base);
  if (files == null) {
    sys.exit(`cannot compare with '${$.str(base)}': fetch it first, or pass --base`);
  }
  const spec = ($.rstrip($.at($.at(cfg, "specs"), "root"), "/") + "/");
  const names = $.sorted($.set($.arr(files).flatMap((f) => ($.T((m = re.match((re.escape(spec) + String.raw`(\d{3}-[^/]+)/`), f)))) ? [m.group(1)] : [])));
  const code = $.arr(files).filter((f) => !$.T($.search(NOT_CODE, f)));
  $.print(`# Before merging (${$.str($.len(files))} changed files against ${$.str(base)})\n`);
  let missing = 0;
  if (code.length > 0 && !(names.length > 0)) {
    missing += 1;
    $.print(`${$.str($.len(code))} code file(s) change, but no feature folder does. Which lane is this (framework section 9)? A small change has one story and one task; a bug fix has a DEF.\n`);
  }
  // A fast-lane page has no task list: code on its branch means it is being built
  const done = (name) => ($.bool($.and(code, () => aidlc_develop.is_fast(os.path.join(aidlc_config.specs_root(cfg), name)))) || $.arr(S.tasks(os.path.join(aidlc_config.specs_root(cfg), name))).some((t) => $.at(t, "status") === "done"));
  const on_pr = aidlc_develop.review_source($.at(cfg, "_repo_root"), base, cfg) === "pull_request";
  if (code.length > 0 && names.length > 0 && !names.some((n) => $.T(done(n)))) {
    missing += 1;
    planned = names.filter((n) => $.T(S.tasks(os.path.join(aidlc_config.specs_root(cfg), n))));
    $.print((`${$.str($.len(code))} code file(s) change, but no task of ${$.join(", ", names.map((n) => $.slice(n, null, 3)))} is done. ` + (planned.length > 0 ? "Set the status in construction/tasks.md: the checks below only judge finished work.\n" : "They have no task list (construction/tasks.md), so nothing below can say whether the work is finished.\n")));
  }
  const local = re.sub("^origin/", "", base);
  const where = aidlc_config.strict(cfg, base);
  const unfiled = $.arr(aidlc_develop.lanes($.at(cfg, "_repo_root"), local, cfg)).filter((r) => $.T($.at(r, "why")));
  if (unfiled.length > 0) {
    missing += 1;
    top = $.sum(unfiled.map((r) => $.ge($.at(r, "tier"), 3)));
    $.print(`${$.str($.len(unfiled))} commit(s) with product code are in no lane (${$.str($.sum(unfiled.map((r) => $.at(r, "lines"))))} lines, ${$.str(top)} touching Tier 3), so no gate covers them (R1, R12): \`lane_check.mjs --base ${local}\` lists them. Once merged, no branch check sees them again.\n`);
  }
  for (name of $.iter(names)) {
    F = os.path.join(aidlc_config.specs_root(cfg), name);
    if (!os.path.isdir(F)) {
      continue;
    }
    [rows, lacks] = [S.gates(F, $.at($.at(cfg, "specs"), "gate_log"), base), []];
    fast = aidlc_develop.is_fast(F);
    built = done(name);
    if ($.T(built)) {
      lacks = $.iadd(lacks, $.arr((on_pr ? $.tuple(["G1", "G2"]) : $.tuple(["G1", "G2", "G3"]))).filter((g) => $.T(S.why_not(rows, g))).map((g) => `${$.str(g)} ${$.str($.at(NAMES, g))} is ${$.str(S.why_not(rows, g))}`));
    }
    if ($.T(built) && !$.T(fast)) {
      // the fast lane keeps its criteria and tests on its page; change_check.mjs judges them at G3
      [cases, res] = [S.test_cases(F), S.results(F)];
      not_run = $.arr(cases).filter((t) => !$.in_($.at(t, "id"), res)).map((t) => $.at(t, "id"));
      if (!$.T(cases)) {
        $.append(lacks, "no test cases (qa/test-cases.md)");
      } else if (not_run.length > 0) {
        $.append(lacks, `${$.str($.len(not_run))} of ${$.str($.len(cases))} test cases have no result (qa/results.csv)`);
      }
      if (!os.path.isfile(os.path.join(F, "qa", "release-readiness.md"))) {
        $.append(lacks, "no release readiness report");
      }
      if (os.path.isdir(os.path.join(F, "design", "html")) && !os.path.isfile(os.path.join(F, "qa", "design-review.md"))) {
        $.append(lacks, "no design review of the build (qa/design-review.md)");
      }
    }
    missing += $.len(lacks);
    state = (!$.T(built) ? "no task done yet" : (!(lacks.length > 0) ? "complete" : "built"));
    $.print((`- **${$.str(name)}**: ${state}` + $.join("", lacks.map((x) => `\n  - ${$.str(x)}`))));
  }
  if (!(names.length > 0) && !(code.length > 0)) {
    $.print("No feature and no code changes.");
  }
  if (on_pr && names.length > 0) {
    $.print("\nG3 is read from the approval on the pull request (pr_review_check.mjs), so no G3 row is asked for here.");
  }
  let held = [];
  if ($.T(where)) {
    held = held_back(cfg, local, on_pr);
    $.print(`\n## Strict mode is on (set in ${$.str(where)})\n`);
    $.print(($.T(held) ? ("These stop the merge:\n\n" + $.join("\n", $.arr(held).map((x) => `- ${$.str(x)}`))) : ("No gate is missing for the product code in this branch's commits." + (missing ? " Only this is judged; the rest above informs." : ""))));
    if (on_pr && code.length > 0) {
      $.print("\nThe review itself (G3) is held by branch protection: require an approving review there. This check cannot see it.");
    }
    if ($.T(uncommitted_code($.at(cfg, "_repo_root")))) {
      $.print("\nCode that is not committed yet was not judged.");
    }
  }
  $.print("\n(Evidence only. A person decides whether to merge.)");
  return ($.T(held) || ($.T(strict) && missing) ? 1 : 0);
}

export function uncommitted_code(top) {
  const p = subprocess.run(["git", "-C", top, "status", "--porcelain", "-uall"], { capture_output: true, text: true });
  return $.splitlines(p.stdout).some((l) => $.T(aidlc_develop.is_code($.slice(l, 3))) && !$.T($.search(NOT_CODE, $.slice(l, 3))));
}

/** The gate, and the feature when it was not given with --root, from the words in either order: `G4 001`, `001 G4`. */
export function read_words(ap, a) {
  a.gate = "";
  for (const w of $.iter(a.words)) {
    if ($.in_($.lower(w), $.tuple(["pack", "gate", "check"]))) {
      continue;
    }
    if (!$.T(a.gate) && ($.in_($.upper(w), NAMES) || $.in_($.lower(w), $.tuple(["all", "merge"])))) {
      a.gate = ($.in_($.upper(w), NAMES) ? $.upper(w) : $.lower(w));
    } else if (!$.T(a.root)) {
      a.root = w;
    } else {
      ap.error(`'${$.str(w)}' is not a gate (G1 to G5, all, merge), and the feature is already ${$.str(a.root)}`);
    }
  }
  if (!$.T(a.gate)) {
    ap.error(`which gate? For example: aidlc_gate.mjs G4 --root ${$.str($.or(a.root, () => "001"))}`);
  }
}

export function main() {
  let r;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("words", { nargs: "+", metavar: "gate", help: "G1 to G5, all or merge; the feature's number may stand beside it" });
  ap.add_argument("--root", { help: "feature folder, number (003) or name" });
  ap.add_argument("--scope", { default: "", help: "what is being approved, e.g. 'UOW-1' or 'T-012, PR #42'" });
  ap.add_argument("--base", { help: "G3 and merge: git ref the change is compared with; G4/G5: the release base (default: last v* tag, else the default branch)" });
  ap.add_argument("--strict", { action: "store_true", help: "merge: exit 1 when anything is missing, evidence too, whether or not strict mode is on" });
  ap.add_argument("--tests", { nargs: "*", default: [], help: "G3: folder with the change's tests" });
  ap.add_argument("--allow-open-tasks", { action: "store_true", help: "G4/G5: releasing one unit while others are open" });
  ap.add_argument("--format", { default: "md", choices: ["md", "json"] });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  read_words(ap, a);
  if (a.gate === "merge") {
    sys.exit(before_merge(cfg, $.or(a.base, () => `origin/${$.str($.or($.get($.at(cfg, "project"), "default_branch"), () => "main"))}`), a.strict));
  }
  if (!$.T(a.root)) {
    ap.error("--root is required");
  }
  const F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg));
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  const rows = S.gates(F, $.at($.at(cfg, "specs"), "gate_log"));
  const people = $.get(cfg, "people", $.dict());
  a._repo = $.get(cfg, "_repo_root", ".");
  if (a.gate === "all") {
    sys.exit(every_open_gate(F, a, rows, people));
  }
  const fast = $.and(aidlc_develop.is_fast(F), () => $.in_(a.gate, $.tuple(["G1", "G2"])));
  const p = build(a.gate, F, a, rows);
  const questions = S.open_questions(F);
  const conditions = open_conditions(rows);
  const crs = $.arr(S.change_requests(F)).filter((r) => $.startswith($.lower($.get(r, "status", "")), "proposed"));
  const who = ($.T(fast) ? [ONE_PERSON] : approvers(a.gate, people));
  const fails = $.arr(p.rows).filter((r) => $.at(r, "result") === "FAIL");
  const where = aidlc_config.strict(cfg);
  const name = os.path.basename(os.path.normpath(F));
  if ($.method(a, "format") === "json") {
    $.print(json.dumps($.dict({
      gate: a.gate, feature: name, checks: p.rows, open_questions: questions,
      open_conditions: conditions, proposed_change_requests: crs, approvers: who,
      strict: $.bool(where), ready: !(fails.length > 0),
    }), { indent: 2 }));
    sys.exit((fails.length > 0 ? 1 : 0));
  }
  $.print(`# Gate pack: ${$.str(a.gate)} ${$.str($.at(NAMES, a.gate))} (${name})\n`);
  $.print(`Scope: ${$.str($.or(a.scope, () => "the whole feature (say which unit if it is less)"))}\n`);
  if ($.T(where)) {
    $.print(`Strict mode is on (set in ${$.str(where)}): only a person's decision on this evidence counts, not one given in advance.\n`);
  }
  $.print("| Check | Result | Detail |\n|---|---|---|");
  for (r of $.iter(p.rows)) {
    $.print(`| ${$.str($.at(r, "check"))} | ${$.str($.at(r, "result"))} | ${$.str($.at(r, "detail"))} |`);
  }
  $.print("\n## Open questions\n");
  $.print(($.join("\n", $.arr(questions).map((q) => `- ${$.join(" | ", $.arr($.values(q)).filter((v) => $.T(v)))}`)) || "None."));
  $.print("\n## Conditions still open from earlier gates\n");
  $.print(($.join("\n", $.arr(conditions).map((c) => `- ${$.str(c)}`)) || "None."));
  if (crs.length > 0) {
    $.print("\n## Change requests waiting for a decision\n");
    $.print($.join("\n", crs.map((r) => `- ${$.str($.get(r, "cr"))}: ${$.str($.slice($.get(r, "change", ""), null, 160))}`)));
  }
  $.print(`\n## Decision\n\nApprovers: ${$.join(", ", who)}.`);
  const n = $.dict($.arr($.tuple(["PASS", "WARN", "FAIL", "MANUAL"])).map((k) => [k, $.sum($.arr(p.rows).filter((r) => $.eq($.at(r, "result"), k)).map((r) => 1))]));
  $.print((`Evidence: ${$.str($.at(n, "PASS"))} pass, ${$.str($.at(n, "WARN"))} warn, ${$.str($.at(n, "FAIL"))} fail, ${$.str($.at(n, "MANUAL"))} to check by hand. ` + (fails.length > 0 ? "**Not ready: fix the FAIL rows or have the approver accept them by name.**" : ($.T($.at(n, "MANUAL")) ? `Nothing failed. Before the decision, a person still checks the ${$.str($.at(n, "MANUAL"))} MANUAL row(s).` : "Ready to present."))));
  $.print("\nRow to add to the gate log once a named person has decided (R4):\n");
  if ($.T(fast)) {
    $.print($.join("\n", fast_rows(F)));
    $.print("\n(Both rows in one edit, on one person's words. This pack is evidence, not an approval.)");
    sys.exit((fails.length > 0 ? 1 : 0));
  }
  $.print(gate_row(a.gate, a.scope));
  $.print("\n(This pack is evidence. Only a row in the gate log is an approval.)");
  sys.exit((fails.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
