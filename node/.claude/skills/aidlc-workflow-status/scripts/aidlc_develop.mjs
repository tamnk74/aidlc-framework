#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-workflow-status/scripts/aidlc_develop.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "./aidlc_rt.mjs";
import * as S from "./aidlc_specs.mjs";
import * as aidlc_config from "./aidlc_config.mjs";
const { datetime, fnmatch, io, json, os, re, subprocess, sys, tarfile, tempfile, tomllib } = $.std;
/*Shared readers for the Phase 3 (Develop) checkers: risk tiers, the change since a base, tickets and plans.

Not a command. Imported by ticket_check.mjs, plan_check.mjs, test_first.mjs, batch_check.mjs, tier_check.mjs
and mutation_check.mjs. Standard library only.

Settings come from `[develop]` in aidlc/config.toml; every key has a default here:
  max_code_lines = 400        changed lines of non-test code in one change (the size cap)
  max_diff_lines = 800        changed lines in all, tests included
  mutation_min = 70           % of mutants the tests must kill in a critical module
  mutation_max_mutants = 40   per module
  critical_tier = 3           a changed source file at this tier or above is a critical module
  mutation_command = ""       a mutation tool for the stacks the built-in one does not cover (mutation_check.mjs)
  fast_max_code_lines = 200   the fast lane's own size cap (change_check.mjs, batch_check.mjs)
  fast_max_files = 10         files on one fast-lane page
  lane_since = ""             a commit: lane_check.mjs --merged starts after it (default: the one that brought aidlc/config.toml)
  lane = "warn"               what the doctor makes of product code in no lane: "warn", or "fail" (lane_check.mjs).
                              Strict mode (`[gates] strict`) makes it "fail" whatever this says: lane_blocks()
  [develop.levels]            test level -> globs where a test of that level lives */

// aidlc_config says so first
export const DEFAULTS = $.dict({
  max_code_lines: 400,
  max_diff_lines: 800,
  mutation_min: 70,
  mutation_max_mutants: 40,
  critical_tier: 3,
  fast_max_code_lines: 200,
  fast_max_files: 10,
  lane: "warn",
  lane_since: "",
  levels: $.dict({
    unit: [
      "src/*.test.ts", "src/*.test.tsx", "scripts/*.test.ts", "src/*.test.js", "src/*.test.jsx", "src/*.spec.ts", "src/*.spec.js",
      "test/*.test.js", "test/*.test.ts", "test/*.test.mjs", "tests/*.test.js", "tests/*.test.ts",
      "test_*.py", "*/test_*.py", "*_test.py", "*_test.go", "src/test/*", "tests/*.rs", "src/*.rs",
    ],
    int: ["test/*.int.test.ts", "tests/integration/*", "tests/int/*", "test/integration/*", "*_integration_test.go"],
    contract: ["src/server/http/*.test.ts", "test/server.int.test.ts", "test/*.contract.test.ts", "tests/contract/*", "test/contract/*"],
    e2e: ["e2e/features/*.feature", "e2e/*", "tests/e2e/*", "test/e2e/*"],
  }),
});
export const LEVELS = $.tuple(["unit", "int", "contract", "e2e"]);
// Changed files that are records or generated, not code under review. They do not count against the cap.
export const NOT_CODE = $.tuple([
  "aidlc/*", "pnpm-lock.yaml", "*/pnpm-lock.yaml", "package-lock.json", "*.snap", "runbook/src/generated/*",
  "aidlc/knowledge/generated/*", "*.pyc",
  ".claude/*.new", "docs/aidlc/*.new",  // an upgrade leaves these beside the files a project edited
  ".gitignore", "*/.gitignore",
]);  // which files git leaves out: the installer adds two lines to it
export const IS_TEST = re.compile(String.raw`(\.(test|spec)\.[cm]?[jt]sx?$|^e2e/|(^|/)(tests?|__tests__)/|_test\.(py|go)$|(^|/)test_[^/]*\.py$|(^|/)conftest\.py$|Tests?\.(java|kt|cs)$)`);
// Program source a mutation tool can work on, in any stack. Everything else at Tier 3 is reviewed, not mutated.
export const SOURCE = re.compile(String.raw`(?<!\.d)\.([cm]?[jt]sx?|py|go|rs|java|kt|kts|scala|rb|cs|php|swift|c|cc|cpp|h|hpp)$`);
// Data and infrastructure steps: proven by the migration and rollback checks, not by mutating them.
export const NOT_MUTATED = $.tuple([
  "migrations/*", "*/migrations/*", "db/migrate/*", "*/db/migrate/*", "alembic/*", "prisma/*", "infra/*",
  "terraform/*", "deploy/*", "k8s/*", "helm/*",
]);
// What aidlc-ui-quality/scripts/ui_check.mjs reads.
export const UI_FILES = $.tuple([".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte", ".astro", ".css", ".scss", ".less"]);
export const AI_NAMES = re.compile(String.raw`(?i)^(claude|the ai|ai|assistant|the agent|agent|copilot|gpt|codex|model)\b`);
export const APPROVAL = re.compile(String.raw`(?m)^\s*Approved by:\s*(?P<name>[^,\n]+?)\s+on\s+(?P<date>\d{4}-\d{2}-\d{2})`);
export function settings(cfg) {
  const out = json.loads(json.dumps(DEFAULTS));
  const mine = $.or($.get($.or(cfg, () => $.dict()), "develop", $.dict()), () => $.dict());
  for (const [k, v] of $.iter($.items(mine))) {
    if (k === "levels" && $.isinstance(v, $.dict)) {
      $.update($.at(out, "levels"), v);
    } else {
      $.put(out, k, v);
    }
  }
  return out;
}

/** Body of the `## <title>` section (exact heading, case ignored), or None when absent. */
export function h2(text, title) {
  const m = re.search(`(?ims)^##\\s+${re.escape(title)}\\s*$(.*?)(?=^##\\s|\\Z)`, text);
  return ($.T(m) ? $.strip(m.group(1)) : null);
}

export function field(text, name) {
  const m = re.search(`(?im)^\\s*(?:[-*]\\s*)?\\**${re.escape(name)}:\\**\\s*(.+)$`, text);
  return ($.T(m) ? $.strip(m.group(1)) : "");
}

