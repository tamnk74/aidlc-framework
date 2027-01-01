#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-workflow-status/scripts/aidlc_config.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "./aidlc_rt.mjs";
const { argparse, copy, json, os, re, subprocess, sys, tomllib } = $.std;
const __file__ = $.file(import.meta.url);
const __doc__ = `AI-DLC project configuration: where the specs live, which repositories, services, environments.

Every AI-DLC script reads its defaults from here, so the framework works in any project: copy
\`.claude/skills\` and \`.claude/agents\`, run \`aidlc_config.mjs init\`, edit \`aidlc/config.toml\`.

Usage:
  aidlc_config.mjs show                      # resolved config as JSON (defaults + file + local + env)
  aidlc_config.mjs get specs.root            # one value (lists and tables print as JSON)
  aidlc_config.mjs validate                  # check the config and that the folders it names exist
  aidlc_config.mjs init [--name NAME] [--specs-root aidlc/specs]   # scaffold config and specs folders
  aidlc_config.mjs new-feature SLUG [--title "Title"] [--lane fast]  # next numbered feature folder
  aidlc_config.mjs next                      # next free feature number, ADR number and service port
  aidlc_config.mjs strict                    # is strict mode on, and where is it set?
  aidlc_config.mjs strict on|off             # set [gates] strict in aidlc/config.toml

Features are built in parallel, so "free" means free everywhere this clone can see: this checkout, every
other git worktree (uncommitted files too) and every local and fetched branch. Run \`git fetch\` first.

Lookup order (later wins): built-in defaults, \`aidlc/config.toml\`, \`aidlc/config.local.toml\`
(personal, git-ignored), environment variables:
  AIDLC_CONFIG        path to another config file (replaces aidlc/config.toml)
  AIDLC_SPECS_ROOT    overrides specs.root
Config is TOML (Node.js 22.13+ standard library, no packages). Paths are relative to the repo root,
the folder that holds \`aidlc/\` (found by walking up from the current directory).
`;

// Python < 3.11
export const CONFIG_REL = os.path.join("aidlc", "config.toml");
export const LOCAL_REL = os.path.join("aidlc", "config.local.toml");
export const DEFAULTS = $.dict({
  project: $.dict({ name: "", description: "", default_branch: "main" }),
  specs: $.dict({
    root: "aidlc/specs",  // one NNN-slug folder per feature lives here
    system_dir: "system",  // shared across features, inside root
    adr_dir: "system/adr",  // relative to specs.root
    glossary: "system/glossary.md",
    architecture: "system/architecture.md",
    feature_pattern: "{nnn}-{slug}",
    gate_log: "gates.md",  // inside each feature folder
  }),
  knowledge: $.dict({ root: "aidlc/knowledge" }),  // the knowledge hub (aidlc-knowledge-hub)
  framework: $.dict({ skills_dir: ".claude/skills", agents_dir: ".claude/agents", mirror_dirs: [] }),
  gates: $.dict({ strict: false }),  // true: no approval in advance, no merge that lacks a gate; read it with strict()
  qa: $.dict({ min_pass_must: 100, min_pass_all: 95, max_open_critical: 0, max_open_major: 0 }),
  commands: $.dict(),
  // aidlc-audit: where the data lives and the limits its findings use (0 = no limit)
  audit: $.dict({
    dir: "aidlc/audit", transcripts_dir: "", idle_minutes: 60, min_turn_share: 0.25, budget_usd_per_feature: 0,
    max_cost_per_run_usd: 0, max_reruns: 3, max_tool_error_rate: 0.1, max_user_turns: 8,
    min_aidlc_share: 0.5, framework_paths: [],
  }),
  repositories: [],
  services: [],
  environments: [],
  people: $.dict(),
});
/** The folder that contains aidlc/config.toml (or an aidlc/ folder); falls back to the cwd. */
export function find_repo_root(start = null) {
  let parent;
  let d = os.path.abspath($.or(start, () => os.getcwd()));
  while (true) {
    if (os.path.exists(os.path.join(d, CONFIG_REL)) || os.path.isdir(os.path.join(d, "aidlc"))) {
      return d;
    }
    parent = os.path.dirname(d);
    if (parent === d) {
      return os.path.abspath($.or(start, () => os.getcwd()));
    }
    d = parent;
  }
}

