#!/usr/bin/env python3
"""Install the AI-DLC framework into a project, keep it up to date, and take it out again.

  python3 install.py install  <project> [--profile NAME] [--name N] [--ci] [--no-scaffold] [--no-guard] [--commit-hook] [--force] [--runtime R] [--local]
  python3 install.py upgrade  <project> [--dry-run] [--profile P] [--restore] [--commit-hook] [--runtime R] [--local]
  python3 install.py status   <project>
  python3 install.py uninstall <project> [--keep-modified]
  python3 install.py list

There are two versions of the framework's scripts with the same behaviour: Python and Node.js. install.py installs the Python ones and
install.mjs the Node.js ones; --runtime python|node picks the other. `upgrade` keeps what a project has, and switches it with --runtime.

`install` and `upgrade` install the latest release, which is the highest vX.Y.Z tag on GitHub, from a clone too, and `status`
compares the installed version with it. They change nothing when it cannot be found, or when the project has a newer version.

It runs from a clone, or on its own: without the package beside it, it downloads the package from GitHub to a temporary
folder, runs that version's installer with the same arguments, and deletes the folder. Then these apply:
  --ref REF         the branch, tag or commit to use (default: the latest release). In a clone it downloads that version
                    instead of using yours.
  --local           `install` or `upgrade` from the clone beside this script, as it is, released or not.
                    `status --ref REF` compares with that version instead of the latest release, which needs no download otherwise.
  AIDLC_REPO        owner/name of a fork (default: tamnk74/aidlc-framework)
  AIDLC_ARCHIVE     a .tar.gz of the package to use instead of GitHub (no network needed); `status` compares with it, and
                    `install` and `upgrade` install it
  AIDLC_RELEASES    a file holding the tags as GitHub's API lists them, instead of asking GitHub
A private repository needs the `gh` command line signed in, or GH_TOKEN / GITHUB_TOKEN with read access to its contents.

What is installed:
  framework files   .claude/skills/{aidlc,design-hub}-*, .claude/agents/aidlc-*, .claude/commands/aidlc-*,
                    .claude/hooks/aidlc_{guard,commit_msg}, docs/aidlc/{COMMANDS,README}.md. Recorded, with a checksum each, in aidlc/.framework-manifest.json.
  project files     written once, from this project's own facts, and never touched again: aidlc/config.toml,
                    aidlc/specs/, docs/aidlc/{risk-tiers,policy,...}.md, the knowledge hub, the
                    learned-rules library, and a managed block in .claude/CLAUDE.md.
  one hook entry    in .claude/settings.json, which loads the guard (your other settings are kept).
  one git hook      only with --commit-hook: .git/hooks/commit-msg, which says so when a commit has product code in no lane.

`upgrade` replaces a framework file only when you have not edited it. An edited file is kept; the new upstream
version is written next to it as <file>.new for you to merge, once per change. A file you deleted stays
deleted (--restore brings it back). Nothing is deleted without a record that it was ours.
Needs Python 3.11+ and git on the PATH. Standard library only.
"""
import argparse, datetime, hashlib, io, json, os, re, shutil, subprocess, sys, tarfile, tempfile, urllib.error, urllib.request

RUNTIME = "python"                           # what this installer runs on, and installs by default: "node" in install.mjs
START = {"python": "python3", "node": "node"}      # how a project starts its scripts
NEEDS = {"python": (3, 11), "node": (22, 13)}
HERE = globals().get("__file__")             # not set when the script is piped into its interpreter
PKG = os.path.dirname(os.path.abspath(HERE)) if HERE and os.path.isfile(HERE) else ""
REPO = os.environ.get("AIDLC_REPO") or "tamnk74/aidlc-framework"
PARTS = ("framework/", "node/", "templates/", "profiles/", "VERSION", "install.")     # what the installer needs of the repository
MANIFEST = "aidlc/.framework-manifest.json"
BLOCK_RE = re.compile(r"<!-- aidlc-framework:begin.*?<!-- aidlc-framework:end -->", re.S)
PROFILE_CONFIG = "config.append.toml"   # in a profile folder: appended to the config the installer scaffolds, not installed
ALSO_OURS = {"install", "contract_check", "kb_<profile>", "kb_<name>"}     # script names the texts use, besides the files we ship
# Words of the framework's texts that differ in the Node.js version, besides the commands and script names.
NODE_WORDS = (("Python 3.11+", "Node.js 22.13+"), ("plain Python", "plain Node.js"), ("standard-library Python", "Node.js without packages"),
              ("actions/setup-python@v5", "actions/setup-node@v4"), ("python-version: '3.12'", "node-version: '24'"))


def profiles():
    """'generic' (the core alone) plus every folder under profiles/ that holds files."""
    root = os.path.join(PKG, "profiles") if PKG else ""      # `status` on its own has no package
    found = sorted(d for d in os.listdir(root) if any(fs for _, _, fs in os.walk(os.path.join(root, d)))) if os.path.isdir(root) else []
    return ["generic"] + found


# ---- running without a clone: fetch the package, then hand over to its own installer -------------------------------
def is_package(folder):
    return bool(folder) and os.path.isfile(os.path.join(folder, "VERSION")) and os.path.isdir(os.path.join(folder, "framework", ".claude"))


def get(url, token="", timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": "aidlc-framework-installer"})
    if token:
        req.add_unredirected_header("Authorization", f"Bearer {token}")     # GitHub redirects the download: the token stays behind
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def from_github(url, api_path, timeout=60):
    """(what GitHub answered, []), asked without signing in, then with a token, then through gh. (None, what was tried) when none worked."""
    tried, token = [], os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    ways = [("without signing in", url, "")]
    if token:
        ways.append(("with GH_TOKEN / GITHUB_TOKEN", f"https://api.github.com/{api_path}", token))
    for name, where, tok in ways:
        try:
            return get(where, tok, timeout), []
        except (urllib.error.URLError, OSError) as e:
            tried.append(f"{name}: {e}")
    if shutil.which("gh"):
        p = subprocess.run(["gh", "api", api_path], capture_output=True, stdin=subprocess.DEVNULL)
        if p.returncode == 0:
            return p.stdout, []
        tried.append("with gh: " + (p.stderr.decode(errors="replace").strip().splitlines() or ["failed"])[0])
    else:
        tried.append("with gh: not installed")
    return None, tried


def download(ref):
    """The package as .tar.gz bytes: a local archive, else GitHub."""
    local = os.environ.get("AIDLC_ARCHIVE")
    if local:
        with open(local, "rb") as f:
            return f.read()
    data, tried = from_github(f"https://codeload.github.com/{REPO}/tar.gz/{ref}", f"repos/{REPO}/tarball/{ref}")
    if data is None:
        sys.exit(f"could not download {REPO} at '{ref}':\n  " + "\n  ".join(tried) +
                 "\nFor a private repository run `gh auth login`, or set GH_TOKEN to a token that can read it. Check that the branch or tag exists.")
    return data


def version_key(number):
    """A version in the order of releases: 0.2.0 < 0.3.0-dev < 0.3.0 < 0.10.0. None when it is not one."""
    m = re.match(r"(\d+)\.(\d+)\.(\d+)(-.+)?$", number)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), 0 if m.group(4) else 1) if m else None


