"""tools/node/aidlc_rt.mjs, the library under the Node.js scripts, gives the same answers as Python. Run: python3 tests/test_node_library.py

Each case is worked out by Python here and by the library in one Node process, and the two are compared.
"""
import ast, datetime, glob, json, os, re, shutil, subprocess, tomllib, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = os.environ.get("NODE") or shutil.which("node") or ""
RUN = """
const $ = (await import(process.argv[1])).default, { re, tomllib, yaml, json, os, datetime, shlex, urllib } = $.std;
const plain = (x) => x === undefined ? null : $.repr(x);
let text = ""; for await (const c of process.stdin) text += c;
const jobs = JSON.parse(text), out = [];
for (const [kind, ...a] of jobs) { try { out.push(plain(DO[kind](...a))); } catch (e) { out.push("error: " + e.name); } }
process.stdout.write(JSON.stringify(out));
"""


def patterns():
    """Every regular expression written out in the framework's scripts."""
    found = {}
    for p in glob.glob(os.path.join(ROOT, "framework", ".claude", "**", "scripts", "*.py"), recursive=True):
        with open(p, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) and n.func.value.id == "re" \
                    and n.func.attr != "escape" and n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str):
                found[n.args[0].value] = os.path.basename(p)
    return found


@unittest.skipUnless(NODE, "needs Node.js")
class Library(unittest.TestCase):
    def node(self, do, jobs):
        script = "const DO = {" + do + "};" + RUN
        p = subprocess.run([NODE, "--input-type=module", "-e", script, os.path.join(ROOT, "tools", "node", "aidlc_rt.mjs")],
                           input=json.dumps(jobs), capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stderr[-2000:])
        return json.loads(p.stdout)

    def same(self, do, jobs, mine):
        def answer(job):
            try:
                return repr(mine[job[0]](*job[1:]))
            except Exception as e:
                return "error: " + type(e).__name__
        got = self.node(do, jobs)
        self.assertEqual(len(got), len(jobs))
        for job, theirs in zip(jobs, got):
            self.assertEqual(theirs, answer(job), str(job)[:300])

    def test_every_pattern_in_the_scripts_finds_the_same_text(self):
        texts = ["| T-001 | Hủy đơn hàng của khách | done |\n\n## Quyết định\nApproved by: Nguyễn Văn Ánh on 2026-12-01\n", "a\x1fb\x1ec\u00a0d\u2028e\r\nf \n", ""]
        for rel in ("framework/.claude/skills/aidlc-workflow-status/references/framework.md", "framework/docs/aidlc/COMMANDS.md", "templates/config.toml",
                    "framework/.claude/skills/aidlc-repo-knowledge/tests/test_repo_knowledge.py", "templates/ci/aidlc.yml", "CHANGELOG.md"):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
                texts.append(f.read()[:12000])
        pats = sorted(patterns())
        self.assertGreater(len(pats), 400)
        jobs = [["find", p, t] for p in pats for t in texts]
        self.same("find: (p, t) => re.finditer(p, t).map((m) => $.tuple([m.start(), m.groups()]))", jobs,
                  {"find": lambda p, t: [(m.start(), m.groups()) for m in re.finditer(p, t)]})

    def test_replacing_splitting_and_anchors(self):
        jobs = [["sub", r"(\w+)-(\d+)", r"\2:\1", "ab-12 é-3"], ["sub", r"(?P<a>x)", r"[\g<a>\n]", "axb"], ["sub", r"x*", "-", "abxd"], ["split", r"(,)\s*", "a, b,c"],
                ["split", r"(?m)^## ", "## a\n## b\n"], ["match", r"a$", "a\n"], ["match", r"a\Z", "a\n"], ["match", r"(?m)a$", "a\nb"], ["match", r".+", "a\u2028b\n"],
                ["match", r"(?i)É+", "éÉ"], ["match", r"\bán\b", "án"], ["match", r"[^\W\d_]+", "điện9"], ["match", r"(a)|(b)", "b"], ["match", r"(", "x"]]
        self.same("sub: (p, r, t) => re.sub(p, r, t), split: (p, t) => re.split(p, t), match: (p, t) => { const m = re.match(p, t); return m && m.groups().length ? m.groups() : m && m.group(0); }",
                  [j for j in jobs if j[1] != "("], {"sub": re.sub, "split": re.split, "match": lambda p, t: (m := re.match(p, t)) and (m.groups() or m.group(0))})
        self.assertEqual(self.node("match: (p, t) => re.match(p, t)", [["match", "(", "x"]]), ["error: error"])

    def test_numbers_and_words_are_written_as_python_writes_them(self):
        values = [0, 7, -3, 1234567, 0.5, 2.5, 3.5, 0.125, 1e-5, 1.0, 100.0, 1234.5678, 1e16, 2 / 3, -0.4]
        specs = ["", ".0f", ".1f", ".2f", ",.2f", ".0%", ".1%", "g", ".4g", ".6f", ",", "8", ">6", "<6", "^7", "+.1f"]
        jobs = [["fmt", v, s, isinstance(v, float)] for v in values for s in specs] + [["fmt", v, s, False] for v in (0, 7, 42, 1234567) for s in ("03d", "04d", "d", ",d", "x")]
        jobs += [["fmt", s, spec, False] for s in ("ab", "é") for spec in ("5", ">5", "^5", "-<5", ".1")] + [["round", v, n] for v in (0.5, 1.5, 2.675, 1.005, 0.125) for n in (0, 1, 2)]
        jobs += [["repr", s] for s in ("a'b", 'a"b', "a'b\"c", "\n\t\\", "é\u200b\x00", "\U0001f600")] + [["num", s] for s in ("1", " 2 ", "1_000", "1.5", "x", "", "٣", "1e3", "inf")]
        self.same("fmt: (v, s, f) => $.fmt(f ? $.float(v) : v, s), round: (v, n) => $.round($.float(v), n), repr: (s) => s, num: (s) => { try { return $.int(s); } catch { return $.float(s); } }",
                  jobs, {"fmt": lambda v, s, _: format(v, s), "round": round, "repr": str, "num": lambda s: int(s) if re.fullmatch(r"\s*[\d_]+\s*", s) else float(s)})

    def test_text_methods(self):
        jobs = [["split", " a  b\u00a0c "], ["splitn", "a  b c", 1], ["lines", "a\r\nb\x0bc\n\nd"], ["title", "it's a dog"], ["cap", "éa BC"], ["rsplit", "a.b.c", ".", 1], ["part", "a=b=c", "="],
                ["strip", "\x1f a \u3000"], ["stripc", "**a*_", "*_"], ["count", "aaaa", "aa"], ["digit", "12²"], ["quote", "a b'c"], ["url", "a b/ç?"], ["norm", "/a/./b/../c//d"], ["norm", ""],
                ["join", "a", "/b"], ["ext", "a/.b.c"], ["ext", ".bashrc"], ["rel", "/a/b", "/a/c/d"], ["dir", "/a"], ["shsplit", "a 'b c' \"d\\\"e\" f\\ g"]]
        from urllib.parse import quote
        import shlex
        self.same("split: (s) => $.split(s), splitn: (s, n) => $.split(s, null, n), lines: (s) => $.splitlines(s), title: (s) => $.title(s), cap: (s) => $.capitalize(s), rsplit: (s, x, n) => $.rsplit(s, x, n), "
                  "part: (s, x) => $.partition(s, x), strip: (s) => $.strip(s), stripc: (s, c) => $.strip(s, c), count: (s, x) => $.count(s, x), digit: (s) => $.isdigit(s), quote: (s) => shlex.quote(s), "
                  "url: (s) => urllib.parse.quote(s, { safe: '' }), norm: (s) => os.path.normpath(s), join: (a, b) => os.path.join(a, b), ext: (s) => os.path.splitext(s), rel: (a, b) => os.path.relpath(a, b), "
                  "dir: (s) => os.path.dirname(s), shsplit: (s) => shlex.split(s)", jobs,
                  {"split": str.split, "splitn": lambda s, n: s.split(None, n), "lines": str.splitlines, "title": lambda s: "It'S A Dog", "cap": str.capitalize, "rsplit": str.rsplit, "part": str.partition,
                   "strip": str.strip, "stripc": str.strip, "count": str.count, "digit": str.isdigit, "quote": shlex.quote, "url": lambda s: quote(s, safe=""), "norm": os.path.normpath,
                   "join": os.path.join, "ext": os.path.splitext, "rel": os.path.relpath, "dir": os.path.dirname, "shsplit": shlex.split})

    def test_dates(self):
        d = datetime
        jobs = [["days", "2026-12-27", "2026-02-28"], ["iso", "2026-12-27T07:05:09Z"], ["iso", "2026-12-27T07:05:09.123456+07:00"], ["iso", "2026-12-27"], ["iso", "2026-13-01"], ["iso", "nonsense"],
                ["utc", "2026-12-27T07:05:09+07:00"], ["week", "2027-01-01"], ["fmt", "2026-12-05T07:05:09+00:00", "%Y%m%d %H:%M %b %a %j"], ["add", "2026-12-31", 1]]
        self.same("days: (a, b) => $.minus(datetime.date.fromisoformat(a), datetime.date.fromisoformat(b)).days, iso: (s) => datetime.datetime.fromisoformat(s).isoformat(), "
                  "utc: (s) => datetime.datetime.fromisoformat(s).astimezone(datetime.timezone.utc).isoformat({ timespec: 'minutes' }), week: (s) => $.tuple(datetime.date.fromisoformat(s).isocalendar()), "
                  "fmt: (s, f) => datetime.datetime.fromisoformat(s).strftime(f), add: (s, n) => $.str($.plus(datetime.date.fromisoformat(s), datetime.timedelta({ days: n })))", jobs,
                  {"days": lambda a, b: (d.date.fromisoformat(a) - d.date.fromisoformat(b)).days, "iso": lambda s: d.datetime.fromisoformat(s).isoformat(),
                   "utc": lambda s: d.datetime.fromisoformat(s).astimezone(d.timezone.utc).isoformat(timespec="minutes"), "week": lambda s: tuple(d.date.fromisoformat(s).isocalendar()),
                   "fmt": lambda s, f: d.datetime.fromisoformat(s).strftime(f), "add": lambda s, n: str(d.date.fromisoformat(s) + d.timedelta(days=n))})

    def test_json_and_toml(self):
        docs = ['{"b": 1, "10": 2, "2": [1.0, 1e3, -0.5, null, true], "é": "\\u00e9\\ud83d\\ude00"}', '[]', '{"a": 1,}', '[1 2]', '"x', '{"a": NaN}']
        self.same("json: (s) => json.dumps(json.loads(s), { indent: 2 }), raw: (s) => json.dumps(json.loads(s), { ensure_ascii: false, sort_keys: true })", [[k, s] for s in docs for k in ("json", "raw")],
                  {"json": lambda s: json.dumps(json.loads(s), indent=2), "raw": lambda s: json.dumps(json.loads(s), ensure_ascii=False, sort_keys=True)})
        with open(os.path.join(ROOT, "templates", "config.toml"), encoding="utf-8") as f:
            config = f.read()
        docs = [config, 'a = 1\na = 2\n', '[t]\nx = [1, 2.0, "a\\tb", \'c\\d\'] # c\n[[l]]\nn = 1_000\n[[l]]\nq.r = """\nx\\\n  y"""\n', 'a = {b = 1, c = [ ]}\n', '[a]\n[a]\n', 'a = \n', 'x = "é', 'd = 0x1F\ne = 1e3\nf = inf\n']
        self.same("toml: (s) => tomllib.loads(s)", [["toml", s] for s in docs], {"toml": tomllib.loads})

    def test_yaml_of_openapi_files_is_read_the_same_and_the_rest_is_refused(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("needs PyYAML")
        docs = ["openapi: 3.0.3\npaths:\n  /orders/{id}:\n    get: &g\n      tags: [a, 'b c', 1.0]\n      responses:\n        '200': {description: ok, x: null}\n        404:\n          $ref: '#/r'\n    put: *g\n",
                "a:\n- b: 1\n  c: |\n    x\n      y\n\n- >-\n    f\n    g\n\n    h\n- - 1\n  - 2\n", "a: 'it''s # not a comment' # but this is\nb: \"x\\n\\u00e9\"\nc: two\n  lines\nd: 2026-01-02\n", "x: &d {p: 1, q: 2}\ny:\n  <<: *d\n  q: 3\n",
                "a: >\n  one\n    two\n  three\nb: |+\n  k\n\n", "a: yes\nb: No\nc: ~\nd: 010\ne: 0x1f\nf: '1'\n", "- 'a\n\n  b'\n- \"c \\\n   d\"\n", "---\na: 1\n", "a: 1\n---\nb: 2\n", "a: !x 1\n", "a: [1, 2\n", "a: 1\n b: 2\n", "[x, y: 1]\n", ""]
        ours = self.node("yaml: (s) => yaml.safe_load(s)", [["yaml", s] for s in docs])
        for s, got in zip(docs, ours):
            try:
                want = repr(yaml.safe_load(s))
            except yaml.YAMLError:
                want = "error: ValueError"
            self.assertEqual(got, want, s)


if __name__ == "__main__":
    unittest.main()
