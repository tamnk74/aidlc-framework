#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-business-knowledge/scripts/biz_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-repo-knowledge/scripts/db_schema.mjs";
import * as R from "../../aidlc-repo-knowledge/scripts/repo_scan.mjs";
const { argparse, glob, json, os, re, sys } = $.std;
const __file__ = $.file(import.meta.url);
const __doc__ = `Check the business pages of a knowledge hub: every claim traceable, nothing claimed as reviewed that was not.

Usage:
  biz_check.mjs [--repo .] [--hub aidlc/knowledge] [--glossary path.md] [--strict]

Business pages are the hub's curated pages whose audience includes \`po\` or \`designer\` (generated pages
are skipped). The checks:

Errors (exit 1):
- A business rule row (\`| BR-nn | rule | why | evidence | confidence |\`) with no evidence, evidence that
  points nowhere (\`path:line\` whose file or line does not exist), a repeated ID, or a confidence that is
  not one of: confirmed, inferred, from docs, owner. \`confirmed\` needs code evidence with a line number.
- A glossary row (\`| Term | Meaning | In the system |\`) whose "In the system" names a path, entity, table
  or value set that does not exist.
- Any \`path:line\` reference on a business page that points nowhere.
- A page that says \`status: draft\` and also carries \`reviewed:\` (only a person's review sets \`reviewed\`).
- Text that looks like a credential.

Warnings (exit 0, or 1 with --strict):
- Rules whose "why" is empty or unknown: questions for the Product Owner, listed.
- \`inferred\` rules: the AI read them from code; the owner confirms or corrects them.
- Code words in plain-language prose (camelCase, snake_case, file names outside the evidence columns).
- Coverage: lifecycles (status/state value sets) and entities that no business page explains.

Facts (entities, tables, value sets) come from \`<hub>/generated/facts.json\` when the \`generic\` profile
built it, else from a fresh repo_scan.mjs run, plus the database snapshots in \`<hub>/sources/db/\`.
`;

export const HERE = os.path.dirname(os.path.abspath(__file__));
export const CONFIDENCE = $.set(["confirmed", "inferred", "from docs", "owner"]);
export const UNKNOWN_WHY = re.compile(String.raw`^\s*(-|\?|unknown|tbd|todo|n/?a|ask[^|]*)?\s*$`, re.I);
export const REF = re.compile("`([\\w./@\\-\\[\\]()]*\\.[A-Za-z]\\w*)(?::(\\d+)(?:-(\\d+))?)?`");  // an extension starts with a letter: not 127.0.0.1
export const CODEWORD = re.compile("(?<![`\\w/.])([a-z]+[A-Z]\\w*|[a-z]+_[a-z_]+|\\w+\\.(?:ts|js|py|java|go|rb|sql|tsx))(?![`\\w])");
export const STATEISH = re.compile("(status|state|stage|phase|lifecycle)s?$", re.I);
export function front_matter(text) {
  let kv;
  const m = re.match(String.raw`---\n(.*?)\n---\n?`, text, re.S);
  if (!$.T(m)) {
    return $.tuple([$.dict(), text]);
  }
  const meta = $.dict();
  for (const line of $.iter($.splitlines(m.group(1)))) {
    kv = re.match(String.raw`(\w[\w-]*):\s*(.*)`, line);
    if ($.T(kv)) {
      $.put(meta, kv.group(1), $.strip(kv.group(2)));
    }
  }
  return $.tuple([meta, $.slice(text, m.end())]);
}

/** Table rows as cell lists, with the header row of their table. */
export function rows(body) {
  let cells;
  let [out, header] = [[], null];
  for (const line of $.iter($.splitlines(body))) {
    if (!$.startswith($.strip(line), "|")) {
      header = null;
      continue;
    }
    cells = $.arr($.slice(re.split(String.raw`(?<!\\)\|`, $.strip(line)), 1, -1)).map((c) => $.strip(c));
    if (cells.every((c) => !($.T(c)) || ($.T(re.fullmatch(":?-+:?", c))))) {
      continue;
    }
    if (header == null) {
      header = cells.map((c) => $.lower(c));
      continue;
    }
    $.append(out, $.tuple([header, cells]));
  }
  return out;
}

