#!/usr/bin/env python3
"""Write the Node.js version of the framework's scripts from the Python ones.

  python3 tools/to_node.py            # rewrite node/ and install.mjs from framework/**/*.py and install.py
  python3 tools/to_node.py --check    # exit 1 when they are not what the Python scripts give
  python3 tools/to_node.py --only WORD  # only the scripts whose path holds WORD (while working on one)

The Python scripts are the source. Each `x.py` becomes `x.mjs` at the same place under node/, with the same names, comments and
output. What a script needs of Python itself (dicts, regular expressions, argparse, ...) is in tools/node/aidlc_rt.mjs, written by
hand and copied beside the shared scripts. The guard hook and the installer run on their own, so they carry their own copy of it.

It converts the part of Python the scripts use and stops, naming the file and line, at anything else. Standard library only.
"""
import argparse, ast, builtins, glob, io, json, os, re, sys, tokenize

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from install import ALSO_OURS, for_node  # noqa: E402  the installer says the framework's texts the same way
SRC, OUT = os.path.join(ROOT, "framework"), os.path.join(ROOT, "node")
RT = os.path.join(ROOT, "tools", "node", "aidlc_rt.mjs")
RT_AT = ".claude/skills/aidlc-workflow-status/scripts/aidlc_rt.mjs"
ALONE = (".claude/hooks/aidlc_guard.py", "install.py")   # carry the library inside

RESERVED = set("""arguments await break case catch class const continue debugger default delete do else enum eval export extends false
finally for function if implements import in instanceof interface let new null package private protected public return static super
switch this throw true try typeof undefined var void while with yield Array Object String Number Boolean Symbol Error Map Set JSON
Math process Buffer""".split())
STDLIB = {"argparse", "ast", "collections", "colorsys", "concurrent", "copy", "csv", "datetime", "filecmp", "fnmatch", "functools", "glob",
          "hashlib", "html", "http", "io", "itertools", "json", "os", "re", "shlex", "shutil", "sqlite3", "statistics", "subprocess", "sys",
          "tarfile", "tempfile", "time", "tomllib", "urllib", "yaml", "importlib"}
# Methods of Python's own types. They are called as $.name(object, ...), which looks at what the object is.
METHODS = set("""add append capitalize clear copy count decode discard elements encode endswith extend find findall finditer format
fullmatch get index insert intersection isalnum isalpha isascii isdigit islower issubset isspace isupper items join keys lower lstrip
match most_common partition pop remove removeprefix removesuffix replace reverse rfind rpartition rsplit rstrip search setdefault sort
split splitlines startswith strip sub symmetric_difference title translate union update upper values zfill difference popitem""".split())
STR_METHODS = {"capitalize", "format", "join", "lower", "lstrip", "removeprefix", "removesuffix", "replace", "rstrip", "strip", "title",
               "upper", "zfill"}
BOOL_METHODS = {"endswith", "startswith", "isalnum", "isalpha", "isascii", "isdigit", "islower", "isspace", "isupper", "issubset"}
ERRORS = {n for n in dir(builtins) if isinstance(getattr(builtins, n), type) and issubclass(getattr(builtins, n), BaseException)}
BINOPS = {ast.Add: "plus", ast.Sub: "minus", ast.Mult: "times", ast.Div: "over", ast.FloorDiv: "floordiv", ast.Mod: "mod", ast.Pow: "pow",
          ast.BitOr: "bitor", ast.BitAnd: "bitand", ast.BitXor: "bitxor"}
FUNCS = (ast.FunctionDef, ast.Lambda)
COMPS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


class Unsupported(Exception):
    pass


def js_name(n):
    return n + "_" if n in RESERVED or n == "$" else n


def scripts():
    """The Python files a project gets, as paths relative to framework/."""
    found = glob.glob(os.path.join(SRC, ".claude", "**", "*.py"), recursive=True)
    return sorted(os.path.relpath(p, SRC).replace(os.sep, "/") for p in found if "/tests/" not in p.replace(os.sep, "/"))


class Module:
    """What other modules need to know of one script: its functions' parameters and its classes."""
    def __init__(self, path, rel):
        self.rel, self.name = rel, os.path.basename(rel)[:-3]
        with open(path, encoding="utf-8") as f:
            self.text = f.read()
        self.tree = ast.parse(self.text, rel)
        self.sigs, self.classes = {}, {}
        for n in ast.walk(self.tree):
            if isinstance(n, ast.ClassDef):
                self.classes[n.name] = {m.name: m.args for m in n.body if isinstance(m, ast.FunctionDef)}
        methods = {id(m) for c in ast.walk(self.tree) if isinstance(c, ast.ClassDef) for m in c.body}
        for n in ast.walk(self.tree):
            if isinstance(n, ast.FunctionDef) and id(n) not in methods:
                self.sigs[n.name] = n.args
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Lambda) and isinstance(n.targets[0], ast.Name):
                self.sigs.setdefault(n.targets[0].id, n.value.args)


class Scope:
    def __init__(self, names, parent=None, types=None):
        self.names, self.parent, self.types = set(names), parent, types or {}

    def has(self, n):
        return n in self.names or bool(self.parent and self.parent.has(n))

    def type(self, n):
        return self.types.get(n, "any") if n in self.names else self.parent.type(n) if self.parent else "any"


def own_nodes(body):
    """Every node of a function's body, without going into the functions and classes defined in it."""
    todo = list(body)
    while todo:
        n = todo.pop(0)
        yield n
        if isinstance(n, FUNCS + (ast.ClassDef,)):
            if isinstance(n, ast.FunctionDef):
                todo[:0] = n.args.defaults + n.decorator_list
            continue
        todo[:0] = list(ast.iter_child_nodes(n))


def target_names(t):
    return [n.id for n in ast.walk(t) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)]


def bound(body):
    """{name: [nodes that bind it]} in one function, comprehension variables aside."""
    out, comp = {}, set()
    for n in own_nodes(body):
        if isinstance(n, COMPS):
            comp |= {id(x) for g in n.generators for x in ast.walk(g.target)}
    for n in own_nodes(body):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and id(n) not in comp:
            out.setdefault(n.id, []).append(n)
        elif isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            out.setdefault(n.name, []).append(n)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            out.setdefault(n.name, []).append(n)
    return out


