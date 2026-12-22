#!/usr/bin/env python3
"""Read any repository into facts: the technical half of a knowledge hub, for any stack.

Usage:
  repo_scan.py summary [--repo .]                 # a short Markdown summary of what was found
  repo_scan.py scan    [--repo .] [--out f.json]  # every fact as JSON (stdout without --out)

What it reads (plain regular expressions, standard library only, see references/readers.md):
  stack        languages and line counts, manifests (package.json, pyproject, requirements, go.mod,
               Cargo, Maven, Gradle, Gemfile, composer, .csproj), frameworks, Makefile targets
  components   every folder with its own manifest (a monorepo's services, apps and packages)
  api          HTTP routes: Express/Fastify/Koa/Hono, NestJS, Next.js, FastAPI/Flask, Django, Spring,
               Rails, Laravel, ASP.NET, Go (net/http, gin, echo, chi, mux), route tables, OpenAPI files
  screens      UI pages: Next.js app/pages, React/Vue/Angular router paths, *View/*Page/*Screen files
  data         entities and tables: SQL DDL and migrations, Prisma, TypeORM, Sequelize, Mongoose,
               SQLAlchemy, Django, Rails schema.rb, JPA, GORM, EF DbSet; enums and CHECK constraints
  messaging    topics, queues and jobs: Kafka, RabbitMQ, Pub/Sub, NestJS patterns, BullMQ, Celery
  integrations external services named by dependencies (payments, email, cloud, AI, auth, ...)
  runtime      environment variable NAMES read by the code (never values), Dockerfiles, compose
               services, orchestration manifests (apiVersion/kind YAML), Terraform resources, CI jobs, test files, CODEOWNERS
  docs         README sections, docs/ page titles, ADR folders

Safety: it never opens `.env` files other than `*.example`/`*.sample`/`*.template` (and from those only
the names), never records a string value that looks like a credential, and writes nothing unless
`--out` is given. The output has no dates and is sorted, so the same code always gives the same facts.
"""
import argparse, json, os, re, subprocess, sys

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    sys.exit("repo_scan.py needs Python 3.11+ (tomllib).")

SKIP_DIRS = {".git", "node_modules", "vendor", "dist", "build", "target", ".next", ".nuxt", "out", "coverage",
             "__pycache__", ".venv", "venv", "env", ".tox", ".idea", ".vscode", ".gradle", "bin", "obj",
             ".terraform", ".pytest_cache", ".mypy_cache", ".turbo", ".cache", "site-packages",
             "test-results", "playwright-report", ".svelte-kit", "Pods", ".dart_tool"}
DEFAULT_EXCLUDE = (".claude", "aidlc")  # the AI-DLC framework and hub themselves, not the system
MAX_BYTES = 1_000_000

LANG = {".ts": "TypeScript", ".tsx": "TypeScript", ".mts": "TypeScript", ".js": "JavaScript", ".jsx": "JavaScript",
        ".mjs": "JavaScript", ".cjs": "JavaScript", ".py": "Python", ".go": "Go", ".java": "Java", ".kt": "Kotlin",
        ".kts": "Kotlin", ".scala": "Scala", ".rb": "Ruby", ".php": "PHP", ".cs": "C#", ".rs": "Rust",
        ".swift": "Swift", ".m": "Objective-C", ".c": "C", ".h": "C", ".cpp": "C++", ".cc": "C++", ".hpp": "C++",
        ".sql": "SQL", ".vue": "Vue", ".svelte": "Svelte", ".dart": "Dart", ".ex": "Elixir", ".exs": "Elixir",
        ".sh": "Shell", ".tf": "Terraform", ".proto": "Protobuf", ".graphql": "GraphQL", ".gql": "GraphQL",
        ".prisma": "Prisma"}
TEST_FILE = re.compile(r"(^|/)(tests?|__tests__|spec|specs|e2e|testing)/|\.(test|spec)\.\w+$|(^|/)test_\w+\.py$"
                       r"|_test\.(go|py)$|Tests?\.(java|kt|cs)$|_spec\.rb$")
SECRETISH = re.compile(r"(?i)(AKIA[0-9A-Z]{12,}|-----BEGIN|xox[baprs]-|ghp_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}"
                       r"|AIza[0-9A-Za-z_-]{20,}|(password|passwd|secret|token|api[_-]?key)\s*[:=]\s*['\"][^'\"]{6,})")
HTTP = ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS")


# ---------------------------------------------------------------- files

def read(path):
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return ""
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read()
    except OSError:
        return ""


def list_files(repo, exclude=DEFAULT_EXCLUDE):
    """Repository-relative posix paths: git's view (tracked + untracked, not ignored) or a walk."""
    files = []
    if os.path.isdir(os.path.join(repo, ".git")) or os.path.isfile(os.path.join(repo, ".git")):
        r = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=repo, capture_output=True)
        if r.returncode == 0:
            files = [p for p in r.stdout.decode("utf-8", "ignore").split("\0") if p]
    if not files:
        for root, sub, names in os.walk(repo):
            sub[:] = sorted(d for d in sub if d not in SKIP_DIRS)
            for n in names:
                files.append(os.path.relpath(os.path.join(root, n), repo).replace(os.sep, "/"))
    ex = tuple(e.strip("/") + "/" for e in exclude if e)
    out = []
    for p in files:
        parts = p.split("/")
        if any(d in SKIP_DIRS for d in parts[:-1]) or p.startswith(ex) or not os.path.isfile(os.path.join(repo, p)):
            continue
        out.append(p)
    return sorted(set(out))


def is_env_file(p):
    b = os.path.basename(p)
    return b == ".env" or b.startswith(".env.") or b.endswith(".env")


def env_template(p):
    return is_env_file(p) and re.search(r"\.(example|sample|template|dist)$", p) is not None


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def clean(s):
    """A value safe to record: no credential-looking text, one line, bounded."""
    s = " ".join(str(s).split())
    return "(redacted)" if SECRETISH.search(s) else s[:160]


# ---------------------------------------------------------------- manifests and the stack

def _dep_names(items):
    out = []
    for d in items:
        m = re.match(r"\s*([A-Za-z0-9_.@/\-\[\]]+)", d)
        if m:
            out.append(re.sub(r"\[.*\]", "", m.group(1)).lower())
    return out


def parse_manifest(path, text):
    """{kind, name, deps, scripts} or None."""
    b = os.path.basename(path)
    try:
        if b == "package.json":
            j = json.loads(text)
            deps = sorted(set(j.get("dependencies", {})) | set(j.get("devDependencies", {})) | set(j.get("peerDependencies", {})))
            return {"kind": "npm", "name": j.get("name", ""), "deps": [d.lower() for d in deps],
                    "scripts": {k: clean(v) for k, v in sorted((j.get("scripts") or {}).items())}}
        if b == "pyproject.toml":
            t = tomllib.loads(text)
            p = t.get("project", {})
            deps = _dep_names(p.get("dependencies", []))
            for extra in p.get("optional-dependencies", {}).values():
                deps += _dep_names(extra)
            poetry = t.get("tool", {}).get("poetry", {})
            deps += [d.lower() for d in poetry.get("dependencies", {}) if d.lower() != "python"]
            for g in poetry.get("group", {}).values():
                deps += [d.lower() for d in g.get("dependencies", {})]
            return {"kind": "python", "name": p.get("name") or poetry.get("name", ""), "deps": sorted(set(deps)),
                    "scripts": {k: clean(v) for k, v in sorted(p.get("scripts", {}).items())}}
        if re.fullmatch(r"requirements[\w.-]*\.txt", b):
            lines = [l for l in text.splitlines() if l.strip() and not l.strip().startswith(("#", "-"))]
            return {"kind": "python", "name": "", "deps": sorted(set(_dep_names(lines))), "scripts": {}}
        if b == "go.mod":
            mod = re.search(r"(?m)^module\s+(\S+)", text)
            deps = re.findall(r"(?m)^\s*(?:require\s+)?([a-z0-9.\-]+\.[a-z]+/[\w./\-]+)\s+v", text)
            return {"kind": "go", "name": mod.group(1) if mod else "", "deps": sorted(set(d.lower() for d in deps)), "scripts": {}}
        if b == "Cargo.toml":
            t = tomllib.loads(text)
            deps = set(t.get("dependencies", {})) | set(t.get("dev-dependencies", {}))
            return {"kind": "rust", "name": t.get("package", {}).get("name", ""), "deps": sorted(d.lower() for d in deps), "scripts": {}}
        if b == "pom.xml":
            body = re.sub(r"<parent>.*?</parent>", "", text, flags=re.S)
            name = re.search(r"<artifactId>([^<]+)</artifactId>", body)
            deps = re.findall(r"<dependency>.*?<groupId>([^<]+)</groupId>.*?<artifactId>([^<]+)</artifactId>", text, re.S)
            return {"kind": "maven", "name": name.group(1) if name else "",
                    "deps": sorted(set(f"{g}:{a}".lower() for g, a in deps)), "scripts": {}}
        if b in ("build.gradle", "build.gradle.kts"):
            deps = re.findall(r"(?:implementation|api|compileOnly|runtimeOnly|testImplementation|kapt|annotationProcessor)"
                              r"\s*\(?\s*['\"]([^:'\"]+):([^:'\"]+)", text)
            return {"kind": "gradle", "name": "", "deps": sorted(set(f"{g}:{a}".lower() for g, a in deps)), "scripts": {}}
        if b == "Gemfile":
            return {"kind": "ruby", "name": "", "deps": sorted(set(g.lower() for g in re.findall(r"(?m)^\s*gem\s+['\"]([^'\"]+)", text))), "scripts": {}}
        if b == "composer.json":
            j = json.loads(text)
            deps = set(j.get("require", {})) | set(j.get("require-dev", {}))
            return {"kind": "php", "name": j.get("name", ""), "deps": sorted(d.lower() for d in deps if "/" in d), "scripts": {}}
        if b.endswith(".csproj"):
            deps = re.findall(r"<PackageReference\s+Include=\"([^\"]+)\"", text)
            return {"kind": "dotnet", "name": b[:-7], "deps": sorted(set(d.lower() for d in deps)), "scripts": {}}
        if b in ("Makefile", "makefile", "GNUmakefile"):
            targets = [t for t in re.findall(r"(?m)^([a-zA-Z][\w.-]*)\s*:(?!=)", text) if t not in (".PHONY",)]
            return {"kind": "make", "name": "", "deps": [], "scripts": {t: "make " + t for t in sorted(set(targets))}}
    except (ValueError, tomllib.TOMLDecodeError, AttributeError):
        return {"kind": "unreadable", "name": "", "deps": [], "scripts": {}}
    return None


