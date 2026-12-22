#!/usr/bin/env python3
"""Turn a database into a schema snapshot the knowledge hub reads: structure and meaning, never rows.

Usage:
  db_schema.py introspect --env DATABASE_URL --name main [--schema public ...] [--hub aidlc/knowledge] [--row-estimates]
  db_schema.py from-dump  schema.sql --name main [--hub aidlc/knowledge]     # pg_dump --schema-only, mysqldump --no-data, any DDL
  db_schema.py from-sqlite app.db --name main [--hub aidlc/knowledge]
  db_schema.py show --name main [--hub aidlc/knowledge]                     # what a snapshot holds, as Markdown

Writes `<hub>/sources/db/<name>.json`, which `repo_pages.py` (the `generic` knowledge profile) turns into
the data model page, and which `biz_mine.py` mines for lifecycles, constraints and comments.

What a snapshot holds: tables and views, columns (type, nullable, default kind), primary, foreign and
unique keys, CHECK constraints, enum types, table and column comments; with --row-estimates, the
planner's row estimate per table (a size class, never a count of anything the user asked for).

Safety, by construction:
- Only catalog queries (information_schema, pg_catalog, sqlite_master, PRAGMA): no SELECT on a user table,
  ever, so no row value can reach the snapshot.
- The session is read-only: PostgreSQL `default_transaction_read_only=on`, MySQL `START TRANSACTION READ ONLY`,
  SQLite `mode=ro` plus `PRAGMA query_only`.
- The connection URL is read from the environment variable you name and never printed, logged or stored;
  the password goes to the client through its environment or a 0600 temp file, never on the command line.
  The snapshot records the variable's name and the dialect, not the host, user or database name.
- Ask for a replica or a schema-only dump before pointing it at production.
"""
import argparse, json, os, re, sqlite3, subprocess, sys, tempfile
from urllib.parse import urlparse, unquote, parse_qs

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repo_scan as R

SEP = "\x1f"
IDENT = re.compile(r"^[A-Za-z_][\w$]*$")


def snapshot_path(hub, name):
    if not IDENT.match(name):
        sys.exit(f"--name `{name}` must be a plain identifier (letters, digits, _)")
    return os.path.join(hub, "sources", "db", name + ".json")


def scrub(text, url):
    """Remove the URL and its password from a client's error text."""
    if url:
        text = text.replace(url, "<url>")
        pw = urlparse(url).password
        if pw:
            text = text.replace(pw, "<password>").replace(unquote(pw), "<password>")
    return re.sub(r"://[^@\s/]+@", "://<credentials>@", text)


def _table(name, kind="table", comment=""):
    return {"name": name, "kind": kind, "comment": comment, "fields": [], "checks": [], "indexes": [], "rows_estimate": None}


def _finish(snap):
    for t in snap["tables"]:
        t["checks"] = sorted(set(t["checks"]))
        t["indexes"] = sorted(set(t["indexes"]))
    snap["tables"] = sorted(snap["tables"], key=lambda t: t["name"])
    snap["enums"] = sorted(snap["enums"], key=lambda e: e["name"])
    return snap


# ---------------------------------------------------------------- PostgreSQL

PG_QUERIES = {
    "tables": """select c.relname, case c.relkind when 'v' then 'view' when 'm' then 'view' else 'table' end,
        coalesce(replace(replace(obj_description(c.oid, 'pg_class'), E'\\n', ' '), E'\\x1f', ' '), ''), greatest(c.reltuples, 0)::bigint, n.nspname
        from pg_class c join pg_namespace n on n.oid = c.relnamespace
        where c.relkind in ('r','p','v','m') and n.nspname = any(%(schemas)s) order by 5, 1""",
    "columns": """select c.relname, a.attname, format_type(a.atttypid, a.atttypmod), not a.attnotnull,
        case when a.attidentity <> '' or pg_get_expr(d.adbin, d.adrelid) like 'nextval(%%' then 'generated'
             when d.adbin is not null then 'default' else '' end,
        coalesce(replace(replace(col_description(c.oid, a.attnum), E'\\n', ' '), E'\\x1f', ' '), ''), n.nspname
        from pg_attribute a join pg_class c on c.oid = a.attrelid join pg_namespace n on n.oid = c.relnamespace
        left join pg_attrdef d on d.adrelid = a.attrelid and d.adnum = a.attnum
        where a.attnum > 0 and not a.attisdropped and c.relkind in ('r','p','v','m') and n.nspname = any(%(schemas)s)
        order by 7, 1, a.attnum""",
    "constraints": """select c.relname, k.contype, replace(pg_get_constraintdef(k.oid), E'\\n', ' '), n.nspname
        from pg_constraint k join pg_class c on c.oid = k.conrelid join pg_namespace n on n.oid = c.relnamespace
        where k.contype in ('p','f','u','c') and n.nspname = any(%(schemas)s) order by 4, 1, 2, 3""",
    "indexes": """select t.relname, i.relname, n.nspname from pg_index x join pg_class i on i.oid = x.indexrelid
        join pg_class t on t.oid = x.indrelid join pg_namespace n on n.oid = t.relnamespace
        where not x.indisprimary and n.nspname = any(%(schemas)s) order by 3, 1, 2""",
    "enums": """select t.typname, e.enumlabel from pg_type t join pg_enum e on e.enumtypid = t.oid
        join pg_namespace n on n.oid = t.typnamespace where n.nspname = any(%(schemas)s) order by 1, e.enumsortorder""",
}