class Convert:
    def __init__(self, mod, mods, alone=False):
        self.mod, self.mods, self.alone, self.names = mod, mods, alone, set(mods) | ALSO_OURS
        self.aliases, self.direct, self.std, self.used_file = {}, {}, set(), False
        self.lines, self.pad, self.deep, self.temps, self.classdef, self.raw = [], 0, 0, 0, None, False
        self.comments = self.read_comments()
        self.scope = Scope([])

    # ---- small things
    def bad(self, node, why):
        raise Unsupported(f"{self.mod.rel}:{getattr(node, 'lineno', '?')}: {why}")

    def read_comments(self):
        """[(line, text, does it stand on its own line?)]"""
        out, src = [], self.mod.text.splitlines()
        for t in tokenize.generate_tokens(io.StringIO(self.mod.text).readline):
            if t.type == tokenize.COMMENT and not (t.start[0] == 1 and t.string.startswith("#!")) and "noqa" not in t.string:
                out.append((t.start[0], t.string.lstrip("#").strip(), src[t.start[0] - 1].lstrip().startswith("#")))
        return out

    def emit(self, text):
        self.lines.append("  " * self.pad + text if text else "")

    def comments_before(self, line):
        while self.comments and self.comments[0][0] < line:
            self.emit(("// " + for_node(self.comments.pop(0)[1], self.names)).rstrip())

    def comment_on(self, node):
        """The comment at the end of a statement's last line."""
        if self.comments and self.comments[0][0] == node.end_lineno and not self.comments[0][2]:
            return "  // " + for_node(self.comments.pop(0)[1], self.names)
        return ""

    def temp(self):
        self.temps += 1
        return f"$${self.temps}"

    def string(self, s):
        s = s if self.raw else for_node(s, self.names)
        if "\\" in s and "`" not in s and "${" not in s and not s.endswith("\\") and s.isprintable():
            return f"String.raw`{s}`"
        if s.count("\n") > 2:
            return "`" + s.replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${") + "`"
        return json.dumps(s, ensure_ascii=False).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029").replace("\x7f", "\\x7f")

    # ---- types: only what makes the output shorter; "any" is always right
    def typ(self, n):
        if isinstance(n, ast.Constant):
            return {str: "str", bool: "bool", int: "int", type(None): "none"}.get(type(n.value), "any")
        if isinstance(n, ast.JoinedStr):
            return "str"
        if isinstance(n, ast.Compare) or isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            return "bool"
        if isinstance(n, (ast.List, ast.ListComp, ast.GeneratorExp)):
            return "list"
        if isinstance(n, (ast.Dict, ast.DictComp)):
            return "dict"
        if isinstance(n, (ast.Set, ast.SetComp)):
            return "set"
        if isinstance(n, ast.Name) and self.scope.has(n.id):
            return self.scope.type(n.id)
        if isinstance(n, ast.BoolOp):
            kinds = {self.typ(v) for v in n.values}
            return kinds.pop() if len(kinds) == 1 else "any"
        if isinstance(n, ast.IfExp):
            a, b = self.typ(n.body), self.typ(n.orelse)
            return a if a == b else "any"
        if isinstance(n, ast.BinOp):
            a, b = self.typ(n.left), self.typ(n.right)
            if isinstance(n.op, ast.Add) and "str" in (a, b):
                return "str"
            if isinstance(n.op, (ast.Add, ast.Sub, ast.Mult)) and a == b == "int":
                return "int"
            if isinstance(n.op, ast.Mult) and "str" in (a, b):
                return "str"
            return "list" if isinstance(n.op, ast.Add) and "list" in (a, b) else "any"
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Name) and not self.scope.has(f.id):
                return {"len": "int", "str": "str", "bool": "bool", "any": "bool", "all": "bool", "isinstance": "bool", "sorted": "list",
                        "list": "list", "set": "set", "dict": "dict", "repr": "str"}.get(f.id, "any")
            if isinstance(f, ast.Attribute):
                full = self.dotted(f)
                if full:
                    return {"os.path.join": "str", "os.path.dirname": "str", "os.path.basename": "str", "os.path.abspath": "str",
                            "os.path.normpath": "str", "os.path.relpath": "str", "os.path.realpath": "str", "os.path.exists": "bool",
                            "os.path.isfile": "bool", "os.path.isdir": "bool", "re.sub": "str", "json.dumps": "str", "os.getcwd": "str",
                            "re.findall": "list", "re.split": "list", "glob.glob": "list", "re.escape": "str"}.get(full, "any")
                if f.attr in STR_METHODS:
                    return "str"
                if f.attr in BOOL_METHODS:
                    return "bool"
                if f.attr in ("splitlines", "findall") or f.attr in ("split", "rsplit"):
                    return "list"
        return "any"

    def local_types(self, body, names, params):
        """The type of each local whose every assignment has the same one."""
        types = {}
        for _ in range(2):
            seen = {}
            for n in own_nodes(body):
                if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                    seen.setdefault(n.targets[0].id, set()).add(self.typ(n.value))
                elif isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Tuple) and isinstance(n.value, ast.Tuple) \
                        and len(n.targets[0].elts) == len(n.value.elts):
                    for t, v in zip(n.targets[0].elts, n.value.elts):
                        for name in target_names(t):
                            seen.setdefault(name, set()).add(self.typ(v) if isinstance(t, ast.Name) else "any")
                elif isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name):
                    t = self.typ(n.value)
                    seen.setdefault(n.target.id, set()).add(t if isinstance(n.op, (ast.Add, ast.Sub)) else "any")
                elif isinstance(n, (ast.Assign, ast.For, ast.withitem, ast.NamedExpr, ast.AnnAssign)):
                    targets = n.targets if isinstance(n, ast.Assign) else [n.optional_vars] if isinstance(n, ast.withitem) else [n.target]
                    for t in targets:
                        for name in target_names(t) if t is not None else []:
                            seen.setdefault(name, set()).add("any")
                elif isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.ExceptHandler)) and n.name:
                    seen.setdefault(n.name, set()).add("any")
            types = {k: next(iter(v)) for k, v in seen.items() if len(v) == 1 and k in names and k not in params and v != {"none"}}
            self.scope.types = types
        return types

    # ---- expressions
    def cond(self, n):
        """An expression where only true or false matters."""
        if isinstance(n, ast.BoolOp):
            op = " && " if isinstance(n.op, ast.And) else " || "
            return op.join(f"({self.cond(v)})" if isinstance(v, (ast.BoolOp, ast.IfExp, ast.NamedExpr)) else self.cond(v) for v in n.values)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            inner = self.cond(n.operand)
            return f"!{inner}" if re.fullmatch(r"[\w$.]+(\(.*\))?", inner) and self.closed(inner) else f"!({inner})"
        t, e = self.typ(n), self.expr(n)
        if t in ("bool", "str", "int"):
            return e
        if t == "list":
            return f"{e}.length > 0" if isinstance(n, ast.Name) else f"$.T({e})"
        return f"$.T({e})"

    @staticmethod
    def closed(text):
        """Is this one call or name, so `!` in front applies to all of it?"""
        depth = 0
        for i, c in enumerate(text):
            depth += (c == "(") - (c == ")")
            if c == ")" and depth == 0 and i < len(text) - 1:
                return False
        return True

    def name(self, n):
        i = n.id
        if self.scope.has(i):
            return "self" if i == "self" else js_name(i)
        if i in self.direct:
            return self.direct[i]
        if i == "__file__":
            self.used_file = True
            return "__file__"
        if i == "__doc__":
            return "__doc__"
        if self.aliases.get(i) in STDLIB:
            self.std.add(self.aliases[i])
            return self.aliases[i]
        if i in ERRORS or hasattr(builtins, i):
            return f"$.{js_name(i)}"
        self.bad(n, f"name '{i}' is not defined")

    def dotted(self, n):
        """`os.path.join` for an attribute of a standard module, else ""."""
        parts = []
        while isinstance(n, ast.Attribute):
            parts.append(n.attr)
            n = n.value
        if isinstance(n, ast.Name) and self.aliases.get(n.id) in STDLIB | {"urllib.parse"} and not self.local(n.id):
            full = ".".join([self.aliases[n.id]] + parts[::-1])
            return "" if full.startswith(("os.environ.", "sys.argv.", "sys.path.")) else full
        return ""

    def local(self, name):
        s = self.scope
        while s.parent:
            if name in s.names:
                return True
            s = s.parent
        return False

    def our_module(self, n):
        """The project module a name stands for."""
        return self.mods.get(self.aliases.get(n.id)) if isinstance(n, ast.Name) and not self.local(n.id) else None

    def expr(self, n):
        m = getattr(self, "e_" + type(n).__name__, None)
        if not m:
            self.bad(n, f"{type(n).__name__} is not converted")
        return m(n)

    def e_Name(self, n):
        return self.name(n)

    def e_Constant(self, n):
        v = n.value
        if v is None or v is True or v is False:
            return {None: "null", True: "true", False: "false"}[v]
        if isinstance(v, str):
            return self.string(v)
        if isinstance(v, bytes):
            return f"$.bytes({json.dumps(v.decode('latin-1'))})"
        if isinstance(v, float):
            return f"$.float({v!r})" if v == int(v) else repr(v)
        if isinstance(v, int):
            return str(v)
        self.bad(n, "unknown constant")

    def e_JoinedStr(self, n):
        out = ""
        for v in n.values:
            if isinstance(v, ast.Constant):
                out += for_node(v.value, self.names).replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${").replace("\x1e", "\\x1e").replace("\x1f", "\\x1f").replace("\r", "\\r")
            else:
                e = self.expr(v.value)
                if v.conversion == 114:
                    e = f"$.repr({e})"
                if v.format_spec:
                    spec = self.e_JoinedStr(v.format_spec)
                    out += f"${{$.fmt({e}, {spec if '${' in spec else json.dumps(spec[1:-1])})}}"
                else:
                    out += f"${{{e}}}" if self.typ(v.value) == "str" or v.conversion == 114 else f"${{$.str({e})}}"
        # one-line strings read better with \n written out
        return "`" + (for_node(out, self.names) if out.count("\n") > 3 else for_node(out, self.names).replace("\n", "\\n")) + "`"

    def laid_out(self, n, nodes, texts, edge=""):
        """The parts of a literal, on the lines they have in the source, each with its comment."""
        if n.end_lineno == n.lineno or not nodes or nodes[-1].lineno == n.lineno:
            return edge + ", ".join(t() for t in texts) + edge
        self.deep += 1
        pad, out, at = "\n" + "  " * (self.pad + self.deep), "", None
        for x, t in zip(nodes, texts):
            if x.lineno != at:
                if at is not None:
                    out += self.comment_at(at)
                while self.comments and self.comments[0][0] < x.lineno and self.comments[0][0] >= n.lineno:
                    out += pad + "// " + for_node(self.comments.pop(0)[1], self.names)
                out += pad
                at = x.lineno
            else:
                out += " "
            out += t() + ","
            at = max(at, x.end_lineno) if x.end_lineno != x.lineno else at
        if at != n.end_lineno:
            out += self.comment_at(at)
        self.deep -= 1
        return out + "\n" + "  " * (self.pad + self.deep)

    def comment_at(self, line):
        if self.comments and self.comments[0][0] == line and not self.comments[0][2]:
            return "  // " + for_node(self.comments.pop(0)[1], self.names)
        return ""

    def items(self, elts, of=None):
        one = lambda e: f"...$.arr({self.expr(e.value)})" if isinstance(e, ast.Starred) else self.expr(e)
        if of is not None:
            return self.laid_out(of, elts, [lambda e=e: one(e) for e in elts])
        return ", ".join(one(e) for e in elts)

    def e_List(self, n):
        return f"[{self.items(n.elts, n)}]"

    def e_Tuple(self, n):
        return f"$.tuple([{self.items(n.elts, n)}])"

    def e_Set(self, n):
        return f"$.set([{self.items(n.elts, n)}])"

    def e_Dict(self, n):
        plain = all(isinstance(k, ast.Constant) and isinstance(k.value, str) and not k.value.isdigit() for k in n.keys)
        if plain:
            key = lambda k: k if re.fullmatch(r"[A-Za-z_]\w*", k) else self.string(k)
            parts = [lambda k=k, v=v: f"{key(k.value)}: {self.expr(v)}" for k, v in zip(n.keys, n.values)]
            return "$.dict({" + self.laid_out(n, n.keys, parts, " ") + "})" if n.keys else "$.dict()"
        parts = [lambda k=k, v=v: f"...$.items({self.expr(v)})" if k is None else f"[{self.expr(k)}, {self.expr(v)}]" for k, v in zip(n.keys, n.values)]
        return f"$.dict([{self.laid_out(n, [k or v for k, v in zip(n.keys, n.values)], parts)}])"

    def e_BoolOp(self, n):
        vals = list(n.values)
        if all(self.typ(v) == "bool" for v in vals):
            return "(" + self.cond(n) + ")"
        op, out = ("and" if isinstance(n.op, ast.And) else "or"), self.expr(vals[-1])
        for v in reversed(vals[:-1]):
            e = self.expr(v)
            if self.typ(v) in ("str", "bool", "int"):
                out = f"({e} {'&&' if op == 'and' else '||'} {out})"
            else:
                out = f"$.{op}({e}, () => {self.body_of(out)})"
        return out

    @staticmethod
    def body_of(e):
        return f"({e})" if e.startswith("{") else e

    def e_UnaryOp(self, n):
        if isinstance(n.op, ast.Not):
            return self.cond(n)
        if isinstance(n.op, ast.USub):
            return f"-{n.operand.value}" if isinstance(n.operand, ast.Constant) and isinstance(n.operand.value, int) else f"$.neg({self.expr(n.operand)})"
        self.bad(n, "unknown unary operator")

    def e_BinOp(self, n):
        a, b, op = self.expr(n.left), self.expr(n.right), type(n.op)
        ta, tb = self.typ(n.left), self.typ(n.right)
        if op is ast.Add and ta == tb == "str" or op in (ast.Add, ast.Sub, ast.Mult) and ta == tb == "int":
            sign = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*"}[op]
            return f"({a} {sign} {b})"
        if op not in BINOPS:
            self.bad(n, "unknown operator")
        return f"$.{BINOPS[op]}({a}, {b})"

    def e_Compare(self, n):
        left, parts, names = n.left, [], []
        for i, (op, right) in enumerate(zip(n.ops, n.comparators)):
            l, r = (names[-1] if names else self.expr(left)), self.expr(right)
            if i < len(n.ops) - 1 and not isinstance(right, (ast.Constant, ast.Name)):    # a middle term is worked out once
                t = self.temp()
                names.append(t)
                r = f"({t} = {r})"
                self.hoist.add(t)
            elif i < len(n.ops) - 1:
                names.append(r)
            parts.append(self.compare(op, left if i == 0 else n.comparators[i - 1], right, l, r))
        return parts[0] if len(parts) == 1 else "(" + " && ".join(parts) + ")"

    def compare(self, op, ln, rn, l, r):
        tl, tr = self.typ(ln), self.typ(rn)
        if isinstance(op, (ast.Is, ast.IsNot)):
            eq = "==" if isinstance(op, ast.Is) else "!="
            return f"{l} {eq} null" if tr == "none" else f"{l} {eq}= {r}"
        if isinstance(op, (ast.Eq, ast.NotEq)):
            if tr == "none":
                return f"{l} {'==' if isinstance(op, ast.Eq) else '!='} null"
            if "str" in (tl, tr) or tl == tr == "int":
                return f"{l} {'===' if isinstance(op, ast.Eq) else '!=='} {r}"
            return f"{'' if isinstance(op, ast.Eq) else '!'}$.eq({l}, {r})"
        if isinstance(op, (ast.In, ast.NotIn)):
            return f"{'' if isinstance(op, ast.In) else '!'}$.in_({l}, {r})"
        sign = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}[type(op)]
        if tl == tr == "int":
            return f"{l} {sign} {r}"
        return f"$.{ {'<': 'lt', '<=': 'le', '>': 'gt', '>=': 'ge'}[sign] }({l}, {r})"

    def e_IfExp(self, n):
        return f"({self.cond(n.test)} ? {self.expr(n.body)} : {self.expr(n.orelse)})"

    def e_NamedExpr(self, n):
        return f"({js_name(n.target.id)} = {self.expr(n.value)})"

    def e_Starred(self, n):
        return f"...$.arr({self.expr(n.value)})"

    def e_Attribute(self, n):
        full = self.dotted(n)
        if full:
            root = full.split(".")[0]
            self.std.add(root)
            return ".".join([root] + [js_name(p) if p in ("default",) else p for p in full.split(".")[1:]])
        if self.our_module(n.value):
            return f"{js_name(n.value.id)}.{js_name(n.attr)}"
        if isinstance(n.value, ast.Name) and n.value.id == "str" and not self.scope.has("str"):
            return f"((s) => $.{n.attr}(s))"
        if any(n.attr in c for m in self.mods.values() for c in m.classes.values()):        # a method as a value keeps its object
            return f"$.bound({self.expr(n.value)}, \"{n.attr}\")"
        if n.attr in METHODS:
            return f"$.method({self.expr(n.value)}, \"{n.attr}\")"
        return f"{self.expr(n.value)}.{n.attr if n.attr not in ('constructor',) else n.attr + '_'}"

    def e_Subscript(self, n):
        if ast.unparse(n) == "sys.modules[__name__]":
            return "$$this"
        v = self.expr(n.value)
        if isinstance(n.slice, ast.Slice):
            s = n.slice
            args = [self.expr(x) if x is not None else "null" for x in (s.lower, s.upper, s.step)]
            while args and args[-1] == "null":
                args.pop()
            return f"$.slice({', '.join([v] + args)})"
        return f"$.at({v}, {self.expr(n.slice)})"

    def params(self, a, node):
        """(JS parameter list, first lines of the body)"""
        out, head, names = [], [], [x.arg for x in a.posonlyargs + a.args]
        gap = len(names) - len(a.defaults)
        for i, p in enumerate(names):
            if i >= gap:
                d = a.defaults[i - gap]
                if isinstance(d, ast.Name) and d.id == p:
                    self.bad(node, f"the default of {p} is itself")
                out.append(f"{js_name(p)} = {self.expr(d)}")
            else:
                out.append(js_name(p))
        if a.vararg or a.kwonlyargs or a.kwarg:
            rest = js_name(a.vararg.arg) if a.vararg else self.temp()
            out.append(f"...{rest}")
            if a.kwonlyargs or a.kwarg:
                kw = self.temp()
                head.append(f"const {kw} = $.kwargs({rest});")
                for p, d in zip(a.kwonlyargs, a.kw_defaults):
                    head.append(f"const {js_name(p.arg)} = {kw}.{p.arg} === undefined ? {self.expr(d) if d is not None else 'null'} : {kw}.{p.arg};")
                if a.kwarg:
                    head.append(f"const {js_name(a.kwarg.arg)} = $.dict(Object.entries({kw}));")
        return ", ".join(out), head

    @staticmethod
    def param_names(a):
        return [x.arg for x in a.posonlyargs + a.args + a.kwonlyargs] + [x.arg for x in (a.vararg, a.kwarg) if x]

    def e_Lambda(self, n):
        same = [p.arg for p, d in zip(n.args.args[len(n.args.args) - len(n.args.defaults):], n.args.defaults) if isinstance(d, ast.Name) and d.id == p.arg]
        if same:                                  # lambda x=x: ... keeps today's x
            outer = self.scope
            old = [js_name(p) for p in same]
            keep = [f"{o}$0" for o in old]
            args = [js_name(p.arg) + (f" = {js_name(p.arg)}$0" if p.arg in same else "") for p in n.args.args]
            self.scope = Scope(self.param_names(n.args), outer)
            body = self.body_of(self.expr(n.body))
            self.scope = outer
            return f"((({', '.join(keep)}) => ({', '.join(args)}) => {body})({', '.join(old)}))"
        ps, head = self.params(n.args, n)
        self.scope = Scope(self.param_names(n.args), self.scope)
        body = self.body_of(self.expr(n.body))
        self.scope = self.scope.parent
        if head:
            self.bad(n, "a lambda with keyword-only parameters")
        return f"({ps}) => {body}"

    # comprehensions
    def comp_target(self, t):
        return self.pattern(t, [])

    def comp(self, gens, elt, how="map", first=None):
        """The items of a comprehension as a JS array expression; elt() gives the element's code inside its scope."""
        g, rest = gens[0], gens[1:]
        src = self.expr(g.iter)
        self.scope = Scope(target_names(g.target), self.scope)
        p = self.comp_target(g.target)
        arrow = f"({p}) => "
        out = src if self.typ(g.iter) == "list" else f"$.arr({src})"
        tests = " && ".join(f"({self.cond(c)})" if isinstance(c, (ast.BoolOp, ast.IfExp, ast.NamedExpr)) and len(g.ifs) > 1 else self.cond(c) for c in g.ifs)
        if how in ("some", "every"):
            e = self.comp(rest, elt, how) if rest else elt()
            if rest:
                body = (f"({tests}) && {e}" if how == "some" else f"!({tests}) || {e}") if tests else e
            else:
                body = (f"({tests}) && ({e})" if how == "some" else f"!({tests}) || ({e})") if tests else e
            out += f".{how}({arrow}{self.body_of(body)})"
        elif any(isinstance(x, ast.NamedExpr) for c in g.ifs for x in ast.walk(c)):      # the test sets a name that the item reads
            out += f".flatMap({arrow}({tests}) ? {self.comp(rest, elt) if rest else '[' + elt() + ']'} : [])"
        else:
            if tests:
                out += f".filter({arrow}{self.body_of(tests)})"
            if rest:
                out += f".flatMap({arrow}{self.comp(rest, elt)})"
            else:
                e = elt()
                if e != p or p.startswith("["):
                    out += f".map({arrow}{self.body_of(e)})"
                elif not tests:
                    out = f"$.list({src})"
        self.scope = self.scope.parent
        return out

    def e_ListComp(self, n):
        return self.comp(n.generators, lambda: self.expr(n.elt))

    e_GeneratorExp = e_ListComp

    def e_SetComp(self, n):
        return f"$.set({self.e_ListComp(n)})"

    def e_DictComp(self, n):
        return f"$.dict({self.comp(n.generators, lambda: f'[{self.expr(n.key)}, {self.expr(n.value)}]')})"

    # calls
    def kwobj(self, keywords):
        parts = [f"...$.kwobj({self.expr(k.value)})" if k.arg is None else f"{k.arg}: {self.expr(k.value)}" for k in keywords]
        return "{ " + ", ".join(parts) + " }"

    def with_sig(self, n, sig, skip_self=False):
        """The arguments of a call to one of our own functions, keywords put in their places."""
        args = [self.expr(a) for a in n.args]
        if not n.keywords:
            return ", ".join(args)
        names = [p.arg for p in sig.posonlyargs + sig.args][1 if skip_self else 0:]
        extra, at = [], {}
        for k in n.keywords:
            if k.arg in names:
                at[names.index(k.arg)] = self.expr(k.value)
            elif k.arg is None or sig.kwarg or k.arg in [p.arg for p in sig.kwonlyargs]:
                extra.append(k)
            else:
                self.bad(n, f"no parameter '{k.arg}'")
        if at:
            if any(isinstance(a, ast.Starred) for a in n.args):
                if extra:
                    self.bad(n, "keywords after *args")
                return f"...$.place([{', '.join(args)}], {{ {', '.join(f'{i}: {v}' for i, v in sorted(at.items()))} }})"
            for i in range(len(args), max(at) + 1):
                args.append(at.get(i, "undefined"))
        if extra:
            if any(i >= len(args) for i in range(len(names))) and not sig.vararg:
                args += ["undefined"] * (len(names) - len(args))
            args.append(self.kwobj(extra))
        return ", ".join(args)

    def plain_args(self, n):
        args = [self.expr(a) for a in n.args]
        if n.keywords:
            args.append(self.kwobj(n.keywords))
        return ", ".join(args)

    def class_sig(self, attr):
        """The parameters of the one method of our own classes with this name."""
        found = [c[attr] for m in self.mods.values() for c in m.classes.values() if attr in c]
        return found[0] if found else None

    def e_Call(self, n):
        f = n.func
        if isinstance(f, ast.Name):
            return self.call_name(n, f)
        if isinstance(f, ast.Attribute):
            return self.call_attr(n, f)
        return f"({self.expr(f)})({self.plain_args(n)})"

    def call_name(self, n, f):
        i = f.id
        if i in self.mod.classes and (self.scope.has(i)):
            sig = self.mod.classes[i].get("__init__")
            return f"new {js_name(i)}({self.with_sig(n, sig, True) if sig else self.plain_args(n)})"
        if self.scope.has(i):
            sig = self.mod.sigs.get(i)
            return f"{js_name(i)}({self.with_sig(n, sig) if sig else self.plain_args(n)})"
        if i in self.direct:
            mod, _, name = self.from_ours.get(i, (None, None, None))
            return f"{self.direct[i]}({self.with_sig(n, self.mods[mod].sigs[name]) if mod else self.plain_args(n)})"
        if i in ERRORS:
            return f"new $.{i}({self.plain_args(n)})"
        one = n.args[0] if len(n.args) == 1 and not n.keywords else None
        if i in ("any", "all") and isinstance(one, (ast.GeneratorExp, ast.ListComp)):
            return self.comp(one.generators, lambda: self.cond(one.elt), "some" if i == "any" else "every")
        if i == "next" and isinstance(n.args[0], ast.GeneratorExp) and len(n.args[0].generators) == 1:
            g = n.args[0].generators[0]
            src = self.expr(g.iter)
            self.scope = Scope(target_names(g.target), self.scope)
            p = self.comp_target(g.target)
            test = " && ".join(f"({self.cond(c)})" for c in g.ifs) or "true"
            out = f"$.first({src}, ({p}) => {self.body_of(test)}, ({p}) => {self.body_of(self.expr(n.args[0].elt))}"
            self.scope = self.scope.parent
            return out + (f", {self.expr(n.args[1])})" if len(n.args) > 1 else ")")
        if i == "super":
            return "super"
        if not hasattr(builtins, i):
            self.bad(n, f"function '{i}' is not defined")
        return f"$.{js_name(i)}({self.plain_args(n)})"

    def call_attr(self, n, f):
        if ast.unparse(n) == "globals().get('__file__')":
            self.used_file = True
            return "__file__"
        if isinstance(f.value, ast.Call) and isinstance(f.value.func, ast.Name) and f.value.func.id == "super":
            return f"super({self.plain_args(n)})" if f.attr == "__init__" else f"super.{f.attr}({self.plain_args(n)})"
        mod = self.our_module(f.value)
        if mod:
            who = f"{js_name(f.value.id)}.{js_name(f.attr)}"
            if f.attr in mod.classes:
                sig = mod.classes[f.attr].get("__init__")
                return f"new {who}({self.with_sig(n, sig, True) if sig else ''})"
            sig = mod.sigs.get(f.attr)
            return f"{who}({self.with_sig(n, sig) if sig else self.plain_args(n)})"
        if self.dotted(f):
            full = self.e_Attribute(f)
            if full == "importlib.import_module":
                return f"{full}({self.plain_args(n)}, import.meta.url)"
            return f"{full}({self.plain_args(n)})"
        if isinstance(f.value, ast.Name) and f.value.id in ("str", "dict", "list", "set", "int", "float", "bytes") and not self.scope.has(f.value.id):
            if f.value.id == "dict" and f.attr == "fromkeys":
                return f"$.fromkeys({self.plain_args(n)})"
            return f"$.{f.attr}({self.plain_args(n)})"
        sig = self.class_sig(f.attr)
        args = self.with_sig(n, sig, True) if sig and n.keywords and (f.attr not in METHODS or f.attr == "add") else self.plain_args(n)
        obj = self.expr(f.value)
        if f.attr in METHODS and not (isinstance(f.value, ast.Name) and f.value.id == "self" and self.classdef and f.attr in self.mod.classes[self.classdef]):
            return f"$.{f.attr}({obj}{', ' if args else ''}{args})"
        return f"{obj}.{f.attr}({args})"

    # ---- statements
    def block(self, body):
        self.pad += 1
        for s in body:
            self.stmt(s)
        self.pad -= 1

    def stmt(self, s):
        self.comments_before(s.lineno)
        if self.only_imports(s):
            return
        m = getattr(self, "s_" + type(s).__name__, None)
        if not m:
            self.bad(s, f"{type(s).__name__} is not converted")
        m(s)

    def s_Expr(self, s):
        if isinstance(s.value, ast.Constant):
            return
        if isinstance(s.value, ast.Yield):
            self.emit(f"yield {self.expr(s.value.value)};" + self.comment_on(s))
        elif isinstance(s.value, ast.YieldFrom):
            self.emit(f"yield* {self.expr(s.value.value)};" + self.comment_on(s))
        else:
            self.line(self.expr(s.value), s)

    def line(self, text, s):
        self.emit(text + ";" + self.comment_on(s))

    def s_Pass(self, s):
        self.emit("// nothing to do" if not self.comment_on(s) else "")

    def s_Continue(self, s):
        self.line("continue", s)

    def s_Break(self, s):
        self.line("break", s)

    def s_Return(self, s):
        self.line("return" + (f" {self.expr(s.value)}" if s.value is not None else ""), s)

    def s_Assert(self, s):
        self.line(f"$.assert_({self.cond(s.test)})", s)

    def s_Raise(self, s):
        if s.exc is None:
            self.line("throw $$e", s)
        else:
            self.line(f"throw $.error({self.expr(s.exc)})", s)

    def s_Delete(self, s):
        for t in s.targets:
            self.line(f"$.del({self.expr(t.value)}, {self.expr(t.slice)})", s)

    def s_Import(self, s):
        pass                                      # gathered by imports(), and written at the top

    s_ImportFrom = s_Import

    def pattern(self, t, sets, seen=None):
        """A destructuring pattern. A target JS cannot write to directly goes through a temporary, set afterwards.
        JS takes a name once: for `_, x, _` the last one counts, as in Python, and the others become holes."""
        seen = set() if seen is None else seen
        if isinstance(t, ast.Name):
            again = t.id in seen
            seen.add(t.id)
            return "" if again else js_name(t.id)
        if isinstance(t, ast.Starred):
            return "..." + self.pattern(t.value, sets, seen)
        if isinstance(t, (ast.Tuple, ast.List)):
            return "[" + ", ".join([self.pattern(x, sets, seen) for x in reversed(t.elts)][::-1]) + "]"
        name = self.temp()
        self.hoist.add(name)
        sets.append((t, name))
        return name

    def store(self, t, value, s, decl=""):
        if isinstance(t, ast.Name):
            self.line(f"{decl}{js_name(t.id)} = {value}", s)
        elif isinstance(t, ast.Attribute):
            self.line(f"{self.expr(t.value)}.{t.attr} = {value}", s)
        elif isinstance(t, ast.Subscript) and isinstance(t.slice, ast.Slice):
            if t.slice.lower or t.slice.upper or t.slice.step:
                self.bad(t, "assignment to part of a list")
            self.line(f"$.refill({self.expr(t.value)}, {value})", s)
        elif isinstance(t, ast.Subscript):
            self.line(f"$.put({self.expr(t.value)}, {self.expr(t.slice)}, {value})", s)
        else:
            sets = []
            p = self.pattern(t, sets)
            self.line(f"{decl}{p} = {value}", s)
            for target, name in reversed(sets):          # the pattern was read from its end
                self.store(target, name, s)

    def unpacked(self, t, v):
        """The right-hand side of `a, b = v`."""
        if isinstance(v, (ast.Tuple, ast.List)) and not any(isinstance(e, ast.Starred) for e in v.elts) and len(v.elts) == len(t.elts):
            return "[" + ", ".join(self.expr(e) for e in v.elts) + "]"
        star = any(isinstance(e, ast.Starred) for e in t.elts)
        return f"$.unpack({self.expr(v)}, {len(t.elts) - star}{', true' if star else ''})"

    def s_Assign(self, s):
        decl = self.decls.get(id(s), "")
        only = getattr(s.targets[0], "id", "")
        if only == "RUNTIME":                     # in install.py: what the installer runs on
            return self.store(s.targets[0], '"node"', s, decl)
        self.raw = only == "NODE_WORDS"           # the list of words to change is not changed itself
        if len(s.targets) > 1:
            v = self.expr(s.value)
            if all(isinstance(t, ast.Name) for t in s.targets):
                return self.line(" = ".join(js_name(t.id) for t in s.targets) + f" = {v}", s)
            t = self.temp()
            self.emit(f"const {t} = {v};")
            for target in s.targets:
                self.store(target, t, s)
            return
        t = s.targets[0]
        if isinstance(t, (ast.Tuple, ast.List)):
            v = self.unpacked(t, s.value)
        else:
            v = self.expr(s.value)
        self.raw = False
        self.store(t, v, s, decl)

    def s_AnnAssign(self, s):
        self.store(s.target, self.expr(s.value), s, self.decls.get(id(s), ""))

    def s_AugAssign(self, s):
        op, v = type(s.op), self.expr(s.value)
        t = s.target
        now = self.expr(ast.copy_location(type(t)(**{**{k: getattr(t, k) for k in t._fields}, "ctx": ast.Load()}), t))
        if isinstance(t, ast.Name) and self.typ(t) == self.typ(s.value) and self.typ(t) in ("int", "str") and op in (ast.Add, ast.Sub):
            return self.line(f"{now} {'+' if op is ast.Add else '-'}= {v}", s)
        call = "iadd" if op is ast.Add else "ior" if op is ast.BitOr else "iand" if op is ast.BitAnd else "isub" if op is ast.Sub else BINOPS[op]
        self.store(t, f"$.{call}({now}, {v})", s)

    def s_If(self, s, word="if"):
        if isinstance(s.test, ast.Compare) and isinstance(s.test.left, ast.Name) and s.test.left.id == "__name__":
            self.emit("if ($.is_main(import.meta.url)) {")
            self.pad += 1
            self.emit("$.run(() => {")
            self.block(s.body)
            self.emit("});")
            self.pad -= 1
            return self.emit("}")
        self.emit(f"{word} ({self.cond(s.test)}) {{")
        self.block(s.body)
        if len(s.orelse) == 1 and isinstance(s.orelse[0], ast.If):
            self.comments_before(s.orelse[0].lineno)
            return self.s_If(s.orelse[0], "} else if")
        if s.orelse:
            self.emit("} else {")
            self.block(s.orelse)
        self.emit("}")

    def s_While(self, s):
        if s.orelse:
            self.bad(s, "while ... else")
        self.emit(f"while ({self.cond(s.test)}) {{")
        self.block(s.body)
        self.emit("}")

    def s_For(self, s):
        if s.orelse:
            self.bad(s, "for ... else")
        sets = []
        p = self.pattern(s.target, sets)
        decl = self.decls.get(id(s), "")
        self.emit(f"for ({decl}{p} of $.iter({self.expr(s.iter)})) {{")
        self.pad += 1
        for target, name in reversed(sets):          # the pattern was read from its end
            self.store(target, name, s)
        self.pad -= 1
        self.block(s.body)
        self.emit("}")

    def s_With(self, s):
        temps = []
        for item in s.items:
            t = self.temp()
            temps.append(t)
            self.emit(f"const {t} = {self.expr(item.context_expr)};")
            if item.optional_vars is not None:
                self.store(item.optional_vars, f"$.enter({t})", s)
            self.emit("try {")
            self.pad += 1
        self.pad -= 1
        self.block(s.body)
        for t in reversed(temps):
            self.emit("} finally {")
            self.emit(f"  $.exit({t});")
            self.emit("}")
            self.pad -= 1
        self.pad += 1

    def s_Try(self, s):
        self.emit("try {")
        flag = None
        if s.orelse:
            flag = self.temp()
            self.lines.insert(len(self.lines) - 1, "  " * self.pad + f"let {flag} = false;")
        self.block(s.body)
        if flag:
            self.emit(f"  {flag} = true;")
        if s.handlers:
            self.emit("} catch ($$e) {")
            self.pad += 1
            word = "if"
            for h in s.handlers:
                kinds = h.type.elts if isinstance(h.type, ast.Tuple) else [h.type] if h.type else []
                names = [self.expr(k) for k in kinds]
                self.emit(f"{word} ($.is_error($$e{''.join(', ' + k for k in names)})) {{")
                if h.name:
                    self.emit(f"  {js_name(h.name)} = $$e;")
                self.block(h.body)
                word = "} else if"
            self.emit("} else {")
            self.emit("  throw $$e;")
            self.emit("}")
            self.pad -= 1
        if s.finalbody:
            self.emit("} finally {")
            self.block(s.finalbody)
        self.emit("}")
        if flag:
            self.emit(f"if ({flag}) {{")
            self.block(s.orelse)
            self.emit("}")

    # functions and classes
    def declare(self, body, names, params, top):
        """Which statements may declare their names, and which names need a `let` at the start."""
        self.decls, hoisted = {}, []
        uses = {}
        for n in ast.walk(ast.Module(body=body, type_ignores=[])):
            if isinstance(n, ast.Name):
                uses.setdefault(n.id, []).append(n)
        loops = [n for n in own_nodes(body) if isinstance(n, ast.For)]
        inside = {id(l): {id(x) for x in ast.walk(l)} for l in loops}
        at_top = {id(s) for s in body}
        fixed = {}
        for name, nodes in names.items():
            if name in params:
                continue
            if any(isinstance(n, (ast.FunctionDef, ast.ClassDef)) for n in nodes):
                if len(nodes) == 1 and id(nodes[0]) in at_top:
                    continue
                hoisted.append(name)
                continue
            mine = [l for l in loops if name in target_names(l.target)]
            if mine and all(any(id(u) in inside[id(l)] for l in mine) for u in uses.get(name, [])) \
                    and all(any(id(b) in {id(x) for x in ast.walk(l.target)} for l in mine) for b in nodes):
                for l in mine:
                    fixed.setdefault(id(l), []).append(name)
                continue
            fixed.setdefault("rest", []).append(name)
        for l in loops:
            want = target_names(l.target)
            if want and set(fixed.get(id(l), [])) >= set(want) and all(isinstance(x, (ast.Name, ast.Tuple, ast.List, ast.expr_context)) for x in ast.walk(l.target)):
                self.decls[id(l)] = "const "
            else:
                hoisted += [n for n in fixed.get(id(l), []) if n not in hoisted]
        # `const x = ...` when the first time x is seen is a plain assignment at the function's own level
        order = {id(n): i for i, n in enumerate(own_nodes(body))}
        rest = fixed.get("rest", [])
        for s in body:
            if isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], (ast.Name, ast.Tuple)):
                t = s.targets[0]
                want = target_names(t)
                plain = all(isinstance(x, (ast.Name, ast.Tuple, ast.expr_context)) for x in ast.walk(t))
                own = {id(x) for x in ast.walk(s)}
                first = all(n in rest and n not in hoisted and all(order.get(id(b), 0) > order[id(s)] for b in names[n])
                            and not any(id(u) in own and isinstance(u.ctx, ast.Load) for u in uses.get(n, []))
                            and not any(order.get(id(u), order[id(s)]) < order[id(s)] for u in uses.get(n, [])) for n in want)
                if plain and want and first:
                    self.decls[id(s)] = "const " if all(len(names[n]) == 1 for n in want) else "let "
                    rest = [n for n in rest if n not in want]
        hoisted += [n for n in rest if n not in hoisted]
        return hoisted

    def function(self, s, head, method=False):
        """Write a function whose first line is `head(params) {`."""
        params = self.param_names(s.args)
        outer = (self.scope, self.decls, self.hoist, self.hoisted_defs)
        ps, first = self.params(s.args, s)
        if method:
            ps = ", ".join(ps.split(", ")[1:]) if ps != "self" else ""
        doc = ast.get_docstring(s)
        body = s.body[1:] if doc else s.body
        names = bound(body)
        self.scope = Scope(set(params) | set(names), self.scope)
        self.local_types(body, names, params)
        hoisted = self.declare(body, names, params, False)
        self.hoist = set()
        self.hoisted_defs = {n for n in hoisted if any(isinstance(x, ast.FunctionDef) for x in names[n])}
        if doc:
            text = for_node(doc, self.names).replace("*/", "* /").splitlines()
            for i, ln in enumerate(text):
                self.emit(("/** " if i == 0 else " *  ") .rstrip() + (" " + ln if ln else "") + (" */" if i == len(text) - 1 else ""))
        self.emit(f"{head}({ps}) {{")
        at = len(self.lines)
        self.pad += 1
        if method:
            self.emit("const self = this;")
            at += 1
        for ln in first:
            self.emit(ln)
        self.pad -= 1
        self.block(body)
        lets = [js_name(n) for n in hoisted] + sorted(self.hoist)
        if lets:
            self.lines.insert(at, "  " * (self.pad + 1) + f"let {', '.join(lets)};")
        self.emit("}")
        self.scope, self.decls, self.hoist, self.hoisted_defs = outer

    def s_FunctionDef(self, s):
        gen = any(isinstance(n, (ast.Yield, ast.YieldFrom)) for n in own_nodes(s.body))
        top = self.scope.parent is None
        ex = "export " if top and not self.alone else ""
        if s.decorator_list:
            d = s.decorator_list[0]
            if len(s.decorator_list) > 1 or not (isinstance(d, ast.Call) and ast.unparse(d.func) == "functools.lru_cache"):
                self.bad(s, "this decorator is not converted")
            n = len(self.lines)
            self.function(s, "function")
            i = next(i for i in range(n, len(self.lines)) if self.lines[i].lstrip().startswith("function("))
            self.lines[i] = self.lines[i].replace("function(", f"{ex}const {js_name(s.name)} = $.cached((", 1).replace(") {", ") => {", 1)
            self.lines[-1] += ");"
        elif s.name in self.hoisted_defs:
            self.function(s, f"{js_name(s.name)} = function{'*' if gen else ''} ")
            self.lines[-1] += ";"
        else:
            self.function(s, f"{ex}function{'*' if gen else ''} {js_name(s.name)}")
        if top:
            self.emit("")

    def s_ClassDef(self, s):
        top = self.scope.parent is None
        base = [self.expr(b) for b in s.bases]
        doc = ast.get_docstring(s)
        if doc:
            self.emit("/** " + for_node(doc, self.names).replace("*/", "* /").replace("\n", " ") + " */")
        self.emit(f"{'export ' if top and not self.alone else ''}class {js_name(s.name)}{' extends ' + base[0] if base else ''} {{")
        self.pad += 1
        was, self.classdef = self.classdef, s.name
        for m in s.body:
            if isinstance(m, (ast.Expr, ast.Pass)):
                continue
            self.comments_before(m.lineno)
            if isinstance(m, ast.FunctionDef):
                if m.name == "__init__":
                    self.init(m, bool(base))
                else:
                    gen = any(isinstance(n, (ast.Yield, ast.YieldFrom)) for n in own_nodes(m.body))
                    self.function(m, ("*" if gen else "") + m.name, method=True)
            elif isinstance(m, ast.Assign):
                self.emit(f"{m.targets[0].id} = {self.expr(m.value)};")
            else:
                self.bad(m, "this is not converted inside a class")
            self.emit("")
        self.classdef = was
        self.pad -= 1
        self.emit("}")
        self.emit("")

    def init(self, m, derived):
        n = len(self.lines)
        self.function(m, "constructor", method=True)
        if derived:                               # JS wants super() before `this`
            at = next(i for i in range(n, len(self.lines)) if "const self = this;" in self.lines[i])
            sup = next((i for i in range(at, len(self.lines)) if re.match(r"\s*super\(", self.lines[i])), None)
            line = self.lines.pop(sup) if sup else "  " * (self.pad + 1) + "super();"
            self.lines.insert(at, line)

    # ---- the module
    def imports(self):
        """Read every import of the file, wherever it stands."""
        self.from_ours, self.optional = {}, set()
        for n in ast.walk(self.mod.tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    root = a.name.split(".")[0]
                    if a.name in self.mods:
                        self.aliases[a.asname or a.name] = a.name
                    elif root in STDLIB:
                        self.aliases[a.asname or root] = root if not a.asname else a.name
                    else:
                        self.bad(n, f"module {a.name} is not known")
            elif isinstance(n, ast.ImportFrom):
                for a in n.names:
                    if n.module in self.mods:
                        self.direct[a.asname or a.name] = f"{n.module}.{js_name(a.name)}"
                        self.from_ours[a.asname or a.name] = (n.module, None, a.name)
                        self.aliases.setdefault(n.module, n.module)
                    elif n.module.split(".")[0] in STDLIB:
                        self.direct[a.asname or a.name] = f"{n.module}.{a.name}"
                        self.std.add(n.module.split(".")[0])
                    else:
                        self.bad(n, f"module {n.module} is not known")

    def only_imports(self, s):
        """`import x`, a change to sys.path, or a try that does nothing but import: ES modules need none of it."""
        if isinstance(s, (ast.Import, ast.ImportFrom)):
            return True
        if isinstance(s, ast.Expr) and isinstance(s.value, ast.Call) and ast.unparse(s.value.func).lstrip("_") == "sys.path.insert":
            return True
        if isinstance(s, ast.Assign) and re.match(r"sys\.(path\b|dont_write_bytecode$)", ast.unparse(s.targets[0])):
            return True
        return isinstance(s, ast.Try) and all(self.only_imports(x) for x in s.body)

    def convert(self):
        self.imports()
        body = [s for s in self.mod.tree.body if not self.only_imports(s)]
        doc = ast.get_docstring(self.mod.tree, clean=False)
        body = body[1:] if doc else body
        names = bound(body)
        self.scope = Scope(set(names))
        self.scope.names |= {n for n in self.aliases if self.aliases[n] in self.mods}
        self.local_types(body, names, [])
        self.hoist = set()
        self.hoisted_defs = set()
        hoisted = self.declare(body, names, [], True)
        self.hoisted_defs = {n for n in hoisted if any(isinstance(x, ast.FunctionDef) for x in names[n])}
        # Another module may read any top-level name, so all are exported.
        ex = "" if self.alone else "export "
        self.decls = {k: ex + v if any(id(s) == k and isinstance(s, ast.Assign) for s in body) else v for k, v in self.decls.items()}
        for s in body:
            self.stmt(s)
        lets = [js_name(n) for n in hoisted] + sorted(self.hoist)
        used = "\n".join(self.lines)
        std = sorted(r for r in self.std if re.search(rf"\b{r}\.", used))
        head = ["#!/usr/bin/env node",
                f"// Made from {self.mod.rel if self.mod.rel == 'install.py' else 'framework/' + self.mod.rel} by tools/to_node.py. Do not edit it: change that file and run the tool."]
        here = os.path.dirname(self.mod.rel) or "."
        if not self.alone:
            head.append(f'import $ from "{self.relative(here, RT_AT)}";')
        for alias, name in sorted(self.aliases.items()):
            if name in self.mods and re.search(rf"(?<![\w$.]){re.escape(js_name(alias))}\.", used):
                if self.alone:
                    raise Unsupported(f"{self.mod.rel}: runs on its own and cannot import {name}")
                head.append(f'import * as {js_name(alias)} from "{self.relative(here, self.mods[name].rel[:-3] + ".mjs")}";')
        if std:
            head.append(f"const {{ {', '.join(std)} }} = $.std;")
        if "$$this" in used:
            head.append(f'import * as $$this from "./{self.mod.name}.mjs";')
        if "__file__" in used:
            head.append("const __file__ = $.file(import.meta.url);")
        if doc and "__doc__" in used:
            head.append(f"const __doc__ = {self.string(doc)};")
        elif doc:
            head += ["/*" + for_node(doc, self.names).replace("*/", "* /").rstrip() + " */"]
        if lets:
            head.append(f"{ex}let {', '.join(lets)};")
        text = "\n".join(head + [""] + self.lines).rstrip() + "\n"
        return re.sub(r"\n{3,}", "\n\n", text)

    @staticmethod
    def relative(here, to):
        p = os.path.relpath(to, here).replace(os.sep, "/")
        return p if p.startswith(".") else "./" + p


def inline(text, rt):
    """Put the library inside a script that has to run on its own."""
    lines = text.split("\n")
    imports = [ln for ln in rt.split("\n") if ln.startswith("import ")]
    body = "\n".join(ln for ln in rt.split("\n") if not ln.startswith("import ")).strip()
    body = re.sub(r"\nexport default \$;\s*$", "\nreturn $;", body)
    return "\n".join(lines[:2] + imports + ["const $ = (() => {", body, "})();", ""] + lines[2:])


def build(only=""):
    """{path under node/: text}"""
    rels = scripts()
    mods = {}
    for rel in rels:
        m = Module(os.path.join(SRC, rel), rel)
        if m.name in mods:
            raise Unsupported(f"two scripts are called {m.name}")
        mods[m.name] = m
    inst = Module(os.path.join(ROOT, "install.py"), "install.py")
    with open(RT, encoding="utf-8") as f:
        rt = f.read()
    out, bad = {RT_AT: rt}, []
    for m in [*mods.values(), inst]:
        if only and only not in m.rel:
            continue
        try:
            text = Convert(m, mods, m.rel in ALONE).convert()
            out[m.rel[:-3] + ".mjs"] = inline(text, rt) if m.rel in ALONE else text
        except Unsupported as e:
            bad.append(str(e))
    if bad:
        raise Unsupported("\n".join(bad))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    try:
        want = build(a.only)
    except Unsupported as e:
        sys.exit(f"cannot convert:\n{e}")
    have = {p for p in glob.glob(os.path.join(OUT, "**", "*"), recursive=True, include_hidden=True) if os.path.isfile(p)}
    want = {os.path.join(ROOT if rel == "install.mjs" else OUT, *rel.split("/")): text for rel, text in want.items()}
    stale = [] if a.only else sorted(have - set(want))
    changed = []
    for path, text in want.items():
        old = open(path, encoding="utf-8").read() if os.path.isfile(path) else None
        if old != text:
            changed.append(path)
            if not a.check:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text)
    if not a.check:
        for path in stale:
            os.remove(path)
    for path in changed + stale:
        print(f"{'differs' if a.check else 'removed' if path in stale else 'wrote'}  {os.path.relpath(path, ROOT)}")
    print(f"{len(want)} file(s), {len(changed)} changed, {len(stale)} no longer made")
    if a.check and (changed or stale):
        sys.exit("the Node.js version is not what the Python scripts give: run python3 tools/to_node.py")


if __name__ == "__main__":
    main()
