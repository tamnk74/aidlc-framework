#!/usr/bin/env python3
"""The technical pages of a knowledge hub, for any repository: facts from repo_scan.py and database
snapshots from db_schema.py, rendered in kb_build.py's page format.

It runs as the `generic` knowledge profile: in the project's aidlc/config.toml set

    [knowledge]
    root = "aidlc/knowledge"
    profile = "generic"
    exclude = [".claude", "aidlc"]      # optional; folders that are not the system

and `kb_build.py build` writes these pages to `<hub>/generated/`; `kb_build.py check` (CI) fails when
they no longer match the code. Pages:

  system.md        languages, frameworks, components, modules, how to build, run and test, docs
  api.md           every HTTP route by component
  screens.md       every screen, page and view
  data.md          databases (snapshots) and code entities, keys, relations (Mermaid ER), CHECK rules, value sets
  integrations.md  external services by category; topics, queues and jobs
  runtime.md       environment variable names, containers, orchestration manifests, Terraform, CI pipelines, tests, owners
  features.md      the AI-DLC spec folders (only when the project has aidlc/specs)
  facts.json       everything above as data, for tools and AI agents (biz_check.py reads it)

Preview without a hub: `repo_pages.py preview --repo <path> [--page data.md]`.
"""
import argparse, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import repo_scan as R
import db_schema as D

TECH = ["architect", "developer", "qa", "ops"]
ER_LIMIT = 60
_cache = {}


def cell(v):
    return str(v).replace("|", "\\|").replace("\n", " ")


def table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(cell(c) if c not in (None, "") else "-" for c in r) + " |" for r in rows]
    return "\n".join(out)


def facts(repo, hub, exclude=R.DEFAULT_EXCLUDE):
    key = (os.path.abspath(repo), os.path.abspath(hub), tuple(exclude))
    if key not in _cache:
        F = R.scan(repo, exclude)
        F["databases"] = D.load_snapshots(hub)
        _cache[key] = F
    return _cache[key]


def snake(name):
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def runner(F, repo):
    if os.path.isfile(os.path.join(repo, "pnpm-lock.yaml")):
        return "pnpm"
    if os.path.isfile(os.path.join(repo, "yarn.lock")):
        return "yarn"
    if os.path.isfile(os.path.join(repo, "bun.lockb")) or os.path.isfile(os.path.join(repo, "bun.lock")):
        return "bun run"
    return "npm run"


# ---------------------------------------------------------------- pages (bodies)

def body_system(F, repo):
    out = [f"What `{F['repo']}` is built from, read from its manifests and files ({F['files']} files).", ""]
    out += ["## Languages", "", table(["Language", "Files", "Lines"], [(l["language"], l["files"], l["lines"]) for l in F["languages"]]), ""]
    if F["frameworks"]:
        out += ["## Frameworks and libraries", "", table(["Kind", "Name", "Declared in"],
                [(f["category"], f["name"], ", ".join(f"`{e}`" for e in f["evidence"][:3])) for f in F["frameworks"]]), ""]
    if F["components"]:
        out += ["## Components", "", "Folders with their own manifest: in a monorepo, its services, apps and packages.", "",
                table(["Folder", "Name", "Manifest"], [(f"`{c['path']}`", c["name"], ", ".join(c["kinds"])) for c in F["components"]]), ""]
    out += ["## Top-level folders", "", table(["Folder", "Code files", "Main language"],
            [(f"`{m['path']}`", m["files"], m["main_language"]) for m in F["modules"]]), ""]
    cmds = []
    run = runner(F, repo)
    for m in F["manifests"]:
        for name, script in m["scripts"].items():
            how = f"{run} {name}" if m["kind"] == "npm" else (script if m["kind"] == "make" else name)
            if m["kind"] == "npm" and os.path.dirname(m["path"]):
                how = f"cd {os.path.dirname(m['path'])} && {how}"
            cmds.append((f"`{m['path']}`", f"`{how}`", "" if m["kind"] == "make" else f"`{script}`" if m["kind"] == "npm" else ""))
    if cmds:
        out += ["## How to build, run and test", "", "The commands the manifests declare; the README says which to use when.", "",
                table(["Declared in", "Command", "Runs"], cmds[:120]), ""]
    if F["docs"] or F["adr_dirs"]:
        out += ["## Documentation in the repository", ""]
        out += [f"- `{d['path']}`: {d['title']}" for d in F["docs"][:60]]
        out += [f"- Decision records: `{d}/`" for d in F["adr_dirs"]] + [""]
    return "\n".join(out)


