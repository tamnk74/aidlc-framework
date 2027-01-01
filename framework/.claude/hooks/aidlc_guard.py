#!/usr/bin/env python3
"""AI-DLC guard: a Claude Code PreToolUse hook that holds rules R4, R6 and R9 when the instructions are not enough.

Claude Code runs it before each tool call (registered in .claude/settings.json) with the call as JSON on stdin.
It answers "deny" (the call is refused, in every permission mode), "ask" (the person sees a prompt and decides) or
nothing (the normal permission flow goes on). It never answers "allow".

  push   git push; merging or approving a pull request (gh, glab, their APIs, MCP tools)     deny
  tag    creating, moving or deleting a git tag; publishing a release                        deny
  merge  git merge into the default branch, or moving that branch by hand                    ask
         a verified work branch, with agent_merge (below)                                    nothing
  record writing the record verify_merge.py keeps of a passing run                           deny
  gates  writing the gate log with Edit or Write: the prompt shows the row                   ask
         a row approved in advance ("by standing delegation") in strict mode                 deny
         writing it any other way (shell, script)                                            deny
  guard  changing this file or Claude Code's settings files                                  ask (by shell: deny)
         turning strict mode off with aidlc_config.py                                        ask

A sub-agent never gets a prompt: what asks in the main session is denied there. So is it in the bypassPermissions and
dontAsk modes, where a prompt is not certain to reach a person.
`[guard]` in aidlc/config.toml sets push, tag or merge to "ask" or "deny"; nothing turns a rule off there. `[gates] strict`
switches on strict mode, here or on the default branch.

`[guard] agent_push = true` lets the main session push a work branch (feature/, bugfix/, hotfix/ and the others in WORK_BRANCH) and
nothing else: no default, develop or release branch, no force, delete or tag. It is read only from aidlc/config.local.toml, which is
personal and not committed; strict and team mode switch it off. A push it does not recognise is refused as before.

`[guard] agent_merge = true`, in the same personal file and under the same limits, lets the main session merge a work branch into
the default branch without a prompt, when verify_merge.py has recorded that the project's tests passed on that exact commit and the
branch already holds everything on the default branch. Pushing the default branch stays refused.

What it is not: a sandbox. It reads the command text, so a script that pushes, or a file name hidden in a variable, gets
past it. Branch protection on the server is the control that cannot be talked around; keep it on.
Standard library only; works on any Python 3.
"""
import json, os, re, shlex, subprocess, sys

DEFAULTS = {"push": "deny", "tag": "deny", "merge": "ask"}
NO_PROMPT = ("bypassPermissions", "dontAsk")
OWN_FILES = (".claude/hooks/aidlc_guard.py", ".claude/settings.json", ".claude/settings.local.json", "aidlc/config.local.toml")
WRAPPERS = {"sudo", "env", "command", "nohup", "time", "exec", "xargs", "timeout", "nice", "builtin", "stdbuf", "then", "do", "else",
            "if", "elif", "while", "until", "!", "{"}
SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
INTERPRETERS = re.compile(r"^(python[\d.]*|node|ruby|perl|php|deno|bun)$")
READERS = {"cat", "head", "tail", "less", "more", "grep", "egrep", "rg", "wc", "ls", "stat", "diff", "cmp", "file", "test", "[", "sort",
           "uniq", "cut", "awk", "jq", "bat", "echo", "printf", "cd", "md5sum", "sha256sum", "shasum"}
