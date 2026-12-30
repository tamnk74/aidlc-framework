#!/usr/bin/env python3
"""List what this project still has to tell the AI-DLC framework after it was installed.

Usage: adopt_scan.py [--format md|json]

The installer fills in what it can detect (stack, commands, default branch, a first set of risk tiers). The rest
is only the owner's to say. This scan reads the project and reports each open item as `todo` (the framework cannot
work properly without it), `check` (generated, so confirm it) or `optional` (turns on a checker). It reads, never
writes, and always exits 0: it ranks work, it does not gate.

Items:
  commands      [commands] in aidlc/config.toml: build, test, lint are set (the scripts run them), and baseline, which gate G4 needs
  environment   [[environments]] names how a release happens here (deploy_command may stay empty: R9)
  people        [people] are named, not the placeholder "Owner"
  review        [review] source says where G3 reads the human approval
  strict mode   [gates] strict says whether a gate may be approved in advance and a change may merge without one
  policy        docs/aidlc/policy.md: which of the project's own decisions about AI still rest on the framework's defaults
  safety rules  the project's instruction file has at least one rule under Forbidden and under Mandated
                (a heading with only a comment under it is still to do)
  risk tiers    docs/aidlc/risk-tiers.md has rows beyond the generated ones
  optional      [smoke], [docs], [logs] keys that switch on the release smoke test, the docs-drift check and
                the log scan
Items the owner approved are listed in docs/aidlc/adoption.md, one line each, the item name in backticks.
"""
import argparse, json, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D  # shared readers

GENERATED_TIERS = {"*.md", "docs/*", ".claude/*", "aidlc/*", "*.test.*", "*.spec.*", "e2e/*", "*secret*", "*/auth*",
                   "tests/*", "test/*", "src/test/*", ".github/workflows/*"}


def instruction_files(root):
    return [os.path.join(root, p) for p in (".claude/CLAUDE.md", "CLAUDE.md", "AGENTS.md") if os.path.isfile(os.path.join(root, p))]


def tier_rows(root):
    rows = []
    for ln in S.read(os.path.join(root, "docs", "aidlc", "risk-tiers.md")).splitlines():
        m = re.match(r"\|\s*`([^`]+)`\s*\|\s*(\d)\s*\|", ln)
        if m:
            rows.append(m.group(1))
    return rows


def has_rule(text, names):
    """A heading that starts with one of the names has a line of its own under it (comments do not count)."""
    text = re.sub(r"(?s)<!--.*?-->", "", text)
    for m in re.finditer(rf"(?im)^(#{{1,4}})[ \t]*(?:{names})\b.*$", text):
        body = re.split(rf"(?m)^#{{1,{len(m.group(1))}}}[ \t]", text[m.end():])[0]
        if any(ln.strip() and not ln.lstrip().startswith("#") for ln in body.splitlines()):
            return True
    return False


