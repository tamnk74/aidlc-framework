#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-business-knowledge/scripts/biz_mine.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-repo-knowledge/scripts/db_schema.mjs";
import * as R from "../../aidlc-repo-knowledge/scripts/repo_scan.mjs";
const { argparse, json, os, re, sys } = $.std;
const __file__ = $.file(import.meta.url);
const __doc__ = `Mine a repository (and its database snapshots) for the evidence behind its business knowledge.

Usage:
  biz_mine.mjs [--repo .] [--hub aidlc/knowledge] [--limit 40] [--category rules,...] [--json out.json]

Code does not say what the business is, but it holds the evidence: the states a thing moves through,
the limits it enforces, the refusals it gives, the people allowed to do something, what runs on a
schedule, and test titles that describe behaviour in a sentence. This script finds those lines and
prints them as candidates, each with its \`path:line\`, for a person or the AI to turn into plain-language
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

Safety: it reads the same files as repo_scan.mjs (never \`.env\`), and drops any line that looks like a
credential. Nothing is written unless --json is given.
`;

export const HERE = os.path.dirname(os.path.abspath(__file__));
export const CATEGORIES = [
  "vocabulary", "lifecycles", "constraints", "validations", "refusals", "constants",
  "permissions", "schedules", "behaviours", "docs",
];
export const CODE_EXT = $.set($.arr($.items(R.LANG)).filter(([e, l]) => !$.in_(l, $.tuple(["SQL", "Terraform", "Protobuf", "Shell", "GraphQL", "Prisma"]))).map(([e, l]) => e));
export const VALIDATION = [
  re.compile(String.raw`\bz\.\w+\([^)]*\)(?:\.\w+\([^)]*\))*\.(min|max|length|positive|nonnegative|negative|int|email|url|uuid|regex|gte|lte|gt|lt|refine|datetime)\(`),
  re.compile(String.raw`\b(?:Joi|yup)\.\w+\(\)[\w.()'\",\s]*\.(min|max|length|positive|email|pattern|valid|required)\(`),
  re.compile(String.raw`@(Min|Max|Length|MinLength|MaxLength|IsEmail|IsPositive|Matches|IsIn|ArrayMaxSize|ArrayMinSize|IsDateString)\(`),
  re.compile(String.raw`@(NotNull|NotBlank|NotEmpty|Size|Min|Max|Pattern|Email|Positive|PositiveOrZero|Future|Past|DecimalMin|DecimalMax)\b`),
  re.compile(String.raw`\bField\([^)]*\b(gt|ge|lt|le|max_length|min_length|regex|pattern|max_items|min_items)\s*=`),
  re.compile(String.raw`@(?:field_|model_)?validator\(`),
  re.compile(String.raw`^\s*validates?\s+:\w+`),
  re.compile(String.raw`=>\s*['\"][\w|:,.]*\b(required|max:\d|min:\d|email|unique:)`),
  re.compile(String.raw`\bvalidators\s*=\s*\[`),
];
export const REFUSAL = re.compile("(?:throw\\s+new\\s+\\w*(?:Error|Exception)|raise\\s+\\w+(?:Error|Exception)?|abort\\(\\s*\\d{3}|errors\\.New|fmt\\.Errorf|HttpException|BadRequest\\w*|Forbidden\\w*|Conflict\\w*|UnprocessableEntity\\w*|ValidationError|res\\.status\\(\\s*4\\d\\d\\s*\\)|status\\(\\s*4\\d\\d\\s*\\)\\.json|reply\\.code\\(\\s*4\\d\\d)[^\\n]*?(['\\\"`])((?:(?!\\1)[^\\n]){12,}?)\\1");  // the message ends at the quote that opened it
export const CONSTANT = re.compile(String.raw`\b((?:[A-Z][A-Z0-9]*_)*(?:MAX|MIN|LIMIT|FEE|FEES|RATE|TAX|VAT|DISCOUNT|THRESHOLD|QUOTA|TTL|EXPIRY|EXPIRES|DAYS|HOURS|MINUTES|RETRIES|RETRY|ATTEMPTS|PRICE|AMOUNT|CURRENCY|CAP|GRACE|PENALTY|COMMISSION|BONUS|POINTS|TIER|DEADLINE|WINDOW|PERIOD|AGE)(?:_[A-Z0-9]+)*)\b\s*(?::\s*\w+\s*)?=\s*([^;\n]{1,60})`);
export const PERMISSION = re.compile(String.raw`@Roles\(|hasRole\(|hasAnyRole\(|hasAuthority\(|@PreAuthorize\(|@Secured\(|@RolesAllowed\(|\bauthorize[!]?\(|\bcan\?\(|\bcannot\?\(|\bpolicy\(|isAdmin\b|is_staff\b|is_superuser\b|\brole\s*(?:===?|!==?|==)\s*['\"]\w+|\bpermission(?:s)?\s*[:=(]\s*\[?\s*['\"][\w:.-]+|@permission_required\(|@login_required|requireRole\(|checkPermission\(|\.can\(\s*['\"]`);
export const CRON = re.compile(String.raw`['\"]((?:[\d*/,\-]+|\?)(?:\s+(?:[\d*/,\-?LW#]+|[A-Z]{3}(?:-[A-Z]{3})?)){4,5})['\"]`);
export const SCHEDULE = re.compile(String.raw`@Scheduled\(|@Cron\(|cron\.schedule\(|schedule\.every\(|@periodic_task|crontab\(|beat_schedule|new\s+CronJob\(|\.cron\(|kind:\s*CronJob|schedule:\s*['\"]`);
export const TEST_TITLE = [
  re.compile("\\b(?:it|test|describe|context|scenario|specify)(?:\\.each\\([^)]*\\))?\\(\\s*['\\\"`]([^'\\\"`]{8,160})['\\\"`]"),
  re.compile(String.raw`^\s*(?:async\s+)?def\s+(test_\w{6,})`), re.compile(String.raw`\bfunc\s+(Test\w{6,})\s*\(`),
  re.compile(String.raw`@DisplayName\(\s*\"([^\"]{8,160})\"`), re.compile(String.raw`^\s*(?:it|describe|context|scenario)\s+['\"]([^'\"]{8,160})['\"]`),
];
export const GHERKIN = re.compile(String.raw`^\s*(Feature|Scenario(?: Outline)?|Rule):\s*(.+)$`);
export const STATEISH = re.compile("(status|state|stage|phase|lifecycle|step|outcome)s?$", re.I);
export function humanize(name) {
  name = re.sub("^(test_?|Test)", "", name);
  name = $.replace(re.sub("(?<=[a-z0-9])(?=[A-Z])", " ", name), "_", " ");
  return $.lower($.join(" ", $.split(name)));
}

