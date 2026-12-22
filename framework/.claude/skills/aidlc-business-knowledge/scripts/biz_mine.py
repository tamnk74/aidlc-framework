#!/usr/bin/env python3
"""Mine a repository (and its database snapshots) for the evidence behind its business knowledge.

Usage:
  biz_mine.py [--repo .] [--hub aidlc/knowledge] [--limit 40] [--category rules,...] [--json out.json]

Code does not say what the business is, but it holds the evidence: the states a thing moves through,
the limits it enforces, the refusals it gives, the people allowed to do something, what runs on a
schedule, and test titles that describe behaviour in a sentence. This script finds those lines and
prints them as candidates, each with its `path:line`, for a person or the AI to turn into plain-language
pages (the aidlc-business-knowledge skill). It decides nothing: a candidate is a place to look.

Categories:
  vocabulary   domain terms: entities, tables, value sets, route nouns, README headings
  lifecycles   value sets whose name says status/state/stage/phase, and CHECK ... IN (...) lists
  constraints  CHECK constraints, required and unique business fields, database comments
  validations  input rules: zod/joi/yup, class-validator, Bean Validation, pydantic, Rails, Laravel
  refusals     errors raised with a sentence: the rules the system enforces, in its own words
  constants    business-named limits: MAX_/MIN_/LIMIT/FEE/RATE/TAX/DISCOUNT/THRESHOLD/QUOTA/TTL/...
  permissions  roles and authorization checks
  schedules    cron expressions and scheduled jobs
  behaviours   test titles and Gherkin scenarios: specified behaviour in a sentence
  docs         README sections and docs pages: where the "why" may be written

Safety: it reads the same files as repo_scan.py (never `.env`), and drops any line that looks like a
credential. Nothing is written unless --json is given.
"""
import argparse, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "aidlc-repo-knowledge", "scripts"))
import repo_scan as R
import db_schema as D

CATEGORIES = ["vocabulary", "lifecycles", "constraints", "validations", "refusals", "constants",
              "permissions", "schedules", "behaviours", "docs"]
CODE_EXT = {e for e, l in R.LANG.items() if l not in ("SQL", "Terraform", "Protobuf", "Shell", "GraphQL", "Prisma")}

VALIDATION = [
    re.compile(r"\bz\.\w+\([^)]*\)(?:\.\w+\([^)]*\))*\.(min|max|length|positive|nonnegative|negative|int|email|url|uuid|regex|gte|lte|gt|lt|refine|datetime)\("),
    re.compile(r"\b(?:Joi|yup)\.\w+\(\)[\w.()'\",\s]*\.(min|max|length|positive|email|pattern|valid|required)\("),
    re.compile(r"@(Min|Max|Length|MinLength|MaxLength|IsEmail|IsPositive|Matches|IsIn|ArrayMaxSize|ArrayMinSize|IsDateString)\("),
    re.compile(r"@(NotNull|NotBlank|NotEmpty|Size|Min|Max|Pattern|Email|Positive|PositiveOrZero|Future|Past|DecimalMin|DecimalMax)\b"),
    re.compile(r"\bField\([^)]*\b(gt|ge|lt|le|max_length|min_length|regex|pattern|max_items|min_items)\s*="),
    re.compile(r"@(?:field_|model_)?validator\("),
    re.compile(r"^\s*validates?\s+:\w+"),
    re.compile(r"=>\s*['\"][\w|:,.]*\b(required|max:\d|min:\d|email|unique:)"),
    re.compile(r"\bvalidators\s*=\s*\["),
]
REFUSAL = re.compile(r"(?:throw\s+new\s+\w*(?:Error|Exception)|raise\s+\w+(?:Error|Exception)?|abort\(\s*\d{3}|errors\.New|fmt\.Errorf|"
                     r"HttpException|BadRequest\w*|Forbidden\w*|Conflict\w*|UnprocessableEntity\w*|ValidationError|"
                     r"res\.status\(\s*4\d\d\s*\)|status\(\s*4\d\d\s*\)\.json|reply\.code\(\s*4\d\d)"
                     r"[^\n]*?(['\"`])((?:(?!\1)[^\n]){12,}?)\1")  # the message ends at the quote that opened it
CONSTANT = re.compile(r"\b((?:[A-Z][A-Z0-9]*_)*(?:MAX|MIN|LIMIT|FEE|FEES|RATE|TAX|VAT|DISCOUNT|THRESHOLD|QUOTA|TTL|EXPIRY|EXPIRES|"
                      r"DAYS|HOURS|MINUTES|RETRIES|RETRY|ATTEMPTS|PRICE|AMOUNT|CURRENCY|CAP|GRACE|PENALTY|COMMISSION|"
                      r"BONUS|POINTS|TIER|DEADLINE|WINDOW|PERIOD|AGE)(?:_[A-Z0-9]+)*)\b\s*(?::\s*\w+\s*)?=\s*([^;\n]{1,60})")