GIT_READERS = {"log", "diff", "show", "blame", "status", "grep", "add", "commit", "ls-files"}
GIT_VALUE_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
API_WRITE = re.compile(r"/pulls/\d+/(merge|reviews)|/merges\b|/git/refs|/releases\b|/merge_requests/\d+/(merge|approve)|mergePullRequest|addPullRequestReview")
MCP_REMOTE = re.compile(r"(merge_pull_request|merge_merge_request|push_files|approve_merge_request|enable_auto_merge)$")
SEPARATORS = set(";&|()\n")
# What `agent_push` may push: a branch for one piece of work, which reaches the default branch only through a review
WORK_BRANCH = re.compile(r"(feature|feat|bugfix|fix|hotfix|chore|docs|refactor|test|perf|style|build|ci|spike)/[\w][\w./-]*")
# git takes shortened options (`--del`), so the safe ones are listed and the rest refused
PUSH_FLAGS = re.compile(r"-[uqvn]+|--(set-upstream|quiet|verbose|progress|no-progress|porcelain|dry-run|atomic)")
# The same words as delegated() in aidlc_specs.py: the approver cell, then plain words in the notes
IN_ADVANCE = (re.compile(r"(?i)\bby (a )?(standing )?delegation\b|\bstanding (delegation|approval)\b|\bby proxy\b"),
              re.compile(r"(?i)\bno(body| person| one) (has )?read\b"))


class Finding(Exception):
    def __init__(self, rule, why, decision=None):
        super().__init__(why)
        self.rule, self.why, self.decision = rule, why, decision


# --- project facts ------------------------------------------------------------------------------------------------
def project(cwd):
    """{gate_log, specs, branch, guard, root}: from aidlc/config.toml above cwd or in the project folder, else the defaults."""
    out = {"gate_log": "gates.md", "specs": "aidlc/specs", "branch": "main", "guard": dict(DEFAULTS), "root": ""}
    try:
        import tomllib
    except ImportError:
        return out
    d, seen = os.path.abspath(cwd or "."), []
    while d not in seen:
        seen.append(d)
        d = os.path.dirname(d)
    for d in seen + [os.environ.get("CLAUDE_PROJECT_DIR", "")]:
        path = os.path.join(d, "aidlc", "config.toml") if d else ""
        if path and os.path.isfile(path):
            try:
                with open(path, "rb") as f:
                    c = tomllib.load(f)
            except (OSError, ValueError):
                return out
            out["root"] = d
            specs, proj, guard = (c.get(k) if isinstance(c.get(k), dict) else {} for k in ("specs", "project", "guard"))
            out["gate_log"] = str(specs.get("gate_log") or out["gate_log"])
            out["specs"] = str(specs.get("root") or out["specs"]).strip("/")
            out["branch"] = str(proj.get("default_branch") or out["branch"])
            out["guard"].update({k: v for k, v in guard.items() if k in DEFAULTS and v in ("ask", "deny")})
            return out
    return out


def strict(cwd, P):
    """Is strict mode (or team mode) on, in this checkout or on the default branch? As aidlc_config.strict(), without needing it."""
    try:
        import tomllib
    except ImportError:
        return False
    texts = []
    for name in ("config.toml", "config.local.toml") if P["root"] else ():
        try:
            with open(os.path.join(P["root"], "aidlc", name), encoding="utf-8") as f:
                texts.append(f.read())
        except OSError:
            pass
    for ref in (P["branch"], f"origin/{P['branch']}") if P["root"] else ():
        try:
            p = subprocess.run(["git", "-C", P["root"], "show", f"{ref}:./aidlc/config.toml"], capture_output=True, text=True, timeout=5)
            texts.append(p.stdout)
        except (OSError, subprocess.SubprocessError):
            pass
    for t in texts:
        try:
            c = tomllib.loads(t)
        except ValueError:
            continue
        gates, proj = c.get("gates"), c.get("project")
        team = isinstance(proj, dict) and proj.get("mode") not in (None, "", "solo")
        if team or isinstance(gates, dict) and gates.get("strict") not in (None, False):
            return True
    return False


