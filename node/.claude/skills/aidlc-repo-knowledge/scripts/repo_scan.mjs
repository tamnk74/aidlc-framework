#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-repo-knowledge/scripts/repo_scan.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
const { argparse, json, os, re, subprocess, tomllib } = $.std;
const __doc__ = `Read any repository into facts: the technical half of a knowledge hub, for any stack.

Usage:
  repo_scan.mjs summary [--repo .]                 # a short Markdown summary of what was found
  repo_scan.mjs scan    [--repo .] [--out f.json]  # every fact as JSON (stdout without --out)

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

Safety: it never opens \`.env\` files other than \`*.example\`/\`*.sample\`/\`*.template\` (and from those only
the names), never records a string value that looks like a credential, and writes nothing unless
\`--out\` is given. The output has no dates and is sorted, so the same code always gives the same facts.
`;

// Python < 3.11
export const SKIP_DIRS = $.set([
  ".git", "node_modules", "vendor", "dist", "build", "target", ".next", ".nuxt", "out", "coverage",
  "__pycache__", ".venv", "venv", "env", ".tox", ".idea", ".vscode", ".gradle", "bin", "obj",
  ".terraform", ".pytest_cache", ".mypy_cache", ".turbo", ".cache", "site-packages",
  "test-results", "playwright-report", ".svelte-kit", "Pods", ".dart_tool",
]);
export const DEFAULT_EXCLUDE = $.tuple([".claude", "aidlc"]);  // the AI-DLC framework and hub themselves, not the system
export const MAX_BYTES = 1000000;
export const LANG = $.dict({
  ".ts": "TypeScript", ".tsx": "TypeScript", ".mts": "TypeScript", ".js": "JavaScript", ".jsx": "JavaScript",
  ".mjs": "JavaScript", ".cjs": "JavaScript", ".py": "Python", ".go": "Go", ".java": "Java", ".kt": "Kotlin",
  ".kts": "Kotlin", ".scala": "Scala", ".rb": "Ruby", ".php": "PHP", ".cs": "C#", ".rs": "Rust",
  ".swift": "Swift", ".m": "Objective-C", ".c": "C", ".h": "C", ".cpp": "C++", ".cc": "C++", ".hpp": "C++",
  ".sql": "SQL", ".vue": "Vue", ".svelte": "Svelte", ".dart": "Dart", ".ex": "Elixir", ".exs": "Elixir",
  ".sh": "Shell", ".tf": "Terraform", ".proto": "Protobuf", ".graphql": "GraphQL", ".gql": "GraphQL",
  ".prisma": "Prisma",
});
export const TEST_FILE = re.compile(String.raw`(^|/)(tests?|__tests__|spec|specs|e2e|testing)/|\.(test|spec)\.\w+$|(^|/)test_\w+\.py$|_test\.(go|py)$|Tests?\.(java|kt|cs)$|_spec\.rb$`);
export const SECRETISH = re.compile(String.raw`(?i)(AKIA[0-9A-Z]{12,}|-----BEGIN|xox[baprs]-|ghp_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{20,}|(password|passwd|secret|token|api[_-]?key)\s*[:=]\s*['\"][^'\"]{6,})`);
export const HTTP = $.tuple(["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]);
// ---------------------------------------------------------------- files
export function read(path) {
  let f;
  try {
    if ($.gt(os.path.getsize(path), MAX_BYTES)) {
      return "";
    }
    const $$1 = $.open(path, { encoding: "utf-8", errors: "ignore" });
    f = $.enter($$1);
    try {
      return f.read();
    } finally {
      $.exit($$1);
    }
  } catch ($$e) {
    if ($.is_error($$e, $.OSError)) {
      return "";
    } else {
      throw $$e;
    }
  }
}

/** Repository-relative posix paths: git's view (tracked + untracked, not ignored) or a walk. */
export function list_files(repo, exclude = DEFAULT_EXCLUDE) {
  let r, p, parts;
  let files = [];
  if (os.path.isdir(os.path.join(repo, ".git")) || os.path.isfile(os.path.join(repo, ".git"))) {
    r = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], { cwd: repo, capture_output: true });
    if ($.eq(r.returncode, 0)) {
      files = $.split($.decode(r.stdout, "utf-8", "ignore"), "\u0000").filter((p) => $.T(p));
    }
  }
  if (!(files.length > 0)) {
    for (const [root, sub, names] of $.iter(os.walk(repo))) {
      $.refill(sub, $.sorted($.arr(sub).filter((d) => !$.in_(d, SKIP_DIRS))));
      for (const n of $.iter(names)) {
        $.append(files, $.replace(os.path.relpath(os.path.join(root, n), repo), os.sep, "/"));
      }
    }
  }
  const ex = $.tuple($.arr(exclude).filter((e) => $.T(e)).map((e) => ($.strip(e, "/") + "/")));
  const out = [];
  for (p of $.iter(files)) {
    parts = $.split(p, "/");
    if ($.arr($.slice(parts, null, -1)).some((d) => $.in_(d, SKIP_DIRS)) || $.startswith(p, ex) || !os.path.isfile(os.path.join(repo, p))) {
      continue;
    }
    $.append(out, p);
  }
  return $.sorted($.set(out));
}

export function is_env_file(p) {
  const b = os.path.basename(p);
  return (b === ".env" || $.startswith(b, ".env.") || $.endswith(b, ".env"));
}

export function env_template(p) {
  return $.and(is_env_file(p), () => re.search(String.raw`\.(example|sample|template|dist)$`, p) != null);
}

export function line_of(text, pos) {
  return $.plus($.count(text, "\n", 0, pos), 1);
}

/** A value safe to record: no credential-looking text, one line, bounded. */
export function clean(s) {
  s = $.join(" ", $.split($.str(s)));
  return ($.T($.search(SECRETISH, s)) ? "(redacted)" : $.slice(s, null, 160));
}

// ---------------------------------------------------------------- manifests and the stack
export function _dep_names(items) {
  let m;
  const out = [];
  for (const d of $.iter(items)) {
    m = re.match(String.raw`\s*([A-Za-z0-9_.@/\-\[\]]+)`, d);
    if ($.T(m)) {
      $.append(out, $.lower(re.sub(String.raw`\[.*\]`, "", m.group(1))));
    }
  }
  return out;
}

/** {kind, name, deps, scripts} or None. */
export function parse_manifest(path, text) {
  let j, deps, t, p, poetry, g, lines, mod, body, name, targets;
  const b = os.path.basename(path);
  try {
    if (b === "package.json") {
      j = json.loads(text);
      deps = $.sorted($.bitor($.bitor($.set($.get(j, "dependencies", $.dict())), $.set($.get(j, "devDependencies", $.dict()))), $.set($.get(j, "peerDependencies", $.dict()))));
      return $.dict({
        kind: "npm", name: $.get(j, "name", ""), deps: $.arr(deps).map((d) => $.lower(d)),
        scripts: $.dict($.sorted($.items($.or($.get(j, "scripts"), () => $.dict()))).map(([k, v]) => [k, clean(v)])),
      });
    }
    if (b === "pyproject.toml") {
      t = tomllib.loads(text);
      p = $.get(t, "project", $.dict());
      deps = _dep_names($.get(p, "dependencies", []));
      for (const extra of $.iter($.values($.get(p, "optional-dependencies", $.dict())))) {
        deps = $.iadd(deps, _dep_names(extra));
      }
      poetry = $.get($.get(t, "tool", $.dict()), "poetry", $.dict());
      deps = $.iadd(deps, $.arr($.get(poetry, "dependencies", $.dict())).filter((d) => $.lower(d) !== "python").map((d) => $.lower(d)));
      for (g of $.iter($.values($.get(poetry, "group", $.dict())))) {
        deps = $.iadd(deps, $.arr($.get(g, "dependencies", $.dict())).map((d) => $.lower(d)));
      }
      return $.dict({
        kind: "python", name: $.or($.get(p, "name"), () => $.get(poetry, "name", "")), deps: $.sorted($.set(deps)),
        scripts: $.dict($.sorted($.items($.get(p, "scripts", $.dict()))).map(([k, v]) => [k, clean(v)])),
      });
    }
    if ($.T(re.fullmatch(String.raw`requirements[\w.-]*\.txt`, b))) {
      lines = $.splitlines(text).filter((l) => $.strip(l) && !$.startswith($.strip(l), $.tuple(["#", "-"])));
      return $.dict({ kind: "python", name: "", deps: $.sorted($.set(_dep_names(lines))), scripts: $.dict() });
    }
    if (b === "go.mod") {
      mod = re.search(String.raw`(?m)^module\s+(\S+)`, text);
      deps = re.findall(String.raw`(?m)^\s*(?:require\s+)?([a-z0-9.\-]+\.[a-z]+/[\w./\-]+)\s+v`, text);
      return $.dict({ kind: "go", name: ($.T(mod) ? mod.group(1) : ""), deps: $.sorted($.set($.arr(deps).map((d) => $.lower(d)))), scripts: $.dict() });
    }
    if (b === "Cargo.toml") {
      t = tomllib.loads(text);
      deps = $.bitor($.set($.get(t, "dependencies", $.dict())), $.set($.get(t, "dev-dependencies", $.dict())));
      return $.dict({ kind: "rust", name: $.get($.get(t, "package", $.dict()), "name", ""), deps: $.sorted($.arr(deps).map((d) => $.lower(d))), scripts: $.dict() });
    }
    if (b === "pom.xml") {
      body = re.sub("<parent>.*?</parent>", "", text, { flags: re.S });
      name = re.search("<artifactId>([^<]+)</artifactId>", body);
      deps = re.findall("<dependency>.*?<groupId>([^<]+)</groupId>.*?<artifactId>([^<]+)</artifactId>", text, re.S);
      return $.dict({
        kind: "maven", name: ($.T(name) ? name.group(1) : ""),
        deps: $.sorted($.set($.arr(deps).map(([g, a]) => $.lower(`${$.str(g)}:${$.str(a)}`)))), scripts: $.dict(),
      });
    }
    if ($.in_(b, $.tuple(["build.gradle", "build.gradle.kts"]))) {
      deps = re.findall(String.raw`(?:implementation|api|compileOnly|runtimeOnly|testImplementation|kapt|annotationProcessor)\s*\(?\s*['\"]([^:'\"]+):([^:'\"]+)`, text);
      return $.dict({ kind: "gradle", name: "", deps: $.sorted($.set($.arr(deps).map(([g, a]) => $.lower(`${$.str(g)}:${$.str(a)}`)))), scripts: $.dict() });
    }
    if (b === "Gemfile") {
      return $.dict({ kind: "ruby", name: "", deps: $.sorted($.set(re.findall(String.raw`(?m)^\s*gem\s+['\"]([^'\"]+)`, text).map((g) => $.lower(g)))), scripts: $.dict() });
    }
    if (b === "composer.json") {
      j = json.loads(text);
      deps = $.bitor($.set($.get(j, "require", $.dict())), $.set($.get(j, "require-dev", $.dict())));
      return $.dict({ kind: "php", name: $.get(j, "name", ""), deps: $.sorted($.arr(deps).filter((d) => $.in_("/", d)).map((d) => $.lower(d))), scripts: $.dict() });
    }
    if ($.endswith(b, ".csproj")) {
      deps = re.findall(String.raw`<PackageReference\s+Include=\"([^\"]+)\"`, text);
      return $.dict({ kind: "dotnet", name: $.slice(b, null, -7), deps: $.sorted($.set($.arr(deps).map((d) => $.lower(d)))), scripts: $.dict() });
    }
    if ($.in_(b, $.tuple(["Makefile", "makefile", "GNUmakefile"]))) {
      targets = re.findall(String.raw`(?m)^([a-zA-Z][\w.-]*)\s*:(?!=)`, text).filter((t) => !$.in_(t, $.tuple([".PHONY"])));
      return $.dict({ kind: "make", name: "", deps: [], scripts: $.dict($.sorted($.set(targets)).map((t) => [t, $.plus("make ", t)])) });
    }
  } catch ($$e) {
    if ($.is_error($$e, $.ValueError, tomllib.TOMLDecodeError, $.AttributeError)) {
      return $.dict({ kind: "unreadable", name: "", deps: [], scripts: $.dict() });
    } else {
      throw $$e;
    }
  }
  return null;
}

