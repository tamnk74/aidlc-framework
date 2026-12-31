#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-workflow-status/scripts/aidlc_status.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "./aidlc_rt.mjs";
import * as S from "./aidlc_specs.mjs";
import * as aidlc_config from "./aidlc_config.mjs";
import * as aidlc_develop from "./aidlc_develop.mjs";
import * as aidlc_planning from "./aidlc_planning.mjs";
import * as aidlc_product from "./aidlc_product.mjs";
const { argparse, concurrent, glob, json, os, re, subprocess, sys } = $.std;
const __file__ = $.file(import.meta.url);
/*Scan a feature's spec folder and report AI-DLC status by phase and gate, plus the next step.

Usage: aidlc_status.mjs [--root aidlc/specs/NNN-slug] [--format md|json]
       aidlc_status.mjs [--root aidlc/specs]      # overview: one line per feature folder
       aidlc_status.mjs --worktrees               # the same for every git worktree, with the decisions waiting for a person

Phases follow the framework (references/framework.md): 1 Analyze, 2 Ideate, 3 Develop, 4 Launch,
5 Curate. Gates G1-G5 are read from the feature's gates.md. ADRs are read from the feature's
construction/adr/ if it has one, otherwise from the shared system/adr/ next to the feature folders.
Script results are evidence, not approval. */

// project config: aidlc/config.toml (same folder)
// shared readers (owners' n/a notes)
export const FEATURE_DIR = re.compile(String.raw`^\d{3}-`);
export const adr_dir = aidlc_config.adr_dir;
/** One folder per feature across all worktrees. The branch named after the feature has its newest state;
 * otherwise the copy in this checkout counts, then any other. */
export function every_worktree(cfg) {
  let tree, F, name, own;
  const here = $.at(cfg, "_repo_root");
  const trees = S.worktrees(here);
  const found = $.dict();
  for (tree of $.iter([here, ...$.arr(trees)])) {
    for (F of $.iter(S.feature_folders(os.path.join(tree, $.at($.at(cfg, "specs"), "root"))))) {
      name = os.path.basename(F);
      own = re.search(`(?<!\\d)${$.str($.slice(name, null, 3))}-`, $.get(trees, tree, "")) != null;
      if (!$.in_(name, found) || (own && !$.T($.at($.at(found, name), 1)))) {
        $.put(found, name, $.tuple([F, own, tree]));
      }
    }
  }
  return $.sorted($.items(found)).map(([, [F, _, tree]]) => $.tuple([F, os.path.basename(tree)]));
}

/** What comes next for a feature whose code is committed while no spec was approved: not a fresh requirements step. */
export function built_step(n) {
  return $.dict({
    phase: "Built", step: "a person reviews what was built", state: `${$.str(n)} commit(s), no G2`, detail: "", skill: "aidlc-workflow-status (gate)",
    role: "human", approver: "the approvers of G1 to G4", optional: false, covered_by: null,
  });
}

/** What stands above the features: the open planning rounds, then each initiative. */
export function product_lines(cfg = null) {
  cfg = $.or(cfg, () => aidlc_config.load());
  return $.plus(aidlc_planning.summary(cfg), aidlc_product.summary(cfg));
}

/** Prints the level above the features: planning rounds, market research, PRD, epics, and what comes next for each. */
export function product_level(lines) {
  if ($.T(lines)) {
    $.print(("\nProduct level (what the features come from):\n" + $.join("\n", $.arr(lines).map((x) => `- ${$.str(x)}`))));
  }
}

/** One line per NNN-slug feature folder: furthest approved gate and next step.
 * `folders` is [(feature folder, worktree name or "")]. */