# (dependency, label, category). A key ending in "*" matches a prefix; "a/" style keys match a scope.
FRAMEWORKS = [
    ("@nestjs/core", "NestJS", "backend"), ("express", "Express", "backend"), ("fastify", "Fastify", "backend"),
    ("koa", "Koa", "backend"), ("hono", "Hono", "backend"), ("next", "Next.js", "web"), ("nuxt", "Nuxt", "web"),
    ("react", "React", "web"), ("vue", "Vue", "web"), ("@angular/core", "Angular", "web"), ("svelte", "Svelte", "web"),
    ("vite", "Vite", "build"), ("django", "Django", "backend"), ("djangorestframework", "Django REST framework", "backend"),
    ("flask", "Flask", "backend"), ("fastapi", "FastAPI", "backend"), ("org.springframework.boot:spring-boot-starter*", "Spring Boot", "backend"),
    ("rails", "Rails", "backend"), ("laravel/framework", "Laravel", "backend"), ("github.com/gin-gonic/gin", "Gin", "backend"),
    ("github.com/labstack/echo*", "Echo", "backend"), ("github.com/gofiber/fiber*", "Fiber", "backend"),
    ("github.com/go-chi/chi*", "chi", "backend"), ("github.com/gorilla/mux", "gorilla/mux", "backend"),
    ("actix-web", "Actix Web", "backend"), ("axum", "Axum", "backend"), ("microsoft.aspnetcore*", "ASP.NET Core", "backend"),
    ("prisma", "Prisma", "data"), ("@prisma/client", "Prisma", "data"), ("typeorm", "TypeORM", "data"),
    ("sequelize", "Sequelize", "data"), ("mongoose", "Mongoose", "data"), ("drizzle-orm", "Drizzle", "data"),
    ("knex", "Knex", "data"), ("sqlalchemy", "SQLAlchemy", "data"), ("alembic", "Alembic migrations", "data"),
    ("gorm.io/gorm", "GORM", "data"), ("org.springframework.boot:spring-boot-starter-data-jpa", "JPA / Hibernate", "data"),
    ("microsoft.entityframeworkcore*", "Entity Framework", "data"), ("flyway*", "Flyway migrations", "data"),
    ("org.flywaydb:flyway-core", "Flyway migrations", "data"), ("org.liquibase:liquibase-core", "Liquibase migrations", "data"),
    ("jest", "Jest", "test"), ("vitest", "Vitest", "test"), ("mocha", "Mocha", "test"), ("pytest", "pytest", "test"),
    ("@playwright/test", "Playwright", "test"), ("playwright", "Playwright", "test"), ("cypress", "Cypress", "test"),
    ("junit:junit", "JUnit", "test"), ("org.junit.jupiter:junit-jupiter*", "JUnit 5", "test"), ("rspec-rails", "RSpec", "test"),
    ("rspec", "RSpec", "test"), ("phpunit/phpunit", "PHPUnit", "test"), ("xunit", "xUnit", "test"),
]
INTEGRATIONS = [
    ("stripe", "Stripe", "payments"), ("@stripe/*", "Stripe", "payments"), ("paypal*", "PayPal", "payments"),
    ("@paypal/*", "PayPal", "payments"), ("braintree", "Braintree", "payments"), ("adyen*", "Adyen", "payments"),
    ("@adyen/*", "Adyen", "payments"), ("@aws-sdk/*", "AWS", "cloud"), ("aws-sdk", "AWS", "cloud"), ("boto3", "AWS", "cloud"),
    ("github.com/aws/aws-sdk-go*", "AWS", "cloud"), ("@google-cloud/*", "GCP", "cloud"), ("google-cloud-*", "GCP", "cloud"),
    ("google-auth-library", "GCP", "cloud"), ("cloud.google.com/go*", "GCP", "cloud"),
    ("@azure/*", "Azure", "cloud"), ("azure-*", "Azure", "cloud"), ("firebase", "Firebase", "cloud"), ("firebase-admin", "Firebase", "cloud"),
    ("@kube*", "K8s API", "cloud"), ("kube*", "K8s API", "cloud"), ("k8s.io/client-go", "K8s API", "cloud"),
    ("twilio", "Twilio", "messaging (SMS/voice)"), ("@sendgrid/*", "SendGrid", "email"), ("sendgrid", "SendGrid", "email"),
    ("nodemailer", "SMTP email", "email"), ("postmark", "Postmark", "email"), ("mailgun*", "Mailgun", "email"),
    ("resend", "Resend", "email"), ("kafkajs", "Kafka", "event streaming"), ("confluent-kafka", "Kafka", "event streaming"),
    ("org.springframework.kafka:spring-kafka", "Kafka", "event streaming"), ("github.com/segmentio/kafka-go", "Kafka", "event streaming"),
    ("amqplib", "RabbitMQ", "queue"), ("pika", "RabbitMQ", "queue"), ("bullmq", "BullMQ (Redis queue)", "queue"),
    ("bull", "Bull (Redis queue)", "queue"), ("celery", "Celery", "queue"), ("sidekiq", "Sidekiq", "queue"),
    ("redis", "Redis", "cache"), ("ioredis", "Redis", "cache"), ("github.com/redis/go-redis*", "Redis", "cache"),
    ("pg", "PostgreSQL", "database"), ("postgres", "PostgreSQL", "database"), ("psycopg*", "PostgreSQL", "database"),
    ("asyncpg", "PostgreSQL", "database"), ("github.com/jackc/pgx*", "PostgreSQL", "database"), ("org.postgresql:postgresql", "PostgreSQL", "database"),
    ("mysql", "MySQL", "database"), ("mysql2", "MySQL", "database"), ("pymysql", "MySQL", "database"), ("mysql:mysql-connector-java", "MySQL", "database"),
    ("mongodb", "MongoDB", "database"), ("pymongo", "MongoDB", "database"), ("better-sqlite3", "SQLite", "database"),
    ("@elastic/elasticsearch", "Elasticsearch", "search"), ("elasticsearch", "Elasticsearch", "search"), ("algoliasearch", "Algolia", "search"),
    ("@sentry/*", "Sentry", "observability"), ("sentry-sdk", "Sentry", "observability"), ("dd-trace", "Datadog", "observability"),
    ("@opentelemetry/*", "OpenTelemetry", "observability"), ("opentelemetry-*", "OpenTelemetry", "observability"),
    ("prom-client", "Prometheus metrics", "observability"), ("prometheus-client", "Prometheus metrics", "observability"),
    ("openai", "OpenAI", "AI"), ("@anthropic-ai/sdk", "Anthropic Claude", "AI"), ("anthropic", "Anthropic Claude", "AI"),
    ("langchain*", "LangChain", "AI"), ("@langchain/*", "LangChain", "AI"), ("passport", "Passport (auth)", "auth"),
    ("next-auth", "NextAuth", "auth"), ("auth0*", "Auth0", "auth"), ("@auth0/*", "Auth0", "auth"), ("keycloak*", "Keycloak", "auth"),
    ("@okta/*", "Okta", "auth"), ("jsonwebtoken", "JWT", "auth"), ("pyjwt", "JWT", "auth"), ("@clerk/*", "Clerk", "auth"),
    ("@supabase/supabase-js", "Supabase", "cloud"), ("graphql", "GraphQL", "api"), ("@apollo/*", "Apollo GraphQL", "api"),
    ("@grpc/grpc-js", "gRPC", "api"), ("grpcio", "gRPC", "api"), ("google.golang.org/grpc", "gRPC", "api"),
    ("ws", "WebSocket", "api"), ("socket.io", "Socket.IO", "api"), ("launchdarkly*", "LaunchDarkly (flags)", "feature flags"),
    ("@launchdarkly/*", "LaunchDarkly (flags)", "feature flags"), ("unleash-client", "Unleash (flags)", "feature flags"),
    ("@slack/*", "Slack", "chat"), ("slack-sdk", "Slack", "chat"), ("segment*", "Segment", "analytics"), ("mixpanel*", "Mixpanel", "analytics"),
]