// (dependency, label, category). A key ending in "*" matches a prefix; "a/" style keys match a scope.
export const FRAMEWORKS = [
  $.tuple(["@nestjs/core", "NestJS", "backend"]), $.tuple(["express", "Express", "backend"]), $.tuple(["fastify", "Fastify", "backend"]),
  $.tuple(["koa", "Koa", "backend"]), $.tuple(["hono", "Hono", "backend"]), $.tuple(["next", "Next.js", "web"]), $.tuple(["nuxt", "Nuxt", "web"]),
  $.tuple(["react", "React", "web"]), $.tuple(["vue", "Vue", "web"]), $.tuple(["@angular/core", "Angular", "web"]), $.tuple(["svelte", "Svelte", "web"]),
  $.tuple(["vite", "Vite", "build"]), $.tuple(["django", "Django", "backend"]), $.tuple(["djangorestframework", "Django REST framework", "backend"]),
  $.tuple(["flask", "Flask", "backend"]), $.tuple(["fastapi", "FastAPI", "backend"]), $.tuple(["org.springframework.boot:spring-boot-starter*", "Spring Boot", "backend"]),
  $.tuple(["rails", "Rails", "backend"]), $.tuple(["laravel/framework", "Laravel", "backend"]), $.tuple(["github.com/gin-gonic/gin", "Gin", "backend"]),
  $.tuple(["github.com/labstack/echo*", "Echo", "backend"]), $.tuple(["github.com/gofiber/fiber*", "Fiber", "backend"]),
  $.tuple(["github.com/go-chi/chi*", "chi", "backend"]), $.tuple(["github.com/gorilla/mux", "gorilla/mux", "backend"]),
  $.tuple(["actix-web", "Actix Web", "backend"]), $.tuple(["axum", "Axum", "backend"]), $.tuple(["microsoft.aspnetcore*", "ASP.NET Core", "backend"]),
  $.tuple(["prisma", "Prisma", "data"]), $.tuple(["@prisma/client", "Prisma", "data"]), $.tuple(["typeorm", "TypeORM", "data"]),
  $.tuple(["sequelize", "Sequelize", "data"]), $.tuple(["mongoose", "Mongoose", "data"]), $.tuple(["drizzle-orm", "Drizzle", "data"]),
  $.tuple(["knex", "Knex", "data"]), $.tuple(["sqlalchemy", "SQLAlchemy", "data"]), $.tuple(["alembic", "Alembic migrations", "data"]),
  $.tuple(["gorm.io/gorm", "GORM", "data"]), $.tuple(["org.springframework.boot:spring-boot-starter-data-jpa", "JPA / Hibernate", "data"]),
  $.tuple(["microsoft.entityframeworkcore*", "Entity Framework", "data"]), $.tuple(["flyway*", "Flyway migrations", "data"]),
  $.tuple(["org.flywaydb:flyway-core", "Flyway migrations", "data"]), $.tuple(["org.liquibase:liquibase-core", "Liquibase migrations", "data"]),
  $.tuple(["jest", "Jest", "test"]), $.tuple(["vitest", "Vitest", "test"]), $.tuple(["mocha", "Mocha", "test"]), $.tuple(["pytest", "pytest", "test"]),
  $.tuple(["@playwright/test", "Playwright", "test"]), $.tuple(["playwright", "Playwright", "test"]), $.tuple(["cypress", "Cypress", "test"]),
  $.tuple(["junit:junit", "JUnit", "test"]), $.tuple(["org.junit.jupiter:junit-jupiter*", "JUnit 5", "test"]), $.tuple(["rspec-rails", "RSpec", "test"]),
  $.tuple(["rspec", "RSpec", "test"]), $.tuple(["phpunit/phpunit", "PHPUnit", "test"]), $.tuple(["xunit", "xUnit", "test"]),
];
export const INTEGRATIONS = [
  $.tuple(["stripe", "Stripe", "payments"]), $.tuple(["@stripe/*", "Stripe", "payments"]), $.tuple(["paypal*", "PayPal", "payments"]),
  $.tuple(["@paypal/*", "PayPal", "payments"]), $.tuple(["braintree", "Braintree", "payments"]), $.tuple(["adyen*", "Adyen", "payments"]),
  $.tuple(["@adyen/*", "Adyen", "payments"]), $.tuple(["@aws-sdk/*", "AWS", "cloud"]), $.tuple(["aws-sdk", "AWS", "cloud"]), $.tuple(["boto3", "AWS", "cloud"]),
  $.tuple(["github.com/aws/aws-sdk-go*", "AWS", "cloud"]), $.tuple(["@google-cloud/*", "GCP", "cloud"]), $.tuple(["google-cloud-*", "GCP", "cloud"]),
  $.tuple(["google-auth-library", "GCP", "cloud"]), $.tuple(["cloud.google.com/go*", "GCP", "cloud"]),
  $.tuple(["@azure/*", "Azure", "cloud"]), $.tuple(["azure-*", "Azure", "cloud"]), $.tuple(["firebase", "Firebase", "cloud"]), $.tuple(["firebase-admin", "Firebase", "cloud"]),
  $.tuple(["@kube*", "K8s API", "cloud"]), $.tuple(["kube*", "K8s API", "cloud"]), $.tuple(["k8s.io/client-go", "K8s API", "cloud"]),
  $.tuple(["twilio", "Twilio", "messaging (SMS/voice)"]), $.tuple(["@sendgrid/*", "SendGrid", "email"]), $.tuple(["sendgrid", "SendGrid", "email"]),
  $.tuple(["nodemailer", "SMTP email", "email"]), $.tuple(["postmark", "Postmark", "email"]), $.tuple(["mailgun*", "Mailgun", "email"]),
  $.tuple(["resend", "Resend", "email"]), $.tuple(["kafkajs", "Kafka", "event streaming"]), $.tuple(["confluent-kafka", "Kafka", "event streaming"]),
  $.tuple(["org.springframework.kafka:spring-kafka", "Kafka", "event streaming"]), $.tuple(["github.com/segmentio/kafka-go", "Kafka", "event streaming"]),
  $.tuple(["amqplib", "RabbitMQ", "queue"]), $.tuple(["pika", "RabbitMQ", "queue"]), $.tuple(["bullmq", "BullMQ (Redis queue)", "queue"]),
  $.tuple(["bull", "Bull (Redis queue)", "queue"]), $.tuple(["celery", "Celery", "queue"]), $.tuple(["sidekiq", "Sidekiq", "queue"]),
  $.tuple(["redis", "Redis", "cache"]), $.tuple(["ioredis", "Redis", "cache"]), $.tuple(["github.com/redis/go-redis*", "Redis", "cache"]),
  $.tuple(["pg", "PostgreSQL", "database"]), $.tuple(["postgres", "PostgreSQL", "database"]), $.tuple(["psycopg*", "PostgreSQL", "database"]),
  $.tuple(["asyncpg", "PostgreSQL", "database"]), $.tuple(["github.com/jackc/pgx*", "PostgreSQL", "database"]), $.tuple(["org.postgresql:postgresql", "PostgreSQL", "database"]),
  $.tuple(["mysql", "MySQL", "database"]), $.tuple(["mysql2", "MySQL", "database"]), $.tuple(["pymysql", "MySQL", "database"]), $.tuple(["mysql:mysql-connector-java", "MySQL", "database"]),
  $.tuple(["mongodb", "MongoDB", "database"]), $.tuple(["pymongo", "MongoDB", "database"]), $.tuple(["better-sqlite3", "SQLite", "database"]),
  $.tuple(["@elastic/elasticsearch", "Elasticsearch", "search"]), $.tuple(["elasticsearch", "Elasticsearch", "search"]), $.tuple(["algoliasearch", "Algolia", "search"]),
  $.tuple(["@sentry/*", "Sentry", "observability"]), $.tuple(["sentry-sdk", "Sentry", "observability"]), $.tuple(["dd-trace", "Datadog", "observability"]),
  $.tuple(["@opentelemetry/*", "OpenTelemetry", "observability"]), $.tuple(["opentelemetry-*", "OpenTelemetry", "observability"]),
  $.tuple(["prom-client", "Prometheus metrics", "observability"]), $.tuple(["prometheus-client", "Prometheus metrics", "observability"]),
  $.tuple(["openai", "OpenAI", "AI"]), $.tuple(["@anthropic-ai/sdk", "Anthropic Claude", "AI"]), $.tuple(["anthropic", "Anthropic Claude", "AI"]),
  $.tuple(["langchain*", "LangChain", "AI"]), $.tuple(["@langchain/*", "LangChain", "AI"]), $.tuple(["passport", "Passport (auth)", "auth"]),
  $.tuple(["next-auth", "NextAuth", "auth"]), $.tuple(["auth0*", "Auth0", "auth"]), $.tuple(["@auth0/*", "Auth0", "auth"]), $.tuple(["keycloak*", "Keycloak", "auth"]),
  $.tuple(["@okta/*", "Okta", "auth"]), $.tuple(["jsonwebtoken", "JWT", "auth"]), $.tuple(["pyjwt", "JWT", "auth"]), $.tuple(["@clerk/*", "Clerk", "auth"]),
  $.tuple(["@supabase/supabase-js", "Supabase", "cloud"]), $.tuple(["graphql", "GraphQL", "api"]), $.tuple(["@apollo/*", "Apollo GraphQL", "api"]),
  $.tuple(["@grpc/grpc-js", "gRPC", "api"]), $.tuple(["grpcio", "gRPC", "api"]), $.tuple(["google.golang.org/grpc", "gRPC", "api"]),
  $.tuple(["ws", "WebSocket", "api"]), $.tuple(["socket.io", "Socket.IO", "api"]), $.tuple(["launchdarkly*", "LaunchDarkly (flags)", "feature flags"]),
  $.tuple(["@launchdarkly/*", "LaunchDarkly (flags)", "feature flags"]), $.tuple(["unleash-client", "Unleash (flags)", "feature flags"]),
  $.tuple(["@slack/*", "Slack", "chat"]), $.tuple(["slack-sdk", "Slack", "chat"]), $.tuple(["segment*", "Segment", "analytics"]), $.tuple(["mixpanel*", "Mixpanel", "analytics"]),
];
export function dep_match(dep, key) {
  if ($.endswith(key, "*")) {
    return $.startswith(dep, $.slice(key, null, -1));
  }
  if ($.endswith(key, "/*")) {
    return $.startswith(dep, $.slice(key, null, -1));
  }
  return $.eq(dep, key);
}

export function classify(deps_by_manifest, table) {
  let e;
  const found = $.dict();
  for (const [mpath, deps] of $.iter(deps_by_manifest)) {
    for (const d of $.iter(deps)) {
      for (const [key, label, cat] of $.iter(table)) {
        if ($.T(dep_match(d, key))) {
          e = $.setdefault(found, label, $.dict({ name: label, category: cat, evidence: $.set() }));
          $.add($.at(e, "evidence"), `${$.str(mpath)}: ${$.str(d)}`);
        }
      }
    }
  }
  return $.sorted($.values(found), { key: (e) => $.tuple([$.at(e, "category"), $.at(e, "name")]) }).map((e) => $.dict({ name: $.at(e, "name"), category: $.at(e, "category"), evidence: $.slice($.sorted($.at(e, "evidence")), null, 6) }));
}