export function overview(folders, fmt, title) {
  let pool, here, lanes, scans, unfiled, merged, name, data, gates_done, nxt, cfg, code, r;
  const rows = [];
  const scan = (f) => subprocess.run([sys.executable, os.path.abspath(__file__), "--root", $.at(f, 0), "--format", "json", "--in-overview"], { capture_output: true, text: true }).stdout;
  const $$1 = concurrent.futures.ThreadPoolExecutor({ max_workers: 4 });
  pool = $.enter($$1);
  try {
    // a few at a time: other work shares the machine
    here = aidlc_config.load();
    lanes = $.arr($.tuple([aidlc_develop.lane_summary, aidlc_develop.merged_summary])).map((f) => pool.submit(f, here));
    for (const repo of $.iter($.values($.dict($.arr(folders).map(([f, _]) => [$.at(aidlc_config.load(f), "_repo_root"), f]))))) {
      // one per worktree, kept for the rows below
      pool.submit(aidlc_develop.built, repo, aidlc_config.load(repo));
    }
    scans = $.list(pool.map(scan, folders));
    [unfiled, merged] = $.unpack(lanes.map((x) => x.result()), 2);
  } finally {
    $.exit($$1);
  }
  for (const [[folder, tree], out] of $.iter($.zip(folders, scans))) {
    name = os.path.basename(folder);
    data = json.loads($.or(out, () => "{}"));
    gates_done = $.arr($.get(data, "steps", [])).filter((s) => $.at(s, "phase") === "Gate" && $.at(s, "state") === "validated").map((s) => $.at($.split($.at(s, "step")), 0));
    nxt = $.get(data, "next");
    cfg = aidlc_config.load(folder);
    code = ($.get(data, "lane") === "fast" ? [] : aidlc_develop.built(folder, cfg));
    if ($.T(code) && (!(gates_done.length > 0) || $.at(gates_done, -1) === "G1") && $.T(nxt) && ($.in_($.at(nxt, "phase"), $.tuple(["1 Analyze", "2 Ideate", "3 Develop"])) || $.eq($.at(nxt, "state"), S.IN_ADVANCE))) {
      nxt = built_step($.len(code));
    }
    $.append(rows, $.dict({
      drift: $.get(data, "task_drift", []), feature: name, worktree: tree, built_early: aidlc_develop.built_early(folder, cfg), last_gate: (gates_done.length > 0 ? $.at(gates_done, -1) : "none"),
      next: ($.T(nxt) ? `${$.str($.at(nxt, "phase"))} / ${$.str($.at(nxt, "step"))} (${$.str($.at(nxt, "state"))})` : "done"),
      stale: $.get(data, "stale", []),
    }));
  }
  if (fmt === "json") {
    $.print(json.dumps($.dict({ features: rows, product: product_lines(here) }), { indent: 2 }));
    return;
  }
  const trees = rows.some((r) => $.T($.at(r, "worktree")));
  $.print((((`# AI-DLC features (${$.str(title)})\n\n| Feature |` + (trees ? " Worktree |" : "")) + " Furthest gate approved | Next step | Stale |\n|---|---|---|---|") + (trees ? "---|" : "")));
  for (r of $.iter(rows)) {
    $.print(((`| ${$.str($.at(r, "feature"))} |` + (trees ? ` ${$.str($.at(r, "worktree"))} |` : "")) + ` ${$.str($.at(r, "last_gate"))} | ${$.str($.at(r, "next"))} | ${$.join("; ", $.at(r, "stale"))} |`));
  }
  const why = $.dict();
  for (r of $.iter(rows)) {
    if ($.T($.at(r, "built_early"))) {
      $.append($.setdefault(why, re.sub(String.raw`\d+ commit\(s\)`, "commits", $.at(r, "built_early")), []), $.slice($.at(r, "feature"), null, 3));
    }
  }
  if ($.T(why)) {
    $.print((("\nBuilt before Spec Freeze (R1): " + $.join("; ", $.arr($.items(why)).map(([w, n]) => `${$.join(", ", n)} (${$.str(w)})`))) + "."));
  }
  const behind = rows.filter((r) => $.T($.at(r, "drift"))).map((r) => `${$.str($.slice($.at(r, "feature"), null, 3))} (${$.join(", ", $.arr($.at(r, "drift")).map((d) => $.at($.split(d), 0)))})`);
  if (behind.length > 0) {
    $.print(`\nTasks still todo that a commit names: ${$.join("; ", behind)}. The Developer confirms and sets the status (tasks_tool.mjs status).`);
  }
  const waiting = rows.filter((r) => $.startswith($.at(r, "next"), $.tuple(["Gate /", "Built /"]))).map((r) => $.slice($.at(r, "feature"), null, 3));
  if (waiting.length > 0) {
    $.print(`\nWaiting for a person's decision: ${$.join(", ", waiting)}. One pack for all open gates of a feature, run in its worktree: aidlc_gate.mjs all --root NNN`);
  }
  if ($.T(unfiled)) {
    $.print(`\nThis branch: ${$.str(unfiled)}.`);
  }
  if ($.T(merged)) {
    $.print(`\nAlready on the default branch: ${$.str(merged)}.`);
  }
  product_level(product_lines(here));
  $.print("\nDetail: aidlc_status.mjs --root <NNN or feature folder>");
}

export const APPROVERS = $.dict({
  G1: "Product Owner",
  G2: "Architect + PO + QA lead (+ Design lead if UI)",
  G3: "a developer who did not write the change",
  G4: "PO + QA lead",
  G5: "release approver",
});
export const GATE_NAMES = $.dict({
  G1: "Requirements Signoff", G2: "Spec Freeze", G3: "Code Review",
  G4: "Release Readiness", G5: "Deployment Approval",
});
export function exists(p) {
  return os.path.exists(p);
}

export function read(p) {
  return ($.T(exists(p)) ? $.open(p, { encoding: "utf-8", errors: "ignore" }).read() : "");
}

export function doc_state(p) {
  if (!$.T(exists(p))) {
    return "missing";
  }
  const m = re.search(String.raw`(?mi)^Status:\s*([A-Za-z]+)`, read(p));
  return ($.T(m) && $.startswith($.lower(m.group(1)), "valid") ? "validated" : "draft");
}

export function mtime(p) {
  return ($.T(exists(p)) ? os.path.getmtime(p) : 0);
}

export const table_rows = S.table_rows;
export function tasks_progress(p) {
  if (!$.T(exists(p))) {
    return null;
  }
  const rows = $.arr(table_rows(read(p), String.raw`^T-\w+`)).filter((r) => $.in_("depends", r) || $.in_("depends on", r) || $.in_("est", r));
  const H = $.dict({ S: 4, M: 8, L: 16, XL: 32 });
  function hrs(e) {
    e = $.upper($.strip(e));
    const m = re.match(String.raw`^([\d.]+)`, e);
    return $.get(H, e, ($.T(m) ? $.float(m.group(1)) : 0));
  }
  const st = (r) => S.task_status($.get(r, "status"));
  const tot = $.sum(rows.map((r) => hrs($.get(r, "est", ""))));
  const done = $.sum(rows.filter((r) => st(r) === "done").map((r) => hrs($.get(r, "est", ""))));
  return $.dict({
    tasks: $.len(rows), done: $.sum(rows.filter((r) => st(r) === "done").map((r) => 1)),
    blocked: $.sum(rows.filter((r) => st(r) === "blocked").map((r) => 1)),
    started: $.sum(rows.filter((r) => $.in_(st(r), $.tuple(["in-progress", "done"]))).map((r) => 1)),
    done_hours: done, total_hours: tot, pct: ($.T(tot) ? $.round($.over($.times(100, done), tot)) : $.round($.over($.times(100, $.sum(rows.map((r) => st(r) === "done"))), $.max($.len(rows), 1)))),
  });  // no estimates: count tasks
}