export function known_names(repo, hub) {
  let F;
  const path = os.path.join(hub, "generated", "facts.json");
  if (os.path.isfile(path)) {
    F = json.loads(R.read(path));
  } else {
    F = R.scan(repo);
    $.put(F, "databases", D.load_snapshots(hub));
  }
  let names = $.bitor($.set($.arr($.at(F, "entities")).map((e) => $.lower($.at(e, "name")))), $.set($.arr($.at(F, "entities")).filter((e) => $.T($.at(e, "table"))).map((e) => $.lower($.at(e, "table")))));
  names = $.ior(names, $.set($.arr($.at(F, "enums")).map((e) => $.lower($.at(e, "name")))));
  const lifecycles = $.dict($.arr($.at(F, "enums")).filter((e) => $.T($.search(STATEISH, $.at(e, "name")))).map((e) => [$.at(e, "name"), $.at(e, "values")]));
  for (const db of $.iter($.get(F, "databases", []))) {
    names = $.ior(names, $.bitor($.set($.arr($.at(db, "tables")).map((t) => $.lower($.at(t, "name")))), $.set($.arr($.at(db, "enums")).map((e) => $.lower($.at(e, "name"))))));
    $.update(lifecycles, $.dict($.arr($.at(db, "enums")).filter((e) => $.T($.search(STATEISH, $.at($.split($.at(e, "name"), "."), -1)))).map((e) => [$.at(e, "name"), $.at(e, "values")])));
  }
  return $.tuple([F, names, lifecycles]);
}

export function ref_ok(repo, hub, path, line, end = null) {
  let full, n, last;
  for (const base of $.iter($.tuple([repo, hub]))) {
    full = os.path.normpath(os.path.join(base, path));
    if (os.path.isfile(full)) {
      if (!$.T(line)) {
        return $.tuple([true, ""]);
      }
      n = $.plus($.count(R.read(full), "\n"), 1);
      last = $.int($.or(end, () => line));
      return ($.gt(last, n) ? $.tuple([$.le(last, n), `\`${$.str(path)}\` has ${$.str(n)} lines, not ${$.str(last)}`]) : $.tuple([true, ""]));
    }
    if (os.path.isdir(full) && !$.T(line)) {
      return $.tuple([true, ""]);
    }
  }
  return $.tuple([false, `\`${$.str(path)}\` does not exist`]);
}