// ---------------------------------------------------------------- HTTP routes and screens
export const R_EXPRESS = re.compile("\\b(?:app|router|server|api|fastify|r|route|routes|v1|v2|admin)\\.(get|post|put|patch|delete|all|head|options)\\(\\s*['\\\"`](/[^'\\\"`]*)['\\\"`]", re.I);
export const R_TABLE = re.compile(String.raw`method:\s*['\"](GET|POST|PUT|PATCH|DELETE)['\"]\s*,\s*(?:path|url|route):\s*['\"]([^'\"]+)['\"]`);
export const R_NEST_CTRL = re.compile(String.raw`@Controller\(\s*(?:['\"]([^'\"]*)['\"]|\{[^}]*path:\s*['\"]([^'\"]*)['\"][^}]*\})?\s*\)`);
export const R_NEST = re.compile(String.raw`@(Get|Post|Put|Patch|Delete|All|Head|Options)\(\s*(?:['\"]([^'\"]*)['\"])?\s*\)`);
export const R_PY = re.compile(String.raw`@(\w+)\.(get|post|put|patch|delete|route|api_route|websocket)\(\s*['\"]([^'\"]*)['\"]([^)\n]*)`);
export const R_PY_PREFIX = re.compile(String.raw`(\w+)\s*=\s*(?:APIRouter|Blueprint)\([^)]*?(?:prefix|url_prefix)\s*=\s*['\"]([^'\"]+)['\"]`);
export const R_DJANGO = re.compile(String.raw`\b(?:re_)?path\(\s*r?['\"]([^'\"]*)['\"]\s*,\s*([\w.]+)`);
export const R_SPRING_CLASS = re.compile(String.raw`@RequestMapping\(\s*(?:value\s*=\s*|path\s*=\s*)?\{?\s*\"([^\"]*)\"`);
export const R_SPRING = re.compile(String.raw`@(Get|Post|Put|Patch|Delete|Request)Mapping(?:\(\s*(?:value\s*=\s*|path\s*=\s*)?\{?\s*\"([^\"]*)\"([^)]*)\))?`);
export const R_RAILS = re.compile(String.raw`(?m)^\s*(get|post|put|patch|delete|resources|resource|root)\s+['\":]?([\w/:\-]*)['\"]?`);
export const R_LARAVEL = re.compile(String.raw`Route::(get|post|put|patch|delete|any|resource|apiResource)\(\s*['\"]([^'\"]+)['\"]`);
export const R_ASPNET_CLASS = re.compile(String.raw`\[Route\(\"([^\"]+)\"\)\]`);
export const R_ASPNET = re.compile(String.raw`\[Http(Get|Post|Put|Patch|Delete)(?:\(\"([^\"]*)\"\))?\]`);
export const R_ASPNET_MIN = re.compile(String.raw`\.Map(Get|Post|Put|Patch|Delete)\(\s*\"([^\"]+)\"`);
export const R_GO = re.compile(String.raw`\.(GET|POST|PUT|PATCH|DELETE|Get|Post|Put|Patch|Delete|Handle|HandleFunc|Any)\(\s*\"(/[^\"]*)\"`);
export const R_GO_METHOD = re.compile(String.raw`\.Methods\(\s*\"(\w+)\"`);
export function _join(...parts) {
  const p = ("/" + $.join("/", $.arr(parts).filter((x) => $.T(x) && $.strip(x, "/")).map((x) => $.strip(x, "/"))));
  return (p !== "" ? p : "/");
}

/** [(method, path, framework)] for one file. */
export function routes_in(path, text) {
  let view, server, ctrl, prefix, nx, url, verb, pa, prefixes, obj, rest, ms, cls, base, vm, tail, mm;
  const [out, ext] = [[], $.at(os.path.splitext(path), 1)];
  if ($.in_(ext, $.tuple([".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts"]))) {
    server = re.search(String.raw`\b(express|fastify|koa|hono|@hapi|restify|polka|Router\(|createServer|itty-router)\b`, text);
    for (const m of $.iter(($.T(server) ? $.finditer(R_EXPRESS, text) : $.tuple([])))) {
      // `api.get('/x')` in a browser client is a call, not a route
      $.append(out, $.tuple([$.replace($.upper(m.group(1)), "ALL", "ANY"), m.group(2), "express-style"]));
    }
    for (const m of $.iter($.finditer(R_TABLE, text))) {
      $.append(out, $.tuple([m.group(1), m.group(2), "route table"]));
    }
    ctrl = $.search(R_NEST_CTRL, text);
    if ($.T(ctrl)) {
      prefix = $.or(ctrl.group(1), () => $.or(ctrl.group(2), () => ""));
      for (const m of $.iter($.finditer(R_NEST, text))) {
        $.append(out, $.tuple([$.replace($.upper(m.group(1)), "ALL", "ANY"), _join(prefix, $.or(m.group(2), () => "")), "NestJS"]));
      }
    }
    nx = re.search(String.raw`(?:^|/)app/(?:(.*)/)?route\.(?:t|j)sx?$`, path);
    if ($.T(nx)) {
      url = _join(...$.arr($.split($.or(nx.group(1), () => ""), "/").filter((s) => $.T(s) && !$.T(re.fullmatch(String.raw`\(.*\)`, s))).map((s) => _seg(s))));
      for (verb of $.iter($.sorted($.set(re.findall(String.raw`export\s+(?:async\s+)?(?:function|const)\s+(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\b`, text))))) {
        $.append(out, $.tuple([verb, url, "Next.js"]));
      }
    }
    pa = re.search(String.raw`(?:^|/)pages/api/(.*)\.(?:t|j)sx?$`, path);
    if ($.T(pa)) {
      $.append(out, $.tuple(["ANY", _join("api", ...$.arr($.split(re.sub("/?index$", "", pa.group(1)), "/").map((s) => _seg(s)))), "Next.js"]));
    }
  } else if (ext === ".py") {
    prefixes = $.dict($.findall(R_PY_PREFIX, text));
    for (const m of $.iter($.finditer(R_PY, text))) {
      [obj, verb, url, rest] = $.unpack(m.groups(), 4);
      if (verb === "route") {
        ms = re.findall(String.raw`['\"](GET|POST|PUT|PATCH|DELETE)['\"]`, rest);
        for (const v of $.iter($.or(ms, () => ["GET"]))) {
          $.append(out, $.tuple([v, _join($.get(prefixes, obj, ""), url), "Flask"]));
        }
      } else if ($.in_(verb, $.tuple(["api_route", "websocket"]))) {
        $.append(out, $.tuple([(verb === "websocket" ? "WS" : "ANY"), _join($.get(prefixes, obj, ""), url), "FastAPI"]));
      } else {
        $.append(out, $.tuple([$.upper(verb), _join($.get(prefixes, obj, ""), url), "FastAPI/Flask"]));
      }
    }
    if (os.path.basename(path) === "urls.py") {
      for ([url, view] of $.iter($.findall(R_DJANGO, text))) {
        if (!$.in_("include", view)) {
          $.append(out, $.tuple(["ANY", _join(url), "Django"]));
        }
      }
    }
  } else if ($.in_(ext, $.tuple([".java", ".kt"]))) {
    cls = $.search(R_SPRING_CLASS, text);
    base = ($.T(cls) ? cls.group(1) : "");
    for (const m of $.iter($.finditer(R_SPRING, text))) {
      [verb, url, rest] = [m.group(1), $.or(m.group(2), () => ""), $.or(m.group(3), () => "")];
      if (verb === "Request") {
        if ($.T(cls) && $.eq(m.start(), cls.start())) {
          continue;
        }
        vm = re.search(String.raw`RequestMethod\.(\w+)`, rest);
        verb = ($.T(vm) ? vm.group(1) : "ANY");
      }
      $.append(out, $.tuple([$.upper(verb), _join(base, url), "Spring"]));
    }
  } else if (ext === ".rb" && $.endswith(path, "config/routes.rb")) {
    for ([verb, url] of $.iter($.findall(R_RAILS, text))) {
      if ($.in_(verb, $.tuple(["resources", "resource"]))) {
        $.append(out, $.tuple(["RESOURCE", _join($.lstrip(url, ":")), "Rails"]));
      } else if (verb === "root") {
        $.append(out, $.tuple(["GET", "/", "Rails"]));
      } else {
        $.append(out, $.tuple([$.upper(verb), _join(url), "Rails"]));
      }
    }
  } else if (ext === ".php" && $.in_("Route::", text)) {
    for ([verb, url] of $.iter($.findall(R_LARAVEL, text))) {
      $.append(out, $.tuple([($.in_("esource", verb) ? "RESOURCE" : $.upper(verb)), _join(url), "Laravel"]));
    }
  } else if (ext === ".cs") {
    cls = $.search(R_ASPNET_CLASS, text);
    base = $.replace(($.T(cls) ? cls.group(1) : ""), "[controller]", $.lower(re.sub("Controller$", "", _cls(text))));
    for ([verb, url] of $.iter($.findall(R_ASPNET, text))) {
      $.append(out, $.tuple([$.upper(verb), _join(base, url), "ASP.NET"]));
    }
    for ([verb, url] of $.iter($.findall(R_ASPNET_MIN, text))) {
      $.append(out, $.tuple([$.upper(verb), _join(url), "ASP.NET"]));
    }
  } else if (ext === ".go") {
    for (const m of $.iter($.finditer(R_GO, text))) {
      verb = $.upper(m.group(1));
      if ($.in_(verb, $.tuple(["HANDLE", "HANDLEFUNC", "ANY"]))) {
        tail = $.at($.split($.slice(text, m.end(), $.plus(m.end(), 200)), "\n"), 0);
        mm = $.search(R_GO_METHOD, tail);
        verb = ($.T(mm) ? $.upper(mm.group(1)) : "ANY");
      }
      $.append(out, $.tuple([verb, m.group(2), "Go"]));
    }
  }
  return out;
}

export function _seg(s) {
  const m = re.fullmatch(String.raw`\[+\.{0,3}(\w+)\]+`, s);
  return ($.T(m) ? $.plus(":", m.group(1)) : s);
}

export function _cls(text) {
  const m = re.search(String.raw`class\s+(\w+)`, text);
  return ($.T(m) ? m.group(1) : "");
}

/** Routes from an OpenAPI/Swagger file (JSON or YAML, without a YAML library). */
export function openapi_routes(path, text) {
  let ops, j, url, in_paths, base, m;
  const out = [];
  if ($.endswith(path, ".json")) {
    try {
      j = json.loads(text);
    } catch ($$e) {
      if ($.is_error($$e, $.ValueError)) {
        return out;
      } else {
        throw $$e;
      }
    }
    for ([url, ops] of $.iter($.items($.or($.get(j, "paths"), () => $.dict())))) {
      for (const verb of $.iter(ops)) {
        if ($.in_($.upper(verb), HTTP)) {
          $.append(out, $.tuple([$.upper(verb), url, "OpenAPI"]));
        }
      }
    }
    return out;
  }
  [in_paths, url, base] = [false, null, null];
  for (const line of $.iter($.splitlines(text))) {
    if ($.T(re.match(String.raw`^paths:\s*$`, line))) {
      in_paths = true;
      continue;
    }
    if (in_paths && $.T(re.match(String.raw`^\S`, line))) {
      break;
    }
    if (!in_paths) {
      continue;
    }
    m = re.match(String.raw`^(\s+)['\"]?(/[^'\":]*)['\"]?:\s*$`, line);
    if ($.T(m) && (base == null || $.eq($.len(m.group(1)), base))) {
      [base, url] = [$.len(m.group(1)), m.group(2)];
      continue;
    }
    m = re.match(String.raw`^\s+(get|post|put|patch|delete|head|options):`, line);
    if ($.T(m) && $.T(url) && base != null && $.gt(($.len(line) - $.len($.lstrip(line))), base)) {
      $.append(out, $.tuple([$.upper(m.group(1)), url, "OpenAPI"]));
    }
  }
  return out;
}

