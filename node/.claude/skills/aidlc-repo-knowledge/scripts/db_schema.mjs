#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-repo-knowledge/scripts/db_schema.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as R from "./repo_scan.mjs";
const { argparse, json, os, re, sqlite3, subprocess, sys, tempfile, urllib } = $.std;
const __doc__ = `Turn a database into a schema snapshot the knowledge hub reads: structure and meaning, never rows.

Usage:
  db_schema.mjs introspect --env DATABASE_URL --name main [--schema public ...] [--hub aidlc/knowledge] [--row-estimates]
  db_schema.mjs from-dump  schema.sql --name main [--hub aidlc/knowledge]     # pg_dump --schema-only, mysqldump --no-data, any DDL
  db_schema.mjs from-sqlite app.db --name main [--hub aidlc/knowledge]
  db_schema.mjs show --name main [--hub aidlc/knowledge]                     # what a snapshot holds, as Markdown

Writes \`<hub>/sources/db/<name>.json\`, which \`repo_pages.mjs\` (the \`generic\` knowledge profile) turns into
the data model page, and which \`biz_mine.mjs\` mines for lifecycles, constraints and comments.

What a snapshot holds: tables and views, columns (type, nullable, default kind), primary, foreign and
unique keys, CHECK constraints, enum types, table and column comments; with --row-estimates, the
planner's row estimate per table (a size class, never a count of anything the user asked for).

Safety, by construction:
- Only catalog queries (information_schema, pg_catalog, sqlite_master, PRAGMA): no SELECT on a user table,
  ever, so no row value can reach the snapshot.
- The session is read-only: PostgreSQL \`default_transaction_read_only=on\`, MySQL \`START TRANSACTION READ ONLY\`,
  SQLite \`mode=ro\` plus \`PRAGMA query_only\`.
- The connection URL is read from the environment variable you name and never printed, logged or stored;
  the password goes to the client through its environment or a 0600 temp file, never on the command line.
  The snapshot records the variable's name and the dialect, not the host, user or database name.
- Ask for a replica or a schema-only dump before pointing it at production.
`;

export const SEP = "\u001f";
export const IDENT = re.compile(String.raw`^[A-Za-z_][\w$]*$`);
export function snapshot_path(hub, name) {
  if (!$.T($.match(IDENT, name))) {
    sys.exit(`--name \`${$.str(name)}\` must be a plain identifier (letters, digits, _)`);
  }
  return os.path.join(hub, "sources", "db", $.plus(name, ".json"));
}

/** Remove the URL and its password from a client's error text. */
export function scrub(text, url) {
  let pw;
  if ($.T(url)) {
    text = $.replace(text, url, "<url>");
    pw = urllib.parse.urlparse(url).password;
    if ($.T(pw)) {
      text = $.replace($.replace(text, pw, "<password>"), urllib.parse.unquote(pw), "<password>");
    }
  }
  return re.sub(String.raw`://[^@\s/]+@`, "://<credentials>@", text);
}

export function _table(name, kind = "table", comment = "") {
  return $.dict({ name: name, kind: kind, comment: comment, fields: [], checks: [], indexes: [], rows_estimate: null });
}

export function _finish(snap) {
  let t;
  for (t of $.iter($.at(snap, "tables"))) {
    $.put(t, "checks", $.sorted($.set($.at(t, "checks"))));
    $.put(t, "indexes", $.sorted($.set($.at(t, "indexes"))));
  }
  $.put(snap, "tables", $.sorted($.at(snap, "tables"), { key: (t) => $.at(t, "name") }));
  $.put(snap, "enums", $.sorted($.at(snap, "enums"), { key: (e) => $.at(e, "name") }));
  return snap;
}