// --- risk tiers ---------------------------------------------------------------------------------
/** [(glob, tier, why)] from docs/aidlc/risk-tiers.md. */
export function tier_rows(repo) {
  let vals;
  const out = [];
  for (const r of $.iter(S.table_rows(S.read(os.path.join(repo, "docs", "aidlc", "risk-tiers.md")), "^`[^`]+`$"))) {
    vals = $.list($.values(r));
    if ($.len(vals) > 1 && $.isdigit($.strip($.at(vals, 1)))) {
      $.append(out, $.tuple([$.strip($.at(vals, 0), "` "), $.int($.strip($.at(vals, 1))), ($.len(vals) > 2 ? $.strip($.at(vals, 2)) : "")]));
    }
  }
  return out;
}

/** Highest tier whose glob matches the path; 2 when none matches (risk-tiers.md's rule). */
export function tier_of(path, rows) {
  const hits = $.arr(rows).filter(([g, t, _]) => $.T(fnmatch.fnmatch(path, g))).map(([g, t, _]) => $.tuple([t, g]));
  return (hits.length > 0 ? $.at($.max(hits), 0) : 2);
}

export function tier_reason(path, rows) {
  const hits = $.sorted($.arr(rows).filter(([g, t, w]) => $.T(fnmatch.fnmatch(path, g))).map(([g, t, w]) => $.tuple([t, g, w])), { reverse: true });
  return (hits.length > 0 ? `${$.str($.at($.at(hits, 0), 1))}: ${$.str($.at($.at(hits, 0), 2))}` : "no row: default Tier 2");
}

// --- git -----------------------------------------------------------------------------------------
/** Output of a git command, or "" when it fails (also when git is not installed). Names come unquoted: a quoted
 * `"docs/h\306\260.md"` would match no pattern. */
export function git(repo, ...args) {
  let p;
  try {
    p = subprocess.run(["git", "-C", repo, "-c", "core.quotePath=false", ...$.arr(args)], { capture_output: true, text: true, errors: "replace" });
  } catch ($$e) {
    if ($.is_error($$e, $.OSError)) {
      return "";
    } else {
      throw $$e;
    }
  }
  return ($.eq(p.returncode, 0) ? p.stdout : "");
}

export function is_git(repo) {
  return $.bool($.strip(git(repo, "rev-parse", "--git-dir")));
}

/** `base` when it names a commit here, else `origin/<base>` (a CI checkout and a fresh clone often have only that), else "". */
export function base_ref(repo, base) {
  return $.first($.tuple([base, `origin/${$.str(base)}`]), (r) => ($.T(base) && $.T(sha_of(repo, r))), (r) => r, "");
}

/** The ref to compare with, or stop. An unknown base makes every diff empty, and a check of an empty diff passes. */
export function need_base(repo, base) {
  const ref = base_ref(repo, base);
  if ($.T(base) && !$.T(ref) && $.T(sha_of(repo, "HEAD"))) {
    sys.exit(`cannot compare with '${$.str(base)}': no commit named ${$.str(base)} or origin/${$.str(base)} here. Fetch it, or pass --base <ref>`);
  }
  return ref;
}

/** Add the lines of a `git ... --numstat` output to out: {path: (added, removed)}. A renamed file counts under its new name. */
export function numstat(text, out) {
  let parts, a, d, p, old;
  for (const line of $.iter($.splitlines(text))) {
    parts = $.split(line, "\t");
    if ($.len(parts) === 3) {
      [a, d, p] = $.unpack(parts, 3);
      p = $.replace(re.sub(String.raw`\{[^{}]*=> ([^{}]*)\}`, String.raw`\1`, p), "//", "/");
      if ($.in_(" => ", p)) {
        p = $.at($.split(p, " => "), 1);
      }
      old = $.get(out, p, $.tuple([0, 0]));
      $.put(out, p, $.tuple([$.plus($.at(old, 0), ($.isdigit(a) ? $.int(a) : 0)), $.plus($.at(old, 1), ($.isdigit(d) ? $.int(d) : 0))]));
    }
  }
  return out;
}

/** {path: (added, removed)} of the work that is not committed yet, untracked files too, added to `out`. */
export function uncommitted(repo, out = null) {
  let f;
  out = numstat(git(repo, "diff", "--numstat", "HEAD"), (out == null ? $.dict() : out));
  for (const p of $.iter($.splitlines(git(repo, "ls-files", "--others", "--exclude-standard")))) {
    if ($.T(p) && !$.in_(p, out)) {
      try {
        const $$1 = $.open(os.path.join(repo, p), { encoding: "utf-8", errors: "replace" });
        f = $.enter($$1);
        try {
          $.put(out, p, $.tuple([$.sum($.arr(f).map((_) => 1)), 0]));
        } finally {
          $.exit($$1);
        }
      } catch ($$e) {
        if ($.is_error($$e, $.OSError)) {
          $.put(out, p, $.tuple([0, 0]));
        } else {
          throw $$e;
        }
      }
    }
  }
  return out;
}

/** {path: (added, removed)} for commits since the merge base with `base`, plus uncommitted and untracked files. */
export function changed(repo, base) {
  const ref = need_base(repo, base);
  return uncommitted(repo, ($.T(ref) ? numstat(git(repo, "diff", "--numstat", `${$.str(ref)}...HEAD`), $.dict()) : $.dict()));
}

export function is_code(path) {
  return !($.arr(NOT_CODE).some((g) => $.T(fnmatch.fnmatch(path, g))));
}

export function is_test(path) {
  return $.bool($.search(IS_TEST, path));
}

/** The top folders that hold tracked test files, the framework's own left out. */
export function test_folders(repo) {
  const tops = $.set($.splitlines(git(repo, "ls-files")).filter((p) => $.in_("/", p) && $.T(is_test(p)) && $.endswith(p, S.TEST_EXTS)).map((p) => $.at($.split(p, "/"), 0)));
  return $.sorted($.arr(tops).filter((t) => !$.in_(t, $.tuple(["aidlc", ".claude", "docs"])) && os.path.isdir(os.path.join(repo, t))));
}

/** (critical, left out) among the changed paths: files at [develop] critical_tier or above. The critical ones are
 * program source in any stack, and need a mutation score; the rest (config, migrations, infrastructure) are listed. */
export function critical_modules(repo, paths, cfg) {
  const [rows, floor] = [tier_rows(repo), $.at(settings(cfg), "critical_tier")];
  const top = $.sorted($.arr(paths).filter((p) => $.T(is_code(p)) && !$.T(is_test(p)) && $.ge(tier_of(p, rows), floor) && os.path.isfile(os.path.join(repo, p))));
  const crit = top.filter((p) => $.T($.search(SOURCE, p)) && !($.arr(NOT_MUTATED).some((g) => $.T(fnmatch.fnmatch(p, g)))));
  return $.tuple([crit, top.filter((p) => !$.in_(p, crit))]);
}