def current_branch(where):
    try:
        p = subprocess.run(["git", "-C", where, "symbolic-ref", "--short", "-q", "HEAD"], capture_output=True, text=True, timeout=5)
        return p.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def common_dir(where):
    """The .git folder that a checkout shares with its worktrees, or ""."""
    try:
        p = subprocess.run(["git", "-C", where, "rev-parse", "--git-common-dir"], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return ""
    return os.path.realpath(os.path.join(where, p.stdout.strip())) if p.returncode == 0 else ""


def allowed(where, P, setting):
    """Did the person switch `setting` on for the repository at `where`? Their personal file says so, in this checkout or, since
    git does not copy it into a worktree, in the main one."""
    try:
        import tomllib
    except ImportError:
        return False
    shared = common_dir(P["root"]) if P["root"] else ""
    if not shared or common_dir(where) != shared or strict(where, P):
        return False
    for d in (P["root"], os.path.dirname(shared)):
        try:
            with open(os.path.join(d, "aidlc", "config.local.toml"), encoding="utf-8") as f:
                guard = tomllib.loads(f.read()).get("guard")
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            return False
        return isinstance(guard, dict) and guard.get(setting) is True
    return False


def without_redirections(args):
    words, k = [], 0
    while k < len(args):                              # redirections are not arguments of git
        if set(args[k]) <= set("<>&|"):
            if words and words[-1].isdigit():
                words.pop()
            k += 2
        else:
            words.append(args[k])
            k += 1
    return words


def work_merge(options, args, where, st, P):
    """Does this `git merge` bring into the default branch one work branch whose tested commit is what will be there?"""
    if any(o != "-C" for o in options) or st.get("changed") or P["guard"]["merge"] != "ask":
        return False                                  # something earlier in the command may have moved the branch
    words, names, k = without_redirections(args), [], 0
    while k < len(words):
        if words[k] in ("-m", "--message"):
            k += 2
            continue
        if words[k].startswith("-"):
            if words[k] not in ("--no-ff", "--ff-only", "--ff", "--no-edit", "-q", "--quiet"):
                return False                          # a strategy or a squash makes a tree nobody tested
        else:
            names.append(words[k])
        k += 1
    if len(names) != 1 or not WORK_BRANCH.fullmatch(names[0]):
        return False
    def git(*a):
        return subprocess.run(["git", "-C", where, *a], capture_output=True, text=True, timeout=5)
    try:
        sha = git("rev-parse", "--verify", "--quiet", f"refs/heads/{names[0]}").stdout.strip()
        if not sha or not os.path.isfile(os.path.join(common_dir(where), "aidlc", "verified", sha)):
            return False
        return git("merge-base", "--is-ancestor", f"refs/heads/{P['branch']}", sha).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def work_push(options, args, where, st, P):
    """Does this `git push` do nothing but add commits to work branches of a named remote?"""
    if any(o != "-C" for o in options):
        return False                                  # -c and --git-dir change what the rest means
    words = without_redirections(args)
    names = [w for w in words if not w.startswith("-")]
    if any(w.startswith("-") and not PUSH_FLAGS.fullmatch(w) for w in words) or not re.fullmatch(r"\w[\w.-]*", (names + ["origin"])[0]):
        return False
    try:
        p = subprocess.run(["git", "-C", where, "config", "--get-regexp", r"^(push\.(default|followtags)|remote\..*\.(push|mirror))$"],
                           capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return False
    for line in p.stdout.splitlines():
        key, value = (line.split(" ", 1) + [""])[:2]
        if key == "push.followtags" or key.endswith(".mirror"):
            if value != "false":
                return False
        elif len(names) < 2 and not (key == "push.default" and value in ("simple", "current", "nothing")):
            return False                              # with no branch named, these choose it
    here = "" if st.get("moved") else current_branch(where)      # a switch earlier in this command may fail: then name the branch
    for ref in names[1:] or ["HEAD"]:
        source, colon, target = ref.partition(":")
        if not source:
            return False
        target = target if colon else here if source in ("HEAD", "@") else source
        target = target[len("refs/heads/"):] if target.startswith("refs/heads/") else target
        if target == P["branch"] or not WORK_BRANCH.fullmatch(target):
            return False
    return True


def protected(path, cwd, P):
    """'gates' for a gate log, 'guard' for this hook and the settings that load it, else ''."""
    path = path.replace("\\", "/").strip("'\"")
    if not path:
        return ""
    if re.search(r"/aidlc/verified(/|$)", path):
        return "record"
    unknown = bool(re.search(r"[$*?`]", path))   # a variable or a glob: only the name can be judged
    full = os.path.normpath(os.path.join(cwd, os.path.expanduser(path))).replace("\\", "/")
    for p in {full, os.path.realpath(full).replace("\\", "/")}:
        low = p.lower()
        if os.path.basename(low) == P["gate_log"].lower() and (unknown or f"/{P['specs'].lower()}/" in low):
            return "gates"
        if any(low.endswith("/" + f) for f in OWN_FILES) and not low.startswith(os.path.expanduser("~/.claude/").lower()):
            return "guard"
    return ""


# --- shell commands -----------------------------------------------------------------------------------------------
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)(\w+)\1([^\n]*)\n(.*?)(?:\n[ \t]*\2(?=\s|\)|$)|\Z)", re.S)


