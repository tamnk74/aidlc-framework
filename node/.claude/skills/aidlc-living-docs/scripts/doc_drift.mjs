#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-living-docs/scripts/doc_drift.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, fnmatch, glob, json, os, re, subprocess, sys } = $.std;
const __doc__ = `Find where the docs no longer describe the product: README, docs/ and the runbook against the code.

Usage: doc_drift.mjs [--base main]

Everything product-specific is configured in the optional \`[docs]\` table of aidlc/config.toml; a check
whose key is missing prints "skipped: not configured" and never passes silently:
  usage_file = "src/cli.js"            file whose text lists the command-line options (--flag at line start)
  usage_pattern = "(?s)USAGE = \`(.*?)\`"  optional regex, one group, to cut the options text out of usage_file
  route_files = ["src/routes.js"]      files whose quoted "/path" literals are the product's routes
  route_prefix = "/api/"               only doc paths starting with this are checked against route_files
  env_prefix = "MYAPP_"                env var names with this prefix in the docs must be read somewhere
  env_search = ["src", "test"]         where to look for them (default: src test scripts .claude/skills)
  guard_files = ["src/auth.js"]        with --base: a change here with no README change is a FAIL
  view_glob = "src/ui/*View.tsx"       with --base: a new file matching this with no README change is a FAIL
  ui_dir = "src/ui"                    with --base: other changes here with no README change are a WARN
  package_manager = "pnpm"             how docs call package.json scripts (default: from the lockfile)

Checks, read-only:
  every option in usage_file                        appears in README.md (the user-facing contract)
  every \`--flag\` README.md names                    is in usage_file, package.json, init.sh or scripts/
  every \`<pm> <script>\` in README, docs/, runbook   is a script in package.json
  every <route_prefix> path in README, docs/        matches a route literal in route_files
  every <env_prefix>* name in README, docs/         is read by the env_search paths
With --base, the user-visible changes since base: options added or removed, new views, new routes and
guard changes, with no change to README.md, are FAIL (the README is the contract).
Generated knowledge-hub pages are checked by kb_build.mjs, not here; files installed by the aidlc-framework
package (listed in aidlc/.framework-manifest.json) are /aidlc-adopt's, not here. Exit 1 on any FAIL.
`;

// shared readers
export const PLACEHOLDER = re.compile(String.raw`<|NNN|\bx\b|\.\.\.|\{|\*`);
export const OPT = re.compile(String.raw`(?m)^\s+(--[a-z][\w-]*)`);
export const LITERAL = re.compile("[\\\"'`](/[A-Za-z0-9/:_{}.-]*)[\\\"'`]");
export const PM_RUN = $.dict({ pnpm: "pnpm (?:run )?", npm: "npm (?:run(?:-script)? )", yarn: "yarn (?:run )?" });
export const SKIP_SUBCMDS = $.tuple(["install", "exec", "dlx", "add", "audit", "i", "ci", "test", "start", "publish", "init", "create"]);
export function listing(v) {
  return ($.isinstance(v, $.str) ? [v] : $.arr($.or(v, () => [])).filter((x) => $.isinstance(x, $.str)));
}

export function usage_flags(repo, dc) {
  let m;
  const uf = $.get(dc, "usage_file");
  if (!$.T(uf)) {
    return null;
  }
  let text = S.read(os.path.join(repo, uf));
  if ($.T($.get(dc, "usage_pattern"))) {
    m = re.search($.at(dc, "usage_pattern"), text);
    text = ($.T(m) && $.T(m.groups()) ? m.group(1) : ($.T(m) ? m.group(0) : ""));
  }
  return $.sorted($.set($.findall(OPT, text)));
}

export function route_table(repo, dc) {
  const files = listing($.get(dc, "route_files"));
  if (!$.T(files)) {
    return null;
  }
  let out = $.set();
  for (const f of $.iter(files)) {
    out = $.ior(out, $.set($.findall(LITERAL, S.read(os.path.join(repo, f)))));
  }
  return out;
}

