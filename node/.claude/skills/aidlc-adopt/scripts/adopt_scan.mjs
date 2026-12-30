#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-adopt/scripts/adopt_scan.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, json, os, re } = $.std;
const __doc__ = `List what this project still has to tell the AI-DLC framework after it was installed.

Usage: adopt_scan.mjs [--format md|json]

The installer fills in what it can detect (stack, commands, default branch, a first set of risk tiers). The rest
is only the owner's to say. This scan reads the project and reports each open item as \`todo\` (the framework cannot
work properly without it), \`check\` (generated, so confirm it) or \`optional\` (turns on a checker). It reads, never
writes, and always exits 0: it ranks work, it does not gate.

Items:
  commands      [commands] in aidlc/config.toml: build, test, lint are set (the scripts run them), and baseline, which gate G4 needs
  environment   [[environments]] names how a release happens here (deploy_command may stay empty: R9)
  people        [people] are named, not the placeholder "Owner"
  review        [review] source says where G3 reads the human approval
  strict mode   [gates] strict says whether a gate may be approved in advance and a change may merge without one
  policy        docs/aidlc/policy.md: which of the project's own decisions about AI still rest on the framework's defaults
  safety rules  the project's instruction file has at least one rule under Forbidden and under Mandated
                (a heading with only a comment under it is still to do)
  risk tiers    docs/aidlc/risk-tiers.md has rows beyond the generated ones
  optional      [smoke], [docs], [logs] keys that switch on the release smoke test, the docs-drift check and
                the log scan
Items the owner approved are listed in docs/aidlc/adoption.md, one line each, the item name in backticks.
`;

// shared readers
export const GENERATED_TIERS = $.set([
  "*.md", "docs/*", ".claude/*", "aidlc/*", "*.test.*", "*.spec.*", "e2e/*", "*secret*", "*/auth*",
  "tests/*", "test/*", "src/test/*", ".github/workflows/*",
]);
export function instruction_files(root) {
  return $.arr($.tuple([".claude/CLAUDE.md", "CLAUDE.md", "AGENTS.md"])).filter((p) => os.path.isfile(os.path.join(root, p))).map((p) => os.path.join(root, p));
}

export function tier_rows(root) {
  let m;
  const rows = [];
  for (const ln of $.iter($.splitlines(S.read(os.path.join(root, "docs", "aidlc", "risk-tiers.md"))))) {
    m = re.match("\\|\\s*`([^`]+)`\\s*\\|\\s*(\\d)\\s*\\|", ln);
    if ($.T(m)) {
      $.append(rows, m.group(1));
    }
  }
  return rows;
}

/** A heading that starts with one of the names has a line of its own under it (comments do not count). */
export function has_rule(text, names) {
  let body;
  text = re.sub("(?s)<!--.*?-->", "", text);
  for (const m of $.iter(re.finditer(`(?im)^(#{1,4})[ \\t]*(?:${$.str(names)})\\b.*$`, text))) {
    body = $.at(re.split(`(?m)^#{1,${$.str($.len(m.group(1)))}}[ \\t]`, $.slice(text, m.end())), 0);
    if ($.splitlines(body).some((ln) => $.strip(ln) && !$.startswith($.lstrip(ln), "#"))) {
      return true;
    }
  }
  return false;
}