export function line_in(text, needle) {
  const i = $.find(text, needle);
  return ($.ge(i, 0) ? R.line_of(text, i) : 0);
}

export function mine(repo, hub, exclude = R.DEFAULT_EXCLUDE, limit = 40, only = null) {
  let i, c, m, where, t, segs, p, ext, is_test, line, text, s, rx, seen, items, k;
  const F = R.scan(repo, exclude);
  const dbs = D.load_snapshots(hub);
  const C = $.dict(CATEGORIES.map((c) => [c, []]));
  const texts = $.dict();
  function add(cat, text, file = "", line = 0, ...$$1) {
    const $$2 = $.kwargs($$1);
    const extra = $.dict(Object.entries($$2));
    text = R.clean(text);
    if ($.T(text) && text !== "(redacted)") {
      $.append($.at(C, cat), $.dict($.dict({ text: text, file: file, line: line }), { ...$.kwobj(extra) }));
    }
  }
  function body(p) {
    if (!$.in_(p, texts)) {
      $.put(texts, p, R.read(os.path.join(repo, p)));
    }
    return $.at(texts, p);
  }
  // vocabulary, lifecycles and constraints come from the facts
  for (const e of $.iter($.at(F, "entities"))) {
    add("vocabulary", $.at(e, "name"), $.at(e, "file"), line_in(body($.at(e, "file")), $.at(e, "name")), { kind: $.plus("entity ", $.at(e, "source")) });
    for (c of $.iter($.at(e, "checks"))) {
      add("constraints", `${$.str($.at(e, "name"))}: CHECK ${$.str(c)}`, $.at(e, "file"), line_in(body($.at(e, "file")), $.at($.split(c), 0)));
    }
    for (const f of $.iter($.at(e, "fields"))) {
      if ($.T($.get(f, "unique")) && !$.T($.get(f, "pk"))) {
        add("constraints", `${$.str($.at(e, "name"))}.${$.str($.at(f, "name"))} is unique`, $.at(e, "file"), line_in(body($.at(e, "file")), $.at(f, "name")));
      }
    }
  }
  for (const en of $.iter($.at(F, "enums"))) {
    add("vocabulary", $.at(en, "name"), $.at(en, "file"), line_in(body($.at(en, "file")), $.at(en, "name")), { kind: "value set" });
    if ($.T($.search(STATEISH, $.at(en, "name"))) || $.T($.search(STATEISH, $.at($.split($.at(en, "name"), "."), -1)))) {
      add("lifecycles", (`${$.str($.at(en, "name"))}: ` + $.join(" → ", $.at(en, "values"))), $.at(en, "file"), line_in(body($.at(en, "file")), $.at(en, "name")));
    }
  }
  for (const e of $.iter($.at(F, "entities"))) {
    for (c of $.iter($.at(e, "checks"))) {
      m = re.match(String.raw`\s*(\w+)\s+IN\s*\(([^)]*)\)`, c, re.I);
      if ($.T(m) && $.T($.search(STATEISH, m.group(1)))) {
        add("lifecycles", (`${$.str($.at(e, "name"))}.${$.str(m.group(1))}: ` + $.join(" → ", re.findall("'([^']*)'", m.group(2)))), $.at(e, "file"), line_in(body($.at(e, "file")), m.group(1)));
      }
    }
  }
  for (const db of $.iter(dbs)) {
    where = `sources/db/${$.str($.at(db, "name"))}.json`;
    for (t of $.iter($.at(db, "tables"))) {
      add("vocabulary", $.at(t, "name"), where, 0, { kind: `table in database ${$.str($.at(db, "name"))}` });
      if ($.T($.get(t, "comment"))) {
        add("constraints", `table ${$.str($.at(t, "name"))}: ${$.str($.at(t, "comment"))}`, where, 0, { kind: "database comment" });
      }
      for (const f of $.iter($.at(t, "fields"))) {
        if ($.T($.get(f, "comment"))) {
          add("constraints", `${$.str($.at(t, "name"))}.${$.str($.at(f, "name"))}: ${$.str($.at(f, "comment"))}`, where, 0, { kind: "database comment" });
        }
        if ($.T($.get(f, "unique")) && !$.T($.get(f, "pk"))) {
          add("constraints", `${$.str($.at(t, "name"))}.${$.str($.at(f, "name"))} is unique`, where, 0);
        }
      }
      for (c of $.iter($.at(t, "checks"))) {
        add("constraints", `${$.str($.at(t, "name"))}: CHECK ${$.str(c)}`, where, 0);
      }
    }
    for (const en of $.iter($.at(db, "enums"))) {
      add(($.T($.search(STATEISH, $.at($.split($.at(en, "name"), "."), -1))) ? "lifecycles" : "vocabulary"), (`${$.str($.at(en, "name"))}: ` + $.join(" → ", $.at(en, "values"))), where, 0, { kind: "database enum" });
    }
  }
  const nouns = $.dict();
  for (const r of $.iter($.at(F, "routes"))) {
    segs = $.split($.at(r, "path"), "/").filter((s) => $.T(s) && !$.startswith(s, $.tuple([":", "{", "<", "*"])) && !$.in_(s, $.tuple(["api", "v1", "v2", "v3"])));
    if (segs.length > 0) {
      $.setdefault(nouns, $.at(segs, 0), r);
    }
  }
  for (const [n, r] of $.iter($.sorted($.items(nouns)))) {
    add("vocabulary", n, $.at(r, "file"), line_in(body($.at(r, "file")), n), { kind: "route noun" });
  }
  for (const d of $.iter($.at(F, "docs"))) {
    add("docs", $.plus($.at(d, "title"), ($.T($.at(d, "sections")) ? (": " + $.join("; ", $.slice($.at(d, "sections"), null, 8))) : "")), $.at(d, "path"), 1);
  }
  // the code, line by line
  for (p of $.iter(R.list_files(repo, exclude))) {
    ext = $.at(os.path.splitext(p), 1);
    if ($.T(R.is_env_file(p))) {
      continue;
    }
    is_test = $.bool($.search(R.TEST_FILE, p));
    if (ext === ".feature") {
      for ([i, line] of $.iter($.enumerate($.splitlines(body(p)), 1))) {
        m = $.match(GHERKIN, line);
        if ($.T(m)) {
          add("behaviours", `${$.str(m.group(1))}: ${$.strip(m.group(2))}`, p, i, { kind: "gherkin" });
        }
      }
      continue;
    }
    if (!$.in_(ext, CODE_EXT) && !$.T(re.search(String.raw`\.(ya?ml)$`, p))) {
      continue;
    }
    text = body(p);
    if ($.T(re.search(String.raw`\.(ya?ml)$`, p))) {
      for ([i, line] of $.iter($.enumerate($.splitlines(text), 1))) {
        if ($.T($.search(SCHEDULE, line)) || ($.T($.search(CRON, line)) && $.in_("schedule", $.lower(line)))) {
          add("schedules", $.strip(line), p, i);
        }
      }
      continue;
    }
    for ([i, line] of $.iter($.enumerate($.splitlines(text), 1))) {
      s = $.strip(line);
      if (!s || $.len(s) > 400) {
        continue;
      }
      if (is_test) {
        for (rx of $.iter(TEST_TITLE)) {
          m = $.search(rx, line);
          if ($.T(m)) {
            t = m.group(1);
            add("behaviours", ($.T(re.fullmatch(String.raw`\w+`, t)) ? humanize(t) : t), p, i, { kind: "test" });
            break;
          }
        }
        continue;
      }
      if ($.startswith(s, $.tuple(["import ", "from ", "#include", "using ", "package ", "require("]))) {
        continue;
      }
      if (VALIDATION.some((rx) => $.T($.search(rx, line)))) {
        add("validations", s, p, i);
      }
      m = $.search(REFUSAL, line);
      if ($.T(m) && $.len($.split(m.group(2))) >= 3 && $.T(re.search("[a-z]{3}", m.group(2)))) {
        add("refusals", m.group(2), p, i);
      }
      m = $.search(CONSTANT, line);
      if ($.T(m) && $.T(re.search(String.raw`\d|['\"]`, m.group(2))) && !$.T(re.search(String.raw`process\.env|os\.environ|getenv`, line))) {
        add("constants", `${$.str(m.group(1))} = ${$.rstrip($.strip(m.group(2)), ",")}`, p, i);
      }
      if ($.T($.search(PERMISSION, line))) {
        add("permissions", s, p, i);
      }
      if ($.T($.search(SCHEDULE, line)) || ($.T($.search(CRON, line)) && $.T(re.search("cron|schedule|every", line, re.I)))) {
        add("schedules", s, p, i);
      }
    }
  }
  const out = $.dict();
  for (c of $.iter(CATEGORIES)) {
    if ($.T(only) && !$.in_(c, only)) {
      continue;
    }
    [seen, items] = [$.set(), []];
    for (const it of $.iter($.sorted($.at(C, c), { key: (x) => $.tuple([$.at(x, "file"), $.at(x, "line"), $.at(x, "text")]) }))) {
      k = ($.in_(c, $.tuple(["vocabulary", "lifecycles"])) ? $.tuple([$.lower($.at(it, "text")), $.at(it, "file")]) : $.tuple([$.at(it, "text"), $.at(it, "file"), $.at(it, "line")]));
      if (!$.in_(k, seen)) {
        $.add(seen, k);
        $.append(items, it);
      }
    }
    $.put(out, c, $.dict({ total: $.len(items), items: ($.T(limit) ? $.slice(items, null, limit) : items) }));
  }
  return out;
}

