#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-code-review/scripts/diff_guard.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
const { argparse, re, subprocess, sys } = $.std;
/*Scan a git change for common problems before review or PR.

Usage: diff_guard.mjs [--repo PATH] [--base REF] [--commits SHA ...]
  without --base: uncommitted changes (staged + unstaged) plus untracked files
  with --base:    commits since the merge base with REF (git diff REF...HEAD) plus uncommitted changes
  with --commits: what each of these commits added, e.g. a ticket that is already merged
Exit 1 on blockers (secrets, private keys, conflict markers, committed .env). It says so when there was nothing to scan. */

export const SECRETS = [
  $.tuple([re.compile("AKIA[0-9A-Z]{16}"), "AWS access key id"]),
  $.tuple([re.compile("-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"), "private key"]),
  $.tuple([re.compile("gh[pousr]_[A-Za-z0-9]{30,}"), "GitHub token"]),
  $.tuple([re.compile("xox[baprs]-[A-Za-z0-9-]{10,}"), "Slack token"]),
  $.tuple([re.compile("sk-[A-Za-z0-9]{32,}"), "API secret key"]),
  $.tuple([re.compile(String.raw`(?i)\b(api[_-]?key|secret|passwd|password|token)\b\s*[:=]\s*['\"][^'\"\s$%{<]{8,}['\"]`), "hard-coded credential"]),
];
export const DEBUG = [
  $.tuple([re.compile(String.raw`\bconsole\.(log|debug)\(`), "console.log"]),
  $.tuple([re.compile(String.raw`\bdebugger\b\s*;?`), "debugger statement"]),
  $.tuple([re.compile(String.raw`\b(import pdb|pdb\.set_trace\(|breakpoint\(\))`), "python debugger"]),
  $.tuple([re.compile(String.raw`System\.out\.print`), "System.out.print"]),
  $.tuple([re.compile(String.raw`\bbinding\.pry\b`), "binding.pry"]),
];
export const TODO = re.compile(String.raw`\b(TODO|FIXME|HACK|XXX)\b(?!.*\bT-\w+)`);
export const CONFLICT = re.compile("^(<<<<<<< |>>>>>>> |=======$)");
export const SRC = $.tuple([".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".kt", ".go", ".rb", ".cs", ".php", ".rs", ".swift"]);
export const IS_TEST = re.compile(String.raw`(^|/)(tests?|__tests__|spec|specs)/|[._-](test|spec)\.|_test\.|Test\.java$|Tests?\.cs$`);
export function git(repo, ...args) {
  const r = subprocess.run(["git", "-C", repo, ...$.arr(args)], { capture_output: true, text: true });
  if (!$.eq(r.returncode, 0)) {
    sys.exit(`git ${$.join(" ", args)} failed: ${$.strip(r.stderr)}`);
  }
  return r.stdout;
}

export function* added_lines(diff) {
  let m;
  let [f, ln] = [null, 0];
  for (const line of $.iter($.split(diff, "\n"))) {
    if ($.startswith(line, "+++ ")) {
      f = ($.startswith(line, "+++ b/") ? $.slice(line, 6) : null);
    } else if ($.startswith(line, "@@")) {
      m = re.search(String.raw`\+(\d+)`, line);
      ln = ($.T(m) ? $.minus($.int(m.group(1)), 1) : 0);
    } else if ($.startswith(line, "+") && !$.startswith(line, "+++")) {
      ln = $.iadd(ln, 1);
      if ($.T(f)) {
        yield $.tuple([f, ln, $.slice(line, 1)]);
      }
    } else if (!$.startswith(line, "-") && !$.startswith(line, "\\")) {
      ln = $.iadd(ln, 1);
    }
  }
}

export function main() {
  let known, ref, c, key, n;
  const ap = argparse.ArgumentParser();
  ap.add_argument("--repo", { default: "." });
  ap.add_argument("--base");
  ap.add_argument("--commits", { nargs: "*", default: [] });
  const a = ap.parse_args();
  git(a.repo, "rev-parse", "--is-inside-work-tree");
  if ($.T(a.base)) {
    known = (r) => $.eq(subprocess.run(["git", "-C", a.repo, "rev-parse", "-q", "--verify", $.plus(r, "^{commit}")], { capture_output: true }).returncode, 0);
    ref = $.first($.tuple([a.base, $.plus("origin/", a.base)]), (r) => ($.T(known(r))), (r) => r, "");
    if (!$.T(ref)) {
      sys.exit(`cannot compare with '${$.str(a.base)}': no commit named ${$.str(a.base)} or origin/${$.str(a.base)} here. Fetch it, or pass --base <ref>`);
    }
    a.base = ref;
  }
  let [changed, items] = [$.set(), []];
  const diffs = $.plus([git(a.repo, "diff", "HEAD", "--unified=0")], $.arr(a.commits).map((c) => git(a.repo, "show", "--format=", "--unified=0", c)));
  if ($.T(a.base)) {
    $.append(diffs, git(a.repo, "diff", `${$.str(a.base)}...HEAD`, "--unified=0"));
  }
  for (const d of $.iter(diffs)) {
    items = $.iadd(items, $.list(added_lines(d)));
  }
  for (const f of $.iter($.split(git(a.repo, "ls-files", "--others", "--exclude-standard"), "\n"))) {
    if ($.strip(f)) {
      try {
        for (const [i, l] of $.iter($.enumerate($.split($.open(`${$.str(a.repo)}/${$.str(f)}`, { encoding: "utf-8", errors: "ignore" }).read(), "\n"), 1))) {
          $.append(items, $.tuple([f, i, l]));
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
  let names = $.plus($.split(git(a.repo, "diff", "HEAD", "--name-only"), "\n"), $.split(git(a.repo, "ls-files", "--others", "--exclude-standard"), "\n"));
  if ($.T(a.base)) {
    names = $.iadd(names, $.split(git(a.repo, "diff", `${$.str(a.base)}...HEAD`, "--name-only"), "\n"));
  }
  for (c of $.iter(a.commits)) {
    names = $.iadd(names, $.split(git(a.repo, "show", "--format=", "--name-only", c), "\n"));
  }
  changed = $.set(names.filter((n) => $.strip(n)));
  const [blockers, warns, seen] = [[], [], $.set()];
  for (const [f, ln, text] of $.iter(items)) {
    key = $.tuple([f, ln, text]);
    if ($.in_(key, seen)) {
      continue;
    }
    $.add(seen, key);
    if ($.T($.match(CONFLICT, text))) {
      $.append(blockers, `${$.str(f)}:${$.str(ln)} merge conflict marker`);
    }
    for (const [rx, label] of $.iter(SECRETS)) {
      if ($.T($.search(rx, text))) {
        $.append(blockers, `${$.str(f)}:${$.str(ln)} possible ${$.str(label)}`);
      }
    }
    if (!$.T($.search(IS_TEST, f)) && $.endswith(f, SRC)) {
      for (const [rx, label] of $.iter(DEBUG)) {
        if ($.T($.search(rx, text))) {
          $.append(warns, `${$.str(f)}:${$.str(ln)} debug leftover (${$.str(label)})`);
        }
      }
    }
    if ($.T($.search(TODO, text))) {
      $.append(warns, `${$.str(f)}:${$.str(ln)} TODO/FIXME without a task ID, use TODO(T-xxx)`);
    }
  }
  for (n of $.iter(changed)) {
    if ($.T(re.search(String.raw`(^|/)\.env(\.|$)`, n)) && !$.endswith(n, $.tuple([".example", ".sample", ".template"]))) {
      $.append(blockers, `${$.str(n)} environment file in the change`);
    }
  }
  const src = $.arr(changed).filter((n) => $.endswith(n, SRC) && !$.T($.search(IS_TEST, n)));
  const tests = $.arr(changed).filter((n) => $.T($.search(IS_TEST, n)));
  if (src.length > 0 && !(tests.length > 0)) {
    $.append(warns, `${$.str($.len(src))} source file(s) changed but no test files changed`);
  }
  $.print("# Diff guard\n");
  if (!$.T(changed)) {
    $.print((("Nothing to scan: no uncommitted work" + ($.T(a.base) ? `, and no commit since ${$.str(a.base)}` : "; pass --base REF for the commits of a branch")) + "\n"));
  }
  $.print(`Files in change: ${$.str($.len(changed))} | source: ${$.str($.len(src))} | tests: ${$.str($.len(tests))}\n`);
  $.print("## Blockers");
  $.print(($.join("\n", $.arr($.fromkeys(blockers)).map((b) => `- ${$.str(b)}`)) || "- None"));
  $.print("\n## Warnings");
  $.print(($.join("\n", $.arr($.fromkeys(warns)).map((w) => `- ${$.str(w)}`)) || "- None"));
  sys.exit((blockers.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