def latest_release():
    """("v0.2.0", []), the highest vX.Y.Z tag of the repository, or ("", why it is not known)."""
    local = os.environ.get("AIDLC_RELEASES")
    if local:
        with open(local, "rb") as f:
            data = f.read()
    else:
        path = f"repos/{REPO}/git/matching-refs/tags/v"
        data, tried = from_github(f"https://api.github.com/{path}", path, 10)
        if data is None:
            return "", tried
    try:
        names = [row["ref"].split("/")[-1] for row in json.loads(data.decode())]
    except (ValueError, KeyError, TypeError):
        return "", ["the answer is not a list of tags"]
    latest = ""
    for name in names:
        if re.match(r"v\d+\.\d+\.\d+$", name) and (not latest or version_key(name[1:]) > version_key(latest[1:])):
            latest = name
    return latest, [] if latest else [f"{REPO} has no vX.Y.Z tag"]


def unpack(data, folder):
    """Write the files the installer needs. Only plain files, and only inside the folder."""
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
            for m in tar.getmembers():
                rel = m.name.split("/", 1)[1] if "/" in m.name else ""      # GitHub puts everything in one top folder
                if not m.isfile() or not rel.startswith(PARTS) or ".." in rel.split("/"):
                    continue
                dst = os.path.join(folder, *rel.split("/"))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "wb") as f:
                    f.write(tar.extractfile(m).read())
    except (tarfile.TarError, OSError, EOFError) as e:
        sys.exit(f"the download is not a usable archive ({e})")


def fetch_and_run(argv, ref):
    asked, ref = ref or "", ref or "main"
    print(f"Fetching {os.environ.get('AIDLC_ARCHIVE') or f'{REPO} at {ref} from GitHub'} ...", flush=True)
    tmp = tempfile.mkdtemp(prefix="aidlc-framework-")
    try:
        unpack(download(ref), tmp)
        if not is_package(tmp) or not os.path.isfile(os.path.join(tmp, "install.py")):
            sys.exit(f"{REPO} at '{ref}' does not hold the framework (no VERSION, framework/.claude and install.py)")
        if argv and argv[0] in ("install", "upgrade"):     # here, so that it holds for a release whose own installer does not check
            no_profile(tmp, argv[0], profile_of(argv))
        return subprocess.call([sys.executable, os.path.join(tmp, "install.py"), *argv], env={**os.environ, "AIDLC_FROM": f"{REPO}@{ref}", "AIDLC_REF": asked, "PYTHONDONTWRITEBYTECODE": "1"})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def project_of(argv):
    """The folder named to `install` or `upgrade`, read before the arguments are parsed: the release's own installer parses them."""
    i = 1
    while i < len(argv):
        if argv[i] in ("--profile", "--runtime", "--name"):
            i += 2
            continue
        if not argv[i].startswith("-"):
            return argv[i]
        i += 1
    return ""


def profile_of(argv):
    """The profile that would be used: the one named, else for `upgrade` the one the project has."""
    for i, a in enumerate(argv):
        if a.startswith("--profile="):
            return a.split("=", 1)[1]
        if a == "--profile" and i + 1 < len(argv):
            return argv[i + 1]
    target = project_of(argv) if argv[0] == "upgrade" else ""
    m = load_manifest(os.path.abspath(target)) if target else None
    return m.get("profile", "generic") if m else "generic"


def no_profile(package, command, profile):
    """A package without the profile cannot install it, and upgrading from one would remove the profile's files."""
    if profile != "generic" and not os.path.isdir(os.path.join(package, "profiles", profile)):
        sys.exit(f"this package has no profile '{profile}': nothing was changed. "
                 f"Run `{command} --local` in the clone that holds profiles/{profile}.")


def run_latest(argv):
    """Run the latest release's own installer. Nothing changes when there is none, or when the project is past it."""
    latest, why = latest_release()
    if not latest:
        sys.exit("could not find the latest release, so nothing was changed:\n  " + "\n  ".join(why) +
                 "\nName a version with --ref, or add --local in a clone to install its own files.")
    target = project_of(argv)
    # a plain `install` on an installed project is left to the installer, which says to use `upgrade`
    replaces = argv[0] == "upgrade" or "--force" in argv
    m = load_manifest(os.path.abspath(target)) if target and replaces else None
    have = version_key(m["version"]) if m else None
    if have and have > version_key(latest[1:]):
        sys.exit(f"{target} has {m['version']}, which is newer than the latest release {latest}: nothing was changed.\n"
                 f"`--ref {latest}` goes back to the release. To move forward, name a --ref, or add --local in a clone.")
    return fetch_and_run(argv, latest)


def take_ref(argv):
    """(argv without --ref, its value)"""
    out, ref, i = [], None, 0
    while i < len(argv):
        if argv[i] == "--ref":
            if i + 1 >= len(argv) or argv[i + 1].startswith("-"):
                sys.exit("--ref needs a branch, tag or commit")
            ref, i = argv[i + 1], i + 2
            continue
        if argv[i].startswith("--ref="):
            ref = argv[i][len("--ref="):]
        else:
            out.append(argv[i])
        i += 1
    if ref is not None and not re.fullmatch(r"[A-Za-z0-9][\w./-]*", ref):
        sys.exit(f"'{ref}' is not a branch, tag or commit name")
    return out, ref


