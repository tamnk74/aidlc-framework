#!/usr/bin/env python3
"""Check the business pages of a knowledge hub: every claim traceable, nothing claimed as reviewed that was not.

Usage:
  biz_check.py [--repo .] [--hub aidlc/knowledge] [--glossary path.md] [--strict]

Business pages are the hub's curated pages whose audience includes `po` or `designer` (generated pages
are skipped). The checks:

Errors (exit 1):
- A business rule row (`| BR-nn | rule | why | evidence | confidence |`) with no evidence, evidence that
  points nowhere (`path:line` whose file or line does not exist), a repeated ID, or a confidence that is
  not one of: confirmed, inferred, from docs, owner. `confirmed` needs code evidence with a line number.
- A glossary row (`| Term | Meaning | In the system |`) whose "In the system" names a path, entity, table
  or value set that does not exist.
- Any `path:line` reference on a business page that points nowhere.
- A page that says `status: draft` and also carries `reviewed:` (only a person's review sets `reviewed`).
- Text that looks like a credential.

Warnings (exit 0, or 1 with --strict):
- Rules whose "why" is empty or unknown: questions for the Product Owner, listed.
- `inferred` rules: the AI read them from code; the owner confirms or corrects them.
- Code words in plain-language prose (camelCase, snake_case, file names outside the evidence columns).
- Coverage: lifecycles (status/state value sets) and entities that no business page explains.

Facts (entities, tables, value sets) come from `<hub>/generated/facts.json` when the `generic` profile
built it, else from a fresh repo_scan.py run, plus the database snapshots in `<hub>/sources/db/`.
"""
import argparse, glob, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "aidlc-repo-knowledge", "scripts"))
import repo_scan as R
import db_schema as D

CONFIDENCE = {"confirmed", "inferred", "from docs", "owner"}
UNKNOWN_WHY = re.compile(r"^\s*(-|\?|unknown|tbd|todo|n/?a|ask[^|]*)?\s*$", re.I)
REF = re.compile(r"`([\w./@\-\[\]()]*\.[A-Za-z]\w*)(?::(\d+)(?:-(\d+))?)?`")  # an extension starts with a letter: not 127.0.0.1
CODEWORD = re.compile(r"(?<![`\w/.])([a-z]+[A-Z]\w*|[a-z]+_[a-z_]+|\w+\.(?:ts|js|py|java|go|rb|sql|tsx))(?![`\w])")
STATEISH = re.compile(r"(status|state|stage|phase|lifecycle)s?$", re.I)


def front_matter(text):
    m = re.match(r"---\n(.*?)\n---\n?", text, re.S)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        kv = re.match(r"(\w[\w-]*):\s*(.*)", line)
        if kv:
            meta[kv.group(1)] = kv.group(2).strip()
    return meta, text[m.end():]


def rows(body):
    """Table rows as cell lists, with the header row of their table."""
    out, header = [], None
    for line in body.splitlines():
        if not line.strip().startswith("|"):
            header = None
            continue
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        if all(re.fullmatch(r":?-+:?", c) for c in cells if c):
            continue
        if header is None:
            header = [c.lower() for c in cells]
            continue
        out.append((header, cells))
    return out


def known_names(repo, hub):
    path = os.path.join(hub, "generated", "facts.json")
    if os.path.isfile(path):
        F = json.loads(R.read(path))
    else:
        F = R.scan(repo)
        F["databases"] = D.load_snapshots(hub)
    names = {e["name"].lower() for e in F["entities"]} | {e["table"].lower() for e in F["entities"] if e["table"]}
    names |= {e["name"].lower() for e in F["enums"]}
    lifecycles = {e["name"]: e["values"] for e in F["enums"] if STATEISH.search(e["name"])}
    for db in F.get("databases", []):
        names |= {t["name"].lower() for t in db["tables"]} | {e["name"].lower() for e in db["enums"]}
        lifecycles.update({e["name"]: e["values"] for e in db["enums"] if STATEISH.search(e["name"].split(".")[-1])})
    return F, names, lifecycles


