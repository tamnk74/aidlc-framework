#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-repo-knowledge/scripts/repo_pages.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "./db_schema.mjs";
import * as R from "./repo_scan.mjs";
const { argparse, json, os, re } = $.std;
const __file__ = $.file(import.meta.url);
const __doc__ = `The technical pages of a knowledge hub, for any repository: facts from repo_scan.mjs and database
snapshots from db_schema.mjs, rendered in kb_build.mjs's page format.

It runs as the \`generic\` knowledge profile: in the project's aidlc/config.toml set

    [knowledge]
    root = "aidlc/knowledge"
    profile = "generic"
    exclude = [".claude", "aidlc"]      # optional; folders that are not the system

and \`kb_build.mjs build\` writes these pages to \`<hub>/generated/\`; \`kb_build.mjs check\` (CI) fails when
they no longer match the code. Pages:

  system.md        languages, frameworks, components, modules, how to build, run and test, docs
  api.md           every HTTP route by component
  screens.md       every screen, page and view
  data.md          databases (snapshots) and code entities, keys, relations (Mermaid ER), CHECK rules, value sets
  integrations.md  external services by category; topics, queues and jobs
  runtime.md       environment variable names, containers, orchestration manifests, Terraform, CI pipelines, tests, owners
  features.md      the AI-DLC spec folders (only when the project has aidlc/specs)
  facts.json       everything above as data, for tools and AI agents (biz_check.mjs reads it)

Preview without a hub: \`repo_pages.mjs preview --repo <path> [--page data.md]\`.
`;

export const HERE = os.path.dirname(os.path.abspath(__file__));
export const TECH = ["architect", "developer", "qa", "ops"];
export const ER_LIMIT = 60;
export const _cache = $.dict();
export function cell(v) {
  return $.replace($.replace($.str(v), "|", String.raw`\|`), "\n", " ");
}

export function table(header, rows) {
  let out = [(("| " + $.join(" | ", header)) + " |"), ("|" + $.times("---|", $.len(header)))];
  out = $.iadd(out, $.arr(rows).map((r) => (("| " + $.join(" | ", $.arr(r).map((c) => (!$.in_(c, $.tuple([null, ""])) ? cell(c) : "-")))) + " |")));
  return $.join("\n", out);
}

export function facts(repo, hub, exclude = R.DEFAULT_EXCLUDE) {
  let F;
  const key = $.tuple([os.path.abspath(repo), os.path.abspath(hub), $.tuple(exclude)]);
  if (!$.in_(key, _cache)) {
    F = R.scan(repo, exclude);
    $.put(F, "databases", D.load_snapshots(hub));
    $.put(_cache, key, F);
  }
  return $.at(_cache, key);
}

export function snake(name) {
  return $.lower(re.sub("(?<!^)(?=[A-Z])", "_", name));
}

export function runner(F, repo) {
  if (os.path.isfile(os.path.join(repo, "pnpm-lock.yaml"))) {
    return "pnpm";
  }
  if (os.path.isfile(os.path.join(repo, "yarn.lock"))) {
    return "yarn";
  }
  if (os.path.isfile(os.path.join(repo, "bun.lockb")) || os.path.isfile(os.path.join(repo, "bun.lock"))) {
    return "bun run";
  }
  return "npm run";
}