export function route_regex(t) {
  return re.compile((("^" + re.sub(String.raw`(:\w+|\{\w+\})`, "[^/]+", $.replace($.replace($.replace(re.escape(t), String.raw`\:`, ":"), String.raw`\{`, "{"), String.raw`\}`, "}"))) + "$"));
}

export function docs(repo) {
  let managed;
  let out = [os.path.join(repo, "README.md")];
  out = $.iadd(out, glob.glob(os.path.join(repo, "docs", "**", "*.md"), { recursive: true }));
  out = $.iadd(out, glob.glob(os.path.join(repo, "runbook", "src", "content", "**", "*.md*"), { recursive: true }));
  // Files the aidlc-framework installer put here describe the framework, not this product: retargeting them is
  // /aidlc-adopt's job (adopt_scan.mjs), so they are left out once a manifest says they came from the package.
  try {
    managed = $.set($.at(json.load($.open(os.path.join(repo, "aidlc", ".framework-manifest.json"), { encoding: "utf-8" })), "files"));
  } catch ($$e) {
    if ($.is_error($$e, $.OSError, $.ValueError, $.KeyError)) {
      managed = $.set();
    } else {
      throw $$e;
    }
  }
  return out.filter((p) => os.path.isfile(p) && !$.in_($.replace(os.path.relpath(p, repo), os.sep, "/"), managed));
}

export function detect_pm(repo, dc) {
  if ($.T($.get(dc, "package_manager"))) {
    return $.at(dc, "package_manager");
  }
  for (const [lock, pm] of $.iter($.tuple([$.tuple(["pnpm-lock.yaml", "pnpm"]), $.tuple(["yarn.lock", "yarn"]), $.tuple(["package-lock.json", "npm"])]))) {
    if (os.path.isfile(os.path.join(repo, lock))) {
      return pm;
    }
  }
  return null;
}

/** Does a file that is neither documentation nor the framework's own hold this option? The usage file names the options of
 * one program; a parser in any other language or folder says the same. */
export function in_code(repo, flag) {
  const word = (("(^|[^[:alnum:]_-])" + $.replace(re.escape(flag), String.raw`\-`, "-")) + "($|[^[:alnum:]_-])");
  return $.eq(subprocess.run(["git", "-C", repo, "grep", "--untracked", "-q", "-I", "-E", "-e", word, "--", ".", ":!*.md", ":!*.mdx", ":!.claude", ":!aidlc", ":!docs"], { capture_output: true }).returncode, 0);
}

