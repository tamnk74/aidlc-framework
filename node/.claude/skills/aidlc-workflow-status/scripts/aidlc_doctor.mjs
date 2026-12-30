#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-workflow-status/scripts/aidlc_doctor.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "./aidlc_rt.mjs";
import * as S from "./aidlc_specs.mjs";
import * as aidlc_config from "./aidlc_config.mjs";
import * as aidlc_develop from "./aidlc_develop.mjs";
const { argparse, filecmp, json, os, re, shutil, sys } = $.std;
const __file__ = $.file(import.meta.url);
const __doc__ = `Health check of the AI-DLC framework files and of the specs written with it.

Usage:
  aidlc_doctor.mjs [--scope framework|specs|all] [--root 003] [--format md|json]
  aidlc_doctor.mjs --sync-mirror        # copy skills_dir and agents_dir into every mirror_dirs entry

Framework checks: the mirror copies match, every skill the map names is installed (and the other
way round), SKILL.md front matter, script paths and persona names cited in the docs exist, rule
numbers cited exist, every \`/aidlc...\` command the docs tell a person to type is installed, the guard hook is registered and
present, every script compiles.
Specs checks: config, ADR numbering and index, the feature index, gate log rows, \`Validated\`
documents without an approved gate (R4), duplicate IDs, references to IDs that do not exist,
change requests and defects in a known state; gates approved by delegation, tasks done with no G3, and product
code on this branch that is in no lane (a warning; \`[develop] lane = "fail"\` or strict mode makes it an error).

ERROR means a rule of the framework is broken or a link points nowhere. WARN is worth a look.
Exit 1 on any ERROR. The doctor only reports: it never edits a spec, a status or the gate log.
`;

export const IGNORE = $.set(["__pycache__", ".DS_Store"]);
export const OURS = $.at(os.path.splitext(__file__), 1);  // the framework's scripts here: .py, or .mjs in the Node.js version
export const DECISIONS = $.tuple(["approved", "approved-with-conditions", "rejected"]);
export const ADR_STATES = $.tuple(["proposed", "accepted", "deprecated", "superseded", "rejected"]);
export const DEFECT_STATES = $.tuple(["open", "in-progress", "fixed", "reopened", "closed", "accepted"]);
export const CR_STATES = $.tuple(["proposed", "approved", "rejected", "built", "verified"]);
// Document -> the gate whose approval lets it say `Validated`.
export const GATED = [
  $.tuple([$.tuple(["inception", "requirements.md"]), "G1"]), $.tuple([$.tuple(["construction", "architecture.md"]), "G2"]),
  $.tuple([$.tuple(["construction", "threat-model.md"]), "G2"]), $.tuple([$.tuple(["qa", "test-plan.md"]), "G2"]), $.tuple([$.tuple(["qa", "test-cases.md"]), "G2"]),
  $.tuple([$.tuple(["construction", "tasks.md"]), "G2"]), $.tuple([$.tuple(["qa", "release-readiness.md"]), "G4"]),
  $.tuple([$.tuple(["operations", "deployment-plan.md"]), "G5"]),
];
export class Report {
  constructor() {
    const self = this;
    self.items = [];
  }

  error(area, msg) {
    const self = this;
    $.append($.method(self, "items"), $.dict({ level: "ERROR", area: area, message: msg }));
  }

  warn(area, msg) {
    const self = this;
    $.append($.method(self, "items"), $.dict({ level: "WARN", area: area, message: msg }));
  }

}

export function tree(root) {
  let p;
  const out = $.dict();
  for (const [base, sub, files] of $.iter(os.walk(root))) {
    $.refill(sub, $.arr(sub).filter((s) => !$.in_(s, IGNORE)));
    for (const f of $.iter(files)) {
      if (!$.in_(f, IGNORE)) {
        p = os.path.join(base, f);
        $.put(out, os.path.relpath(p, root), p);
      }
    }
  }
  return out;
}

/** (source folder, mirror folder) for skills and agents in each mirror. */
export function* framework_pairs(cfg) {
  let src;
  const root = $.at(cfg, "_repo_root");
  for (const m of $.iter($.at($.at(cfg, "framework"), "mirror_dirs"))) {
    for (const key of $.iter($.tuple(["skills_dir", "agents_dir"]))) {
      src = os.path.join(root, $.at($.at(cfg, "framework"), key));
      yield $.tuple([src, os.path.join(root, m, os.path.basename(src))]);
    }
  }
}