export function report(M, repo) {
  let c, v, where, kind;
  let out = $.plus($.plus([
    `# Business evidence in \`${os.path.basename(os.path.abspath(repo))}\``, "",
    "Candidates, not conclusions: each line is a place where the code shows something the business decided.",
    "Turn them into plain-language pages with the aidlc-business-knowledge skill; ask the owner for every \"why\".", "",
    "| Category | Found |", "|---|---|",
  ], $.arr($.items(M)).map(([c, v]) => `| ${$.str(c)} | ${$.str($.at(v, "total"))} |`)), [""]);
  for ([c, v] of $.iter($.items(M))) {
    if (!$.T($.at(v, "items"))) {
      continue;
    }
    out = $.iadd(out, [((`## ${$.str(c)} (${$.str($.at(v, "total"))}` + ($.lt($.len($.at(v, "items")), $.at(v, "total")) ? `, first ${$.str($.len($.at(v, "items")))}` : "")) + ")"), ""]);
    for (const it of $.iter($.at(v, "items"))) {
      where = ($.T($.at(it, "line")) ? `${$.str($.at(it, "file"))}:${$.str($.at(it, "line"))}` : $.at(it, "file"));
      kind = ($.T($.get(it, "kind")) ? ` (${$.str($.at(it, "kind"))})` : "");
      $.append(out, `- ${$.str($.at(it, "text"))}${kind} \`${$.str(where)}\``);
    }
    $.append(out, "");
  }
  return $.join("\n", out);
}