def dep_match(dep, key):
    if key.endswith("*"):
        return dep.startswith(key[:-1])
    if key.endswith("/*"):
        return dep.startswith(key[:-1])
    return dep == key


def classify(deps_by_manifest, table):
    found = {}
    for mpath, deps in deps_by_manifest:
        for d in deps:
            for key, label, cat in table:
                if dep_match(d, key):
                    e = found.setdefault(label, {"name": label, "category": cat, "evidence": set()})
                    e["evidence"].add(f"{mpath}: {d}")
    return [{"name": e["name"], "category": e["category"], "evidence": sorted(e["evidence"])[:6]}
            for e in sorted(found.values(), key=lambda e: (e["category"], e["name"]))]


# ---------------------------------------------------------------- HTTP routes and screens

R_EXPRESS = re.compile(r"\b(?:app|router|server|api|fastify|r|route|routes|v1|v2|admin)\.(get|post|put|patch|delete|all|head|options)"
                       r"\(\s*['\"`](/[^'\"`]*)['\"`]", re.I)
R_TABLE = re.compile(r"method:\s*['\"](GET|POST|PUT|PATCH|DELETE)['\"]\s*,\s*(?:path|url|route):\s*['\"]([^'\"]+)['\"]")
R_NEST_CTRL = re.compile(r"@Controller\(\s*(?:['\"]([^'\"]*)['\"]|\{[^}]*path:\s*['\"]([^'\"]*)['\"][^}]*\})?\s*\)")
R_NEST = re.compile(r"@(Get|Post|Put|Patch|Delete|All|Head|Options)\(\s*(?:['\"]([^'\"]*)['\"])?\s*\)")
R_PY = re.compile(r"@(\w+)\.(get|post|put|patch|delete|route|api_route|websocket)\(\s*['\"]([^'\"]*)['\"]([^)\n]*)")
R_PY_PREFIX = re.compile(r"(\w+)\s*=\s*(?:APIRouter|Blueprint)\([^)]*?(?:prefix|url_prefix)\s*=\s*['\"]([^'\"]+)['\"]")
R_DJANGO = re.compile(r"\b(?:re_)?path\(\s*r?['\"]([^'\"]*)['\"]\s*,\s*([\w.]+)")
R_SPRING_CLASS = re.compile(r"@RequestMapping\(\s*(?:value\s*=\s*|path\s*=\s*)?\{?\s*\"([^\"]*)\"")
R_SPRING = re.compile(r"@(Get|Post|Put|Patch|Delete|Request)Mapping(?:\(\s*(?:value\s*=\s*|path\s*=\s*)?\{?\s*\"([^\"]*)\"([^)]*)\))?")
R_RAILS = re.compile(r"(?m)^\s*(get|post|put|patch|delete|resources|resource|root)\s+['\":]?([\w/:\-]*)['\"]?")
R_LARAVEL = re.compile(r"Route::(get|post|put|patch|delete|any|resource|apiResource)\(\s*['\"]([^'\"]+)['\"]")
R_ASPNET_CLASS = re.compile(r"\[Route\(\"([^\"]+)\"\)\]")
R_ASPNET = re.compile(r"\[Http(Get|Post|Put|Patch|Delete)(?:\(\"([^\"]*)\"\))?\]")
R_ASPNET_MIN = re.compile(r"\.Map(Get|Post|Put|Patch|Delete)\(\s*\"([^\"]+)\"")
R_GO = re.compile(r"\.(GET|POST|PUT|PATCH|DELETE|Get|Post|Put|Patch|Delete|Handle|HandleFunc|Any)\(\s*\"(/[^\"]*)\"")
R_GO_METHOD = re.compile(r"\.Methods\(\s*\"(\w+)\"")


def _join(*parts):
    p = "/" + "/".join(x.strip("/") for x in parts if x and x.strip("/"))
    return p if p != "" else "/"