export function main() {
  let rel, fenced, spans, own, path, paths, names, readme_changed, visible, old, m, old_flags, added, old_t, guards, ui, x;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--base");
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = $.or(a.repo, () => $.get(cfg, "_repo_root", "."));
  const dc = ($.isinstance($.get(cfg, "docs"), $.dict) ? $.get(cfg, "docs", $.dict()) : $.dict());
  const [fails, warns] = [[], []];
  const readme = S.read(os.path.join(repo, "README.md"));
  if (!$.T(readme)) {
    $.print("skipped: no README.md in the repository");
  }
  const flags = usage_flags(repo, dc);
  if (flags == null) {
    $.print("skipped: options in the usage file (not configured: set docs.usage_file in aidlc/config.toml)");
  }
  for (const f of $.iter($.or(flags, () => []))) {
    if (!$.in_(f, readme)) {
      $.append(fails, `README.md never mentions \`${$.str(f)}\`, an option in ${$.str($.at(dc, "usage_file"))}`);
    }
  }
  let known = $.set($.or(flags, () => []));
  for (const p of $.iter($.tuple(["package.json", "init.sh"]))) {
    known = $.ior(known, $.set(re.findall(String.raw`--[a-z][\w-]*`, S.read(os.path.join(repo, p)))));
  }
  for (const p of $.iter(glob.glob(os.path.join(repo, "scripts", "**", "*.*"), { recursive: true }))) {
    known = $.ior(known, $.set(re.findall(String.raw`--[a-z][\w-]*`, S.read(p))));
  }
  for (const [i, ln] of $.iter($.enumerate($.splitlines(readme), 1))) {
    if ($.T(re.search(String.raw`\b(docker|git|helm|terraform|aws|az)\b`, ln))) {
      continue;  // another tool's options
    }
    for (const f of $.iter(re.findall("`(--[a-z][\\w-]*)", ln))) {
      if (!$.in_(f, known) && !$.T(in_code(repo, f))) {
        $.append(fails, `README.md:${$.str(i)} names \`${$.str(f)}\`, which no option or script accepts`);
      }
    }
  }
  const pkg = os.path.join(repo, "package.json");
  const scripts = (os.path.isfile(pkg) ? $.set($.get(json.load($.open(pkg, { encoding: "utf-8" })), "scripts", $.dict())) : null);
  const rb = os.path.join(repo, "runbook", "package.json");
  const rb_scripts = (os.path.isfile(rb) ? $.set($.get(json.load($.open(rb, { encoding: "utf-8" })), "scripts", $.dict())) : $.set());
  const pm = detect_pm(repo, dc);
  if (scripts == null || !$.in_(pm, PM_RUN)) {
    $.print("skipped: package.json script check (no package.json, or package manager not detected: set docs.package_manager)");
  }
  const table = route_table(repo, dc);
  if (table == null) {
    $.print("skipped: route check (not configured: set docs.route_files in aidlc/config.toml)");
  }
  const prefix = $.get(dc, "route_prefix", "/api/");
  const env_prefix = $.get(dc, "env_prefix");
  if (!$.T(env_prefix)) {
    $.print("skipped: environment variable check (not configured: set docs.env_prefix in aidlc/config.toml)");
  }
  const env_search = $.or(listing($.get(dc, "env_search")), () => ["src", "test", "scripts", ".claude/skills"]);
  let checked = 0;
  for (const p of $.iter(docs(repo))) {
    rel = os.path.relpath(p, repo);
    fenced = false;
    for (const [i, ln] of $.iter($.enumerate($.splitlines(S.read(p)), 1))) {
      if ($.startswith($.strip(ln), "```")) {
        fenced = !fenced;
        continue;
      }
      spans = (fenced ? [ln] : re.findall("`([^`]+)`", ln));  // commands live in code, not prose
      if (scripts != null && $.in_(pm, PM_RUN)) {
        for (const s of $.iter(spans.flatMap((c) => $.list(re.findall(($.plus(String.raw`\b`, $.at(PM_RUN, pm)) + String.raw`([a-z][\w:-]*)`), c))))) {
          checked += 1;
          own = ($.startswith(rel, $.plus("runbook", os.sep)) ? $.bitor(rb_scripts, scripts) : scripts);
          if (!$.in_(s, own) && !$.in_(s, SKIP_SUBCMDS)) {
            $.append(fails, `${rel}:${$.str(i)}: \`${$.str(pm)} ${$.str(s)}\` is not a script in package.json`);
          }
        }
      }
      if (table != null) {
        for (path of $.iter(re.findall((("(" + re.escape(prefix)) + "[A-Za-z0-9:_{}<>*-][A-Za-z0-9/:_{}.<>*-]*)"), ln))) {
          path = $.rstrip(path, ".");
          if ($.T($.search(PLACEHOLDER, path)) && !$.in_(":", path)) {
            continue;
          }
          checked += 1;
          if (!($.arr(table).some((t) => $.eq(t, path) || $.T($.match(route_regex(t), path))))) {
            $.append(fails, `${rel}:${$.str(i)}: ${$.str(path)} matches no route in ${$.join(", ", listing($.get(dc, "route_files")))}`);
          }
        }
      }
      if ($.T(env_prefix)) {
        for (const k of $.iter(re.findall(((String.raw`\b` + re.escape(env_prefix)) + "[A-Z0-9_*]+"), ln))) {
          checked += 1;
          paths = $.arr(env_search).filter((x) => os.path.exists(os.path.join(repo, x)));
          if (!(paths.length > 0) || !$.eq(subprocess.run($.plus([
            "git", "-C", repo, "grep", "--untracked", "-q", "-E", "-e", $.replace(k, "*", "[A-Z0-9_]*"),
            "--",
          ], paths), { capture_output: true }).returncode, 0)) {
            $.append(fails, `${rel}:${$.str(i)}: ${$.str(k)} is not read in ${$.join(", ", env_search)}`);
          }
        }
      }
    }
  }
  if ($.T(a.base)) {
    names = $.list(D.changed(repo, a.base));
    readme_changed = $.in_("README.md", names);
    visible = [];
    if (flags != null) {
      old = subprocess.run(["git", "-C", repo, "show", `${$.str(a.base)}:${$.str($.at(dc, "usage_file"))}`], { capture_output: true, text: true }).stdout;
      if ($.T($.get(dc, "usage_pattern"))) {
        m = re.search($.at(dc, "usage_pattern"), old);
        old = ($.T(m) && $.T(m.groups()) ? m.group(1) : ($.T(m) ? m.group(0) : ""));
      }
      old_flags = $.sorted($.set($.findall(OPT, old)));
      if (!$.eq($.set(old_flags), $.set(flags))) {
        $.append(visible, `options changed (${$.join(", ", $.sorted($.bitxor($.set(flags), $.set(old_flags))))})`);
      }
    }
    added = $.split(D.git(repo, "diff", "--name-only", "--diff-filter=A", a.base), "\n");
    if ($.T($.get(dc, "view_glob"))) {
      visible = $.iadd(visible, added.filter((n) => $.T(fnmatch.fnmatch(n, $.at(dc, "view_glob")))).map((n) => `new view ${$.str(n)}`));
    } else {
      $.print("skipped: new-view check (not configured: set docs.view_glob)");
    }
    if (table != null) {
      old_t = $.set();
      for (const f of $.iter(listing($.get(dc, "route_files")))) {
        old_t = $.ior(old_t, $.set($.findall(LITERAL, subprocess.run(["git", "-C", repo, "show", `${$.str(a.base)}:${$.str(f)}`], { capture_output: true, text: true }).stdout)));
      }
      visible = $.iadd(visible, $.sorted($.minus(table, old_t)).map((t) => `new route ${$.str(t)}`));
    }
    guards = listing($.get(dc, "guard_files"));
    if (!$.T(guards)) {
      $.print("skipped: guard-change check (not configured: set docs.guard_files)");
    }
    visible = $.iadd(visible, $.arr(guards).filter((g) => $.in_(g, names)).map((g) => `guard changed ${$.str(g)}`));
    if (visible.length > 0 && !readme_changed) {
      for (const v of $.iter(visible)) {
        $.append(fails, `since ${$.str(a.base)}: ${$.str(v)}, and README.md did not change`);
      }
    }
    ui = $.get(dc, "ui_dir");
    if ($.T(ui) && !readme_changed && names.some((n) => $.startswith(n, ($.rstrip(ui, "/") + "/")))) {
      $.append(warns, `${$.str(ui)} changed since ${$.str(a.base)} and README.md did not: check whether a user would notice`);
    }
  }
  $.print((`${$.str($.len(docs(repo)))} doc file(s), ${$.str($.len($.or(flags, () => [])))} usage option(s), ${$.str(checked)} reference(s) checked` + ($.T(a.base) ? `, user-visible changes since ${$.str(a.base)} checked` : "")));
  for (x of $.iter($.fromkeys(fails))) {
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
