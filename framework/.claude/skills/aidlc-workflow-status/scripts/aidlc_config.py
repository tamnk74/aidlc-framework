#!/usr/bin/env python3
"""AI-DLC project configuration: where the specs live, which repositories, services, environments.

Every AI-DLC script reads its defaults from here, so the framework works in any project: copy
`.claude/skills` and `.claude/agents`, run `aidlc_config.py init`, edit `aidlc/config.toml`.

Usage:
  aidlc_config.py show                      # resolved config as JSON (defaults + file + local + env)
  aidlc_config.py get specs.root            # one value (lists and tables print as JSON)
  aidlc_config.py validate                  # check the config and that the folders it names exist
  aidlc_config.py init [--name NAME] [--specs-root aidlc/specs]   # scaffold config and specs folders
  aidlc_config.py new-feature SLUG [--title "Title"] [--lane fast]  # next numbered feature folder
  aidlc_config.py next                      # next free feature number, ADR number and service port
  aidlc_config.py strict                    # is strict mode on, and where is it set?
  aidlc_config.py strict on|off             # set [gates] strict in aidlc/config.toml

Features are built in parallel, so "free" means free everywhere this clone can see: this checkout, every
other git worktree (uncommitted files too) and every local and fetched branch. Run `git fetch` first.

Lookup order (later wins): built-in defaults, `aidlc/config.toml`, `aidlc/config.local.toml`
(personal, git-ignored), environment variables:
  AIDLC_CONFIG        path to another config file (replaces aidlc/config.toml)
  AIDLC_SPECS_ROOT    overrides specs.root
Config is TOML (Python 3.11+ standard library, no packages). Paths are relative to the repo root,
the folder that holds `aidlc/` (found by walking up from the current directory).
"""
import argparse, copy, functools, json, os, re, subprocess, sys

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    sys.exit("AI-DLC needs Python 3.11+ (tomllib). Upgrade Python or install the `tomli` package as tomllib.")

CONFIG_REL = os.path.join("aidlc", "config.toml")
LOCAL_REL = os.path.join("aidlc", "config.local.toml")

DEFAULTS = {
    "project": {"name": "", "description": "", "default_branch": "main"},
    "specs": {
        "root": "aidlc/specs",           # one NNN-slug folder per feature lives here
        "system_dir": "system",          # shared across features, inside root
        "adr_dir": "system/adr",         # relative to specs.root
        "glossary": "system/glossary.md",
        "architecture": "system/architecture.md",
        "feature_pattern": "{nnn}-{slug}",
        "gate_log": "gates.md",          # inside each feature folder
    },
    "knowledge": {"root": "aidlc/knowledge"},  # the knowledge hub (aidlc-knowledge-hub)
    "framework": {"skills_dir": ".claude/skills", "agents_dir": ".claude/agents", "mirror_dirs": []},
    "gates": {"strict": False},      # true: no approval in advance, no merge that lacks a gate; read it with strict()
    "qa": {"min_pass_must": 100, "min_pass_all": 95, "max_open_critical": 0, "max_open_major": 0},
    "commands": {},
    # aidlc-audit: where the data lives and the limits its findings use (0 = no limit)
    "audit": {"dir": "aidlc/audit", "transcripts_dir": "", "idle_minutes": 60, "min_turn_share": 0.25, "budget_usd_per_feature": 0,
              "max_cost_per_run_usd": 0, "max_reruns": 3, "max_tool_error_rate": 0.10, "max_user_turns": 8,
              "min_aidlc_share": 0.5, "framework_paths": []},
    "repositories": [],
    "services": [],
    "environments": [],
    "people": {},
}


