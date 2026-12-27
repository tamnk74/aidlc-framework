#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-learn-loop/scripts/rule_eval.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as C from "../../aidlc-workflow-status/scripts/aidlc_curate.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, glob, os, re, subprocess, sys } = $.std;
const __doc__ = `Evaluate the learned review rules (LR-n): their fixtures, and the code they would flag.

Usage: rule_eval.mjs                     check every rule's fixtures, then run the rules over the tracked files
       rule_eval.mjs --diff main         run the rules over the lines a diff adds (what aidlc-code-review uses)
       rule_eval.mjs --rule LR-3         one rule only

Fixtures live in .claude/skills/aidlc-code-review/evals/LR-n/: in bad.* every non-comment, non-blank line must
match the rule's pattern, and in good.* no line may.
FAIL: a pattern that does not compile; a pattern rule without both fixtures; a bad line the pattern misses or a
      good line it matches; a status other than proposed, active or retired; with --diff, an ACTIVE rule
      matching an added line.
WARN: with --diff, a PROPOSED rule matching an added line; without --diff, a rule that already matches
      tracked code (it would flag code nobody is changing; fix the code or narrow the rule).
Read-only. Exit 1 on any FAIL.
`;

// shared readers
export const COMMENT = re.compile(String.raw`^\s*(//|#|/\*|\*|<!--)`);
export function fixture_lines(path) {
  return $.arr($.enumerate($.splitlines($.open(path, { encoding: "utf-8" }).read()), 1)).filter(([i, ln]) => $.strip(ln) && !$.T($.match(COMMENT, ln))).map(([i, ln]) => $.tuple([i, ln]));
}

/** {path: [(line_no, text)]} for the lines the diff from base (plus the working tree) adds. */
export function added_lines(repo, base) {
  let [out, path, n] = [$.dict(), null, 0];
  const diff = subprocess.run(["git", "-C", repo, "diff", "-U0", "--no-color", base], { capture_output: true, text: true }).stdout;
  for (const ln of $.iter($.splitlines(diff))) {
    if ($.startswith(ln, "+++ ")) {
      path = ($.startswith(ln, "+++ b/") ? $.slice(ln, 6) : null);
    } else if ($.startswith(ln, "@@")) {
      n = $.int(re.search(String.raw`\+(\d+)`, ln).group(1));
    } else if ($.T(path) && $.startswith(ln, "+")) {
      $.append($.setdefault(out, path, []), $.tuple([n, $.slice(ln, 1)]));
      n = $.iadd(n, 1);
    }
  }
  return out;
}

export function tracked_lines(repo) {
  const out = $.dict();
  for (const p of $.iter($.split(subprocess.run(["git", "-C", repo, "ls-files"], { capture_output: true, text: true }).stdout, "\n"))) {
    if ($.endswith(p, $.tuple([".ts", ".tsx", ".js", ".mjs", ".py"])) && os.path.isfile(os.path.join(repo, p))) {
      try {
        $.put(out, p, $.list($.enumerate($.splitlines($.open(os.path.join(repo, p), { encoding: "utf-8" }).read()), 1)));
      } catch ($$e) {
        if ($.is_error($$e, $.UnicodeDecodeError)) {
          // nothing to do
        } else {
          throw $$e;
        }
      }
    }
  }
  return out;
}

export function main() {
  let rid, where, r, rx, e, ev, files, hit, msg;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--diff", { metavar: "BASE" });
  ap.add_argument("--rule");
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = $.or(a.repo, () => $.get(cfg, "_repo_root", "."));
  const rules = $.arr(C.learned_rules(repo)).filter((r) => !$.T(a.rule) || $.eq($.at(r, "id"), a.rule));
  let [fails, warns, ok] = [[], [], 0];
  const compiled = $.dict();
  for (r of $.iter(rules)) {
    if (!$.in_($.at(r, "status"), $.tuple(["proposed", "active", "retired"]))) {
      $.append(fails, `${$.str($.at(r, "id"))}: status '${$.str($.at(r, "status"))}' is not proposed, active or retired`);
    }
    if ($.at(r, "status") === "retired" || !$.T($.at(r, "pattern"))) {
      if ($.at(r, "enforced") === "pattern" && $.at(r, "status") !== "retired") {
        $.append(fails, `${$.str($.at(r, "id"))}: enforced by pattern but has no pattern`);
      }
      continue;
    }
    try {
      rx = re.compile($.at(r, "pattern"));
    } catch ($$e) {
      if ($.is_error($$e, re.error)) {
        e = $$e;
        $.append(fails, `${$.str($.at(r, "id"))}: pattern does not compile (${$.str(e)})`);
        continue;
      } else {
        throw $$e;
      }
    }
    $.put(compiled, $.at(r, "id"), $.tuple([rx, r]));
    ev = os.path.join(repo, C.EVALS, $.at(r, "id"));
    for (const kind of $.iter($.tuple(["bad", "good"]))) {
      files = glob.glob(os.path.join(ev, $.plus(kind, ".*")));
      if (!(files.length > 0)) {
        $.append(fails, `${$.str($.at(r, "id"))}: no ${$.str(kind)} fixture in ${os.path.relpath(ev, repo)}/`);
      }
      for (const f of $.iter(files)) {
        for (const [i, ln] of $.iter(fixture_lines(f))) {
          hit = $.bool($.search(rx, ln));
          if (kind === "bad" && !hit) {
            $.append(fails, `${$.str($.at(r, "id"))}: ${os.path.relpath(f, repo)}:${$.str(i)} should match and does not`);
          } else if (kind === "good" && hit) {
            $.append(fails, `${$.str($.at(r, "id"))}: ${os.path.relpath(f, repo)}:${$.str(i)} should not match and does`);
          } else {
            ok += 1;
          }
        }
      }
    }
  }
  const hits = [];
  const lines = ($.T(a.diff) ? added_lines(repo, a.diff) : tracked_lines(repo));
  for (const [path, rows] of $.iter($.sorted($.items(lines)))) {
    if ($.startswith(path, C.EVALS)) {
      continue;
    }
    for ([rid, [rx, r]] of $.iter($.items(compiled))) {
      if (!$.T(C.applies(path, $.at(r, "applies")))) {
        continue;
      }
      for (const [n, text] of $.iter(rows)) {
        if ($.T($.search(rx, text))) {
          $.append(hits, $.tuple([rid, r, `${$.str(path)}:${$.str(n)}`]));
        }
      }
    }
  }
  for ([rid, r, where] of $.iter(hits)) {
    msg = `${$.str(rid)} (${$.str($.at(r, "class"))}) at ${$.str(where)}: ${$.str($.at(r, "rule"))}`;
    if ($.T(a.diff) && $.at(r, "status") === "active") {
      $.append(fails, msg);
    } else {
      $.append(warns, (msg + ($.T(a.diff) ? "" : " [already in the code]")));
    }
  }
  const scope = ($.T(a.diff) ? `lines added since ${$.str(a.diff)}` : "tracked files");
  $.print(`${$.str($.len(rules))} rule(s), ${$.str($.len(compiled))} with a pattern; ${$.str(ok)} fixture line(s) behave; ${$.str($.len(hits))} hit(s) in ${scope}`);
  for (const x of $.iter(fails)) {
    $.print("FAIL:", x);
  }
  for (const x of $.iter(warns)) {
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