export function items(cfg, root) {
  const out = [];
  const cmds = $.dict($.arr($.items($.get(cfg, "commands", $.dict()))).filter(([k, v]) => $.isinstance(v, $.str)).map(([k, v]) => [k, v]));
  const missing = $.plus($.arr($.tuple(["build", "test", "lint"])).filter((k) => !$.T($.get(cmds, k))), ($.T(D.baseline(cfg)) ? [] : ["baseline"]));
  $.append(out, $.tuple([
    "commands", (missing.length > 0 ? "todo" : "check"),
    (missing.length > 0 ? `not set in [commands]: ${$.join(", ", missing)}. Set them, or delete the key if the project has none` : ("detected from the project: " + $.join(", ", $.arr($.items(cmds)).filter(([k, v]) => $.T(v)).map(([k, v]) => `${$.str(k)} = ${$.str(v)}`)))),
  ]));
  const envs = $.or($.get(cfg, "environments"), () => []);
  const deploy = $.arr(envs).filter((e) => $.isinstance(e, $.dict) && $.T($.get(e, "deploy_command")));
  $.append(out, $.tuple([
    "environment", (deploy.length > 0 ? "check" : "todo"),
    (deploy.length > 0 ? "a deploy_command is set; ai_may_deploy must stay false (R9)" : "[[environments]] has no deploy_command: write down what a release is here (a merge, a pipeline a person triggers)"),
  ]));
  const people = $.get(cfg, "people", $.dict());
  const names = $.set($.arr($.values(people)).filter((v) => $.isinstance(v, $.str)));
  $.append(out, $.tuple([
    "people", (!$.T(names) || $.le(names, $.set(["Owner", ""])) ? "todo" : "check"),
    (!$.T(names) || $.le(names, $.set(["Owner", ""])) ? "[people] still says Owner: name who approves each gate" : (("approvers: " + $.join(", ", $.sorted(names))) + " (a name is a hint; an approval is recorded only when they say it, R4)")),
  ]));
  const source = $.get($.or($.get(cfg, "review"), () => $.dict()), "source");
  const on_github = $.in_("github.com", D.git(root, "remote", "get-url", "origin"));
  $.append(out, $.tuple(["mode", "check", ($.T(aidlc_config.team(cfg)) ? "team: strict mode, and G3 is read from the pull request review" : "solo: the settings below apply as written. More than one person: set [project] mode = \"team\" on the default branch")]));
  $.append(out, $.tuple([
    "review", ($.T(source) || !on_github ? "check" : "todo"),
    $.get($.dict({
      pull_request: "G3 reads the approval from the GitHub pull request: right for a team. Working alone? Set record",
      record: "G3 reads the signed review record, which is typed text: right for one person or a host that is not GitHub",
    }), source, "[review] source is not set, so G3 trusts typed text: pull_request for a team on GitHub, record when one person works alone"),
  ]));
  const on = aidlc_config.strict(cfg);
  $.append(out, $.tuple(["strict mode", "check", ($.T(on) ? `on (set in ${$.str(on)}): no gate is approved in advance, no product code merges without its gates. On GitHub, make the AI-DLC check required in branch protection` : "off: a gate may be approved in advance and a change may merge without one; both are reported. [gates] strict = true, on the default branch, allows neither")]));
  const rows = S.table_rows(S.read(os.path.join(root, "docs", "aidlc", "policy.md")), String.raw`^\d+$`);
  const left = $.arr(rows).filter((r) => !$.strip($.get(r, "decided by, on", ""))).map((r) => $.get(r, "decision", "?"));
  $.append(out, $.tuple(["policy", "check", (!$.T(rows) ? "no docs/aidlc/policy.md, so the framework's defaults hold: write it from section 13 of its policy.md" : (left.length > 0 ? `${$.str($.len(left))} of ${$.str($.len(rows))} decisions rest on the framework's default: ${$.join("; ", left)}` : `all ${$.str($.len(rows))} decisions in docs/aidlc/policy.md name who made them: confirm they are current`))]));
  const text = $.join("\n", $.arr(instruction_files(root)).map((p) => S.read(p)));
  const has_rules = $.and(has_rule(text, "forbidden|never"), () => has_rule(text, "mandated|always"));
  $.append(out, $.tuple([
    "safety rules", ($.T(has_rules) ? "check" : "todo"),
    ($.T(has_rules) ? "Forbidden and Mandated rules found: confirm they are current" : "no rules under Forbidden and Mandated in the instruction file: write what the product must never do and always do"),
  ]));
  const own = $.arr(tier_rows(root)).filter((g) => !$.in_(g, GENERATED_TIERS));
  $.append(out, $.tuple([
    "risk tiers", (own.length > 0 ? "check" : "todo"),
    (own.length > 0 ? `${$.str($.len(own))} row(s) beyond the fixed ones (docs, tests, secrets, auth, CI): confirm them` : "only the fixed rows: add the paths where a person must line-review (money, personal data, migrations, deploy)"),
  ]));
  for (const [key, what] of $.iter($.tuple([
    $.tuple(["smoke", "the release smoke test (smoke.mjs) has no checks configured"]),
    $.tuple(["docs", "the docs-drift check (doc_drift.mjs) has no usage or route files configured"]),
    $.tuple(["logs", "the log scan (log_scan.mjs) uses its default field names"]),
  ]))) {
    $.append(out, $.tuple([`[${$.str(key)}]`, "optional", (!$.T($.get(cfg, key)) ? what : `[${$.str(key)}] is configured`)]));
  }
  return out;
}

export function main() {
  let r;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--format", { choices: $.tuple(["md", "json"]), default: "md" });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const root = $.at(cfg, "_repo_root");
  const done = S.read(os.path.join(root, "docs", "aidlc", "adoption.md"));
  const rows = $.arr(items(cfg, root)).map(([n, st, d]) => $.dict({ item: n, state: ($.in_(`\`${$.str(n)}\``, done) ? "done" : st), detail: d }));
  const name = $.or($.get($.get(cfg, "project", $.dict()), "name"), () => "this project");
  if ($.method(a, "format") === "json") {
    $.print(json.dumps($.dict({ project: name, items: rows }), { indent: 2 }));
    return;
  }
  const todo = rows.filter((r) => $.at(r, "state") === "todo");
  $.print(`# Adopt the framework in ${$.str(name)}\n`);
  $.print(`${$.str($.len(todo))} item(s) to do, ${$.str($.sum(rows.map((r) => $.at(r, "state") === "check")))} to confirm, ${$.str($.sum(rows.map((r) => $.at(r, "state") === "optional")))} optional.\n`);
  $.print("| Item | State | What |\n|---|---|---|");
  for (r of $.iter($.sorted(rows, { key: (r) => $.index(["todo", "check", "optional", "done"], $.at(r, "state")) }))) {
    $.print(`| ${$.str($.at(r, "item"))} | ${$.str($.at(r, "state"))} | ${$.str($.at(r, "detail"))} |`);
  }
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