def find_repo_root(start=None):
    """The folder that contains aidlc/config.toml (or an aidlc/ folder); falls back to the cwd."""
    d = os.path.abspath(start or os.getcwd())
    while True:
        if os.path.exists(os.path.join(d, CONFIG_REL)) or os.path.isdir(os.path.join(d, "aidlc")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return os.path.abspath(start or os.getcwd())
        d = parent


def merge(base, over):
    """Tables merge key by key; lists and scalars in `over` replace the base value."""
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            merge(base[k], v)
        else:
            base[k] = v
    return base


def load(start=None):
    root = find_repo_root(start)
    cfg = copy.deepcopy(DEFAULTS)
    main = os.environ.get("AIDLC_CONFIG") or os.path.join(root, CONFIG_REL)
    sources = []
    for path in (main, os.path.join(root, LOCAL_REL)):
        if os.path.exists(path):
            with open(path, "rb") as f:
                merge(cfg, tomllib.load(f))
            sources.append(path)
    if os.environ.get("AIDLC_SPECS_ROOT"):
        cfg["specs"]["root"] = os.environ["AIDLC_SPECS_ROOT"]
    cfg["_repo_root"], cfg["_sources"] = root, sources
    return cfg


def says_team(cfg):
    """Does this one configuration ask for team mode? Anything but "solo" or nothing counts as yes: validate() names it."""
    project = cfg.get("project")
    return isinstance(project, dict) and project.get("mode") not in (None, "", "solo")


def says_strict(cfg):
    """Does this one configuration ask for strict mode, by itself or through team mode? A value that is not true or false
    counts as yes: validate() names it."""
    if says_team(cfg):
        return True
    gates = cfg.get("gates")
    return isinstance(gates, dict) and gates.get("strict") not in (None, False)


@functools.lru_cache(maxsize=None)
def ref_that_says(root, refs, says):
    """The first of these git refs whose aidlc/config.toml passes `says`, or ""."""
    for ref in refs:
        try:
            if says(tomllib.loads(git(root, "show", f"{ref}:./{CONFIG_REL.replace(os.sep, '/')}"))):
                return ref
        except ValueError:                       # a version nobody can read decides nothing
            pass
    return ""


def strict(cfg=None, base=""):
    """Where strict mode (`[gates] strict`, or team mode) is switched on, or "" when it is off.

    The strictest of these counts, so a change cannot loosen the rules it is judged by: this checkout's project file, the
    personal file, the default branch here and on origin, and `base`, the branch a change will merge into."""
    return switched_on(says_strict, cfg, base)


def team(cfg=None, base=""):
    """Where team mode (`[project] mode = "team"`) is switched on, or "" in solo mode. As strict as strict()."""
    return switched_on(says_team, cfg, base)


def switched_on(says, cfg, base):
    cfg = cfg or load()
    root = cfg["_repo_root"]
    for path in dict.fromkeys([os.path.join(root, CONFIG_REL), *cfg["_sources"]]):
        if os.path.isfile(path):
            with open(path, "rb") as f:
                if says(tomllib.load(f)):
                    return os.path.relpath(path, root)
    main = cfg["project"].get("default_branch") or "main"
    return ref_that_says(root, tuple(dict.fromkeys(r for r in (base, main, f"origin/{main}") if r)), says)


def specs_root(cfg=None):
    cfg = cfg or load()
    return os.path.join(cfg["_repo_root"], cfg["specs"]["root"])


def adr_dir(feature_root, cfg=None):
    """A feature's own construction/adr/ if it has one (legacy), else the shared specs ADR folder."""
    own = os.path.join(feature_root, "construction", "adr")
    if os.path.isdir(own):
        return own
    cfg = cfg or load(feature_root)
    return os.path.join(specs_root(cfg), cfg["specs"]["adr_dir"])


def feature_dirs(cfg=None):
    root = specs_root(cfg)
    if not os.path.isdir(root):
        return []
    return sorted(d for d in os.listdir(root) if re.match(r"^\d{3}-", d) and os.path.isdir(os.path.join(root, d)))


def git(root, *args, stdin=None):
    """git's output, or "" outside a repository: numbering must also work without git."""
    try:
        p = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, timeout=30, input=stdin)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return p.stdout if p.returncode == 0 else ""