/** The check every change must pass: [commands] baseline, else lint, typecheck, test and build joined. Empty when
 * there is no baseline and no test command: without tests the rest proves little. */
export function baseline(cfg) {
  const c = $.or($.get($.or(cfg, () => $.dict()), "commands", $.dict()), () => $.dict());
  if ($.T($.get(c, "baseline"))) {
    return $.at(c, "baseline");
  }
  return ($.T($.get(c, "test")) ? $.join(" && ", $.arr($.tuple(["lint", "typecheck", "test", "build"])).filter((k) => $.T($.get(c, k))).map((k) => $.at(c, k))) : "");
}

/** Where G3 reads the human approval: "pull_request" (GitHub) or "record" (the signed review record, for one person or
 * another host). The stricter of this checkout and the base branch counts, so a change cannot loosen its own review.
 * Team mode always reads the pull request. */
export function review_source(repo, base, cfg) {
  if ($.T(cfg) && $.T($.get(cfg, "_repo_root")) && $.T(aidlc_config.team(cfg, base))) {
    return "pull_request";
  }
  const said = [$.get($.or($.get($.or(cfg, () => $.dict()), "review"), () => $.dict()), "source")];
  const text = ($.T(base) ? git(repo, "show", `${$.str(base)}:aidlc/config.toml`) : "");
  try {
    $.append(said, ($.T(text) ? $.get($.or($.get(tomllib.loads(text), "review"), () => $.dict()), "source") : null));
  } catch ($$e) {
    if ($.is_error($$e, $.ValueError, $.AttributeError)) {
      // nothing to do
    } else {
      throw $$e;
    }
  }
  return (said.some((s) => !$.in_(s, $.tuple([null, "", "record"]))) ? "pull_request" : "record");
}

/** The commit says a model wrote it: `Co-Authored-By: Claude ...`, or a `Model:` trailer that is not `none`. */
export function by_agent(commit) {
  return $.bool(re.search(String.raw`(?im)^Co-Authored-By:\s*Claude\b|^Model:\s*(?!none\b)\S`, $.at(commit, "body")));
}

/** [{sha, author, email, date, subject, body}] of `git log <what>`, oldest first. */
export function read_log(repo, ...what) {
  let f;
  const raw = git(repo, "log", "--reverse", "--format=%H%x1f%an%x1f%ae%x1f%aI%x1f%s%x1f%b%x1e", ...$.arr(what));
  const out = [];
  for (const rec of $.iter($.split(raw, "\u001e"))) {
    f = $.split($.strip(rec, "\n"), "\u001f");
    if ($.len(f) === 6) {
      $.append(out, $.dict({ sha: $.slice($.at(f, 0), null, 9), author: $.at(f, 1), email: $.at(f, 2), date: $.slice($.at(f, 3), null, 10), subject: $.at(f, 4), body: $.at(f, 5) }));
    }
  }
  return out;
}

/** The commits since the merge base with `base`, oldest first. */
export function commits(repo, base) {
  const ref = need_base(repo, base);
  return ($.T(ref) ? read_log(repo, `${$.str(ref)}..HEAD`) : []);
}

export function branch(repo) {
  return $.strip(git(repo, "rev-parse", "--abbrev-ref", "HEAD"));
}

export function in_worktree(repo) {
  return $.in_("/worktrees/", git(repo, "rev-parse", "--git-dir"));
}

// --- lanes: does the work belong to something a person approved? ----------------------------------
export const TASK_REF = re.compile(String.raw`(?<![\w/-])(\d{3})/(T-\d+)\b`);
export const DEF_REF = re.compile(String.raw`(?:(\d{3})/)?(DEF-\d+)\b`);
export function sha_of(repo, ref) {
  return $.strip(git(repo, "rev-parse", "-q", "--verify", `${$.str(ref)}^{commit}`));
}

/** (the refs the change is compared with, why it cannot be compared or ""). Both `base` and `origin/<base>` count as
 * merged, so a stale local branch blames nobody for work already merged. On the base branch itself, or when it was
 * just moved up to this commit, what is compared is what origin does not have yet. */
export function lane_range(repo, base, head = "HEAD") {
  let refs = $.arr($.tuple([base, `origin/${$.str(base)}`])).filter((r) => $.T(sha_of(repo, r)));
  if (!$.T(refs)) {
    return $.tuple([[], `no commit named ${$.str(base)} or origin/${$.str(base)}`]);
  }
  refs = $.or($.arr(refs).filter((r) => !$.eq(sha_of(repo, r), sha_of(repo, head))), () => refs);
  if (!$.strip(git(repo, "merge-base", head, ...$.arr(refs)))) {
    return $.tuple([[], (`${$.str(head)} and ${$.join(" and ", refs)} have no commit in common` + ($.strip(git(repo, "rev-parse", "--is-shallow-repository")) === "true" ? " (a shallow clone: fetch the whole history)" : ""))]);
  }
  return $.tuple([refs, ""]);
}

/** {"003": its folder} as the specs were at `ref`, unpacked under `tmp`. Folders are found by number, so a rename
 * does not hide what was already done. */
export function specs_at(repo, ref, cfg, tmp) {
  let p, tar;
  const rel = $.replace(os.path.relpath(os.path.realpath(aidlc_config.specs_root(cfg)), os.path.realpath(repo)), os.sep, "/");
  try {
    p = subprocess.run(["git", "-C", repo, "archive", ref, "--", rel], { capture_output: true });
    if ($.eq(p.returncode, 0)) {
      const $$2 = tarfile.open({ fileobj: io.BytesIO(p.stdout) });
      tar = $.enter($$2);
      try {
        tar.extractall(tmp, { filter: "data" });
      } finally {
        $.exit($$2);
      }
    }
  } catch ($$e) {
    if ($.is_error($$e, $.OSError, tarfile.TarError)) {
      // nothing to do
    } else {
      throw $$e;
    }
  }
  return by_number(os.path.join(tmp, rel));
}

export function by_number(root) {
  return $.dict($.arr(S.feature_folders(root)).map((F) => [$.slice(os.path.basename(F), null, 3), F]));
}