export function check(repo, hub, glossary = null) {
  let rel, meta, body, aud, rid, col, why, ev, conf, refs, ok, why_bad, where, item, _, unfenced, prose, words, l;
  const [errors, warns, questions, inferred] = [[], [], [], []];
  const [F, names, lifecycles] = $.unpack(known_names(repo, hub), 3);
  const pages = [];
  for (const p of $.iter($.sorted(glob.glob(os.path.join(hub, "**", "*.md"), { recursive: true })))) {
    rel = os.path.relpath(p, hub);
    if ($.startswith(rel, $.plus("generated", os.sep)) || os.path.basename(p) === "INDEX.md") {
      continue;
    }
    [meta, body] = $.unpack(front_matter(R.read(p)), 2);
    aud = $.get(meta, "audience", "");
    if ($.T(re.search(String.raw`\b(po|designer)\b`, aud)) || ($.T(glossary) && os.path.abspath(p) === os.path.abspath(glossary))) {
      $.append(pages, $.tuple([rel, meta, body]));
    }
  }
  if ($.T(glossary) && os.path.isfile(glossary) && !pages.some(([r, , _]) => os.path.abspath(os.path.join(hub, r)) === os.path.abspath(glossary))) {
    [meta, body] = $.unpack(front_matter(R.read(glossary)), 2);
    $.append(pages, $.tuple([os.path.relpath(glossary, repo), $.dict(meta, { _external: "yes" }), body]));
  }
  if (!(pages.length > 0)) {
    return $.tuple([["no business pages: no curated hub page has `po` or `designer` in its audience"], [], [], [], $.dict()]);
  }
  let [br_ids, rule_count, explained] = [$.dict(), 0, $.join(" ", pages.map(([, _, b]) => $.lower(b)))];
  for ([rel, meta, body] of $.iter(pages)) {
    if ($.lower($.get(meta, "status", "")) === "draft" && $.T($.get(meta, "reviewed"))) {
      $.append(errors, `${$.str(rel)}: \`status: draft\` with \`reviewed: ${$.str($.at(meta, "reviewed"))}\`; only a person's review sets \`reviewed\`, and it ends the draft`);
    }
    if ($.T($.search(R.SECRETISH, body))) {
      $.append(errors, `${$.str(rel)}: text that looks like a credential`);
    }
    for (const [header, cells] of $.iter(rows(body))) {
      if ($.T(cells) && $.T(re.fullmatch(String.raw`BR-\d+`, $.at(cells, 0)))) {
        rule_count += 1;
        rid = $.at(cells, 0);
        if ($.in_(rid, br_ids)) {
          $.append(errors, `${$.str(rel)}: ${$.str(rid)} is also defined in ${$.str($.at(br_ids, rid))}`);
        }
        $.put(br_ids, rid, rel);
        col = $.dict($.arr($.enumerate(header)).map(([i, h]) => [h, ($.lt(i, $.len(cells)) ? $.at(cells, i) : "")]));
        why = $.first($.items(col), ([h, v]) => ($.startswith(h, "why")), ([h, v]) => v, "");
        ev = $.first($.items(col), ([h, v]) => ($.startswith(h, $.tuple(["evidence", "source"]))), ([h, v]) => v, "");
        conf = $.strip($.lower($.first($.items(col), ([h, v]) => ($.startswith(h, "confidence")), ([h, v]) => v, "")));
        if (!$.in_(conf, CONFIDENCE)) {
          $.append(errors, `${$.str(rel)}: ${$.str(rid)} confidence \`${(conf || "(empty)")}\` is not one of ${$.join(", ", $.sorted(CONFIDENCE))}`);
        }
        refs = $.findall(REF, ev);
        for (const [path, line, end] of $.iter(refs)) {
          [ok, why_bad] = $.unpack(ref_ok(repo, hub, path, line, end), 2);
          if (!$.T(ok)) {
            $.append(errors, `${$.str(rel)}: ${$.str(rid)} evidence \`${$.str(path)}${($.T(line) ? $.plus(":", line) : "")}\` points nowhere (${$.str(why_bad)})`);
          }
        }
        if (!(refs.length > 0) && conf !== "owner") {
          $.append(errors, `${$.str(rel)}: ${$.str(rid)} has no evidence (\`path:line\`, a doc path, or confidence \`owner\` with the date the owner said it)`);
        }
        if (conf === "confirmed" && !refs.some(([, l, _]) => $.T(l))) {
          $.append(errors, `${$.str(rel)}: ${$.str(rid)} is \`confirmed\` but cites no code line; use \`inferred\` or add \`path:line\``);
        }
        if ($.T($.match(UNKNOWN_WHY, why))) {
          $.append(questions, `${$.str(rid)} (${$.str(rel)}): why? "${$.str($.slice($.get(col, $.first(header, (h) => ($.startswith(h, "rule")), (h) => h, ""), ""), null, 100))}"`);
        }
        if (conf === "inferred") {
          $.append(inferred, `${$.str(rid)} (${$.str(rel)})`);
        }
      } else if ($.T(header) && $.at(header, 0) === "term" && $.len(header) >= 3) {
        where = ($.len(cells) > 2 ? $.at(cells, 2) : "");
        for (item of $.iter(re.findall("`([^`]+)`", where))) {
          item = $.at($.split(item, ":"), 0);
          if ($.in_("/", item) || $.T(re.search(String.raw`\.\w{1,5}$`, item))) {
            [ok, _] = $.unpack(ref_ok(repo, hub, item, null), 2);
          } else {
            ok = ($.in_($.lower(item), names) || $.in_($.at($.split($.lower(item), "."), 0), names));
          }
          if (!$.T(ok)) {
            $.append(errors, `${$.str(rel)}: glossary term \`${$.str($.at(cells, 0))}\` points at \`${$.str(item)}\`, which is not a path, entity, table or value set`);
          }
        }
      }
    }
    for (const [path, line, end] of $.iter(($.T($.get(meta, "_external")) ? [] : $.findall(REF, body)))) {
      // an outside glossary: only its "In the system" column
      if (!$.in_("/", path) && !$.T(line)) {
        continue;  // a bare file name in prose (`App.tsx`) names a thing; it is not a reference
      }
      [ok, why] = $.unpack(ref_ok(repo, hub, path, line, end), 2);
      if (!$.T(ok)) {
        $.append(errors, `${$.str(rel)}: reference \`${$.str(path)}${($.T(line) ? $.plus(":", line) : "")}\` points nowhere (${$.str(why)})`);
      }
    }
    if ($.T(re.search(String.raw`\bpo\b`, $.get(meta, "audience", "")))) {
      unfenced = re.sub("(?ms)^\\s*```.*?^\\s*```", "", body);
      prose = $.join("\n", $.splitlines(unfenced).filter((l) => !$.startswith($.strip(l), $.tuple(["|", "    ", "<!--"]))));
      words = $.sorted($.set($.list($.findall(CODEWORD, re.sub("`[^`]*`|\\[[^\\]]*\\]\\([^)]*\\)", "", prose)))));
      if (words.length > 0) {
        $.append(warns, (`${$.str(rel)}: code words in plain-language prose: ${$.join(", ", $.slice(words, null, 8))}` + ($.len(words) > 8 ? " ..." : "")));
      }
    }
  }
  function described(name, values) {
    // named on a page, or every one of its states described on one page
    if ($.in_($.lower(name), explained) || $.in_(humanize(name), explained)) {
      return true;
    }
    const vals = $.arr(values).filter((v) => $.T(v)).map((v) => $.lower(v));
    return ($.bool(vals) && pages.some(([, _, b]) => vals.every((v) => $.T(re.search(`(?<![\\w-])${re.escape(v)}(?![\\w-])`, $.lower(b))))));
  }
  const unexplained_lc = $.sorted($.arr($.items(lifecycles)).filter(([l, v]) => !$.T(described(l, v))).map(([l, v]) => l));
  const entity_names = $.sorted($.bitor($.set($.arr($.at(F, "entities")).map((e) => $.at(e, "name"))), $.set($.arr($.get(F, "databases", [])).flatMap((db) => $.arr($.at(db, "tables")).filter((t) => $.at(t, "kind") === "table").map((t) => $.at(t, "name"))))));
  const unexplained_ent = entity_names.filter((e) => !$.in_($.lower(e), explained) && !$.in_(humanize(e), explained));
  for (l of $.iter(unexplained_lc)) {
    $.append(warns, `lifecycle \`${$.str(l)}\` is not explained on any business page`);
  }
  if (unexplained_ent.length > 0) {
    $.append(warns, ((`${$.str($.len(unexplained_ent))} of ${$.str($.len(entity_names))} entities/tables are not named on any business page: ` + $.join(", ", $.slice(unexplained_ent, null, 12))) + ($.len(unexplained_ent) > 12 ? " ..." : "")));
  }
  const cov = $.dict({
    rules: rule_count, rules_without_why: $.len(questions), rules_inferred: $.len(inferred),
    lifecycles: $.len(lifecycles), lifecycles_explained: ($.len(lifecycles) - $.len(unexplained_lc)),
    entities: $.len(entity_names), entities_named: ($.len(entity_names) - $.len(unexplained_ent)),
  });
  return $.tuple([errors, warns, questions, inferred, cov]);
}