def pg_env(url):
    u = urlparse(url)
    env = dict(os.environ)
    q = {k: v[0] for k, v in parse_qs(u.query).items()}
    env.update({k: v for k, v in {"PGHOST": unquote(u.hostname or "") or q.get("host", ""), "PGPORT": str(u.port or ""),
                                  "PGUSER": unquote(u.username or ""), "PGPASSWORD": unquote(u.password or ""),
                                  "PGDATABASE": unquote(u.path.lstrip("/")), "PGSSLMODE": q.get("sslmode", ""),
                                  "PGOPTIONS": "-c default_transaction_read_only=on -c statement_timeout=30000",
                                  "PGAPPNAME": "aidlc-db-schema"}.items() if v})
    return env


def pg_run(url, sql, schemas):
    lit = "array[" + ",".join("'" + s + "'" for s in schemas) + "]::name[]"
    sql = sql.replace("%(schemas)s", lit).replace("%%", "%")
    r = subprocess.run(["psql", "-X", "-q", "-A", "-t", "-F", SEP, "-v", "ON_ERROR_STOP=1",
                        "-c", "begin transaction read only", "-c", sql, "-c", "rollback"],
                       env=pg_env(url), capture_output=True, text=True, timeout=120)
    if r.returncode:
        sys.exit("psql failed: " + scrub(r.stderr.strip(), url))
    return [l.split(SEP) for l in r.stdout.splitlines() if l and l not in ("BEGIN", "ROLLBACK")]


def introspect_pg(url, schemas, estimates):
    snap = {"dialect": "postgresql", "tables": [], "enums": []}
    by = {}
    multi = len(schemas) > 1
    qual = lambda schema, name: f"{schema}.{name}" if multi or schema != "public" else name
    for name, kind, comment, rows, schema in pg_run(url, PG_QUERIES["tables"], schemas):
        t = _table(qual(schema, name), kind, comment)
        t["rows_estimate"] = int(rows) if estimates and kind == "table" else None
        by[t["name"]] = t
    for tname, col, typ, nullable, default, comment, schema in pg_run(url, PG_QUERIES["columns"], schemas):
        t = by.get(qual(schema, tname))
        if t:
            f = R._field(col, typ, nullable=nullable == "t")
            f.update({"default": default, "comment": comment})
            t["fields"].append(f)
    for tname, ctype, cdef, schema in pg_run(url, PG_QUERIES["constraints"], schemas):
        t = by.get(qual(schema, tname))
        if t:
            _apply_constraint(t, {"p": "PRIMARY", "f": "FOREIGN", "u": "UNIQUE", "c": "CHECK"}[ctype], cdef)
    for tname, iname, schema in pg_run(url, PG_QUERIES["indexes"], schemas):
        t = by.get(qual(schema, tname))
        if t:
            t["indexes"].append(iname)
    enums = {}
    for typ, label in pg_run(url, PG_QUERIES["enums"], schemas):
        enums.setdefault(typ, []).append(label)
    snap["enums"] = [{"name": k, "values": v} for k, v in enums.items()]
    snap["tables"] = list(by.values())
    return snap