// ---------------------------------------------------------------- PostgreSQL
export const PG_QUERIES = $.dict({
  tables: `select c.relname, case c.relkind when 'v' then 'view' when 'm' then 'view' else 'table' end,
        coalesce(replace(replace(obj_description(c.oid, 'pg_class'), E'\\n', ' '), E'\\x1f', ' '), ''), greatest(c.reltuples, 0)::bigint, n.nspname
        from pg_class c join pg_namespace n on n.oid = c.relnamespace
        where c.relkind in ('r','p','v','m') and n.nspname = any(%(schemas)s) order by 5, 1`,
  columns: `select c.relname, a.attname, format_type(a.atttypid, a.atttypmod), not a.attnotnull,
        case when a.attidentity <> '' or pg_get_expr(d.adbin, d.adrelid) like 'nextval(%%' then 'generated'
             when d.adbin is not null then 'default' else '' end,
        coalesce(replace(replace(col_description(c.oid, a.attnum), E'\\n', ' '), E'\\x1f', ' '), ''), n.nspname
        from pg_attribute a join pg_class c on c.oid = a.attrelid join pg_namespace n on n.oid = c.relnamespace
        left join pg_attrdef d on d.adrelid = a.attrelid and d.adnum = a.attnum
        where a.attnum > 0 and not a.attisdropped and c.relkind in ('r','p','v','m') and n.nspname = any(%(schemas)s)
        order by 7, 1, a.attnum`,
  constraints: "select c.relname, k.contype, replace(pg_get_constraintdef(k.oid), E'\\n', ' '), n.nspname\n        from pg_constraint k join pg_class c on c.oid = k.conrelid join pg_namespace n on n.oid = c.relnamespace\n        where k.contype in ('p','f','u','c') and n.nspname = any(%(schemas)s) order by 4, 1, 2, 3",
  indexes: "select t.relname, i.relname, n.nspname from pg_index x join pg_class i on i.oid = x.indexrelid\n        join pg_class t on t.oid = x.indrelid join pg_namespace n on n.oid = t.relnamespace\n        where not x.indisprimary and n.nspname = any(%(schemas)s) order by 3, 1, 2",
  enums: "select t.typname, e.enumlabel from pg_type t join pg_enum e on e.enumtypid = t.oid\n        join pg_namespace n on n.oid = t.typnamespace where n.nspname = any(%(schemas)s) order by 1, e.enumsortorder",
});
export function pg_env(url) {
  const u = urllib.parse.urlparse(url);
  const env = $.dict(os.environ);
  const q = $.dict($.arr($.items(urllib.parse.parse_qs(u.query))).map(([k, v]) => [k, $.at(v, 0)]));
  $.update(env, $.dict($.arr($.items($.dict({
    PGHOST: $.or(urllib.parse.unquote($.or(u.hostname, () => "")), () => $.get(q, "host", "")), PGPORT: $.str($.or(u.port, () => "")),
    PGUSER: urllib.parse.unquote($.or(u.username, () => "")), PGPASSWORD: urllib.parse.unquote($.or(u.password, () => "")),
    PGDATABASE: urllib.parse.unquote($.lstrip(u.path, "/")), PGSSLMODE: $.get(q, "sslmode", ""),
    PGOPTIONS: "-c default_transaction_read_only=on -c statement_timeout=30000",
    PGAPPNAME: "aidlc-db-schema",
  }))).filter(([k, v]) => $.T(v)).map(([k, v]) => [k, v])));
  return env;
}

export function pg_run(url, sql, schemas) {
  const lit = (("array[" + $.join(",", $.arr(schemas).map((s) => ($.plus("'", s) + "'")))) + "]::name[]");
  sql = $.replace($.replace(sql, "%(schemas)s", lit), "%%", "%");
  const r = subprocess.run([
    "psql", "-X", "-q", "-A", "-t", "-F", SEP, "-v", "ON_ERROR_STOP=1",
    "-c", "begin transaction read only", "-c", sql, "-c", "rollback",
  ], { env: pg_env(url), capture_output: true, text: true, timeout: 120 });
  if ($.T(r.returncode)) {
    sys.exit($.plus("psql failed: ", scrub($.strip(r.stderr), url)));
  }
  return $.splitlines(r.stdout).filter((l) => $.T(l) && !$.in_(l, $.tuple(["BEGIN", "ROLLBACK"]))).map((l) => $.split(l, SEP));
}

