#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-instruction-review/scripts/instruction_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as C from "../../aidlc-workflow-status/scripts/aidlc_curate.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, datetime, glob, json, os, re, subprocess, sys } = $.std;
const __doc__ = `Keep the instruction files alive: every name they cite exists, the copies agree, and the review is on time.

Usage: instruction_check.mjs [--files .claude/CLAUDE.md aidlc/active-memory/project.md] [--strict]

Instruction files (default): .claude/CLAUDE.md, .claude/rules/*.md, aidlc/active-memory/{team,project}.md and phases/*.md.
For each backticked name and each line of a fenced command block it checks:
  a path (has a / or a file extension)          exists, or is a glob that matches a tracked file
  \`<pm> <script>\` (pnpm, npm run, yarn)           is a script in package.json
  \`--flag\`                                        appears in package.json, init.sh, scripts/, a skill script, a
                                                  [commands] entry of aidlc/config.toml or [instructions] flag_files
  <env_prefix>* name                              appears in the [instructions] source_roots (a \`*\` is a wildcard)
  camelCase symbol, UPPER_SNAKE error code        appears in the [instructions] source_roots (default: src)
  /command                                        is a file in .claude/commands/ or a skill
  a scoped package (\`@scope/name\`)                is a dependency in package.json
Project specifics live in the optional \`[instructions]\` table of aidlc/config.toml: source_roots (list),
flag_files (list), env_prefix (string, e.g. "MYAPP_"; env check skipped when unset). A check that has no
input prints "skipped: <why>" (for example no package.json).
Names with a placeholder (<...>, NNN, x.ts) are skipped.
It also compares the \`## Forbidden\` and \`## Mandated\` bullets of CLAUDE.md and project.md (they are copies),
reads docs/aidlc/instruction-reviews.md for the last review, and dates each \`(learned YYYY-MM-DD)\` correction.
FAIL: a cited name that does not exist (a stale rule misleads every agent that reads it); Forbidden or Mandated
      bullets that differ between the two copies.
WARN: no review recorded, or the last one older than [curate] instruction_review_days (FAIL with --strict);
      a correction older than [curate] correction_review_days (still needed? still true?).
Read-only. Exit 1 on any FAIL.
`;

// shared readers
export const REVIEWS = "docs/aidlc/instruction-reviews.md";
export const SKIP = $.set(["main", "unit", "int", "check", "any", "prod", "prd", "confirm", "accepted", "Validated", "generated/", "[people]"]);
export const PM_CMD = re.compile(String.raw`^(?:pnpm|yarn|npm run)\s+([\w:.-]+)`);
export const PLACEHOLDER = re.compile(String.raw`<[^>]*>|\bNNN\b|\bx\.(test\.)?ts\b|T-003|US-004`);
export function grep_tree(repo, needle, roots, regex = false) {
  let rx, base, paths;
  if (!$.T(D.is_git(repo))) {
    // a plain folder: walk it
    rx = re.compile(($.T(regex) ? needle : re.escape(needle)));
    for (const root of $.iter(roots)) {
      base = os.path.join(repo, root);
      paths = (os.path.isfile(base) ? [base] : $.arr(os.walk(base)).flatMap(([d, _, fs]) => $.arr(fs).map((f) => os.path.join(d, f))));
      for (const p of $.iter(paths)) {
        try {
          if ($.T($.search(rx, $.open(p, { encoding: "utf-8", errors: "replace" }).read()))) {
            return true;
          }
        } catch ($$e) {
          if ($.is_error($$e, $.OSError)) {
            // nothing to do
          } else {
            throw $$e;
          }
        }
      }
    }
    return false;
  }
  const args = $.plus(["git", "-C", repo, "grep", "--untracked", "-q", ($.T(regex) ? "-E" : "-F"), "-e", needle, "--"], roots);
  return $.eq(subprocess.run(args, { capture_output: true }).returncode, 0);
}

