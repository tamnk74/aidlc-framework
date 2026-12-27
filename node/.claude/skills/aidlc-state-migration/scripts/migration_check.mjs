#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-state-migration/scripts/migration_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as L from "../../aidlc-workflow-status/scripts/aidlc_launch.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, os, re, sys } = $.std;
const __doc__ = `Check the release's data migrations: each one labelled, ordered expand -> contract, and safe to undo or decided by a person.

Usage: migration_check.mjs --root NNN [--base v1.2.0|main] [--rc HEAD]

A migration is any change to what the project's stored data holds (a schema, a local state file, a
volume) or to a flag or option name users rely on. The state-file code that is watched for undeclared
changes is named by the regex \`[develop] state_file_pattern\` in aidlc/config.toml (for example
\`MYAPP_\\w+_FILE\`); without it that one check is skipped and says so. Plans declare them under \`## Migrations\`; the
release lists them in operations/release/migrations.md:

| ID | Ticket | What | Step | Reversible | Down | Backup | Rehearsal | Decided by |
| MIG-1 | T-004 | pins file: add \`group\` | expand | yes | old readers ignore \`group\` | - | - | - |

FAIL: a plan of a ticket in the release declares a migration and migrations.md has no row for that ticket;
      a Step other than expand, backfill, switch or contract; Reversible other than yes or no; a reversible
      row with no Down; an irreversible row without Backup, Rehearsal and \`Decided by: <name> on <date>\`
      from a person; a contract step in the same release as the expand of the same thing (contract ships
      later, once nothing reads the old shape); a changed reader or writer of a state file (\`state_file_pattern\`) in the range with
      no migration row and no plan saying \`None.\`
WARN: a row whose ticket is not in the release.
Exit 1 on any FAIL. Evidence for Gate G5.
`;

// shared readers
export const STEPS = $.tuple(["expand", "backfill", "switch", "contract"]);
export function main() {
  let empty, t, plan, body, mid, step, rev, who, undeclared;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { required: true });
  ap.add_argument("--base", { default: null });
  ap.add_argument("--rc", { default: "HEAD" });
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = $.or(a.repo, () => $.get(cfg, "_repo_root", "."));
  const F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg));
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  const base = $.or(a.base, () => L.default_base(repo, cfg, a.rc));
  const pat = $.get($.or($.get(cfg, "develop", $.dict()), () => $.dict()), "state_file_pattern", "");
  const STATE = ($.T(pat) ? re.compile(pat) : null);
  let [fails, warns] = [[], []];
  let tids = [];
  if ($.T(D.is_git(repo))) {
    empty = $.or(L.empty_release(repo, base, a.rc), () => ($.T(L.sha(repo, base)) ? "" : `cannot compare with '${$.str(base)}': no such commit here. Fetch it, or pass --base`));
    fails = $.iadd(fails, ($.T(empty) ? [empty] : []));
  }
  for (const c of $.iter(($.T(D.is_git(repo)) ? L.range_commits(repo, base, a.rc) : []))) {
    tids = $.iadd(tids, $.arr($.fromkeys(L.own_tasks(c, F))).filter((t) => !$.in_(t, tids)));
  }
  const rows = S.table_rows(S.read(L.release_dir(F, "migrations.md")), String.raw`^MIG-\d+$`);
  const by_ticket = $.dict();
  for (const r of $.iter(rows)) {
    $.append($.setdefault(by_ticket, $.strip($.get(r, "ticket", "")), []), r);
  }
  const declared = $.dict();
  for (t of $.iter(tids)) {
    plan = S.read(D.plan_path(F, t));
    body = $.strip(re.sub("(?s)<!--.*?-->", "", $.or(D.h2(plan, "Migrations"), () => "")));
    $.put(declared, t, body);
    if (body && !$.T(re.fullmatch(String.raw`(?i)none\.?`, body)) && !$.in_(t, by_ticket)) {
      $.append(fails, `${$.str(t)}: its plan declares a migration, but operations/release/migrations.md has no row for it`);
    }
  }
  for (const r of $.iter(rows)) {
    [mid, t] = [$.get(r, "id", ""), $.strip($.get(r, "ticket", ""))];
    [step, rev] = [$.lower($.strip($.get(r, "step", ""))), $.lower($.strip($.get(r, "reversible", "")))];
    if ($.T(t) && tids.length > 0 && !$.in_(t, tids)) {
      $.append(warns, `${$.str(mid)}: ${$.str(t)} is not in this release`);
    }
    if (!$.in_(step, STEPS)) {
      $.append(fails, `${$.str(mid)}: step '${step}' is not expand, backfill, switch or contract`);
    }
    if (!$.in_(rev, $.tuple(["yes", "no"]))) {
      $.append(fails, `${$.str(mid)}: Reversible must be yes or no`);
    } else if (rev === "yes" && $.in_($.strip($.get(r, "down", "")), $.tuple(["", "-"]))) {
      $.append(fails, `${$.str(mid)}: reversible, but no Down step says how`);
    } else if (rev === "no") {
      for (const col of $.iter($.tuple(["backup", "rehearsal"]))) {
        if ($.in_($.strip($.get(r, col, "")), $.tuple(["", "-"]))) {
          $.append(fails, `${$.str(mid)}: irreversible, and no ${$.title(col)}`);
        }
      }
      who = re.match(String.raw`\s*(.+?)\s+on\s+\d{4}-\d{2}-\d{2}`, $.get(r, "decided by", ""));
      if (!$.T(who) || $.T(D.is_ai(who.group(1)))) {
        $.append(fails, `${$.str(mid)}: irreversible: needs \`Decided by: <name> on <date>\` from a person (R4)`);
      }
    }
  }
  const what = $.dict();
  for (const r of $.iter(rows)) {
    $.add($.setdefault(what, $.lower($.strip($.at($.split($.get(r, "what", ""), ":"), 0))), $.set()), $.lower($.strip($.get(r, "step", ""))));
  }
  for (const [thing, steps] of $.iter($.items(what))) {
    if ($.in_("expand", steps) && $.in_("contract", steps)) {
      $.append(fails, `'${$.str(thing)}': expand and contract in the same release; contract ships in a later one, once nothing reads the old shape`);
    }
  }
  if ($.T(D.is_git(repo))) {
    for (const f of $.iter(L.changed_files(repo, base, a.rc))) {
      if ($.startswith(f, "src/") && !$.T(D.is_test(f)) && $.T(STATE) && $.T($.search(STATE, S.read(os.path.join(repo, f))))) {
        undeclared = tids.filter((t) => !$.T($.get(declared, t)));
        if (!$.T(rows) && (undeclared.length > 0 || !(tids.length > 0))) {
          $.append(fails, `${$.str(f)} reads or writes a state file and changed; add a migration row, or write \`None.\` under Migrations in its ticket's plan`);
        }
      }
    }
  }
  if (!$.T(STATE)) {
    $.print("skipped: undeclared state-file change check, no [develop] state_file_pattern in aidlc/config.toml");
  }
  $.print(`${$.str($.len(rows))} migration row(s) for ${$.str($.len(tids))} ticket(s) in the release`);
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