def body_api(F):
    if not F["routes"]:
        return ("No HTTP routes were found. If the system serves an API, its framework needs a reader in "
                "`repo_scan.py` (see the skill's references/readers.md), or add its OpenAPI file to the repository.")
    out = [f"{len(F['routes'])} HTTP routes, read from the code" + (" and OpenAPI files (" + ", ".join(f"`{p}`" for p in F["openapi"]) + ")" if F["openapi"] else "") + ".",
           "Paths are as written in the code: a router's mount prefix that is set elsewhere may be missing.", ""]
    groups = {}
    for r in F["routes"]:
        groups.setdefault(R.component_of(F, r["file"]), []).append(r)
    for g in sorted(groups):
        rows = sorted(groups[g], key=lambda r: (r["path"], r["method"]))
        out += [f"## {g}", "", table(["Method", "Path", "File", "Read as"], [(r["method"], f"`{r['path']}`", f"`{r['file']}`", r["framework"]) for r in rows]), ""]
    return "\n".join(out)


def body_screens(F):
    if not F["screens"]:
        return "No screens, pages or views were found in the code."
    out = ["Every screen, page and view found in the frontend code. A designer's or PO's map of the product;",
           "the product pages explain what each one is for.", ""]
    groups = {}
    for s in F["screens"]:
        groups.setdefault(R.component_of(F, s["file"]), []).append(s)
    for g in sorted(groups):
        out += [f"## {g}", "", table(["Screen", "Kind", "File"], [(f"`{s['screen']}`", s["kind"], f"`{s['file']}`") for s in groups[g]]), ""]
    return "\n".join(out)


def _col(f):
    bits = []
    if f.get("pk"):
        bits.append("PK")
    if f.get("ref"):
        bits.append(f"→ {f['ref']}")
    if f.get("unique"):
        bits.append("unique")
    if f.get("nullable") is False and not f.get("pk"):
        bits.append("required")
    return f"`{f['name']}` {f['type']}" + (" (" + ", ".join(bits) + ")" if bits else "")


def body_data(F):
    out = []
    dbs = F.get("databases", [])
    tables_seen = set()
    rels = []
    if dbs:
        out += ["## Databases", "", "Read from schema snapshots in `sources/db/` (`db_schema.py`): structure and comments only, never rows.", ""]
        for db in dbs:
            tabs = [t for t in db["tables"] if t["kind"] == "table"]
            views = [t for t in db["tables"] if t["kind"] == "view"]
            out += [f"### Database `{db['name']}` ({db['dialect']}, {db['origin']})", "",
                    f"{len(tabs)} tables, {len(views)} views, {len(db['enums'])} enum types.", ""]
            rows = []
            for t in tabs:
                tables_seen.add(t["name"].lower())
                size = ""
                if t.get("rows_estimate") is not None:
                    n = t["rows_estimate"]
                    size = "empty" if n == 0 else "< 1k" if n < 1000 else "< 1M" if n < 1_000_000 else "1M+"
                rows.append((f"`{t['name']}`", t["comment"], "; ".join(_col(f) for f in t["fields"]),
                             "; ".join(f"`{c}`" for c in t["checks"]), size))
                rels += [(t["name"], f["ref"], f["name"]) for f in t["fields"] if f.get("ref")]
            out += [table(["Table", "Meaning (comment)", "Columns", "CHECK rules", "Size"], rows), ""]
            if views:
                out += ["Views: " + ", ".join(f"`{v['name']}`" for v in views), ""]
    code = F["entities"]
    if code:
        out += ["## Entities in the code", "", "Read from ORM models, schema files and migrations. "
                "Where the database snapshot has the same table, the snapshot is the truth.", ""]
        rows = []
        for e in code:
            tname = e["table"] or e["name"]
            in_db = tname.lower() in tables_seen or snake(e["name"]) in tables_seen or snake(e["name"]) + "s" in tables_seen
            rows.append((f"`{e['name']}`", f"`{e['table']}`" if e["table"] and e["table"] != e["name"] else "", e["source"],
                         f"`{e['file']}`", "; ".join(_col(f) for f in e["fields"]),
                         "; ".join(f"`{c}`" for c in e["checks"]), "yes" if in_db else ""))
            if not dbs or not in_db:
                rels += [(e["name"], f["ref"], f["name"]) for f in e["fields"] if f.get("ref")]
        out += [table(["Entity", "Table", "Read from", "File", "Fields", "CHECK rules", "In a DB snapshot"], rows), ""]
    if not dbs and not code:
        out += ["No database schema, migration or ORM model was found. If the system has a database, add a snapshot:",
                "`db_schema.py from-dump schema.sql --name main` or `db_schema.py introspect --env DATABASE_URL --name main`.", ""]
    if rels:
        out += ["## Relations", "", "Each line is a foreign key: the left table points at the right one." +
                (f" The first {ER_LIMIT} are drawn." if len(rels) > ER_LIMIT else ""), "", "```mermaid", "erDiagram"]
        ident = lambda s: re.sub(r"\W", "_", s)
        for frm, to, col in sorted(set(rels))[:ER_LIMIT]:
            out.append(f"    {ident(to)} ||--o{{ {ident(frm)} : \"{col}\"")
        out += ["```", ""]
    enums = [(e["name"], e["values"], f"`{e['file']}`", "code") for e in F["enums"]]
    for db in dbs:
        enums += [(e["name"], e["values"], f"database `{db['name']}`", "database") for e in db["enums"]]
    if enums:
        out += ["## Value sets", "", "Named sets of allowed values: statuses, kinds, roles. A status set is usually a lifecycle "
                "a product owner can explain; the business pages say what each value means.", "",
                table(["Name", "Values", "Defined in"], [(f"`{n}`", ", ".join(v), w) for n, v, w, _ in enums]), ""]
    return "\n".join(out)