/** Why product code in no lane is refused rather than reported, or "" when it is only reported. */
export function lane_blocks(cfg) {
  if ($.at(settings(cfg), "lane") === "fail") {
    return "[develop] lane = \"fail\"";
  }
  const where = aidlc_config.strict(cfg);
  return ($.T(where) ? `strict mode is on in ${$.str(where)}` : "");
}

/** Is the task done? By the task list; for a fast-lane page, by its G3 row as written: an approval that strict mode does
 * not accept does not reopen the page for new work. */
export function finished(feature, tid) {
  if ($.T(is_fast(feature))) {
    return $.arr(S.gate_rows(feature)).some((r) => $.at(r, "gate") === "G3" && $.startswith($.at(r, "decision"), "approved"));
  }
  return $.arr(S.tasks(feature)).some((t) => $.eq($.at(t, "id"), tid) && $.at(t, "status") === "done");
}

/** The commit is a plain `git revert`: it names a commit and takes back exactly the lines that one changed. */
export function undoes(repo, sha, message) {
  function stat(c) {
    return $.dict($.splitlines(git(repo, "diff", "--numstat", "--no-renames", `${$.str(c)}^`, c)).map((x) => $.split(x, "\t")).filter((f) => $.len(f) === 3).map((f) => [$.at(f, 2), $.tuple($.slice(f, null, 2))]));
  }
  const m = re.search(String.raw`(?m)^This reverts commit ([0-9a-f]{7,40})\b`, message);
  const was = ($.T(m) ? stat(m.group(1)) : $.dict());
  return ($.bool(was) && $.eq(stat(sha), $.dict($.arr($.items(was)).map(([p, [a, d]]) => [p, $.tuple([d, a])]))));
}

// The branches a build may run ahead on: the same names the guard lets an agent push
export const WORK_BRANCH = re.compile(String.raw`(feature|feat|bugfix|fix|hotfix|chore|docs|refactor|test|perf|style|build|ci|spike)/[\w][\w./-]*`);
/** Why a commit message puts its code in no lane, or "". One good reference is enough. `before`: the features as
 * they were when the change began. `ahead`: a G2 that nobody has decided yet does not count against it. */
export function no_lane(message, features, before, ahead = false) {
  let closed, F, rows, early, now, then;
  const why = [];
  for (const line of $.iter(re.findall(String.raw`(?im)^Tasks?:\s*(.+)$`, message))) {
    for (const [nnn, tid] of $.iter($.findall(TASK_REF, line))) {
      F = $.get(features, nnn);
      if (!$.T(F)) {
        $.append(why, `there is no feature ${$.str(nnn)}`);
      } else if (!$.in_(tid, ($.T(is_fast(F)) ? [FAST_TASK] : $.arr(S.tasks(F)).map((t) => $.at(t, "id"))))) {
        $.append(why, `${$.str(nnn)}/${$.str(tid)} is not a task`);
      } else if ($.T(S.why_not((rows = S.gates(F)), "G2")) && !($.T(ahead) && !($.arr(rows).some((r) => $.at(r, "gate") === "G2" && $.startswith($.at(r, "decision"), "rejected"))))) {
        early = $.arr(rows).some((r) => $.at(r, "gate") === "G2" && $.eq($.at(r, "decision"), S.IN_ADVANCE));
        $.append(why, (`${os.path.basename(F)} has no approved G2` + (early ? " (given in advance, and strict mode is on)" : "")));
      } else if ($.in_(nnn, before) && $.T(finished($.at(before, nnn), tid))) {
        $.append(why, `${$.str(nnn)}/${$.str(tid)} was already done before this change`);
      } else {
        return "";
      }
    }
  }
  for (const line of $.iter(re.findall(String.raw`(?im)^Fixes:\s*(.+)$`, message))) {
    for (const [nnn, did] of $.iter($.findall(DEF_REF, line))) {
      closed = function (where) {
        return $.arr($.items(where)).filter(([k, F]) => $.in_(nnn, $.tuple(["", k]))).flatMap(([k, F]) => $.arr(S.defects(F)).filter((d) => $.eq($.at(d, "id"), did)).map((d) => $.at(d, "status") === "closed"));
      };
      [now, then] = [closed(features), closed(before)];
      if (!$.T(now)) {
        $.append(why, `${$.str(did)} is not logged`);
      } else if ($.all(now) && $.T(then) && $.all(then)) {
        $.append(why, `${$.str(did)} was already closed before this change`);
      } else {
        return "";
      }
    }
  }
  return ($.join("; ", $.fromkeys(why)) || "names no task or defect (`Task: NNN/T-nnn` or `Fixes: DEF-nnnn`)");
}

/** [(feature number or "", T-nnn or DEF-nnnn)] in the trailers of a commit message. */
export function trailers(message) {
  return $.arr($.tuple([$.tuple(["Tasks?", TASK_REF]), $.tuple(["Fixes", DEF_REF])])).flatMap(([key, ref]) => re.findall(`(?im)^${$.str(key)}:\\s*(.+)$`, message).flatMap((line) => $.list($.findall(ref, line))));
}

/** The commit work is judged from: `[develop] lane_since`, else the one that brought aidlc/config.toml. Earlier commits
 * could not name a lane. "" when neither is known. */
export function adopted(repo, cfg) {
  const since = $.str($.or($.get(settings(cfg), "lane_since"), () => ""));
  return (since ? sha_of(repo, since) : since_adoption(repo));
}

/** For each (sha, message): "" or "001/T-014 was already done", when every task it names was finished just before it.
 * One git process reads the few files that say so, for all commits together. */