def unwrap(expr):
    """`(a > 0)` -> `a > 0` when the outer parentheses wrap the whole expression (PostgreSQL adds them)."""
    expr = expr.strip()
    while expr.startswith("(") and expr.endswith(")"):
        depth = 0
        for i, ch in enumerate(expr):
            depth += {"(": 1, ")": -1}.get(ch, 0)
            if depth == 0 and i < len(expr) - 1:
                return expr
        expr = expr[1:-1].strip()
    return expr


def _apply_constraint(t, kind, cdef):
    cols = {f["name"]: f for f in t["fields"]}
    inner = re.search(r"\(([^)]*)\)", cdef)
    names = [R._ident(c) for c in inner.group(1).split(",")] if inner else []
    if kind == "PRIMARY":
        for n in names:
            if n in cols:
                cols[n]["pk"], cols[n]["nullable"] = True, False
    elif kind == "FOREIGN":
        ref = re.search(r"REFERENCES\s+([\w.\"`]+)", cdef, re.I)
        for n in names:
            if n in cols and ref:
                cols[n]["ref"] = R._ident(ref.group(1))
    elif kind == "UNIQUE":
        if len(names) == 1 and names[0] in cols:
            cols[names[0]]["unique"] = True
        elif names:
            t["indexes"].append("unique (" + ", ".join(names) + ")")
    elif kind == "CHECK":
        m = re.search(r"CHECK\s*\((.*)\)", cdef, re.I | re.S)
        t["checks"].append(R.clean(unwrap(m.group(1) if m else cdef)))


# ---------------------------------------------------------------- MySQL / MariaDB

MY_QUERIES = {
    "tables": "select TABLE_NAME, if(TABLE_TYPE='VIEW','view','table'), replace(TABLE_COMMENT, '\\n', ' '), coalesce(TABLE_ROWS, 0) "
              "from information_schema.TABLES where TABLE_SCHEMA = database() order by 1",
    "columns": "select TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE='YES', "
               "if(EXTRA like '%auto_increment%' or EXTRA like '%GENERATED%','generated', if(COLUMN_DEFAULT is null,'','default')), "
               "replace(COLUMN_COMMENT, '\\n', ' '), COLUMN_KEY from information_schema.COLUMNS where TABLE_SCHEMA = database() "
               "order by TABLE_NAME, ORDINAL_POSITION",
    "fks": "select TABLE_NAME, COLUMN_NAME, REFERENCED_TABLE_NAME from information_schema.KEY_COLUMN_USAGE "
           "where TABLE_SCHEMA = database() and REFERENCED_TABLE_NAME is not null order by 1, 2",
    "checks": "select tc.TABLE_NAME, cc.CHECK_CLAUSE from information_schema.TABLE_CONSTRAINTS tc join information_schema.CHECK_CONSTRAINTS cc "
              "on cc.CONSTRAINT_SCHEMA = tc.CONSTRAINT_SCHEMA and cc.CONSTRAINT_NAME = tc.CONSTRAINT_NAME "
              "where tc.TABLE_SCHEMA = database() and tc.CONSTRAINT_TYPE = 'CHECK' order by 1, 2",
}


def my_run(url, sql, optional=False):
    u = urlparse(url)
    with tempfile.NamedTemporaryFile("w", suffix=".cnf", delete=False) as f:
        os.chmod(f.name, 0o600)
        f.write("[client]\n" + "".join(f"{k}={v}\n" for k, v in (("host", u.hostname), ("port", u.port), ("user", unquote(u.username or "")),
                                                                    ("password", unquote(u.password or ""))) if v))
        cnf = f.name
    try:
        r = subprocess.run(["mysql", f"--defaults-extra-file={cnf}", "--batch", "--skip-column-names", "--raw",
                            unquote(u.path.lstrip("/")), "-e",
                            "SET SESSION TRANSACTION READ ONLY; START TRANSACTION READ ONLY; " + sql + "; ROLLBACK;"],
                           capture_output=True, text=True, timeout=120)
    finally:
        os.unlink(cnf)
    if r.returncode:
        if optional:
            return []
        sys.exit("mysql failed: " + scrub(r.stderr.strip(), url))
    return [l.split("\t") for l in r.stdout.splitlines() if l]