# ---- helpers ---------------------------------------------------------------------------------------------------
def version():
    return open(os.path.join(PKG, "VERSION"), encoding="utf-8").read().strip()


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def read(path, default=""):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return default


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def walk(root, skip=()):
    return {os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/"): os.path.join(d, f)
            for d, _, fs in os.walk(root) for f in fs
            if f != ".DS_Store" and not f.endswith(".pyc") and f not in skip} if os.path.isdir(root) else {}


def payload(profile, runtime):
    """{relative path: source file}: the core framework, then the profile's files on top. The tests are Python, so only that version has them."""
    files = walk(os.path.join(PKG, "framework"))
    if profile != "generic":
        files.update(walk(os.path.join(PKG, "profiles", profile), skip=(PROFILE_CONFIG,)))
    if runtime == "python":
        return {rel: src for rel, src in files.items() if not rel.endswith(".mjs")}
    return {**{rel: src for rel, src in files.items() if not rel.endswith(".py") and "/tests/" not in rel}, **walk(os.path.join(PKG, "node"))}


def node_scripts():
    """The names of our scripts, without `.py` or `.mjs`."""
    return {os.path.basename(rel)[:-4] for rel in walk(os.path.join(PKG, "node"))} | ALSO_OURS


def for_node(text, names):
    """A text of the framework as the Node.js version says it: `python3 x/a.py` is `node x/a.mjs`. The framework's own tests are
    Python and stay in its repository, so lines that only tell how to run them go."""
    text = re.sub(r"(?m)^(?:\| `[^`|]*\btest_\w+\.py\b.*\||Tests: `python3 [^`]*`\.)\n", "", text)
    text = re.sub(r"(?ms)^## Terminal: the framework's own tests\n.*?(?=^## |\Z)", "", text)
    one = "|".join(sorted(names, key=lambda n: (-len(n), n)))
    text = re.sub(rf"\bpython3?( +(?:-u +)?[\"']?(?:(?:<[^>\n]*>|[^\s\"'`|;])*[^\w\s\"'`|;-])?(?:{one}))\.py\b", r"node\1.mjs", text)
    text = re.sub(rf"(?<![\w-])({one})\.py\b", r"\1.mjs", text)
    text = re.sub(r"\bpython3 (?=\$[A-Z])", "node ", text)
    for a, b in NODE_WORDS:
        text = text.replace(a, b)
    return text


def written_for(files, runtime, work):
    """The same files as they are written into a project: for Node.js, the texts are changed first, in the folder `work`."""
    if runtime == "python":
        return files
    out, names = {}, node_scripts()
    for rel, src in files.items():
        out[rel] = src
        if rel.endswith(".mjs"):
            continue
        try:
            with open(src, encoding="utf-8", newline="") as f:
                old = f.read()
        except ValueError:                       # not a text
            continue
        new = for_node(old, names)
        if new != old:
            out[rel] = os.path.join(work, *rel.split("/"))
            os.makedirs(os.path.dirname(out[rel]), exist_ok=True)
            shutil.copy2(src, out[rel])
            with open(out[rel], "w", encoding="utf-8", newline="") as f:
                f.write(new)
    return out


def profile_config(profile):
    p = os.path.join(PKG, "profiles", profile, PROFILE_CONFIG)
    return "\n" + open(p, encoding="utf-8").read() if profile != "generic" and os.path.isfile(p) else ""


def git(target, *args):
    p = subprocess.run(["git", "-C", target, *args], capture_output=True, text=True)
    return p.stdout.strip() if p.returncode == 0 else ""


def render(text, values):
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", v)
    return text


def template(name, runtime):
    text = read(os.path.join(PKG, "templates", name))
    return for_node(text, node_scripts()) if runtime == "node" else text


def load_manifest(target):
    try:
        return json.loads(read(os.path.join(target, MANIFEST)))
    except ValueError:
        return None


def save_manifest(target, m):
    write(os.path.join(target, MANIFEST), json.dumps(m, indent=2, sort_keys=True) + "\n")


# ---- detecting the project -------------------------------------------------------------------------------------
def detect(target, ci=False):
    """name, description, stack, commands (key -> command), tier rows (glob, tier, why)."""
    name, desc, stack, cmds = os.path.basename(os.path.abspath(target)), "", "unknown stack", {}
    has = lambda p: os.path.exists(os.path.join(target, p))
    tiers = [("*.md", 1, "docs and copy"), ("docs/*", 1, "docs"), (".claude/*", 1, "agent guidance, no runtime behaviour"),
             ("aidlc/*", 1, "workflow records and method")]
    if has("package.json"):
        try:
            pkg = json.loads(read(os.path.join(target, "package.json")))
        except ValueError:
            pkg = {}
        name, desc = pkg.get("name") or name, pkg.get("description", "")
        scripts = pkg.get("scripts", {})
        # A project with no packages has no lockfile: then a script that starts bun says what runs it
        pm = ("pnpm" if has("pnpm-lock.yaml") else "yarn" if has("yarn.lock") else "bun" if has("bun.lockb") or has("bun.lock")
              else "npm" if has("package-lock.json") or not any(str(v).startswith("bun ") for v in scripts.values()) else "bun")
        run = lambda s: f"{pm} {s}" if pm in ("yarn", "pnpm") else f"{pm} run {s}"
        stack = f"Node.js, {pm}"
        for key, cand in (("build", "build"), ("test", "test"), ("coverage", "test:coverage"), ("lint", "lint"),
                          ("typecheck", "typecheck"), ("test_int", "test:int"), ("e2e", "e2e"), ("start", "start")):
            if cand in scripts:
                cmds[key] = f"{pm} test" if (key == "test" and pm != "bun") else run(cand)
        tiers += [("*.test.*", 1, "tests only"), ("*.spec.*", 1, "tests only"), ("e2e/*", 1, "end-to-end scenarios")]
    elif has("pyproject.toml") or has("setup.py") or has("requirements.txt"):
        stack = "Python"
        py = read(os.path.join(target, "pyproject.toml"))
        m = re.search(r'(?m)^name\s*=\s*"([^"]+)"', py)
        name = m.group(1) if m else name
        m = re.search(r'(?m)^description\s*=\s*"([^"]*)"', py)
        desc = m.group(1) if m else ""
        cmds["test"] = "python3 -m pytest"
        cmds["coverage"] = "python3 -m pytest --cov"
        if "ruff" in py or has("ruff.toml"):
            cmds["lint"] = "ruff check ."
        if "mypy" in py or has("mypy.ini"):
            cmds["typecheck"] = "mypy ."
        tiers += [("test_*.py", 1, "tests only"), ("*_test.py", 1, "tests only"), ("tests/*", 1, "tests only")]
    elif has("go.mod"):
        stack = "Go"
        m = re.search(r"(?m)^module\s+(\S+)", read(os.path.join(target, "go.mod")))
        name = os.path.basename(m.group(1)) if m else name
        cmds.update(build="go build ./...", test="go test ./...", lint="go vet ./...", coverage="go test -cover ./...")
        tiers += [("*_test.go", 1, "tests only")]
    elif has("Cargo.toml"):
        stack = "Rust"
        m = re.search(r'(?m)^name\s*=\s*"([^"]+)"', read(os.path.join(target, "Cargo.toml")))
        name = m.group(1) if m else name
        cmds.update(build="cargo build", test="cargo test", lint="cargo clippy")
        tiers += [("tests/*", 1, "tests only")]
    elif has("pom.xml") or has("build.gradle") or has("build.gradle.kts"):
        stack = "JVM"
        cmds.update(test="mvn test" if has("pom.xml") else "./gradlew test", build="mvn package" if has("pom.xml") else "./gradlew build")
        tiers += [("src/test/*", 1, "tests only")]
    if ci or has(".github/workflows"):
        tiers.append((".github/workflows/*", 3, "the pipeline runs with the project's credentials"))
    for f in ("Dockerfile", "compose.yaml", "docker-compose.yml", "docker-compose.yaml"):
        if has(f):
            tiers.append((f, 3, "how it is built and run"))
    for d in ("migrations", "db/migrate", "alembic", "prisma", "infra", "terraform", "deploy", "k8s", "helm"):
        if has(d):
            tiers.append((f"{d}/*", 3, "data and infrastructure changes are hard to undo"))
    tiers += [("*secret*", 3, "secret values must never be shown or committed"), ("*/auth*", 3, "credentials and token handling")]
    if cmds.get("test"):                         # the check every change must pass: Develop runs it, G4 needs it
        cmds["baseline"] = " && ".join(cmds[k] for k in ("lint", "typecheck", "test", "build") if k in cmds)
    return name, desc, stack, cmds, tiers