def on_branches(rel, cfg):
    """{git object id: branch} for the versions of `rel` on every branch. Most branches share one, so this stays quick."""
    root = cfg["_repo_root"]
    prefix = git(root, "rev-parse", "--show-prefix").strip()
    refs = git(root, "for-each-ref", "--format=%(refname:short)", "refs/heads", "refs/remotes").split()
    found = git(root, "cat-file", "--batch-check=%(objectname)", stdin="".join(f"{r}:{prefix}{rel}\n" for r in refs)).splitlines()
    out = {}
    for ref, line in zip(refs, found):
        if not line.endswith(" missing"):
            out.setdefault(line, ref)
    return out


def checkouts(cfg):
    """This repository's folder in every git worktree, this one first."""
    root = cfg["_repo_root"]
    prefix = git(root, "rev-parse", "--show-prefix").strip()
    trees = [l[9:] for l in git(root, "worktree", "list", "--porcelain").splitlines() if l.startswith("worktree ")]
    others = [os.path.normpath(os.path.join(t, prefix)) for t in trees]
    return [root] + [o for o in others if os.path.isdir(o) and os.path.realpath(o) != os.path.realpath(root)]


def version_key(text):
    """(major, minor, patch, released) of the version in a framework manifest; None when it cannot be read."""
    try:
        version = str(json.loads(text).get("version", ""))
    except (ValueError, AttributeError):
        return None
    m = re.match(r"(\d+)\.(\d+)\.(\d+)(-.+)?$", version)
    return ((int(m.group(1)), int(m.group(2)), int(m.group(3)), 0 if m.group(4) else 1), version) if m else None


def newer_framework(cfg):
    """One line when the default branch or another worktree has a newer framework than this checkout: an upgrade or
    a fix reaches only the branch it is committed to. "" when not, or when this folder has no manifest."""
    root, rel = cfg["_repo_root"], "aidlc/.framework-manifest.json"
    read = lambda d: open(os.path.join(d, rel), encoding="utf-8").read() if os.path.isfile(os.path.join(d, rel)) else ""
    here = version_key(read(root))
    if not here:
        return ""
    prefix = git(root, "rev-parse", "--show-prefix").strip()
    main = cfg["project"].get("default_branch") or "main"
    found = [(f"`{ref}`", git(root, "show", f"{ref}:{prefix}{rel}")) for ref in (main, f"origin/{main}")]
    found += [(f"the worktree {d}", read(d)) for d in checkouts(cfg)[1:]]
    best, where = here, ""
    for name, text in found:
        other = version_key(text)
        if other and other[0] > best[0]:
            best, where = other, name
    if not where:
        return ""
    return (f"the framework here is {here[1]}, and {where} has {best[1]}: its fixes and checks do not apply to this work "
            "until that upgrade is merged into this branch")


def names_everywhere(rel, cfg):
    """{name: [where]} for the entries of folder `rel` in every worktree ("here" for this one) and branch."""
    root, out = cfg["_repo_root"], {}
    for d in checkouts(cfg):
        folder = os.path.join(d, rel)
        for n in os.listdir(folder) if os.path.isdir(folder) else []:
            out.setdefault(n, []).append("here" if d == root else d)
    for tree, ref in on_branches(rel, cfg).items():
        for n in git(root, "ls-tree", "--name-only", "--full-tree", tree).splitlines():
            out.setdefault(n, []).append(ref)
    return out


def next_number(rel, digits, cfg):
    pattern = re.compile(rf"^(\d{{{digits}}})-")
    nums = [int(m.group(1)) for m in map(pattern.match, names_everywhere(rel, cfg)) if m]
    return f"{max(nums, default=0) + 1:0{digits}d}"