/** Tables merge key by key; lists and scalars in `over` replace the base value. */
export function merge(base, over) {
  for (const [k, v] of $.iter($.items(over))) {
    if ($.isinstance(v, $.dict) && $.isinstance($.get(base, k), $.dict)) {
      merge($.at(base, k), v);
    } else {
      $.put(base, k, v);
    }
  }
  return base;
}

export function load(start = null) {
  let f, $$2, $$3;
  const root = find_repo_root(start);
  const cfg = copy.deepcopy(DEFAULTS);
  const main = $.or($.get(os.environ, "AIDLC_CONFIG"), () => os.path.join(root, CONFIG_REL));
  const sources = [];
  for (const path of $.iter($.tuple([main, os.path.join(root, LOCAL_REL)]))) {
    if (os.path.exists(path)) {
      const $$1 = $.open(path, "rb");
      f = $.enter($$1);
      try {
        merge(cfg, tomllib.load(f));
      } finally {
        $.exit($$1);
      }
      $.append(sources, path);
    }
  }
  if ($.T($.get(os.environ, "AIDLC_SPECS_ROOT"))) {
    $.put($.at(cfg, "specs"), "root", $.at(os.environ, "AIDLC_SPECS_ROOT"));
  }
  [$$3, $$2] = [root, sources];
  $.put(cfg, "_repo_root", $$3);
  $.put(cfg, "_sources", $$2);
  return cfg;
}

/** Does this one configuration ask for team mode? Anything but "solo" or nothing counts as yes: validate() names it. */
export function says_team(cfg) {
  const project = $.get(cfg, "project");
  return ($.isinstance(project, $.dict) && !$.in_($.get(project, "mode"), $.tuple([null, "", "solo"])));
}

/** Does this one configuration ask for strict mode, by itself or through team mode? A value that is not true or false
 * counts as yes: validate() names it. */
export function says_strict(cfg) {
  if ($.T(says_team(cfg))) {
    return true;
  }
  const gates = $.get(cfg, "gates");
  return ($.isinstance(gates, $.dict) && !$.in_($.get(gates, "strict"), $.tuple([null, false])));
}

/** The first of these git refs whose aidlc/config.toml passes `says`, or "". */
export const ref_that_says = $.cached((root, refs, says) => {
  for (const ref of $.iter(refs)) {
    try {
      if ($.T(says(tomllib.loads(git(root, "show", `${$.str(ref)}:./${$.replace(CONFIG_REL, os.sep, "/")}`))))) {
        return ref;
      }
    } catch ($$e) {
      if ($.is_error($$e, $.ValueError)) {
        // a version nobody can read decides nothing
        // nothing to do
      } else {
        throw $$e;
      }
    }
  }
  return "";
});

/** Where strict mode (`[gates] strict`, or team mode) is switched on, or "" when it is off.
 *
 * The strictest of these counts, so a change cannot loosen the rules it is judged by: this checkout's project file, the
 * personal file, the default branch here and on origin, and `base`, the branch a change will merge into. */
export function strict(cfg = null, base = "") {
  return switched_on(says_strict, cfg, base);
}

/** Where team mode (`[project] mode = "team"`) is switched on, or "" in solo mode. As strict as strict(). */
export function team(cfg = null, base = "") {
  return switched_on(says_team, cfg, base);
}

export function switched_on(says, cfg, base) {
  let f;
  cfg = $.or(cfg, () => load());
  const root = $.at(cfg, "_repo_root");
  for (const path of $.iter($.fromkeys([os.path.join(root, CONFIG_REL), ...$.arr($.at(cfg, "_sources"))]))) {
    if (os.path.isfile(path)) {
      const $$4 = $.open(path, "rb");
      f = $.enter($$4);
      try {
        if ($.T(says(tomllib.load(f)))) {
          return os.path.relpath(path, root);
        }
      } finally {
        $.exit($$4);
      }
    }
  }
  const main = $.or($.get($.at(cfg, "project"), "default_branch"), () => "main");
  return ref_that_says(root, $.tuple($.fromkeys($.arr($.tuple([base, main, `origin/${$.str(main)}`])).filter((r) => $.T(r)))), says);
}

