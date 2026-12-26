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

Lookup order (later wins): built-in defaults, `aidlc/config.toml`, `aidlc/config.local.toml`
(personal, git-ignored), environment variables:
  AIDLC_CONFIG        path to another config file (replaces aidlc/config.toml)
  AIDLC_SPECS_ROOT    overrides specs.root
Config is TOML (Python 3.11+ standard library, no packages). Paths are relative to the repo root,
the folder that holds `aidlc/` (found by walking up from the current directory).
"""
import argparse, copy, json, os, re, subprocess, sys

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
    return problems


TEMPLATE = '''# AI-DLC project configuration. Every AI-DLC script reads its defaults from this file.
# Personal overrides go in aidlc/config.local.toml (git-ignored). Env: AIDLC_CONFIG, AIDLC_SPECS_ROOT.

[project]
name = "{name}"
description = ""
default_branch = "main"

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


def taken_numbers(cfg):
    """Feature numbers used here, on any local or fetched branch, or in another worktree, committed or not: work goes on
    in several checkouts at once, and a number is never used twice."""
    root = cfg["_repo_root"]
    rel = os.path.relpath(os.path.realpath(specs_root(cfg)), os.path.realpath(root)).replace(os.sep, "/")

    def git(*args):
        try:
            return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, timeout=20).stdout
        except (OSError, subprocess.SubprocessError):
            return ""
    names = list(feature_dirs(cfg))
    for ref in git("for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes").split():
        names += [os.path.basename(p) for p in git("ls-tree", "--name-only", ref, rel + "/").splitlines()]
    for tree in re.findall(r"(?m)^worktree (.+)$", git("worktree", "list", "--porcelain")):
        folder = os.path.join(tree, rel)
        names += os.listdir(folder) if os.path.isdir(folder) else []
    return {int(n[:3]) for n in names if re.match(r"\d{3}-", n)}


def cmd_new_feature(a):
    cfg = load()
    sr = specs_root(cfg)
    if not os.path.isdir(sr):
        sys.exit(f"specs root {sr} does not exist; run `aidlc_config.py init`")
    slug = re.sub(r"[^a-z0-9]+", "-", a.slug.lower()).strip("-")
    if not slug:
        sys.exit("slug must contain letters or digits")
    nnn = f"{max(taken_numbers(cfg), default=0) + 1:03d}"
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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("show")
    g = sp.add_parser("get"); g.add_argument("key")
    sp.add_parser("validate")
    i = sp.add_parser("init"); i.add_argument("--name"); i.add_argument("--specs-root", default="aidlc/specs")
    n = sp.add_parser("new-feature"); n.add_argument("slug"); n.add_argument("--title"); n.add_argument("--lane", choices=["feature", "fast"], default="feature")
    a = ap.parse_args()
    if a.cmd == "init":
        return cmd_init(a)
    if a.cmd == "new-feature":
        return cmd_new_feature(a)
    cfg = load()
    if a.cmd == "show":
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