def next_service_port(cfg, first=3001):
    """Lowest port from `first` that no config, here or in another worktree or branch, gives to a service."""
    root = cfg["_repo_root"]
    texts = [git(root, "cat-file", "blob", blob) for blob in on_branches("aidlc/config.toml", cfg)]
    for d in checkouts(cfg):
        path = os.path.join(d, CONFIG_REL)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                texts.append(f.read())
    used = {int(p) for t in texts for p in re.findall(r"(?m)^\s*port\s*=\s*(\d+)", t)}
    return next(p for p in range(first, 65536) if p not in used)


def test_stack(nnn, cfg):
    """Ports and compose project a feature's own test stack uses: the number makes them unique."""
    base = 20000 + int(nnn) * 100
    return f"compose project {cfg['project']['name'].lower() or 'project'}-{nnn}, host ports {base}-{base + 99}"


def validate(cfg):
    problems = []
    root = cfg["_repo_root"]
    if not cfg["_sources"]:
        problems.append(f"no {CONFIG_REL} found: run `aidlc_config.py init`")
    sr = specs_root(cfg)
    if not os.path.isdir(sr):
        problems.append(f"specs.root '{cfg['specs']['root']}' does not exist")
    elif not os.path.isdir(os.path.join(sr, cfg["specs"]["adr_dir"])):
        problems.append(f"specs.adr_dir '{cfg['specs']['adr_dir']}' does not exist under specs.root")
    kr = cfg.get("knowledge", {}).get("root")
    declared = any("[knowledge]" in open(s, encoding="utf-8").read() for s in cfg["_sources"])
    if kr and declared and not os.path.isdir(os.path.join(root, kr)):
        problems.append(f"knowledge.root '{kr}' does not exist (create the hub with the aidlc-knowledge-hub skill)")
    for key in ("skills_dir", "agents_dir"):
        if not os.path.isdir(os.path.join(root, cfg["framework"][key])):
            problems.append(f"framework.{key} '{cfg['framework'][key]}' does not exist")
    for m in cfg["framework"]["mirror_dirs"]:
        if not os.path.isdir(os.path.join(root, m)):
            problems.append(f"framework.mirror_dirs entry '{m}' does not exist")
    seen = set()
    for kind in ("repositories", "services", "environments"):
        names = [x.get("name") for x in cfg[kind]]
        if None in names:
            problems.append(f"every [[{kind}]] entry needs a name")
        if len(set(names)) != len(names):
            problems.append(f"duplicate names in [[{kind}]]")
    ports = {}
    for s in cfg["services"]:
        p = s.get("port")
        if p is None:
            continue
        if not isinstance(p, int) or not 1 <= p <= 65535:
            problems.append(f"service '{s.get('name')}': port must be 1-65535")
        elif p in ports:
            problems.append(f"port {p} used by both '{ports[p]}' and '{s.get('name')}'")
        else:
            ports[p] = s.get("name")
    for r in cfg["repositories"]:
        if r.get("path") and not os.path.isdir(os.path.join(root, r["path"])) and not os.path.isdir(r["path"]):
            problems.append(f"repository '{r.get('name')}': path '{r['path']}' not found (clone it or fix the path)")
    source = (cfg.get("review") or {}).get("source")
    if source not in (None, "", "pull_request", "record"):
        problems.append(f"review.source '{source}' must be pull_request or record")
    lane = (cfg.get("develop") or {}).get("lane")
    if lane not in (None, "warn", "fail"):
        problems.append(f"develop.lane '{lane}' must be warn or fail")
    mode = cfg["project"].get("mode")
    if mode not in (None, "", "solo", "team"):
        problems.append(f'project.mode \'{mode}\' must be "solo" or "team"; until it is, team mode counts as on')
    gates = cfg.get("gates")
    if not isinstance(gates, dict) or not isinstance(gates.get("strict", False), bool):
        problems.append("gates.strict must be true or false (without quotes); until it is, strict mode counts as on"
                        if isinstance(gates, dict) else "[gates] must be a table with `strict = true` or `strict = false`")
    return problems


