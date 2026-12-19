"""Generated knowledge-hub pages for Kestrel (`[knowledge] profile = "kestrel"` in aidlc/config.toml).

Kestrel is one Node process, not a set of services, so its facts come from a few files:
  api.md      every HTTP route and the shell WebSocket       src/server/http/routes.ts, upgrade.ts
  cloud.md    the Google Cloud modules and the APIs they call src/server/gcp/*.ts
  views.md    the console's views                           src/web/*View.tsx, App.tsx
  runtime.md  flags, environment variables, error codes      src/server/main.ts, src/server/**/*.ts
  features.md the AI-DLC spec folders                        aidlc/specs/ (shared generator)

Same rules as kb_build.py: plain regular expressions, no dates, so the same code gives the same pages.
"""
import glob, os, re

ALL = ["po", "designer", "architect", "developer", "qa", "ops"]


def _src(cfg, *parts):
    return os.path.join(cfg["_repo_root"], *parts)


def _server_files(cfg):
    out = []
    for p in sorted(glob.glob(_src(cfg, "src", "server", "**", "*.ts"), recursive=True)):
        if not p.endswith(".test.ts"):
            out.append(p)
    return out


def _comment_above(lines, i):
    """The `//` comment lines right above line i (skipping a lone `{` line), joined."""
    j = i - 1
    if j >= 0 and lines[j].strip() == "{":
        j -= 1
    got = []
    while j >= 0 and lines[j].strip().startswith("//"):
        got.insert(0, lines[j].strip()[2:].strip())
        j -= 1
    return " ".join(got)


def _cell(text):
    return text.replace("|", "\\|")


# ---------------------------------------------------------------- api.md

ROUTE = re.compile(r"method:\s*'(GET|POST)'\s*,\s*path:\s*'([^']+)'")


def routes(kb, cfg):
    text = kb.read(_src(cfg, "src", "server", "http", "routes.ts"))
    lines = text.splitlines()
    starts = [m for m in ROUTE.finditer(text)]
    out = []
    for n, m in enumerate(starts):
        end = starts[n + 1].start() if n + 1 < len(starts) else len(text)
        block = text[m.start():end]
        line = text.count("\n", 0, m.start())
        if "{" not in lines[line]:  # `{` on its own line, then `method:` on the next
            line -= 1
        if "text/event-stream" in block or "ctx.res.write(': connected" in block:
            kind = "stream"
        elif re.search(r"\bconfirm\b", block):
            kind = "change (typed confirmation)"
        elif m.group(1) == "POST":
            kind = "action"
        else:
            kind = "read"
        out.append({"method": m.group(1), "path": m.group(2), "kind": kind,
                    "what": _comment_above(lines, line)})
    return out


def gen_api(kb, cfg):
    rs = routes(kb, cfg)
    counts = {}
    for r in rs:
        counts[r["kind"]] = counts.get(r["kind"], 0) + 1
    shell = re.search(r"SHELL_PATH\s*=\s*/(.*)/;", kb.read(_src(cfg, "src", "server", "http", "upgrade.ts")))
    shell_path = (shell.group(1).strip("^$").replace("\\/", "/").replace("([^/]+)", "<...>") if shell else "")
    body = [
        "Every route of Kestrel's JSON API, read from `src/server/http/routes.ts`. All of them need the",
        "session token. Request input is validated with `zod` in the handler. Kinds:",
        "",
        "- **read**: a GET that changes nothing.",
        "- **change (typed confirmation)**: the body carries `confirm`, the object's name typed by the user;",
        "  the change runs through `guardWrite`, `guardDelete` or `guardCloudWrite` (see `.claude/CLAUDE.md`).",
        "- **action**: a POST without `confirm`: local state (pins, notes, mutes, webhook) or a test send.",
        "- **stream**: server-sent events or a streamed response.",
        "",
        "Totals: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) + f" ({len(rs)} routes).",
        "",
        kb.table(["Method", "Path", "Kind", "What it does"],
                 [(r["method"], f"`{r['path']}`", r["kind"], _cell(r["what"]) or "-") for r in rs]),
        "",
        "## WebSocket",
        "",
        "Container shells use a WebSocket, checked before the handshake in `src/server/http/upgrade.ts`",
        "(local Host, same-origin Origin, session token in the query, a shell path):",
        "",
        f"- `{shell_path}` (context, namespace, pod; the container in the query)" if shell_path else "- not found in upgrade.ts",
        "",
        "Everything that is not `/api/...` serves the UI from `dist/web` (`pnpm build`).",
    ]
    return kb.page(cfg, "API map", "Every HTTP route with its kind (read, change, action, stream), and the shell WebSocket.",
                   ["architect", "developer", "qa"],
                   ["src/server/http/routes.ts", "src/server/http/upgrade.ts", "src/server/http/router.ts"], "\n".join(body))


# ---------------------------------------------------------------- cloud.md

def _module_summary(text):
    """The first `//` or `/** */` comment after the imports."""
    lines = [l for l in text.splitlines() if not l.startswith("import ")]
    got = []
    for l in lines:
        s = l.strip()
        if not got and not s:
            continue
        if s.startswith("//"):
            got.append(s[2:].strip())
        elif s.startswith("/**") or (got and s.startswith("*")):
            got.append(s.strip("/* ").strip())
            if s.endswith("*/"):
                break
        else:
            break
    return " ".join(x for x in got if x)


