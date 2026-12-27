#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-task-plan/scripts/plan_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, os, re, sys } = $.std;
const __doc__ = `Check a ticket's plan (construction/plans/T-nnn.md) and, with --base, the change against it.

Usage: plan_check.mjs --root aidlc/specs/NNN-slug --ticket T-003 [--require-approved] [--base main] [--repo .]

FAIL: no plan or no ticket; a required section (Approach, Files, Interfaces, Migrations, Test surface,
      Blast radius, Rollback, Agent and lane) missing or empty; a criterion of the ticket with no row in
      Test surface, or at a different level than the ticket names; a test file that neither exists nor
      is in the plan's Files; a Tier column lower than the file's tier; no Agent, model or Task source line;
      unattended work on a Tier 3 file (unattended runs stay on the safe class).
      --require-approved: no \`Approved by: <name> on <YYYY-MM-DD>\` line, or the name is an AI (R4).
      --base: a commit that changes code, dated before the approval (plan first, R1); a changed Tier 3
      file that is not in the plan.
WARN: a plan file that is not in the ticket; with --base, a changed code file that is not in the plan.
Exit 1 on any FAIL. The result is evidence for Gate G3, not an approval.
`;

// shared readers
export const SECTIONS = $.tuple(["Approach", "Files", "Interfaces", "Migrations", "Test surface", "Blast radius", "Rollback", "Agent and lane"]);
export function main() {
  let cid, b, clean, r, f, need, got, c, tf, own, changed, p, early;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { required: true, help: "feature folder, number (003) or name" });
  ap.add_argument("--ticket", { required: true, help: "T-nnn" });
  ap.add_argument("--require-approved", { action: "store_true" });
  ap.add_argument("--base", { default: null, help: "git ref the change is compared with" });
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = $.or(a.repo, () => $.get(cfg, "_repo_root", "."));
  const F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg));
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  const [fails, warns] = [[], []];
  const path = D.plan_path(F, a.ticket);
  const t = D.ticket(F, a.ticket);
  if (!$.T(t)) {
    $.append(fails, `${os.path.relpath(D.ticket_path(F, a.ticket))} not found: write the ticket first (aidlc-ticket-contract)`);
  }
  if (!os.path.isfile(path)) {
    $.append(fails, `${os.path.relpath(path)} not found: write the plan with aidlc-task-plan`);
    for (const x of $.iter(fails)) {
      $.print("FAIL:", x);
    }
    $.print("Result: FAIL");
    sys.exit(1);
  }
  const text = S.read(path);
  const body = $.dict();
  for (const s of $.iter(SECTIONS)) {
    b = D.h2(text, s);
    clean = $.strip(re.sub("(?s)<!--.*?-->", "", $.or(b, () => "")));
    if (b == null) {
      $.append(fails, `no \`## ${$.str(s)}\` section`);
    } else if (!clean) {
      $.append(fails, `\`## ${$.str(s)}\` is empty (write \`None.\` when there is nothing)`);
    }
    $.put(body, s, clean);
  }
  const rows = D.tier_rows(repo);
  const files = $.dict();
  for (r of $.iter(S.table_rows($.at(body, "Files"), D.FILE_CELL))) {
    $.put(files, $.strip($.get(r, "file", ""), "` "), r);
  }
  if ($.T($.at(body, "Files")) && !$.T(files)) {
    $.append(fails, "the Files table has no rows");
  }
  for ([f, r] of $.iter($.items(files))) {
    need = D.tier_of(f, rows);
    got = $.strip($.get(r, "tier", ""));
    if (!$.isdigit(got)) {
      $.append(fails, `${$.str(f)}: no tier (it is Tier ${$.str(need)})`);
    } else if ($.lt($.int(got), need)) {
      $.append(fails, `${$.str(f)}: planned as Tier ${$.str(got)}, but risk-tiers.md makes it Tier ${$.str(need)} (${$.str(D.tier_reason(f, rows))})`);
    }
    if ($.T(t) && $.T($.at(t, "files")) && !$.in_(f, $.at(t, "files"))) {
      $.append(warns, `${$.str(f)} is in the plan but not in the ticket; add it to the ticket or drop it`);
    }
  }
  // test surface
  const surface = $.dict();
  for (r of $.iter(S.table_rows($.at(body, "Test surface"), String.raw`^(\d+/)?US-\d+\.\d+$`))) {
    $.append($.setdefault(surface, $.at($.split($.get(r, "criterion", ""), "/"), -1), []), r);
  }
  if ($.T(t)) {
    for ([cid, c] of $.iter($.items($.at(t, "criteria")))) {
      got = $.get(surface, cid);
      if (!$.T(got)) {
        $.append(fails, `${$.str(cid)} has no row in Test surface`);
        continue;
      }
      if ($.T($.at(c, "level")) && !($.arr(got).some((r) => $.lower($.get(r, "level", "")) === $.at(c, "level")))) {
        $.append(fails, `${$.str(cid)}: the ticket asks for a ${$.str($.at(c, "level"))} test; the plan has ${$.join(", ", $.sorted($.set($.arr(got).map((r) => $.get(r, "level", "?")))))}`);
      }
      for (r of $.iter(got)) {
        tf = $.strip($.get(r, "test file", ""), "` ");
        if (tf && !os.path.exists(os.path.join(repo, tf)) && !$.in_(tf, files)) {
          $.append(fails, `${$.str(cid)}: test file ${tf} does not exist and is not in the plan's Files`);
        }
      }
    }
  }
  // agent and lane
  const lane = $.at(body, "Agent and lane");
  const agent = D.field(lane, "Agent");
  if (!$.T(agent)) {
    $.append(fails, "Agent and lane: no `Agent:` line");
  } else if (!$.T(re.search(String.raw`(?i)claude-[\w.-]+|gpt-[\w.-]+|gemini-[\w.-]+|\b(human|person|by hand)\b`, agent))) {
    $.append(fails, "Agent and lane: the Agent line names no model id (e.g. claude-opus-5-5) and no person");
  }
  if (!$.T(D.field(lane, "Task source"))) {
    $.append(fails, "Agent and lane: no `Task source:` line (the command or issue that started it)");
  }
  const unattended = $.bool(re.search("(?i)unattended|worktree.*aidlc-coder|aidlc-coder", agent));
  const t3 = $.arr(files).filter((f) => $.ge(D.tier_of(f, rows), 3));
  if (unattended && t3.length > 0) {
    $.append(fails, `unattended work on Tier 3 file(s) ${$.join(", ", t3)}: run it attended (safe class is Tier 1-2)`);
  }
  // approval
  const [name, date] = $.unpack(D.approval(text), 2);
  if ($.T(a.require_approved)) {
    if (!$.T(name)) {
      $.append(fails, "no `Approved by: <name> on <YYYY-MM-DD>` line: a person approves the plan before code (R1, R4)");
    } else if ($.T(D.is_ai(name))) {
      $.append(fails, `approved by '${$.str(name)}': an AI never approves (R4)`);
    }
  }
  // the change against the plan
  if ($.T(a.base)) {
    if (!$.T(D.is_git(repo))) {
      $.append(warns, "--base given, but this is not a git repository");
    } else {
      own = D.ticket_change(repo, a.base, F, a.ticket, cfg);
      if (!$.T($.at(own, "how"))) {
        $.append(warns, D.nothing_to_review(F, a.ticket, a.base));
      }
      changed = $.arr($.at(own, "files")).filter((p) => $.T(D.is_code(p)));
      for (p of $.iter(changed)) {
        if ($.in_(p, files) || ($.T(t) && $.in_(p, $.at(t, "files")))) {
          continue;
        }
        if ($.ge(D.tier_of(p, rows), 3)) {
          $.append(fails, `${$.str(p)} (Tier 3) changed but is not in the plan`);
        } else {
          $.append(warns, `${$.str(p)} changed but is not in the plan`);
        }
      }
      if ($.T(date)) {
        early = $.arr($.at(own, "commits")).filter((c) => $.lt($.at(c, "date"), date) && $.split(D.git(repo, "show", "--name-only", "--format=", $.at(c, "sha"))).some((p) => $.T(D.is_code(p))));
        for (c of $.iter(early)) {
          $.append(fails, `commit ${$.str($.at(c, "sha"))} (${$.str($.at(c, "date"))}) changes code before the plan was approved on ${$.str(date)}`);
        }
      }
    }
  }
  const status = ($.T(name) ? `approved by ${$.str(name)} on ${$.str(date)}` : "not approved");
  $.print(`${os.path.relpath(path)}: ${$.str($.len(files))} file(s), ${$.str($.sum($.arr($.values(surface)).map((v) => $.len(v))))} test row(s), ${status}`);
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