export function specs_root(cfg = null) {
  cfg = $.or(cfg, () => load());
  return os.path.join($.at(cfg, "_repo_root"), $.at($.at(cfg, "specs"), "root"));
}

/** A feature's own construction/adr/ if it has one (legacy), else the shared specs ADR folder. */
export function adr_dir(feature_root, cfg = null) {
  const own = os.path.join(feature_root, "construction", "adr");
  if (os.path.isdir(own)) {
    return own;
  }
  cfg = $.or(cfg, () => load(feature_root));
  return os.path.join(specs_root(cfg), $.at($.at(cfg, "specs"), "adr_dir"));
}

export function feature_dirs(cfg = null) {
  const root = specs_root(cfg);
  if (!os.path.isdir(root)) {
    return [];
  }
  return $.sorted($.arr(os.listdir(root)).filter((d) => $.T(re.match(String.raw`^\d{3}-`, d)) && os.path.isdir(os.path.join(root, d))));
}

/** git's output, or "" outside a repository: numbering must also work without git. */
export function git(root, ...args) {
  let p;
  const $$5 = $.kwargs(args);
  const stdin = $$5.stdin === undefined ? null : $$5.stdin;
  try {
    p = subprocess.run(["git", "-C", root, ...$.arr(args)], { capture_output: true, text: true, timeout: 30, input: stdin });
  } catch ($$e) {
    if ($.is_error($$e, $.OSError, subprocess.TimeoutExpired)) {
      return "";
    } else {
      throw $$e;
    }
  }
  return ($.eq(p.returncode, 0) ? p.stdout : "");
}

/** {git object id: branch} for the versions of `rel` on every branch. Most branches share one, so this stays quick. */
export function on_branches(rel, cfg) {
  const root = $.at(cfg, "_repo_root");
  const prefix = $.strip(git(root, "rev-parse", "--show-prefix"));
  const refs = $.split(git(root, "for-each-ref", "--format=%(refname:short)", "refs/heads", "refs/remotes"));
  const found = $.splitlines(git(root, "cat-file", "--batch-check=%(objectname)", { stdin: $.join("", refs.map((r) => `${$.str(r)}:${prefix}${$.str(rel)}\n`)) }));
  const out = $.dict();
  for (const [ref, line] of $.iter($.zip(refs, found))) {
    if (!$.endswith(line, " missing")) {
      $.setdefault(out, line, ref);
    }
  }
  return out;
}

/** This repository's folder in every git worktree, this one first. */
export function checkouts(cfg) {
  const root = $.at(cfg, "_repo_root");
  const prefix = $.strip(git(root, "rev-parse", "--show-prefix"));
  const trees = $.splitlines(git(root, "worktree", "list", "--porcelain")).filter((l) => $.startswith(l, "worktree ")).map((l) => $.slice(l, 9));
  const others = trees.map((t) => os.path.normpath(os.path.join(t, prefix)));
  return $.plus([root], others.filter((o) => os.path.isdir(o) && os.path.realpath(o) !== os.path.realpath(root)));
}

/** (major, minor, patch, released) of the version in a framework manifest; None when it cannot be read. */
export function version_key(text) {
  let version;
  try {
    version = $.str($.get(json.loads(text), "version", ""));
  } catch ($$e) {
    if ($.is_error($$e, $.ValueError, $.AttributeError)) {
      return null;
    } else {
      throw $$e;
    }
  }
  const m = re.match(String.raw`(\d+)\.(\d+)\.(\d+)(-.+)?$`, version);
  return ($.T(m) ? $.tuple([$.tuple([$.int(m.group(1)), $.int(m.group(2)), $.int(m.group(3)), ($.T(m.group(4)) ? 0 : 1)]), version]) : null);
}

/** One line when the default branch or another worktree has a newer framework than this checkout: an upgrade or
 * a fix reaches only the branch it is committed to. "" when not, or when this folder has no manifest. */