def introspect_mysql(url, estimates):
    snap = {"dialect": "mysql", "tables": [], "enums": []}
    by = {}
    for name, kind, comment, rows in my_run(url, MY_QUERIES["tables"]):
        t = _table(name, kind, comment)
        t["rows_estimate"] = int(rows) if estimates and kind == "table" else None
        by[name] = t
    for tname, col, typ, nullable, default, comment, key in my_run(url, MY_QUERIES["columns"]):
        t = by.get(tname)
        if not t:
            continue
        f = R._field(col, typ, nullable=nullable == "1", pk=key == "PRI", unique=key == "UNI")
        f.update({"default": default, "comment": comment})
        t["fields"].append(f)
        if typ.lower().startswith(("enum(", "set(")):
            snap["enums"].append({"name": f"{tname}.{col}", "values": re.findall(r"'([^']*)'", typ)})
    for tname, col, ref in my_run(url, MY_QUERIES["fks"]):
        for f in by.get(tname, {"fields": []})["fields"]:
            if f["name"] == col:
                f["ref"] = ref
    for tname, clause in my_run(url, MY_QUERIES["checks"], optional=True):  # MySQL < 8.0.16 has no CHECK_CONSTRAINTS
        if tname in by:
            by[tname]["checks"].append(R.clean(clause))
    snap["tables"] = list(by.values())
    return snap


# ---------------------------------------------------------------- SQLite

def introspect_sqlite(path, estimates=False):
    if not os.path.isfile(path):
        sys.exit(f"no SQLite file at {path}")
    con = sqlite3.connect(f"file:{os.path.abspath(path)}?mode=ro", uri=True)
    try:
        con.execute("PRAGMA query_only = ON")
        snap = {"dialect": "sqlite", "tables": [], "enums": []}
        objs = con.execute("select name, type, sql from sqlite_master where type in ('table','view') "
                           "and name not like 'sqlite_%' order by name").fetchall()
        for name, typ, ddl in objs:
            t = _table(name, "view" if typ == "view" else "table")
            q = name.replace('"', '""')
            for _cid, col, ctype, notnull, default, pk in con.execute(f'PRAGMA table_info("{q}")'):
                f = R._field(col, ctype or "", nullable=not notnull and not pk, pk=bool(pk))
                f.update({"default": "default" if default is not None else "", "comment": ""})
                t["fields"].append(f)
            cols = {f["name"]: f for f in t["fields"]}
            for row in con.execute(f'PRAGMA foreign_key_list("{q}")'):
                if row[3] in cols:
                    cols[row[3]]["ref"] = row[2]
            for _seq, iname, unique, *_ in con.execute(f'PRAGMA index_list("{q}")'):
                icols = [r[2] for r in con.execute(f'PRAGMA index_info("{iname.replace(chr(34), chr(34) * 2)}")')]
                if unique and len(icols) == 1 and icols[0] in cols:
                    cols[icols[0]]["unique"] = True
                elif not iname.startswith("sqlite_autoindex"):
                    t["indexes"].append(iname)
            if ddl and typ == "table":
                parsed, _ = R.sql_schema("", ddl)
                for e in parsed.values():
                    t["checks"] += e["checks"]
            snap["tables"].append(t)
        return snap
    finally:
        con.close()


# ---------------------------------------------------------------- dumps

def from_dump(path):
    text = R.read(path) if os.path.getsize(path) <= R.MAX_BYTES else open(path, encoding="utf-8", errors="ignore").read()
    tables, enums = R.sql_schema(os.path.basename(path), text)
    comments = {}
    for kind, target, val in re.findall(r"COMMENT\s+ON\s+(TABLE|COLUMN)\s+([\w.\"]+)\s+IS\s+'((?:[^']|'')*)'", text, re.I):
        comments[(kind.upper(), R._ident(target) if kind.upper() == "TABLE" else ".".join(R._ident(x) for x in target.split(".")[-2:]))] = val.replace("''", "'")
    snap = {"dialect": "sql dump", "tables": [], "enums": [{"name": e["name"], "values": e["values"]} for e in enums]}
    for name, e in tables.items():
        t = _table(name, "table", R.clean(comments.get(("TABLE", name), "")))
        for f in e["fields"]:
            f = dict(f)
            f.update({"default": "", "comment": R.clean(comments.get(("COLUMN", f"{name.split('.')[-1]}.{f['name']}"), ""))})
            t["fields"].append(f)
        t["checks"] = e["checks"]
        snap["tables"].append(t)
    for m in re.finditer(r"CREATE\s+(?:OR\s+REPLACE\s+)?(?:MATERIALIZED\s+)?VIEW\s+([\w.\"`]+)", text, re.I):
        snap["tables"].append(_table(R._ident(m.group(1)), "view"))
    return snap


