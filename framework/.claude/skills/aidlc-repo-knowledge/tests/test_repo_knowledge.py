#!/usr/bin/env python3
"""Tests for repo_scan.py, db_schema.py, repo_pages.py and the `generic` knowledge profile.
Run: python3 test_repo_knowledge.py

Each test writes a small polyglot repository to a temp folder (Express + Prisma, FastAPI + SQLAlchemy,
Django, Spring JPA, Rails, Go, Next.js, SQL migrations, compose, orchestration manifests, Terraform, CI) with a real
`.env` holding a fake secret, and runs the real scripts against it. Standard library only.
"""
import json, os, shutil, sqlite3, subprocess, sys, tempfile, textwrap, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.normpath(os.path.join(HERE, "..", "scripts"))
KB = os.path.normpath(os.path.join(HERE, "..", "..", "aidlc-knowledge-hub", "scripts", "kb_build.py"))
sys.path.insert(0, SCRIPTS)
import repo_scan as R  # noqa: E402
import db_schema as D  # noqa: E402

FAKE_SECRET = "sk-live-THISMUSTNEVERAPPEAR1234567890"

FILES = {
    "package.json": '{"name": "shop", "scripts": {"dev": "node api/server.js", "test": "jest"}, '
                    '"dependencies": {"express": "^4", "stripe": "^14", "@prisma/client": "^5", "kafkajs": "^2"}, '
                    '"devDependencies": {"jest": "^29"}}',
    ".env": f"STRIPE_KEY={FAKE_SECRET}\nDATABASE_URL=postgres://admin:hunter2@db/shop\n",
    ".env.example": "STRIPE_KEY=\nDATABASE_URL=\n",
    "api/server.js": """\
        const express = require('express');
        const app = express();
        const MAX_ITEMS_PER_ORDER = 20;
        app.get('/orders', list);
        app.post('/orders', create);
        router.delete('/orders/:id', cancel);
        const key = process.env.STRIPE_KEY;
        await consumer.subscribe({ topic: 'order.created' });
        """,
    "web/src/client.js": "export const load = () => api.get('/not-a-route');\n",
    "prisma/schema.prisma": """\
        model User {
          id     Int     @id @default(autoincrement())
          email  String  @unique
          orders Order[]
        }

        model Order {
          id      Int         @id
          status  OrderStatus
          userId  Int
          user    User        @relation(fields: [userId], references: [id])
          note    String?
          @@map("orders")
        }

        enum OrderStatus {
          PENDING
          PAID
          SHIPPED
          CANCELLED
        }
        """,
    "db/migrations/001_init.sql": """\
        -- the first schema
        CREATE TABLE customers (
          id SERIAL PRIMARY KEY,
          email TEXT NOT NULL UNIQUE,
          tier VARCHAR(10) NOT NULL DEFAULT 'basic' CHECK (tier IN ('basic', 'gold'))
        );
        CREATE TABLE invoices (
          id BIGINT PRIMARY KEY,
          customer_id INT NOT NULL REFERENCES customers(id),
          amount NUMERIC(10,2) NOT NULL,
          CONSTRAINT positive_amount CHECK (amount > 0)
        );
        CREATE TYPE invoice_state AS ENUM ('draft', 'sent', 'paid');
        """,
    "db/migrations/002_more.sql": """\
        ALTER TABLE invoices ADD COLUMN due_date DATE;
        CREATE TABLE scratch (id INT);
        DROP TABLE scratch;
        """,
    "py/app/main.py": """\
        from fastapi import FastAPI, APIRouter
        import os
        app = FastAPI()
        router = APIRouter(prefix="/v1")
        @app.get("/health")
        def health(): ...
        @router.post("/refunds")
        def refund(): ...
        TOKEN = os.environ.get("REFUND_TOKEN")
        """,
    "py/app/models.py": """\
        from sqlalchemy import Column, Integer, String, ForeignKey
        from sqlalchemy.orm import DeclarativeBase
        class Base(DeclarativeBase): pass
        class Refund(Base):
            __tablename__ = "refunds"
            id = Column(Integer, primary_key=True)
            invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=False)
            reason = Column(String(200))
        """,
    "py/app/enums.py": """\
        import enum
        class RefundState(str, enum.Enum):
            REQUESTED = "requested"
            APPROVED = "approved"
        """,
    "pyproject.toml": '[project]\nname = "refunds"\ndependencies = ["fastapi>=0.1", "sqlalchemy", "boto3"]\n',
    "django_app/shop/models.py": """\
        from django.db import models
        class Coupon(models.Model):
            code = models.CharField(max_length=20, unique=True)
            customer = models.ForeignKey('Customer', on_delete=models.CASCADE, null=True)
        """,
    "django_app/shop/urls.py": "from django.urls import path\nurlpatterns = [path('coupons/', views.list), path('api/', include('x'))]\n",
    "java/src/main/java/shop/Shipment.java": """\
        @Entity
        @Table(name = "shipments")
        public class Shipment {
            @Id
            private Long id;
            @ManyToOne
            private Order order;
            @Column(nullable = false)
            private String carrier;
        }
        """,
    "java/src/main/java/shop/ShipmentController.java": """\
        @RestController
        @RequestMapping("/shipments")
        public class ShipmentController {
            @GetMapping("/{id}")
            public Shipment get() { return null; }
            @PostMapping
            public Shipment create() { return null; }
        }
        """,
    "rails/db/schema.rb": """\
        ActiveRecord::Schema.define do
          create_table "reviews", force: :cascade do |t|
            t.string "body", null: false
            t.references "product"
          end
        end
        """,
    "rails/config/routes.rb": "Rails.application.routes.draw do\n  resources :reviews\n  get 'about', to: 'pages#about'\nend\n",
    "goapp/main.go": 'package main\nfunc main() {\n  r.GET("/stock", stock)\n  http.HandleFunc("/ping", ping)\n  v := os.Getenv("STOCK_URL")\n}\n',
    "goapp/go.mod": "module example.com/stock\n\nrequire (\n  github.com/gin-gonic/gin v1.9.0\n)\n",
    "frontend/package.json": '{"name": "storefront", "dependencies": {"next": "14", "react": "18"}}',
    "frontend/app/(shop)/products/[id]/page.tsx": "export default function Page() { return null }\n",
    "frontend/app/api/cart/route.ts": "export async function GET() {}\nexport async function POST() {}\n",
    "frontend/src/CheckoutView.tsx": "export function CheckoutView() { return null }\n",
    "docker-compose.yml": """\
        services:
          api:
            build: .
            ports:
              - "3000:3000"
            environment:
              DATABASE_URL: ${DATABASE_URL}
          db:
            image: postgres:16
        """,
    "deploy/k8s.yaml": "apiVersion: apps/v1\nkind: Deployment\nmetadata:\n  name: shop-api\n---\napiVersion: v1\nkind: Service\nmetadata:\n  name: shop-api\n",
    "infra/main.tf": 'resource "google_sql_database_instance" "main" {}\nmodule "network" {}\n',
    ".github/workflows/ci.yml": "name: CI\non:\n  push:\n  pull_request:\njobs:\n  test:\n    runs-on: ubuntu-latest\n  lint:\n    runs-on: ubuntu-latest\n",
    "Dockerfile": "FROM node:22-alpine\nEXPOSE 3000\n",
    "README.md": "# Shop\n\n## Ordering\n\nCustomers order products.\n",
    "docs/adr/0001-use-postgres.md": "# Use PostgreSQL\n",
    "api/server.test.js": "app.get('/test-only', x);\n",
    "CODEOWNERS": "* @shop-team\n/api/ @payments\n",
}