export function newer_framework(cfg) {
  let other;
  const [root, rel] = [$.at(cfg, "_repo_root"), "aidlc/.framework-manifest.json"];
  const read = (d) => (os.path.isfile(os.path.join(d, rel)) ? $.open(os.path.join(d, rel), { encoding: "utf-8" }).read() : "");
  const here = version_key(read(root));
  if (!$.T(here)) {
    return "";
  }
  const prefix = $.strip(git(root, "rev-parse", "--show-prefix"));
  const main = $.or($.get($.at(cfg, "project"), "default_branch"), () => "main");
  let found = $.arr($.tuple([main, `origin/${$.str(main)}`])).map((ref) => $.tuple([`\`${$.str(ref)}\``, git(root, "show", `${$.str(ref)}:${prefix}${rel}`)]));
  found = $.iadd(found, $.arr($.slice(checkouts(cfg), 1)).map((d) => $.tuple([`the worktree ${$.str(d)}`, read(d)])));
  let [best, where] = [here, ""];
  for (const [name, text] of $.iter(found)) {
    other = version_key(text);
    if ($.T(other) && $.gt($.at(other, 0), $.at(best, 0))) {
      [best, where] = [other, name];
    }
  }
  if (!$.T(where)) {
    return "";
  }
  return `the framework here is ${$.str($.at(here, 1))}, and ${$.str(where)} has ${$.str($.at(best, 1))}: its fixes and checks do not apply to this work until that upgrade is merged into this branch`;
}

/** {name: [where]} for the entries of folder `rel` in every worktree ("here" for this one) and branch. */
export function names_everywhere(rel, cfg) {
  let folder;
  const [root, out] = [$.at(cfg, "_repo_root"), $.dict()];
  for (const d of $.iter(checkouts(cfg))) {
    folder = os.path.join(d, rel);
    for (const n of $.iter((os.path.isdir(folder) ? os.listdir(folder) : []))) {
      $.append($.setdefault(out, n, []), ($.eq(d, root) ? "here" : d));
    }
  }
  for (const [tree, ref] of $.iter($.items(on_branches(rel, cfg)))) {
    for (const n of $.iter($.splitlines(git(root, "ls-tree", "--name-only", "--full-tree", tree)))) {
      $.append($.setdefault(out, n, []), ref);
    }
  }
  return out;
}

export function next_number(rel, digits, cfg) {
  const pattern = re.compile(`^(\\d{${$.str(digits)}})-`);
  const nums = $.arr($.map($.method(pattern, "match"), names_everywhere(rel, cfg))).filter((m) => $.T(m)).map((m) => $.int(m.group(1)));
  return `${$.fmt($.plus($.max(nums, { default: 0 }), 1), `0${$.str(digits)}d`)}`;
}

/** Lowest port from `first` that no config, here or in another worktree or branch, gives to a service. */
export function next_service_port(cfg, first = 3001) {
  let path, f;
  const root = $.at(cfg, "_repo_root");
  const texts = $.arr(on_branches("aidlc/config.toml", cfg)).map((blob) => git(root, "cat-file", "blob", blob));
  for (const d of $.iter(checkouts(cfg))) {
    path = os.path.join(d, CONFIG_REL);
    if (os.path.exists(path)) {
      const $$6 = $.open(path, { encoding: "utf-8" });
      f = $.enter($$6);
      try {
        $.append(texts, f.read());
      } finally {
        $.exit($$6);
      }
    }
  }
  const used = $.set(texts.flatMap((t) => re.findall(String.raw`(?m)^\s*port\s*=\s*(\d+)`, t).map((p) => $.int(p))));
  return $.first($.range(first, 65536), (p) => (!$.in_(p, used)), (p) => p);
}

/** Ports and compose project a feature's own test stack uses: the number makes them unique. */
export function test_stack(nnn, cfg) {
  const base = $.plus(20000, $.times($.int(nnn), 100));
  return `compose project ${($.lower($.at($.at(cfg, "project"), "name")) || "project")}-${$.str(nnn)}, host ports ${$.str(base)}-${$.str($.plus(base, 99))}`;
}