// ---------------------------------------------------------------- pages (bodies)
export function body_system(F, repo) {
  let m, how;
  let out = [`What \`${$.str($.at(F, "repo"))}\` is built from, read from its manifests and files (${$.str($.at(F, "files"))} files).`, ""];
  out = $.iadd(out, ["## Languages", "", table(["Language", "Files", "Lines"], $.arr($.at(F, "languages")).map((l) => $.tuple([$.at(l, "language"), $.at(l, "files"), $.at(l, "lines")]))), ""]);
  if ($.T($.at(F, "frameworks"))) {
    out = $.iadd(out, [
      "## Frameworks and libraries", "", table(["Kind", "Name", "Declared in"], $.arr($.at(F, "frameworks")).map((f) => $.tuple([$.at(f, "category"), $.at(f, "name"), $.join(", ", $.arr($.slice($.at(f, "evidence"), null, 3)).map((e) => `\`${$.str(e)}\``))]))), "",
    ]);
  }
  if ($.T($.at(F, "components"))) {
    out = $.iadd(out, [
      "## Components", "", "Folders with their own manifest: in a monorepo, its services, apps and packages.", "",
      table(["Folder", "Name", "Manifest"], $.arr($.at(F, "components")).map((c) => $.tuple([`\`${$.str($.at(c, "path"))}\``, $.at(c, "name"), $.join(", ", $.at(c, "kinds"))]))), "",
    ]);
  }
  out = $.iadd(out, [
    "## Top-level folders", "", table(["Folder", "Code files", "Main language"], $.arr($.at(F, "modules")).map((m) => $.tuple([`\`${$.str($.at(m, "path"))}\``, $.at(m, "files"), $.at(m, "main_language")]))), "",
  ]);
  const cmds = [];
  const run = runner(F, repo);
  for (m of $.iter($.at(F, "manifests"))) {
    for (const [name, script] of $.iter($.items($.at(m, "scripts")))) {
      how = ($.at(m, "kind") === "npm" ? `${$.str(run)} ${$.str(name)}` : ($.at(m, "kind") === "make" ? script : name));
      if ($.at(m, "kind") === "npm" && os.path.dirname($.at(m, "path"))) {
        how = `cd ${os.path.dirname($.at(m, "path"))} && ${$.str(how)}`;
      }
      $.append(cmds, $.tuple([`\`${$.str($.at(m, "path"))}\``, `\`${$.str(how)}\``, ($.at(m, "kind") === "make" ? "" : ($.at(m, "kind") === "npm" ? `\`${$.str(script)}\`` : ""))]));
    }
  }
  if (cmds.length > 0) {
    out = $.iadd(out, [
      "## How to build, run and test", "", "The commands the manifests declare; the README says which to use when.", "",
      table(["Declared in", "Command", "Runs"], $.slice(cmds, null, 120)), "",
    ]);
  }
  if ($.T($.at(F, "docs")) || $.T($.at(F, "adr_dirs"))) {
    out = $.iadd(out, ["## Documentation in the repository", ""]);
    out = $.iadd(out, $.arr($.slice($.at(F, "docs"), null, 60)).map((d) => `- \`${$.str($.at(d, "path"))}\`: ${$.str($.at(d, "title"))}`));
    out = $.iadd(out, $.plus($.arr($.at(F, "adr_dirs")).map((d) => `- Decision records: \`${$.str(d)}/\``), [""]));
  }
  return $.join("\n", out);
}

export function body_api(F) {
  let r, rows;
  if (!$.T($.at(F, "routes"))) {
    return "No HTTP routes were found. If the system serves an API, its framework needs a reader in `repo_scan.mjs` (see the skill's references/readers.md), or add its OpenAPI file to the repository.";
  }
  let out = [
    ((`${$.str($.len($.at(F, "routes")))} HTTP routes, read from the code` + ($.T($.at(F, "openapi")) ? ((" and OpenAPI files (" + $.join(", ", $.arr($.at(F, "openapi")).map((p) => `\`${$.str(p)}\``))) + ")") : "")) + "."),
    "Paths are as written in the code: a router's mount prefix that is set elsewhere may be missing.", "",
  ];
  const groups = $.dict();
  for (r of $.iter($.at(F, "routes"))) {
    $.append($.setdefault(groups, R.component_of(F, $.at(r, "file")), []), r);
  }
  for (const g of $.iter($.sorted(groups))) {
    rows = $.sorted($.at(groups, g), { key: (r) => $.tuple([$.at(r, "path"), $.at(r, "method")]) });
    out = $.iadd(out, [`## ${$.str(g)}`, "", table(["Method", "Path", "File", "Read as"], rows.map((r) => $.tuple([$.at(r, "method"), `\`${$.str($.at(r, "path"))}\``, `\`${$.str($.at(r, "file"))}\``, $.at(r, "framework")]))), ""]);
  }
  return $.join("\n", out);
}