export function check_framework(cfg, rep) {
  let title, wording, rel, a, b, diff, s, head, fm, name, text, n, said, settings, entries, on, p, e;
  const root = $.at(cfg, "_repo_root");
  const [skills_dir, agents_dir] = $.unpack($.arr($.tuple(["skills_dir", "agents_dir"])).map((k) => os.path.join(root, $.at($.at(cfg, "framework"), k))), 2);
  const older = aidlc_config.newer_framework(cfg);
  if ($.T(older)) {
    rep.warn("framework", older);
  }
  // 1. mirrors
  for (const [src, dst] of $.iter(framework_pairs(cfg))) {
    [a, b] = [tree(src), tree(dst)];
    diff = $.sorted($.plus($.plus($.arr(a).filter((k) => !$.in_(k, b)), $.arr(b).filter((k) => !$.in_(k, a))), $.arr(a).filter((k) => $.in_(k, b) && !$.T(filecmp.cmp($.at(a, k), $.at(b, k), { shallow: false })))));
    if (diff.length > 0) {
      rep.error("mirror", (((`${os.path.relpath(dst, root)} differs from ${os.path.relpath(src, root)} in ${$.str($.len(diff))} file(s): ` + $.join(", ", $.slice(diff, null, 6))) + ($.len(diff) > 6 ? " ..." : "")) + ". Run `aidlc_doctor.mjs --sync-mirror`"));
    }
  }
  // 2. skills and the skill map
  const installed = (os.path.isdir(skills_dir) ? $.sorted($.arr(os.listdir(skills_dir)).filter((d) => os.path.isfile(os.path.join(skills_dir, d, "SKILL.md")))) : []);
  const here = os.path.dirname(os.path.abspath(__file__));
  const fw_text = S.read(os.path.join(here, "..", "references", "framework.md"));
  const map_text = S.read(os.path.join(here, "..", "references", "skill-map.md"));
  const named = (text) => $.set(re.findall(String.raw`\b((?:aidlc|design-hub)-[a-z-]+[a-z])\b`, text));
  const agents = (os.path.isdir(agents_dir) ? $.sorted($.arr(os.listdir(agents_dir)).filter((f) => $.endswith(f, ".md")).map((f) => $.slice(f, null, -3))) : []);
  // Slash commands (.claude/commands/aidlc*.md) are entry points a person types; the skill map lists them.
  const commands_dir = os.path.join(os.path.dirname(skills_dir), "commands");
  const commands = (os.path.isdir(commands_dir) ? $.sorted($.arr(os.listdir(commands_dir)).filter((f) => $.startswith(f, "aidlc") && $.endswith(f, ".md")).map((f) => $.slice(f, null, -3))) : []);
  const known = $.bitor($.bitor($.set(installed), $.set(agents)), $.set(commands));
  const ours = installed.filter((s) => $.startswith(s, $.tuple(["aidlc-", "design-hub-"])));
  for (s of $.iter(ours)) {
    if (!$.in_(s, named(map_text))) {
      rep.warn("skill map", `skill ${$.str(s)} is installed but not in skill-map.md`);
    }
    if (!$.in_(s, named(fw_text))) {
      rep.warn("framework", `skill ${$.str(s)} is installed but framework.md never names it`);
    }
    head = S.read(os.path.join(skills_dir, s, "SKILL.md"));
    fm = re.match(String.raw`---\n(.*?)\n---`, head, re.S);
    name = ($.T(fm) ? re.search(String.raw`(?m)^name:\s*(.+)$`, fm.group(1)) : null);
    if (!$.T(fm) || !$.T(name) || $.strip(name.group(1)) !== s) {
      rep.error("skill", `${$.str(s)}/SKILL.md: front matter \`name:\` must be \`${$.str(s)}\``);
    }
    if ($.T(fm) && !$.T(re.search(String.raw`(?m)^description:\s*\S`, fm.group(1)))) {
      rep.error("skill", `${$.str(s)}/SKILL.md: no description, so nothing will trigger it`);
    }
  }
  // 3. names and paths cited in the docs
  const docs = $.dict(ours.map((s) => [os.path.join(skills_dir, s, "SKILL.md"), s]));
  $.update(docs, $.dict(agents.map((a) => [os.path.join(agents_dir, $.plus(a, ".md")), a])));
  $.put(docs, os.path.join(here, "..", "references", "framework.md"), "framework.md");
  $.put(docs, os.path.join(here, "..", "references", "skill-map.md"), "skill-map.md");
  $.update(docs, $.dict($.arr($.tuple(["theory.md", "principles.md", "policy.md", "rules.md", "maturity.md", "capabilities.md"])).map((n) => [os.path.join(here, "..", "references", n), n])));
  $.update(docs, $.dict(commands.map((c) => [os.path.join(commands_dir, $.plus(c, ".md")), `/${$.str(c)}`])));  // skills a command runs must exist
  const rules = $.set(re.findall(String.raw`(?m)^- \*\*R(\d+)\b`, fw_text).map((n) => $.int(n)));
  const scripts = $.set($.arr($.values(tree(skills_dir))).filter((p) => $.endswith(p, OURS)).map((p) => os.path.basename(p)));
  for (const [path, label] of $.iter($.items(docs))) {
    text = S.read(path);
    for (n of $.iter($.sorted($.minus(named(text), known)))) {
      if ($.endswith(n, "-agent") || $.in_(n, named(map_text)) || $.T(re.search(`\`${$.str(n)}\``, text))) {
        rep.error("reference", `${$.str(label)} names \`${$.str(n)}\`, which is not an installed skill or persona`);
      }
    }
    for (const rel of $.iter($.sorted($.set(re.findall(String.raw`\.claude/skills/([\w-]+/(?:scripts|references)/[\w.-]+\.\w+)`, text))))) {
      if (!os.path.isfile(os.path.join(skills_dir, rel))) {
        rep.error("reference", `${$.str(label)} cites ${$.str(rel)}, which does not exist`);
      }
    }
    for (name of $.iter($.sorted($.set(re.findall(`\`(\\w+\\${$.str(OURS)})\\b`, text))))) {
      if (!$.in_(name, scripts)) {
        rep.error("reference", `${$.str(label)} cites the script ${$.str(name)}, which no skill has`);
      }
    }
    if ($.T(rules)) {
      for (n of $.iter($.sorted($.minus($.set(re.findall(String.raw`\bR(\d{1,2})\b(?!-)`, text).map((x) => $.int(x))), rules)))) {
        if ($.le(n, 30)) {
          rep.error("reference", `${$.str(label)} cites rule R${$.str(n)}; the framework defines R1-R${$.str($.max(rules))}`);
        }
      }
      for (const m of $.iter(re.findall(String.raw`R1-R(\d+)`, text))) {
        if (!$.eq($.int(m), $.max(rules))) {
          rep.warn("reference", `${$.str(label)} says rules R1-R${$.str(m)}; the framework defines R1-R${$.str($.max(rules))}`);
        }
      }
    }
  }
  // rules.md explains the rules one by one, and quotes each as framework.md words it
  const detail = S.read(os.path.join(here, "..", "references", "rules.md"));
  for ([n, title, wording] of $.iter(($.T(detail) ? re.findall(String.raw`(?m)^- \*\*R(\d+) ([^*]+?)\.\*\* (.+)$`, fw_text) : $.tuple([])))) {
    said = re.search(`(?m)^## R${$.str(n)} ${re.escape(title)}\\n\\n> (.+)$`, detail);
    if (!$.T(said)) {
      rep.error("reference", `rules.md has no section \`## R${$.str(n)} ${$.str(title)}\` that starts with the rule's wording`);
    } else if ($.strip(said.group(1)) !== $.strip(wording)) {
      rep.error("reference", `rules.md quotes R${$.str(n)} differently from framework.md section 7: change both together`);
    }
  }
  // 4. slash commands a person is told to type
  const typed = $.dict(docs);
  $.update(typed, $.dict($.arr($.tuple([
    $.tuple(["docs", "aidlc", "COMMANDS.md"]), $.tuple(["docs", "aidlc", "README.md"]),
    $.tuple([".claude", "CLAUDE.md"]),
  ])).map((p) => [os.path.join(root, ...$.arr(p)), $.join("/", p)])));
  if (commands.length > 0) {
    for (const [path, label] of $.iter($.items(typed))) {
      for (n of $.iter($.sorted($.minus($.set(re.findall("`/(aidlc(?:-[a-z]+)*)(?=[\\s`])", S.read(path))), $.set(commands))))) {
        rep.error("reference", `${$.str(label)} tells people to type /${$.str(n)}, which is not in ${os.path.relpath(commands_dir, root)}`);
      }
    }
  }
  // 5. the guard hook
  const claude = os.path.dirname(skills_dir);
  const guard = os.path.join(claude, "hooks", "aidlc_guard.mjs");
  try {
    settings = json.loads($.or(S.read(os.path.join(claude, "settings.json")), () => "{}"));
    entries = $.get($.get(settings, "hooks", $.dict()), "PreToolUse", []);
    on = $.arr(entries).some((e) => $.arr($.get(e, "hooks", [])).some((h) => $.in_("aidlc_guard.mjs", $.str($.get(h, "command", "")))));
    if (on && !os.path.isfile(guard)) {
      rep.error("guard", "settings.json loads hooks/aidlc_guard.mjs, which does not exist: nothing is guarded. Run the installer's `upgrade --restore`");
    } else if (on && $.T($.get(settings, "disableAllHooks"))) {
      rep.error("guard", "settings.json sets disableAllHooks: the guard does not run");
    } else if (os.path.isfile(guard) && !on) {
      rep.warn("guard", "the guard is installed but not registered in settings.json: pushes, merges and gate-log edits by an agent are not stopped");
    }
  } catch ($$e) {
    if ($.is_error($$e, $.ValueError, $.AttributeError, $.TypeError)) {
      rep.warn("guard", "settings.json could not be read, so the guard cannot be confirmed");
    } else {
      throw $$e;
    }
  }
  // 6. scripts compile
  for ([rel, p] of $.iter($.sorted($.items(tree(skills_dir))))) {
    if ($.endswith(p, OURS)) {
      try {
        $.compile(S.read(p), p, "exec");
      } catch ($$e) {
        if ($.is_error($$e, $.SyntaxError)) {
          e = $$e;
          rep.error("script", `${$.str(rel)}: ${$.str(e.msg)} (line ${$.str(e.lineno)})`);
        } else {
          throw $$e;
        }
      }
    }
  }
}