export function introspect_pg(url, schemas, estimates) {
  let kind, comment, rows, tname, col, typ, nullable, default_, ctype, cdef, iname, name, schema, t, f;
  const snap = $.dict({ dialect: "postgresql", tables: [], enums: [] });
  const by = $.dict();
  const multi = $.len(schemas) > 1;
  const qual = (schema, name) => (multi || schema !== "public" ? `${$.str(schema)}.${$.str(name)}` : name);
  for ([name, kind, comment, rows, schema] of $.iter(pg_run(url, $.at(PG_QUERIES, "tables"), schemas))) {
    t = _table(qual(schema, name), kind, comment);
    $.put(t, "rows_estimate", ($.T(estimates) && kind === "table" ? $.int(rows) : null));
    $.put(by, $.at(t, "name"), t);
  }
  for ([tname, col, typ, nullable, default_, comment, schema] of $.iter(pg_run(url, $.at(PG_QUERIES, "columns"), schemas))) {
    t = $.get(by, qual(schema, tname));
    if ($.T(t)) {
      f = R._field(col, typ, nullable === "t");
      $.update(f, $.dict({ default: default_, comment: comment }));
      $.append($.at(t, "fields"), f);
    }
  }
  for ([tname, ctype, cdef, schema] of $.iter(pg_run(url, $.at(PG_QUERIES, "constraints"), schemas))) {
    t = $.get(by, qual(schema, tname));
    if ($.T(t)) {
      _apply_constraint(t, $.at($.dict({ p: "PRIMARY", f: "FOREIGN", u: "UNIQUE", c: "CHECK" }), ctype), cdef);
    }
  }
  for ([tname, iname, schema] of $.iter(pg_run(url, $.at(PG_QUERIES, "indexes"), schemas))) {
    t = $.get(by, qual(schema, tname));
    if ($.T(t)) {
      $.append($.at(t, "indexes"), iname);
    }
  }
  const enums = $.dict();
  for (const [typ, label] of $.iter(pg_run(url, $.at(PG_QUERIES, "enums"), schemas))) {
    $.append($.setdefault(enums, typ, []), label);
  }
  $.put(snap, "enums", $.arr($.items(enums)).map(([k, v]) => $.dict({ name: k, values: v })));
  $.put(snap, "tables", $.list($.values(by)));
  return snap;
}

/** `(a > 0)` -> `a > 0` when the outer parentheses wrap the whole expression (PostgreSQL adds them). */
export function unwrap(expr) {
  let depth;
  expr = $.strip(expr);
  while ($.startswith(expr, "(") && $.endswith(expr, ")")) {
    depth = 0;
    for (const [i, ch] of $.iter($.enumerate(expr))) {
      depth = $.iadd(depth, $.get($.dict({ "(": 1, ")": -1 }), ch, 0));
      if ($.eq(depth, 0) && $.lt(i, ($.len(expr) - 1))) {
        return expr;
      }
    }
    expr = $.strip($.slice(expr, 1, -1));
  }
  return expr;
}

export function _apply_constraint(t, kind, cdef) {
  let ref, m, $$1, $$2;
  const cols = $.dict($.arr($.at(t, "fields")).map((f) => [$.at(f, "name"), f]));
  const inner = re.search(String.raw`\(([^)]*)\)`, cdef);
  const names = ($.T(inner) ? $.split(inner.group(1), ",").map((c) => R._ident(c)) : []);
  if (kind === "PRIMARY") {
    for (const n of $.iter(names)) {
      if ($.in_(n, cols)) {
        [$$2, $$1] = [true, false];
        $.put($.at(cols, n), "pk", $$2);
        $.put($.at(cols, n), "nullable", $$1);
      }
    }
  } else if (kind === "FOREIGN") {
    ref = re.search("REFERENCES\\s+([\\w.\\\"`]+)", cdef, re.I);
    for (const n of $.iter(names)) {
      if ($.in_(n, cols) && $.T(ref)) {
        $.put($.at(cols, n), "ref", R._ident(ref.group(1)));
      }
    }
  } else if (kind === "UNIQUE") {
    if ($.len(names) === 1 && $.in_($.at(names, 0), cols)) {
      $.put($.at(cols, $.at(names, 0)), "unique", true);
    } else if (names.length > 0) {
      $.append($.at(t, "indexes"), (("unique (" + $.join(", ", names)) + ")"));
    }
  } else if (kind === "CHECK") {
    m = re.search(String.raw`CHECK\s*\((.*)\)`, cdef, $.bitor(re.I, re.S));
    $.append($.at(t, "checks"), R.clean(unwrap(($.T(m) ? m.group(1) : cdef))));
  }
}