export const R_REACT_ROUTE = re.compile(String.raw`<Route\b[^>]*\bpath=['\"{]+([^'\"}]+)`);
export const R_ROUTER_OBJ = re.compile(String.raw`\{\s*path:\s*['\"]([^'\"]*)['\"]\s*,\s*(?:component|element|loadComponent|loadChildren|redirectTo|children)`);
export const R_VIEW_FILE = re.compile(String.raw`(?:^|/)([A-Z]\w*(?:View|Page|Screen))\.(?:tsx|jsx|vue|svelte|dart|swift|kt)$`);
export function screens_in(path, text) {
  let segs;
  const out = [];
  const nx = re.search(String.raw`(?:^|/)app/(?:(.*)/)?page\.(?:t|j)sx?$`, path);
  if ($.T(nx)) {
    segs = $.split($.or(nx.group(1), () => ""), "/");
    $.append(out, $.tuple([_join(...$.arr(segs.filter((s) => $.T(s) && !$.T(re.fullmatch(String.raw`\(.*\)`, s))).map((s) => _seg(s)))), "Next.js page"]));
  }
  const pg = re.search(String.raw`(?:^|/)pages/(?!api/)(.*)\.(?:t|j)sx?$`, path);
  if ($.T(pg) && !$.T(re.search("(?:^|/)_(app|document|error)$", pg.group(1)))) {
    $.append(out, $.tuple([_join(...$.arr($.split(re.sub("/?index$", "", pg.group(1)), "/").map((s) => _seg(s)))), "Next.js page"]));
  }
  for (const url of $.iter($.findall(R_REACT_ROUTE, text))) {
    $.append(out, $.tuple([_join(url), "router"]));
  }
  if ($.T(re.search(String.raw`\b(createRouter|RouterModule|Routes|createBrowserRouter|VueRouter)\b`, text))) {
    for (const url of $.iter($.findall(R_ROUTER_OBJ, text))) {
      $.append(out, $.tuple([_join(url), "router"]));
    }
  }
  const v = $.search(R_VIEW_FILE, path);
  if ($.T(v) && !$.T($.search(TEST_FILE, path))) {
    $.append(out, $.tuple([v.group(1), "view component"]));
  }
  return out;
}

// ---------------------------------------------------------------- data: entities, tables, enums
export function _ent(name, source, path, table = null) {
  return $.dict({ name: name, table: $.or(table, () => ""), source: source, file: path, fields: [], checks: [] });
}

export function _field(name, typ, nullable = null, pk = false, ref = "", unique = false) {
  return $.dict({ name: name, type: $.slice(clean(typ), null, 40), nullable: nullable, pk: pk, ref: ref, unique: unique });
}

export function _ident(s) {
  s = $.strip($.strip(s), "\"`[]");
  return re.sub(String.raw`^(public|dbo)\.`, "", $.replace($.replace(s, "\".\"", "."), "`.`", "."));
}

export function _split_top(body) {
  let [items, depth, cur] = [[], 0, ""];
  for (const ch of $.iter(body)) {
    if (ch === "(") {
      depth += 1;
    } else if (ch === ")") {
      depth -= 1;
    }
    if (ch === "," && depth === 0) {
      $.append(items, cur);
      cur = "";
    } else {
      cur = $.iadd(cur, ch);
    }
  }
  if ($.strip(cur)) {
    $.append(items, cur);
  }
  return items.filter((i) => $.strip(i)).map((i) => $.strip(i));
}

export const R_CREATE = re.compile("CREATE\\s+(?:UNLOGGED\\s+|TEMP(?:ORARY)?\\s+)?TABLE\\s+(?:IF\\s+NOT\\s+EXISTS\\s+)?([\\w.\\\"`\\[\\]]+)\\s*\\(", re.I);
export const R_ENUM_TYPE = re.compile(String.raw`CREATE\s+TYPE\s+([\w.\"]+)\s+AS\s+ENUM\s*\(([^)]*)\)`, re.I);
/** Apply one SQL file's DDL to `tables` ({name: entity}) and `enums`; migrations apply in order. */
export function sql_schema(path, text, tables = null, enums = null) {
  let col, name, depth, i, e, head, pk, fk, uq, ck, cols, c, ucols, parts, rest, typ, ref, t, body, f;
  tables = (tables == null ? $.dict() : tables);
  enums = (enums == null ? [] : enums);
  text = re.sub(String.raw`--[^\n]*`, "", text);
  text = re.sub(String.raw`/\*.*?\*/`, "", text, { flags: re.S });
  for (const m of $.iter($.finditer(R_CREATE, text))) {
    name = _ident(m.group(1));
    [depth, i] = [1, m.end()];
    while ($.lt(i, $.len(text)) && $.T(depth)) {
      depth = $.iadd(depth, $.get($.dict({ "(": 1, ")": -1 }), $.at(text, i), 0));
      i = $.iadd(i, 1);
    }
    e = _ent(name, "sql", path, name);
    for (const item of $.iter(_split_top($.slice(text, m.end(), $.minus(i, 1))))) {
      head = $.upper($.at($.split(item), 0));
      if ($.in_(head, $.tuple(["CONSTRAINT", "PRIMARY", "FOREIGN", "UNIQUE", "CHECK", "KEY", "INDEX", "EXCLUDE"]))) {
        pk = re.search(String.raw`PRIMARY\s+KEY\s*\(([^)]*)\)`, item, re.I);
        fk = re.search("FOREIGN\\s+KEY\\s*\\(([^)]*)\\)\\s*REFERENCES\\s+([\\w.\\\"`\\[\\]]+)", item, re.I);
        uq = re.match(String.raw`(?:CONSTRAINT\s+\S+\s+)?UNIQUE\s*\(([^)]*)\)`, item, re.I);
        ck = re.search(String.raw`CHECK\s*\((.*)\)`, item, $.bitor(re.I, re.S));
        cols = $.dict($.arr($.at(e, "fields")).map((f) => [$.at(f, "name"), f]));
        if ($.T(pk)) {
          for (c of $.iter($.split(pk.group(1), ","))) {
            if ($.in_(_ident(c), cols)) {
              $.put($.at(cols, _ident(c)), "pk", true);
            }
          }
        }
        if ($.T(fk)) {
          for (c of $.iter($.split(fk.group(1), ","))) {
            if ($.in_(_ident(c), cols)) {
              $.put($.at(cols, _ident(c)), "ref", _ident(fk.group(2)));
            }
          }
        }
        if ($.T(uq)) {
          // only a single-column UNIQUE makes that column unique on its own
          ucols = $.split(uq.group(1), ",").map((c) => _ident(c));
          if ($.len(ucols) === 1 && $.in_($.at(ucols, 0), cols)) {
            $.put($.at(cols, $.at(ucols, 0)), "unique", true);
          } else if ($.len(ucols) > 1) {
            $.append($.at(e, "checks"), (("unique (" + $.join(", ", ucols)) + ")"));
          }
        }
        if ($.T(ck)) {
          $.append($.at(e, "checks"), clean(ck.group(1)));
        }
        continue;
      }
      parts = $.split(item, null, 2);
      if ($.len(parts) < 2) {
        continue;
      }
      rest = $.slice(item, $.len($.at(parts, 0)));
      typ = re.match(String.raw`\s*([\w\s]+?(?:\([^)]*\))?)(?=\s+(?:NOT|NULL|DEFAULT|PRIMARY|REFERENCES|UNIQUE|CHECK|GENERATED|CONSTRAINT|COLLATE|AUTO_INCREMENT|IDENTITY)\b|\s*$)`, rest, re.I);
      ref = re.search("REFERENCES\\s+([\\w.\\\"`\\[\\]]+)", rest, re.I);
      ck = re.search(String.raw`CHECK\s*\((.*)\)`, rest, $.bitor(re.I, re.S));
      if ($.T(ck)) {
        $.append($.at(e, "checks"), clean(ck.group(1)));
      }
      $.append($.at(e, "fields"), _field(_ident($.at(parts, 0)), $.strip(($.T(typ) ? typ.group(1) : $.at(parts, 1))), !$.T(re.search(String.raw`NOT\s+NULL|PRIMARY\s+KEY`, rest, re.I)), $.bool(re.search(String.raw`PRIMARY\s+KEY`, rest, re.I)), ($.T(ref) ? _ident(ref.group(1)) : ""), $.bool(re.search(String.raw`\bUNIQUE\b`, rest, re.I))));
    }
    $.put(tables, name, e);
  }
  for (const m of $.iter(re.finditer("ALTER\\s+TABLE\\s+(?:ONLY\\s+)?(?:IF\\s+EXISTS\\s+)?([\\w.\\\"`\\[\\]]+)\\s+(.*?);", text, $.bitor(re.I, re.S)))) {
    t = $.get(tables, _ident(m.group(1)));
    if (!$.T(t)) {
      continue;
    }
    body = m.group(2);
    for ([col, typ] of $.iter(re.findall("ADD\\s+(?:COLUMN\\s+)?(?:IF\\s+NOT\\s+EXISTS\\s+)?([\\w\\\"`]+)\\s+([\\w]+(?:\\([^)]*\\))?)", body, re.I))) {
      if (!$.in_($.upper(col), $.tuple(["CONSTRAINT", "PRIMARY", "FOREIGN", "UNIQUE", "CHECK", "INDEX"]))) {
        $.append($.at(t, "fields"), _field(_ident(col), typ, !$.T(re.search(String.raw`NOT\s+NULL`, body, re.I))));
      }
    }
    for (const col of $.iter(re.findall("DROP\\s+(?:COLUMN\\s+)?(?:IF\\s+EXISTS\\s+)?([\\w\\\"`]+)", body, re.I))) {
      $.put(t, "fields", $.arr($.at(t, "fields")).filter((f) => !$.eq($.at(f, "name"), _ident(col))));
    }
    fk = re.search("FOREIGN\\s+KEY\\s*\\(([^)]*)\\)\\s*REFERENCES\\s+([\\w.\\\"`\\[\\]]+)", body, re.I);
    if ($.T(fk)) {
      for (f of $.iter($.at(t, "fields"))) {
        if ($.in_($.at(f, "name"), $.split(fk.group(1), ",").map((c) => _ident(c)))) {
          $.put(f, "ref", _ident(fk.group(2)));
        }
      }
    }
    ck = re.search(String.raw`CHECK\s*\((.*)\)`, body, $.bitor(re.I, re.S));
    if ($.T(ck)) {
      $.append($.at(t, "checks"), clean(ck.group(1)));
    }
  }
  for (name of $.iter(re.findall("DROP\\s+TABLE\\s+(?:IF\\s+EXISTS\\s+)?([\\w.\\\"`\\[\\]]+)", text, re.I))) {
    $.pop(tables, _ident(name), null);
  }
  for (const m of $.iter($.finditer(R_ENUM_TYPE, text))) {
    $.append(enums, $.dict({ name: _ident(m.group(1)), values: re.findall("'([^']*)'", m.group(2)), file: path, source: "sql" }));
  }
  return $.tuple([tables, enums]);
}

export function prisma_schema(path, text) {
  let mp, e, rel, m, fname, typ, mod, attrs, vals;
  const [ents, enums] = [[], []];
  const models = $.set(re.findall(String.raw`(?m)^model\s+(\w+)`, text));
  for (const [name, body] of $.iter(re.findall(String.raw`(?ms)^model\s+(\w+)\s*\{(.*?)^\}`, text))) {
    mp = re.search(String.raw`@@map\(\s*\"([^\"]+)\"`, body);
    e = _ent(name, "prisma", path, ($.T(mp) ? mp.group(1) : name));
    rel = $.dict();  // foreign key column -> the model it points at
    for (const [model, fields] of $.iter(re.findall(String.raw`\w+\s+(\w+)\??\s+@relation\([^)]*fields:\s*\[([^\]]*)\]`, body))) {
      for (const f of $.iter($.split(fields, ","))) {
        $.put(rel, $.strip(f), model);
      }
    }
    for (const line of $.iter($.splitlines(body))) {
      m = re.match(String.raw`\s*(\w+)\s+(\w+)(\?|\[\])?\s*(.*)`, line);
      if (!$.T(m) || $.startswith($.strip(line), $.tuple(["//", "@@"]))) {
        continue;
      }
      [fname, typ, mod, attrs] = $.unpack(m.groups(), 4);
      if ($.in_(typ, models)) {
        continue;  // the relation side; the foreign key column carries `ref`
      }
      $.append($.at(e, "fields"), _field(fname, typ, mod === "?", $.in_("@id", attrs), $.get(rel, fname, ""), $.in_("@unique", attrs)));
    }
    $.append(ents, e);
  }
  for (const [name, body] of $.iter(re.findall(String.raw`(?ms)^enum\s+(\w+)\s*\{(.*?)^\}`, text))) {
    vals = $.list(re.findall(String.raw`(?m)^\s*(\w+)`, body));
    $.append(enums, $.dict({ name: name, values: vals, file: path, source: "prisma" }));
  }
  return $.tuple([ents, enums]);
}