def routes_in(path, text):
    """[(method, path, framework)] for one file."""
    out, ext = [], os.path.splitext(path)[1]
    if ext in (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts"):
        server = re.search(r"\b(express|fastify|koa|hono|@hapi|restify|polka|Router\(|createServer|itty-router)\b", text)
        for m in (R_EXPRESS.finditer(text) if server else ()):  # `api.get('/x')` in a browser client is a call, not a route
            out.append((m.group(1).upper().replace("ALL", "ANY"), m.group(2), "express-style"))
        for m in R_TABLE.finditer(text):
            out.append((m.group(1), m.group(2), "route table"))
        ctrl = R_NEST_CTRL.search(text)
        if ctrl:
            prefix = ctrl.group(1) or ctrl.group(2) or ""
            for m in R_NEST.finditer(text):
                out.append((m.group(1).upper().replace("ALL", "ANY"), _join(prefix, m.group(2) or ""), "NestJS"))
        nx = re.search(r"(?:^|/)app/(?:(.*)/)?route\.(?:t|j)sx?$", path)
        if nx:
            url = _join(*[_seg(s) for s in (nx.group(1) or "").split("/") if s and not re.fullmatch(r"\(.*\)", s)])
            for verb in sorted(set(re.findall(r"export\s+(?:async\s+)?(?:function|const)\s+(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\b", text))):
                out.append((verb, url, "Next.js"))
        pa = re.search(r"(?:^|/)pages/api/(.*)\.(?:t|j)sx?$", path)
        if pa:
            out.append(("ANY", _join("api", *[_seg(s) for s in re.sub(r"/?index$", "", pa.group(1)).split("/")]), "Next.js"))
    elif ext == ".py":
        prefixes = dict(R_PY_PREFIX.findall(text))
        for m in R_PY.finditer(text):
            obj, verb, url, rest = m.groups()
            if verb == "route":
                ms = re.findall(r"['\"](GET|POST|PUT|PATCH|DELETE)['\"]", rest)
                for v in ms or ["GET"]:
                    out.append((v, _join(prefixes.get(obj, ""), url), "Flask"))
            elif verb in ("api_route", "websocket"):
                out.append(("WS" if verb == "websocket" else "ANY", _join(prefixes.get(obj, ""), url), "FastAPI"))
            else:
                out.append((verb.upper(), _join(prefixes.get(obj, ""), url), "FastAPI/Flask"))
        if os.path.basename(path) == "urls.py":
            for url, view in R_DJANGO.findall(text):
                if "include" not in view:
                    out.append(("ANY", _join(url), "Django"))
    elif ext in (".java", ".kt"):
        cls = R_SPRING_CLASS.search(text)
        base = cls.group(1) if cls else ""
        for m in R_SPRING.finditer(text):
            verb, url, rest = m.group(1), m.group(2) or "", m.group(3) or ""
            if verb == "Request":
                if cls and m.start() == cls.start():
                    continue
                vm = re.search(r"RequestMethod\.(\w+)", rest)
                verb = vm.group(1) if vm else "ANY"
            out.append((verb.upper(), _join(base, url), "Spring"))
    elif ext == ".rb" and path.endswith("config/routes.rb"):
        for verb, url in R_RAILS.findall(text):
            if verb in ("resources", "resource"):
                out.append(("RESOURCE", _join(url.lstrip(":")), "Rails"))
            elif verb == "root":
                out.append(("GET", "/", "Rails"))
            else:
                out.append((verb.upper(), _join(url), "Rails"))
    elif ext == ".php" and "Route::" in text:
        for verb, url in R_LARAVEL.findall(text):
            out.append(("RESOURCE" if "esource" in verb else verb.upper(), _join(url), "Laravel"))
    elif ext == ".cs":
        cls = R_ASPNET_CLASS.search(text)
        base = (cls.group(1) if cls else "").replace("[controller]", re.sub(r"Controller$", "", _cls(text)).lower())
        for verb, url in R_ASPNET.findall(text):
            out.append((verb.upper(), _join(base, url), "ASP.NET"))
        for verb, url in R_ASPNET_MIN.findall(text):
            out.append((verb.upper(), _join(url), "ASP.NET"))
    elif ext == ".go":
        for m in R_GO.finditer(text):
            verb = m.group(1).upper()
            if verb in ("HANDLE", "HANDLEFUNC", "ANY"):
                tail = text[m.end():m.end() + 200].split("\n")[0]
                mm = R_GO_METHOD.search(tail)
                verb = mm.group(1).upper() if mm else "ANY"
            out.append((verb, m.group(2), "Go"))
    return out


def _seg(s):
    m = re.fullmatch(r"\[+\.{0,3}(\w+)\]+", s)
    return ":" + m.group(1) if m else s


def _cls(text):
    m = re.search(r"class\s+(\w+)", text)
    return m.group(1) if m else ""


def openapi_routes(path, text):
    """Routes from an OpenAPI/Swagger file (JSON or YAML, without a YAML library)."""
    out = []
    if path.endswith(".json"):
        try:
            j = json.loads(text)
        except ValueError:
            return out
        for url, ops in (j.get("paths") or {}).items():
            for verb in ops:
                if verb.upper() in HTTP:
                    out.append((verb.upper(), url, "OpenAPI"))
        return out
    in_paths, url, base = False, None, None
    for line in text.splitlines():
        if re.match(r"^paths:\s*$", line):
            in_paths = True
            continue
        if in_paths and re.match(r"^\S", line):
            break
        if not in_paths:
            continue
        m = re.match(r"^(\s+)['\"]?(/[^'\":]*)['\"]?:\s*$", line)
        if m and (base is None or len(m.group(1)) == base):
            base, url = len(m.group(1)), m.group(2)
            continue
        m = re.match(r"^\s+(get|post|put|patch|delete|head|options):", line)
        if m and url and base is not None and len(line) - len(line.lstrip()) > base:
            out.append((m.group(1).upper(), url, "OpenAPI"))
    return out


R_REACT_ROUTE = re.compile(r"<Route\b[^>]*\bpath=['\"{]+([^'\"}]+)")
R_ROUTER_OBJ = re.compile(r"\{\s*path:\s*['\"]([^'\"]*)['\"]\s*,\s*(?:component|element|loadComponent|loadChildren|redirectTo|children)")
R_VIEW_FILE = re.compile(r"(?:^|/)([A-Z]\w*(?:View|Page|Screen))\.(?:tsx|jsx|vue|svelte|dart|swift|kt)$")


def screens_in(path, text):
    out = []
    nx = re.search(r"(?:^|/)app/(?:(.*)/)?page\.(?:t|j)sx?$", path)
    if nx:
        segs = (nx.group(1) or "").split("/")
        out.append((_join(*[_seg(s) for s in segs if s and not re.fullmatch(r"\(.*\)", s)]), "Next.js page"))
    pg = re.search(r"(?:^|/)pages/(?!api/)(.*)\.(?:t|j)sx?$", path)
    if pg and not re.search(r"(?:^|/)_(app|document|error)$", pg.group(1)):
        out.append((_join(*[_seg(s) for s in re.sub(r"/?index$", "", pg.group(1)).split("/")]), "Next.js page"))
    for url in R_REACT_ROUTE.findall(text):
        out.append((_join(url), "router"))
    if re.search(r"\b(createRouter|RouterModule|Routes|createBrowserRouter|VueRouter)\b", text):
        for url in R_ROUTER_OBJ.findall(text):
            out.append((_join(url), "router"))
    v = R_VIEW_FILE.search(path)
    if v and not TEST_FILE.search(path):
        out.append((v.group(1), "view component"))
    return out


# ---------------------------------------------------------------- data: entities, tables, enums

def _ent(name, source, path, table=None):
    return {"name": name, "table": table or "", "source": source, "file": path, "fields": [], "checks": []}


def _field(name, typ, nullable=None, pk=False, ref="", unique=False):
    return {"name": name, "type": clean(typ)[:40], "nullable": nullable, "pk": pk, "ref": ref, "unique": unique}


def _ident(s):
    s = s.strip().strip('"`[]')
    return re.sub(r"^(public|dbo)\.", "", s.replace('"."', ".").replace("`.`", "."))


def _split_top(body):
    items, depth, cur = [], 0, ""
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            items.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        items.append(cur)
    return [i.strip() for i in items if i.strip()]


R_CREATE = re.compile(r"CREATE\s+(?:UNLOGGED\s+|TEMP(?:ORARY)?\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w.\"`\[\]]+)\s*\(", re.I)
R_ENUM_TYPE = re.compile(r"CREATE\s+TYPE\s+([\w.\"]+)\s+AS\s+ENUM\s*\(([^)]*)\)", re.I)


def sql_schema(path, text, tables=None, enums=None):
    """Apply one SQL file's DDL to `tables` ({name: entity}) and `enums`; migrations apply in order."""
    tables = {} if tables is None else tables
    enums = [] if enums is None else enums
    text = re.sub(r"--[^\n]*", "", text)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    for m in R_CREATE.finditer(text):
        name = _ident(m.group(1))
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"(": 1, ")": -1}.get(text[i], 0)
            i += 1
        e = _ent(name, "sql", path, name)
        for item in _split_top(text[m.end():i - 1]):
            head = item.split()[0].upper()
            if head in ("CONSTRAINT", "PRIMARY", "FOREIGN", "UNIQUE", "CHECK", "KEY", "INDEX", "EXCLUDE"):
                pk = re.search(r"PRIMARY\s+KEY\s*\(([^)]*)\)", item, re.I)
                fk = re.search(r"FOREIGN\s+KEY\s*\(([^)]*)\)\s*REFERENCES\s+([\w.\"`\[\]]+)", item, re.I)
                uq = re.match(r"(?:CONSTRAINT\s+\S+\s+)?UNIQUE\s*\(([^)]*)\)", item, re.I)
                ck = re.search(r"CHECK\s*\((.*)\)", item, re.I | re.S)
                cols = {f["name"]: f for f in e["fields"]}
                if pk:
                    for c in pk.group(1).split(","):
                        if _ident(c) in cols:
                            cols[_ident(c)]["pk"] = True
                if fk:
                    for c in fk.group(1).split(","):
                        if _ident(c) in cols:
                            cols[_ident(c)]["ref"] = _ident(fk.group(2))
                if uq:  # only a single-column UNIQUE makes that column unique on its own
                    ucols = [_ident(c) for c in uq.group(1).split(",")]
                    if len(ucols) == 1 and ucols[0] in cols:
                        cols[ucols[0]]["unique"] = True
                    elif len(ucols) > 1:
                        e["checks"].append("unique (" + ", ".join(ucols) + ")")
                if ck:
                    e["checks"].append(clean(ck.group(1)))
                continue
            parts = item.split(None, 2)
            if len(parts) < 2:
                continue
            rest = item[len(parts[0]):]
            typ = re.match(r"\s*([\w\s]+?(?:\([^)]*\))?)(?=\s+(?:NOT|NULL|DEFAULT|PRIMARY|REFERENCES|UNIQUE|CHECK|GENERATED|CONSTRAINT|COLLATE|AUTO_INCREMENT|IDENTITY)\b|\s*$)", rest, re.I)
            ref = re.search(r"REFERENCES\s+([\w.\"`\[\]]+)", rest, re.I)
            ck = re.search(r"CHECK\s*\((.*)\)", rest, re.I | re.S)
            if ck:
                e["checks"].append(clean(ck.group(1)))
            e["fields"].append(_field(_ident(parts[0]), (typ.group(1) if typ else parts[1]).strip(),
                                      nullable=not re.search(r"NOT\s+NULL|PRIMARY\s+KEY", rest, re.I),
                                      pk=bool(re.search(r"PRIMARY\s+KEY", rest, re.I)),
                                      ref=_ident(ref.group(1)) if ref else "", unique=bool(re.search(r"\bUNIQUE\b", rest, re.I))))
        tables[name] = e
    for m in re.finditer(r"ALTER\s+TABLE\s+(?:ONLY\s+)?(?:IF\s+EXISTS\s+)?([\w.\"`\[\]]+)\s+(.*?);", text, re.I | re.S):
        t = tables.get(_ident(m.group(1)))
        if not t:
            continue
        body = m.group(2)
        for col, typ in re.findall(r"ADD\s+(?:COLUMN\s+)?(?:IF\s+NOT\s+EXISTS\s+)?([\w\"`]+)\s+([\w]+(?:\([^)]*\))?)", body, re.I):
            if col.upper() not in ("CONSTRAINT", "PRIMARY", "FOREIGN", "UNIQUE", "CHECK", "INDEX"):
                t["fields"].append(_field(_ident(col), typ, nullable=not re.search(r"NOT\s+NULL", body, re.I)))
        for col in re.findall(r"DROP\s+(?:COLUMN\s+)?(?:IF\s+EXISTS\s+)?([\w\"`]+)", body, re.I):
            t["fields"] = [f for f in t["fields"] if f["name"] != _ident(col)]
        fk = re.search(r"FOREIGN\s+KEY\s*\(([^)]*)\)\s*REFERENCES\s+([\w.\"`\[\]]+)", body, re.I)
        if fk:
            for f in t["fields"]:
                if f["name"] in [_ident(c) for c in fk.group(1).split(",")]:
                    f["ref"] = _ident(fk.group(2))
        ck = re.search(r"CHECK\s*\((.*)\)", body, re.I | re.S)
        if ck:
            t["checks"].append(clean(ck.group(1)))
    for name in re.findall(r"DROP\s+TABLE\s+(?:IF\s+EXISTS\s+)?([\w.\"`\[\]]+)", text, re.I):
        tables.pop(_ident(name), None)
    for m in R_ENUM_TYPE.finditer(text):
        enums.append({"name": _ident(m.group(1)), "values": re.findall(r"'([^']*)'", m.group(2)), "file": path, "source": "sql"})
    return tables, enums