// ---------------------------------------------------------------- MySQL / MariaDB
export const MY_QUERIES = $.dict({
  tables: String.raw`select TABLE_NAME, if(TABLE_TYPE='VIEW','view','table'), replace(TABLE_COMMENT, '\n', ' '), coalesce(TABLE_ROWS, 0) from information_schema.TABLES where TABLE_SCHEMA = database() order by 1`,
  columns: String.raw`select TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE='YES', if(EXTRA like '%auto_increment%' or EXTRA like '%GENERATED%','generated', if(COLUMN_DEFAULT is null,'','default')), replace(COLUMN_COMMENT, '\n', ' '), COLUMN_KEY from information_schema.COLUMNS where TABLE_SCHEMA = database() order by TABLE_NAME, ORDINAL_POSITION`,
  fks: "select TABLE_NAME, COLUMN_NAME, REFERENCED_TABLE_NAME from information_schema.KEY_COLUMN_USAGE where TABLE_SCHEMA = database() and REFERENCED_TABLE_NAME is not null order by 1, 2",
  checks: "select tc.TABLE_NAME, cc.CHECK_CLAUSE from information_schema.TABLE_CONSTRAINTS tc join information_schema.CHECK_CONSTRAINTS cc on cc.CONSTRAINT_SCHEMA = tc.CONSTRAINT_SCHEMA and cc.CONSTRAINT_NAME = tc.CONSTRAINT_NAME where tc.TABLE_SCHEMA = database() and tc.CONSTRAINT_TYPE = 'CHECK' order by 1, 2",
});
export function my_run(url, sql, optional = false) {
  let f, cnf, r;
  const u = urllib.parse.urlparse(url);
  const $$3 = tempfile.NamedTemporaryFile("w", { suffix: ".cnf", delete: false });
  f = $.enter($$3);
  try {
    os.chmod(f.name, 384);
    f.write(("[client]\n" + $.join("", $.arr($.tuple([
      $.tuple(["host", u.hostname]), $.tuple(["port", u.port]), $.tuple(["user", urllib.parse.unquote($.or(u.username, () => ""))]),
      $.tuple(["password", urllib.parse.unquote($.or(u.password, () => ""))]),
    ])).filter(([k, v]) => $.T(v)).map(([k, v]) => `${$.str(k)}=${$.str(v)}\n`))));
    cnf = f.name;
  } finally {
    $.exit($$3);
  }
  try {
    r = subprocess.run([
      "mysql", `--defaults-extra-file=${$.str(cnf)}`, "--batch", "--skip-column-names", "--raw",
      urllib.parse.unquote($.lstrip(u.path, "/")), "-e",
      ($.plus("SET SESSION TRANSACTION READ ONLY; START TRANSACTION READ ONLY; ", sql) + "; ROLLBACK;"),
    ], { capture_output: true, text: true, timeout: 120 });
  } finally {
    os.unlink(cnf);
  }
  if ($.T(r.returncode)) {
    if ($.T(optional)) {
      return [];
    }
    sys.exit($.plus("mysql failed: ", scrub($.strip(r.stderr), url)));
  }
  return $.splitlines(r.stdout).filter((l) => $.T(l)).map((l) => $.split(l, "\t"));
}