export function validate(cfg) {
  let names, s, p;
  const problems = [];
  const root = $.at(cfg, "_repo_root");
  if (!$.T($.at(cfg, "_sources"))) {
    $.append(problems, `no ${CONFIG_REL} found: run \`aidlc_config.mjs init\``);
  }
  const sr = specs_root(cfg);
  if (!os.path.isdir(sr)) {
    $.append(problems, `specs.root '${$.str($.at($.at(cfg, "specs"), "root"))}' does not exist`);
  } else if (!os.path.isdir(os.path.join(sr, $.at($.at(cfg, "specs"), "adr_dir")))) {
    $.append(problems, `specs.adr_dir '${$.str($.at($.at(cfg, "specs"), "adr_dir"))}' does not exist under specs.root`);
  }
  const kr = $.get($.get(cfg, "knowledge", $.dict()), "root");
  const declared = $.arr($.at(cfg, "_sources")).some((s) => $.in_("[knowledge]", $.open(s, { encoding: "utf-8" }).read()));
  if ($.T(kr) && declared && !os.path.isdir(os.path.join(root, kr))) {
    $.append(problems, `knowledge.root '${$.str(kr)}' does not exist (create the hub with the aidlc-knowledge-hub skill)`);
  }
  for (const key of $.iter($.tuple(["skills_dir", "agents_dir"]))) {
    if (!os.path.isdir(os.path.join(root, $.at($.at(cfg, "framework"), key)))) {
      $.append(problems, `framework.${$.str(key)} '${$.str($.at($.at(cfg, "framework"), key))}' does not exist`);
    }
  }
  for (const m of $.iter($.at($.at(cfg, "framework"), "mirror_dirs"))) {
    if (!os.path.isdir(os.path.join(root, m))) {
      $.append(problems, `framework.mirror_dirs entry '${$.str(m)}' does not exist`);
    }
  }
  const seen = $.set();
  for (const kind of $.iter($.tuple(["repositories", "services", "environments"]))) {
    names = $.arr($.at(cfg, kind)).map((x) => $.get(x, "name"));
    if ($.in_(null, names)) {
      $.append(problems, `every [[${$.str(kind)}]] entry needs a name`);
    }
    if ($.len($.set(names)) !== $.len(names)) {
      $.append(problems, `duplicate names in [[${$.str(kind)}]]`);
    }
  }
  const ports = $.dict();
  for (s of $.iter($.at(cfg, "services"))) {
    p = $.get(s, "port");
    if (p == null) {
      continue;
    }
    if (!$.isinstance(p, $.int) || !(($.le(1, p) && $.le(p, 65535)))) {
      $.append(problems, `service '${$.str($.get(s, "name"))}': port must be 1-65535`);
    } else if ($.in_(p, ports)) {
      $.append(problems, `port ${$.str(p)} used by both '${$.str($.at(ports, p))}' and '${$.str($.get(s, "name"))}'`);
    } else {
      $.put(ports, p, $.get(s, "name"));
    }
  }
  for (const r of $.iter($.at(cfg, "repositories"))) {
    if ($.T($.get(r, "path")) && !os.path.isdir(os.path.join(root, $.at(r, "path"))) && !os.path.isdir($.at(r, "path"))) {
      $.append(problems, `repository '${$.str($.get(r, "name"))}': path '${$.str($.at(r, "path"))}' not found (clone it or fix the path)`);
    }
  }
  const source = $.get($.or($.get(cfg, "review"), () => $.dict()), "source");
  if (!$.in_(source, $.tuple([null, "", "pull_request", "record"]))) {
    $.append(problems, `review.source '${$.str(source)}' must be pull_request or record`);
  }
  const lane = $.get($.or($.get(cfg, "develop"), () => $.dict()), "lane");
  if (!$.in_(lane, $.tuple([null, "warn", "fail"]))) {
    $.append(problems, `develop.lane '${$.str(lane)}' must be warn or fail`);
  }
  const mode = $.get($.at(cfg, "project"), "mode");
  if (!$.in_(mode, $.tuple([null, "", "solo", "team"]))) {
    $.append(problems, `project.mode '${$.str(mode)}' must be "solo" or "team"; until it is, team mode counts as on`);
  }
  const gates = $.get(cfg, "gates");
  if (!$.isinstance(gates, $.dict) || !$.isinstance($.get(gates, "strict", false), $.bool)) {
    $.append(problems, ($.isinstance(gates, $.dict) ? "gates.strict must be true or false (without quotes); until it is, strict mode counts as on" : "[gates] must be a table with `strict = true` or `strict = false`"));
  }
  return problems;
}