def prisma_schema(path, text):
    ents, enums = [], []
    models = set(re.findall(r"(?m)^model\s+(\w+)", text))
    for name, body in re.findall(r"(?ms)^model\s+(\w+)\s*\{(.*?)^\}", text):
        mp = re.search(r"@@map\(\s*\"([^\"]+)\"", body)
        e = _ent(name, "prisma", path, mp.group(1) if mp else name)
        rel = {}  # foreign key column -> the model it points at
        for model, fields in re.findall(r"\w+\s+(\w+)\??\s+@relation\([^)]*fields:\s*\[([^\]]*)\]", body):
            for f in fields.split(","):
                rel[f.strip()] = model
        for line in body.splitlines():
            m = re.match(r"\s*(\w+)\s+(\w+)(\?|\[\])?\s*(.*)", line)
            if not m or line.strip().startswith(("//", "@@")):
                continue
            fname, typ, mod, attrs = m.groups()
            if typ in models:
                continue  # the relation side; the foreign key column carries `ref`
            e["fields"].append(_field(fname, typ, nullable=mod == "?", pk="@id" in attrs, ref=rel.get(fname, ""),
                                      unique="@unique" in attrs))
        ents.append(e)
    for name, body in re.findall(r"(?ms)^enum\s+(\w+)\s*\{(.*?)^\}", text):
        vals = [v for v in re.findall(r"(?m)^\s*(\w+)", body)]
        enums.append({"name": name, "values": vals, "file": path, "source": "prisma"})
    return ents, enums


def _decorated_class_fields(text, decorators, field_re):
    """Lines after a decorator/annotation block: [(decorator text, name, type)]."""
    out, pending = [], []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("@"):
            pending.append(s)
            continue
        m = field_re.match(s)
        if m and pending and any(re.match(rf"@{d}\b", p) for p in pending for d in decorators):
            out.append((" ".join(pending), m.group("name"), m.group("type")))
        if s and not s.startswith(("//", "*", "/*")):
            pending = [] if not s.startswith("@") else pending
    return out


TYPEORM_DECOS = ("PrimaryGeneratedColumn", "PrimaryColumn", "Column", "CreateDateColumn", "UpdateDateColumn",
                 "DeleteDateColumn", "ManyToOne", "OneToOne", "VersionColumn")


def typeorm_entities(path, text):
    m = re.search(r"@Entity\(\s*(?:['\"](\w+)['\"]|\{[^}]*name:\s*['\"](\w+)['\"][^}]*\})?\s*\)\s*(?:export\s+)?(?:default\s+)?class\s+(\w+)", text)
    if not m:
        return []
    e = _ent(m.group(3), "TypeORM", path, m.group(1) or m.group(2) or "")
    rx = re.compile(r"(?P<name>\w+)[!?]?\s*:\s*(?P<type>[\w<>\[\]| .]+?)\s*[;=]")
    for deco, name, typ in _decorated_class_fields(text[m.end():], TYPEORM_DECOS, rx):
        ref = re.search(r"@(?:ManyToOne|OneToOne)\(\s*\(\)\s*=>\s*(\w+)", deco)
        e["fields"].append(_field(name, typ, nullable="nullable: true" in deco or "| null" in typ, pk="Primary" in deco,
                                  ref=ref.group(1) if ref else "", unique="unique: true" in deco))
    return [e]


def jpa_entities(path, text):
    if not re.search(r"@Entity\b", text):
        return []
    cm = re.search(r"(?:class|data class)\s+(\w+)", text)
    tm = re.search(r"@Table\(\s*name\s*=\s*\"(\w+)\"", text)
    e = _ent(cm.group(1) if cm else os.path.basename(path), "JPA", path, tm.group(1) if tm else "")
    rx = re.compile(r"(?:private|protected|public)?\s*(?:val|var)?\s*(?:(?P<type>[\w<>, ?.]+?)\s+(?P<name>\w+)\s*[;=]|(?P<kname>\w+)\s*:\s*(?P<ktype>[\w<>?, .]+))")
    pending = []
    for line in text[cm.end() if cm else 0:].splitlines():
        s = line.strip()
        if s.startswith("@"):
            pending.append(s)
            continue
        m = rx.match(s)
        if m and (pending or re.match(r"(private|protected|public)\s", s)) and not re.search(r"\(.*\)\s*\{|\bstatic\b", s):
            name = m.group("name") or m.group("kname")
            typ = m.group("type") or m.group("ktype") or ""
            deco = " ".join(pending)
            if name and "@Transient" not in deco and "@OneToMany" not in deco and "@ManyToMany" not in deco:
                ref = typ.strip() if re.search(r"@(ManyToOne|OneToOne)", deco) else ""
                strict = re.search(r"nullable\s*=\s*false|@Id\b|@NotNull|@NonNull", deco)
                e["fields"].append(_field(name, typ.strip(), nullable=False if strict else (True if typ.strip().endswith("?") else None),
                                          pk="@Id" in deco, ref=ref, unique="unique = true" in deco))
        if s:
            pending = []
    return [e]


def python_models(path, text):
    """SQLAlchemy (Column / mapped_column), SQLModel (table=True) and Django models."""
    out = []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"class\s+(\w+)\(([^)]*)\)\s*:", line)
        if not m:
            continue
        name, bases = m.groups()
        django = re.search(r"\bmodels\.Model\b|\bModel\b", bases) and "models." in text
        sqla = re.search(r"\b(Base|db\.Model|DeclarativeBase|Model)\b", bases) and re.search(r"Column\(|mapped_column\(", text)
        sqlm = "table=True" in bases
        if not (django or sqla or sqlm) or re.search(r"\bEnum\b", bases):
            continue
        body = []
        for l in lines[i + 1:]:
            if l.strip() and not l.startswith((" ", "\t")):
                break
            body.append(l)
        b = "\n".join(body)
        tn = re.search(r"__tablename__\s*=\s*['\"](\w+)['\"]|db_table\s*=\s*['\"](\w+)['\"]", b)
        e = _ent(name, "Django" if django and not sqla else ("SQLModel" if sqlm else "SQLAlchemy"), path,
                 (tn.group(1) or tn.group(2)) if tn else "")
        for l in body:
            dm = re.match(r"\s+(\w+)\s*=\s*models\.(\w+)\((.*)", l)
            if dm:
                fname, kind, args = dm.groups()
                if kind == "ManyToManyField":
                    continue
                ref = ""
                if kind in ("ForeignKey", "OneToOneField"):
                    r = re.match(r"\s*['\"]?([\w.]+)['\"]?", args)
                    ref = (r.group(1).split(".")[-1] if r else "")
                    ref = name if ref == "self" else ref
                e["fields"].append(_field(fname, kind, nullable="null=True" in args, pk="primary_key=True" in args,
                                          ref=ref, unique="unique=True" in args))
                continue
            sm = re.match(r"\s+(\w+)\s*(?::\s*(?:Mapped|Optional)?\[?([^\]=]*)\]*)?\s*=\s*(?:db\.|sa\.)?(Column|mapped_column|Field)\((.*)", l)
            if sm:
                fname, mapped, kind, args = sm.groups()
                if fname.startswith("__"):
                    continue
                t = re.match(r"\s*(?:db\.|sa\.)?(\w+)", args)
                typ = (mapped or "").strip() or (t.group(1) if t else "")
                fk = re.search(r"ForeignKey\(\s*['\"](\w+)\.", args) or re.search(r"foreign_key\s*=\s*['\"](\w+)\.", args)
                e["fields"].append(_field(fname, typ, nullable=False if "nullable=False" in args or "primary_key=True" in args
                                          else ("Optional" in l or "None" in (mapped or "") or None),
                                          pk="primary_key=True" in args, ref=fk.group(1) if fk else "", unique="unique=True" in args))
        if e["fields"]:
            out.append(e)
    return out


def rails_schema(path, text):
    out = []
    for name, body in re.findall(r"(?ms)create_table\s+\"(\w+)\"[^\n]*do\s*\|t\|(.*?)^\s*end", text):
        e = _ent(name, "Rails", path, name)
        if "id: false" not in body:
            e["fields"].append(_field("id", "bigint", nullable=False, pk=True))
        for kind, fname, rest in re.findall(r"t\.(\w+)\s+\"(\w+)\"(.*)", body):
            if kind == "index":
                continue
            ref = (fname + "s") if kind in ("references", "belongs_to") else ""
            e["fields"].append(_field(fname + ("_id" if ref else ""), "bigint" if ref else kind,
                                      nullable="null: false" not in rest, ref=ref))
        out.append(e)
    tables = {e["name"]: e for e in out}
    for frm, to, rest in re.findall(r"add_foreign_key\s+\"(\w+)\",\s*\"(\w+)\"(.*)", text):
        col = re.search(r"column:\s*\"(\w+)\"", rest)
        col = col.group(1) if col else to.rstrip("s") + "_id"
        for f in tables.get(frm, {"fields": []})["fields"]:
            if f["name"] == col:
                f["ref"] = to
    return out