/** Lines after a decorator/annotation block: [(decorator text, name, type)]. */
export function _decorated_class_fields(text, decorators, field_re) {
  let s, m;
  let [out, pending] = [[], []];
  for (const line of $.iter($.splitlines(text))) {
    s = $.strip(line);
    if ($.startswith(s, "@")) {
      $.append(pending, s);
      continue;
    }
    m = $.match(field_re, s);
    if ($.T(m) && $.T(pending) && $.arr(pending).some((p) => $.arr(decorators).some((d) => $.T(re.match(`@${$.str(d)}\\b`, p))))) {
      $.append(out, $.tuple([$.join(" ", pending), m.group("name"), m.group("type")]));
    }
    if (s && !$.startswith(s, $.tuple(["//", "*", "/*"]))) {
      pending = (!$.startswith(s, "@") ? [] : pending);
    }
  }
  return out;
}

export const TYPEORM_DECOS = $.tuple([
  "PrimaryGeneratedColumn", "PrimaryColumn", "Column", "CreateDateColumn", "UpdateDateColumn",
  "DeleteDateColumn", "ManyToOne", "OneToOne", "VersionColumn",
]);
export function typeorm_entities(path, text) {
  let ref;
  const m = re.search(String.raw`@Entity\(\s*(?:['\"](\w+)['\"]|\{[^}]*name:\s*['\"](\w+)['\"][^}]*\})?\s*\)\s*(?:export\s+)?(?:default\s+)?class\s+(\w+)`, text);
  if (!$.T(m)) {
    return [];
  }
  const e = _ent(m.group(3), "TypeORM", path, $.or(m.group(1), () => $.or(m.group(2), () => "")));
  const rx = re.compile(String.raw`(?P<name>\w+)[!?]?\s*:\s*(?P<type>[\w<>\[\]| .]+?)\s*[;=]`);
  for (const [deco, name, typ] of $.iter(_decorated_class_fields($.slice(text, m.end()), TYPEORM_DECOS, rx))) {
    ref = re.search(String.raw`@(?:ManyToOne|OneToOne)\(\s*\(\)\s*=>\s*(\w+)`, deco);
    $.append($.at(e, "fields"), _field(name, typ, ($.in_("nullable: true", deco) || $.in_("| null", typ)), $.in_("Primary", deco), ($.T(ref) ? ref.group(1) : ""), $.in_("unique: true", deco)));
  }
  return [e];
}

export function jpa_entities(path, text) {
  let s, m, name, typ, deco, ref, strict;
  if (!$.T(re.search(String.raw`@Entity\b`, text))) {
    return [];
  }
  const cm = re.search(String.raw`(?:class|data class)\s+(\w+)`, text);
  const tm = re.search(String.raw`@Table\(\s*name\s*=\s*\"(\w+)\"`, text);
  const e = _ent(($.T(cm) ? cm.group(1) : os.path.basename(path)), "JPA", path, ($.T(tm) ? tm.group(1) : ""));
  const rx = re.compile(String.raw`(?:private|protected|public)?\s*(?:val|var)?\s*(?:(?P<type>[\w<>, ?.]+?)\s+(?P<name>\w+)\s*[;=]|(?P<kname>\w+)\s*:\s*(?P<ktype>[\w<>?, .]+))`);
  let pending = [];
  for (const line of $.iter($.splitlines($.slice(text, ($.T(cm) ? cm.end() : 0))))) {
    s = $.strip(line);
    if ($.startswith(s, "@")) {
      $.append(pending, s);
      continue;
    }
    m = $.match(rx, s);
    if ($.T(m) && (pending.length > 0 || $.T(re.match(String.raw`(private|protected|public)\s`, s))) && !$.T(re.search(String.raw`\(.*\)\s*\{|\bstatic\b`, s))) {
      name = $.or(m.group("name"), () => m.group("kname"));
      typ = $.or(m.group("type"), () => $.or(m.group("ktype"), () => ""));
      deco = $.join(" ", pending);
      if ($.T(name) && !$.in_("@Transient", deco) && !$.in_("@OneToMany", deco) && !$.in_("@ManyToMany", deco)) {
        ref = ($.T(re.search("@(ManyToOne|OneToOne)", deco)) ? $.strip(typ) : "");
        strict = re.search(String.raw`nullable\s*=\s*false|@Id\b|@NotNull|@NonNull`, deco);
        $.append($.at(e, "fields"), _field(name, $.strip(typ), ($.T(strict) ? false : ($.endswith($.strip(typ), "?") ? true : null)), $.in_("@Id", deco), ref, $.in_("unique = true", deco)));
      }
    }
    if (s) {
      pending = [];
    }
  }
  return [e];
}

/** SQLAlchemy (Column / mapped_column), SQLModel (table=True) and Django models. */
export function python_models(path, text) {
  let m, name, bases, django, sqla, sqlm, body, b, tn, e, dm, fname, kind, args, ref, r, sm, mapped, t, typ, fk;
  const out = [];
  const lines = $.splitlines(text);
  for (const [i, line] of $.iter($.enumerate(lines))) {
    m = re.match(String.raw`class\s+(\w+)\(([^)]*)\)\s*:`, line);
    if (!$.T(m)) {
      continue;
    }
    [name, bases] = $.unpack(m.groups(), 2);
    django = $.and(re.search(String.raw`\bmodels\.Model\b|\bModel\b`, bases), () => $.in_("models.", text));
    sqla = $.and(re.search(String.raw`\b(Base|db\.Model|DeclarativeBase|Model)\b`, bases), () => re.search(String.raw`Column\(|mapped_column\(`, text));
    sqlm = $.in_("table=True", bases);
    if (!($.T(django) || $.T(sqla) || sqlm) || $.T(re.search(String.raw`\bEnum\b`, bases))) {
      continue;
    }
    body = [];
    for (const l of $.iter($.slice(lines, $.plus(i, 1)))) {
      if ($.strip(l) && !$.startswith(l, $.tuple([" ", "\t"]))) {
        break;
      }
      $.append(body, l);
    }
    b = $.join("\n", body);
    tn = re.search(String.raw`__tablename__\s*=\s*['\"](\w+)['\"]|db_table\s*=\s*['\"](\w+)['\"]`, b);
    e = _ent(name, ($.T(django) && !$.T(sqla) ? "Django" : (sqlm ? "SQLModel" : "SQLAlchemy")), path, ($.T(tn) ? $.or(tn.group(1), () => tn.group(2)) : ""));
    for (const l of $.iter(body)) {
      dm = re.match(String.raw`\s+(\w+)\s*=\s*models\.(\w+)\((.*)`, l);
      if ($.T(dm)) {
        [fname, kind, args] = $.unpack(dm.groups(), 3);
        if (kind === "ManyToManyField") {
          continue;
        }
        ref = "";
        if ($.in_(kind, $.tuple(["ForeignKey", "OneToOneField"]))) {
          r = re.match(String.raw`\s*['\"]?([\w.]+)['\"]?`, args);
          ref = ($.T(r) ? $.at($.split(r.group(1), "."), -1) : "");
          ref = (ref === "self" ? name : ref);
        }
        $.append($.at(e, "fields"), _field(fname, kind, $.in_("null=True", args), $.in_("primary_key=True", args), ref, $.in_("unique=True", args)));
        continue;
      }
      sm = re.match(String.raw`\s+(\w+)\s*(?::\s*(?:Mapped|Optional)?\[?([^\]=]*)\]*)?\s*=\s*(?:db\.|sa\.)?(Column|mapped_column|Field)\((.*)`, l);
      if ($.T(sm)) {
        [fname, mapped, kind, args] = $.unpack(sm.groups(), 4);
        if ($.startswith(fname, "__")) {
          continue;
        }
        t = re.match(String.raw`\s*(?:db\.|sa\.)?(\w+)`, args);
        typ = ($.strip($.or(mapped, () => "")) || ($.T(t) ? t.group(1) : ""));
        fk = $.or(re.search(String.raw`ForeignKey\(\s*['\"](\w+)\.`, args), () => re.search(String.raw`foreign_key\s*=\s*['\"](\w+)\.`, args));
        $.append($.at(e, "fields"), _field(fname, typ, ($.in_("nullable=False", args) || $.in_("primary_key=True", args) ? false : ($.in_("Optional", l) || ($.in_("None", $.or(mapped, () => "")) || null))), $.in_("primary_key=True", args), ($.T(fk) ? fk.group(1) : ""), $.in_("unique=True", args)));
      }
    }
    if ($.T($.at(e, "fields"))) {
      $.append(out, e);
    }
  }
  return out;
}

export function rails_schema(path, text) {
  let e, ref, col;
  const out = [];
  for (const [name, body] of $.iter(re.findall(String.raw`(?ms)create_table\s+\"(\w+)\"[^\n]*do\s*\|t\|(.*?)^\s*end`, text))) {
    e = _ent(name, "Rails", path, name);
    if (!$.in_("id: false", body)) {
      $.append($.at(e, "fields"), _field("id", "bigint", false, true));
    }
    for (const [kind, fname, rest] of $.iter(re.findall(String.raw`t\.(\w+)\s+\"(\w+)\"(.*)`, body))) {
      if (kind === "index") {
        continue;
      }
      ref = ($.in_(kind, $.tuple(["references", "belongs_to"])) ? $.plus(fname, "s") : "");
      $.append($.at(e, "fields"), _field($.plus(fname, (ref ? "_id" : "")), (ref ? "bigint" : kind), !$.in_("null: false", rest), undefined, ref));
    }
    $.append(out, e);
  }
  const tables = $.dict(out.map((e) => [$.at(e, "name"), e]));
  for (const [frm, to, rest] of $.iter(re.findall(String.raw`add_foreign_key\s+\"(\w+)\",\s*\"(\w+)\"(.*)`, text))) {
    col = re.search(String.raw`column:\s*\"(\w+)\"`, rest);
    col = ($.T(col) ? col.group(1) : ($.rstrip(to, "s") + "_id"));
    for (const f of $.iter($.at($.get(tables, frm, $.dict({ fields: [] })), "fields"))) {
      if ($.eq($.at(f, "name"), col)) {
        $.put(f, "ref", to);
      }
    }
  }
  return out;
}