export function check_system(cfg, rep) {
  let files, seen, f, m, index, F, name;
  for (const msg of $.iter(aidlc_config.validate(cfg))) {
    rep.error("config", msg);
  }
  const root = aidlc_config.specs_root(cfg);
  const adr = os.path.join(root, $.at($.at(cfg, "specs"), "adr_dir"));
  if (os.path.isdir(adr)) {
    files = $.sorted($.arr(os.listdir(adr)).filter((f) => $.T(re.match(String.raw`\d{4}-.*\.md$`, f))));
    seen = $.dict();
    for (f of $.iter(files)) {
      if ($.in_($.slice(f, null, 4), seen)) {
        rep.error("ADR", `number ${$.str($.slice(f, null, 4))} is used twice: ${$.str($.at(seen, $.slice(f, null, 4)))} and ${$.str(f)}. An ADR-${$.str($.slice(f, null, 4))} reference is ambiguous; the Architect decides which keeps the number`);
      }
      $.put(seen, $.slice(f, null, 4), f);
      m = re.search(String.raw`(?mi)^Status:\s*([a-z]+)`, S.read(os.path.join(adr, f)));
      if (!$.T(m) || !$.in_($.lower(m.group(1)), ADR_STATES)) {
        rep.error("ADR", `${$.str(f)}: Status must start with one of ${$.join(", ", ADR_STATES)}`);
      }
    }
    index = S.read(os.path.join(adr, "README.md"));
    for (f of $.iter(files)) {
      if ($.gt($.count(index, `(${$.str(f)})`), 1)) {
        rep.warn("ADR", `${$.str(f)} is in the ADR index twice; run \`adr_new.mjs ${os.path.relpath(adr)} --reindex\``);
      }
      if (!$.in_(f, index)) {
        rep.warn("ADR", `${$.str(f)} is not in the ADR index; run \`adr_new.mjs ${os.path.relpath(adr)} --reindex\``);
      }
    }
  }
  const readme = S.read(os.path.join(root, "README.md"));
  for (F of $.iter(S.feature_folders(root))) {
    name = os.path.basename(F);
    if ($.T(readme) && !$.in_(`(${$.str(name)}/)`, readme)) {
      rep.warn("index", `${$.str(name)} has no row in the specs README feature table`);
    }
  }
  for (name of $.iter(re.findall(String.raw`\]\((\d{3}-[\w-]+)/\)`, readme))) {
    if (!os.path.isdir(os.path.join(root, name))) {
      rep.error("index", `the specs README lists ${$.str(name)}, which has no folder`);
    }
  }
  const rows = re.findall(String.raw`(?m)^\|\s*\[\d{3}\]\((\d{3}-[\w-]+)/\)`, readme);
  for (name of $.iter($.sorted($.set(rows.filter((r) => $.gt($.count(rows, r), 1)))))) {
    rep.error("index", `${$.str(name)} has more than one row in the specs README (a merge kept both); keep the newer one`);
  }
  const nums = $.arr(S.feature_folders(root)).map((F) => $.slice(os.path.basename(F), null, 3));
  for (const n of $.iter($.sorted($.set(nums.filter((n) => $.gt($.count(nums, n), 1)))))) {
    rep.error("index", `feature number ${$.str(n)} is used by more than one folder`);
  }
}

