#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-release-candidate/scripts/release_manifest.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as L from "../../aidlc-workflow-status/scripts/aidlc_launch.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, datetime, os, re, sys } = $.std;
const __doc__ = `Collect the merged work in a release candidate, and check it is ready to launch (the Launch entry criteria).

Usage:
  release_manifest.mjs build --root NNN [--base v1.2.0|main] [--rc HEAD] [--version v1.3.0]
  release_manifest.mjs check --root NNN [--base ...] [--rc HEAD]

build writes <feature>/operations/release/manifest.md: the commits in base..rc with the tickets they name,
each ticket's tier, flag and rollback, its G3 row and review record, and a draft of the release notes made
from the tickets' titles (what the user can now do). It also creates operations/release/flags.md, where a
person keeps each rollout flag's state (off, partial, full); build never overwrites that file.

check FAIL: a feat/fix/refactor/perf commit naming no ticket (\`Task:\`) or defect (\`Fixes:\`); a named ticket
      with no ticket file, or one missing its tier, flag or rollback; a ticket with no approved G3 row naming
      it in gates.md; a ticket with no review record signed \`Reviewed by:\` (construction/reviews/T-nnn.md);
      a rollout flag without an owner or a removal date; a rollout flag that is \`full\` in flags.md with no
      removal task in construction/tasks.md; a commit filed under another feature that does not exist, has no such
      task, or has no approved G3 naming it (it ships with this release too).
check WARN: a docs/chore/test commit naming no ticket; a rollout flag past its removal date; commits that name
      another feature (their tickets are checked with that feature's --root, never read as this one's).
Base defaults to the last v* tag before the RC, else [project] default_branch, else (all of it merged, nothing tagged) the commit
that brought the framework in. An empty release FAILS: it proves nothing. Exit 1 on any FAIL.
`;

// shared readers
export const CODE_KINDS = re.compile(String.raw`^(feat|fix|refactor|perf)(\(.+\))?!?:`);
/** {name, kind, owner, remove_by} from 'Flag: `--x` · rollout · owner Tam · remove by 2027-03-01'. */
export function flag_info(flag) {
  if (!$.T(flag) || $.T(re.match(String.raw`(?i)none\b`, flag))) {
    return null;
  }
  const name = re.search("`([^`]+)`", flag);
  const kind = ($.T(re.search(String.raw`(?i)\brollout\b`, flag)) ? "rollout" : ($.T(re.search(String.raw`(?i)\bpermanent\b`, flag)) ? "permanent" : ""));
  const owner = re.search(String.raw`(?i)\bowner:?\s+([^·,;]+?)\s*(?:[·,;]|$)`, flag);
  const rb = re.search(String.raw`(?i)remove(?:\s+by)?:?\s+(\d{4}-\d{2}-\d{2})`, flag);
  return $.dict({
    name: ($.T(name) ? name.group(1) : $.at($.split(flag), 0)), kind: kind, owner: ($.T(owner) ? $.strip(owner.group(1)) : ""),
    remove_by: ($.T(rb) ? rb.group(1) : ""),
  });
}

export function flag_states(F) {
  const out = $.dict();
  for (const r of $.iter(S.table_rows(S.read(L.release_dir(F, "flags.md")), "^`[^`]+`$"))) {
    $.put(out, $.strip($.get(r, "flag", ""), "` "), $.lower($.strip($.get(r, "state", ""))));
  }
  return out;
}

export function collect(F, repo, base, rc) {
  let t, text, m;
  const num = $.slice(os.path.basename(F), null, 3);
  const commits = L.range_commits(repo, base, rc);
  const tids = [];
  for (const c of $.iter(commits)) {
    for (t of $.iter(L.own_tasks(c, F))) {
      if (!$.in_(t, tids)) {
        $.append(tids, t);
      }
    }
  }
  const tickets = $.dict(tids.map((t) => [t, D.ticket(F, t)]));
  const g3 = $.arr(S.gates(F)).filter((g) => $.at(g, "gate") === "G3" && $.startswith($.at(g, "decision"), "approved"));
  const reviews = $.dict();
  for (t of $.iter(tids)) {
    text = S.read(os.path.join(F, "construction", "reviews", `${$.str(t)}.md`));
    m = re.search(String.raw`(?m)^\s*Reviewed by:\s*([^,\n]+?)\s+on\s+(\d{4}-\d{2}-\d{2})`, text);
    $.put(reviews, t, ($.T(m) ? $.tuple([$.strip(m.group(1)), m.group(2)]) : null));
  }
  return $.tuple([num, commits, tids, tickets, g3, reviews]);
}