def body_integrations(F):
    out = []
    if F["integrations"]:
        out += ["## External services", "", "Named by the dependencies the manifests declare. A dependency shows the system *can* talk "
                "to the service; the code that calls it is in the component that declares it.", "",
                table(["Category", "Service", "Declared in"], [(i["category"], i["name"], ", ".join(f"`{e}`" for e in i["evidence"][:3]))
                                                               for i in F["integrations"]]), ""]
    if F["messaging"]:
        out += ["## Topics, queues and jobs", "", table(["Kind", "Name", "Direction", "File"],
                [(m["kind"], f"`{m['name']}`", m["direction"], f"`{m['file']}`") for m in F["messaging"]]), ""]
    return "\n".join(out) or "No external services, topics or queues were found."


def body_runtime(F):
    out = []
    if F["env"]:
        out += ["## Environment variables", "", "Names the code and config files read. Values are never read: see the README or "
                "`.env.example` for what to set.", "", table(["Name", "Read in"], [(f"`{e['name']}`", ", ".join(f"`{f}`" for f in e["files"])) for e in F["env"]]), ""]
    inf = F["infra"]
    if inf["docker"]:
        out += ["## Container images", "", table(["Dockerfile", "Based on", "Exposes"],
                [(f"`{d['file']}`", ", ".join(d["from"]), ", ".join(d["expose"])) for d in inf["docker"]]), ""]
    if inf["compose"]:
        out += ["## Local stack (compose)", "", table(["Service", "Image", "Ports", "File"],
                [(s["name"], s["image"], ", ".join(s["ports"]), f"`{s['file']}`") for s in inf["compose"]]), ""]
    if inf["k8s"] or inf["helm"]:
        out += ["## Container orchestration", ""]
        if inf["helm"]:
            out += ["Helm charts: " + ", ".join(f"`{h['name']}` (`{h['file']}`)" for h in inf["helm"]), ""]
        if inf["k8s"]:
            out += [table(["Kind", "Name", "File"], [(k["kind"], k["name"], f"`{k['file']}`") for k in inf["k8s"]]), ""]
    if inf["terraform"]:
        out += ["## Cloud infrastructure (Terraform)", "", table(["Resource type", "Name", "File"],
                [(t["type"], t["name"], f"`{t['file']}`") for t in inf["terraform"]]), ""]
    if F["ci"]:
        out += ["## CI pipelines", "", table(["System", "File", "Name", "Jobs", "Runs on"],
                [(c["system"], f"`{c['file']}`", c["name"], ", ".join(c["jobs"]), ", ".join(c["triggers"])) for c in F["ci"]]), ""]
    t = F["tests"]
    tf = [f["name"] for f in F["frameworks"] if f["category"] == "test"]
    out += ["## Tests", "", f"{t['files']} test files" + (": " + ", ".join(f"{k} {v}" for k, v in sorted(t["by_language"].items())) if t["by_language"] else "") +
            (". Frameworks: " + ", ".join(tf) if tf else "") + ".", ""]
    if F["codeowners"]:
        out += ["## Code owners", "", table(["Path", "Owners"], [(f"`{c['pattern']}`", " ".join(c["owners"])) for c in F["codeowners"]]), ""]
    return "\n".join(out)