export function done_before(repo, cfg, features, commits_, tmp) {
  let sha, tid, text, named, n, _, name, p, data, at, end, head, late, texts, F, rel, f;
  let [root, asks, refs] = [$.strip($.at($.at(cfg, "specs"), "root"), "/"), [], []];
  for (const [sha, message] of $.iter(commits_)) {
    named = re.findall(String.raw`(?im)^Tasks?:\s*(.+)$`, message).flatMap((ln) => $.findall(TASK_REF, ln).filter(([n, t]) => $.in_(n, features)).map(([n, t]) => $.tuple([n, t])));
    $.append(refs, named);
    for ([n, _] of $.iter(named)) {
      name = os.path.basename($.at(features, n));
      asks = $.iadd(asks, $.arr($.tuple(["construction/tasks.md", "gates.md", "change.md"])).map((rel) => $.tuple([sha, n, name, rel])));
    }
  }
  const blobs = $.dict();
  if (asks.length > 0) {
    p = subprocess.run(["git", "-C", repo, "cat-file", "--batch"], { capture_output: true, input: $.encode($.join("", asks.map(([s, _, name, rel]) => `${$.str(s)}^:${root}/${$.str(name)}/${$.str(rel)}\n`))) });
    [data, at] = [p.stdout, 0];
    for (const ask of $.iter(asks)) {
      end = $.find(data, $.bytes("\n"), at);
      head = $.split($.slice(data, at, end));
      at = $.plus(end, 1);
      if ($.len(head) === 3 && $.eq($.at(head, 1), $.bytes("blob"))) {
        $.put(blobs, ask, $.slice(data, at, $.plus(at, $.int($.at(head, 2)))));
        at = $.iadd(at, $.plus($.int($.at(head, 2)), 1));
      }
    }
  }
  const [known, out] = [$.dict(), []];
  for ([[sha, _], named] of $.iter($.zip(commits_, refs))) {
    late = [];
    for ([n, tid] of $.iter(named)) {
      texts = $.tuple($.arr($.tuple(["construction/tasks.md", "gates.md", "change.md"])).map((rel) => $.get(blobs, $.tuple([sha, n, os.path.basename($.at(features, n)), rel]))));
      if (!$.in_($.tuple([n, tid, texts]), known)) {
        F = os.path.join(tmp, $.str($.len(known)), os.path.basename($.at(features, n)));
        os.makedirs(os.path.join(F, "construction"));
        for ([rel, text] of $.iter($.zip($.tuple(["construction/tasks.md", "gates.md", "change.md"]), texts))) {
          if (text != null) {
            const $$3 = $.open(os.path.join(F, rel), "wb");
            f = $.enter($$3);
            try {
              f.write(text);
            } finally {
              $.exit($$3);
            }
          }
        }
        $.put(known, $.tuple([n, tid, texts]), finished(F, tid));
      }
      $.append(late, ($.T($.at(known, $.tuple([n, tid, texts]))) ? `${$.str(n)}/${$.str(tid)}` : ""));
    }
    $.append(out, (late.length > 0 && $.all(late) ? `${$.join(", ", late)} was already done` : ""));
  }
  return out;
}

/** [{sha, subject, lines, tier, why, late, names}] for each commit since `base` with product code; `why` is "" inside a
 * lane, and `names` holds the (feature, task or defect) pairs its message names, ("", "DEF-0004") without a feature.
 * Empty when there is nothing to compare with: ask lane_range() first when that matters.
 * `history`: every commit since the framework came in, merged or not. There is no one change to date from, so a commit
 * that names a task finished just before it is not judged: `late` says so. It is a follow-up, or new work under an old name. */
export function lanes(repo, base, cfg, head = "HEAD", history = false) {
  let late, sha, subject, message, stat, code, f, then, there, before, here, features, out, fine, row;
  const refs = ($.T(history) ? [adopted(repo, cfg)] : $.at(lane_range(repo, base, head), 0));
  if (!$.any(refs)) {
    return [];
  }
  const [rows, found] = [tier_rows(repo), []];
  const raw = git(repo, "log", "--reverse", "--no-merges", "--no-renames", "--numstat", "--format=%x1e%H%x1f%s%x1f%B%x1f", head, "--not", ...$.arr(refs));
  for (const rec of $.iter($.slice($.split(raw, "\u001e"), 1))) {
    [sha, subject, message, stat] = $.unpack($.split(rec, "\u001f", 3), 4);
    code = $.dict();
    for (const line of $.iter($.splitlines(stat))) {
      f = $.split(line, "\t");
      if ($.len(f) === 3 && $.T(is_code($.at(f, 2))) && !$.T(is_test($.at(f, 2))) && $.ge(tier_of($.at(f, 2), rows), 2)) {
        $.put(code, $.at(f, 2), $.sum($.arr($.slice(f, null, 2)).filter((n) => $.isdigit(n)).map((n) => $.int(n))));
      }
    }
    if ($.T(code)) {
      $.append(found, $.tuple([sha, subject, message, code]));
    }
  }
  if (!(found.length > 0)) {
    return [];
  }
  // Where the change began: the parent of its first commit that is not merged. The merge base moves when main is merged in.
  const first = $.split(git(repo, "rev-list", "--reverse", "--topo-order", head, "--not", ...$.arr(refs)));
  const start = (first.length > 0 ? sha_of(repo, `${$.str($.at(first, 0))}^`) : "");
  const $$4 = tempfile.TemporaryDirectory();
  then = $.enter($$4);
  try {
    const $$5 = tempfile.TemporaryDirectory();
    there = $.enter($$5);
    try {
      before = ($.T(start) && !$.T(history) ? specs_at(repo, start, cfg, then) : $.dict());
      here = $.eq(sha_of(repo, head), sha_of(repo, "HEAD"));
      features = (here ? by_number(aidlc_config.specs_root(cfg)) : specs_at(repo, head, cfg, there));
      out = found.map(([sha, subject, message, code]) => $.dict({
        sha: $.slice(sha, null, 9), subject: subject, lines: $.sum($.values(code)), tier: $.max($.arr(code).map((p) => tier_of(p, rows))), late: "", names: trailers(message),
        why: ($.T(undoes(repo, sha, message)) ? "" : no_lane(message, features, before)),
      }));
      if ($.T(history)) {
        fine = $.arr($.zip(out, found)).filter(([row, [sha, , message, _]]) => !$.T($.at(row, "why"))).map(([row, [sha, , message, _]]) => $.tuple([row, sha, message]));
        for ([row, late] of $.iter($.zip(fine.map((x) => $.at(x, 0)), done_before(repo, cfg, features, fine.map((x) => $.slice(x, 1)), then)))) {
          $.put(row, "late", late);
        }
      }
      return out;
    } finally {
      $.exit($$5);
    }
  } finally {
    $.exit($$4);
  }
}

/** (why, tier) for the commit about to be made: the product code that is staged, and why `message` puts it in no lane.
 * ("", 0) when there is no product code or it is in a lane. lane_check.mjs asks the same of commits already made, and also
 * sees what this cannot: an amended message whose code was staged before. */