def ref_ok(repo, hub, path, line, end=None):
    for base in (repo, hub):
        full = os.path.normpath(os.path.join(base, path))
        if os.path.isfile(full):
            if not line:
                return True, ""
            n = R.read(full).count("\n") + 1
            last = int(end or line)
            return (last <= n, f"`{path}` has {n} lines, not {last}") if last > n else (True, "")
        if os.path.isdir(full) and not line:
            return True, ""
    return False, f"`{path}` does not exist"


def check(repo, hub, glossary=None):
    errors, warns, questions, inferred = [], [], [], []
    F, names, lifecycles = known_names(repo, hub)
    pages = []
    for p in sorted(glob.glob(os.path.join(hub, "**", "*.md"), recursive=True)):
        rel = os.path.relpath(p, hub)
        if rel.startswith("generated" + os.sep) or os.path.basename(p) == "INDEX.md":
            continue
        meta, body = front_matter(R.read(p))
        aud = meta.get("audience", "")
        if re.search(r"\b(po|designer)\b", aud) or (glossary and os.path.abspath(p) == os.path.abspath(glossary)):
            pages.append((rel, meta, body))
    if glossary and os.path.isfile(glossary) and not any(os.path.abspath(os.path.join(hub, r)) == os.path.abspath(glossary) for r, _, _ in pages):
        meta, body = front_matter(R.read(glossary))
        pages.append((os.path.relpath(glossary, repo), dict(meta, _external="yes"), body))
    if not pages:
        return ["no business pages: no curated hub page has `po` or `designer` in its audience"], [], [], [], {}
    br_ids, rule_count, explained = {}, 0, " ".join(b.lower() for _, _, b in pages)
    for rel, meta, body in pages:
        if meta.get("status", "").lower() == "draft" and meta.get("reviewed"):
            errors.append(f"{rel}: `status: draft` with `reviewed: {meta['reviewed']}`; only a person's review sets `reviewed`, and it ends the draft")
        if R.SECRETISH.search(body):
            errors.append(f"{rel}: text that looks like a credential")
        for header, cells in rows(body):
            if cells and re.fullmatch(r"BR-\d+", cells[0]):
                rule_count += 1
                rid = cells[0]
                if rid in br_ids:
                    errors.append(f"{rel}: {rid} is also defined in {br_ids[rid]}")
                br_ids[rid] = rel
                col = {h: (cells[i] if i < len(cells) else "") for i, h in enumerate(header)}
                why = next((v for h, v in col.items() if h.startswith("why")), "")
                ev = next((v for h, v in col.items() if h.startswith(("evidence", "source"))), "")
                conf = next((v for h, v in col.items() if h.startswith("confidence")), "").lower().strip()
                if conf not in CONFIDENCE:
                    errors.append(f"{rel}: {rid} confidence `{conf or '(empty)'}` is not one of {', '.join(sorted(CONFIDENCE))}")
                refs = REF.findall(ev)
                for path, line, end in refs:
                    ok, why_bad = ref_ok(repo, hub, path, line, end)
                    if not ok:
                        errors.append(f"{rel}: {rid} evidence `{path}{':' + line if line else ''}` points nowhere ({why_bad})")
                if not refs and conf != "owner":
                    errors.append(f"{rel}: {rid} has no evidence (`path:line`, a doc path, or confidence `owner` with the date the owner said it)")
                if conf == "confirmed" and not any(l for _, l, _ in refs):
                    errors.append(f"{rel}: {rid} is `confirmed` but cites no code line; use `inferred` or add `path:line`")
                if UNKNOWN_WHY.match(why):
                    questions.append(f"{rid} ({rel}): why? \"{col.get(next((h for h in header if h.startswith('rule')), ''), '')[:100]}\"")
                if conf == "inferred":
                    inferred.append(f"{rid} ({rel})")
            elif header and header[0] == "term" and len(header) >= 3:
                where = cells[2] if len(cells) > 2 else ""
                for item in re.findall(r"`([^`]+)`", where):
                    item = item.split(":")[0]
                    if "/" in item or re.search(r"\.\w{1,5}$", item):
                        ok, _ = ref_ok(repo, hub, item, None)
                    else:
                        ok = item.lower() in names or item.lower().split(".")[0] in names
                    if not ok:
                        errors.append(f"{rel}: glossary term `{cells[0]}` points at `{item}`, which is not a path, entity, table or value set")
        for path, line, end in ([] if meta.get("_external") else REF.findall(body)):  # an outside glossary: only its "In the system" column
            if "/" not in path and not line:
                continue  # a bare file name in prose (`App.tsx`) names a thing; it is not a reference
            ok, why = ref_ok(repo, hub, path, line, end)
            if not ok:
                errors.append(f"{rel}: reference `{path}{':' + line if line else ''}` points nowhere ({why})")
        if re.search(r"\bpo\b", meta.get("audience", "")):
            unfenced = re.sub(r"(?ms)^\s*```.*?^\s*```", "", body)
            prose = "\n".join(l for l in unfenced.splitlines() if not l.strip().startswith(("|", "    ", "<!--")))
            words = sorted({w for w in CODEWORD.findall(re.sub(r"`[^`]*`|\[[^\]]*\]\([^)]*\)", "", prose))})
            if words:
                warns.append(f"{rel}: code words in plain-language prose: {', '.join(words[:8])}" + (" ..." if len(words) > 8 else ""))
    def described(name, values):  # named on a page, or every one of its states described on one page
        if name.lower() in explained or humanize(name) in explained:
            return True
        vals = [v.lower() for v in values if v]
        return bool(vals) and any(all(re.search(rf"(?<![\w-]){re.escape(v)}(?![\w-])", b.lower()) for v in vals) for _, _, b in pages)
    unexplained_lc = sorted(l for l, v in lifecycles.items() if not described(l, v))
    entity_names = sorted({e["name"] for e in F["entities"]} | {t["name"] for db in F.get("databases", []) for t in db["tables"] if t["kind"] == "table"})
    unexplained_ent = [e for e in entity_names if e.lower() not in explained and humanize(e) not in explained]
    for l in unexplained_lc:
        warns.append(f"lifecycle `{l}` is not explained on any business page")
    if unexplained_ent:
        warns.append(f"{len(unexplained_ent)} of {len(entity_names)} entities/tables are not named on any business page: "
                     + ", ".join(unexplained_ent[:12]) + (" ..." if len(unexplained_ent) > 12 else ""))
    cov = {"rules": rule_count, "rules_without_why": len(questions), "rules_inferred": len(inferred),
           "lifecycles": len(lifecycles), "lifecycles_explained": len(lifecycles) - len(unexplained_lc),
           "entities": len(entity_names), "entities_named": len(entity_names) - len(unexplained_ent)}
    return errors, warns, questions, inferred, cov