TEMPLATE = '''# AI-DLC project configuration. Every AI-DLC script reads its defaults from this file.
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

# Exit criteria for release_gate.py (the test plan may set stricter numbers).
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
'''

FEATURE_README_ROW = "| [{nnn}]({folder}/) | {title} | {lane} | {phase} | none | not created yet |\n"


def cmd_init(a):
    root = find_repo_root() if os.path.isdir("aidlc") else os.getcwd()
    cfg_path = os.path.join(root, CONFIG_REL)
    if os.path.exists(cfg_path):
        sys.exit(f"{CONFIG_REL} already exists; edit it instead")
    name = a.name or os.path.basename(root)
    os.makedirs(os.path.dirname(cfg_path), exist_ok=True)
    open(cfg_path, "w").write(TEMPLATE.format(name=name, specs_root=a.specs_root))
    sr = os.path.join(root, a.specs_root)
    os.makedirs(os.path.join(sr, "system", "adr"), exist_ok=True)
    readme = os.path.join(sr, "README.md")
    if not os.path.exists(readme):
        open(readme, "w").write(f"# Specs\n\nOne numbered folder per feature, plus `system/` for ADRs, the product glossary and "
                                "architecture pointers. Rules: see the framework (`aidlc-workflow-status/references/framework.md`).\n\n"
                                "## Features\n\n| # | Feature | Lane | Where it is | Last gate | Branch |\n|---|---|---|---|---|---|\n")
    for f, body in (("glossary.md", "# Product glossary\n\n| Term | Meaning | Feature |\n|---|---|---|\n"),
                    ("architecture.md", "# System architecture\n\nWhere the living architecture is, and what each feature changed.\n")):
        p = os.path.join(sr, "system", f)
        if not os.path.exists(p):
            open(p, "w").write(body)
    gi = os.path.join(root, ".gitignore")
    if "aidlc/config.local.toml" not in (open(gi).read() if os.path.exists(gi) else ""):
        open(gi, "a").write("\n# personal AI-DLC overrides\naidlc/config.local.toml\n")
    print(f"created {CONFIG_REL} and {a.specs_root}/ (system/, README.md). Next: edit the config, then run aidlc-workflow-status.")


def cmd_new_feature(a):
    cfg = load()
    sr = specs_root(cfg)
    if not os.path.isdir(sr):
        sys.exit(f"specs root {sr} does not exist; run `aidlc_config.py init`")
    slug = re.sub(r"[^a-z0-9]+", "-", a.slug.lower()).strip("-")
    if not slug:
        sys.exit("slug must contain letters or digits")
    nnn = next_number(cfg["specs"]["root"], 3, cfg)
    folder = cfg["specs"]["feature_pattern"].format(nnn=nnn, slug=slug)
    path = os.path.join(sr, folder)
    fast = a.lane == "fast"
    subs = ("construction",) if fast else ("inception", "design", "construction", "qa", "operations")
    for sub in subs:
        os.makedirs(os.path.join(path, sub))
    if fast:
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "..", "..", "aidlc-fast-lane", "references", "change-template.md"), encoding="utf-8") as f:
            page = f.read()
        with open(os.path.join(path, "change.md"), "w", encoding="utf-8") as f:
            f.write(page.replace("<what the user can do when this is merged>", a.title or "<what the user can do when this is merged>"))
    open(os.path.join(path, cfg["specs"]["gate_log"]), "w").write(
        f"# Gate log ({folder})\n\n| Gate | Date | Decision | Approver | Scope | Evidence | Notes |\n|---|---|---|---|---|---|---|\n")
    readme = os.path.join(sr, "README.md")
    if os.path.exists(readme):
        t = open(readme).read()
        row = FEATURE_README_ROW.format(nnn=nnn, folder=folder, title=a.title or slug,
                                        lane="small change" if fast else "feature", phase="change.md" if fast else "Phase 1 Analyze")
        m = re.search(r"(?m)^\|---.*\n(?:\|.*\n)*", t[t.find("## Features"):]) if "## Features" in t else None
        if m:
            i = t.find("## Features") + m.end()
            t = t[:i] + row + t[i:]
            open(readme, "w").write(t)
    print(f"created {os.path.relpath(path, cfg['_repo_root'])}/ ({', '.join(subs)}, {cfg['specs']['gate_log']}{', change.md' if fast else ''})")
    print(f"its test stack: {test_stack(nnn, cfg)}")