export function lane_of_staged(repo, cfg, message) {
  let tmp, why;
  const rows = tier_rows(repo);
  const code = $.splitlines(git(repo, "diff", "--cached", "--name-only", "--no-renames", "--relative")).filter((p) => $.T(p) && $.T(is_code(p)) && !$.T(is_test(p)) && $.ge(tier_of(p, rows), 2));
  if (!(code.length > 0) || $.T(re.search(String.raw`(?m)^This reverts commit [0-9a-f]{7,40}\b`, message))) {
    // lane_check.mjs proves the revert
    return $.tuple(["", 0]);
  }
  const [refs, _] = $.unpack(lane_range(repo, $.get($.get(cfg, "project", $.dict()), "default_branch", "main")), 2);
  const first = ($.T(refs) ? $.split(git(repo, "rev-list", "--reverse", "--topo-order", "HEAD", "--not", ...$.arr(refs))) : []);
  const start = (first.length > 0 ? sha_of(repo, `${$.str($.at(first, 0))}^`) : sha_of(repo, "HEAD"));
  const $$6 = tempfile.TemporaryDirectory();
  tmp = $.enter($$6);
  try {
    why = no_lane(message, by_number(aidlc_config.specs_root(cfg)), ($.T(start) ? specs_at(repo, start, cfg, tmp) : $.dict()));
  } finally {
    $.exit($$6);
  }
  return $.tuple([why, ($.T(why) ? $.max(code.map((p) => tier_of(p, rows))) : 0)]);
}

/** True when the staged commit may be made before its G2: the message says `Built-ahead:`, the branch is a work branch
 * and nothing else is wrong. The commit stays in no lane for lane_check.mjs and the merge until G2 is approved. */
export function built_ahead(repo, cfg, message) {
  let tmp, start;
  const branch_now = branch(repo);
  if (!$.T(re.search(String.raw`(?im)^Built-ahead:[ \t]*\S`, message)) || !$.T($.fullmatch(WORK_BRANCH, branch_now)) || $.eq(branch_now, $.get($.get(cfg, "project", $.dict()), "default_branch", "main"))) {
    return false;
  }
  const $$7 = tempfile.TemporaryDirectory();
  tmp = $.enter($$7);
  try {
    start = sha_of(repo, "HEAD");
    return !$.T(no_lane(message, by_number(aidlc_config.specs_root(cfg)), ($.T(start) ? specs_at(repo, start, cfg, tmp) : $.dict()), true));
  } finally {
    $.exit($$7);
  }
}

/** One sentence about commits already on the default branch that are in no lane, or "". The check of a branch stops
 * seeing them the moment they are merged, and unreviewed code does not get reviewed by being merged. */
export function merged_summary(cfg) {
  const [repo, base] = [$.get(cfg, "_repo_root", "."), $.get($.get(cfg, "project", $.dict()), "default_branch", "main")];
  if (!$.T(is_git(repo)) || !$.T(sha_of(repo, base))) {
    return "";
  }
  const rows = lanes(repo, base, cfg, base, true);
  const size = (rs) => `${$.str($.sum($.arr(rs).map((r) => $.at(r, "lines"))))} lines, ${$.str($.sum($.arr(rs).map((r) => $.ge($.at(r, "tier"), 3))))} touching Tier 3`;
  const [bad, late] = [$.arr(rows).filter((r) => $.T($.at(r, "why"))), $.arr(rows).filter((r) => $.T($.at(r, "late")))];
  const said = $.plus((bad.length > 0 ? [`${$.str($.len(bad))} in no lane (${$.str(size(bad))})`] : []), (late.length > 0 ? [`${$.str($.len(late))} filed under a task that was already done, so follow-ups or new work under an old name (${$.str(size(late))})`] : []));
  return (said.length > 0 ? `of ${$.str($.len(rows))} commit(s) with product code since the framework came in, ${$.join(" and ", said)}: \`lane_check.mjs --merged\` lists them` : "");
}

/** One sentence about this branch's commits that are in no lane, or about why that could not be checked; "" when all
 * is well. With no git at all it speaks up only when the owner made the check block. */
export function lane_summary(cfg) {
  const [repo, base] = [$.get(cfg, "_repo_root", "."), $.get($.get(cfg, "project", $.dict()), "default_branch", "main")];
  if (!$.T(is_git(repo))) {
    return ($.T(lane_blocks(cfg)) ? "lanes not checked: git is not installed, or this is not a repository" : "");
  }
  if (!$.T(sha_of(repo, "HEAD"))) {
    return "";
  }
  const problem = $.at(lane_range(repo, base), 1);
  if ($.T(problem)) {
    return `lanes not checked: ${$.str(problem)}`;
  }
  const rows = lanes(repo, base, cfg);
  const bad = $.arr(rows).filter((r) => $.T($.at(r, "why")));
  return (bad.length > 0 ? `${$.str($.len(bad))} of ${$.str($.len(rows))} commit(s) with product code are in no lane (${$.str($.sum(bad.map((r) => $.at(r, "lines"))))} lines, ${$.str($.sum(bad.map((r) => $.ge($.at(r, "tier"), 3))))} touching Tier 3): \`lane_check.mjs\` lists them (R1, R12)` : "");
}

// --- what the history says was built ---------------------------------------------------------------
/** Is this file, marked `create` in `doc`, the spec being built? True, False (it was there, or is not this feature's), or
 * the reason why it cannot be said. True: this feature's own commit added it since the unit's G2, or after the commit that
 * brought `doc`, or nobody committed it yet. A feature built before its G2 created its own files all the same; that the
 * spec came late is what "Decided before the build (R1)" reports. */
export function built_since_g2(repo, F, unit, path, doc = null) {
  const g2 = $.arr(S.gate_rows(F)).filter((r) => $.at(r, "gate") === "G2" && $.startswith($.at(r, "decision"), "approved") && $.in_(unit, $.or(S.ids("uow", $.get(r, "scope", "")), () => [unit])));
  if (!$.T(is_git(repo))) {
    return false;
  }
  const added = $.strip(git(repo, "log", "-1", "--no-renames", "--diff-filter=A", "--format=%H%x1f%as%x1f%B", "--", path));
  if ($.strip(git(repo, "rev-parse", "--is-shallow-repository")) === "true" || (!added && $.strip(git(repo, "check-ignore", path)))) {
    return "git cannot tell since when (a shallow clone, or the file is ignored)";
  }
  if (!added) {
    return $.bool(g2);
  }
  const [sha, date, message] = $.unpack($.split(added, "\u001f", 2), 3);
  if (!$.T(re.search(`(?im)^Tasks?:.*\\b${$.str($.slice(os.path.basename(os.path.normpath(F)), null, 3))}/T-\\d+`, message))) {
    return false;
  }
  const wrote = ($.T(doc) ? $.strip(git(repo, "log", "-1", "--no-renames", "--diff-filter=A", "--format=%H", "--", os.path.relpath(os.path.realpath(doc), os.path.realpath(repo)))) : "");
  if ((g2.length > 0 && $.ge(date, $.get($.at(g2, 0), "date", ""))) || (wrote && wrote !== sha && $.strip(git(repo, "merge-base", wrote, sha)) === wrote)) {
    return true;
  }
  return `this feature's own commit ${$.str($.slice(sha, null, 9))} added it, before this document was written or approved`;
}