export function build(a, F, repo, base, rc) {
  let t, tk, title, head, rb, has_g3, rv, what, f, rows, info;
  const [num, commits, tids, tickets, g3, reviews] = $.unpack(collect(F, repo, base, rc), 6);
  const tasks = $.dict($.arr(S.tasks(F)).map((t) => [$.at(t, "id"), t]));
  let lines = [
    `# Release manifest: ${os.path.basename(F)}${($.T(a.version) ? $.plus(" ", a.version) : "")}`,
    "Status: Draft", "",
    `Release candidate: \`${$.str(rc)}\` = \`${$.str($.slice(L.sha(repo, rc), null, 12))}\` · base \`${$.str(base)}\` = \`${$.str($.slice(L.sha(repo, base), null, 12))}\` · built ${$.str(datetime.date.today().isoformat())} by \`release_manifest.mjs build\``, "",
    "## Commits", "", "| Commit | Date | Subject | Tickets |", "|---|---|---|---|",
  ];
  for (const c of $.iter(commits)) {
    $.append(lines, `| \`${$.str($.at(c, "sha"))}\` | ${$.str($.at(c, "date"))} | ${$.str($.at(c, "subject"))} | ${($.join(", ", $.plus($.arr($.at(c, "refs")).map(([n, t]) => $.plus(($.T(n) && !$.eq(n, num) ? `${$.str(n)}/` : ""), t)), $.at(c, "defects"))) || "-")} |`);
  }
  lines = $.iadd(lines, ["", "## Tickets", "", "| Ticket | Title | Tier | Flag | Rollback | G3 | Review |", "|---|---|---|---|---|---|---|"]);
  for (t of $.iter(tids)) {
    tk = $.at(tickets, t);
    title = $.get($.get(tasks, t, $.dict()), "title", "");
    if ($.T(tk)) {
      head = re.search(String.raw`(?m)^#\s*T-\d+:?\s*(.+)$`, $.at(tk, "text"));
      title = ($.T(head) ? $.strip(head.group(1)) : title);
    }
    rb = $.slice($.strip(re.sub(String.raw`\s+`, " ", $.get($.or(tk, () => $.dict()), "rollback", ""))), null, 70);
    has_g3 = $.arr(g3).some((g) => $.T(re.search(`\\b${$.str(t)}\\b`, $.get(g, "scope", ""))));
    rv = $.get(reviews, t);
    $.append(lines, `| ${$.str(t)} | ${$.str(title)} | ${$.str($.or($.get($.or(tk, () => $.dict()), "tier"), () => "?"))} | ${$.str($.or($.get($.or(tk, () => $.dict()), "flag"), () => "?"))} | ${$.str($.or(rb, () => "?"))} | ${(has_g3 ? "approved" : "missing")} | ${($.T(rv) ? $.plus($.plus($.at(rv, 0), ", "), $.at(rv, 1)) : "missing")} |`);
  }
  lines = $.iadd(lines, [
    "", "## Release notes (draft)", "",
    "<!-- Drafted from the tickets: what the user can now do. The owner edits this before the tag. -->", "",
  ]);
  for (t of $.iter(tids)) {
    tk = $.at(tickets, t);
    head = ($.T(tk) ? re.search(String.raw`(?m)^#\s*T-\d+:?\s*(.+)$`, $.at(tk, "text")) : null);
    if ($.T(head)) {
      $.append(lines, `- ${$.strip(head.group(1))} (${$.str(num)}/${$.str(t)})`);
    }
  }
  for (const c of $.iter(commits)) {
    if (!$.T($.at(c, "tasks")) && $.startswith($.at(c, "subject"), "fix")) {
      what = re.sub(String.raw`^fix(\(.+\))?!?:\s*`, "", $.at(c, "subject"));
      $.append(lines, (`- Fixed: ${what}` + ($.T($.at(c, "defects")) ? ` (${$.join(", ", $.at(c, "defects"))})` : "")));
    }
  }
  const path = L.release_dir(F, "manifest.md");
  os.makedirs(os.path.dirname(path), { exist_ok: true });
  const $$1 = $.open(path, "w", { encoding: "utf-8" });
  f = $.enter($$1);
  try {
    f.write(($.join("\n", lines) + "\n"));
  } finally {
    $.exit($$1);
  }
  const fl = L.release_dir(F, "flags.md");
  if (!os.path.isfile(fl)) {
    rows = [];
    for (t of $.iter(tids)) {
      info = flag_info($.get($.or($.at(tickets, t), () => $.dict()), "flag", ""));
      if ($.T(info) && $.at(info, "kind") === "rollout") {
        $.append(rows, `| \`${$.str($.at(info, "name"))}\` | ${$.str(t)} | ${$.str($.or($.at(info, "owner"), () => "?"))} | ${$.str($.or($.at(info, "remove_by"), () => "?"))} | off | |`);
      }
    }
    const $$2 = $.open(fl, "w", { encoding: "utf-8" });
    f = $.enter($$2);
    try {
      f.write(((`# Rollout flags

<!-- A person sets State as the rollout widens: off, partial, full. A full flag needs a removal task in construction/tasks.md. -->

| Flag | Ticket | Owner | Remove by | State | Removal task |
|---|---|---|---|---|---|
` + $.join("\n", rows)) + "\n"));
    } finally {
      $.exit($$2);
    }
  }
  $.print(`Wrote ${os.path.relpath(path)}: ${$.str($.len(commits))} commit(s), ${$.str($.len(tids))} ticket(s)`);
  $.print("Result: PASS");
}