export const TEMPLATE = `# AI-DLC project configuration. Every AI-DLC script reads its defaults from this file.
# Personal overrides go in aidlc/config.local.toml (git-ignored). Env: AIDLC_CONFIG, AIDLC_SPECS_ROOT.

[project]
name = "{name}"
description = ""
default_branch = "main"
mode = "solo"                    # "team": strict mode, and G3 is read from the pull request review

[specs]
root = "{specs_root}"            # one NNN-slug folder per feature
system_dir = "system"
adr_dir = "system/adr"           # relative to specs.root
glossary = "system/glossary.md"
architecture = "system/architecture.md"
feature_pattern = "{{nnn}}-{{slug}}"
gate_log = "gates.md"

[framework]
skills_dir = ".claude/skills"
agents_dir = ".claude/agents"
mirror_dirs = []                 # extra copies of skills/agents kept in sync, e.g. [".aidlc"]

# true: a gate approved in advance does not count, and a change that lacks a gate does not merge.
[gates]
strict = false

# Exit criteria for release_gate.mjs (the test plan may set stricter numbers).
[qa]
min_pass_must = 100
min_pass_all = 95
max_open_critical = 0
max_open_major = 0

# Commands the skills tell people to run. Leave out what the project does not have.
[commands]
# build = "npm run build"
# test = "npm test"
# lint = "npm run lint"
# e2e = "npx playwright test"
# smoke = "./scripts/smoke.sh"

# Where code and specs live. role: code | specs | infra | docs. path: relative to this repo.
[[repositories]]
name = "{name}"
role = "code"
path = "."
url = ""
branch = "main"

# Deployable parts, with the ports other docs and tests refer to.
# [[services]]
# name = "api"
# kind = "backend"                 # backend | frontend | worker | database | tool
# path = "services/api"
# port = 8080

# [[environments]]
# name = "local"
# domain = "localhost"
# base_url = "http://localhost:3000"
# deploy_command = "./scripts/deploy-local.sh"
# ai_may_deploy = false            # rule R9: the AI never deploys to production

# Who to ask at each gate. Names are hints only: an approval is recorded only when that person says so.
[people]
# product_owner = ""
# architect = ""
# qa_lead = ""
# design_lead = ""
# release_approver = ""
`;
export const FEATURE_README_ROW = "| [{nnn}]({folder}/) | {title} | {lane} | {phase} | none | not created yet |\n";
export function cmd_init(a) {
  let p;
  const root = (os.path.isdir("aidlc") ? find_repo_root() : os.getcwd());
  const cfg_path = os.path.join(root, CONFIG_REL);
  if (os.path.exists(cfg_path)) {
    sys.exit(`${CONFIG_REL} already exists; edit it instead`);
  }
  const name = $.or(a.name, () => os.path.basename(root));
  os.makedirs(os.path.dirname(cfg_path), { exist_ok: true });
  $.open(cfg_path, "w").write($.format(TEMPLATE, { name: name, specs_root: a.specs_root }));
  const sr = os.path.join(root, a.specs_root);
  os.makedirs(os.path.join(sr, "system", "adr"), { exist_ok: true });
  const readme = os.path.join(sr, "README.md");
  if (!os.path.exists(readme)) {
    $.open(readme, "w").write(`# Specs

One numbered folder per feature, plus \`system/\` for ADRs, the product glossary and architecture pointers. Rules: see the framework (\`aidlc-workflow-status/references/framework.md\`).

## Features

| # | Feature | Lane | Where it is | Last gate | Branch |
|---|---|---|---|---|---|
`);
  }
  for (const [f, body] of $.iter($.tuple([
    $.tuple(["glossary.md", `# Product glossary

| Term | Meaning | Feature |
|---|---|---|
`]),
    $.tuple(["architecture.md", `# System architecture

Where the living architecture is, and what each feature changed.
`]),
  ]))) {
    p = os.path.join(sr, "system", f);
    if (!os.path.exists(p)) {
      $.open(p, "w").write(body);
    }
  }
  const gi = os.path.join(root, ".gitignore");
  if (!$.in_("aidlc/config.local.toml", (os.path.exists(gi) ? $.open(gi).read() : ""))) {
    $.open(gi, "a").write(`
# personal AI-DLC overrides
aidlc/config.local.toml
`);
  }
  $.print(`created ${CONFIG_REL} and ${$.str(a.specs_root)}/ (system/, README.md). Next: edit the config, then run aidlc-workflow-status.`);
}