export class Repo {
  constructor(repo, ic = null, commands = null) {
    const self = this;
    self.repo = repo;
    self.command_flags = $.set($.arr($.values($.or(commands, () => $.dict()))).filter((c) => $.isinstance(c, $.str)).flatMap((c) => $.split(c).filter((w) => $.startswith(w, "--")).map((w) => $.at($.split(w, "="), 0))));
    ic = $.or(ic, () => $.dict());
    self.roots = $.arr($.or($.get(ic, "source_roots"), () => ["src"])).filter((x) => $.isinstance(x, $.str));
    self.flag_files = $.arr($.or($.get(ic, "flag_files"), () => [])).filter((x) => $.isinstance(x, $.str));
    self.env_prefix = $.get(ic, "env_prefix");
    if ($.T(D.is_git(repo))) {
      self.files = $.split(D.git(repo, "ls-files"), "\n").filter((f) => $.T(f));
      self.files = $.iadd(self.files, $.split(D.git(repo, "ls-files", "--others", "--exclude-standard"), "\n").filter((f) => $.T(f)));
    } else {
      self.files = $.arr(os.walk(repo)).flatMap(([d, _, fs]) => $.arr(fs).map((f) => os.path.relpath(os.path.join(d, f), repo)));
    }
    const pj = os.path.join(repo, "package.json");
    self.has_pkg = os.path.isfile(pj);
    const pkg = ($.T(self.has_pkg) ? json.load($.open(pj, { encoding: "utf-8" })) : $.dict());
    self.scripts = $.set($.get(pkg, "scripts", $.dict()));
    self.deps = $.bitor($.set($.get(pkg, "dependencies", $.dict())), $.set($.get(pkg, "devDependencies", $.dict())));
    self.commands = $.set(glob.glob(os.path.join(repo, ".claude", "commands", "*.md")).map((p) => $.slice(os.path.basename(p), null, -3)));
    self.skills = $.set(glob.glob(os.path.join(repo, ".claude", "skills", "*", "SKILL.md")).map((p) => os.path.basename(os.path.dirname(p))));
    self.agents = $.set(glob.glob(os.path.join(repo, ".claude", "agents", "*.md")).map((p) => $.slice(os.path.basename(p), null, -3)));
  }

  path_exists(p) {
    const self = this;
    p = $.rstrip(p, "/");
    p = ($.startswith(p, "./") ? $.slice(p, 2) : p);
    if ($.arr("*?").some((ch) => $.in_(ch, p))) {
      return $.arr(self.files).some((f) => $.T(C.glob_match(f, p)) || $.T(C.glob_match(f, $.plus(p, "/**"))));
    }
    if (os.path.exists(os.path.join(self.repo, p))) {
      return true;
    }
    return $.arr(self.files).some((f) => $.eq(f, p) || $.endswith(f, $.plus("/", p)) || $.in_(($.plus("/", p) + "/"), $.plus("/", f)));
  }

  flag_exists(flag) {
    const self = this;
    if ($.in_(flag, self.command_flags)) {
      // a flag of the project's own configured command (pytest --cov)
      return true;
    }
    const roots = $.plus(self.flag_files, ["package.json", "init.sh", "scripts", ".claude/skills"]);
    return grep_tree(self.repo, flag, roots.filter((r) => os.path.exists(os.path.join(self.repo, r))));
  }

}

/** (kind, name, line) for every checkable name in the text. */
export function names(text, env_prefix = null) {
  let cmd;
  let out = [];
  let fenced = false;
  for (const [i, ln] of $.iter($.enumerate($.splitlines(text), 1))) {
    if ($.startswith($.strip(ln), "```")) {
      fenced = !fenced;
      continue;
    }
    if (fenced) {
      cmd = $.strip($.at($.split(ln, "#"), 0));
      if (cmd) {
        out = $.iadd(out, $.arr(classify(cmd, env_prefix)).map(([k, n]) => $.tuple([k, n, i])));
      }
      continue;
    }
    for (const tok of $.iter(re.findall("`([^`]+)`", ln))) {
      out = $.iadd(out, $.arr(classify(tok, env_prefix)).map(([k, n]) => $.tuple([k, n, i])));
    }
  }
  return out;
}