def gen_cloud(kb, cfg):
    rows = []
    for p in sorted(glob.glob(_src(cfg, "src", "server", "gcp", "*.ts"))):
        if p.endswith(".test.ts"):
            continue
        text = kb.read(p)
        apis = set(re.findall(r"\.(?:get|postRead|post|patch|request|write\w*)(?:<[^>]*>)?\(\s*'([a-z][a-z0-9]+)'", text))
        apis |= set(re.findall(r"([a-z][a-z0-9]+)\.googleapis\.com", text)) - {"www"}
        rows.append((f"`{os.path.basename(p)}`", ", ".join(sorted(apis)) or "-", _cell(_module_summary(text)) or "-"))
    body = [
        "One module per Google Cloud product area in `src/server/gcp/`, calling Google's REST APIs through",
        "`GcpClient` (`client.ts`). Reads use the `cloud-platform.read-only` scope; only the two writes",
        "(Cloud Run traffic split, GKE node pool size, in `changes.ts` behind `guardCloudWrite`) ask for",
        "`cloud-platform`. Tests send these calls to the fake Google API (`test/fake-gcp.ts`).",
        "",
        kb.table(["Module", "Google APIs it calls", "What it reads"], rows),
    ]
    return kb.page(cfg, "Google Cloud modules", "Each Google Cloud module, the Google APIs it calls and what it reads; where the two writes live.",
                   ["architect", "developer", "qa", "ops"], ["src/server/gcp/"], "\n".join(body))


# ---------------------------------------------------------------- views.md

def gen_views(kb, cfg):
    app = kb.read(_src(cfg, "src", "web", "App.tsx"))
    used = set(re.findall(r"import \{ (\w+) \} from '\./(\w+)\.tsx'", app))
    in_app = {f for _, f in used}
    rows = []
    for p in sorted(glob.glob(_src(cfg, "src", "web", "*View.tsx"))):
        name = os.path.basename(p)[:-4]
        text = kb.read(p)
        calls = sorted(set(re.findall(r"\bapi\.(\w+)\(", text)))
        rows.append((f"`{name}`", "yes" if name in in_app else "inside another view",
                     (", ".join(f"`{c}`" for c in calls[:6]) + (" ..." if len(calls) > 6 else "")) or "-"))
    body = [
        "The console's views: one React component per page in `src/web/`, named `<Name>View.tsx`.",
        "\"In App\" says whether `App.tsx` imports it directly (a page of its own) or another view embeds it.",
        "API helpers lists the `api.<name>()` calls the view makes (defined in `src/web/api.ts`, each one route of the API map).",
        "",
        kb.table(["View", "In App", "API helpers"], rows),
    ]
    return kb.page(cfg, "Views", "Every view of the console, whether it is a page of its own, and which API routes it calls.",
                   ["po", "designer", "developer", "qa"], ["src/web/"], "\n".join(body))


# ---------------------------------------------------------------- runtime.md

def gen_runtime(kb, cfg):
    main = kb.read(_src(cfg, "src", "server", "main.ts"))
    usage = re.search(r"const USAGE = `(.*?)`;", main, re.S)
    flags, cur = [], None
    for l in (usage.group(1).splitlines() if usage else []):
        m = re.match(r"^\s{2}(-\w, )?(--[\w-]+)(?: (<[^>]+>))?\s{2,}(.*)$", l)
        if m:
            cur = [m.group(2) + (" " + m.group(3) if m.group(3) else ""), m.group(4).strip()]
            flags.append(cur)
        elif cur and l.strip():
            cur[1] += " " + l.strip()
    env = {}
    codes = {}
    for p in _server_files(cfg):
        text = kb.read(p)
        r = kb.rel(cfg, p).replace(cfg["_repo_root"] + "/", "")
        for v in re.findall(r"\b(KESTREL_[A-Z_]+)\b", text):
            env.setdefault(v, set()).add(r)
        for code, status in re.findall(r"new AppError\('([A-Z_]+)',\s*(\d{3})", text):
            codes.setdefault(code, {"status": set(), "files": set()})
            codes[code]["status"].add(status)
            codes[code]["files"].add(r)
    body = [
        "How Kestrel is started and what it answers with, read from the code.",
        "",
        "## Flags",
        "",
        "From the usage text in `src/server/main.ts` (`pnpm start --help`).",
        "",
        kb.table(["Flag", "Effect"], [(f"`{f}`", _cell(d)) for f, d in flags]),
        "",
        "## Environment variables",
        "",
        "`KESTREL_*_FILE` move a local state file (tests point every one into `test/.k3s/`); the others",
        "are for tests and the container.",
        "",
        kb.table(["Variable", "Read in"], [(f"`{v}`", ", ".join(f"`{x}`" for x in sorted(fs))) for v, fs in sorted(env.items())]),
        "",
        "## Error codes",
        "",
        "Every API error carries a stable code (`AppError`, `src/server/errors.ts`) and a message that says",
        "what happened and what to do next.",
        "",
        kb.table(["Code", "HTTP status", "Raised in"],
                 [(f"`{c}`", ", ".join(sorted(d["status"])),
                   ", ".join(f"`{x}`" for x in sorted(d["files"])[:4]) + (f" and {len(d['files']) - 4} more" if len(d["files"]) > 4 else ""))
                  for c, d in sorted(codes.items())]),
    ]
    return kb.page(cfg, "Flags, environment and error codes", "Start-up flags, environment variables and every API error code with where it is raised.",
                   ["architect", "developer", "qa", "ops"], ["src/server/main.ts", "src/server/errors.ts", "src/server/"], "\n".join(body))


def generators(kb):
    """{file name: fn(cfg, facts)} in kb_build.py's shape."""
    return {"api.md": lambda cfg, F: gen_api(kb, cfg),
            "cloud.md": lambda cfg, F: gen_cloud(kb, cfg),
            "views.md": lambda cfg, F: gen_views(kb, cfg),
            "runtime.md": lambda cfg, F: gen_runtime(kb, cfg),
            "features.md": kb.gen_features}