def odm_entities(path, text):
    """Mongoose schemas and Sequelize models: names and fields only."""
    out = []
    model = re.search(r"model\(\s*['\"](\w+)['\"]", text)
    for m in re.finditer(r"new\s+(?:mongoose\.)?Schema(?:<[^>]*>)?\(\s*\{", text):
        name = model.group(1) if model else os.path.splitext(os.path.basename(path))[0]
        e = _ent(name, "Mongoose", path)
        body = text[m.end():m.end() + 4000]
        for fname, typ in re.findall(r"(?m)^\s{2,4}(\w+)\s*:\s*(?:\{\s*type:\s*)?\[?\s*(String|Number|Boolean|Date|Buffer|Map|ObjectId|Schema\.Types\.\w+|mongoose\.Schema\.Types\.\w+)", body):
            ref = re.search(rf"{fname}\s*:\s*\{{[^}}]*ref:\s*['\"](\w+)['\"]", body)
            e["fields"].append(_field(fname, typ.split(".")[-1], ref=ref.group(1) if ref else ""))
        if e["fields"]:
            out.append(e)
    for m in re.finditer(r"(?:sequelize|db)\.define\(\s*['\"](\w+)['\"]\s*,\s*\{|(\w+)\.init\(\s*\{", text):
        name = m.group(1) or m.group(2)
        if m.group(2) and not re.search(rf"class\s+{name}\s+extends\s+Model", text):
            continue
        e = _ent(name, "Sequelize", path)
        body = text[m.end():m.end() + 4000]
        for fname, typ in re.findall(r"(?m)^\s{2,6}(\w+)\s*:\s*(?:\{\s*type:\s*)?(?:DataTypes|Sequelize)\.(\w+)", body):
            e["fields"].append(_field(fname, typ, pk=bool(re.search(rf"{fname}\s*:\s*\{{[^}}]*primaryKey:\s*true", body))))
        if e["fields"]:
            out.append(e)
    return out


def go_gorm(path, text):
    if "gorm" not in text:
        return []
    out = []
    for name, body in re.findall(r"type\s+(\w+)\s+struct\s*\{(.*?)\n\}", text, re.S):
        if "gorm" not in body and "gorm.Model" not in body:
            continue
        e = _ent(name, "GORM", path)
        if "gorm.Model" in body:
            e["fields"].append(_field("ID", "uint", nullable=False, pk=True))
        for fname, typ, tag in re.findall(r"(?m)^\s+(\w+)\s+([\w.*\[\]]+)\s*(`[^`]*`)?", body):
            if fname == "gorm":
                continue
            e["fields"].append(_field(fname, typ, pk="primaryKey" in (tag or "") or fname == "ID",
                                      nullable=typ.startswith("*") or None, unique="unique" in (tag or "")))
        out.append(e)
    return out


def ef_entities(files_text):
    names = set()
    for p, t in files_text:
        names |= set(re.findall(r"DbSet<(\w+)>", t))
    out = []
    for p, t in files_text:
        for name in sorted(names):
            m = re.search(rf"class\s+{name}\b[^{{]*\{{(.*?)\n\}}", t, re.S)
            if m:
                e = _ent(name, "Entity Framework", p)
                for typ, fname in re.findall(r"public\s+(?:virtual\s+)?([\w<>?\[\]]+)\s+(\w+)\s*\{\s*get;", m.group(1)):
                    if not typ.startswith(("ICollection", "List", "IEnumerable")):
                        e["fields"].append(_field(fname, typ, nullable=typ.endswith("?"), pk=fname in ("Id", name + "Id")))
                out.append(e)
    return out


def enums_in(path, text):
    """Named value sets: lifecycles, kinds and roles the business vocabulary is made of."""
    out, ext = [], os.path.splitext(path)[1]
    if ext in (".ts", ".tsx", ".mts"):
        for name, body in re.findall(r"\benum\s+(\w+)\s*\{([^}]*)\}", text):
            out.append((name, re.findall(r"(\w+)\s*(?:=|,|$)", body)))
        for name, body in re.findall(r"\btype\s+(\w+)\s*=\s*((?:\s*\|?\s*['\"][\w\- ]+['\"])+)\s*;?", text):
            vals = re.findall(r"['\"]([\w\- ]+)['\"]", body)
            if len(vals) >= 2:
                out.append((name, vals))
        for name, body in re.findall(r"(?:const\s+)?(\w+)\s*=\s*z\.enum\(\s*\[([^\]]*)\]", text):
            out.append((name, re.findall(r"['\"]([\w\- ]+)['\"]", body)))
    elif ext == ".py":
        for m in re.finditer(r"(?m)^class\s+(\w+)\((?:[\w.]*,\s*)?(?:enum\.)?(?:Str|Int)?Enum\)\s*:\s*\n((?:[ \t]+.*\n?)+)", text):
            out.append((m.group(1), re.findall(r"(?m)^\s+([A-Za-z_]\w*)\s*=", m.group(2))))
        for name, body in re.findall(r"(\w+)\s*=\s*\[\s*((?:\(\s*['\"][\w-]+['\"]\s*,\s*[^)]*\)\s*,?\s*)+)\]", text):
            if name.isupper() or name.endswith(("CHOICES", "choices")):
                out.append((name, re.findall(r"\(\s*['\"]([\w-]+)['\"]", body)))
    elif ext in (".java", ".kt", ".cs", ".swift", ".dart"):
        for name, body in re.findall(r"\benum\s+(?:class\s+)?(\w+)\s*(?:\([^)]*\))?\s*(?::\s*\w+\s*)?\{([^}]*)\}", text):
            vals = re.findall(r"(?m)(?:^|,)\s*(?:case\s+)?([A-Z][A-Za-z0-9_]*)\b", body.split(";")[0])
            out.append((name, vals))
    elif ext == ".rb":
        for name, body in re.findall(r"enum\s+:?(\w+)(?::|,)\s*\{([^}]*)\}", text):
            out.append((name, re.findall(r"(\w+):", body)))
    elif ext == ".go":
        for typ, vals in _go_consts(text).items():
            if len(vals) >= 2:
                out.append((typ, vals))
    elif ext == ".php":
        for name, body in re.findall(r"\benum\s+(\w+)(?:\s*:\s*\w+)?\s*\{([^}]*)\}", text):
            out.append((name, re.findall(r"case\s+(\w+)", body)))
    return [{"name": n, "values": [v for v in vals if v][:30], "file": path, "source": ext.lstrip(".")}
            for n, vals in out if vals]


def _go_consts(text):
    out = {}
    for block in re.findall(r"const\s*\((.*?)\)", text, re.S):
        for name, typ in re.findall(r"(?m)^\s*(\w+)\s+([A-Z]\w*)\s*=", block):
            out.setdefault(typ, []).append(name)
    return out


# ---------------------------------------------------------------- messaging, env, infra, CI

MSG = [
    (re.compile(r"@KafkaListener\(\s*topics\s*=\s*\{?\s*\"([^\"]+)\""), "Kafka", "consume"),
    (re.compile(r"\btopics?\s*:\s*\[?\s*['\"]([\w.\-]+)['\"]"), "Kafka/topic", "uses"),
    (re.compile(r"\.subscribe\(\s*\{\s*topics?:\s*\[?\s*['\"]([\w.\-]+)['\"]"), "Kafka", "consume"),
    (re.compile(r"@(?:EventPattern|MessagePattern)\(\s*['\"]([^'\"]+)['\"]"), "NestJS microservice", "consume"),
    (re.compile(r"assertQueue\(\s*['\"]([^'\"]+)['\"]"), "RabbitMQ", "uses"),
    (re.compile(r"@RabbitListener\(\s*queues\s*=\s*\{?\s*\"([^\"]+)\""), "RabbitMQ", "consume"),
    (re.compile(r"queue_declare\(\s*queue\s*=\s*['\"]([^'\"]+)['\"]"), "RabbitMQ", "uses"),
    (re.compile(r"\.topic\(\s*['\"]([\w.\-]+)['\"]\s*\)"), "Pub/Sub", "uses"),
    (re.compile(r"\.subscription\(\s*['\"]([\w.\-]+)['\"]\s*\)"), "Pub/Sub", "consume"),
    (re.compile(r"new\s+Queue\(\s*['\"]([\w.:\-]+)['\"]"), "BullMQ", "produce"),
    (re.compile(r"new\s+Worker\(\s*['\"]([\w.:\-]+)['\"]"), "BullMQ", "consume"),
    (re.compile(r"@(?:shared_task|app\.task|celery\.task)[^\n]*\n\s*def\s+(\w+)"), "Celery task", "consume"),
    (re.compile(r"class\s+(\w+)[^\n]*\n\s*include\s+Sidekiq::(?:Worker|Job)"), "Sidekiq job", "consume"),
]
ENV_RE = [re.compile(r"process\.env\.([A-Z][A-Z0-9_]+)"), re.compile(r"process\.env\[\s*['\"]([A-Z][A-Z0-9_]+)['\"]"),
          re.compile(r"import\.meta\.env\.([A-Z][A-Z0-9_]+)"), re.compile(r"os\.environ(?:\.get)?\s*[\[(]\s*['\"]([A-Z][A-Z0-9_]+)['\"]"),
          re.compile(r"os\.getenv\(\s*['\"]([A-Z][A-Z0-9_]+)['\"]"), re.compile(r"os\.(?:Getenv|LookupEnv)\(\s*\"([A-Z][A-Z0-9_]+)\""),
          re.compile(r"ENV(?:\.fetch\(|\[)\s*['\"]([A-Z][A-Z0-9_]+)['\"]"), re.compile(r"System\.getenv\(\s*\"([A-Z][A-Z0-9_]+)\""),
          re.compile(r"\benv\(\s*['\"]([A-Z][A-Z0-9_]+)['\"]"), re.compile(r"Environment\.GetEnvironmentVariable\(\s*\"([A-Z][A-Z0-9_]+)\""),
          re.compile(r"std::env::var\(\s*\"([A-Z][A-Z0-9_]+)\"")]