export function introspect_mysql(url, estimates) {
  let t, f;
  const snap = $.dict({ dialect: "mysql", tables: [], enums: [] });
  const by = $.dict();
  for (const [name, kind, comment, rows] of $.iter(my_run(url, $.at(MY_QUERIES, "tables")))) {
    t = _table(name, kind, comment);
    $.put(t, "rows_estimate", ($.T(estimates) && kind === "table" ? $.int(rows) : null));
    $.put(by, name, t);
  }
  for (const [tname, col, typ, nullable, default_, comment, key] of $.iter(my_run(url, $.at(MY_QUERIES, "columns")))) {
    t = $.get(by, tname);
    if (!$.T(t)) {
      continue;
    }
    f = R._field(col, typ, nullable === "1", key === "PRI", undefined, key === "UNI");
    $.update(f, $.dict({ default: default_, comment: comment }));
    $.append($.at(t, "fields"), f);
    if ($.startswith($.lower(typ), $.tuple(["enum(", "set("]))) {
      $.append($.at(snap, "enums"), $.dict({ name: `${$.str(tname)}.${$.str(col)}`, values: re.findall("'([^']*)'", typ) }));
    }
  }
  for (const [tname, col, ref] of $.iter(my_run(url, $.at(MY_QUERIES, "fks")))) {
    for (f of $.iter($.at($.get(by, tname, $.dict({ fields: [] })), "fields"))) {
      if ($.eq($.at(f, "name"), col)) {
        $.put(f, "ref", ref);
      }
    }
  }
  for (const [tname, clause] of $.iter(my_run(url, $.at(MY_QUERIES, "checks"), true))) {
    // MySQL < 8.0.16 has no CHECK_CONSTRAINTS
    if ($.in_(tname, by)) {
      $.append($.at($.at(by, tname), "checks"), R.clean(clause));
    }
  }
  $.put(snap, "tables", $.list($.values(by)));
  return snap;
}

// ---------------------------------------------------------------- SQLite
export function introspect_sqlite(path, estimates = false) {
  let _seq, iname, unique, snap, objs, t, q, f, cols, _, icols, parsed;
  if (!os.path.isfile(path)) {
    sys.exit(`no SQLite file at ${$.str(path)}`);
  }
  const con = sqlite3.connect(`file:${os.path.abspath(path)}?mode=ro`, { uri: true });
  try {
    con.execute("PRAGMA query_only = ON");
    snap = $.dict({ dialect: "sqlite", tables: [], enums: [] });
    objs = con.execute("select name, type, sql from sqlite_master where type in ('table','view') and name not like 'sqlite_%' order by name").fetchall();
    for (const [name, typ, ddl] of $.iter(objs)) {
      t = _table(name, (typ === "view" ? "view" : "table"));
      q = $.replace(name, "\"", "\"\"");
      for (const [_cid, col, ctype, notnull, default_, pk] of $.iter(con.execute(`PRAGMA table_info("${q}")`))) {
        f = R._field(col, $.or(ctype, () => ""), (!$.T(notnull) && !$.T(pk)), $.bool(pk));
        $.update(f, $.dict({ default: (default_ != null ? "default" : ""), comment: "" }));
        $.append($.at(t, "fields"), f);
      }
      cols = $.dict($.arr($.at(t, "fields")).map((f) => [$.at(f, "name"), f]));
      for (const row of $.iter(con.execute(`PRAGMA foreign_key_list("${q}")`))) {
        if ($.in_($.at(row, 3), cols)) {
          $.put($.at(cols, $.at(row, 3)), "ref", $.at(row, 2));
        }
      }
      for ([_seq, iname, unique, ..._] of $.iter(con.execute(`PRAGMA index_list("${q}")`))) {
        icols = $.arr(con.execute(`PRAGMA index_info("${$.replace(iname, $.chr(34), $.times($.chr(34), 2))}")`)).map((r) => $.at(r, 2));
        if ($.T(unique) && $.len(icols) === 1 && $.in_($.at(icols, 0), cols)) {
          $.put($.at(cols, $.at(icols, 0)), "unique", true);
        } else if (!$.startswith(iname, "sqlite_autoindex")) {
          $.append($.at(t, "indexes"), iname);
        }
      }
      if ($.T(ddl) && typ === "table") {
        [parsed, _] = $.unpack(R.sql_schema("", ddl), 2);
        for (const e of $.iter($.values(parsed))) {
          $.put(t, "checks", $.iadd($.at(t, "checks"), $.at(e, "checks")));
        }
      }
      $.append($.at(snap, "tables"), t);
    }
    return snap;
  } finally {
    con.close();
  }
}

