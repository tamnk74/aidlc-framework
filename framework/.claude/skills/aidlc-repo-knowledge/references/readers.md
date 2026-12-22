# What repo_scan.py reads, and how to add a reader

Every reader is a plain regular expression over one file at a time, in `repo_scan.py`. They are
deliberately shallow: they find what is written the usual way and miss what is computed at run time.
A generated page says where its facts came from, so a reader can see what it missed.

| Fact | Read from | Misses |
|---|---|---|
| Languages | file extensions, line counts | generated code that is committed counts too |
| Manifests | `package.json`, `pyproject.toml`, `requirements*.txt`, `go.mod`, `Cargo.toml`, `pom.xml`, `build.gradle(.kts)`, `Gemfile`, `composer.json`, `*.csproj`, `Makefile` | lock files, Bazel, Nx project.json |
| Frameworks, integrations | dependency names against the `FRAMEWORKS` and `INTEGRATIONS` tables | services called over plain HTTP with no SDK |
| Components | every folder with its own manifest | a monorepo without per-package manifests |
| Routes | Express-style `app.get('/x')` (only in files that build a server), route tables `{method, path}`, NestJS, Next.js app/pages, FastAPI/Flask (with router prefixes), Django `urls.py`, Spring, Rails `routes.rb`, Laravel, ASP.NET, Go, OpenAPI files | prefixes set where a router is mounted in another file; routes built in loops |
| Screens | Next.js pages, React Router `<Route path>`, router config objects, `*View`/`*Page`/`*Screen` files | screens chosen at run time |
| Entities | SQL DDL and migrations (applied in path order: CREATE, ALTER ADD/DROP COLUMN, FK, CHECK, DROP TABLE, CREATE TYPE ... ENUM), Prisma, TypeORM, Sequelize, Mongoose, SQLAlchemy, SQLModel, Django, Rails `schema.rb`, JPA, GORM, EF `DbSet` | migrations in code (Alembic ops, Knex builders): use a database snapshot instead |
| Value sets | TS enums, string-union types, `z.enum`, Python `Enum` and `CHOICES`, Java/Kotlin/C#/Swift/Dart enums, Rails `enum`, Go typed consts, PHP enums, Prisma and SQL enums | value sets kept in a database table: snapshot comments help |
| Messaging | Kafka, RabbitMQ, Pub/Sub, NestJS patterns, BullMQ, Celery, Sidekiq | topic names from configuration |
| Environment | `process.env`, `import.meta.env`, `os.environ`/`getenv`, Go, Ruby, Java, Laravel `env()`, .NET, Rust, compose `${X}`, `.env.example` names | names built from strings |
| Infra, CI | Dockerfiles, compose, orchestration manifests (apiVersion/kind YAML), Helm `Chart.yaml`, Terraform resources and modules; GitHub Actions, GitLab CI, Jenkins, CircleCI, Azure, Bitbucket | Pulumi, CDK, Kustomize overlays |
| Docs | READMEs, `docs/**/*.md` titles and sections, ADR folders, CODEOWNERS | wikis outside the repo |

## Adding a reader

1. Add a failing case to `tests/test_repo_knowledge.py`: a few lines of the new stack in `FILES` and
   the fact you expect (`test_routes_across_frameworks` style).
2. Add the regular expression next to its siblings in `repo_scan.py` (`routes_in`, `screens_in`, an
   entity reader called from `scan`, `enums_in`, `MSG`, `ENV_RE`, or a row in `FRAMEWORKS`/`INTEGRATIONS`).
   Keep it standard library only, sort what it returns, and never record a value that could be a secret
   (pass strings through `clean`).
3. Run the tests, then `kb_build.py build` in a real repo of that stack and read the page.

When a stack is too far from these readers (a custom framework), a project profile is the better
tool: a `kb_<name>.py` next to `kb_build.py` with `[knowledge] profile = "<name>"`.