export function body_screens(F) {
  let s;
  if (!$.T($.at(F, "screens"))) {
    return "No screens, pages or views were found in the code.";
  }
  let out = [
    "Every screen, page and view found in the frontend code. A designer's or PO's map of the product;",
    "the product pages explain what each one is for.", "",
  ];
  const groups = $.dict();
  for (s of $.iter($.at(F, "screens"))) {
    $.append($.setdefault(groups, R.component_of(F, $.at(s, "file")), []), s);
  }
  for (const g of $.iter($.sorted(groups))) {
    out = $.iadd(out, [`## ${$.str(g)}`, "", table(["Screen", "Kind", "File"], $.arr($.at(groups, g)).map((s) => $.tuple([`\`${$.str($.at(s, "screen"))}\``, $.at(s, "kind"), `\`${$.str($.at(s, "file"))}\``]))), ""]);
  }
  return $.join("\n", out);
}

export function _col(f) {
  const bits = [];
  if ($.T($.get(f, "pk"))) {
    $.append(bits, "PK");
  }
  if ($.T($.get(f, "ref"))) {
    $.append(bits, `→ ${$.str($.at(f, "ref"))}`);
  }
  if ($.T($.get(f, "unique"))) {
    $.append(bits, "unique");
  }
  if ($.get(f, "nullable") === false && !$.T($.get(f, "pk"))) {
    $.append(bits, "required");
  }
  return (`\`${$.str($.at(f, "name"))}\` ${$.str($.at(f, "type"))}` + (bits.length > 0 ? ((" (" + $.join(", ", bits)) + ")") : ""));
}