def items(cfg, root):
    out = []
    cmds = {k: v for k, v in cfg.get("commands", {}).items() if isinstance(v, str)}
    missing = [k for k in ("build", "test", "lint") if not cmds.get(k)] + ([] if D.baseline(cfg) else ["baseline"])
    out.append(("commands", "todo" if missing else "check",
                f"not set in [commands]: {', '.join(missing)}. Set them, or delete the key if the project has none" if missing
                else "detected from the project: " + ", ".join(f"{k} = {v}" for k, v in cmds.items() if v)))
    envs = cfg.get("environments") or []
    deploy = [e for e in envs if isinstance(e, dict) and e.get("deploy_command")]
    out.append(("environment", "check" if deploy else "todo",
                "a deploy_command is set; ai_may_deploy must stay false (R9)" if deploy else
                "[[environments]] has no deploy_command: write down what a release is here (a merge, a pipeline a person triggers)"))
    people = cfg.get("people", {})
    names = {v for v in people.values() if isinstance(v, str)}
    out.append(("people", "todo" if not names or names <= {"Owner", ""} else "check",
                "[people] still says Owner: name who approves each gate" if not names or names <= {"Owner", ""} else
                "approvers: " + ", ".join(sorted(names)) + " (a name is a hint; an approval is recorded only when they say it, R4)"))
    source = (cfg.get("review") or {}).get("source")
    on_github = "github.com" in D.git(root, "remote", "get-url", "origin")
    out.append(("mode", "check", 'team: strict mode, and G3 is read from the pull request review' if aidlc_config.team(cfg) else
                'solo: the settings below apply as written. More than one person: set [project] mode = "team" on the default branch'))
    out.append(("review", "check" if source or not on_github else "todo",
                {"pull_request": "G3 reads the approval from the GitHub pull request: right for a team. Working alone? Set record",
                 "record": "G3 reads the signed review record, which is typed text: right for one person or a host that is not GitHub"}.get(
                     source, "[review] source is not set, so G3 trusts typed text: pull_request for a team on GitHub, record when one person works alone")))
    on = aidlc_config.strict(cfg)
    out.append(("strict mode", "check", f"on (set in {on}): no gate is approved in advance, no product code merges without its gates. "
                "On GitHub, make the AI-DLC check required in branch protection" if on else
                "off: a gate may be approved in advance and a change may merge without one; both are reported. "
                "[gates] strict = true, on the default branch, allows neither"))
    rows = S.table_rows(S.read(os.path.join(root, "docs", "aidlc", "policy.md")), r"^\d+$")
    left = [r.get("decision", "?") for r in rows if not r.get("decided by, on", "").strip()]
    out.append(("policy", "check", "no docs/aidlc/policy.md, so the framework's defaults hold: write it from section 13 of its policy.md" if not rows else
                f"{len(left)} of {len(rows)} decisions rest on the framework's default: {'; '.join(left)}" if left else
                f"all {len(rows)} decisions in docs/aidlc/policy.md name who made them: confirm they are current"))
    text = "\n".join(S.read(p) for p in instruction_files(root))
    has_rules = has_rule(text, "forbidden|never") and has_rule(text, "mandated|always")
    out.append(("safety rules", "check" if has_rules else "todo",
                "Forbidden and Mandated rules found: confirm they are current" if has_rules else
                "no rules under Forbidden and Mandated in the instruction file: write what the product must never do and always do"))
    own = [g for g in tier_rows(root) if g not in GENERATED_TIERS]
    out.append(("risk tiers", "check" if own else "todo",
                f"{len(own)} row(s) beyond the fixed ones (docs, tests, secrets, auth, CI): confirm them" if own else
                "only the fixed rows: add the paths where a person must line-review (money, personal data, migrations, deploy)"))
    for key, what in (("smoke", "the release smoke test (smoke.py) has no checks configured"),
                      ("docs", "the docs-drift check (doc_drift.py) has no usage or route files configured"),
                      ("logs", "the log scan (log_scan.py) uses its default field names")):
        out.append((f"[{key}]", "optional", what if not cfg.get(key) else f"[{key}] is configured"))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--format", choices=("md", "json"), default="md")
    a = ap.parse_args()
    cfg = aidlc_config.load()
    root = cfg["_repo_root"]
    done = S.read(os.path.join(root, "docs", "aidlc", "adoption.md"))
    rows = [{"item": n, "state": ("done" if f"`{n}`" in done else st), "detail": d} for n, st, d in items(cfg, root)]
    name = cfg.get("project", {}).get("name") or "this project"
    if a.format == "json":
        print(json.dumps({"project": name, "items": rows}, indent=2))
        return
    todo = [r for r in rows if r["state"] == "todo"]
    print(f"# Adopt the framework in {name}\n")
    print(f"{len(todo)} item(s) to do, {sum(r['state'] == 'check' for r in rows)} to confirm, "
          f"{sum(r['state'] == 'optional' for r in rows)} optional.\n")
    print("| Item | State | What |\n|---|---|---|")
    for r in sorted(rows, key=lambda r: ["todo", "check", "optional", "done"].index(r["state"])):
        print(f"| {r['item']} | {r['state']} | {r['detail']} |")


if __name__ == "__main__":
    main()
