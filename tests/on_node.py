#!/usr/bin/env python3
"""Run one of the framework's test files against the Node.js scripts.

  python3 tests/on_node.py FILE [Class.test ...]

The suites are written once, for the Python scripts. Here a script they start as `python3 x.py` is started as `node x.mjs`
when only x.mjs is there, a script they import answers from a Node process, and `node x.mjs` in what a script prints is read
as `python3 x.py`. `python3 tests/run_all.py --node` runs all of them this way. Set NODE to use another node.
"""
import ast, importlib.abc, importlib.util, json, os, re, runpy, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.dirname(HERE))
from install import for_node, node_scripts  # noqa: E402
NODE = os.environ.get("NODE") or shutil.which("node") or "node"
RealPopen, real_run = subprocess.Popen, subprocess.run


def to_python(text):
    """What a script printed, as the Python version writes it."""
    if not isinstance(text, str) or ".mjs" not in text:
        return text
    text = re.sub(r"\bnode( +[\"']?[^\s\"'`|;]*?[\w>]+)\.mjs\b", r"python3\1.py", text)
    return re.sub(r"\.mjs\b", ".py", text)


def installer(args):
    """install.mjs, told to install the Python scripts: the installer's tests look at those. What it does with the Node.js ones
    has tests of its own (test_install.py, NodeVersion)."""
    ask = args[2:]
    return ask + ["--runtime", "python"] if ask and ask[0] == "install" and "--runtime" not in ask else ask


def command(args):
    """`python3 x.py ...` as `node x.mjs ...` when x.py is not there and x.mjs is."""
    if isinstance(args, (list, tuple)) and len(args) > 1 and args[0] == sys.executable and os.path.basename(args[1]) == "install.py" \
            and os.path.isfile(args[1][:-3] + ".mjs"):
        return [NODE, args[1][:-3] + ".mjs", *installer(list(args))]
    if isinstance(args, (list, tuple)) and len(args) > 1 and args[0] == sys.executable and isinstance(args[1], str):
        path = re.sub(r"\.py$", ".mjs", args[1])
        if os.path.islink(args[1]) and not os.path.exists(args[1]):      # a link a test made to a script that is .mjs here
            os.replace(args[1], path)
            to = re.sub(r"\.py$", ".mjs", os.readlink(path))
            os.remove(path)
            os.symlink(to, path)
        if path.endswith(".mjs") and not (path != args[1] and os.path.lexists(args[1])):
            return [NODE, path, *args[2:]]
    return args


class Popen(RealPopen):
    def __init__(self, args, *rest, **kw):
        cmd, stdin = command(args), kw.get("stdin")
        if isinstance(args, list) and args[:2] == [sys.executable, "-"] and str(getattr(stdin, "name", "")).endswith("install.py"):
            kw["stdin"] = open(stdin.name[:-3] + ".mjs", "rb")      # the installer piped into its interpreter
            cmd = [NODE, "-", *installer(args)]
        if cmd is not args and kw.get("cwd") and not os.path.isabs(cmd[1]) and os.path.lexists(os.path.join(kw["cwd"], args[1])):
            cmd = args                              # a relative path is looked for where the command runs
        super().__init__(cmd, *rest, **kw)


def run(*args, **kw):
    if isinstance(kw.get("input"), str) and args and command(args[0]) is not args[0]:
        kw["input"] = for_node(kw["input"], node_scripts())      # what Claude Code would send in a project with the Node.js scripts
    p = real_run(*args, **kw)
    if command(p.args) is not p.args or "node" in str(p.args):
        p.stdout, p.stderr = to_python(p.stdout), to_python(p.stderr)
    return p


# ---- `import some_script`: its functions and values, asked of a Node process -------------------------------------
class Bridge:
    proc = None

    @classmethod
    def ask(cls, **what):
        if cls.proc is None:
            cls.proc = RealPopen([NODE, os.path.join(HERE, "on_node.mjs")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
        cls.proc.stdin.write(json.dumps({**{k: v for k, v in what.items() if k != "live"}, "cwd": os.getcwd()}) + "\n")
        cls.proc.stdin.flush()
        line = cls.proc.stdout.readline()
        if not line:
            raise RuntimeError("the Node process ended")
        got = json.loads(line)
        if "error" in got:
            kind = getattr(__import__("builtins"), got["error"], RuntimeError)
            raise kind(to_python(got["text"]))
        sys.stdout.write(to_python(got["printed"]))
        for mine, now in zip(what.get("live", []), got.get("args", [])):       # what the script put into a set, list or dict of ours
            if isinstance(mine, (set, list, dict)):
                now = unpack(now)
                mine.clear()
                (mine.extend if isinstance(mine, list) else mine.update)(now)
        return unpack(got["value"])


MISSING = object()                               # an argument that keeps its default


def pack(x):
    if x is MISSING:
        return {"missing": 0}
    if x is None or isinstance(x, (bool, str)) or type(x) is int:
        return x
    if isinstance(x, float):
        return {"float": x}
    if isinstance(x, dict):
        return {"dict": [[pack(k), pack(v)] for k, v in x.items()]}
    for kind in (tuple, list, set, frozenset):
        if isinstance(x, kind):
            return {{"frozenset": "set"}.get(kind.__name__, kind.__name__): [pack(v) for v in x]}
    raise TypeError(f"{type(x).__name__} cannot be handed to a Node script")


def unpack(x):
    if not isinstance(x, dict):
        return x
    (kind, v), = x.items()
    return {"float": float, "dict": lambda v: {unpack(a): unpack(b) for a, b in v}, "tuple": lambda v: tuple(map(unpack, v)),
            "list": lambda v: list(map(unpack, v)), "set": lambda v: set(map(unpack, v))}[kind](v)


class Script:
    """Stands in for an imported script."""
    def __init__(self, path):
        self._path, self.__file__ = path, path
        self._names = Bridge.ask(file=path, op="names")
        src = os.path.join(os.path.dirname(HERE), "framework", ".claude", path.replace(os.sep, "/").partition("/.claude/")[2])
        with open(src[:-4] + ".py", encoding="utf-8") as f:
            self._params = {n.name: [a.arg for a in n.args.args] for n in ast.parse(f.read()).body if isinstance(n, ast.FunctionDef)}

    def __getattr__(self, name):
        if name.startswith("__") or name not in self._names:
            raise AttributeError(name)
        if self._names[name] != "function":
            return Bridge.ask(file=self._path, op="value", name=name)

        def call(*args, **kw):
            at = {self._params[name].index(k): v for k, v in kw.items()}
            args = [at.get(i, args[i] if i < len(args) else MISSING) for i in range(max([len(args), *(i + 1 for i in at)]))]
            return Bridge.ask(file=self._path, op="call", name=name, args=[pack(a) for a in args], live=args)
        return call


class Finder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, name, path=None, target=None):
        for d in sys.path:
            p = os.path.join(d, name + ".mjs")
            if os.path.isfile(p) and not os.path.isfile(p[:-4] + ".py"):
                return importlib.util.spec_from_loader(name, self, origin=os.path.normpath(p))

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        sys.modules[module.__name__] = Script(module.__spec__.origin)


def main():
    subprocess.Popen, subprocess.run = Popen, run
    sys.meta_path.append(Finder())
    sys.argv = sys.argv[1:]
    sys.path[0] = os.path.dirname(os.path.abspath(sys.argv[0]))
    runpy.run_path(sys.argv[0], run_name="__main__")


if __name__ == "__main__":
    main()