export function cmd_new_feature(a) {
  let here, f, page, t, row, m, i;
  const cfg = load();
  const sr = specs_root(cfg);
  if (!os.path.isdir(sr)) {
    sys.exit(`specs root ${$.str(sr)} does not exist; run \`aidlc_config.mjs init\``);
  }
  const slug = $.strip(re.sub("[^a-z0-9]+", "-", $.lower(a.slug)), "-");
  if (!slug) {
    sys.exit("slug must contain letters or digits");
  }
  const nnn = next_number($.at($.at(cfg, "specs"), "root"), 3, cfg);
  const folder = $.format($.at($.at(cfg, "specs"), "feature_pattern"), { nnn: nnn, slug: slug });
  const path = os.path.join(sr, folder);
  const fast = a.lane === "fast";
  const subs = (fast ? $.tuple(["construction"]) : $.tuple(["inception", "design", "construction", "qa", "operations"]));
  for (const sub of $.iter(subs)) {
    os.makedirs(os.path.join(path, sub));
  }
  if (fast) {
    here = os.path.dirname(os.path.abspath(__file__));
    const $$7 = $.open(os.path.join(here, "..", "..", "aidlc-fast-lane", "references", "change-template.md"), { encoding: "utf-8" });
    f = $.enter($$7);
    try {
      page = f.read();
    } finally {
      $.exit($$7);
    }
    const $$8 = $.open(os.path.join(path, "change.md"), "w", { encoding: "utf-8" });
    f = $.enter($$8);
    try {
      f.write($.replace(page, "<what the user can do when this is merged>", $.or($.method(a, "title"), () => "<what the user can do when this is merged>")));
    } finally {
      $.exit($$8);
    }
  }
  $.open(os.path.join(path, $.at($.at(cfg, "specs"), "gate_log")), "w").write(`# Gate log (${folder})

| Gate | Date | Decision | Approver | Scope | Evidence | Notes |
|---|---|---|---|---|---|---|
`);
  const readme = os.path.join(sr, "README.md");
  if (os.path.exists(readme)) {
    t = $.open(readme).read();
    row = $.format(FEATURE_README_ROW, { nnn: nnn, folder: folder, title: $.or($.method(a, "title"), () => slug), lane: (fast ? "small change" : "feature"), phase: (fast ? "change.md" : "Phase 1 Analyze") });
    m = ($.in_("## Features", t) ? re.search(String.raw`(?m)^\|---.*\n(?:\|.*\n)*`, $.slice(t, $.find(t, "## Features"))) : null);
    if ($.T(m)) {
      i = $.plus($.find(t, "## Features"), m.end());
      t = $.plus($.plus($.slice(t, null, i), row), $.slice(t, i));
      $.open(readme, "w").write(t);
    }
  }
  $.print(`created ${os.path.relpath(path, $.at(cfg, "_repo_root"))}/ (${$.join(", ", subs)}, ${$.str($.at($.at(cfg, "specs"), "gate_log"))}${(fast ? ", change.md" : "")})`);
  $.print(`its test stack: ${$.str(test_stack(nnn, cfg))}`);
}