# ---------------------------------------------------------------- commands

def write_snapshot(hub, name, snap, origin):
    snap = _finish(dict(snap, name=name, origin=origin))
    path = snapshot_path(hub, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    text = json.dumps(snap, indent=2, sort_keys=True) + "\n"
    if R.SECRETISH.search(text):
        sys.exit("refusing to write: the snapshot contains text that looks like a credential (a comment or default?). Nothing written.")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    n_cols = sum(len(t["fields"]) for t in snap["tables"])
    print(f"wrote {path}: {len(snap['tables'])} tables/views, {n_cols} columns, {len(snap['enums'])} enums, "
          f"{sum(len(t['checks']) for t in snap['tables'])} CHECK constraints")


def load_snapshots(hub):
    d = os.path.join(hub, "sources", "db")
    out = []
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.endswith(".json"):
                try:
                    out.append(json.loads(R.read(os.path.join(d, f))))
                except ValueError:
                    pass
    return out


def show(snap):
    out = [f"# Database `{snap['name']}` ({snap['dialect']}, from {snap['origin']})", ""]
    for t in snap["tables"]:
        out.append(f"## {t['name']}" + (f" ({t['kind']})" if t["kind"] != "table" else "") + (f": {t['comment']}" if t["comment"] else ""))
        for f in t["fields"]:
            bits = [f["type"]] + (["PK"] if f["pk"] else []) + ([f"-> {f['ref']}"] if f["ref"] else []) + \
                   (["unique"] if f.get("unique") else []) + (["not null"] if f["nullable"] is False and not f["pk"] else [])
            out.append(f"- `{f['name']}` " + ", ".join(bits) + (f": {f['comment']}" if f.get("comment") else ""))
        out += [f"- CHECK {c}" for c in t["checks"]] + [""]
    for e in snap["enums"]:
        out.append(f"- enum `{e['name']}`: " + ", ".join(e["values"]))
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    i = sp.add_parser("introspect")
    i.add_argument("--env", required=True, help="the NAME of the environment variable that holds the connection URL")
    i.add_argument("--schema", action="append", default=None, help="PostgreSQL schema (repeatable; default public)")
    i.add_argument("--row-estimates", action="store_true")
    d = sp.add_parser("from-dump")
    d.add_argument("file")
    s = sp.add_parser("from-sqlite")
    s.add_argument("file")
    sh = sp.add_parser("show")
    for p in (i, d, s, sh):
        p.add_argument("--name", required=True)
        p.add_argument("--hub", default="aidlc/knowledge")
    a = ap.parse_args()
    if a.cmd == "show":
        path = snapshot_path(a.hub, a.name)
        if not os.path.isfile(path):
            sys.exit(f"no snapshot {path}")
        print(show(json.loads(R.read(path))), end="")
        return
    if a.cmd == "from-dump":
        write_snapshot(a.hub, a.name, from_dump(a.file), "dump " + os.path.basename(a.file))
        return
    if a.cmd == "from-sqlite":
        write_snapshot(a.hub, a.name, introspect_sqlite(a.file), "sqlite file " + os.path.basename(a.file))
        return
    if not IDENT.match(a.env):
        sys.exit("--env takes the NAME of an environment variable, not a URL")
    url = os.environ.get(a.env, "")
    if not url:
        sys.exit(f"${a.env} is empty: export the connection URL in that variable first (it is never printed or stored)")
    scheme = urlparse(url).scheme.split("+")[0]
    schemas = a.schema or ["public"]
    for s_ in schemas:
        if not IDENT.match(s_):
            sys.exit(f"--schema `{s_}` must be a plain identifier")
    if scheme in ("postgres", "postgresql"):
        snap = introspect_pg(url, schemas, a.row_estimates)
    elif scheme in ("mysql", "mariadb"):
        snap = introspect_mysql(url, a.row_estimates)
    elif scheme == "sqlite":
        snap = introspect_sqlite(urlparse(url).path if url.startswith("sqlite:///") else url.split(":", 1)[1], a.row_estimates)
    else:
        sys.exit(f"unsupported database type `{scheme}`: use postgres://, mysql:// or sqlite:///, or a schema dump with from-dump")
    write_snapshot(a.hub, a.name, snap, f"live database via ${a.env}")


if __name__ == "__main__":
    main()