# ---------------------------------------------------------------- the profile kb_build.py loads

def generators(kb):
    """{file name: fn(cfg, facts)} in kb_build.py's shape, for `[knowledge] profile = "generic"`."""
    def F_of(cfg):
        k = cfg.get("knowledge", {})
        return facts(cfg["_repo_root"], kb.hub_root(cfg), tuple(k.get("exclude", R.DEFAULT_EXCLUDE)))

    def top_sources(F):
        return sorted({m["path"] for m in F["manifests"]} | {"README.md"})

    def mk(title, summary, audience, fn, sources=None):
        return lambda cfg, _F: kb.page(cfg, title, summary, audience, sources(F_of(cfg)) if sources else top_sources(F_of(cfg)), fn(cfg, F_of(cfg)))

    def facts_json(cfg, _F):
        F = dict(F_of(cfg))
        return json.dumps(F, indent=2, sort_keys=True) + "\n"

    gens = {
        "system.md": mk("What the system is made of", "Languages, frameworks, components, folders, build/run/test commands and docs, read from the repository.",
                        TECH, lambda cfg, F: body_system(F, cfg["_repo_root"])),
        "api.md": mk("API map", "Every HTTP route by component, read from the code and OpenAPI files.", TECH, lambda cfg, F: body_api(F),
                     lambda F: sorted({r["file"] for r in F["routes"]})[:40]),
        "screens.md": mk("Screen map", "Every screen, page and view of the frontend, read from the code.",
                         ["designer", "po", "developer", "qa"], lambda cfg, F: body_screens(F)),
        "data.md": mk("Data model", "Databases, tables, entities, keys, relations, CHECK rules and value sets, from schema snapshots and the code.",
                      ["architect", "developer", "qa", "po"], lambda cfg, F: body_data(F)),
        "integrations.md": mk("External services and messaging", "Which outside services the system depends on, and its topics, queues and jobs.",
                              ["architect", "developer", "ops", "po"], lambda cfg, F: body_integrations(F)),
        "runtime.md": mk("Configuration, deployment and CI", "Environment variable names, containers, orchestration manifests, Terraform, CI pipelines, tests and owners.",
                         ["developer", "ops", "qa", "architect"], lambda cfg, F: body_runtime(F)),
        "facts.json": facts_json,
    }
    # Only a project that uses AI-DLC specs gets a features page; kb_build skips a generator that returns None.
    gens["features.md"] = lambda cfg, F: kb.gen_features(cfg, F) if os.path.isdir(_specs(cfg)) else None
    return gens


def _specs(cfg):
    return os.path.join(cfg["_repo_root"], cfg.get("specs", {}).get("root", "aidlc/specs"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["preview"])
    ap.add_argument("--repo", default=".")
    ap.add_argument("--hub", default=None, help="where database snapshots live (default <repo>/aidlc/knowledge)")
    ap.add_argument("--page", default=None, help="one page: system.md, api.md, screens.md, data.md, integrations.md, runtime.md")
    a = ap.parse_args()
    hub = a.hub or os.path.join(a.repo, "aidlc", "knowledge")
    F = facts(a.repo, hub)
    bodies = {"system.md": lambda: body_system(F, a.repo), "api.md": lambda: body_api(F), "screens.md": lambda: body_screens(F),
              "data.md": lambda: body_data(F), "integrations.md": lambda: body_integrations(F), "runtime.md": lambda: body_runtime(F)}
    for name, fn in bodies.items():
        if a.page in (None, name):
            print(f"\n===== {name} =====\n\n{fn()}")


if __name__ == "__main__":
    main()