def compose_services(text):
    """[{name, image, ports}] from a compose file, any indentation, no YAML library."""
    out, svc, indent, block, in_s = [], None, None, None, False
    for line in text.splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        if re.match(r"^services:\s*$", line):
            in_s = True
            continue
        if re.match(r"^\S", line):
            in_s = False
            continue
        if not in_s:
            continue
        ind = len(line) - len(line.lstrip())
        if indent is None:
            indent = ind
        m = re.match(r"^\s*([\w.-]+):\s*$", line)
        if ind == indent and m:
            svc = {"name": m.group(1), "image": "", "ports": []}
            out.append(svc)
            block = None
            continue
        if not svc or ind <= indent:
            continue
        m = re.match(r"^\s*([\w-]+):\s*(.*)$", line)
        if m and not line.strip().startswith("-"):
            block, val = m.group(1), m.group(2).strip()
            if block == "image":
                svc["image"] = val.strip("'\"")
            if block == "build" and val and not svc["image"]:
                svc["image"] = "(built from " + val.strip("'\"") + ")"
            if block == "ports" and val.startswith("["):
                svc["ports"] += [p.strip().strip("'\"") for p in val.strip("[]").split(",") if p.strip()]
            continue
        if block == "ports":
            pm = re.match(r"^\s*-\s*['\"]?([^'\"#]+)", line)
            if pm:
                svc["ports"].append(pm.group(1).strip())
    return out


def k8s_objects(text):
    out = []
    for doc in re.split(r"(?m)^---\s*$", text):
        kind = re.search(r"(?m)^kind:\s*(\w+)", doc)
        if not kind or not re.search(r"(?m)^apiVersion:", doc):
            continue
        name = re.search(r"(?m)^metadata:\s*\n(?:\s+.*\n)*?\s+name:\s*['\"]?([\w.{}\- ]+)", doc)
        out.append((kind.group(1), (name.group(1).strip() if name else "")))
    return out


def ci_jobs(path, text):
    if path.startswith(".github/workflows/"):
        name = re.search(r"(?m)^name:\s*['\"]?(.+?)['\"]?\s*$", text)
        jobs, in_jobs, ind = [], False, None
        for line in text.splitlines():
            if re.match(r"^jobs:\s*$", line):
                in_jobs = True
                continue
            if in_jobs and re.match(r"^\S", line):
                break
            m = re.match(r"^(\s+)([\w-]+):\s*$", line)
            if in_jobs and m:
                ind = ind if ind is not None else len(m.group(1))
                if len(m.group(1)) == ind:
                    jobs.append(m.group(2))
        triggers = re.findall(r"(?m)^\s{2}(push|pull_request|schedule|workflow_dispatch|release|tag):", text)
        return {"file": path, "system": "GitHub Actions", "name": name.group(1) if name else "", "jobs": jobs, "triggers": sorted(set(triggers))}
    if os.path.basename(path) == ".gitlab-ci.yml":
        reserved = {"stages", "variables", "include", "default", "workflow", "image", "services", "before_script", "after_script", "cache"}
        jobs = [j for j in re.findall(r"(?m)^([\w-][\w .-]*):", text) if j not in reserved and not j.startswith(".")]
        return {"file": path, "system": "GitLab CI", "name": "", "jobs": jobs, "triggers": []}
    if os.path.basename(path) == "Jenkinsfile":
        return {"file": path, "system": "Jenkins", "name": "", "jobs": re.findall(r"stage\(\s*['\"]([^'\"]+)", text), "triggers": []}
    if path == ".circleci/config.yml":
        body = text.split("\njobs:", 1)[1] if "\njobs:" in text else ""
        return {"file": path, "system": "CircleCI", "name": "", "jobs": re.findall(r"(?m)^  ([\w-]+):\s*$", body.split("\nworkflows:")[0]), "triggers": []}
    if os.path.basename(path) in ("azure-pipelines.yml", "bitbucket-pipelines.yml"):
        return {"file": path, "system": "Azure Pipelines" if "azure" in path else "Bitbucket", "name": "",
                "jobs": re.findall(r"-\s*(?:job|stage|name):\s*['\"]?([\w .-]+)", text), "triggers": []}
    return None


# ---------------------------------------------------------------- the scan