PERMISSION = re.compile(r"@Roles\(|hasRole\(|hasAnyRole\(|hasAuthority\(|@PreAuthorize\(|@Secured\(|@RolesAllowed\(|"
                        r"\bauthorize[!]?\(|\bcan\?\(|\bcannot\?\(|\bpolicy\(|isAdmin\b|is_staff\b|is_superuser\b|"
                        r"\brole\s*(?:===?|!==?|==)\s*['\"]\w+|\bpermission(?:s)?\s*[:=(]\s*\[?\s*['\"][\w:.-]+|"
                        r"@permission_required\(|@login_required|requireRole\(|checkPermission\(|\.can\(\s*['\"]")
CRON = re.compile(r"['\"]((?:[\d*/,\-]+|\?)(?:\s+(?:[\d*/,\-?LW#]+|[A-Z]{3}(?:-[A-Z]{3})?)){4,5})['\"]")
SCHEDULE = re.compile(r"@Scheduled\(|@Cron\(|cron\.schedule\(|schedule\.every\(|@periodic_task|crontab\(|beat_schedule|"
                      r"new\s+CronJob\(|\.cron\(|kind:\s*CronJob|schedule:\s*['\"]")
TEST_TITLE = [re.compile(r"\b(?:it|test|describe|context|scenario|specify)(?:\.each\([^)]*\))?\(\s*['\"`]([^'\"`]{8,160})['\"`]"),
              re.compile(r"^\s*(?:async\s+)?def\s+(test_\w{6,})"), re.compile(r"\bfunc\s+(Test\w{6,})\s*\("),
              re.compile(r"@DisplayName\(\s*\"([^\"]{8,160})\""), re.compile(r"^\s*(?:it|describe|context|scenario)\s+['\"]([^'\"]{8,160})['\"]")]
GHERKIN = re.compile(r"^\s*(Feature|Scenario(?: Outline)?|Rule):\s*(.+)$")
STATEISH = re.compile(r"(status|state|stage|phase|lifecycle|step|outcome)s?$", re.I)


def humanize(name):
    name = re.sub(r"^(test_?|Test)", "", name)
    name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name).replace("_", " ")
    return " ".join(name.split()).lower()


def line_in(text, needle):
    i = text.find(needle)
    return R.line_of(text, i) if i >= 0 else 0