export function body_data(F) {
  let tabs, views, rows, t, size, n, e, tname, in_db, ident;
  let out = [];
  const dbs = $.get(F, "databases", []);
  const tables_seen = $.set();
  let rels = [];
  if ($.T(dbs)) {
    out = $.iadd(out, ["## Databases", "", "Read from schema snapshots in `sources/db/` (`db_schema.mjs`): structure and comments only, never rows.", ""]);
    for (const db of $.iter(dbs)) {
      tabs = $.arr($.at(db, "tables")).filter((t) => $.at(t, "kind") === "table");
      views = $.arr($.at(db, "tables")).filter((t) => $.at(t, "kind") === "view");
      out = $.iadd(out, [
        `### Database \`${$.str($.at(db, "name"))}\` (${$.str($.at(db, "dialect"))}, ${$.str($.at(db, "origin"))})`, "",
        `${$.str($.len(tabs))} tables, ${$.str($.len(views))} views, ${$.str($.len($.at(db, "enums")))} enum types.`, "",
      ]);
      rows = [];
      for (t of $.iter(tabs)) {
        $.add(tables_seen, $.lower($.at(t, "name")));
        size = "";
        if ($.get(t, "rows_estimate") != null) {
          n = $.at(t, "rows_estimate");
          size = ($.eq(n, 0) ? "empty" : ($.lt(n, 1000) ? "< 1k" : ($.lt(n, 1000000) ? "< 1M" : "1M+")));
        }
        $.append(rows, $.tuple([
          `\`${$.str($.at(t, "name"))}\``, $.at(t, "comment"), $.join("; ", $.arr($.at(t, "fields")).map((f) => _col(f))),
          $.join("; ", $.arr($.at(t, "checks")).map((c) => `\`${$.str(c)}\``)), size,
        ]));
        rels = $.iadd(rels, $.arr($.at(t, "fields")).filter((f) => $.T($.get(f, "ref"))).map((f) => $.tuple([$.at(t, "name"), $.at(f, "ref"), $.at(f, "name")])));
      }
      out = $.iadd(out, [table(["Table", "Meaning (comment)", "Columns", "CHECK rules", "Size"], rows), ""]);
      if (views.length > 0) {
        out = $.iadd(out, [("Views: " + $.join(", ", views.map((v) => `\`${$.str($.at(v, "name"))}\``))), ""]);
      }
    }
  }
  const code = $.at(F, "entities");
  if ($.T(code)) {
    out = $.iadd(out, [
      "## Entities in the code", "", "Read from ORM models, schema files and migrations. Where the database snapshot has the same table, the snapshot is the truth.", "",
    ]);
    rows = [];
    for (e of $.iter(code)) {
      tname = $.or($.at(e, "table"), () => $.at(e, "name"));
      in_db = ($.in_($.lower(tname), tables_seen) || $.in_(snake($.at(e, "name")), tables_seen) || $.in_($.plus(snake($.at(e, "name")), "s"), tables_seen));
      $.append(rows, $.tuple([
        `\`${$.str($.at(e, "name"))}\``, ($.T($.at(e, "table")) && !$.eq($.at(e, "table"), $.at(e, "name")) ? `\`${$.str($.at(e, "table"))}\`` : ""), $.at(e, "source"),
        `\`${$.str($.at(e, "file"))}\``, $.join("; ", $.arr($.at(e, "fields")).map((f) => _col(f))),
        $.join("; ", $.arr($.at(e, "checks")).map((c) => `\`${$.str(c)}\``)), (in_db ? "yes" : ""),
      ]));
      if (!$.T(dbs) || !in_db) {
        rels = $.iadd(rels, $.arr($.at(e, "fields")).filter((f) => $.T($.get(f, "ref"))).map((f) => $.tuple([$.at(e, "name"), $.at(f, "ref"), $.at(f, "name")])));
      }
    }
    out = $.iadd(out, [table(["Entity", "Table", "Read from", "File", "Fields", "CHECK rules", "In a DB snapshot"], rows), ""]);
  }
  if (!$.T(dbs) && !$.T(code)) {
    out = $.iadd(out, [
      "No database schema, migration or ORM model was found. If the system has a database, add a snapshot:",
      "`db_schema.mjs from-dump schema.sql --name main` or `db_schema.mjs introspect --env DATABASE_URL --name main`.", "",
    ]);
  }
  if (rels.length > 0) {
    out = $.iadd(out, [
      "## Relations", "", ("Each line is a foreign key: the left table points at the right one." + ($.len(rels) > ER_LIMIT ? ` The first ${$.str(ER_LIMIT)} are drawn.` : "")), "", "```mermaid", "erDiagram",
    ]);
    ident = (s) => re.sub(String.raw`\W`, "_", s);
    for (const [frm, to, col] of $.iter($.slice($.sorted($.set(rels)), null, ER_LIMIT))) {
      $.append(out, `    ${$.str(ident(to))} ||--o{ ${$.str(ident(frm))} : "${$.str(col)}"`);
    }
    out = $.iadd(out, ["```", ""]);
  }
  let enums = $.arr($.at(F, "enums")).map((e) => $.tuple([$.at(e, "name"), $.at(e, "values"), `\`${$.str($.at(e, "file"))}\``, "code"]));
  for (const db of $.iter(dbs)) {
    enums = $.iadd(enums, $.arr($.at(db, "enums")).map((e) => $.tuple([$.at(e, "name"), $.at(e, "values"), `database \`${$.str($.at(db, "name"))}\``, "database"])));
  }
  if (enums.length > 0) {
    out = $.iadd(out, [
      "## Value sets", "", "Named sets of allowed values: statuses, kinds, roles. A status set is usually a lifecycle a product owner can explain; the business pages say what each value means.", "",
      table(["Name", "Values", "Defined in"], enums.map(([n, v, w, _]) => $.tuple([`\`${$.str(n)}\``, $.join(", ", v), w]))), "",
    ]);
  }
  return $.join("\n", out);
}

export function body_integrations(F) {
  let out = [];
  if ($.T($.at(F, "integrations"))) {
    out = $.iadd(out, [
      "## External services", "", "Named by the dependencies the manifests declare. A dependency shows the system *can* talk to the service; the code that calls it is in the component that declares it.", "",
      table(["Category", "Service", "Declared in"], $.arr($.at(F, "integrations")).map((i) => $.tuple([$.at(i, "category"), $.at(i, "name"), $.join(", ", $.arr($.slice($.at(i, "evidence"), null, 3)).map((e) => `\`${$.str(e)}\``))]))), "",
    ]);
  }
  if ($.T($.at(F, "messaging"))) {
    out = $.iadd(out, [
      "## Topics, queues and jobs", "", table(["Kind", "Name", "Direction", "File"], $.arr($.at(F, "messaging")).map((m) => $.tuple([$.at(m, "kind"), `\`${$.str($.at(m, "name"))}\``, $.at(m, "direction"), `\`${$.str($.at(m, "file"))}\``]))), "",
    ]);
  }
  return ($.join("\n", out) || "No external services, topics or queues were found.");
}