/** Latest decision per gate, plus all rows (for G3 counting and conditions). */
export function gates(path) {
  const rows = S.gates((os.path.dirname(path) || "."), os.path.basename(path));
  const latest = $.dict();
  for (const r of $.iter(rows)) {
    $.put(latest, $.slice($.get(r, "gate", ""), null, 2), r);
  }
  return $.tuple([latest, rows]);
}

/** The fast lane: one page, one approval for G1 and G2, the code, G3. */
export function fast_status(R, fmt, latest, gate_rows) {
  let s;
  const ok = (g) => $.startswith($.lower($.get($.get(latest, g, $.dict()), "decision", "")), "approved");
  const num = $.slice(os.path.basename(os.path.normpath(R)), null, 3);
  const ev = (k) => exists(os.path.join(R, "construction", "evidence", `T-001-${$.str(k)}.json`));
  const said = (g) => (!$.in_(g, latest) ? "not recorded in gates.md" : ($.eq($.at($.at(latest, g), "decision"), S.IN_ADVANCE) ? S.why_not(gate_rows, g) : `${$.str($.get($.at(latest, g), "decision", ""))} by ${$.str($.get($.at(latest, g), "approver", "?"))} on ${$.str($.get($.at(latest, g), "date", "?"))}`));
  const both = $.and(ok("G1"), () => ok("G2"));
  const S_ = (phase, name, state, detail, skill, role, who = "") => $.dict({
    phase: phase, step: name, state: state, detail: detail, skill: skill,
    role: role, approver: who, optional: false, covered_by: null,
  });
  const built = ev("green");
  let steps = [S_("Fast lane", "Change page", ($.T(both) ? "validated" : "draft"), "change.md", "aidlc-fast-lane", "Developer", "one named person")];
  const how = (g) => ($.T(ok(g)) ? "validated" : ($.eq($.get($.get(latest, g, $.dict()), "decision"), S.IN_ADVANCE) ? S.IN_ADVANCE : "missing"));
  steps = $.iadd(steps, $.arr($.tuple(["G1", "G2"])).map((g) => S_("Gate", `${$.str(g)} ${$.str($.at(GATE_NAMES, g))}`, how(g), said(g), "aidlc-workflow-status (gate)", "human", "one named person, for both")));
  $.append(steps, S_("3 Develop", "Tests, code, pre-review", ($.T(built) ? "validated" : ($.T(ev("red")) ? "draft" : "missing")), ($.T(built) ? "green run recorded" : ""), "aidlc-fast-lane", "Developer"));
  $.append(steps, S_("Gate", `G3 ${$.str($.at(GATE_NAMES, "G3"))}`, how("G3"), said("G3"), "aidlc-workflow-status (gate)", "human", $.at(APPROVERS, "G3")));
  const nxt = $.first(steps, (s) => ($.at(s, "state") !== "validated"), (s) => s, null);
  if (fmt === "json") {
    $.print(json.dumps($.dict({ steps: steps, stale: [], task_drift: [], next: nxt, lane: "fast" }), { indent: 2 }));
    return;
  }
  $.print(`# AI-DLC status (${$.str(R)}), fast lane\n\n| Phase | Step | State | Detail | Skill | Role | Approves |\n|---|---|---|---|---|---|---|`);
  for (s of $.iter(steps)) {
    $.print(`| ${$.str($.at(s, "phase"))} | ${$.str($.at(s, "step"))} | ${$.str($.at(s, "state"))} | ${$.str($.at(s, "detail"))} | ${$.str($.at(s, "skill"))} | ${$.str($.at(s, "role"))} | ${$.str($.at(s, "approver"))} |`);
  }
  $.print();
  if (!$.T(nxt)) {
    $.print("Next step: the owner asks for the merge. It ships with the next release (G5 when it is deployed).");
  } else if ($.at(nxt, "phase") === "Gate" && $.startswith($.at(nxt, "step"), "G3")) {
    $.print(`Next step: ${$.str($.at(nxt, "step"))}. Type /aidlc-gate G3 ${$.str(num)} T-001. Approved by: ${$.str($.at(nxt, "approver"))}.`);
  } else {
    $.print(`Next step: ${$.str($.at(nxt, "step"))} (${$.str($.at(nxt, "state"))}). Type /aidlc-fast ${$.str(num)}.`);
  }
  $.print("(Script results are evidence; only rows in gates.md are approvals.)");
}

/** The Spike lane: a folder with spikes and no requirements. It ends with the answers: nothing ships, so it has no gate. */
export function spike_status(R, fmt) {
  let r;
  const rows = table_rows(read(os.path.join(R, "construction", "spikes.md")), String.raw`^SPK-\d+$`);
  const over = (r) => $.in_($.lower($.strip($.get(r, "status", ""))), $.tuple(["answered", "inconclusive", "dropped"]));
  const steps = $.arr(rows).map((r) => $.dict({
    phase: "Spike", step: $.get(r, "id", "?"), state: ($.T(over(r)) ? "validated" : "draft"), detail: `${$.str($.get(r, "status", "?"))}: ${$.str($.get(r, "question", ""))}`,
    skill: "aidlc-spike", role: $.get(r, "owner", ""), approver: "", optional: false, covered_by: null,
  }));
  let nxt = $.first(steps, (s) => ($.at(s, "state") !== "validated"), (s) => s, null);
  if (!$.T(rows)) {
    nxt = $.dict({ phase: "Spike", step: "Write the question", state: "missing" });
  }
  if (fmt === "json") {
    $.print(json.dumps($.dict({ steps: steps, stale: [], task_drift: [], next: nxt, lane: "spike" }), { indent: 2 }));
    return;
  }
  const num = $.slice(os.path.basename(os.path.normpath(R)), null, 3);
  $.print(`# AI-DLC status (${$.str(R)}), Spike lane\n\n| Spike | Status and question | Owner | Result |\n|---|---|---|---|`);
  for (r of $.iter(rows)) {
    $.print(`| ${$.str($.get(r, "id", ""))} | ${$.str($.get(r, "status", ""))}: ${$.str($.get(r, "question", ""))} | ${$.str($.get(r, "owner", ""))} | ${$.str($.get(r, "result", ""))} |`);
  }
  $.print(($.T(nxt) ? `\nNext step: ${$.str($.at(nxt, "step"))} (${$.str($.at(nxt, "state"))}). Type /aidlc-spike ${$.str(num)}.` : `\nDone: every question has its answer. An answer that lasts becomes an ADR. To build on it, type /aidlc-analyze ${$.str(num)}: requirements make it a feature.`));
}