/** Mongoose schemas and Sequelize models: names and fields only. */
export function odm_entities(path, text) {
  let name, e, body, ref;
  const out = [];
  const model = re.search(String.raw`model\(\s*['\"](\w+)['\"]`, text);
  for (const m of $.iter(re.finditer(String.raw`new\s+(?:mongoose\.)?Schema(?:<[^>]*>)?\(\s*\{`, text))) {
    name = ($.T(model) ? model.group(1) : $.at(os.path.splitext(os.path.basename(path)), 0));
    e = _ent(name, "Mongoose", path);
    body = $.slice(text, m.end(), $.plus(m.end(), 4000));
    for (const [fname, typ] of $.iter(re.findall(String.raw`(?m)^\s{2,4}(\w+)\s*:\s*(?:\{\s*type:\s*)?\[?\s*(String|Number|Boolean|Date|Buffer|Map|ObjectId|Schema\.Types\.\w+|mongoose\.Schema\.Types\.\w+)`, body))) {
      ref = re.search(`${$.str(fname)}\\s*:\\s*\\{[^}]*ref:\\s*['\\"](\\w+)['\\"]`, body);
      $.append($.at(e, "fields"), _field(fname, $.at($.split(typ, "."), -1), undefined, undefined, ($.T(ref) ? ref.group(1) : "")));
    }
    if ($.T($.at(e, "fields"))) {
      $.append(out, e);
    }
  }
  for (const m of $.iter(re.finditer(String.raw`(?:sequelize|db)\.define\(\s*['\"](\w+)['\"]\s*,\s*\{|(\w+)\.init\(\s*\{`, text))) {
    name = $.or(m.group(1), () => m.group(2));
    if ($.T(m.group(2)) && !$.T(re.search(`class\\s+${$.str(name)}\\s+extends\\s+Model`, text))) {
      continue;
    }
    e = _ent(name, "Sequelize", path);
    body = $.slice(text, m.end(), $.plus(m.end(), 4000));
    for (const [fname, typ] of $.iter(re.findall(String.raw`(?m)^\s{2,6}(\w+)\s*:\s*(?:\{\s*type:\s*)?(?:DataTypes|Sequelize)\.(\w+)`, body))) {
      $.append($.at(e, "fields"), _field(fname, typ, undefined, $.bool(re.search(`${$.str(fname)}\\s*:\\s*\\{[^}]*primaryKey:\\s*true`, body))));
    }
    if ($.T($.at(e, "fields"))) {
      $.append(out, e);
    }
  }
  return out;
}

export function go_gorm(path, text) {
  let e;
  if (!$.in_("gorm", text)) {
    return [];
  }
  const out = [];
  for (const [name, body] of $.iter(re.findall(String.raw`type\s+(\w+)\s+struct\s*\{(.*?)\n\}`, text, re.S))) {
    if (!$.in_("gorm", body) && !$.in_("gorm.Model", body)) {
      continue;
    }
    e = _ent(name, "GORM", path);
    if ($.in_("gorm.Model", body)) {
      $.append($.at(e, "fields"), _field("ID", "uint", false, true));
    }
    for (const [fname, typ, tag] of $.iter(re.findall("(?m)^\\s+(\\w+)\\s+([\\w.*\\[\\]]+)\\s*(`[^`]*`)?", body))) {
      if (fname === "gorm") {
        continue;
      }
      $.append($.at(e, "fields"), _field(fname, typ, ($.startswith(typ, "*") || null), ($.in_("primaryKey", $.or(tag, () => "")) || fname === "ID"), undefined, $.in_("unique", $.or(tag, () => ""))));
    }
    $.append(out, e);
  }
  return out;
}

export function ef_entities(files_text) {
  let m, e;
  let names = $.set();
  for (const [p, t] of $.iter(files_text)) {
    names = $.ior(names, $.set(re.findall(String.raw`DbSet<(\w+)>`, t)));
  }
  const out = [];
  for (const [p, t] of $.iter(files_text)) {
    for (const name of $.iter($.sorted(names))) {
      m = re.search(`class\\s+${$.str(name)}\\b[^{]*\\{(.*?)\\n\\}`, t, re.S);
      if ($.T(m)) {
        e = _ent(name, "Entity Framework", p);
        for (const [typ, fname] of $.iter(re.findall(String.raw`public\s+(?:virtual\s+)?([\w<>?\[\]]+)\s+(\w+)\s*\{\s*get;`, m.group(1)))) {
          if (!$.startswith(typ, $.tuple(["ICollection", "List", "IEnumerable"]))) {
            $.append($.at(e, "fields"), _field(fname, typ, $.endswith(typ, "?"), $.in_(fname, $.tuple(["Id", $.plus(name, "Id")]))));
          }
        }
        $.append(out, e);
      }
    }
  }
  return out;
}

/** Named value sets: lifecycles, kinds and roles the business vocabulary is made of. */
export function enums_in(path, text) {
  let typ, vals;
  const [out, ext] = [[], $.at(os.path.splitext(path), 1)];
  if ($.in_(ext, $.tuple([".ts", ".tsx", ".mts"]))) {
    for (const [name, body] of $.iter(re.findall(String.raw`\benum\s+(\w+)\s*\{([^}]*)\}`, text))) {
      $.append(out, $.tuple([name, re.findall(String.raw`(\w+)\s*(?:=|,|$)`, body)]));
    }
    for (const [name, body] of $.iter(re.findall(String.raw`\btype\s+(\w+)\s*=\s*((?:\s*\|?\s*['\"][\w\- ]+['\"])+)\s*;?`, text))) {
      vals = re.findall(String.raw`['\"]([\w\- ]+)['\"]`, body);
      if ($.len(vals) >= 2) {
        $.append(out, $.tuple([name, vals]));
      }
    }
    for (const [name, body] of $.iter(re.findall(String.raw`(?:const\s+)?(\w+)\s*=\s*z\.enum\(\s*\[([^\]]*)\]`, text))) {
      $.append(out, $.tuple([name, re.findall(String.raw`['\"]([\w\- ]+)['\"]`, body)]));
    }
  } else if (ext === ".py") {
    for (const m of $.iter(re.finditer(String.raw`(?m)^class\s+(\w+)\((?:[\w.]*,\s*)?(?:enum\.)?(?:Str|Int)?Enum\)\s*:\s*\n((?:[ \t]+.*\n?)+)`, text))) {
      $.append(out, $.tuple([m.group(1), re.findall(String.raw`(?m)^\s+([A-Za-z_]\w*)\s*=`, m.group(2))]));
    }
    for (const [name, body] of $.iter(re.findall(String.raw`(\w+)\s*=\s*\[\s*((?:\(\s*['\"][\w-]+['\"]\s*,\s*[^)]*\)\s*,?\s*)+)\]`, text))) {
      if ($.isupper(name) || $.endswith(name, $.tuple(["CHOICES", "choices"]))) {
        $.append(out, $.tuple([name, re.findall(String.raw`\(\s*['\"]([\w-]+)['\"]`, body)]));
      }
    }
  } else if ($.in_(ext, $.tuple([".java", ".kt", ".cs", ".swift", ".dart"]))) {
    for (const [name, body] of $.iter(re.findall(String.raw`\benum\s+(?:class\s+)?(\w+)\s*(?:\([^)]*\))?\s*(?::\s*\w+\s*)?\{([^}]*)\}`, text))) {
      vals = re.findall(String.raw`(?m)(?:^|,)\s*(?:case\s+)?([A-Z][A-Za-z0-9_]*)\b`, $.at($.split(body, ";"), 0));
      $.append(out, $.tuple([name, vals]));
    }
  } else if (ext === ".rb") {
    for (const [name, body] of $.iter(re.findall(String.raw`enum\s+:?(\w+)(?::|,)\s*\{([^}]*)\}`, text))) {
      $.append(out, $.tuple([name, re.findall(String.raw`(\w+):`, body)]));
    }
  } else if (ext === ".go") {
    for ([typ, vals] of $.iter($.items(_go_consts(text)))) {
      if ($.len(vals) >= 2) {
        $.append(out, $.tuple([typ, vals]));
      }
    }
  } else if (ext === ".php") {
    for (const [name, body] of $.iter(re.findall(String.raw`\benum\s+(\w+)(?:\s*:\s*\w+)?\s*\{([^}]*)\}`, text))) {
      $.append(out, $.tuple([name, re.findall(String.raw`case\s+(\w+)`, body)]));
    }
  }
  return out.filter(([n, vals]) => $.T(vals)).map(([n, vals]) => $.dict({ name: n, values: $.slice($.arr(vals).filter((v) => $.T(v)), null, 30), file: path, source: $.lstrip(ext, ".") }));
}

export function _go_consts(text) {
  const out = $.dict();
  for (const block of $.iter(re.findall(String.raw`const\s*\((.*?)\)`, text, re.S))) {
    for (const [name, typ] of $.iter(re.findall(String.raw`(?m)^\s*(\w+)\s+([A-Z]\w*)\s*=`, block))) {
      $.append($.setdefault(out, typ, []), name);
    }
  }
  return out;
}

// ---------------------------------------------------------------- messaging, env, infra, CI
export const MSG = [
  $.tuple([re.compile(String.raw`@KafkaListener\(\s*topics\s*=\s*\{?\s*\"([^\"]+)\"`), "Kafka", "consume"]),
  $.tuple([re.compile(String.raw`\btopics?\s*:\s*\[?\s*['\"]([\w.\-]+)['\"]`), "Kafka/topic", "uses"]),
  $.tuple([re.compile(String.raw`\.subscribe\(\s*\{\s*topics?:\s*\[?\s*['\"]([\w.\-]+)['\"]`), "Kafka", "consume"]),
  $.tuple([re.compile(String.raw`@(?:EventPattern|MessagePattern)\(\s*['\"]([^'\"]+)['\"]`), "NestJS microservice", "consume"]),
  $.tuple([re.compile(String.raw`assertQueue\(\s*['\"]([^'\"]+)['\"]`), "RabbitMQ", "uses"]),
  $.tuple([re.compile(String.raw`@RabbitListener\(\s*queues\s*=\s*\{?\s*\"([^\"]+)\"`), "RabbitMQ", "consume"]),
  $.tuple([re.compile(String.raw`queue_declare\(\s*queue\s*=\s*['\"]([^'\"]+)['\"]`), "RabbitMQ", "uses"]),
  $.tuple([re.compile(String.raw`\.topic\(\s*['\"]([\w.\-]+)['\"]\s*\)`), "Pub/Sub", "uses"]),
  $.tuple([re.compile(String.raw`\.subscription\(\s*['\"]([\w.\-]+)['\"]\s*\)`), "Pub/Sub", "consume"]),
  $.tuple([re.compile(String.raw`new\s+Queue\(\s*['\"]([\w.:\-]+)['\"]`), "BullMQ", "produce"]),
  $.tuple([re.compile(String.raw`new\s+Worker\(\s*['\"]([\w.:\-]+)['\"]`), "BullMQ", "consume"]),
  $.tuple([re.compile(String.raw`@(?:shared_task|app\.task|celery\.task)[^\n]*\n\s*def\s+(\w+)`), "Celery task", "consume"]),
  $.tuple([re.compile(String.raw`class\s+(\w+)[^\n]*\n\s*include\s+Sidekiq::(?:Worker|Job)`), "Sidekiq job", "consume"]),
];
export const ENV_RE = [
  re.compile(String.raw`process\.env\.([A-Z][A-Z0-9_]+)`), re.compile(String.raw`process\.env\[\s*['\"]([A-Z][A-Z0-9_]+)['\"]`),
  re.compile(String.raw`import\.meta\.env\.([A-Z][A-Z0-9_]+)`), re.compile(String.raw`os\.environ(?:\.get)?\s*[\[(]\s*['\"]([A-Z][A-Z0-9_]+)['\"]`),
  re.compile(String.raw`os\.getenv\(\s*['\"]([A-Z][A-Z0-9_]+)['\"]`), re.compile(String.raw`os\.(?:Getenv|LookupEnv)\(\s*\"([A-Z][A-Z0-9_]+)\"`),
  re.compile(String.raw`ENV(?:\.fetch\(|\[)\s*['\"]([A-Z][A-Z0-9_]+)['\"]`), re.compile(String.raw`System\.getenv\(\s*\"([A-Z][A-Z0-9_]+)\"`),
  re.compile(String.raw`\benv\(\s*['\"]([A-Z][A-Z0-9_]+)['\"]`), re.compile(String.raw`Environment\.GetEnvironmentVariable\(\s*\"([A-Z][A-Z0-9_]+)\"`),
  re.compile(String.raw`std::env::var\(\s*\"([A-Z][A-Z0-9_]+)\"`),
];
/** [{name, image, ports}] from a compose file, any indentation, no YAML library. */
export function compose_services(text) {
  let ind, m, val, pm;
  let [out, svc, indent, block, in_s] = [[], null, null, null, false];
  for (const line of $.iter($.splitlines(text))) {
    if (!$.strip(line) || $.startswith($.strip(line), "#")) {
      continue;
    }
    if ($.T(re.match(String.raw`^services:\s*$`, line))) {
      in_s = true;
      continue;
    }
    if ($.T(re.match(String.raw`^\S`, line))) {
      in_s = false;
      continue;
    }
    if (!in_s) {
      continue;
    }
    ind = ($.len(line) - $.len($.lstrip(line)));
    if (indent == null) {
      indent = ind;
    }
    m = re.match(String.raw`^\s*([\w.-]+):\s*$`, line);
    if ($.eq(ind, indent) && $.T(m)) {
      svc = $.dict({ name: m.group(1), image: "", ports: [] });
      $.append(out, svc);
      block = null;
      continue;
    }
    if (!$.T(svc) || $.le(ind, indent)) {
      continue;
    }
    m = re.match(String.raw`^\s*([\w-]+):\s*(.*)$`, line);
    if ($.T(m) && !$.startswith($.strip(line), "-")) {
      [block, val] = [m.group(1), $.strip(m.group(2))];
      if (block === "image") {
        $.put(svc, "image", $.strip(val, "'\""));
      }
      if (block === "build" && val && !$.T($.at(svc, "image"))) {
        $.put(svc, "image", (("(built from " + $.strip(val, "'\"")) + ")"));
      }
      if (block === "ports" && $.startswith(val, "[")) {
        $.put(svc, "ports", $.iadd($.at(svc, "ports"), $.split($.strip(val, "[]"), ",").filter((p) => $.strip(p)).map((p) => $.strip($.strip(p), "'\""))));
      }
      continue;
    }
    if (block === "ports") {
      pm = re.match(String.raw`^\s*-\s*['\"]?([^'\"#]+)`, line);
      if ($.T(pm)) {
        $.append($.at(svc, "ports"), $.strip(pm.group(1)));
      }
    }
  }
  return out;
}