export function check(a, F, repo, base, rc) {
  let c, theirs, O, tk, info, rm, x;
  const [num, commits, tids, tickets, g3, reviews] = $.unpack(collect(F, repo, base, rc), 6);
  const [fails, warns] = [[], []];
  if (!$.T(commits)) {
    $.append(fails, $.or(L.empty_release(repo, base, rc), () => `no commits in ${$.str(base)}..${$.str(rc)}`));
  }
  for (c of $.iter(commits)) {
    if (!$.T($.at(c, "tasks")) && !$.T($.at(c, "defects"))) {
      $.append(($.T($.match(CODE_KINDS, $.at(c, "subject"))) ? fails : warns), `commit ${$.str($.at(c, "sha"))} '${$.str($.slice($.at(c, "subject"), null, 60))}' names no ticket (\`Task: ${$.str(num)}/T-nnn\`) or defect (\`Fixes: DEF-nnnn\`)`);
    }
  }
  for (const f of $.iter($.sorted($.set($.arr(commits).flatMap((c) => $.arr($.at(c, "features")).filter((f) => !$.eq(f, num))))))) {
    theirs = $.arr(commits).filter((c) => $.in_(f, $.at(c, "features"))).map((c) => $.at(c, "sha"));
    $.append(warns, `${$.str($.len(theirs))} commit(s) name feature ${$.str(f)}, not ${$.str(num)} (${$.join(", ", $.slice(theirs, null, 3))}${($.len(theirs) > 3 ? ", ..." : "")}): they ship too, so check them with --root ${$.str(f)}`);
  }
  for (const [f, t] of $.iter($.fromkeys($.arr(commits).flatMap((c) => $.arr($.at(c, "refs")).filter((r) => !$.in_($.at(r, 0), $.tuple(["", num]))))))) {
    O = $.get(D.by_number(os.path.dirname(os.path.abspath(F))), f);
    if (!$.T(O)) {
      $.append(fails, `${$.str(f)}/${$.str(t)}: there is no feature ${$.str(f)}`);
    } else if (!$.in_(t, ($.T(D.is_fast(O)) ? [D.FAST_TASK] : $.arr(S.tasks(O)).map((x) => $.at(x, "id"))))) {
      $.append(fails, `${$.str(f)}/${$.str(t)}: not a task of ${os.path.basename(O)}`);
    } else if (!($.arr(S.gates(O)).some((g) => $.at(g, "gate") === "G3" && $.startswith($.at(g, "decision"), "approved") && $.T(re.search(`\\b${$.str(t)}\\b`, $.get(g, "scope", "")))))) {
      $.append(fails, `${$.str(f)}/${$.str(t)}: no approved G3 row naming it in ${os.path.basename(O)}/gates.md, and it ships with this release`);
    }
  }
  const tasks = S.tasks(F);
  const states = flag_states(F);
  const today = datetime.date.today().isoformat();
  for (const t of $.iter(tids)) {
    tk = $.at(tickets, t);
    if (!$.T(tk)) {
      $.append(fails, `${$.str(t)}: no ticket contract (construction/tickets/${$.str(t)}.md): its tier, flag and rollback are unknown`);
      continue;
    }
    if (!$.T($.at(tk, "tier"))) {
      $.append(fails, `${$.str(t)}: no risk tier`);
    }
    if (!$.T($.at(tk, "flag"))) {
      $.append(fails, `${$.str(t)}: no \`Flag:\` line`);
    }
    if (!$.strip(re.sub("(?s)<!--.*?-->", "", $.at(tk, "rollback")))) {
      $.append(fails, `${$.str(t)}: no rollback plan`);
    }
    if (!($.arr(g3).some((g) => $.T(re.search(`\\b${$.str(t)}\\b`, $.get(g, "scope", "")))))) {
      $.append(fails, `${$.str(t)}: no approved G3 row naming it in gates.md (reviewed at its tier before merge)`);
    }
    if (!$.T($.get(reviews, t))) {
      $.append(fails, `${$.str(t)}: no review record signed \`Reviewed by:\` (construction/reviews/${$.str(t)}.md)`);
    }
    info = flag_info($.at(tk, "flag"));
    if ($.T(info) && $.at(info, "kind") !== "permanent") {
      if ($.at(info, "kind") !== "rollout") {
        $.append(warns, `${$.str(t)}: flag ${$.str($.at(info, "name"))} is neither \`rollout\` nor \`permanent\`; say which`);
      }
      if (!$.T($.at(info, "owner")) || !$.T($.at(info, "remove_by"))) {
        $.append(fails, `${$.str(t)}: rollout flag ${$.str($.at(info, "name"))} needs an owner and a removal date (\`owner X · remove by YYYY-MM-DD\`)`);
      } else if ($.lt($.at(info, "remove_by"), today)) {
        $.append(warns, `${$.str(t)}: rollout flag ${$.str($.at(info, "name"))} was due for removal on ${$.str($.at(info, "remove_by"))} (stale flags are debt)`);
      }
      if ($.get(states, $.at(info, "name")) === "full") {
        rm = $.arr(tasks).filter((x) => $.T(re.search(String.raw`(?i)\bremove\b`, $.at(x, "title"))) && ($.in_($.lstrip($.at(info, "name"), "-"), $.at(x, "title")) || $.in_($.at(info, "name"), $.get(x, "refs", ""))));
        if (!(rm.length > 0)) {
          $.append(fails, `${$.str(t)}: flag ${$.str($.at(info, "name"))} is fully on but no task in tasks.md removes it`);
        }
      }
    }
  }
  $.print(`${$.str(base)}..${$.str(rc)}: ${$.str($.len(commits))} commit(s), ${$.str($.len(tids))} ticket(s): ${($.join(", ", tids) || "-")}`);
  for (x of $.iter(fails)) {
    $.print("FAIL:", x);
  }
  for (x of $.iter(warns)) {
    $.print("WARN:", x);
  }
  $.print("Result:", (fails.length > 0 ? "FAIL" : "PASS"));
  sys.exit((fails.length > 0 ? 1 : 0));
}

export function main() {
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("action", { choices: ["build", "check"] });
  ap.add_argument("--root", { required: true });
  ap.add_argument("--base", { default: null });
  ap.add_argument("--rc", { default: "HEAD" });
  ap.add_argument("--version", { default: "" });
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = $.or(a.repo, () => $.get(cfg, "_repo_root", "."));
  const F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg));
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  if (!$.T(D.is_git(repo))) {
    sys.exit(`${$.str(repo)} is not a git repository`);
  }
  const base = $.or(a.base, () => L.default_base(repo, cfg, a.rc));
  if (!$.T(L.sha(repo, a.rc)) || !$.T(L.sha(repo, base))) {
    sys.exit(`unknown ref: ${$.str((!$.T(L.sha(repo, a.rc)) ? a.rc : base))}`);
  }
  ((a.action === "build" ? build : check))(a, F, repo, base, a.rc);
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