export function humanize(name) {
  return $.lower($.join(" ", $.split($.replace(re.sub("(?<=[a-z0-9])(?=[A-Z])", " ", name), "_", " "))));
}

export function main() {
  let pct;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--repo", { default: "." });
  ap.add_argument("--hub", { default: null });
  ap.add_argument("--glossary", { default: null, help: "a glossary kept outside the hub (e.g. aidlc/specs/system/glossary.md)" });
  ap.add_argument("--strict", { action: "store_true", help: "warnings fail too" });
  const a = ap.parse_args();
  const hub = $.or(a.hub, () => os.path.join(a.repo, "aidlc", "knowledge"));
  const [errors, warns, questions, inferred, cov] = $.unpack(check(a.repo, hub, a.glossary), 5);
  $.print("# Business knowledge check\n");
  if ($.T(cov)) {
    pct = (n, d) => (`${$.str(n)}/${$.str(d)}` + ($.T(d) ? ` (${$.str($.floordiv($.times(100, n), d))}%)` : ""));
    $.print("| Measure | Value |\n|---|---|");
    $.print(`| Business rules | ${$.str($.at(cov, "rules"))} |
| Rules with no "why" yet | ${$.str($.at(cov, "rules_without_why"))} |
| Rules inferred from code, awaiting the owner | ${$.str($.at(cov, "rules_inferred"))} |
| Lifecycles explained | ${$.str(pct($.at(cov, "lifecycles_explained"), $.at(cov, "lifecycles")))} |
| Entities and tables named | ${$.str(pct($.at(cov, "entities_named"), $.at(cov, "entities")))} |
`);
  }
  for (const [title, items] of $.iter($.tuple([
    $.tuple(["Errors", errors]), $.tuple(["Questions for the Product Owner", questions]),
    $.tuple(["Inferred rules to confirm", inferred]), $.tuple(["Warnings", warns]),
  ]))) {
    $.print(((`## ${$.str(title)}\n\n` + ($.join("\n", $.arr(items).map((x) => `- ${$.str(x)}`)) || "- None")) + "\n"));
  }
  const bad = ($.bool(errors) || $.and(a.strict, () => $.bool(warns)));
  $.print(`Result: ${($.T(bad) ? "FAIL" : "PASS")}`);
  sys.exit(($.T(bad) ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