export function main() {
  let up, down, msg, ist, idt, branch, named, at, s, opt, verb;
  const ap = argparse.ArgumentParser();
  ap.add_argument("--root", { default: aidlc_config.specs_root(), help: "specs.root from aidlc/config.toml (overview) or one feature folder" });
  ap.add_argument("--worktrees", { action: "store_true", help: "overview of the features in every git worktree" });
  ap.add_argument("--format", { default: "md", choices: ["md", "json"] });
  ap.add_argument("--in-overview", { action: "store_true", help: argparse.SUPPRESS });  // the overview reads the commits once, for all
  const a = ap.parse_args();
  const older = ($.method(a, "format") === "md" && !$.T(a.in_overview) ? aidlc_config.newer_framework(aidlc_config.load()) : "");
  if ($.T(older)) {
    $.print(`Note: ${$.str(older)}.\n`);
  }
  if ($.T(a.worktrees)) {
    overview(every_worktree(aidlc_config.load()), $.method(a, "format"), "every worktree");
    return;
  }
  const above = ($.eq(a.root, aidlc_config.specs_root()) && !$.T(S.feature_folders(a.root)) ? product_lines() : []);
  if ($.T(above)) {
    // a product was described, and no feature of it has started: the specs folder is not a feature
    if ($.method(a, "format") === "json") {
      $.print(json.dumps($.dict({ features: [], product: above }), { indent: 2 }));
    } else {
      $.print("# AI-DLC features\n\nNo feature has started.");
      product_level(above);
    }
    return;
  }
  const R = (os.path.isdir(a.root) ? a.root : $.or(S.resolve_feature(a.root, aidlc_config.specs_root()), () => a.root));
  if (!os.path.isdir(R)) {
    msg = `No ${$.str(R)} folder found. Start Phase 1 Analyze with aidlc-requirements-analysis: describe the business intent.`;
    $.print(($.method(a, "format") === "json" ? json.dumps($.dict({ steps: [], next: null, message: msg })) : msg));
    return;
  }
  if (!$.T(exists(os.path.join(R, "gates.md"))) && !$.T(exists(os.path.join(R, "inception"))) && $.arr(os.listdir(R)).some((d) => $.T($.match(FEATURE_DIR, d)))) {
    overview($.arr(S.feature_folders(R)).map((F) => $.tuple([F, ""])), $.method(a, "format"), R);
    return;
  }
  const J = (...p) => os.path.join(R, ...$.arr(p));
  const steps = [];
  const [latest, gate_rows] = $.unpack(gates(J("gates.md")), 2);
  const cover = $.dict({ "1 Analyze": "G1", "2 Ideate": "G2", "4 Launch": "G4" });  // gate that approves a phase's drafts
  const OPS = $.tuple(["Observability and SLOs", "Runbooks and incident process", "Deployment plan"]);
  function step(phase, name, state, detail, skill, role, approver = "", optional = false) {
    const g = ($.in_(name, OPS) ? "G5" : $.get(cover, phase));
    $.append(steps, $.dict({
      phase: phase, step: name, state: state, detail: detail, skill: skill,
      role: role, approver: approver, optional: optional, covered_by: g,
    }));
  }
  function gate(g, optional = false, detail = "") {
    const r = $.get(latest, g);
    const dec = $.lower($.get($.or(r, () => $.dict()), "decision", ""));
    const state = ($.startswith(dec, "approved") ? "validated" : (dec === S.IN_ADVANCE ? S.IN_ADVANCE : ($.T(r) ? "draft" : "missing")));
    let d = ($.T(r) ? `${dec} by ${$.str($.get(r, "approver", "?"))} on ${$.str($.get(r, "date", "?"))}` : "not recorded in gates.md");
    if (dec === S.IN_ADVANCE) {
      d = $.or(S.why_not(gate_rows, g), () => d);
    }
    if (dec === "approved-with-conditions" && $.T($.get(r, "notes"))) {
      d = $.iadd(d, ` (conditions: ${$.str($.at(r, "notes"))})`);
    }
    step(`Gate`, `${$.str(g)} ${$.str($.at(GATE_NAMES, g))}`, state, $.or(detail, () => d), "aidlc-workflow-status (gate)", "human", $.at(APPROVERS, g), optional);
  }
  if ($.T(aidlc_develop.is_fast(R))) {
    fast_status(R, $.method(a, "format"), latest, gate_rows);
    return;
  }
  if ($.T(exists(J("construction", "spikes.md"))) && !$.T(exists(J("inception", "requirements.md")))) {
    spike_status(R, $.method(a, "format"));
    return;
  }
  // ---- Phase 1 Analyze
  let P = "1 Analyze";
  const [req, st, uw] = [J("inception", "requirements.md"), J("inception", "user-stories.md"), J("inception", "units-of-work.md")];
  const stories_txt = read(st);
  const n_us = $.len(re.findall(String.raw`(?m)^##\s+US-\d+`, stories_txt));
  const n_uow = $.len(re.findall(String.raw`(?m)^##\s+UOW-\d+`, read(uw)));
  const n_fr = $.len($.set(re.findall(String.raw`\bFR-\d+`, read(req))));
  const n_nfr = $.len($.set(re.findall(String.raw`NFR-\d+`, read(req))));
  const g1_done = $.startswith($.lower($.get($.get(latest, "G1", $.dict()), "decision", "")), "approved");
  const [src, ex] = [J("inception", "sources.md"), J("inception", "extracted.md")];
  const n_src = $.len($.set(re.findall(String.raw`(?m)^\|\s*(SRC-\d+)`, read(src))));
  const ex_rows = re.findall(String.raw`(?m)^\|\s*EX-\d+\s*\|.*$`, read(ex));
  const n_pending = $.sum(ex_rows.filter((r) => $.T(re.search(String.raw`(?i)\|\s*pending\s*\|\s*$`, r))).map((r) => 1));
  step(P, "Sources and extracted statements", (!$.T(exists(ex)) ? "missing" : doc_state(src)), `${$.str(n_src)} sources, ${$.str($.len(ex_rows))} statements, ${$.str(n_pending)} pending`, "aidlc-requirements-extraction", "Analyst", "Product Owner", true);
  const n_th = $.len($.set(re.findall(String.raw`(?m)^\|\s*(TH-\d+)`, read(J("inception", "research-synthesis.md")))));
  step(P, "Research synthesis", doc_state(J("inception", "research-synthesis.md")), `${$.str(n_th)} themes`, "aidlc-research-synthesis", "Analyst", "Product Owner", (n_src < 2 || g1_done));
  step(P, "Requirements (FR, NFR)", doc_state(req), `${$.str(n_fr)} FR, ${$.str(n_nfr)} NFR`, "aidlc-requirements-analysis", "Analyst", "Product Owner");
  const n_rk = $.len($.set(re.findall(String.raw`(?m)^\|\s*(RK-\d+)`, read(req))));
  step(P, "Risks, dependencies and blockers", (!n_rk ? "missing" : doc_state(req)), `${$.str(n_rk)} risks`, "aidlc-risk-identification", "Analyst", "Product Owner", g1_done);
  const gap = J("inception", "gap-analysis.md");
  const n_gap = $.len($.set(re.findall(String.raw`(?m)^\|\s*(GAP-\d+)`, read(gap))));
  step(P, "Gaps and questions before design", doc_state(gap), `${$.str(n_gap)} gaps`, "aidlc-gap-analysis, aidlc-question-sweep", "Analyst", "Product Owner", g1_done);
  const val = J("inception", "validation.md");
  const n_dec = $.len($.set(re.findall(String.raw`(?m)^\|\s*(DEC-\d+)`, read(val))));
  step(P, "Human review and stakeholder validation", doc_state(val), `${$.str(n_dec)} decisions`, "aidlc-stakeholder-validation", "Analyst", "Product Owner", g1_done);
  step(P, "User stories and units of work", (!($.T(exists(st)) && $.T(exists(uw))) ? "missing" : doc_state(req)), `${$.str(n_us)} stories, ${$.str(n_uow)} units`, "aidlc-requirements-analysis", "Analyst", "Product Owner");
  step(P, "Requirements brief", doc_state(J("inception", "requirements-brief.md")), "", "aidlc-requirements-brief", "Analyst", "Product Owner", g1_done);
  gate("G1");
  // ---- Phase 2 Ideate
  P = "2 Ideate";
  const has_ui = exists(J("design"));
  step(P, "Design brief", doc_state(J("design", "design-brief.md")), "", "aidlc-design-brief", "Designer", "Design lead", !$.T(has_ui));
  const vd = J("design", "visual-direction.md");
  const vds = (!$.T(exists(vd)) ? "missing" : ($.T(re.search(String.raw`(?mi)^Status:\s*(decided|validated)`, read(vd))) ? "validated" : "draft"));
  step(P, "Visual direction (no design system yet)", vds, "", "aidlc-visual-direction", "Designer", "Design lead", true);
  const scr = glob.glob(J("design", "screens", "**", "SCR-*.md"), { recursive: true });
  step(P, "Flows and screen specs", (!(scr.length > 0) ? "missing" : doc_state(J("design", "flows.md"))), `${$.str($.len(scr))} screen specs`, "aidlc-screen-specs", "Designer", "Design lead", !$.T(has_ui));
  const html = glob.glob(J("design", "html", "*.html")).filter((f) => !$.endswith(f, "index.html"));
  const tr = read(J("design", "traceability.md"));
  const trs = ($.T(re.search(String.raw`Result:\s*PASS`, tr)) ? "validated" : ($.T(tr) ? "draft" : "missing"));
  step(P, "HTML designs", (!(html.length > 0) ? "missing" : (trs === "validated" ? "validated" : "draft")), `${$.str($.len(html))} screens`, "aidlc-html-design", "Designer", "Design lead", !$.T(has_ui));
  const crit = J("design", "critique.md");
  const crows = S.table_rows(read(crit), String.raw`^DC-\d+$`);
  const undecided = $.sum($.arr(crows).filter((r) => $.in_($.lower($.strip($.get(r, "decision", ""))), $.tuple(["", "open", "fix"]))).map((r) => 1));
  step(P, "Design critique", (!$.T(exists(crit)) ? "missing" : ($.T(undecided) ? "draft" : "validated")), ($.T(exists(crit)) ? `${$.str($.len(crows))} findings, ${$.str(undecided)} undecided` : ""), "aidlc-design-critique", "Designer", "Design lead", true);
  step(P, "Design traceability", trs, (trs === "validated" ? "Result: PASS" : ($.T(tr) ? "Result: FAIL" : "not run")), "aidlc-design-traceability", "Designer", "Design lead", !$.T(has_ui));
  const [arch, note] = [J("construction", "architecture.md"), J("construction", "design-note.md")];
  const by_note = (!$.T(exists(arch)) && exists(note));  // enough when the system's shape does not change, as the G2 pack says
  step(P, "Architecture", doc_state(($.T(by_note) ? note : arch)), ($.T(by_note) ? "design-note.md" : ""), "aidlc-architecture-design", "Architect", "Architect");
  const adrs = glob.glob(os.path.join(adr_dir(R), "[0-9][0-9][0-9][0-9]-*.md"));
  const prop = $.sum(adrs.filter((f) => $.T(re.search(String.raw`(?mi)^Status:\s*proposed`, read(f)))).map((f) => 1));
  // A design note says for each decision whether it needs an ADR. When none does, or G2 has been approved on what is there,
  // a missing one is not what comes next.
  const wants_adr = $.arr(S.table_rows(read(note), String.raw`^D-\d+$`)).some((r) => $.startswith($.lower($.strip($.get(r, "adr needed", ""))), "yes"));
  const no_adr = $.or($.and(by_note, () => !wants_adr), () => $.startswith($.lower($.get($.get(latest, "G2", $.dict()), "decision", "")), "approved"));
  step(P, "Decision records (ADR)", (!(adrs.length > 0) ? "missing" : ($.T(prop) ? "draft" : "validated")), (`${$.str($.len(adrs))} ADRs, ${$.str(prop)} proposed` + ($.T(by_note) && !wants_adr && !(adrs.length > 0) ? "; no decision of the design note needs one" : "")), "aidlc-adr-records", "Architect", "Architect", $.and(no_adr, () => !(adrs.length > 0)));
  const oas = glob.glob(J("construction", "*", "openapi.y*ml"));
  const protos = glob.glob(J("construction", "*", "*.proto"));
  const dms = glob.glob(J("construction", "*", "domain-model.md"));
  // Validated only when every unit that needs one has a domain model and each says Status: Validated.
  // A unit the Architect marked "no API" / "no unit design" (an ops or docs unit) needs none.
  const no_design = $.len($.at(S.not_applicable(R), "units"));
  const need = $.max(((n_uow || 0) - no_design), 0);
  const n_val = $.sum(dms.filter((f) => doc_state(f) === "validated").map((f) => 1));
  const ud = (!(dms.length > 0) ? "missing" : ($.T(need) && $.ge(n_val, need) ? "validated" : "draft"));
  const contracts = ($.join(", ", $.arr($.tuple([(oas.length > 0 ? `${$.str($.len(oas))} OpenAPI` : ""), (protos.length > 0 ? `${$.str($.len(protos))} proto` : "")])).filter((x) => $.T(x))) || "no contracts");
  step(P, "Unit design (domain + API)", ud, ((`${$.str($.len(dms))} of ${$.str($.or(need, () => "?"))} units` + (no_design ? ` (+${$.str(no_design)} need none)` : "")) + `, ${$.str(n_val)} validated, ${contracts}`), "aidlc-domain-api-design", "Architect", "Architect");
  const tm = J("construction", "threat-model.md");
  const n_tm = $.len($.set(re.findall(String.raw`(?m)^\|\s*(TM-\d+)`, read(tm))));
  const n_tm_open = $.len(re.findall(String.raw`(?mi)^\|\s*TM-\d+.*\|\s*open\s*\|\s*$`, read(tm)));
  step(P, "Threat model", doc_state(tm), (n_tm ? `${$.str(n_tm)} threats, ${$.str(n_tm_open)} open` : ""), "aidlc-threat-model", "Architect", "Architect", true);
  const tp_ = J("qa", "test-plan.md");
  step(P, "Test strategy", doc_state(tp_), "", "aidlc-test-strategy", "QA", "QA lead + PO");
  const tcf = J("qa", "test-cases.md");
  const n_tc = $.len($.set(re.findall(String.raw`(?m)^\|\s*(TC-\d+)`, read(tcf))));
  step(P, "Test cases from ACs", (!n_tc ? "missing" : doc_state(tcf)), `${$.str(n_tc)} cases`, "aidlc-test-case-design", "QA", "QA lead");
  const tasks = J("construction", "tasks.md");
  const prog = tasks_progress(tasks);
  step(P, "Task breakdown (bolts)", (!$.T(prog) ? "missing" : doc_state(tasks)), ($.T(prog) ? `${$.str($.at(prog, "tasks"))} tasks` : ""), "aidlc-task-breakdown", "Architect + Developer", "Architect + team");
  gate("G2");
  // ---- Phase 3 Develop
  P = "3 Develop";
  if ($.T(prog) && $.T($.at(prog, "tasks"))) {
    ist = ($.eq($.at(prog, "done"), $.at(prog, "tasks")) ? "validated" : ($.T($.at(prog, "started")) ? "draft" : "missing"));
    idt = (`${$.str($.at(prog, "done"))}/${$.str($.at(prog, "tasks"))} tasks done, ${$.str($.at(prog, "pct"))}% of effort (${$.fmt($.at(prog, "done_hours"), "g")}/${$.fmt($.at(prog, "total_hours"), "g")}h)` + ($.T($.at(prog, "blocked")) ? `, ${$.str($.at(prog, "blocked"))} blocked` : ""));
  } else {
    [ist, idt] = ["missing", ""];
  }
  step(P, "Implementation (TDD, review, delivery)", ist, idt, "aidlc-task-implementation", "Developer", "");
  // Task drift: a task still `todo` while a commit on the main branch names it. Status is the Developer's
  // to set; this only points at the mismatch (a hint, so it never changes a step's state).
  let drift = [];
  if ($.T(prog) && $.T($.at(prog, "tasks"))) {
    branch = $.or($.get($.at(aidlc_config.load(R), "project"), "default_branch"), () => "main");
    named = S.task_commits(R, branch);
    drift = $.arr(S.tasks(R)).filter((t) => $.at(t, "status") === "todo" && $.in_($.at(t, "id"), named)).map((t) => `${$.str($.at(t, "id"))} (${$.join(", ", $.slice($.at(named, $.at(t, "id")), null, 3))})`);
  }
  const n_g3 = $.sum($.arr(gate_rows).filter((r) => $.startswith($.get(r, "gate", ""), "G3") && $.startswith($.lower($.get(r, "decision", "")), "approved")).map((r) => 1));
  // One G3 per change, so it is no single step; but with every task done and none recorded, it is what comes next.
  const unreviewed = $.bool($.and(prog, () => $.and($.at(prog, "tasks"), () => ($.eq($.at(prog, "done"), $.at(prog, "tasks")) && !$.T(n_g3)))));
  gate("G3", !unreviewed, (`${$.str(n_g3)} code review approvals recorded (one per change)` + (unreviewed ? `; ${$.str($.at(prog, "done"))} task(s) done with no review by a person` : "")));
  // ---- Phase 4 Launch
  P = "4 Launch";
  const rs = J("qa", "results.csv");
  const nres = ($.T(exists(rs)) ? $.max(0, ($.len($.splitlines($.strip(read(rs)))) - 1)) : 0);
  const rr = read(J("qa", "release-readiness.md"));
  step(P, "Test execution and defects", (!$.T(nres) ? "missing" : ($.T(rr) ? "validated" : "draft")), `${$.str(nres)} result rows, ${$.str($.len(glob.glob(J("qa", "defects", "DEF-*.md"))))} defects`, "aidlc-test-execution", "QA", "QA lead");
  step(P, "Design review of the build", doc_state(J("qa", "design-review.md")), "", "aidlc-design-traceability (verify)", "Designer", "Design lead", !$.T(has_ui));
  const m = re.search(String.raw`Recommendation:\s*(GO(?: with accepted risks)?|NO-GO)`, rr);
  // A GO is QA's recommendation; the report is validated when its Status line says so, like any document (R4)
  step(P, "Release readiness", (!$.T(m) ? "missing" : ($.startswith(m.group(1), "NO") ? "draft" : doc_state(J("qa", "release-readiness.md")))), ($.T(m) ? m.group(1) : ""), "aidlc-release-readiness", "QA", "PO + QA lead");
  gate("G4");
  step(P, "Observability and SLOs", doc_state(J("operations", "observability.md")), "", "aidlc-observability-slo", "Operations", "SRE lead");
  const rb = S.runbooks(R);
  step(P, "Runbooks and incident process", (!$.T(rb) ? "missing" : doc_state(J("operations", "incident-process.md"))), `${$.str($.len(rb))} runbooks`, "aidlc-incident-response", "Operations", "SRE lead");
  step(P, "Deployment plan", doc_state(J("operations", "deployment-plan.md")), "", "aidlc-deployment-plan", "Operations", "release approver");
  gate("G5");
  // ---- Phase 5 Curate
  P = "5 Curate";
  const pm = glob.glob(J("operations", "postmortems", "PM-*.md"));
  step(P, "Incidents and postmortems", (pm.length > 0 ? "validated" : "missing"), `${$.str($.len(pm))} postmortems`, "aidlc-incident-response", "Operations", "SRE lead", true);
  step(P, "Retrospective", doc_state(J("operations", "retro.md")), "", "aidlc-retrospective", "Operations + PO", "the team", true);
  const fb = exists(J("operations", "feedback", "triage.md"));
  step(P, "Feedback triage and next intent", ($.T(fb) ? "validated" : "missing"), ($.T(fb) ? "triage present" : "not done"), "aidlc-ops-feedback-loop", "Operations + PO", "Product Owner", true);
  // ---- staleness: upstream newer than downstream
  const stale = [];
  const pairs = [
    $.tuple([req, tasks, "requirements newer than tasks"]), $.tuple([arch, tasks, "architecture newer than tasks"]),
    $.tuple([st, tcf, "stories newer than test cases"]), $.tuple([req, tcf, "requirements newer than test cases"]),
    $.tuple([st, J("design", "traceability.md"), "stories newer than design traceability"]),
    $.tuple([J("inception", "change-requests.md"), tasks, "change requests newer than tasks"]),
    $.tuple([J("inception", "change-requests.md"), tcf, "change requests newer than test cases"]),
    $.tuple([arch, tm, "architecture newer than the threat model"]),
    $.tuple([tcf, J("qa", "release-readiness.md"), "test cases newer than release readiness"]),
    $.tuple([rs, J("qa", "release-readiness.md"), "results newer than release readiness"]),
  ];
  for ([up, down, msg] of $.iter(pairs)) {
    if ($.T(exists(up)) && $.T(exists(down)) && $.gt(mtime(up), $.plus(mtime(down), 1))) {
      $.append(stale, msg);
    }
  }
  const approved = $.set($.arr($.items(latest)).filter(([g, r]) => $.startswith($.lower($.get(r, "decision", "")), "approved")).map(([g, r]) => g));
  // A draft step does not block once the gate that covers its phase is approved; it is still listed. A missing one
  // stops blocking when a later gate is approved too: people went on without it, so it is not the next thing to do.
  const past = (g) => ($.in_(g, approved) && (g === "G5" || $.arr(approved).some((x) => $.gt(x, g))));
  let nxt = $.first(steps, (s) => (!$.T($.at(s, "optional")) && $.at(s, "state") !== "validated" && !($.at(s, "state") === "draft" && $.in_($.get(s, "covered_by"), approved)) && !($.at(s, "state") === "missing" && $.T(past($.or($.get(s, "covered_by"), () => "-"))))), (s) => s, null);
  const skipped = steps.filter((s) => $.at(s, "state") === "missing" && !$.T($.at(s, "optional")) && $.T(past($.or($.get(s, "covered_by"), () => "-")))).map((s) => `${$.str($.at(s, "step"))} (${$.str($.at(s, "covered_by"))})`);
  // Drafts become Validated through their gate (R4). Once nothing required is missing before it, the next step
  // is the gate, not another run of the skill that wrote the draft.
  if ($.T(nxt) && $.at(nxt, "state") === "draft" && $.in_($.get(nxt, "covered_by"), $.tuple(["G1", "G2", "G4"])) && !$.in_("NO-GO", $.at(nxt, "detail"))) {
    at = $.first($.enumerate(steps), ([i, s]) => ($.startswith($.at(s, "step"), $.at(nxt, "covered_by"))), ([i, s]) => i);
    if (!($.arr($.slice(steps, null, at)).some((s) => ($.at(s, "phase") !== "Gate") && ($.at(s, "state") === "missing" && !$.T($.at(s, "optional"))))) && !($.at(nxt, "covered_by") === "G4" && $.startswith($.at(nxt, "step"), "Test execution"))) {
      nxt = $.at(steps, at);
    }
  }
  // Strict mode: a gate approved in advance is what people decide next, not the documents that were skipped before it
  const held = $.first(steps, (s) => ($.eq($.at(s, "state"), S.IN_ADVANCE)), (s) => s, null);
  if ($.T(held) && $.T(nxt) && $.lt($.index(steps, nxt), $.index(steps, held))) {
    nxt = held;
  }
  const cfg = aidlc_config.load();
  const early = ($.T(a.in_overview) ? "" : aidlc_develop.built_early(R, cfg));
  const code = ($.T(a.in_overview) ? [] : aidlc_develop.built(R, cfg));
  if ($.T(code) && !$.T($.bitand(approved, $.set(["G2", "G3", "G4", "G5"]))) && $.T(nxt) && ($.in_($.at(nxt, "phase"), $.tuple(["1 Analyze", "2 Ideate", "3 Develop"])) || $.in_($.slice($.at(nxt, "step"), null, 2), $.tuple(["G1", "G2"])) || nxt === held)) {
    nxt = built_step($.len(code));
  }
  if ($.method(a, "format") === "json") {
    $.print(json.dumps($.dict({ steps: steps, stale: stale, task_drift: drift, built_early: early, next: nxt }), { indent: 2 }));
    return;
  }
  $.print(`# AI-DLC status (${$.str(R)})\n\n| Phase | Step | State | Detail | Skill | Role | Approves |\n|---|---|---|---|---|---|---|`);
  for (s of $.iter(steps)) {
    opt = ($.T($.at(s, "optional")) ? " (optional)" : "");
    $.print(`| ${$.str($.at(s, "phase"))} | ${$.str($.at(s, "step"))}${opt} | ${$.str($.at(s, "state"))} | ${$.str($.at(s, "detail"))} | ${$.str($.at(s, "skill"))} | ${$.str($.at(s, "role"))} | ${$.str($.at(s, "approver"))} |`);
  }
  if (!$.T(has_ui)) {
    $.print("\nNote: no design/ folder, so the design track is optional. Run it if the change has a UI.");
  }
  const crs = $.arr(table_rows(read(J("inception", "change-requests.md")), String.raw`^CR-\d+`)).filter((r) => $.in_("proposed", $.lower($.get(r, "status", ""))));
  if (crs.length > 0) {
    $.print(`\nChange requests waiting for a decision: ${$.join(", ", crs.map((r) => $.get(r, "cr", "")))} (aidlc-change-request).`);
  }
  if (drift.length > 0) {
    $.print(`\nTask status may have drifted: ${$.join("; ", drift)} still todo, but a commit on ${$.str(branch)} names it. The Developer confirms and sets the status (tasks_tool.mjs status).`);
  }
  if ($.T(early)) {
    $.print(`\nBuilt before Spec Freeze (R1): ${$.str(early)}. Tasks are done, so the approver decides on a spec that is already code: say so when you present the gate, and note it in the gate row.`);
  }
  if (stale.length > 0) {
    $.print((("\nPossibly stale: " + $.join("; ", stale)) + ". Re-run the downstream skill or its check."));
  }
  if (skipped.length > 0) {
    $.print(`\nApproved without: ${$.join(", ", skipped)}.`);
  }
  $.print();
  if ($.T(nxt)) {
    if ($.at(nxt, "phase") === "Built") {
      $.print(`Next step: ${$.str($.at(nxt, "step"))} (${$.str($.at(nxt, "state"))}). One page with every open gate: aidlc_gate.mjs all --root ${$.str($.slice(os.path.basename(os.path.normpath(R)), null, 3))}. Decided by: the people named there, gate by gate.`);
    } else if ($.at(nxt, "phase") === "Gate") {
      $.print(`Next step: ${$.str($.at(nxt, "step"))} (${$.str($.at(nxt, "state"))}). Prepare the gate pack and get approval from: ${$.str($.at(nxt, "approver"))}.`);
    } else {
      verb = $.get($.dict({ missing: "Run", draft: "Finish and validate" }), $.at(nxt, "state"), "Continue");
      $.print(`Next step: Phase ${$.str($.at(nxt, "phase"))} / ${$.str($.at(nxt, "step"))} (${$.str($.at(nxt, "state"))}). ${$.str(verb)} ${$.str($.at(nxt, "skill"))} as ${$.str($.at(nxt, "role"))}. Validated by: ${$.str($.or($.at(nxt, "approver"), () => "team"))}.`);
    }
  } else {
    $.print("All required steps and gates are done. Run aidlc-ops-feedback-loop to start the next cycle.");
  }
  $.print("(Script results are evidence; only rows in gates.md are approvals.)");
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