export function main() {
  let c, f;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--repo", { default: "." });
  ap.add_argument("--hub", { default: null, help: "where database snapshots live (default <repo>/aidlc/knowledge)" });
  ap.add_argument("--limit", { type: $.int, default: 40, help: "items shown per category (0 = all)" });
  ap.add_argument("--category", { default: "", help: "comma-separated categories (default all)" });
  ap.add_argument("--exclude", { action: "append", default: null });
  ap.add_argument("--json");
  const a = ap.parse_args();
  const only = $.or($.split(a.category, ",").filter((c) => $.T(c)), () => null);
  for (c of $.iter($.or(only, () => []))) {
    if (!$.in_(c, CATEGORIES)) {
      sys.exit(`unknown category ${$.str(c)}; one of ${$.join(", ", CATEGORIES)}`);
    }
  }
  const M = mine(a.repo, $.or(a.hub, () => os.path.join(a.repo, "aidlc", "knowledge")), ($.T(a.exclude) ? $.tuple(a.exclude) : R.DEFAULT_EXCLUDE), a.limit, only);
  if ($.T(a.json)) {
    const $$3 = $.open(a.json, "w", { encoding: "utf-8" });
    f = $.enter($$3);
    try {
      json.dump(M, f, { indent: 2, sort_keys: true });
    } finally {
      $.exit($$3);
    }
    $.print(`wrote ${$.str(a.json)}`);
  }
  $.print(report(M, a.repo));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