export function classify(tok, env_prefix = null) {
  tok = $.strip(tok);
  if (!$.T(tok) || $.in_(tok, SKIP) || $.T($.search(PLACEHOLDER, tok))) {
    return [];
  }
  const out = [];
  let m = $.match(PM_CMD, tok);
  if ($.T(m) && !$.in_(m.group(1), $.tuple(["install", "exec", "dlx", "run", "ci", "add", "test", "start"]))) {
    $.append(out, $.tuple(["script", m.group(1)]));
  }
  m = re.match(String.raw`^/([a-z][\w-]+)`, tok);
  if ($.T(m) && !$.in_("/", $.at($.split($.slice(tok, 1)), 0))) {
    $.append(out, $.tuple(["command", m.group(1)]));
    return out;
  }
  for (const f of $.iter(re.findall(String.raw`(?<![\w-])(--[a-z][\w-]*)`, tok))) {
    $.append(out, $.tuple(["flag", f]));
  }
  for (const k of $.iter(($.T(env_prefix) ? re.findall(((String.raw`\b` + re.escape(env_prefix)) + "[A-Z0-9_*]+"), tok) : []))) {
    $.append(out, $.tuple(["env", k]));
  }
  const words = $.split(tok);
  let first = $.at(words, 0);
  if ($.in_(first, $.tuple(["python3", "sh", "bash", "node"])) && $.len(words) > 1) {
    first = $.at(words, 1);
  }
  if ($.startswith(first, "./") || ($.in_("/", first) && !$.startswith(first, "@") && !$.startswith(first, "http") && !$.T(re.match(String.raw`^\d`, first))) || $.T(re.match(String.raw`^[\w.-]+\.(md|ts|tsx|json|toml|yaml|yml|css|py|mjs|sh)$`, first))) {
    if (!$.startswith(first, "feat/") && !$.startswith(first, "fix/") && !$.in_(":", first)) {
      $.append(out, $.tuple(["path", first]));
    }
  } else if ($.len(words) === 1) {
    if ($.T(re.fullmatch(String.raw`@[\w-]+/[\w.-]+|[a-z][\w.-]*`, tok)) && !$.T(re.fullmatch(String.raw`[a-z]+[A-Z]\w*`, tok))) {
      $.append(out, $.tuple(["package?", tok]));
    } else if ($.T(re.fullmatch(String.raw`[a-z]+[A-Z]\w*`, tok))) {
      $.append(out, $.tuple(["symbol", tok]));
    } else if ($.T(re.fullmatch("[A-Z][A-Z0-9]*_[A-Z0-9_]+", tok)) && !($.T(env_prefix) && $.startswith(tok, env_prefix))) {
      $.append(out, $.tuple(["code", tok]));
    }
  }
  return out;
}

export function bullets(text, section) {
  const body = $.or(D.h2(text, section), () => "");
  return re.findall(String.raw`(?ms)^- (.+?)(?=^- |\Z)`, body).map((b) => $.strip(re.sub(String.raw`\s+`, " ", b)));
}