WORK_PREFIX = re.compile(r"(feature|feat|bugfix|fix|hotfix|chore|docs|refactor|test|perf|style|build|ci|spike)/")


def default_branch(target, notes=None):
    cur = git(target, "symbolic-ref", "--short", "HEAD")
    for b in ("main", "master"):
        if git(target, "rev-parse", "--verify", "--quiet", b):
            return b
    head = git(target, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if head:
        return head.split("/", 1)[-1]
    if WORK_PREFIX.match(cur):
        if notes is not None:
            notes.append(f"the checkout is on {cur}, a work branch, and there is no main or master: [project] default_branch is "
                         "set to main; change it in aidlc/config.toml if the project uses another")
        return "main"
    return cur or git(target, "config", "init.defaultBranch") or "main"


# ---- scaffolding (project files, written once) -----------------------------------------------------------------
def scaffold(target, a, notes):
    name, desc, stack, cmds, tiers = detect(target, ci=a.ci)
    name = a.name or name
    person = git(target, "config", "user.name") or "Owner"
    today = datetime.date.today().isoformat()
    on_github = "github.com" in git(target, "remote", "get-url", "origin")
    if a.mode == "team" and not on_github:
        notes.append("team mode reads G3 from a GitHub pull request, and this project has no GitHub remote: add one, or set mode = \"solo\"")
    cmd_lines = [f'{k} = "{v}"' for k, v in cmds.items()] or ["# build = \"...\"", "# test = \"...\""]
    for k in ("baseline", "build", "test", "lint", "typecheck", "coverage", "test_int", "e2e"):
        if k not in cmds:
            cmd_lines.append(f'# {k} = ""')
    values = {"name": name, "description": desc or f"{name} (describe it in one line)", "default_branch": default_branch(target, notes),
              "mode": a.mode or "solo",
              "review": "pull_request" if a.mode == "team" or not a.mode and on_github else "record",
              "stack": stack, "commands": "\n".join(cmd_lines), "person": person, "date": today,
              "rows": "\n".join(f"| `{g}` | {t} | {w} |" for g, t, w in tiers)}
    files = {
        "aidlc/config.toml": template("config.toml", a.runtime) + profile_config(a.profile),
        "docs/aidlc/risk-tiers.md": template("risk-tiers.md", a.runtime),
        "docs/aidlc/policy.md": template("policy.md", a.runtime),
        "docs/aidlc/improvement-backlog.md": template("improvement-backlog.md", a.runtime),
        "docs/aidlc/instruction-reviews.md": template("instruction-reviews.md", a.runtime),
        "docs/aidlc/architecture-review-log.md": template("architecture-review-log.md", a.runtime),
        ".claude/skills/aidlc-code-review/references/learned-rules.md": template("learned-rules.md", a.runtime),
        "aidlc/specs/README.md": "# Specs\n\nOne numbered folder per feature, plus `system/` for ADRs, the product glossary and architecture "
                                 "pointers. Rules: `.claude/skills/aidlc-workflow-status/references/framework.md`.\n\n## Features\n\n"
                                 "| # | Feature | Lane | Where it is | Last gate | Branch |\n|---|---|---|---|---|---|\n",
        "aidlc/specs/system/glossary.md": "# Product glossary\n\n| Term | Meaning | Feature |\n|---|---|---|\n",
        "aidlc/specs/system/architecture.md": "# System architecture\n\nWhere the living architecture is, and what each feature changed.\n",
        "aidlc/specs/system/adr/.gitkeep": "",
        "aidlc/knowledge/README.md": template("knowledge/README.md", a.runtime),
    }
    for role in sorted(os.listdir(os.path.join(PKG, "templates", "knowledge", "roles"))):
        files[f"aidlc/knowledge/roles/{role}"] = template(f"knowledge/roles/{role}", a.runtime)
    if a.ci:
        files[".github/workflows/aidlc.yml"] = template("ci/aidlc.yml", a.runtime)
        files[".github/pull_request_template.md"] = template("ci/pull_request_template.md", a.runtime)
    made = []
    for rel, text in files.items():
        path = os.path.join(target, rel)
        if os.path.exists(path):
            notes.append(f"kept your existing {rel}")
            continue
        write(path, render(text, values))
        made.append(rel)
    # the instruction file: a managed block, or a new file
    claude = os.path.join(target, ".claude", "CLAUDE.md")
    block = template("CLAUDE.block.md", a.runtime).rstrip("\n")
    if os.path.exists(claude):
        text = read(claude)
        text = BLOCK_RE.sub(lambda _m: block, text) if BLOCK_RE.search(text) else text.rstrip("\n") + "\n\n" + block + "\n"
        write(claude, text)
        made.append(".claude/CLAUDE.md (block added)")
    else:
        cmd_list = "\n".join(f"- `{v}` ({k})" for k, v in cmds.items()) or "- (add your build, test and lint commands)"
        write(claude, render(template("CLAUDE.new.md", a.runtime), {**values, "block": block, "commands_list": cmd_list}))
        made.append(".claude/CLAUDE.md")
    gi = os.path.join(target, ".gitignore")
    want = ["aidlc/config.local.toml", "__pycache__/"]
    have = read(gi)
    add = [w for w in want if w not in have.split("\n")]
    if add:
        write(gi, have.rstrip("\n") + ("\n\n" if have else "") + "# AI-DLC\n" + "\n".join(add) + "\n")
        made.append(".gitignore")
    return made, values


# ---- the guard hook: one entry of ours in the project's .claude/settings.json ----------------------------------------
def script(name, runtime):
    return name + (".mjs" if runtime == "node" else ".py")


def guard_entry(runtime):
    """A missing file must not block every tool call (python3 exits 2 on it, which means "deny" to Claude Code): the doctor reports it instead."""
    guard = script("$CLAUDE_PROJECT_DIR/.claude/hooks/aidlc_guard", runtime)
    return {"matcher": "^(Bash|PowerShell|Edit|Write|MultiEdit|NotebookEdit)$|^mcp__.*(merge|push)",
            "hooks": [{"type": "command", "timeout": 30, "command": f'[ ! -f "{guard}" ] || {START[runtime]} "{guard}"'}]}


def load_settings(target):
    """The project's settings as a dict, {} when there are none, None when the file is not something we can edit safely."""
    path = os.path.join(target, ".claude", "settings.json")
    if not os.path.exists(path):
        return {}
    try:
        s = json.loads(read(path) or "{}")
    except ValueError:
        return None
    hooks = s.get("hooks", {}) if isinstance(s, dict) else None
    return s if isinstance(hooks, dict) and isinstance(hooks.get("PreToolUse", []), list) else None


def is_guard(entry):
    return isinstance(entry, dict) and any(re.search(r"aidlc_guard\.(py|mjs)\b", str(h.get("command", "")))
                                           for h in entry.get("hooks", []) if isinstance(h, dict))


def guard_on(target):
    return any(is_guard(e) for e in (load_settings(target) or {}).get("hooks", {}).get("PreToolUse", []))


def register_guard(target, runtime):
    """Add our entry once. Returns a note when it could not."""
    s = load_settings(target)
    if s is None:
        return ".claude/settings.json is not plain JSON with a `hooks` table, so the guard is NOT active: add its entry by hand (runbook, The guard)"
    if not guard_on(target):
        s.setdefault("hooks", {}).setdefault("PreToolUse", []).append(guard_entry(runtime))
        write(os.path.join(target, ".claude", "settings.json"), json.dumps(s, indent=2, ensure_ascii=False) + "\n")
    return ""


def switch_guard(target, runtime):
    """Point our entry at the scripts of this runtime. What you changed in it, such as its timeout, stays."""
    s, want = load_settings(target), guard_entry(runtime)["hooks"][0]["command"]
    for entry in (s or {}).get("hooks", {}).get("PreToolUse", []):
        if is_guard(entry):
            for h in entry["hooks"]:
                if isinstance(h, dict) and "aidlc_guard." in str(h.get("command", "")):
                    h["command"] = want
    if s:
        write(os.path.join(target, ".claude", "settings.json"), json.dumps(s, indent=2, ensure_ascii=False) + "\n")


def unregister_guard(target):
    s, path = load_settings(target), os.path.join(target, ".claude", "settings.json")
    if not s or not guard_on(target):
        return
    s["hooks"]["PreToolUse"] = [e for e in s["hooks"]["PreToolUse"] if not is_guard(e)]
    if not s["hooks"]["PreToolUse"]:
        del s["hooks"]["PreToolUse"]
    if not s["hooks"]:
        del s["hooks"]
    if s:
        write(path, json.dumps(s, indent=2, ensure_ascii=False) + "\n")
    else:
        os.remove(path)


# ---- the commit check: .git/hooks/commit-msg, only when asked for (--commit-hook) ------------------------------------
REFUSED = 3     # the script's own exit code for "refuse"; anything else, a missing or broken python3 or node included, lets the commit through


def commit_line(target, runtime):
    """The shell line that runs the check. The project may be a folder inside the repository."""
    here = git(target, "rev-parse", "--show-prefix").replace("'", "'\\''")
    return (f"f=\"$(git rev-parse --show-toplevel)\"/'{here}.claude/hooks/{script('aidlc_commit_msg', runtime)}'; "
            f'if [ -f "$f" ]; then {START[runtime]} "$f" "$1" || [ $? -ne {REFUSED} ] || exit 1; fi')


def commit_script(target, runtime):
    return (f"#!/bin/sh\n# AI-DLC: is this commit in a lane? (written by {script('install', runtime)} --commit-hook; delete this file to turn it off)\n"
            + commit_line(target, runtime) + "\n")


def hook_text(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def commit_hook(target):
    """(the commit-msg hook a person would edit, may we write it?), or ("", False) outside a repository. A folder set with
    core.hooksPath is not ours to write to: it may be shared, tracked in git, or made by a tool such as husky."""
    p = git(target, "rev-parse", "--git-path", "hooks/commit-msg")
    if not p:
        return "", False
    p = os.path.normpath(os.path.join(target, p))
    if os.path.basename(os.path.dirname(p)) == "_":              # husky generates .husky/_ and runs .husky/commit-msg
        return os.path.join(os.path.dirname(os.path.dirname(p)), "commit-msg"), False
    return p, not git(target, "config", "core.hooksPath")


def commit_check_on(target, runtime):
    return commit_line(target, runtime) in hook_text(commit_hook(target)[0])


def switch_commit_hook(target, was, runtime):
    """The commit check of the other runtime, when it is on, becomes this one's. Returns what to tell the owner, or ""."""
    path, ours = commit_hook(target)
    if not path or not commit_check_on(target, was):
        return ""
    if ours and hook_text(path) == commit_script(target, was):
        write(path, commit_script(target, runtime))
        return ""
    return f"your own commit hook still runs the old script. In {path}, put this line in place of ours: {commit_line(target, runtime)}"


def names_old_scripts(target, was):
    """The project's own files that still run the scripts of the other version. Records, such as specs, are left as they are."""
    found = git(target, "grep", "-lE", r"\.claude/(skills|hooks)/[^ ]*\%s" % script("", was), "--", ".", ":!.claude", ":!docs", ":!aidlc/specs",
                ":!aidlc/audit", ":!aidlc/knowledge")
    return found.splitlines()


def add_commit_hook(target, runtime):
    """Write the hook when git's own hooks folder has none. Returns what to tell the owner; it never stops the installer."""
    path, ours = commit_hook(target)
    if not path:
        return "the commit check needs a git repository: run `git init`, then `upgrade --commit-hook`"
    if commit_check_on(target, runtime):
        return "the commit check is already on"
    if ours and not os.path.lexists(path):
        try:
            write(path, commit_script(target, runtime))
            os.chmod(path, 0o755)
            return f"commit check on in {os.path.relpath(path, target)} (this clone only: hooks are not committed)"
        except OSError as e:
            return f"the commit check is NOT on: {e}"
    name = ".husky/commit-msg" if os.path.basename(os.path.dirname(path)) == ".husky" else f"it: {path}"
    return f"the commit check is NOT on: you have your own hooks. To turn it on, add this line to {name}: {commit_line(target, runtime)}"


# ---- commands --------------------------------------------------------------------------------------------------
def cmd_install(a, work):
    target = os.path.abspath(a.project)
    if not os.path.isdir(target):
        sys.exit(f"{target} is not a directory")
    if load_manifest(target) and not a.force:
        sys.exit(f"{target} already has the framework installed (version {load_manifest(target)['version']}). Use `upgrade`, or --force.")
    notes = []
    if not os.path.isdir(os.path.join(target, ".git")) and not git(target, "rev-parse", "--git-dir"):
        notes.append("not a git repository: some checkers (tiers, batches, releases, metrics) need git history; run `git init`")
    a.runtime = a.runtime or RUNTIME
    files = written_for(payload(a.profile, a.runtime), a.runtime, work)
    manifest = {"version": version(), "runtime": a.runtime, "from": os.environ.get("AIDLC_FROM") or "a clone", "profile": a.profile, "installed": datetime.datetime.now().isoformat(timespec="seconds"), "files": {}}
    written = same = 0
    conflicts = []
    for rel, src in sorted(files.items()):
        dst = os.path.join(target, rel)
        if os.path.exists(dst) and sha(dst) != sha(src):
            if not a.force:
                conflicts.append(rel)
                continue
        elif os.path.exists(dst):
            same += 1
            manifest["files"][rel] = sha(src)
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        manifest["files"][rel] = sha(src)
        written += 1
    made = []
    if not a.no_scaffold:
        made, _ = scaffold(target, a, notes)
    manifest["guard"] = not (a.no_guard or a.no_scaffold)
    if manifest["guard"]:
        note = register_guard(target, a.runtime)
        notes += [note] if note else []
        made += [] if note else [".claude/settings.json (guard hook)"]
    else:
        notes.append("the guard is not active: pushes, merges and gate-log edits by an agent are not stopped (`upgrade --restore` turns it on)")
    save_manifest(target, manifest)
    if a.commit_hook:
        notes.append(add_commit_hook(target, a.runtime))
    print(f"AI-DLC framework {version()} ({a.profile} profile, {START[a.runtime]} scripts) installed in {target}")
    print(f"  {written} framework file(s) written, {same} already identical, {len(conflicts)} left alone because you have your own")
    if made:
        print("  project files created: " + ", ".join(made))
    for c in conflicts[:10]:
        print(f"  CONFLICT {c}: exists and differs; kept yours (use --force to replace it)")
    for n in notes:
        print(f"  note: {n}")
    run_checks(target, a.runtime)
    print(f"\nNext: start Claude Code in {target} and run `/aidlc-adopt`: it retargets the framework's examples,\n"
          "risk tiers and commands to this project, with you approving each file. Then `/aidlc-new <your first intent>`.\n\n"
          "The commands, CLAUDE.md and the guard load only in a session started in that folder. An agent that works on it from\n"
          "another folder has none of them" + ("" if a.commit_hook else "; `upgrade --commit-hook` adds a check that runs for every commit of this clone") + ".\n"
          "Keep formatters, linters and test runners out of .claude/ and aidlc/: a tool that rewrites those files turns the next\n"
          "upgrade into a merge.")


def run_checks(target, runtime):
    exe = sys.executable if runtime == RUNTIME else shutil.which(START[runtime])
    ws = os.path.join(target, ".claude", "skills", "aidlc-workflow-status", "scripts")
    print("\nChecks:")
    if not exe:
        print(f"  FAIL {START[runtime]} is not on the PATH: the scripts need it")
        return
    for label, args in (("config", [exe, script(f"{ws}/aidlc_config", runtime), "validate"]),
                        ("framework", [exe, script(f"{ws}/aidlc_doctor", runtime), "--scope", "framework"])):
        p = subprocess.run(args, cwd=target, capture_output=True, text=True)
        last = [ln for ln in (p.stdout + p.stderr).strip().splitlines() if ln.strip()][-1:] or ["(no output)"]
        print(f"  {'ok  ' if p.returncode == 0 else 'FAIL'} {label}: {last[0]}")


def cmd_upgrade(a, work):
    target = os.path.abspath(a.project)
    old = load_manifest(target)
    if not old:
        sys.exit(f"{target} has no {MANIFEST}: run `install` first")
    was = old.get("version")                     # `old` takes the new version below, before the summary is printed
    profile = a.profile or old["profile"]
    no_profile(PKG, "upgrade", profile)
    before = old.get("runtime", "python")        # versions before the Node.js scripts did not say
    runtime = a.runtime or before
    files = written_for(payload(profile, runtime), runtime, work)
    # Version 0.1.0 also recorded the bytecode of a clone whose scripts had been run. It is nobody's file: Python rewrites it.
    old["files"] = {rel: base for rel, base in old["files"].items() if not rel.endswith(".pyc")}
    new_files, updated, kept, removed, same = {}, [], [], [], 0
    notes = []
    for rel, src in sorted(files.items()):
        dst = os.path.join(target, rel)
        upstream = sha(src)
        base = old["files"].get(rel)
        if not os.path.exists(dst):
            if base is None and runtime != before:  # a script you deleted in the other version stays deleted
                twin = os.path.splitext(rel)[0] + (".py" if runtime == "node" else ".mjs")
                base = old["files"].get(twin) if not os.path.exists(os.path.join(target, twin)) else None
            if base and not a.restore:
                kept.append((rel, "you deleted it; kept deleted (--restore brings it back)"))
                new_files[rel] = base
                continue
            updated.append((rel, "new"))
            new_files[rel] = upstream
            if not a.dry_run:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
            continue
        mine = sha(dst)
        if mine == upstream:
            same += 1
            new_files[rel] = upstream
        elif mine == base:                       # untouched by you: safe to replace
            updated.append((rel, "updated"))
            new_files[rel] = upstream
            if not a.dry_run:
                shutil.copy2(src, dst)
        elif upstream == base:                   # edited by you, and the package has not changed it since
            kept.append((rel, "you edited it; the package has no newer version"))
            new_files[rel] = base
        else:                                    # edited by you (or yours before we shipped it): keep it, offer ours
            why = "you edited it" if base else "it was already yours"
            kept.append((rel, f"{why}; the new version is {rel}.new"))
            new_files[rel] = upstream            # offered once: the next upgrade writes .new only if it changes again
            if not a.dry_run:
                shutil.copy2(src, dst + ".new")
    for rel, base in sorted(old["files"].items()):
        if rel in files:
            continue
        dst = os.path.join(target, rel)
        if os.path.exists(dst) and sha(dst) == base:
            removed.append(rel)
            if not a.dry_run:
                os.remove(dst)
        elif os.path.exists(dst):
            kept.append((rel, "no longer in the framework, but you edited it; kept"))
            new_files[rel] = base
    if not a.dry_run:
        # the managed block in the instruction file follows the framework
        claude = os.path.join(target, ".claude", "CLAUDE.md")
        text = read(claude)
        block = template("CLAUDE.block.md", runtime).rstrip("\n")
        if BLOCK_RE.search(text):
            write(claude, BLOCK_RE.sub(lambda _m: block, text))
        # the guard: on when this version first brings it; after that, taking it out is your choice until --restore
        if "guard" not in old or a.restore:
            notes.append(register_guard(target, runtime))
            old["guard"] = True
        elif old["guard"] and not guard_on(target):
            notes.append("you took the guard out of .claude/settings.json; kept out (--restore brings it back)")
        if runtime != before:
            if guard_on(target):
                switch_guard(target, runtime)
            notes.append(switch_commit_hook(target, before, runtime))
            notes.append(f"the generated knowledge pages name the script that wrote them: run {script('kb_build', runtime)} build once")
            old_calls = names_old_scripts(target, before)
            if old_calls:
                notes.append("these files of yours still run the old scripts: " + ", ".join(old_calls[:10]) + (" ..." if len(old_calls) > 10 else ""))
        old.update(version=version(), profile=profile, runtime=runtime, **{"from": os.environ.get("AIDLC_FROM") or "a clone"}, files=new_files, upgraded=datetime.datetime.now().isoformat(timespec="seconds"))
        save_manifest(target, old)
    elif "guard" not in old or a.restore:
        notes.append("would add the guard hook to .claude/settings.json")
    tag = "would be" if a.dry_run else "were"
    if runtime != before:
        print(f"The scripts {'would change' if a.dry_run else 'changed'} from {START[before]} to {START[runtime]}.")
    print(f"AI-DLC framework {was} -> {version()} ({profile}): {len(updated)} file(s) {tag} updated, "
          f"{same} unchanged, {len(removed)} removed, {len(kept)} kept")
    for rel, why in updated[:15]:
        print(f"  {why:8} {rel}")
    for rel in removed:
        print(f"  removed  {rel}")
    for rel, why in kept:
        print(f"  KEPT     {rel}: {why}")
    waiting = sum(why.endswith(".new") for _, why in kept)
    if waiting:
        print(f"  {waiting} edited file(s) have a newer version beside them. Until you merge each .new file, old and new scripts run together "
              "and their answers may not agree.")
    if a.commit_hook:
        notes.append("would turn the commit check on" if a.dry_run else add_commit_hook(target, runtime))
    for note in notes:
        if note:
            print(f"  note: {note}")
    if not a.dry_run:
        run_checks(target, runtime)


def standing(installed):
    """(how the installed version stands, to end status's first line; why, when that is not known)"""
    ref = os.environ.get("AIDLC_REF")
    if ref or (os.environ.get("AIDLC_ARCHIVE") and not os.environ.get("AIDLC_RELEASES")):     # compare with the package at hand
        hint = f"upgrade --ref {ref}" if ref else "upgrade"
        return f"package is {version()}" + (f"  -> run `{hint}`" if installed != version() else "  (current)"), []
    latest, why = latest_release()
    if not latest:
        return "the latest release could not be read", why
    mine = version_key(installed)
    if installed == latest[1:]:
        note = "(current)"
    elif mine and mine > version_key(latest[1:]):
        note = "(yours is newer: not released yet)"
    else:
        note = f"-> run `upgrade --ref {latest}`"
    return f"latest release is {latest}  {note}", []


def cmd_status(a, _work):
    target = os.path.abspath(a.project)
    m = load_manifest(target)
    if not m:
        sys.exit(f"{target}: the framework is not installed here (no {MANIFEST})")
    runtime = m.get("runtime", "python")
    modified, missing, pending = [], [], []
    for rel, base in sorted(m["files"].items()):
        p = os.path.join(target, rel)
        if not os.path.exists(p):
            missing.append(rel)
        elif sha(p) != base:
            modified.append(rel)
        if os.path.exists(p + ".new"):
            pending.append(rel + ".new")
    stands, why = standing(m["version"])
    print(f"installed {m['version']} ({m['profile']} profile, {START[runtime]} scripts) on {m['installed'][:10]} from {m.get('from', 'a clone')}; {stands}")
    for line in why:
        print(f"  {line}")
    print(f"{len(m['files'])} framework files: {len(modified)} edited by you, {len(missing)} missing, {len(pending)} .new file(s) to merge")
    print("guard: " + ("active, in Claude Code sessions started in this folder" if guard_on(target) and os.path.isfile(os.path.join(target, script(".claude/hooks/aidlc_guard", runtime))) else
                       "NOT active (`upgrade --restore` turns it on)"))
    print("commit check: " + ("on in this clone" if commit_check_on(target, runtime) else "off (`upgrade --commit-hook` turns it on)"))
    for label, rows in (("edited", modified), ("missing", missing), ("to merge", pending)):
        for r in rows[:20]:
            print(f"  {label:9} {r}")


def cmd_uninstall(a, _work):
    target = os.path.abspath(a.project)
    m = load_manifest(target)
    if not m:
        sys.exit(f"{target}: the framework is not installed here")
    unregister_guard(target)                     # first: a hook must never point at a file that is gone
    hook, ours = commit_hook(target)
    if ours and hook_text(hook) == commit_script(target, m.get("runtime", "python")):
        os.remove(hook)
    removed, kept = 0, []
    for rel, base in sorted(m["files"].items()):
        p = os.path.join(target, rel)
        if not os.path.exists(p):
            continue
        if sha(p) != base and a.keep_modified:
            kept.append(rel)
            continue
        os.remove(p)
        removed += 1
    for rel in m["files"]:                       # the .new copies are ours whether or not you kept the file
        if os.path.exists(os.path.join(target, rel + ".new")):
            os.remove(os.path.join(target, rel + ".new"))
    dirs_ours = {os.path.dirname(os.path.join(target, rel)) for rel in m["files"]}
    for d in dirs_ours:                          # bytecode Python wrote next to our scripts
        cache = os.path.join(d, "__pycache__")
        if os.path.isdir(cache) and all(f.endswith(".pyc") for f in os.listdir(cache)):
            shutil.rmtree(cache)
    for d, _dirs, _files in sorted(os.walk(os.path.join(target, ".claude")), key=lambda x: -len(x[0])):
        if not os.listdir(d):
            os.rmdir(d)
    claude = os.path.join(target, ".claude", "CLAUDE.md")
    if os.path.exists(claude):                   # the managed block is ours; the rest of the file is yours
        text = open(claude, encoding="utf-8").read()
        stripped = BLOCK_RE.sub("", text).rstrip() + "\n"
        if stripped != text:
            write(claude, stripped)
    os.remove(os.path.join(target, MANIFEST))
    print(f"removed {removed} framework file(s) from {target}; kept {len(kept)} you edited")
    print("kept as yours: aidlc/ (config, specs, knowledge), docs/aidlc/ records, the learned rules, .claude/CLAUDE.md "
          "(its aidlc-framework block removed). "
          "Delete them by hand if you want no trace.")


def cmd_list(_a, _work):
    print(f"aidlc-framework {version()}")
    for p in profiles():
        print(f"  {p:10} {len(payload(p, RUNTIME))} files" + ("  (the core framework)" if p == "generic" else "  (core + profiles/" + p + ")"))


def main():
    if sys.version_info < NEEDS[RUNTIME]:
        sys.exit(f"AI-DLC needs {RUNTIME.capitalize()} {'.'.join(map(str, NEEDS[RUNTIME]))} or newer; this is {sys.version.split()[0]} ({sys.executable}). "
                 "Run it with a newer one")
    argv, ref = take_ref(sys.argv[1:])
    asks_help = not argv or "-h" in argv or "--help" in argv
    local = "--local" in argv
    if local and not asks_help and (ref or not is_package(PKG)):
        sys.exit("--local installs the package beside install.py: use it in a clone, without --ref")
    # without --ref, `install` and `upgrade` take the latest release; AIDLC_FROM says this is already the copy that was downloaded
    newest = bool(argv) and argv[0] in ("install", "upgrade") and not (ref or local or os.environ.get("AIDLC_FROM"))
    if newest and not asks_help:
        if os.environ.get("AIDLC_ARCHIVE"):
            sys.exit(fetch_and_run(argv, None))
        sys.exit(run_latest(argv))
    looks_up = argv[:1] == ["status"] and not os.environ.get("AIDLC_ARCHIVE")      # `status` needs no package to ask for the releases
    if (ref or not (is_package(PKG) or looks_up)) and not asks_help:
        sys.exit(fetch_and_run(argv, ref))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    i = sp.add_parser("install")
    i.add_argument("project")
    i.add_argument("--profile", choices=profiles(), default="generic")
    i.add_argument("--name")
    i.add_argument("--mode", choices=["solo", "team"], help="how the project is worked on, written to aidlc/config.toml (default: solo)")
    i.add_argument("--ci", action="store_true", help="also add .github/workflows/aidlc.yml and a pull request template")
    i.add_argument("--no-scaffold", action="store_true", help="framework files only; write no project files")
    i.add_argument("--no-guard", action="store_true", help="do not register the guard hook in .claude/settings.json")
    i.add_argument("--commit-hook", action="store_true", help="also add a git commit-msg hook that names commits with product code in no lane")
    i.add_argument("--force", action="store_true", help="overwrite files you already have")
    i.add_argument("--local", action="store_true", help="install the clone beside install.py, not the latest release")
    i.add_argument("--runtime", choices=sorted(START), help=f"which version of the scripts to install (default: {RUNTIME})")
    u = sp.add_parser("upgrade")
    u.add_argument("project")
    u.add_argument("--profile", choices=profiles())
    u.add_argument("--dry-run", action="store_true")
    u.add_argument("--local", action="store_true", help="install the clone beside install.py, not the latest release")
    u.add_argument("--commit-hook", action="store_true", help="add the git commit-msg hook to this clone")
    u.add_argument("--restore", action="store_true", help="bring back framework files you deleted, and the guard hook")
    u.add_argument("--runtime", choices=sorted(START), help="switch the project to this version of the scripts (default: the one it has)")
    s = sp.add_parser("status")
    s.add_argument("project")
    x = sp.add_parser("uninstall")
    x.add_argument("project")
    x.add_argument("--keep-modified", action="store_true", help="keep framework files you edited")
    sp.add_parser("list")
    a = ap.parse_args(argv)
    with tempfile.TemporaryDirectory(prefix="aidlc-write-") as work:
        {"install": cmd_install, "upgrade": cmd_upgrade, "status": cmd_status, "uninstall": cmd_uninstall, "list": cmd_list}[a.cmd](a, work)


if __name__ == "__main__":
    main()