/** A number this checkout uses that another worktree or branch gave to something else. */
export function check_parallel(cfg, rep) {
  let name, by_number, where, here, away;
  const specs = $.at($.at(cfg, "specs"), "root");
  for (const [what, rel, digits] of $.iter($.tuple([$.tuple(["feature", specs, 3]), $.tuple(["ADR", os.path.join(specs, $.at($.at(cfg, "specs"), "adr_dir")), 4])]))) {
    by_number = $.dict();
    for ([name, where] of $.iter($.items(aidlc_config.names_everywhere(rel, cfg)))) {
      if ($.T(re.match(`\\d{${$.str(digits)}}-`, name))) {
        $.put($.setdefault(by_number, $.slice(name, null, digits), $.dict()), name, where);
      }
    }
    for (const [n, names] of $.iter($.sorted($.items(by_number)))) {
      here = $.arr($.items(names)).filter(([x, where]) => $.in_("here", where)).map(([x, where]) => x);
      away = $.arr($.items(names)).filter(([x, where]) => !$.in_("here", where)).map(([x, where]) => `${$.str(x)} (${$.str($.at(where, 0))})`);
      if (here.length > 0 && away.length > 0) {
        rep.warn("parallel", `${$.str(what)} ${$.str(n)} is ${$.str($.at(here, 0))} here but also ${$.join(", ", away)}; renumber the one not on main before merging (\`aidlc_config.mjs next\`)`);
      }
    }
  }
}