/** Write `strict` into [gates] of the project's aidlc/config.toml, changing no other line. Returns the file's path. */
export function set_strict(cfg, on) {
  let f, lines, end, at;
  const path = os.path.join($.get(cfg, "_repo_root", "."), "aidlc", "config.toml");
  if (!os.path.isfile(path)) {
    sys.exit(`${path} not found: run \`aidlc_config.mjs init\` first`);
  }
  const $$9 = $.open(path, { encoding: "utf-8" });
  f = $.enter($$9);
  try {
    lines = $.split(f.read(), "\n");
  } finally {
    $.exit($$9);
  }
  const line = `strict = ${($.T(on) ? "true" : "false")}`;
  const table = $.first($.enumerate(lines), ([i, ln]) => ($.T(re.match(String.raw`\s*\[gates\]\s*(#.*)?$`, ln))), ([i, ln]) => i, null);
  if (table == null) {
    lines = $.iadd(lines, ["[gates]", line, ""]);
  } else {
    end = $.first($.range($.plus(table, 1), $.len(lines)), (i) => ($.startswith($.lstrip($.at(lines, i)), "[")), (i) => i, $.len(lines));
    at = $.first($.range($.plus(table, 1), end), (i) => ($.T(re.match(String.raw`\s*strict\s*=`, $.at(lines, i)))), (i) => i, null);
    if (at == null) {
      $.insert(lines, $.plus(table, 1), line);
    } else {
      $.put(lines, at, re.sub(String.raw`^(\s*strict\s*=\s*)(\"[^\"]*\"|'[^']*'|[^\s#]+)`, (m) => $.plus(m.group(1), ($.T(on) ? "true" : "false")), $.at(lines, at)));
    }
  }
  const $$10 = $.open(path, "w", { encoding: "utf-8" });
  f = $.enter($$10);
  try {
    f.write($.join("\n", lines));
  } finally {
    $.exit($$10);
  }
  return os.path.relpath(path);
}

export function main() {
  let nnn, path, where, v, problems;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  const sp = ap.add_subparsers({ dest: "cmd", required: true });
  sp.add_parser("show");
  const g = sp.add_parser("get");
  g.add_argument("key");
  sp.add_parser("validate");
  sp.add_parser("next");
  const st = sp.add_parser("strict");
  st.add_argument("switch", { nargs: "?", choices: ["on", "off"] });
  const i = sp.add_parser("init");
  i.add_argument("--name");
  i.add_argument("--specs-root", { default: "aidlc/specs" });
  const n = sp.add_parser("new-feature");
  n.add_argument("slug");
  n.add_argument("--title");
  n.add_argument("--lane", { choices: ["feature", "fast"], default: "feature" });
  const a = ap.parse_args();
  if (a.cmd === "init") {
    return cmd_init(a);
  }
  if (a.cmd === "new-feature") {
    return cmd_new_feature(a);
  }
  const cfg = load();
  if (a.cmd === "next") {
    nnn = next_number($.at($.at(cfg, "specs"), "root"), 3, cfg);
    $.print(`feature       ${$.str(nnn)}  (${$.str(test_stack(nnn, cfg))})`);
    $.print(`ADR           ${$.str(next_number(os.path.join($.at($.at(cfg, "specs"), "root"), $.at($.at(cfg, "specs"), "adr_dir")), 4, cfg))}`);
    $.print(`service port  ${$.str(next_service_port(cfg))}`);
  } else if (a.cmd === "strict" && $.T(a.switch)) {
    path = set_strict(cfg, a.switch === "on");
    where = strict(load($.get(cfg, "_repo_root", ".")));
    $.print(`[gates] strict = ${(a.switch === "on" ? "true" : "false")} written to ${$.str(path)}`);
    if (a.switch === "off" && $.T(where)) {
      $.print(`strict mode is still on (set in ${$.str(where)}): the strictest setting counts, and team mode is strict`);
      sys.exit(1);
    }
    $.print(($.T(where) ? `on (set in ${$.str(where)})` : "off"));
    $.print("Commit it, and bring it to the default branch: every branch is judged by the strictest of its own file and that one.");
  } else if (a.cmd === "strict") {
    where = strict(cfg);
    $.print(($.T(where) ? `on (set in ${$.str(where)})` : "off"));
  } else if (a.cmd === "show") {
    $.print(json.dumps(cfg, { indent: 2 }));
  } else if (a.cmd === "get") {
    v = cfg;
    for (const part of $.iter($.split(a.key, "."))) {
      if (!$.isinstance(v, $.dict) || !$.in_(part, v)) {
        sys.exit(`${$.str(a.key)}: not set`);
      }
      v = $.at(v, part);
    }
    $.print(($.isinstance(v, $.tuple([$.str, $.int, $.float, $.bool])) ? v : json.dumps(v, { indent: 2 })));
  } else if (a.cmd === "validate") {
    problems = validate(cfg);
    $.print(($.T(problems) ? $.join("\n", $.arr(problems).map((p) => `- ${$.str(p)}`)) : "config OK"));
    sys.exit(($.T(problems) ? 1 : 0));
  }
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