def split(command):
    """Simple commands of a shell line, each a list of words. Separators inside quotes do not split."""
    lex = shlex.shlex(command.replace("\\\n", " "), posix=True, punctuation_chars=";&|()<>\n")
    lex.whitespace, lex.commenters, lex.whitespace_split = " \t\r", "", True
    out, now = [], []
    for w in lex:
        if w and set(w) <= SEPARATORS:
            out.append(now)
            now = []
        else:
            now.append(w)
    return [c for c in out + [now] if c]


def strip_wrappers(words):
    words = list(words)
    while words:
        w = words[0]
        if re.match(r"^\w+=", w) or os.path.basename(w) in WRAPPERS:
            words.pop(0)
            wrapped, option = os.path.basename(w) in WRAPPERS, False
            while wrapped and words and (words[0].startswith("-") or re.match(r"^\d+[smhd]?$", words[0])):
                option = words.pop(0).startswith("-")
            if option:                                # it may take a value (env -u NAME git ...): go on to the program
                at = [k for k, x in enumerate(words) if os.path.basename(x) in SHELLS | {"git", "gh", "glab"}]
                words = words[at[0]:] if at else words
        else:
            break
    return words


def check_git(words, st, P):
    """words after `git`. Tracks a branch switch, so `git checkout main && git merge x` is read right."""
    where, i, options = st["cwd"], 0, []
    while i < len(words) and words[i].startswith("-"):
        if words[i] == "-c" and i + 1 < len(words) and re.match(r"(?i)alias\..*\b(push|merge|tag)\b", words[i + 1]):
            raise Finding("push", "a git alias made on the command line hides a push, merge or tag")
        if words[i] == "-C" and i + 1 < len(words):
            where = os.path.join(where, words[i + 1])
        options.append(words[i])
        i += 2 if words[i] in GIT_VALUE_OPTS else 1
    sub, args = (words[i], words[i + 1:]) if i < len(words) else ("", [])
    names = [a for a in args if not a.startswith("-")]
    if sub in ("push", "send-pack") or (sub in ("subtree", "lfs") and names[:1] == ["push"]):
        if not P["main_session"] or not allowed(where, P, "agent_push"):
            raise Finding("push", "`git push` sends work to the shared repository")
        if sub != "push" or not work_push(options, args, where, st, P):
            raise Finding("push", "`agent_push` covers a plain push to a work branch such as feature/, bugfix/ or hotfix/, and this is not "
                                  "one, or the guard cannot tell where it goes: name the branch, as in `git push -u origin feat/x`")
    if sub == "tag":
        listing = not args or any(re.match(r"^(-l|--list|-n\d*|--contains|--no-contains|--merged|--no-merged|--points-at|--sort|-v|--verify|--format)", a) for a in args)
        if not listing or any(a in ("-d", "--delete", "-f", "--force", "-a", "-s", "-m") for a in args):
            raise Finding("tag", "a version tag is a release, and people release")
    on = st["branch"] or current_branch(where)
    main = P["branch"]
    if sub in ("checkout", "switch", "symbolic-ref", "config") or (sub == "branch" and any(re.match(r"^(-[a-zA-Z]*[mM]|--move)", a) for a in args)):
        st["moved"] = True
    # anything that can move a branch, before a merge in the same command line, means the tested commit may not be the merged one
    if sub not in ("checkout", "switch", "status", "log", "diff", "show", "rev-parse", "fetch", "merge") or (
            sub in ("checkout", "switch") and any(a.startswith("-") and a not in ("-q", "--quiet") for a in args)):
        changes = True
    else:
        changes = False
    if sub in ("checkout", "switch") and "--" not in args:
        made = next((args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-b", "-B", "-c", "-C", "--create")), None)
        st["branch"] = made or (names[0] if names and not (len(names) > 1) else st["branch"])
        if any(a in ("-B", "-C") for a in args) and made == main:
            raise Finding("merge", f"it resets {main} to another commit")
    if sub == "merge" and on == main and not any(a in ("--abort", "--quit") for a in args):
        if not (P["main_session"] and allowed(where, P, "agent_merge") and work_merge(options, args, where, st, P)):
            raise Finding("merge", f"it merges into {main}, which is a release step (R9)")
    if sub == "branch" and main in names and any(re.match(r"^(-[a-zA-Z]*[fMDmd]|--force|--delete|--move)$", a) for a in args):
        raise Finding("merge", f"it moves or deletes {main}")
    if sub == "update-ref" and f"refs/heads/{main}" in names:
        raise Finding("merge", f"it moves {main} by hand")
    if sub == "fetch" and any(re.search(rf":(refs/heads/)?{re.escape(main)}$", a) for a in names) and names[0] == ".":
        raise Finding("merge", f"it moves {main} by hand")
    if changes:
        st["changed"] = True
    return sub


def check_forge(tool, args):
    """gh and glab: merging, approving, releasing."""
    names = [a for a in args if not a.startswith("-")]
    head = names[:2]
    if head in (["pr", "merge"], ["mr", "merge"], ["mr", "accept"]):
        raise Finding("push", "merging a pull request is the person's step after G3 (R9)")
    if head == ["mr", "approve"] or (head == ["pr", "review"] and any(a in ("--approve", "-a") for a in args)):
        raise Finding("push", "an agent never approves a change (R6)")
    if head[:1] == ["release"] and head[1:] and head[1] not in ("list", "view", "download"):
        raise Finding("tag", "publishing a release is the person's step (R9)")
    if head[:1] == ["api"] and API_WRITE.search(" ".join(args)):
        wants = [args[k + 1].upper() for k, a in enumerate(args[:-1]) if a in ("-X", "--method")] + \
                [a.split("=", 1)[1].upper() for a in args if a.startswith("--method=")]
        writes = any(m != "GET" for m in wants) if wants else any(re.match(r"^(-f|-F|--field|--raw-field|--input)", a) for a in args)
        if writes:
            raise Finding("push", f"this {tool} api call merges, approves, releases or moves a branch")


def check_shell(command, cwd, P, depth=0, st=None):
    if depth > 4:
        return
    st = st or {"cwd": cwd, "branch": ""}
    # here-documents: text for a file is only text; text for a shell or an interpreter is code
    for m in HEREDOC.finditer(command):
        line = command[:m.start()].split("\n")[-1]
        runs = [os.path.basename(w[0]) for w in map(strip_wrappers, safe_split(line)) if w]
        if any(r in SHELLS for r in runs):
            check_shell(m.group(4), cwd, P, depth + 1, st)
        elif any(INTERPRETERS.match(r) for r in runs):
            check_code(m.group(4), P)
    command = HEREDOC.sub(lambda m: m.group(3) + "\n", command)
    if re.search(r"\)[\"']?/aidlc/verified(/|\b)", command) and not re.match(r"\s*(cat|ls|head|test|stat)\b", command):
        raise shell_write("record")                   # `$(git rev-parse ...)/aidlc/verified/...`: splitting would lose the path
    for words in split(command):
        for w in words:                               # $(...) and `...`, also inside double quotes
            for inner in re.findall(r"\$\((.+)\)", w, re.S) + re.findall(r"`([^`]+)`", w):
                check_shell(inner, st["cwd"], P, depth + 1, st)
        words = strip_wrappers(words)
        targets = [words[k + 1] for k, w in enumerate(words[:-1]) if re.fullmatch(r">{1,2}[|&]?|&>{1,2}", w)]
        for t in targets:
            kind = protected(t, st["cwd"], P)
            if kind:
                raise shell_write(kind)
        if not words:
            continue
        prog, args = os.path.basename(words[0]), words[1:]
        sub = ""
        if prog == "cd" and args:
            st["cwd"] = os.path.normpath(os.path.join(st["cwd"], os.path.expanduser(args[0])))
        elif prog == "git":
            sub = check_git(args, st, P)
        elif prog in ("gh", "glab"):
            check_forge(prog, args)
        elif prog == "eval":
            check_shell(" ".join(args), st["cwd"], P, depth + 1, st)
        elif prog in SHELLS:
            for k, a in enumerate(args[:-1]):
                if re.match(r"^-[a-z]*c$", a):
                    check_shell(args[k + 1], st["cwd"], P, depth + 1, st)
        elif INTERPRETERS.match(prog):
            script = next((k for k, a in enumerate(args) if re.search(r"(^|/)aidlc_config\.(py|mjs)$", a)), None)
            if script is not None and args[script + 1:script + 3] == ["strict", "off"]:
                raise Finding("guard", "it turns strict mode off, so gates could be approved in advance and merged without. "
                                       "Allow it only if you asked for this", "ask")
            for k, a in enumerate(args[:-1]):
                if a in ("-c", "-e", "--eval") or (prog == "perl" and a.startswith("-") and "e" in a):
                    check_code(args[k + 1], P)
        if prog not in READERS and prog not in ("git", "cd"):
            st["changed"] = True
        reads = (prog in READERS or (prog == "git" and sub in GIT_READERS)
                 or (prog == "sed" and not any(re.match(r"^(-[a-zA-Z]*i|--in-place)", a) for a in args))
                 or (prog == "find" and not any(a in ("-delete", "-exec", "-execdir", "-ok") for a in args)))
        if reads:
            continue
        for k, a in enumerate(args):
            if prog in ("cp", "rsync", "install") and k < len(args) - 1:
                continue                              # copying from it reads it; only the last word is written
            kind = protected(a.split("=", 1)[-1], st["cwd"], P)
            if kind and not (INTERPRETERS.match(prog) and kind == "guard"):   # running the guard's own file is fine
                raise shell_write(kind)


def safe_split(line):
    try:
        return split(line)
    except ValueError:
        return [line.split()]


def check_code(text, P):
    """Inline code: judged by what it names, since it cannot be parsed here."""
    if re.search(rf"(?<![\w-]){re.escape(P['gate_log'])}(?!\w)", text):
        raise shell_write("gates")
    if "aidlc/verified" in text:
        raise shell_write("record")
    if "aidlc_guard.py" in text or re.search(r"\.claude/settings(\.local)?\.json", text):
        raise shell_write("guard")
    if re.search(r"\bgit\b[\"',\s\]\[]+push\b", text):
        raise Finding("push", "the inline code runs `git push`")


def shell_write(kind):
    if kind == "record":
        return Finding("record", "only verify_merge.py writes the record of a passing run: run it, and it records what it saw", "deny")
    if kind == "gates":
        return Finding("gates", "the gate log is written only with the Edit tool, so the person sees the row and approves it (R4). "
                                "To read it, use Read or cat", "deny")
    return Finding("guard", "the guard and Claude Code's settings are changed only with the Edit tool, so the person sees the change", "deny")


# --- edits --------------------------------------------------------------------------------------------------------
def check_edit(tool_input, cwd, P):
    path = str(tool_input.get("file_path") or tool_input.get("notebook_path") or "")
    kind = protected(path, cwd, P)
    if kind == "record":
        raise shell_write("record")
    if kind == "guard":
        raise Finding("guard", f"it changes {os.path.basename(path)}, which holds or loads the AI-DLC guard. Allow it only if you asked for this", "ask")
    if kind != "gates":
        return
    try:
        with open(os.path.join(cwd, path), encoding="utf-8") as f:
            before = f.read()
    except OSError:
        before = ""
    edits = tool_input.get("edits") if isinstance(tool_input.get("edits"), list) else [tool_input]
    new = "\n".join(str(e.get("content", e.get("new_string", ""))) for e in edits if isinstance(e, dict))
    old = before if "content" in tool_input else "\n".join(str(e.get("old_string", "")) for e in edits if isinstance(e, dict))
    rows = lambda t: [ln.strip() for ln in t.splitlines() if re.match(r"\s*\|\s*G[1-5]\b", ln)]
    added, gone = [r for r in rows(new) if r not in rows(old)], [r for r in rows(old) if r not in rows(new)]
    if any(given_in_advance(r) for r in added) and strict(cwd, P):
        raise Finding("gates", "strict mode is on, so a gate cannot be approved in advance. Show the evidence and record what the named "
                               "person decides on it", "deny")
    what = (["records: " + r for r in added] + ["REMOVES OR REWRITES: " + r for r in gone]) or ["changes the gate log, no decision row"]
    raise Finding("gates", "it " + "; ".join(what) + ". Allow it only if the person named there said so (R4)", "ask")


def given_in_advance(row):
    cells = [c.strip() for c in re.split(r"(?<!\\)\|", row.strip().strip("|"))] + [""] * 7
    return cells[2].lower().startswith("approved") and bool(IN_ADVANCE[0].search(cells[3]) or IN_ADVANCE[1].search(cells[6]))


# --- decision -----------------------------------------------------------------------------------------------------
def judge(call):
    """(decision, reason) or None."""
    tool, ti, cwd = call.get("tool_name", ""), call.get("tool_input") or {}, call.get("cwd") or os.getcwd()
    P = project(cwd)
    P["main_session"] = not call.get("agent_id")
    try:
        if tool in ("Bash", "PowerShell"):
            check_shell(str(ti.get("command", "")), cwd, P)
        elif tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
            check_edit(ti, cwd, P)
        elif tool.startswith("mcp__") and MCP_REMOTE.search(tool):
            raise Finding("push", "it pushes, merges or approves on the shared repository")
        return None
    except Finding as f:
        decision = f.decision or P["guard"].get(f.rule, "deny")
        why = f"AI-DLC guard: {f.why}."
        if decision == "ask" and call.get("agent_id"):
            return "deny", why + " A sub-agent never does this: return your work and let the main session ask the person."
        if decision == "ask" and call.get("permission_mode") in NO_PROMPT:
            return "deny", why + f" It needs a person's yes, and {call['permission_mode']} mode may not show the prompt: the person switches mode, or does it."
        if decision == "deny":
            why += " Do not look for another way: tell the person what is ready and let them do it."
        return decision, why


def crude(raw):
    """When the call cannot be parsed: refuse what plainly names a guarded action, let the rest through."""
    return bool(re.search(r"\bgit\b[^\n;|&]*\bpush\b|\bg(h|lab)\b[^\n;|&]*\b(merge|approve)\b|\bgates\.md\b|aidlc_guard\.(py|mjs)\b", raw))


def main():
    raw = sys.stdin.read()
    try:
        got = judge(json.loads(raw))
    except Exception as e:  # never let a bug in the guard decide in silence
        if crude(raw):
            got = "deny", f"AI-DLC guard: it could not read this command ({type(e).__name__}) and it names a guarded action. Write it more simply."
        else:
            print(f"aidlc_guard: could not check this call ({type(e).__name__}: {e}); not blocked", file=sys.stderr)
            sys.exit(1)
    if got:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": got[0], "permissionDecisionReason": got[1]}}))


if __name__ == "__main__":
    main()