export function check_feature(F, cfg, rep) {
  let i, u, r, where, who, p, label, d, sid, t, cr, words, by;
  const name = os.path.basename(os.path.normpath(F));
  const J = (...x) => os.path.join(F, ...$.arr(x));
  const E = (msg) => rep.error(name, msg);
  const W = (msg) => rep.warn(name, msg);
  const log = J($.at($.at(cfg, "specs"), "gate_log"));
  if (!os.path.isfile(log)) {
    W(`no ${$.str($.at($.at(cfg, "specs"), "gate_log"))}: gate decisions have nowhere to go`);
  }
  const rows = S.gate_rows(F, $.at($.at(cfg, "specs"), "gate_log"));  // as written: a feature merged long ago must not turn the doctor red
  const held = ($.T(S.unread(rows)) ? aidlc_config.strict(cfg) : "");
  const ok = $.dict();
  for ([i, r] of $.iter($.enumerate(rows, 1))) {
    where = `gate log row ${$.str(i)} (${$.str($.at(r, "gate"))})`;
    if (!$.in_($.at(r, "decision"), DECISIONS)) {
      E(`${where}: decision '${$.str($.at(r, "decision"))}' is not one of ${$.join(", ", DECISIONS)}`);
    }
    if (!$.T(re.match(String.raw`\d{4}-\d{2}-\d{2}$`, $.get(r, "date", "")))) {
      E(`${where}: date '${$.str($.get(r, "date", ""))}' is not YYYY-MM-DD`);
    }
    who = $.strip($.get(r, "approver", ""));
    if (!who || $.in_(who, $.tuple(["-", "?", "TBD"])) || $.startswith(who, "<") || $.T(re.search(String.raw`(?i)\b(claude|the ai|assistant|orchestrator)\b`, who))) {
      E(`${where}: approver '${who}' is not a named person (R4)`);
    }
    if ($.at(r, "decision") === "approved-with-conditions" && !$.strip($.get(r, "notes", ""))) {
      W(`${where}: approved with conditions, but Notes lists none`);
    }
    if ($.in_(r, S.unread(rows))) {
      W((`${where}: approved by delegation: no person read it` + ($.T(held) ? `. Strict mode is on (${$.str(held)}), so it does not count` : "")));
    }
    if (!$.strip($.get(r, "evidence", ""))) {
      W(`${where}: no evidence recorded`);
    }
    if ($.startswith($.at(r, "decision"), "approved")) {
      $.setdefault(ok, $.at(r, "gate"), $.get(r, "date", ""));
    }
  }
  for (const [later, earlier] of $.iter($.tuple([$.tuple(["G2", "G1"]), $.tuple(["G4", "G2"]), $.tuple(["G5", "G4"])]))) {
    if ($.in_(later, ok) && !$.in_(earlier, ok)) {
      E(`${$.str(later)} is approved but ${$.str(earlier)} never was: a gate was skipped (framework section 9)`);
    } else if ($.in_(later, ok) && $.lt($.at(ok, later), $.at(ok, earlier))) {
      E(`${$.str(later)} (${$.str($.at(ok, later))}) is dated before ${$.str(earlier)} (${$.str($.at(ok, earlier))})`);
    }
  }
  // Status lines against the gate log (R4)
  const behind = $.dict();
  for (const [parts, gate] of $.iter(GATED)) {
    [p, label] = [J(...$.arr(parts)), $.join("/", parts)];
    if (!os.path.isfile(p)) {
      continue;
    }
    if (!$.T(S.has_status_line(p))) {
      W(`${label} has no \`Status:\` line`);
    } else if (S.doc_state(p) === "validated" && !$.in_(gate, ok)) {
      E(`${label} says Validated, but the gate log has no approved ${$.str(gate)} (R4)`);
    } else if (S.doc_state(p) === "draft" && $.in_(gate, ok) && $.at(parts, -1) !== "tasks.md") {
      $.append($.setdefault(behind, gate, []), label);
    }
  }
  for (const [gate, labels] of $.iter($.sorted($.items(behind)))) {
    // one line a gate: a page of these hides the warning that matters
    W(`${$.str(gate)} was approved on ${$.str($.at(ok, gate))}, but ${$.str($.len(labels))} document(s) still say Draft; their owners set Validated: ${$.join(", ", labels)}`);
  }
  // A document the readers cannot parse counts as empty everywhere else, so a coverage check would pass on it
  const blind = $.arr($.items(S.stories(F))).filter(([sid, story]) => !$.T($.at(story, "acs"))).map(([sid, story]) => sid);
  if (blind.length > 0) {
    W(`no acceptance criterion can be read in ${$.join(", ", blind)} (a numbered list under **Acceptance criteria**, or items starting ${$.str($.at(blind, 0))}.1)`);
  }
  const listed = $.len($.set(re.findall(String.raw`(?m)^\|\s*(TC-\d+)`, S.read(J("qa", "test-cases.md")))));
  const cases = S.test_cases(F);
  if (listed && !($.arr(cases).some((t) => $.T($.at(t, "id"))))) {
    W("qa/test-cases.md lists test cases, but none can be read: the table needs an ID column (see the test case template)");
  }
  const silent = $.arr(cases).filter((t) => $.T($.at(t, "id")) && !$.T($.at(t, "covers"))).map((t) => $.at(t, "id"));
  if (silent.length > 0) {
    W(`qa/test-cases.md: ${$.str($.len(silent))} test case(s) name no criterion or NFR in a Covers or Proves column: ${$.join(", ", $.slice(silent, null, 8))}`);
  }
  const said = $.set(re.findall(String.raw`\bN?FR-\d+`, S.read(J("inception", "requirements.md"))));
  if ($.T(said) && !$.T(S.requirements(F))) {
    W(`inception/requirements.md names ${$.str($.len(said))} FR and NFR ids, but none can be read: a table, or \`- FR-001 ...\` under a Requirements or Functional heading`);
  }
  // IDs: duplicates and references to nothing
  const [st, req, un] = [S.stories(F), S.requirements(F), S.units(F)];
  let acs = $.set($.arr($.values(st)).flatMap((d) => $.list($.at(d, "acs"))));
  if ($.T(aidlc_develop.is_fast(F))) {
    acs = $.ior(acs, $.set($.at(aidlc_develop.ticket(F, aidlc_develop.FAST_TASK), "criteria")));
  }
  const text = S.read(J("inception", "user-stories.md"));
  const heads = re.findall(String.raw`(?m)^##\s+(US-\d+)`, text);
  for (d of $.iter($.sorted($.set(heads.filter((h) => $.gt($.count(heads, h), 1)))))) {
    E(`story ${$.str(d)} is defined twice`);
  }
  for ([sid, d] of $.iter($.items(st))) {
    for (const ref of $.iter($.at(d, "traces"))) {
      if ($.T(req) && !$.in_(ref, req)) {
        E(`${$.str(sid)} traces to ${$.str(ref)}, which is not in requirements.md`);
      }
    }
  }
  for ([u, d] of $.iter($.items(un))) {
    for (const ref of $.iter($.at(d, "stories"))) {
      if ($.T(st) && !$.in_(ref, st)) {
        E(`${$.str(u)} lists ${$.str(ref)}, which is not in user-stories.md`);
      }
    }
  }
  const tcs = S.test_cases(F);
  const tc_ids = $.arr(tcs).map((t) => $.at(t, "id"));
  for (d of $.iter($.sorted($.set(tc_ids.filter((t) => $.gt($.count(tc_ids, t), 1)))))) {
    E(`test case ${$.str(d)} is defined twice`);
  }
  for (t of $.iter(tcs)) {
    for (const ref of $.iter($.at(t, "covers"))) {
      if (!$.in_(ref, acs) && !$.in_(ref, req)) {
        E(`${$.str($.at(t, "id"))} covers ${$.str(ref)}, which does not exist`);
      }
    }
  }
  const tasks = S.tasks(F);
  const t_ids = $.arr(tasks).map((t) => $.at(t, "id"));
  for (d of $.iter($.sorted($.set(t_ids.filter((t) => $.gt($.count(t_ids, t), 1)))))) {
    E(`task ${$.str(d)} is defined twice`);
  }
  const n_done = $.sum($.arr(tasks).map((t) => $.at(t, "status") === "done"));
  if ($.T(n_done) && !($.arr(rows).some((r) => $.at(r, "gate") === "G3" && $.startswith($.at(r, "decision"), "approved")))) {
    W(`${$.str(n_done)} task(s) are done, but no approved G3 is recorded: nobody is on record as having reviewed the code (R6)`);
  }
  const code = aidlc_develop.built(F, cfg);
  if ($.T(code) && !$.T(n_done) && !$.T($.bitand($.set($.arr(rows).filter((r) => $.startswith($.at(r, "decision"), "approved")).map((r) => $.at(r, "gate"))), $.set(["G2", "G3"])))) {
    W(`its code is in ${$.str($.len(code))} commit(s) (${$.join(", ", $.arr($.slice(code, null, 3)).map((c) => $.at(c, "sha")))}), but no G2 or G3 is approved and no task is done: \`aidlc_gate.mjs all\` puts the open gates on one page`);
  }
  for (t of $.iter(tasks)) {
    for (const ref of $.iter($.plus($.at(t, "stories"), $.at(t, "nfrs")))) {
      if (!$.in_(ref, st) && !$.in_(ref, req)) {
        E(`${$.str($.at(t, "id"))} cites ${$.str(ref)}, which does not exist`);
      }
    }
    for (const ref of $.iter($.at(t, "depends"))) {
      if (!$.in_(ref, t_ids)) {
        E(`${$.str($.at(t, "id"))} depends on ${$.str(ref)}, which does not exist`);
      }
    }
    if (!$.in_($.at(t, "status"), $.tuple(["todo", "in-progress", "done", "blocked"]))) {
      W(`${$.str($.at(t, "id"))}: status '${$.str($.at(t, "status"))}' is not todo, in-progress, done or blocked`);
    }
  }
  const res = S.results(F);
  const ghost = $.sorted($.arr(res).filter((k) => tc_ids.length > 0 && !$.in_(k, tc_ids)));
  if (ghost.length > 0) {
    E(`results.csv has results for unknown test cases: ${$.join(", ", $.slice(ghost, null, 8))}`);
  }
  const defs = S.defects(F);
  const d_ids = $.arr(defs).map((d) => $.at(d, "id"));
  for (d of $.iter($.sorted($.set(d_ids.filter((x) => $.gt($.count(d_ids, x), 1)))))) {
    E(`defect ${$.str(d)} is logged twice`);
  }
  for (d of $.iter(defs)) {
    if (!$.in_($.at(d, "status"), DEFECT_STATES)) {
      E(`${$.str($.at(d, "id"))}: status '${$.str($.at(d, "status"))}' is not one of ${$.join(", ", DEFECT_STATES)}`);
    }
    for (const ref of $.iter($.at(d, "tcs"))) {
      if (tc_ids.length > 0 && !$.in_(ref, tc_ids)) {
        E(`${$.str($.at(d, "id"))} names ${$.str(ref)}, which is not a test case`);
      }
    }
    for (const ref of $.iter($.at(d, "acs"))) {
      if (!$.in_(ref, acs)) {
        E(`${$.str($.at(d, "id"))} names ${$.str(ref)}, which is not an acceptance criterion`);
      }
    }
    if ($.at(d, "status") === "accepted" && !$.T(re.search(String.raw`(?mi)accepted\W.*\bby\b|\|\s*accepted\s*\|\s*\S`, S.read($.at(d, "file"))))) {
      W(`${$.str($.at(d, "id"))} is accepted, but the file does not say by whom (R4)`);
    }
  }
  const seen = $.set();
  for (r of $.iter(S.change_requests(F))) {
    cr = $.get(r, "cr", "");
    if ($.in_(cr, seen)) {
      E(`change request ${$.str(cr)} is logged twice`);
    }
    $.add(seen, cr);
    words = re.findall("[a-z]+", $.lower($.get(r, "status", ""))).filter((w) => $.in_(w, CR_STATES));
    by = $.strip($.get(r, "approved by", ""));
    if (!(words.length > 0)) {
      E(`${$.str(cr)}: status '${$.str($.get(r, "status", ""))}' has none of ${$.join(", ", CR_STATES)}`);
    } else if (!$.eq(words, ["proposed"]) && (!by || $.in_(by, $.tuple(["-", "?", "TBD"])) || $.startswith(by, "<"))) {
      E(`${$.str(cr)}: ${$.str($.get(r, "status"))}, but nobody is named in Approved by (R4)`);
    }
    if (!$.in_("G2", ok)) {
      W(`${$.str(cr)}: a change request before G2; the spec is not frozen yet, a plain edit by the owner is enough`);
    }
  }
  const scr = S.screens(F);
  for ([sid, d] of $.iter($.items(scr))) {
    for (const ref of $.iter($.at(d, "acs"))) {
      if ($.T(acs) && !$.in_(ref, acs)) {
        E(`${$.str(sid)} cites ${$.str(ref)}, which is not an acceptance criterion`);
      }
    }
  }
}