def slurp(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def make_repo(root, files=FILES):
    for rel, body in files.items():
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(textwrap.dedent(body))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.repo = os.path.join(self.tmp, "shop")
        os.makedirs(self.repo)
        make_repo(self.repo)
        self.F = R.scan(self.repo)

    def tearDown(self):
        shutil.rmtree(self.tmp)


class ScanStack(Base):
    def test_languages_frameworks_and_integrations(self):
        langs = {l["language"] for l in self.F["languages"]}
        self.assertTrue({"JavaScript", "Python", "Java", "Go", "SQL", "Ruby", "TypeScript", "Prisma"} <= langs)
        fw = {f["name"] for f in self.F["frameworks"]}
        self.assertTrue({"Express", "FastAPI", "Next.js", "Gin", "Prisma", "SQLAlchemy", "Jest"} <= fw)
        integ = {i["name"]: i["category"] for i in self.F["integrations"]}
        self.assertEqual(integ["Stripe"], "payments")
        self.assertEqual(integ["AWS"], "cloud")
        self.assertIn("Kafka", integ)

    def test_components_are_folders_with_a_manifest(self):
        self.assertEqual([c["path"] for c in self.F["components"]], ["frontend", "goapp"])

    def test_output_is_deterministic(self):
        self.assertEqual(json.dumps(self.F, sort_keys=True), json.dumps(R.scan(self.repo), sort_keys=True))


class ScanApi(Base):
    def routes(self):
        return {(r["method"], r["path"]) for r in self.F["routes"]}

    def test_routes_across_frameworks(self):
        got = self.routes()
        for want in [("GET", "/orders"), ("POST", "/orders"), ("DELETE", "/orders/:id"),   # Express
                     ("GET", "/health"), ("POST", "/v1/refunds"),                          # FastAPI with a router prefix
                     ("ANY", "/coupons"),                                                   # Django
                     ("GET", "/shipments/{id}"), ("POST", "/shipments"),                   # Spring
                     ("RESOURCE", "/reviews"), ("GET", "/about"),                          # Rails
                     ("GET", "/stock"), ("ANY", "/ping"),                                  # Go
                     ("GET", "/api/cart"), ("POST", "/api/cart")]:                         # Next.js route handler
            self.assertIn(want, got)

    def test_client_calls_tests_and_includes_are_not_routes(self):
        paths = {p for _, p in self.routes()}
        self.assertNotIn("/not-a-route", paths)   # api.get in a browser client
        self.assertNotIn("/test-only", paths)     # a test file
        self.assertNotIn("/api", paths)           # Django include()

    def test_screens(self):
        got = {s["screen"] for s in self.F["screens"]}
        self.assertIn("/products/:id", got)       # route group (shop) dropped, [id] -> :id
        self.assertIn("CheckoutView", got)

    def test_openapi_file(self):
        make_repo(self.repo, {"openapi.yaml": "openapi: 3.0.0\npaths:\n  /pets:\n    get:\n      summary: x\n    post:\n      summary: y\n  /pets/{id}:\n    delete:\n      summary: z\n"})
        got = {(r["method"], r["path"]) for r in R.scan(self.repo)["routes"] if r["framework"] == "OpenAPI"}
        self.assertEqual(got, {("GET", "/pets"), ("POST", "/pets"), ("DELETE", "/pets/{id}")})


class ScanData(Base):
    def ent(self, name):
        return next(e for e in self.F["entities"] if e["name"] == name)

    def test_sql_migrations_apply_in_order(self):
        inv = self.ent("invoices")
        cols = {f["name"]: f for f in inv["fields"]}
        self.assertEqual(cols["customer_id"]["ref"], "customers")
        self.assertFalse(cols["amount"]["nullable"])
        self.assertIn("due_date", cols)                       # ALTER TABLE in 002
        self.assertIn("amount > 0", inv["checks"])
        self.assertIn("tier IN ('basic', 'gold')", self.ent("customers")["checks"])
        self.assertNotIn("scratch", {e["name"] for e in self.F["entities"]})  # dropped again

    def test_composite_unique_is_not_per_column(self):
        tables, _ = R.sql_schema("x.sql", "CREATE TABLE vet_specialties (vet_id int NOT NULL, spec_id int NOT NULL, UNIQUE (vet_id, spec_id));")
        t = tables["vet_specialties"]
        self.assertFalse(any(f["unique"] for f in t["fields"]))
        self.assertIn("unique (vet_id, spec_id)", t["checks"])

    def test_orm_entities(self):
        order = self.ent("Order")
        self.assertEqual(order["table"], "orders")
        self.assertEqual({f["name"]: f["ref"] for f in order["fields"]}["userId"], "User")
        self.assertTrue({f["name"]: f for f in self.ent("User")["fields"]}["email"]["unique"])
        refund = {f["name"]: f for f in self.ent("Refund")["fields"]}
        self.assertEqual(refund["invoice_id"]["ref"], "invoices")
        self.assertTrue(refund["id"]["pk"])
        self.assertEqual({f["name"]: f["ref"] for f in self.ent("Coupon")["fields"]}["customer"], "Customer")
        ship = {f["name"]: f for f in self.ent("Shipment")["fields"]}
        self.assertEqual(ship["order"]["ref"], "Order")
        self.assertFalse(ship["carrier"]["nullable"])
        self.assertEqual({f["name"]: f["ref"] for f in self.ent("reviews")["fields"]}["product_id"], "products")

    def test_value_sets(self):
        enums = {e["name"]: e["values"] for e in self.F["enums"]}
        self.assertEqual(enums["OrderStatus"], ["PENDING", "PAID", "SHIPPED", "CANCELLED"])
        self.assertEqual(enums["invoice_state"], ["draft", "sent", "paid"])
        self.assertEqual(enums["RefundState"], ["REQUESTED", "APPROVED"])


class ScanRuntime(Base):
    def test_env_names_from_code_and_templates_never_values(self):
        names = {e["name"] for e in self.F["env"]}
        self.assertTrue({"STRIPE_KEY", "DATABASE_URL", "REFUND_TOKEN", "STOCK_URL"} <= names)
        blob = json.dumps(self.F)
        self.assertNotIn(FAKE_SECRET, blob)
        self.assertNotIn("hunter2", blob)
        self.assertNotIn(".env\"", blob.replace(".env.example", ""))  # the real .env is never listed

    def test_infra_ci_messaging_and_owners(self):
        self.assertEqual({s["name"] for s in self.F["infra"]["compose"]}, {"api", "db"})
        self.assertIn({"kind": "Deployment", "name": "shop-api", "file": "deploy/k8s.yaml"}, self.F["infra"]["k8s"])
        self.assertIn("google_sql_database_instance", {t["type"] for t in self.F["infra"]["terraform"]})
        self.assertEqual(self.F["ci"][0]["jobs"], ["test", "lint"])
        self.assertIn({"kind": "Kafka", "name": "order.created", "direction": "consume", "file": "api/server.js"}, self.F["messaging"])
        self.assertEqual(self.F["adr_dirs"], ["docs/adr"])
        self.assertEqual(self.F["codeowners"][1], {"pattern": "/api/", "owners": ["@payments"]})

    def test_framework_folders_are_left_out(self):
        make_repo(self.repo, {".claude/skills/x/scripts/y.py": "@app.get('/framework')\n", "aidlc/knowledge/generated/api.md": "# x\n"})
        self.assertNotIn("/framework", {r["path"] for r in R.scan(self.repo)["routes"]})


class Databases(Base):
    def test_sqlite_snapshot_is_metadata_only_and_read_only(self):
        db = os.path.join(self.tmp, "app.db")
        con = sqlite3.connect(db)
        con.executescript("""
            CREATE TABLE plans (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, price INTEGER CHECK (price >= 0));
            CREATE TABLE subs (id INTEGER PRIMARY KEY, plan_id INTEGER NOT NULL REFERENCES plans(id), status TEXT);
            CREATE INDEX subs_status ON subs(status);
            INSERT INTO plans VALUES (1, 'secret-plan-name', 100);
        """)
        con.commit()
        con.close()
        before = os.path.getmtime(db)
        snap = D.introspect_sqlite(db)
        self.assertEqual(os.path.getmtime(db), before)
        t = {t["name"]: t for t in snap["tables"]}
        cols = {f["name"]: f for f in t["subs"]["fields"]}
        self.assertEqual(cols["plan_id"]["ref"], "plans")
        self.assertFalse(cols["plan_id"]["nullable"])
        self.assertTrue({f["name"]: f for f in t["plans"]["fields"]}["name"]["unique"])
        self.assertIn("price >= 0", t["plans"]["checks"])
        self.assertIn("subs_status", t["subs"]["indexes"])
        self.assertNotIn("secret-plan-name", json.dumps(snap))   # rows are never read

    def test_dump_with_comments(self):
        dump = os.path.join(self.tmp, "schema.sql")
        with open(dump, "w") as f:
            f.write("CREATE TABLE public.accounts (id integer NOT NULL, state text, CONSTRAINT accounts_pkey PRIMARY KEY (id));\n"
                    "COMMENT ON TABLE public.accounts IS 'A paying customer''s account';\n"
                    "COMMENT ON COLUMN public.accounts.state IS 'active, frozen or closed';\n"
                    "CREATE VIEW public.active_accounts AS SELECT 1;\n")
        snap = D.from_dump(dump)
        acc = next(t for t in snap["tables"] if t["name"] == "accounts")
        self.assertEqual(acc["comment"], "A paying customer's account")
        self.assertEqual({f["name"]: f["comment"] for f in acc["fields"]}["state"], "active, frozen or closed")
        self.assertTrue(acc["fields"][0]["pk"])
        self.assertIn("active_accounts", {t["name"] for t in snap["tables"] if t["kind"] == "view"})

    def test_cli_refuses_a_url_in_env_and_never_prints_it(self):
        url = "postgres://admin:hunter2@127.0.0.1:1/nodb"
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "db_schema.py"), "introspect", "--env", url, "--name", "main",
                            "--hub", self.tmp], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("NAME of an environment variable", r.stderr)
        self.assertNotIn("hunter2", r.stderr)
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "db_schema.py"), "introspect", "--env", "TEST_DB_URL", "--name", "main",
                            "--hub", self.tmp], capture_output=True, text=True, env=dict(os.environ, TEST_DB_URL=url, PGCONNECT_TIMEOUT="2"), timeout=60)
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("hunter2", r.stdout + r.stderr)

    def test_scrub_and_snapshot_names(self):
        self.assertEqual(D.scrub("could not connect to postgres://u:p%40ss@h/db", "postgres://u:p%40ss@h/db"), "could not connect to <url>")
        self.assertIn("<password>", D.scrub("auth failed for p@ss", "postgres://u:p%40ss@h/db"))
        with self.assertRaises(SystemExit):
            D.snapshot_path(self.tmp, "../escape")

    def test_snapshot_with_credential_text_is_refused(self):
        snap = {"dialect": "sqlite", "tables": [{"name": "t", "kind": "table", "comment": "password='abcdefgh1'", "fields": [],
                                                 "checks": [], "indexes": [], "rows_estimate": None}], "enums": []}
        with self.assertRaises(SystemExit):
            D.write_snapshot(self.tmp, "main", snap, "test")
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "sources", "db", "main.json")))