// ---------------------------------------------------------------- dumps
export function from_dump(path) {
  let name, e, t, f;
  const text = ($.le(os.path.getsize(path), R.MAX_BYTES) ? R.read(path) : $.open(path, { encoding: "utf-8", errors: "ignore" }).read());
  const [tables, enums] = $.unpack(R.sql_schema(os.path.basename(path), text), 2);
  const comments = $.dict();
  for (const [kind, target, val] of $.iter(re.findall(String.raw`COMMENT\s+ON\s+(TABLE|COLUMN)\s+([\w.\"]+)\s+IS\s+'((?:[^']|'')*)'`, text, re.I))) {
    $.put(comments, $.tuple([$.upper(kind), ($.upper(kind) === "TABLE" ? R._ident(target) : $.join(".", $.arr($.slice($.split(target, "."), -2)).map((x) => R._ident(x))))]), $.replace(val, "''", "'"));
  }
  const snap = $.dict({ dialect: "sql dump", tables: [], enums: $.arr(enums).map((e) => $.dict({ name: $.at(e, "name"), values: $.at(e, "values") })) });
  for ([name, e] of $.iter($.items(tables))) {
    t = _table(name, "table", R.clean($.get(comments, $.tuple(["TABLE", name]), "")));
    for (f of $.iter($.at(e, "fields"))) {
      f = $.dict(f);
      $.update(f, $.dict({ default: "", comment: R.clean($.get(comments, $.tuple(["COLUMN", `${$.str($.at($.split(name, "."), -1))}.${$.str($.at(f, "name"))}`]), "")) }));
      $.append($.at(t, "fields"), f);
    }
    $.put(t, "checks", $.at(e, "checks"));
    $.append($.at(snap, "tables"), t);
  }
  for (const m of $.iter(re.finditer("CREATE\\s+(?:OR\\s+REPLACE\\s+)?(?:MATERIALIZED\\s+)?VIEW\\s+([\\w.\\\"`]+)", text, re.I))) {
    $.append($.at(snap, "tables"), _table(R._ident(m.group(1)), "view"));
  }
  return snap;
}

// ---------------------------------------------------------------- commands
export function write_snapshot(hub, name, snap, origin) {
  let f;
  snap = _finish($.dict(snap, { name: name, origin: origin }));
  const path = snapshot_path(hub, name);
  os.makedirs(os.path.dirname(path), { exist_ok: true });
  const text = (json.dumps(snap, { indent: 2, sort_keys: true }) + "\n");
  if ($.T($.search(R.SECRETISH, text))) {
    sys.exit("refusing to write: the snapshot contains text that looks like a credential (a comment or default?). Nothing written.");
  }
  const $$4 = $.open(path, "w", { encoding: "utf-8" });
  f = $.enter($$4);
  try {
    f.write(text);
  } finally {
    $.exit($$4);
  }
  const n_cols = $.sum($.arr($.at(snap, "tables")).map((t) => $.len($.at(t, "fields"))));
  $.print(`wrote ${$.str(path)}: ${$.str($.len($.at(snap, "tables")))} tables/views, ${$.str(n_cols)} columns, ${$.str($.len($.at(snap, "enums")))} enums, ${$.str($.sum($.arr($.at(snap, "tables")).map((t) => $.len($.at(t, "checks")))))} CHECK constraints`);
}

export function load_snapshots(hub) {
  const d = os.path.join(hub, "sources", "db");
  const out = [];
  if (os.path.isdir(d)) {
    for (const f of $.iter($.sorted(os.listdir(d)))) {
      if ($.endswith(f, ".json")) {
        try {
          $.append(out, json.loads(R.read(os.path.join(d, f))));
        } catch ($$e) {
          if ($.is_error($$e, $.ValueError)) {
            // nothing to do
          } else {
            throw $$e;
          }
        }
      }
    }
  }
  return out;
}