export function body_runtime(F) {
  let t;
  let out = [];
  if ($.T($.at(F, "env"))) {
    out = $.iadd(out, [
      "## Environment variables", "", "Names the code and config files read. Values are never read: see the README or `.env.example` for what to set.", "", table(["Name", "Read in"], $.arr($.at(F, "env")).map((e) => $.tuple([`\`${$.str($.at(e, "name"))}\``, $.join(", ", $.arr($.at(e, "files")).map((f) => `\`${$.str(f)}\``))]))), "",
    ]);
  }
  const inf = $.at(F, "infra");
  if ($.T($.at(inf, "docker"))) {
    out = $.iadd(out, [
      "## Container images", "", table(["Dockerfile", "Based on", "Exposes"], $.arr($.at(inf, "docker")).map((d) => $.tuple([`\`${$.str($.at(d, "file"))}\``, $.join(", ", $.at(d, "from")), $.join(", ", $.at(d, "expose"))]))), "",
    ]);
  }
  if ($.T($.at(inf, "compose"))) {
    out = $.iadd(out, [
      "## Local stack (compose)", "", table(["Service", "Image", "Ports", "File"], $.arr($.at(inf, "compose")).map((s) => $.tuple([$.at(s, "name"), $.at(s, "image"), $.join(", ", $.at(s, "ports")), `\`${$.str($.at(s, "file"))}\``]))), "",
    ]);
  }
  if ($.T($.at(inf, "k8s")) || $.T($.at(inf, "helm"))) {
    out = $.iadd(out, ["## Container orchestration", ""]);
    if ($.T($.at(inf, "helm"))) {
      out = $.iadd(out, [("Helm charts: " + $.join(", ", $.arr($.at(inf, "helm")).map((h) => `\`${$.str($.at(h, "name"))}\` (\`${$.str($.at(h, "file"))}\`)`))), ""]);
    }
    if ($.T($.at(inf, "k8s"))) {
      out = $.iadd(out, [table(["Kind", "Name", "File"], $.arr($.at(inf, "k8s")).map((k) => $.tuple([$.at(k, "kind"), $.at(k, "name"), `\`${$.str($.at(k, "file"))}\``]))), ""]);
    }
  }
  if ($.T($.at(inf, "terraform"))) {
    out = $.iadd(out, [
      "## Cloud infrastructure (Terraform)", "", table(["Resource type", "Name", "File"], $.arr($.at(inf, "terraform")).map((t) => $.tuple([$.at(t, "type"), $.at(t, "name"), `\`${$.str($.at(t, "file"))}\``]))), "",
    ]);
  }
  if ($.T($.at(F, "ci"))) {
    out = $.iadd(out, [
      "## CI pipelines", "", table(["System", "File", "Name", "Jobs", "Runs on"], $.arr($.at(F, "ci")).map((c) => $.tuple([$.at(c, "system"), `\`${$.str($.at(c, "file"))}\``, $.at(c, "name"), $.join(", ", $.at(c, "jobs")), $.join(", ", $.at(c, "triggers"))]))), "",
    ]);
  }
  t = $.at(F, "tests");
  const tf = $.arr($.at(F, "frameworks")).filter((f) => $.at(f, "category") === "test").map((f) => $.at(f, "name"));
  out = $.iadd(out, [
    "## Tests", "", (((`${$.str($.at(t, "files"))} test files` + ($.T($.at(t, "by_language")) ? (": " + $.join(", ", $.sorted($.items($.at(t, "by_language"))).map(([k, v]) => `${$.str(k)} ${$.str(v)}`))) : "")) + (tf.length > 0 ? (". Frameworks: " + $.join(", ", tf)) : "")) + "."), "",
  ]);
  if ($.T($.at(F, "codeowners"))) {
    out = $.iadd(out, ["## Code owners", "", table(["Path", "Owners"], $.arr($.at(F, "codeowners")).map((c) => $.tuple([`\`${$.str($.at(c, "pattern"))}\``, $.join(" ", $.at(c, "owners"))]))), ""]);
  }
  return $.join("\n", out);
}