def humanize(name):
    return " ".join(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name).replace("_", " ").split()).lower()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=".")
    ap.add_argument("--hub", default=None)
    ap.add_argument("--glossary", default=None, help="a glossary kept outside the hub (e.g. aidlc/specs/system/glossary.md)")
    ap.add_argument("--strict", action="store_true", help="warnings fail too")
    a = ap.parse_args()
    hub = a.hub or os.path.join(a.repo, "aidlc", "knowledge")
    errors, warns, questions, inferred, cov = check(a.repo, hub, a.glossary)
    print("# Business knowledge check\n")
    if cov:
        pct = lambda n, d: f"{n}/{d}" + (f" ({100 * n // d}%)" if d else "")
        print("| Measure | Value |\n|---|---|")
        print(f"| Business rules | {cov['rules']} |\n| Rules with no \"why\" yet | {cov['rules_without_why']} |\n"
              f"| Rules inferred from code, awaiting the owner | {cov['rules_inferred']} |\n"
              f"| Lifecycles explained | {pct(cov['lifecycles_explained'], cov['lifecycles'])} |\n"
              f"| Entities and tables named | {pct(cov['entities_named'], cov['entities'])} |\n")
    for title, items in (("Errors", errors), ("Questions for the Product Owner", questions),
                         ("Inferred rules to confirm", inferred), ("Warnings", warns)):
        print(f"## {title}\n\n" + ("\n".join(f"- {x}" for x in items) or "- None") + "\n")
    bad = bool(errors) or (a.strict and bool(warns))
    print(f"Result: {'FAIL' if bad else 'PASS'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