def scan(repo, exclude=DEFAULT_EXCLUDE):
    repo = os.path.abspath(repo)
    files = list_files(repo, exclude)
    F = {"repo": os.path.basename(repo), "files": len(files), "languages": [], "manifests": [], "frameworks": [],
         "integrations": [], "components": [], "modules": [], "routes": [], "screens": [], "entities": [], "enums": [],
         "messaging": [], "env": [], "infra": {"docker": [], "compose": [], "k8s": [], "terraform": [], "helm": []},
         "ci": [], "tests": {"files": 0, "by_language": {}}, "docs": [], "adr_dirs": [], "openapi": [], "codeowners": []}
    langs, mods, env, sql_files, cs_files = {}, {}, {}, [], []
    manifests = []
    for p in files:
        full = os.path.join(repo, p)
        ext = os.path.splitext(p)[1]
        b = os.path.basename(p)
        top = p.split("/")[0] if "/" in p else "(root)"
        if is_env_file(p):
            if env_template(p):
                for k in re.findall(r"(?m)^\s*(?:export\s+)?([A-Z][A-Z0-9_]+)\s*=", read(full)):
                    env.setdefault(k, set()).add(p)
            continue  # a real .env is never opened
        text = None
        if ext in LANG:
            text = read(full)
            n = text.count("\n") + (1 if text and not text.endswith("\n") else 0)
            lang = LANG[ext]
            l = langs.setdefault(lang, [0, 0])
            l[0] += 1
            l[1] += n
            mo = mods.setdefault(top, {"path": top, "files": 0, "languages": {}})
            mo["files"] += 1
            mo["languages"][lang] = mo["languages"].get(lang, 0) + 1
            if TEST_FILE.search(p):
                F["tests"]["files"] += 1
                F["tests"]["by_language"][lang] = F["tests"]["by_language"].get(lang, 0) + 1
        mf = parse_manifest(p, read(full)) if b in ("package.json", "pyproject.toml", "go.mod", "Cargo.toml", "pom.xml",
                                                   "build.gradle", "build.gradle.kts", "Gemfile", "composer.json",
                                                   "Makefile", "makefile", "GNUmakefile") \
            or re.fullmatch(r"requirements[\w.-]*\.txt", b) or b.endswith(".csproj") else None
        if mf:
            mf["path"] = p
            manifests.append(mf)
        if text is None:
            if b.startswith("Dockerfile") or b.endswith(".dockerfile") or re.search(r"\.(ya?ml|json|tf|md|rb)$", b) or b in ("Jenkinsfile", "CODEOWNERS"):
                text = read(full)
            else:
                continue
        is_test = bool(TEST_FILE.search(p))
        # API and screens
        if not is_test:
            for verb, url, fw in routes_in(p, text):
                F["routes"].append({"method": verb, "path": url, "file": p, "framework": fw})
            for url, kind in screens_in(p, text):
                F["screens"].append({"screen": url, "kind": kind, "file": p})
        if re.search(r"\.(ya?ml|json)$", b) and re.search(r"(?m)^\s*['\"]?(openapi|swagger)['\"]?\s*:", text[:2000]):
            F["openapi"].append(p)
            for verb, url, fw in openapi_routes(p, text):
                F["routes"].append({"method": verb, "path": url, "file": p, "framework": fw})
        # data
        if not is_test:
            if ext == ".sql":
                sql_files.append((p, text))
            elif ext == ".prisma":
                e, en = prisma_schema(p, text)
                F["entities"] += e
                F["enums"] += en
            elif ext in (".ts", ".js", ".mts") and "@Entity" in text:
                F["entities"] += typeorm_entities(p, text)
            elif ext in (".java", ".kt") and "@Entity" in text:
                F["entities"] += jpa_entities(p, text)
            elif ext == ".py" and re.search(r"models\.Model|Column\(|mapped_column\(|table=True", text):
                F["entities"] += python_models(p, text)
            elif b == "schema.rb":
                F["entities"] += rails_schema(p, text)
            elif ext == ".go":
                F["entities"] += go_gorm(p, text)
            elif ext == ".cs":
                cs_files.append((p, text))
            if ext in (".ts", ".js", ".mjs", ".cjs") and re.search(r"Schema\(|\.define\(|\.init\(", text):
                F["entities"] += odm_entities(p, text)
            if ext in LANG:
                F["enums"] += enums_in(p, text)
                for rx, kind, direction in MSG:
                    for m in rx.finditer(text):
                        if kind == "Kafka/topic" and not re.search(r"kafka|Kafka|KAFKA", text):
                            continue
                        F["messaging"].append({"kind": kind.replace("/topic", ""), "name": m.group(1), "direction": direction, "file": p})
                for rx in ENV_RE:
                    for k in rx.findall(text):
                        env.setdefault(k, set()).add(p)
        # runtime
        if b.startswith("Dockerfile") or b.endswith(".dockerfile"):
            F["infra"]["docker"].append({"file": p, "from": re.findall(r"(?mi)^FROM\s+(\S+)", text),
                                         "expose": re.findall(r"(?mi)^EXPOSE\s+(.+)$", text)})
        elif re.fullmatch(r"(docker-)?compose(\.[\w-]+)?\.ya?ml", b):
            for s in compose_services(text):
                s["file"] = p
                F["infra"]["compose"].append(s)
            for k in re.findall(r"\$\{([A-Z][A-Z0-9_]+)", text):
                env.setdefault(k, set()).add(p)
        elif ext == ".tf":
            for typ, name in re.findall(r"(?m)^resource\s+\"([\w-]+)\"\s+\"([\w-]+)\"", text):
                F["infra"]["terraform"].append({"type": typ, "name": name, "file": p})
            for name in re.findall(r"(?m)^module\s+\"([\w-]+)\"", text):
                F["infra"]["terraform"].append({"type": "module", "name": name, "file": p})
        elif b == "Chart.yaml":
            n = re.search(r"(?m)^name:\s*(\S+)", text)
            F["infra"]["helm"].append({"name": n.group(1) if n else "", "file": p})
        elif re.search(r"\.ya?ml$", b) and not p.startswith(".github/") and "apiVersion:" in text:
            for kind, name in k8s_objects(text):
                F["infra"]["k8s"].append({"kind": kind, "name": name, "file": p})
        ci = ci_jobs(p, text) if re.search(r"\.ya?ml$|Jenkinsfile$", b) else None
        if ci:
            F["ci"].append(ci)
        if b == "CODEOWNERS":
            for line in text.splitlines():
                parts = line.split()
                if parts and not parts[0].startswith("#") and len(parts) > 1:
                    F["codeowners"].append({"pattern": parts[0], "owners": parts[1:]})
        if b.lower().startswith("readme") and b.endswith(".md") or (p.startswith(("docs/", "doc/")) and b.endswith(".md")):
            title = re.search(r"(?m)^#\s+(.+)$", text)
            F["docs"].append({"path": p, "title": clean(title.group(1)) if title else b,
                              "sections": [clean(h) for h in re.findall(r"(?m)^##\s+(.+)$", text)][:20]})
        if re.search(r"(?:^|/)(adr|adrs|decisions|architecture-decisions)/", p) and b.endswith(".md"):
            d = os.path.dirname(p)
            if d not in F["adr_dirs"]:
                F["adr_dirs"].append(d)
    # SQL: migrations apply in path order, so later files alter earlier tables
    tables, sql_enums = {}, []
    for p, t in sorted(sql_files):
        sql_schema(p, t, tables, sql_enums)
    F["entities"] += list(tables.values())
    F["enums"] += sql_enums
    F["entities"] += ef_entities(cs_files)
    # stack
    F["languages"] = [{"language": k, "files": v[0], "lines": v[1]} for k, v in sorted(langs.items(), key=lambda kv: (-kv[1][1], kv[0]))]
    F["manifests"] = [{"path": m["path"], "kind": m["kind"], "name": m["name"], "deps": len(m["deps"]), "scripts": m["scripts"]}
                      for m in sorted(manifests, key=lambda m: m["path"])]
    deps = [(m["path"], m["deps"]) for m in manifests]
    F["frameworks"] = classify(deps, FRAMEWORKS)
    F["integrations"] = classify(deps, INTEGRATIONS)
    comp_dirs = sorted({os.path.dirname(m["path"]) for m in manifests if os.path.dirname(m["path"]) and m["kind"] not in ("make",)})
    F["components"] = [{"path": d, "name": next((m["name"] for m in manifests if os.path.dirname(m["path"]) == d and m["name"]), os.path.basename(d)),
                        "kinds": sorted({m["kind"] for m in manifests if os.path.dirname(m["path"]) == d})} for d in comp_dirs]
    F["modules"] = [{"path": m["path"], "files": m["files"], "main_language": max(m["languages"].items(), key=lambda kv: (kv[1], kv[0]))[0]}
                    for m in sorted(mods.values(), key=lambda m: m["path"])]
    F["env"] = [{"name": k, "files": sorted(v)[:5]} for k, v in sorted(env.items())]
    for k in ("routes", "screens", "messaging"):
        seen, uniq = set(), []
        for r in F[k]:
            key = tuple(sorted(r.items()))
            if key not in seen:
                seen.add(key)
                uniq.append(r)
        F[k] = sorted(uniq, key=lambda r: tuple(str(v) for v in r.values()))
    F["entities"] = sorted(F["entities"], key=lambda e: (e["name"].lower(), e["file"]))
    F["enums"] = sorted({(e["name"], e["file"]): e for e in F["enums"]}.values(), key=lambda e: (e["name"].lower(), e["file"]))
    for k in F["infra"]:
        F["infra"][k] = sorted(F["infra"][k], key=lambda r: json.dumps(r, sort_keys=True))
    F["ci"] = sorted(F["ci"], key=lambda c: c["file"])
    F["docs"] = sorted(F["docs"], key=lambda d: (d["path"].count("/"), d["path"]))
    F["adr_dirs"] = sorted(F["adr_dirs"])
    F["openapi"] = sorted(F["openapi"])
    return F


def component_of(F, path):
    best = ""
    for c in F["components"]:
        if (path + "/").startswith(c["path"] + "/") and len(c["path"]) > len(best):
            best = c["path"]
    return best or "(root)"


def summary(F):
    out = [f"# What `{F['repo']}` is made of", "", f"{F['files']} files scanned.", ""]
    if F["languages"]:
        out.append("**Languages:** " + ", ".join(f"{l['language']} ({l['files']} files, {l['lines']} lines)" for l in F["languages"][:8]))
    for cat in ("backend", "web", "data", "test", "build"):
        names = [f["name"] for f in F["frameworks"] if f["category"] == cat]
        if names:
            out.append(f"**{cat.capitalize()}:** " + ", ".join(names))
    if F["integrations"]:
        out.append("**Talks to:** " + ", ".join(sorted({i["name"] for i in F["integrations"]})))
    out += ["", "| Fact | Count |", "|---|---|"]
    for label, n in (("Components (folders with their own manifest)", len(F["components"])), ("HTTP routes", len(F["routes"])),
                     ("Screens / views", len(F["screens"])), ("Entities and tables", len(F["entities"])),
                     ("Enums (value sets)", len(F["enums"])), ("Topics, queues, jobs", len(F["messaging"])),
                     ("Environment variables (names)", len(F["env"])), ("Containers (compose services)", len(F["infra"]["compose"])),
                     ("Orchestration manifests", len(F["infra"]["k8s"])), ("Terraform resources", len(F["infra"]["terraform"])),
                     ("CI pipelines", len(F["ci"])), ("Test files", F["tests"]["files"]), ("Docs pages", len(F["docs"]))):
        out.append(f"| {label} | {n} |")
    empty = [k for k in ("routes", "entities", "screens") if not F[k]]
    if empty:
        out += ["", "Nothing found for: " + ", ".join(empty) + ". If the code has them, its stack needs a reader "
                "(references/readers.md)."]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["scan", "summary"])
    ap.add_argument("--repo", default=".")
    ap.add_argument("--out")
    ap.add_argument("--exclude", action="append", default=None, help="a folder to leave out (repeatable); default .claude and aidlc")
    a = ap.parse_args()
    F = scan(a.repo, tuple(a.exclude) if a.exclude else DEFAULT_EXCLUDE)
    if a.cmd == "summary":
        print(summary(F), end="")
        return
    text = json.dumps(F, indent=2, sort_keys=True) + "\n"
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"wrote {a.out}")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