export function k8s_objects(text) {
  let kind, name;
  const out = [];
  for (const doc of $.iter(re.split(String.raw`(?m)^---\s*$`, text))) {
    kind = re.search(String.raw`(?m)^kind:\s*(\w+)`, doc);
    if (!$.T(kind) || !$.T(re.search("(?m)^apiVersion:", doc))) {
      continue;
    }
    name = re.search(String.raw`(?m)^metadata:\s*\n(?:\s+.*\n)*?\s+name:\s*['\"]?([\w.{}\- ]+)`, doc);
    $.append(out, $.tuple([kind.group(1), ($.T(name) ? $.strip(name.group(1)) : "")]));
  }
  return out;
}

export function ci_jobs(path, text) {
  let name, jobs, in_jobs, ind, m, triggers, reserved, body;
  if ($.startswith(path, ".github/workflows/")) {
    name = re.search(String.raw`(?m)^name:\s*['\"]?(.+?)['\"]?\s*$`, text);
    [jobs, in_jobs, ind] = [[], false, null];
    for (const line of $.iter($.splitlines(text))) {
      if ($.T(re.match(String.raw`^jobs:\s*$`, line))) {
        in_jobs = true;
        continue;
      }
      if (in_jobs && $.T(re.match(String.raw`^\S`, line))) {
        break;
      }
      m = re.match(String.raw`^(\s+)([\w-]+):\s*$`, line);
      if (in_jobs && $.T(m)) {
        ind = (ind != null ? ind : $.len(m.group(1)));
        if ($.eq($.len(m.group(1)), ind)) {
          $.append(jobs, m.group(2));
        }
      }
    }
    triggers = re.findall(String.raw`(?m)^\s{2}(push|pull_request|schedule|workflow_dispatch|release|tag):`, text);
    return $.dict({ file: path, system: "GitHub Actions", name: ($.T(name) ? name.group(1) : ""), jobs: jobs, triggers: $.sorted($.set(triggers)) });
  }
  if (os.path.basename(path) === ".gitlab-ci.yml") {
    reserved = $.set(["stages", "variables", "include", "default", "workflow", "image", "services", "before_script", "after_script", "cache"]);
    jobs = re.findall(String.raw`(?m)^([\w-][\w .-]*):`, text).filter((j) => !$.in_(j, reserved) && !$.startswith(j, "."));
    return $.dict({ file: path, system: "GitLab CI", name: "", jobs: jobs, triggers: [] });
  }
  if (os.path.basename(path) === "Jenkinsfile") {
    return $.dict({ file: path, system: "Jenkins", name: "", jobs: re.findall(String.raw`stage\(\s*['\"]([^'\"]+)`, text), triggers: [] });
  }
  if (path === ".circleci/config.yml") {
    body = ($.in_("\njobs:", text) ? $.at($.split(text, "\njobs:", 1), 1) : "");
    return $.dict({ file: path, system: "CircleCI", name: "", jobs: re.findall(String.raw`(?m)^  ([\w-]+):\s*$`, $.at($.split(body, "\nworkflows:"), 0)), triggers: [] });
  }
  if ($.in_(os.path.basename(path), $.tuple(["azure-pipelines.yml", "bitbucket-pipelines.yml"]))) {
    return $.dict({
      file: path, system: ($.in_("azure", path) ? "Azure Pipelines" : "Bitbucket"), name: "",
      jobs: re.findall(String.raw`-\s*(?:job|stage|name):\s*['\"]?([\w .-]+)`, text), triggers: [],
    });
  }
  return null;
}