export function main() {
  let f, text, ok, x, y, age;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--files", { nargs: "*" });
  ap.add_argument("--strict", { action: "store_true" });
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = $.or(a.repo, () => $.get(cfg, "_repo_root", "."));
  const st = C.settings(cfg);
  const ic = ($.isinstance($.get(cfg, "instructions"), $.dict) ? $.get(cfg, "instructions", $.dict()) : $.dict());
  const R = new Repo(repo, ic, $.get(cfg, "commands"));
  if (!$.T(R.has_pkg)) {
    $.print("skipped: script and package checks (no package.json)");
  }
  if (!$.T(R.env_prefix)) {
    $.print("skipped: environment variable check (not configured: set instructions.env_prefix in aidlc/config.toml)");
  }
  const files = $.or(a.files, () => $.plus($.plus($.plus([".claude/CLAUDE.md"], $.sorted(glob.glob(os.path.join(repo, ".claude", "rules", "*.md")).map((p) => os.path.relpath(p, repo)))), ["aidlc/active-memory/team.md", "aidlc/active-memory/project.md"]), $.sorted(glob.glob(os.path.join(repo, "aidlc", "active-memory", "phases", "*.md")).map((p) => os.path.relpath(p, repo)))).filter((f) => os.path.isfile(os.path.join(repo, f))));
  let [fails, warns, checked] = [[], [], 0];
  for (f of $.iter(files)) {
    text = S.read(os.path.join(repo, f));
    for (const [kind, n, line] of $.iter(names(text, R.env_prefix))) {
      checked += 1;
      ok = true;
      if (kind === "script") {
        if (!$.T(R.has_pkg)) {
          checked -= 1;
          continue;
        }
        ok = $.in_(n, R.scripts);
      } else if (kind === "command") {
        ok = ($.in_(n, R.commands) || $.in_(n, R.skills));
      } else if (kind === "flag") {
        ok = R.flag_exists(n);
      } else if (kind === "env") {
        ok = grep_tree(repo, $.replace(n, "*", "[A-Z0-9_]*"), R.roots, true);
      } else if (kind === "path") {
        ok = R.path_exists(n);
      } else if ($.in_(kind, $.tuple(["symbol", "code"]))) {
        ok = grep_tree(repo, n, $.or($.arr(R.roots).filter((x) => os.path.exists(os.path.join(repo, x))), () => ["."]));
      } else if (kind === "package?") {
        ok = (!$.T(R.has_pkg) || !$.startswith(n, "@") || $.in_(n, R.deps));  // only a scoped name is surely a package
      }
      if (!$.T(ok) && kind === "path" && !$.in_("/", $.rstrip(n, "/"))) {
        $.append(warns, `${$.str(f)}:${$.str(line)}: file \`${$.str(n)}\` is not in the repo yet (a generic name?)`);
      } else if (!$.T(ok)) {
        $.append(fails, `${$.str(f)}:${$.str(line)}: ${$.rstrip(kind, "?")} \`${$.str(n)}\` does not exist`);
      }
    }
  }
  // the two copies of the safety contract
  const [a_text, b_text] = [S.read(os.path.join(repo, ".claude/CLAUDE.md")), S.read(os.path.join(repo, "aidlc/active-memory/project.md"))];
  if (!($.T(a_text) && $.T(b_text))) {
    $.print("skipped: Forbidden/Mandated copy comparison (.claude/CLAUDE.md or aidlc/active-memory/project.md missing)");
  }
  if ($.T(a_text) && $.T(b_text)) {
    for (const sec of $.iter($.tuple(["Forbidden", "Mandated"]))) {
      [x, y] = [bullets(a_text, sec), bullets(b_text, sec)];
      for (const b of $.iter(x)) {
        if (!$.in_(b, y)) {
          $.append(fails, `## ${$.str(sec)}: in .claude/CLAUDE.md but not in project.md: ${$.str($.slice(b, null, 90))}`);
        }
      }
      for (const b of $.iter(y)) {
        if (!$.in_(b, x)) {
          $.append(fails, `## ${$.str(sec)}: in project.md but not in .claude/CLAUDE.md: ${$.str($.slice(b, null, 90))}`);
        }
      }
    }
  }
  // cadence
  const today = datetime.date.today();
  const dates = re.findall(String.raw`(?m)^\|\s*(\d{4}-\d{2}-\d{2})\s*\|`, S.read(os.path.join(repo, REVIEWS)));
  const last = $.max(dates, { default: null });
  const due = $.at(st, "instruction_review_days");
  if (!$.T(last)) {
    $.append(($.T(a.strict) ? fails : warns), `no instruction review recorded in ${REVIEWS}`);
  } else if ($.gt($.minus(today, datetime.date.fromisoformat(last)).days, due)) {
    $.append(($.T(a.strict) ? fails : warns), `last instruction review ${$.str(last)} is more than ${$.str(due)} days ago`);
  }
  for (f of $.iter(files)) {
    for (const m of $.iter(re.finditer(String.raw`(?m)^- (.{0,80}).*\(learned (\d{4}-\d{2}-\d{2})\)`, S.read(os.path.join(repo, f))))) {
      age = $.minus(today, datetime.date.fromisoformat(m.group(2))).days;
      if ($.gt(age, $.at(st, "correction_review_days"))) {
        $.append(warns, `${$.str(f)}: correction from ${$.str(m.group(2))} (${$.str(age)} days): still needed and true? ${$.str(m.group(1))}`);
      }
    }
  }
  $.print(`${$.str($.len(files))} instruction file(s), ${$.str(checked)} name(s) checked; last review: ${$.str($.or(last, () => "never"))}`);
  for (x of $.iter(fails)) {
    $.print("FAIL:", x);
  }
  for (x of $.iter(warns)) {
    $.print("WARN:", x);
  }
  $.print("Result:", (fails.length > 0 ? "FAIL" : "PASS"));
  sys.exit((fails.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