export function sync_mirror(cfg) {
  let n = 0;
  for (const [src, dst] of $.iter(framework_pairs(cfg))) {
    if (os.path.isdir(dst)) {
      shutil.rmtree(dst);
    }
    shutil.copytree(src, dst, { ignore: shutil.ignore_patterns(...$.arr(IGNORE)) });
    n += 1;
    $.print(`copied ${os.path.relpath(src, $.at(cfg, "_repo_root"))} -> ${os.path.relpath(dst, $.at(cfg, "_repo_root"))}`);
  }
  $.print((n ? "mirrors are in sync" : "framework.mirror_dirs is empty: nothing to copy"));
}

export function main() {
  let root, feats, unfiled;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--scope", { default: "all", choices: ["framework", "specs", "all"] });
  ap.add_argument("--root", { help: "specs scope: one feature (folder, number or name). Default: every feature" });
  ap.add_argument("--sync-mirror", { action: "store_true" });
  ap.add_argument("--format", { default: "md", choices: ["md", "json"] });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  if ($.T(a.sync_mirror)) {
    return sync_mirror(cfg);
  }
  const rep = new Report();
  if ($.in_(a.scope, $.tuple(["framework", "all"]))) {
    check_framework(cfg, rep);
  }
  if ($.in_(a.scope, $.tuple(["specs", "all"]))) {
    root = aidlc_config.specs_root(cfg);
    check_system(cfg, rep);
    check_parallel(cfg, rep);
    feats = ($.T(a.root) ? [S.resolve_feature(a.root, root)] : S.feature_folders(root));
    unfiled = aidlc_develop.lane_summary(cfg);
    if ($.T(unfiled)) {
      (($.T(aidlc_develop.lane_blocks(cfg)) ? $.bound(rep, "error") : $.bound(rep, "warn")))("lane", unfiled);
    }
    for (const F of $.iter(feats)) {
      if (!$.T(F)) {
        sys.exit(`no feature folder matches '${$.str(a.root)}'`);
      }
      check_feature(F, cfg, rep);
    }
  }
  const errors = $.arr($.method(rep, "items")).filter((i) => $.at(i, "level") === "ERROR");
  const warns = $.arr($.method(rep, "items")).filter((i) => $.at(i, "level") === "WARN");
  if ($.method(a, "format") === "json") {
    $.print(json.dumps($.dict({ errors: errors, warnings: warns }), { indent: 2 }));
  } else {
    $.print(`# AI-DLC doctor (scope: ${$.str(a.scope)})\n`);
    for (const [title, items] of $.iter($.tuple([$.tuple(["Errors", errors]), $.tuple(["Warnings", warns])]))) {
      $.print(`## ${$.str(title)}\n`);
      $.print(($.join("\n", $.arr(items).map((i) => `- **${$.str($.at(i, "area"))}**: ${$.str($.at(i, "message"))}`)) || "- None"));
      $.print();
    }
    $.print(`Result: ${(errors.length > 0 ? "FAIL" : "PASS")} (${$.str($.len(errors))} error(s), ${$.str($.len(warns))} warning(s))`);
  }
  sys.exit((errors.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