// ---------------------------------------------------------------- the scan
export function scan(repo, exclude = DEFAULT_EXCLUDE) {
  let full, ext, b, top, k, text, n, lang, l, mo, mf, is_test, e, en, m, ci, parts, title, d, seen, uniq, r, key;
  repo = os.path.abspath(repo);
  const files = list_files(repo, exclude);
  const F = $.dict({
    repo: os.path.basename(repo), files: $.len(files), languages: [], manifests: [], frameworks: [],
    integrations: [], components: [], modules: [], routes: [], screens: [], entities: [], enums: [],
    messaging: [], env: [], infra: $.dict({ docker: [], compose: [], k8s: [], terraform: [], helm: [] }),
    ci: [], tests: $.dict({ files: 0, by_language: $.dict() }), docs: [], adr_dirs: [], openapi: [], codeowners: [],
  });
  const [langs, mods, env, sql_files, cs_files] = [$.dict(), $.dict(), $.dict(), [], []];
  const manifests = [];
  for (const p of $.iter(files)) {
    full = os.path.join(repo, p);
    ext = $.at(os.path.splitext(p), 1);
    b = os.path.basename(p);
    top = ($.in_("/", p) ? $.at($.split(p, "/"), 0) : "(root)");
    if ($.T(is_env_file(p))) {
      if ($.T(env_template(p))) {
        for (k of $.iter(re.findall(String.raw`(?m)^\s*(?:export\s+)?([A-Z][A-Z0-9_]+)\s*=`, read(full)))) {
          $.add($.setdefault(env, k, $.set()), p);
        }
      }
      continue;  // a real .env is never opened
    }
    text = null;
    if ($.in_(ext, LANG)) {
      text = read(full);
      n = $.plus($.count(text, "\n"), ($.T(text) && !$.endswith(text, "\n") ? 1 : 0));
      lang = $.at(LANG, ext);
      l = $.setdefault(langs, lang, [0, 0]);
      $.put(l, 0, $.iadd($.at(l, 0), 1));
      $.put(l, 1, $.iadd($.at(l, 1), n));
      mo = $.setdefault(mods, top, $.dict({ path: top, files: 0, languages: $.dict() }));
      $.put(mo, "files", $.iadd($.at(mo, "files"), 1));
      $.put($.at(mo, "languages"), lang, $.plus($.get($.at(mo, "languages"), lang, 0), 1));
      if ($.T($.search(TEST_FILE, p))) {
        $.put($.at(F, "tests"), "files", $.iadd($.at($.at(F, "tests"), "files"), 1));
        $.put($.at($.at(F, "tests"), "by_language"), lang, $.plus($.get($.at($.at(F, "tests"), "by_language"), lang, 0), 1));
      }
    }
    mf = ($.in_(b, $.tuple([
      "package.json", "pyproject.toml", "go.mod", "Cargo.toml", "pom.xml",
      "build.gradle", "build.gradle.kts", "Gemfile", "composer.json",
      "Makefile", "makefile", "GNUmakefile",
    ])) || $.T(re.fullmatch(String.raw`requirements[\w.-]*\.txt`, b)) || $.endswith(b, ".csproj") ? parse_manifest(p, read(full)) : null);
    if ($.T(mf)) {
      $.put(mf, "path", p);
      $.append(manifests, mf);
    }
    if (text == null) {
      if ($.startswith(b, "Dockerfile") || $.endswith(b, ".dockerfile") || $.T(re.search(String.raw`\.(ya?ml|json|tf|md|rb)$`, b)) || $.in_(b, $.tuple(["Jenkinsfile", "CODEOWNERS"]))) {
        text = read(full);
      } else {
        continue;
      }
    }
    is_test = $.bool($.search(TEST_FILE, p));
    // API and screens
    if (!is_test) {
      for (const [verb, url, fw] of $.iter(routes_in(p, text))) {
        $.append($.at(F, "routes"), $.dict({ method: verb, path: url, file: p, framework: fw }));
      }
      for (const [url, kind] of $.iter(screens_in(p, text))) {
        $.append($.at(F, "screens"), $.dict({ screen: url, kind: kind, file: p }));
      }
    }
    if ($.T(re.search(String.raw`\.(ya?ml|json)$`, b)) && $.T(re.search(String.raw`(?m)^\s*['\"]?(openapi|swagger)['\"]?\s*:`, $.slice(text, null, 2000)))) {
      $.append($.at(F, "openapi"), p);
      for (const [verb, url, fw] of $.iter(openapi_routes(p, text))) {
        $.append($.at(F, "routes"), $.dict({ method: verb, path: url, file: p, framework: fw }));
      }
    }
    // data
    if (!is_test) {
      if (ext === ".sql") {
        $.append(sql_files, $.tuple([p, text]));
      } else if (ext === ".prisma") {
        [e, en] = $.unpack(prisma_schema(p, text), 2);
        $.put(F, "entities", $.iadd($.at(F, "entities"), e));
        $.put(F, "enums", $.iadd($.at(F, "enums"), en));
      } else if ($.in_(ext, $.tuple([".ts", ".js", ".mts"])) && $.in_("@Entity", text)) {
        $.put(F, "entities", $.iadd($.at(F, "entities"), typeorm_entities(p, text)));
      } else if ($.in_(ext, $.tuple([".java", ".kt"])) && $.in_("@Entity", text)) {
        $.put(F, "entities", $.iadd($.at(F, "entities"), jpa_entities(p, text)));
      } else if (ext === ".py" && $.T(re.search(String.raw`models\.Model|Column\(|mapped_column\(|table=True`, text))) {
        $.put(F, "entities", $.iadd($.at(F, "entities"), python_models(p, text)));
      } else if (b === "schema.rb") {
        $.put(F, "entities", $.iadd($.at(F, "entities"), rails_schema(p, text)));
      } else if (ext === ".go") {
        $.put(F, "entities", $.iadd($.at(F, "entities"), go_gorm(p, text)));
      } else if (ext === ".cs") {
        $.append(cs_files, $.tuple([p, text]));
      }
      if ($.in_(ext, $.tuple([".ts", ".js", ".mjs", ".cjs"])) && $.T(re.search(String.raw`Schema\(|\.define\(|\.init\(`, text))) {
        $.put(F, "entities", $.iadd($.at(F, "entities"), odm_entities(p, text)));
      }
      if ($.in_(ext, LANG)) {
        $.put(F, "enums", $.iadd($.at(F, "enums"), enums_in(p, text)));
        for (const [rx, kind, direction] of $.iter(MSG)) {
          for (m of $.iter($.finditer(rx, text))) {
            if (kind === "Kafka/topic" && !$.T(re.search("kafka|Kafka|KAFKA", text))) {
              continue;
            }
            $.append($.at(F, "messaging"), $.dict({ kind: $.replace(kind, "/topic", ""), name: m.group(1), direction: direction, file: p }));
          }
        }
        for (const rx of $.iter(ENV_RE)) {
          for (k of $.iter($.findall(rx, text))) {
            $.add($.setdefault(env, k, $.set()), p);
          }
        }
      }
    }
    // runtime
    if ($.startswith(b, "Dockerfile") || $.endswith(b, ".dockerfile")) {
      $.append($.at($.at(F, "infra"), "docker"), $.dict({
        file: p, from: re.findall(String.raw`(?mi)^FROM\s+(\S+)`, text),
        expose: re.findall(String.raw`(?mi)^EXPOSE\s+(.+)$`, text),
      }));
    } else if ($.T(re.fullmatch(String.raw`(docker-)?compose(\.[\w-]+)?\.ya?ml`, b))) {
      for (const s of $.iter(compose_services(text))) {
        $.put(s, "file", p);
        $.append($.at($.at(F, "infra"), "compose"), s);
      }
      for (k of $.iter(re.findall(String.raw`\$\{([A-Z][A-Z0-9_]+)`, text))) {
        $.add($.setdefault(env, k, $.set()), p);
      }
    } else if (ext === ".tf") {
      for (const [typ, name] of $.iter(re.findall(String.raw`(?m)^resource\s+\"([\w-]+)\"\s+\"([\w-]+)\"`, text))) {
        $.append($.at($.at(F, "infra"), "terraform"), $.dict({ type: typ, name: name, file: p }));
      }
      for (const name of $.iter(re.findall(String.raw`(?m)^module\s+\"([\w-]+)\"`, text))) {
        $.append($.at($.at(F, "infra"), "terraform"), $.dict({ type: "module", name: name, file: p }));
      }
    } else if (b === "Chart.yaml") {
      n = re.search(String.raw`(?m)^name:\s*(\S+)`, text);
      $.append($.at($.at(F, "infra"), "helm"), $.dict({ name: ($.T(n) ? n.group(1) : ""), file: p }));
    } else if ($.T(re.search(String.raw`\.ya?ml$`, b)) && !$.startswith(p, ".github/") && $.in_("apiVersion:", text)) {
      for (const [kind, name] of $.iter(k8s_objects(text))) {
        $.append($.at($.at(F, "infra"), "k8s"), $.dict({ kind: kind, name: name, file: p }));
      }
    }
    ci = ($.T(re.search(String.raw`\.ya?ml$|Jenkinsfile$`, b)) ? ci_jobs(p, text) : null);
    if ($.T(ci)) {
      $.append($.at(F, "ci"), ci);
    }
    if (b === "CODEOWNERS") {
      for (const line of $.iter($.splitlines(text))) {
        parts = $.split(line);
        if (parts.length > 0 && !$.startswith($.at(parts, 0), "#") && $.len(parts) > 1) {
          $.append($.at(F, "codeowners"), $.dict({ pattern: $.at(parts, 0), owners: $.slice(parts, 1) }));
        }
      }
    }
    if (($.startswith($.lower(b), "readme") && $.endswith(b, ".md")) || ($.startswith(p, $.tuple(["docs/", "doc/"])) && $.endswith(b, ".md"))) {
      title = re.search(String.raw`(?m)^#\s+(.+)$`, text);
      $.append($.at(F, "docs"), $.dict({
        path: p, title: ($.T(title) ? clean(title.group(1)) : b),
        sections: $.slice(re.findall(String.raw`(?m)^##\s+(.+)$`, text).map((h) => clean(h)), null, 20),
      }));
    }
    if ($.T(re.search("(?:^|/)(adr|adrs|decisions|architecture-decisions)/", p)) && $.endswith(b, ".md")) {
      d = os.path.dirname(p);
      if (!$.in_(d, $.at(F, "adr_dirs"))) {
        $.append($.at(F, "adr_dirs"), d);
      }
    }
  }
  // SQL: migrations apply in path order, so later files alter earlier tables
  const [tables, sql_enums] = [$.dict(), []];
  for (const [p, t] of $.iter($.sorted(sql_files))) {
    sql_schema(p, t, tables, sql_enums);
  }
  $.put(F, "entities", $.iadd($.at(F, "entities"), $.list($.values(tables))));
  $.put(F, "enums", $.iadd($.at(F, "enums"), sql_enums));
  $.put(F, "entities", $.iadd($.at(F, "entities"), ef_entities(cs_files)));
  // stack
  $.put(F, "languages", $.sorted($.items(langs), { key: (kv) => $.tuple([$.neg($.at($.at(kv, 1), 1)), $.at(kv, 0)]) }).map(([k, v]) => $.dict({ language: k, files: $.at(v, 0), lines: $.at(v, 1) })));
  $.put(F, "manifests", $.sorted(manifests, { key: (m) => $.at(m, "path") }).map((m) => $.dict({ path: $.at(m, "path"), kind: $.at(m, "kind"), name: $.at(m, "name"), deps: $.len($.at(m, "deps")), scripts: $.at(m, "scripts") })));
  const deps = manifests.map((m) => $.tuple([$.at(m, "path"), $.at(m, "deps")]));
  $.put(F, "frameworks", classify(deps, FRAMEWORKS));
  $.put(F, "integrations", classify(deps, INTEGRATIONS));
  const comp_dirs = $.sorted($.set(manifests.filter((m) => os.path.dirname($.at(m, "path")) && !$.in_($.at(m, "kind"), $.tuple(["make"]))).map((m) => os.path.dirname($.at(m, "path")))));
  $.put(F, "components", comp_dirs.map((d) => $.dict({
    path: d, name: $.first(manifests, (m) => (os.path.dirname($.at(m, "path")) === d && $.T($.at(m, "name"))), (m) => $.at(m, "name"), os.path.basename(d)),
    kinds: $.sorted($.set(manifests.filter((m) => os.path.dirname($.at(m, "path")) === d).map((m) => $.at(m, "kind")))),
  })));
  $.put(F, "modules", $.sorted($.values(mods), { key: (m) => $.at(m, "path") }).map((m) => $.dict({ path: $.at(m, "path"), files: $.at(m, "files"), main_language: $.at($.max($.items($.at(m, "languages")), { key: (kv) => $.tuple([$.at(kv, 1), $.at(kv, 0)]) }), 0) })));
  $.put(F, "env", $.sorted($.items(env)).map(([k, v]) => $.dict({ name: k, files: $.slice($.sorted(v), null, 5) })));
  for (k of $.iter($.tuple(["routes", "screens", "messaging"]))) {
    [seen, uniq] = [$.set(), []];
    for (r of $.iter($.at(F, k))) {
      key = $.tuple($.sorted($.items(r)));
      if (!$.in_(key, seen)) {
        $.add(seen, key);
        $.append(uniq, r);
      }
    }
    $.put(F, k, $.sorted(uniq, { key: (r) => $.tuple($.arr($.values(r)).map((v) => $.str(v))) }));
  }
  $.put(F, "entities", $.sorted($.at(F, "entities"), { key: (e) => $.tuple([$.lower($.at(e, "name")), $.at(e, "file")]) }));
  $.put(F, "enums", $.sorted($.values($.dict($.arr($.at(F, "enums")).map((e) => [$.tuple([$.at(e, "name"), $.at(e, "file")]), e]))), { key: (e) => $.tuple([$.lower($.at(e, "name")), $.at(e, "file")]) }));
  for (k of $.iter($.at(F, "infra"))) {
    $.put($.at(F, "infra"), k, $.sorted($.at($.at(F, "infra"), k), { key: (r) => json.dumps(r, { sort_keys: true }) }));
  }
  $.put(F, "ci", $.sorted($.at(F, "ci"), { key: (c) => $.at(c, "file") }));
  $.put(F, "docs", $.sorted($.at(F, "docs"), { key: (d) => $.tuple([$.count($.at(d, "path"), "/"), $.at(d, "path")]) }));
  $.put(F, "adr_dirs", $.sorted($.at(F, "adr_dirs")));
  $.put(F, "openapi", $.sorted($.at(F, "openapi")));
  return F;
}

export function component_of(F, path) {
  let best = "";
  for (const c of $.iter($.at(F, "components"))) {
    if ($.startswith($.plus(path, "/"), $.plus($.at(c, "path"), "/")) && $.len($.at(c, "path")) > $.len(best)) {
      best = $.at(c, "path");
    }
  }
  return $.or(best, () => "(root)");
}

export function summary(F) {
  let names;
  let out = [`# What \`${$.str($.at(F, "repo"))}\` is made of`, "", `${$.str($.at(F, "files"))} files scanned.`, ""];
  if ($.T($.at(F, "languages"))) {
    $.append(out, ("**Languages:** " + $.join(", ", $.arr($.slice($.at(F, "languages"), null, 8)).map((l) => `${$.str($.at(l, "language"))} (${$.str($.at(l, "files"))} files, ${$.str($.at(l, "lines"))} lines)`))));
  }
  for (const cat of $.iter($.tuple(["backend", "web", "data", "test", "build"]))) {
    names = $.arr($.at(F, "frameworks")).filter((f) => $.eq($.at(f, "category"), cat)).map((f) => $.at(f, "name"));
    if (names.length > 0) {
      $.append(out, (`**${$.capitalize(cat)}:** ` + $.join(", ", names)));
    }
  }
  if ($.T($.at(F, "integrations"))) {
    $.append(out, ("**Talks to:** " + $.join(", ", $.sorted($.set($.arr($.at(F, "integrations")).map((i) => $.at(i, "name")))))));
  }
  out = $.iadd(out, ["", "| Fact | Count |", "|---|---|"]);
  for (const [label, n] of $.iter($.tuple([
    $.tuple(["Components (folders with their own manifest)", $.len($.at(F, "components"))]), $.tuple(["HTTP routes", $.len($.at(F, "routes"))]),
    $.tuple(["Screens / views", $.len($.at(F, "screens"))]), $.tuple(["Entities and tables", $.len($.at(F, "entities"))]),
    $.tuple(["Enums (value sets)", $.len($.at(F, "enums"))]), $.tuple(["Topics, queues, jobs", $.len($.at(F, "messaging"))]),
    $.tuple(["Environment variables (names)", $.len($.at(F, "env"))]), $.tuple(["Containers (compose services)", $.len($.at($.at(F, "infra"), "compose"))]),
    $.tuple(["Orchestration manifests", $.len($.at($.at(F, "infra"), "k8s"))]), $.tuple(["Terraform resources", $.len($.at($.at(F, "infra"), "terraform"))]),
    $.tuple(["CI pipelines", $.len($.at(F, "ci"))]), $.tuple(["Test files", $.at($.at(F, "tests"), "files")]), $.tuple(["Docs pages", $.len($.at(F, "docs"))]),
  ]))) {
    $.append(out, `| ${$.str(label)} | ${$.str(n)} |`);
  }
  const empty = $.arr($.tuple(["routes", "entities", "screens"])).filter((k) => !$.T($.at(F, k)));
  if (empty.length > 0) {
    out = $.iadd(out, ["", (("Nothing found for: " + $.join(", ", empty)) + ". If the code has them, its stack needs a reader (references/readers.md).")]);
  }
  return ($.join("\n", out) + "\n");
}

export function main() {
  let f;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("cmd", { choices: ["scan", "summary"] });
  ap.add_argument("--repo", { default: "." });
  ap.add_argument("--out");
  ap.add_argument("--exclude", { action: "append", default: null, help: "a folder to leave out (repeatable); default .claude and aidlc" });
  const a = ap.parse_args();
  const F = scan(a.repo, ($.T(a.exclude) ? $.tuple(a.exclude) : DEFAULT_EXCLUDE));
  if (a.cmd === "summary") {
    $.print(summary(F), { end: "" });
    return;
  }
  const text = (json.dumps(F, { indent: 2, sort_keys: true }) + "\n");
  if ($.T(a.out)) {
    const $$2 = $.open(a.out, "w", { encoding: "utf-8" });
    f = $.enter($$2);
    try {
      f.write(text);
    } finally {
      $.exit($$2);
    }
    $.print(`wrote ${$.str(a.out)}`);
  } else {
    $.print(text, { end: "" });
  }
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