def set_strict(cfg, on):
    """Write `strict` into [gates] of the project's aidlc/config.toml, changing no other line. Returns the file's path."""
    path = os.path.join(cfg.get("_repo_root", "."), "aidlc", "config.toml")
    if not os.path.isfile(path):
        sys.exit(f"{path} not found: run `aidlc_config.py init` first")
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    line = f"strict = {'true' if on else 'false'}"
    table = next((i for i, ln in enumerate(lines) if re.match(r"\s*\[gates\]\s*(#.*)?$", ln)), None)
    if table is None:
        lines += ["[gates]", line, ""]
    else:
        end = next((i for i in range(table + 1, len(lines)) if lines[i].lstrip().startswith("[")), len(lines))
        at = next((i for i in range(table + 1, end) if re.match(r"\s*strict\s*=", lines[i])), None)
        if at is None:
            lines.insert(table + 1, line)
        else:
            lines[at] = re.sub(r"^(\s*strict\s*=\s*)(\"[^\"]*\"|'[^']*'|[^\s#]+)", lambda m: m.group(1) + ("true" if on else "false"), lines[at])
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return os.path.relpath(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("show")
    g = sp.add_parser("get"); g.add_argument("key")
    sp.add_parser("validate")
    sp.add_parser("next")
    st = sp.add_parser("strict"); st.add_argument("switch", nargs="?", choices=["on", "off"])
    i = sp.add_parser("init"); i.add_argument("--name"); i.add_argument("--specs-root", default="aidlc/specs")
    n = sp.add_parser("new-feature"); n.add_argument("slug"); n.add_argument("--title"); n.add_argument("--lane", choices=["feature", "fast"], default="feature")
    a = ap.parse_args()
    if a.cmd == "init":
        return cmd_init(a)
    if a.cmd == "new-feature":
        return cmd_new_feature(a)
    cfg = load()
    if a.cmd == "next":
        nnn = next_number(cfg["specs"]["root"], 3, cfg)
        print(f"feature       {nnn}  ({test_stack(nnn, cfg)})")
        print(f"ADR           {next_number(os.path.join(cfg['specs']['root'], cfg['specs']['adr_dir']), 4, cfg)}")
        print(f"service port  {next_service_port(cfg)}")
    elif a.cmd == "strict" and a.switch:
        path = set_strict(cfg, a.switch == "on")
        where = strict(load(cfg.get("_repo_root", ".")))
        print(f"[gates] strict = {'true' if a.switch == 'on' else 'false'} written to {path}")
        if a.switch == "off" and where:
            print(f"strict mode is still on (set in {where}): the strictest setting counts, and team mode is strict")
            sys.exit(1)
        print(f"on (set in {where})" if where else "off")
        print("Commit it, and bring it to the default branch: every branch is judged by the strictest of its own file and that one.")
    elif a.cmd == "strict":
        where = strict(cfg)
        print(f"on (set in {where})" if where else "off")
    elif a.cmd == "show":
        print(json.dumps(cfg, indent=2))
    elif a.cmd == "get":
        v = cfg
        for part in a.key.split("."):
            if not isinstance(v, dict) or part not in v:
                sys.exit(f"{a.key}: not set")
            v = v[part]
        print(v if isinstance(v, (str, int, float, bool)) else json.dumps(v, indent=2))
    elif a.cmd == "validate":
        problems = validate(cfg)
        print("\n".join(f"- {p}" for p in problems) if problems else "config OK")
        sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