def mine(repo, hub, exclude=R.DEFAULT_EXCLUDE, limit=40, only=None):
    F = R.scan(repo, exclude)
    dbs = D.load_snapshots(hub)
    C = {c: [] for c in CATEGORIES}
    texts = {}

    def add(cat, text, file="", line=0, **extra):
        text = R.clean(text)
        if text and text != "(redacted)":
            C[cat].append(dict({"text": text, "file": file, "line": line}, **extra))

    def body(p):
        if p not in texts:
            texts[p] = R.read(os.path.join(repo, p))
        return texts[p]

    # vocabulary, lifecycles and constraints come from the facts
    for e in F["entities"]:
        add("vocabulary", e["name"], e["file"], line_in(body(e["file"]), e["name"]), kind="entity " + e["source"])
        for c in e["checks"]:
            add("constraints", f"{e['name']}: CHECK {c}", e["file"], line_in(body(e["file"]), c.split()[0]))
        for f in e["fields"]:
            if f.get("unique") and not f.get("pk"):
                add("constraints", f"{e['name']}.{f['name']} is unique", e["file"], line_in(body(e["file"]), f["name"]))
    for en in F["enums"]:
        add("vocabulary", en["name"], en["file"], line_in(body(en["file"]), en["name"]), kind="value set")
        if STATEISH.search(en["name"]) or STATEISH.search(en["name"].split(".")[-1]):
            add("lifecycles", f"{en['name']}: " + " → ".join(en["values"]), en["file"], line_in(body(en["file"]), en["name"]))
    for e in F["entities"]:
        for c in e["checks"]:
            m = re.match(r"\s*(\w+)\s+IN\s*\(([^)]*)\)", c, re.I)
            if m and STATEISH.search(m.group(1)):
                add("lifecycles", f"{e['name']}.{m.group(1)}: " + " → ".join(re.findall(r"'([^']*)'", m.group(2))), e["file"],
                    line_in(body(e["file"]), m.group(1)))
    for db in dbs:
        where = f"sources/db/{db['name']}.json"
        for t in db["tables"]:
            add("vocabulary", t["name"], where, 0, kind=f"table in database {db['name']}")
            if t.get("comment"):
                add("constraints", f"table {t['name']}: {t['comment']}", where, 0, kind="database comment")
            for f in t["fields"]:
                if f.get("comment"):
                    add("constraints", f"{t['name']}.{f['name']}: {f['comment']}", where, 0, kind="database comment")
                if f.get("unique") and not f.get("pk"):
                    add("constraints", f"{t['name']}.{f['name']} is unique", where, 0)
            for c in t["checks"]:
                add("constraints", f"{t['name']}: CHECK {c}", where, 0)
        for en in db["enums"]:
            add("lifecycles" if STATEISH.search(en["name"].split(".")[-1]) else "vocabulary",
                f"{en['name']}: " + " → ".join(en["values"]), where, 0, kind="database enum")
    nouns = {}
    for r in F["routes"]:
        segs = [s for s in r["path"].split("/") if s and not s.startswith((":", "{", "<", "*")) and s not in ("api", "v1", "v2", "v3")]
        if segs:
            nouns.setdefault(segs[0], r)
    for n, r in sorted(nouns.items()):
        add("vocabulary", n, r["file"], line_in(body(r["file"]), n), kind="route noun")
    for d in F["docs"]:
        add("docs", d["title"] + (": " + "; ".join(d["sections"][:8]) if d["sections"] else ""), d["path"], 1)

    # the code, line by line
    for p in R.list_files(repo, exclude):
        ext = os.path.splitext(p)[1]
        if R.is_env_file(p):
            continue
        is_test = bool(R.TEST_FILE.search(p))
        if ext == ".feature":
            for i, line in enumerate(body(p).splitlines(), 1):
                m = GHERKIN.match(line)
                if m:
                    add("behaviours", f"{m.group(1)}: {m.group(2).strip()}", p, i, kind="gherkin")
            continue
        if ext not in CODE_EXT and not re.search(r"\.(ya?ml)$", p):
            continue
        text = body(p)
        if re.search(r"\.(ya?ml)$", p):
            for i, line in enumerate(text.splitlines(), 1):
                if SCHEDULE.search(line) or (CRON.search(line) and "schedule" in line.lower()):
                    add("schedules", line.strip(), p, i)
            continue
        for i, line in enumerate(text.splitlines(), 1):
            s = line.strip()
            if not s or len(s) > 400:
                continue
            if is_test:
                for rx in TEST_TITLE:
                    m = rx.search(line)
                    if m:
                        t = m.group(1)
                        add("behaviours", humanize(t) if re.fullmatch(r"\w+", t) else t, p, i, kind="test")
                        break
                continue
            if s.startswith(("import ", "from ", "#include", "using ", "package ", "require(")):
                continue
            if any(rx.search(line) for rx in VALIDATION):
                add("validations", s, p, i)
            m = REFUSAL.search(line)
            if m and len(m.group(2).split()) >= 3 and re.search(r"[a-z]{3}", m.group(2)):
                add("refusals", m.group(2), p, i)
            m = CONSTANT.search(line)
            if m and re.search(r"\d|['\"]", m.group(2)) and not re.search(r"process\.env|os\.environ|getenv", line):
                add("constants", f"{m.group(1)} = {m.group(2).strip().rstrip(',')}", p, i)
            if PERMISSION.search(line):
                add("permissions", s, p, i)
            if SCHEDULE.search(line) or (CRON.search(line) and re.search(r"cron|schedule|every", line, re.I)):
                add("schedules", s, p, i)
    out = {}
    for c in CATEGORIES:
        if only and c not in only:
            continue
        seen, items = set(), []
        for it in sorted(C[c], key=lambda x: (x["file"], x["line"], x["text"])):
            k = (it["text"].lower(), it["file"]) if c in ("vocabulary", "lifecycles") else (it["text"], it["file"], it["line"])
            if k not in seen:
                seen.add(k)
                items.append(it)
        out[c] = {"total": len(items), "items": items[:limit] if limit else items}
    return out


def report(M, repo):
    out = [f"# Business evidence in `{os.path.basename(os.path.abspath(repo))}`", "",
           "Candidates, not conclusions: each line is a place where the code shows something the business decided.",
           "Turn them into plain-language pages with the aidlc-business-knowledge skill; ask the owner for every \"why\".", "",
           "| Category | Found |", "|---|---|"] + [f"| {c} | {v['total']} |" for c, v in M.items()] + [""]
    for c, v in M.items():
        if not v["items"]:
            continue
        out += [f"## {c} ({v['total']}" + (f", first {len(v['items'])}" if len(v["items"]) < v["total"] else "") + ")", ""]
        for it in v["items"]:
            where = f"{it['file']}:{it['line']}" if it["line"] else it["file"]
            kind = f" ({it['kind']})" if it.get("kind") else ""
            out.append(f"- {it['text']}{kind} `{where}`")
        out.append("")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=".")
    ap.add_argument("--hub", default=None, help="where database snapshots live (default <repo>/aidlc/knowledge)")
    ap.add_argument("--limit", type=int, default=40, help="items shown per category (0 = all)")
    ap.add_argument("--category", default="", help="comma-separated categories (default all)")
    ap.add_argument("--exclude", action="append", default=None)
    ap.add_argument("--json")
    a = ap.parse_args()
    only = [c for c in a.category.split(",") if c] or None
    for c in only or []:
        if c not in CATEGORIES:
            sys.exit(f"unknown category {c}; one of {', '.join(CATEGORIES)}")
    M = mine(a.repo, a.hub or os.path.join(a.repo, "aidlc", "knowledge"), tuple(a.exclude) if a.exclude else R.DEFAULT_EXCLUDE, a.limit, only)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(M, f, indent=2, sort_keys=True)
        print(f"wrote {a.json}")
    print(report(M, a.repo))


if __name__ == "__main__":
    main()