// ---------------------------------------------------------------- the profile kb_build.mjs loads
/** {file name: fn(cfg, facts)} in kb_build.mjs's shape, for `[knowledge] profile = "generic"`. */
export function generators(kb) {
  function F_of(cfg) {
    const k = $.get(cfg, "knowledge", $.dict());
    return facts($.at(cfg, "_repo_root"), kb.hub_root(cfg), $.tuple($.get(k, "exclude", R.DEFAULT_EXCLUDE)));
  }
  function top_sources(F) {
    return $.sorted($.bitor($.set($.arr($.at(F, "manifests")).map((m) => $.at(m, "path"))), $.set(["README.md"])));
  }
  function mk(title, summary, audience, fn, sources = null) {
    return (cfg, _F) => kb.page(cfg, title, summary, audience, ($.T(sources) ? sources(F_of(cfg)) : top_sources(F_of(cfg))), fn(cfg, F_of(cfg)));
  }
  function facts_json(cfg, _F) {
    const F = $.dict(F_of(cfg));
    return (json.dumps(F, { indent: 2, sort_keys: true }) + "\n");
  }
  const gens = $.dict({
    "system.md": mk("What the system is made of", "Languages, frameworks, components, folders, build/run/test commands and docs, read from the repository.", TECH, (cfg, F) => body_system(F, $.at(cfg, "_repo_root"))),
    "api.md": mk("API map", "Every HTTP route by component, read from the code and OpenAPI files.", TECH, (cfg, F) => body_api(F), (F) => $.slice($.sorted($.set($.arr($.at(F, "routes")).map((r) => $.at(r, "file")))), null, 40)),
    "screens.md": mk("Screen map", "Every screen, page and view of the frontend, read from the code.", ["designer", "po", "developer", "qa"], (cfg, F) => body_screens(F)),
    "data.md": mk("Data model", "Databases, tables, entities, keys, relations, CHECK rules and value sets, from schema snapshots and the code.", ["architect", "developer", "qa", "po"], (cfg, F) => body_data(F)),
    "integrations.md": mk("External services and messaging", "Which outside services the system depends on, and its topics, queues and jobs.", ["architect", "developer", "ops", "po"], (cfg, F) => body_integrations(F)),
    "runtime.md": mk("Configuration, deployment and CI", "Environment variable names, containers, orchestration manifests, Terraform, CI pipelines, tests and owners.", ["developer", "ops", "qa", "architect"], (cfg, F) => body_runtime(F)),
    "facts.json": facts_json,
  });
  // Only a project that uses AI-DLC specs gets a features page; kb_build skips a generator that returns None.
  $.put(gens, "features.md", (cfg, F) => (os.path.isdir(_specs(cfg)) ? kb.gen_features(cfg, F) : null));
  return gens;
}

export function _specs(cfg) {
  return os.path.join($.at(cfg, "_repo_root"), $.get($.get(cfg, "specs", $.dict()), "root", "aidlc/specs"));
}

export function main() {
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("cmd", { choices: ["preview"] });
  ap.add_argument("--repo", { default: "." });
  ap.add_argument("--hub", { default: null, help: "where database snapshots live (default <repo>/aidlc/knowledge)" });
  ap.add_argument("--page", { default: null, help: "one page: system.md, api.md, screens.md, data.md, integrations.md, runtime.md" });
  const a = ap.parse_args();
  const hub = $.or(a.hub, () => os.path.join(a.repo, "aidlc", "knowledge"));
  const F = facts(a.repo, hub);
  const bodies = $.dict({
    "system.md": () => body_system(F, a.repo), "api.md": () => body_api(F), "screens.md": () => body_screens(F),
    "data.md": () => body_data(F), "integrations.md": () => body_integrations(F), "runtime.md": () => body_runtime(F),
  });
  for (const [name, fn] of $.iter($.items(bodies))) {
    if ($.in_(a.page, $.tuple([null, name]))) {
      $.print(`\n===== ${$.str(name)} =====\n\n${$.str(fn())}`);
    }
  }
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