class GenericProfile(Base):
    """The whole path: config with profile generic, a DB snapshot, kb_build build, then check."""

    def kb(self, *args):
        return subprocess.run([sys.executable, KB, *args], cwd=self.repo, capture_output=True, text=True)

    def setUp(self):
        super().setUp()
        make_repo(self.repo, {"aidlc/config.toml": '[knowledge]\nroot = "aidlc/knowledge"\nprofile = "generic"\n',
                              "aidlc/knowledge/README.md": "---\ntitle: Start here\naudience: [all]\nsummary: s\nowner: architect\nreviewed: 2026-01-01\n---\n\n# Hub\n"})
        dump = os.path.join(self.tmp, "schema.sql")
        with open(dump, "w") as f:
            f.write("CREATE TABLE payments (id int PRIMARY KEY, invoice_id int REFERENCES invoices(id), state text CHECK (state IN ('ok','failed')));\n")
        D.write_snapshot(os.path.join(self.repo, "aidlc", "knowledge"), "main", D.from_dump(dump), "dump schema.sql")

    def test_build_then_check_passes_and_pages_hold_the_facts(self):
        r = self.kb("build")
        self.assertEqual(r.returncode, 0, r.stderr)
        gen = os.path.join(self.repo, "aidlc", "knowledge", "generated")
        self.assertEqual(sorted(os.listdir(gen)), ["api.md", "data.md", "facts.json", "integrations.md", "runtime.md", "screens.md", "system.md"])
        data = slurp(os.path.join(gen, "data.md"))
        self.assertIn("Database `main`", data)
        self.assertIn("`state IN ('ok','failed')`", data)
        self.assertIn("erDiagram", data)
        self.assertIn("`OrderStatus`", data)
        api = slurp(os.path.join(gen, "api.md"))
        self.assertIn("`/v1/refunds`", api)
        for page in os.listdir(gen):
            self.assertNotIn(FAKE_SECRET, slurp(os.path.join(gen, page)))
        r = self.kb("check")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("Result: PASS", r.stdout)

    def test_check_fails_when_the_code_changes(self):
        self.kb("build")
        make_repo(self.repo, {"api/extra.js": "const express = require('express');\napp.get('/new-route', x);\n"})
        r = self.kb("check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("generated/api.md", r.stdout)

    def test_features_page_only_with_specs(self):
        make_repo(self.repo, {"aidlc/specs/README.md": "# Specs\n"})
        self.kb("build")
        self.assertTrue(os.path.isfile(os.path.join(self.repo, "aidlc", "knowledge", "generated", "features.md")))


if __name__ == "__main__":
    unittest.main(verbosity=1)