/** {"012": [{sha, date}]}, oldest first: commits with product code that name a task of the feature, or that change the
 * folder of that one feature together with the code. A feature built in one go often has no task list and no gate, so
 * its documents alone say "not started". */
export const landed = $.cached((repo, specs_rel, since = "", head = "HEAD") => {
  let sha, date, message, files, named, folders, n;
  const [rows, out] = [tier_rows(repo), $.dict()];
  const raw = git(repo, "log", "--reverse", "--no-merges", "--no-renames", "--name-only", "--format=%x1e%h%x1f%as%x1f%B%x1f", head, ...$.arr(($.T(since) ? ["--not", since] : [])));
  for (const rec of $.iter($.slice($.split(raw, "\u001e"), 1))) {
    [sha, date, message, files] = $.unpack($.split(rec, "\u001f", 3), 4);
    files = $.split(files);
    if (!($.arr(files).some((p) => $.T(is_code(p)) && !$.T(is_test(p)) && $.ge(tier_of(p, rows), 2)))) {
      continue;
    }
    named = $.set(re.findall(String.raw`(?im)^Tasks?:\s*(.+)$`, message).flatMap((ln) => $.findall(TASK_REF, ln).map(([n, _]) => n)));
    folders = $.set($.arr(files).flatMap((p) => [re.match((re.escape(specs_rel) + String.raw`/(\d{3})-`), p)].filter((m) => $.T(m)).map((m) => m.group(1))));
    for (n of $.iter($.or(named, () => ($.len(folders) === 1 ? folders : $.tuple([]))))) {
      $.append($.setdefault(out, n, []), $.dict({ sha: sha, date: date }));
    }
  }
  return out;
});

export const since_adoption = $.cached((repo) => {
  return $.at($.or($.split(git(repo, "log", "--diff-filter=A", "--format=%H", "--", "aidlc/config.toml")), () => [""]), -1);
});

/** The commits that already hold this feature's code. */
export function built(feature, cfg) {
  const repo = $.get(cfg, "_repo_root", ".");
  return ($.T(is_git(repo)) ? $.get(landed(repo, $.strip($.at($.at(cfg, "specs"), "root"), "/"), since_adoption(repo)), $.slice(os.path.basename(os.path.normpath(feature)), null, 3), []) : []);
}

/** Why the feature counts as built before Spec Freeze (R1), or "": from its documents, else from its commits. */
export function built_early(feature, cfg) {
  const said = S.built_before_freeze(feature, $.at($.at(cfg, "specs"), "gate_log"));
  const done = built(feature, cfg);
  if ($.T(said) || !$.T(done) || $.T(is_fast(feature))) {
    return said;
  }
  const g2 = $.arr(S.gates(feature, $.at($.at(cfg, "specs"), "gate_log"))).filter((r) => $.at(r, "gate") === "G2" && $.startswith($.at(r, "decision"), "approved"));
  if (!(g2.length > 0)) {
    return `no G2 approval, and its code is in ${$.str($.len(done))} commit(s)`;
  }
  return ($.lt($.at($.at(done, 0), "date"), $.get($.at(g2, 0), "date", "")) ? `G2 on ${$.str($.at($.at(g2, 0), "date"))}, first code on ${$.str($.at($.at(done, 0), "date"))}` : "");
}

// --- the change that belongs to one ticket ----------------------------------------------------------
export const ANY_REF = re.compile(String.raw`(?<![\w/-])(?:(\d{3})/)?(T-\d+|DEF-\d+)\b`);
/** [(feature number or "", T-nnn or DEF-nnnn)] in the `Task:` and `Fixes:` trailers of a commit. */
export function named(commit) {
  const message = $.plus($.plus($.at(commit, "subject"), "\n"), $.at(commit, "body"));
  return re.findall(String.raw`(?im)^(?:Tasks?|Fixes):\s*(.+)$`, message).flatMap((line) => $.list($.findall(ANY_REF, line)));
}

/** What has to be reviewed for one ticket: {"files": {path: (added, removed)}, "commits": [...], "others": {ref: count}, "merged": bool,
 * "how": text}.
 *
 * A branch that holds one ticket is that ticket's change, uncommitted work included. A feature branch often holds one
 * commit per task, and then only the commits that name this ticket count. Once they are merged the branch differs from
 * its base in nothing, so they are looked up in the history. "how" is "" when nothing was found: that is no pass. */
export function ticket_change(repo, base, feature, tid, cfg) {
  let c, n, t, key, files, old;
  const [num, ref] = [$.slice(os.path.basename(os.path.normpath(feature)), null, 3), need_base(repo, base)];
  const mine = (c) => $.arr(named(c)).some(([n, t]) => $.eq(t, tid) && $.in_(n, $.tuple(["", num])));
  const here = ($.T(ref) ? read_log(repo, `${$.str(ref)}..HEAD`) : []);
  const others = $.dict();
  for (c of $.iter(here)) {
    for ([n, t] of $.iter((!$.T(mine(c)) ? $.fromkeys(named(c)) : $.tuple([])))) {
      key = ($.T(n) ? `${$.str(n)}/${$.str(t)}` : t);
      $.put(others, key, $.plus($.get(others, key, 0), 1));
    }
  }
  const since = adopted(repo, cfg);
  const history = $.arr(read_log(repo, "--no-merges", "--fixed-strings", `--grep=${$.str(num)}/${$.str(tid)}`, "HEAD", ...$.arr(($.T(since) ? ["--not", since] : [])))).filter((c) => $.T(mine(c)));
  const own = $.arr(here).filter((c) => $.T(mine(c)));
  const seen = $.set(history.map((c) => $.at(c, "sha")));
  const ours = $.plus(history, own.filter((c) => !$.in_($.at(c, "sha"), seen)));
  const left = (ours.length > 0 && $.T(finished(feature, tid)) ? $.dict() : uncommitted(repo));
  if ($.T(here) && !$.T(others) && (own.length > 0 || !(ours.length > 0))) {
    files = changed(repo, base);
    return $.dict({ files: files, commits: here, others: $.dict(), merged: false, how: ($.T(files) ? `the branch against ${$.str(ref)}` : "") });
  }
  files = $.dict();
  for (c of $.iter(ours)) {
    numstat(git(repo, "show", "--numstat", "--format=", $.at(c, "sha")), files);
  }
  const uncommitted_too = ($.T(left) && ours.length > 0 ? " and the uncommitted work" : "");
  for (const [p, [a, d]] of $.iter($.items(left))) {
    old = $.get(files, p, $.tuple([0, 0]));
    $.put(files, p, $.tuple([$.plus($.at(old, 0), a), $.plus($.at(old, 1), d)]));
  }
  const how = (!$.T(files) ? "" : (!(ours.length > 0) ? "the uncommitted work" : `${$.str($.len(ours))} commit(s) that name ${$.str(num)}/${$.str(tid)}${(own.length > 0 ? "" : ($.T(ref) ? `, already on ${$.str(ref)}` : ""))}${uncommitted_too}`));
  return $.dict({ files: files, commits: ours, others: others, merged: $.bool($.and(ours, () => !(own.length > 0))), how: how });
}