export function show(snap) {
  let bits;
  let out = [`# Database \`${$.str($.at(snap, "name"))}\` (${$.str($.at(snap, "dialect"))}, from ${$.str($.at(snap, "origin"))})`, ""];
  for (const t of $.iter($.at(snap, "tables"))) {
    $.append(out, ((`## ${$.str($.at(t, "name"))}` + ($.at(t, "kind") !== "table" ? ` (${$.str($.at(t, "kind"))})` : "")) + ($.T($.at(t, "comment")) ? `: ${$.str($.at(t, "comment"))}` : "")));
    for (const f of $.iter($.at(t, "fields"))) {
      bits = $.plus($.plus($.plus($.plus([$.at(f, "type")], ($.T($.at(f, "pk")) ? ["PK"] : [])), ($.T($.at(f, "ref")) ? [`-> ${$.str($.at(f, "ref"))}`] : [])), ($.T($.get(f, "unique")) ? ["unique"] : [])), ($.at(f, "nullable") === false && !$.T($.at(f, "pk")) ? ["not null"] : []));
      $.append(out, ((`- \`${$.str($.at(f, "name"))}\` ` + $.join(", ", bits)) + ($.T($.get(f, "comment")) ? `: ${$.str($.at(f, "comment"))}` : "")));
    }
    out = $.iadd(out, $.plus($.arr($.at(t, "checks")).map((c) => `- CHECK ${$.str(c)}`), [""]));
  }
  for (const e of $.iter($.at(snap, "enums"))) {
    $.append(out, (`- enum \`${$.str($.at(e, "name"))}\`: ` + $.join(", ", $.at(e, "values"))));
  }
  return ($.join("\n", out) + "\n");
}

export function main() {
  let path, snap;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  const sp = ap.add_subparsers({ dest: "cmd", required: true });
  const i = sp.add_parser("introspect");
  i.add_argument("--env", { required: true, help: "the NAME of the environment variable that holds the connection URL" });
  i.add_argument("--schema", { action: "append", default: null, help: "PostgreSQL schema (repeatable; default public)" });
  i.add_argument("--row-estimates", { action: "store_true" });
  const d = sp.add_parser("from-dump");
  d.add_argument("file");
  const s = sp.add_parser("from-sqlite");
  s.add_argument("file");
  const sh = sp.add_parser("show");
  for (const p of $.iter($.tuple([i, d, s, sh]))) {
    p.add_argument("--name", { required: true });
    p.add_argument("--hub", { default: "aidlc/knowledge" });
  }
  const a = ap.parse_args();
  if (a.cmd === "show") {
    path = snapshot_path(a.hub, a.name);
    if (!os.path.isfile(path)) {
      sys.exit(`no snapshot ${$.str(path)}`);
    }
    $.print(show(json.loads(R.read(path))), { end: "" });
    return;
  }
  if (a.cmd === "from-dump") {
    write_snapshot(a.hub, a.name, from_dump(a.file), ("dump " + os.path.basename(a.file)));
    return;
  }
  if (a.cmd === "from-sqlite") {
    write_snapshot(a.hub, a.name, introspect_sqlite(a.file), ("sqlite file " + os.path.basename(a.file)));
    return;
  }
  if (!$.T($.match(IDENT, a.env))) {
    sys.exit("--env takes the NAME of an environment variable, not a URL");
  }
  const url = $.get(os.environ, a.env, "");
  if (!$.T(url)) {
    sys.exit(`$${$.str(a.env)} is empty: export the connection URL in that variable first (it is never printed or stored)`);
  }
  const scheme = $.at($.split(urllib.parse.urlparse(url).scheme, "+"), 0);
  const schemas = $.or(a.schema, () => ["public"]);
  for (const s_ of $.iter(schemas)) {
    if (!$.T($.match(IDENT, s_))) {
      sys.exit(`--schema \`${$.str(s_)}\` must be a plain identifier`);
    }
  }
  if ($.in_(scheme, $.tuple(["postgres", "postgresql"]))) {
    snap = introspect_pg(url, schemas, a.row_estimates);
  } else if ($.in_(scheme, $.tuple(["mysql", "mariadb"]))) {
    snap = introspect_mysql(url, a.row_estimates);
  } else if (scheme === "sqlite") {
    snap = introspect_sqlite(($.startswith(url, "sqlite:///") ? urllib.parse.urlparse(url).path : $.at($.split(url, ":", 1), 1)), a.row_estimates);
  } else {
    sys.exit(`unsupported database type \`${$.str(scheme)}\`: use postgres://, mysql:// or sqlite:///, or a schema dump with from-dump`);
  }
  write_snapshot(a.hub, a.name, snap, `live database via $${$.str(a.env)}`);
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