export function nothing_to_review(feature, tid, base) {
  return `nothing to check for ${$.str($.slice(os.path.basename(os.path.normpath(feature)), null, 3))}/${$.str(tid)}: no commit since ${$.str(base)} names it, nor does an earlier one, and no work is uncommitted. An empty change proves nothing: commit the work with \`Task: NNN/T-nnn\`, or pass the --base it started from`;
}

// --- tickets and plans ---------------------------------------------------------------------------
export function construction(feature, ...parts) {
  return os.path.join(feature, "construction", ...$.arr(parts));
}

export const FAST_TASK = "T-001";  // a fast-lane page is one task
/** The fast lane's only document. A folder that has it is in the fast lane. */
export function change_path(feature) {
  return os.path.join(feature, "change.md");
}

export function is_fast(feature) {
  return os.path.isfile(change_path(feature));
}

export function ticket_path(feature, tid) {
  if (tid === FAST_TASK && $.T(is_fast(feature))) {
    // the page is its own ticket: same sections, same readers
    return change_path(feature);
  }
  return construction(feature, "tickets", `${$.str(tid)}.md`);
}

export function plan_path(feature, tid) {
  return construction(feature, "plans", `${$.str(tid)}.md`);
}

export function evidence_path(feature, tid, kind) {
  return construction(feature, "evidence", `${$.str(tid)}-${$.str(kind)}.json`);
}

// The first cell of a Files row: one path, with or without an extension (`Dockerfile`, `app/(shop)/[id]/page.tsx`).
export const FILE_CELL = "(?i)^(?!`?(?:none|n/a|tbd|[-.]+)`?$)`?[\\w./@()\\[\\]{}$+~-]+`?$";
/** {path: action} from a `| File | Action | ... |` table. */
export function files_table(body) {
  const out = $.dict();
  for (const r of $.iter(S.table_rows($.or(body, () => ""), FILE_CELL))) {
    $.put(out, $.strip($.get(r, "file", ""), "` "), $.lower($.strip($.get(r, "action", ""))));
  }
  return out;
}

/** {id, path, text, status, criteria: {US-n.m: {text, level, tcs}}, files, tier, flag, rollback, data} or None. */
export function ticket(feature, tid) {
  let cid;
  const path = ticket_path(feature, tid);
  if (!os.path.isfile(path)) {
    return null;
  }
  const raw = S.read(path);
  const text = re.sub("(?s)<!--.*?-->", "", raw);  // template guidance and examples are not content
  const crit = $.dict();
  for (const r of $.iter(S.table_rows($.or(h2(text, "Acceptance criteria"), () => ""), String.raw`^(\d+/)?US-\d+\.\d+$`))) {
    cid = $.at($.split($.get(r, "id", ""), "/"), -1);
    $.put(crit, cid, $.dict({
      text: $.get(r, "given / when / then", $.get(r, "criterion", "")), level: $.lower($.get(r, "level", "")),
      tcs: S.ids("tc", $.get(r, "test cases", "")),
    }));
  }
  const tier = re.search(String.raw`(?i)\bTier:?\s*([123])\b`, $.or(h2(text, "Risk tier"), () => ""));
  const data = [];
  for (const r of $.iter(S.table_rows($.or(h2(text, "Data touched"), () => ""), "(?i)^(?!data$)(?!:?-+:?$).+"))) {
    if ($.strip($.get(r, "data", ""), "- ") || $.T($.get(r, "class", ""))) {
      $.append(data, $.dict({ data: $.get(r, "data", ""), access: $.lower($.get(r, "access", "")), class: $.lower($.get(r, "class", "")) }));
    }
  }
  return $.dict({
    id: tid, path: path, text: raw, status: ($.T(field(text, "Status")) ? $.lower($.at($.split(field(text, "Status"), " "), 0)) : ""),
    unit: $.at($.or(S.ids("uow", field(text, "Unit")), () => [""]), 0),
    criteria: crit, files: files_table(h2(text, "Files")), tier: ($.T(tier) ? $.int(tier.group(1)) : null),
    flag: field($.or(h2(text, "Flag"), () => ""), "Flag"), rollback: $.or(h2(text, "Rollback"), () => ""), data: data,
  });
}

/** (name, date) of the `Approved by: <name> on <YYYY-MM-DD>` line, or (None, None). */
export function approval(text) {
  const m = $.search(APPROVAL, $.or(text, () => ""));
  return ($.T(m) ? $.tuple([$.strip(m.group("name")), m.group("date")]) : $.tuple([null, null]));
}

export function is_ai(name) {
  return $.bool($.match(AI_NAMES, $.strip($.or(name, () => ""))));
}

export function today() {
  return datetime.date.today().isoformat();
}

/** The T-nnn named in a gate scope ('T-003, PR #42'), else the single in-progress task, else None. */
export function task_from_scope(feature, scope) {
  if ($.T(is_fast(feature))) {
    return FAST_TASK;
  }
  const m = re.search(String.raw`\bT-\d+\b`, $.or(scope, () => ""));
  if ($.T(m)) {
    return m.group(0);
  }
  const doing = $.arr(S.tasks(feature)).filter((t) => $.at(t, "status") === "in-progress").map((t) => $.at(t, "id"));
  return ($.len(doing) === 1 ? $.at(doing, 0) : null);
}
