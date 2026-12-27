#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-ticket-contract/scripts/ticket_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, os, re, sys } = $.std;
const __doc__ = `Check a ticket contract (construction/tickets/T-nnn.md): criteria, data touched, tier, flag, rollback.

Usage:
  ticket_check.mjs --root aidlc/specs/NNN-slug --ticket T-003 [--entry] [--repo .]
  ticket_check.mjs --root NNN --all            every ticket of the feature, plus criteria no ticket covers

FAIL: no ticket file or no Status line; a required section (Acceptance criteria, Data touched, Files,
      Risk tier, Flag, Rollback) missing or empty; T-nnn not in construction/tasks.md; a criterion that
      is not in inception/user-stories.md, or whose text differs from it; a level other than unit, int,
      contract or e2e; a data class not in the list; secret-values on a ticket below Tier 3; a cloud-write
      (a write to an external cloud service) whose Data text matches none of the regexes in
      \`[develop] allowed_cloud_writes\` of aidlc/config.toml (default: none, so every cloud-write needs the
      owner's decision first); a declared tier lower than the
      highest tier of its files; no \`Flag:\` line, or \`none\` without a reason; a \`change\` file that does
      not exist, a \`create\` file that already does (unless this feature's own commit added it since the unit's G2).
      --all: a criterion of a task's stories that no ticket covers.
      --entry (Develop entry criteria): G2 not approved for the ticket's unit; Status is not Ready;
      no spec for the unit.
WARN: a criterion not in Given/When/Then form; a platform-write, cloud-write or local-state criterion tested
      only at unit level; a file not in the unit's spec; a task estimated L or XL (slice it thinner);
      a local-state write whose rollback does not mention the state file (the file name pattern is
      \`[develop] state_file_pattern\`; without it the rollback is only checked for "state file" or ".json").
Exit 1 on any FAIL. The result is evidence for Develop entry and Gate G3, not an approval.
`;

// shared readers
export const SECTIONS = $.tuple(["Acceptance criteria", "Data touched", "Files", "Risk tier", "Flag", "Rollback"]);
export const CLASSES = $.tuple(["none", "local-state", "platform-read", "platform-write", "secret-metadata", "secret-values", "cloud-read", "cloud-write"]);
export const BOUNDARY = $.tuple(["platform-write", "cloud-write", "local-state", "platform-read", "cloud-read"]);
export const LEGACY = $.dict({ "cluster-read": "platform-read", "cluster-write": "platform-write", "gcp-read": "cloud-read", "gcp-write": "cloud-write" });  // names before 0.2
export function norm(s) {
  return $.lower($.strip(re.sub("[\\s*_`]+", " ", $.or(s, () => ""))));
}

export function check_one(F, tid, repo, entry, fails, warns, cfg = null) {
  let cid, b, d, c, exists, built, g2;
  const t = D.ticket(F, tid);
  if (!$.T(t)) {
    $.append(fails, `${$.str(tid)}: ${os.path.relpath(D.ticket_path(F, tid))} not found (write it with aidlc-ticket-contract)`);
    return null;
  }
  if (!$.T(S.has_status_line($.at(t, "path")))) {
    $.append(fails, `${$.str(tid)}: no \`Status:\` line`);
  }
  for (const s of $.iter(SECTIONS)) {
    b = D.h2($.at(t, "text"), s);
    if (b == null) {
      $.append(fails, `${$.str(tid)}: no \`## ${$.str(s)}\` section`);
    } else if (!$.strip(re.sub("(?s)<!--.*?-->", "", b))) {
      $.append(fails, `${$.str(tid)}: \`## ${$.str(s)}\` is empty`);
    }
  }
  const task = $.get($.dict($.arr(S.tasks(F)).map((x) => [$.at(x, "id"), x])), tid);
  if (!$.T(task)) {
    $.append(fails, `${$.str(tid)} is not in construction/tasks.md`);
  } else if ($.in_($.upper($.at(task, "est")), $.tuple(["L", "XL"]))) {
    $.append(warns, `${$.str(tid)} is estimated ${$.str($.at(task, "est"))}: slice it thinner so it merges and reverts on its own`);
  }
  // criteria
  const stories = S.stories(F);
  const known = $.dict($.arr($.values(stories)).flatMap((d) => $.arr($.items($.at(d, "acs"))).map(([ac, txt]) => [ac, txt])));
  if (!$.T($.at(t, "criteria"))) {
    $.append(fails, `${$.str(tid)}: the Acceptance criteria table has no US-n.m rows`);
  }
  for (d of $.iter($.at(t, "data"))) {
    $.put(d, "class", $.get(LEGACY, $.at(d, "class"), $.at(d, "class")));
  }
  const classes = $.set($.arr($.at(t, "data")).map((d) => $.at(d, "class")));
  const dev = $.or($.get($.or(cfg, () => $.dict()), "develop", $.dict()), () => $.dict());
  const allowed_writes = $.or($.get(dev, "allowed_cloud_writes", []), () => []);
  const state_rx = (String.raw`(?i)state file|\.json` + ($.T($.get(dev, "state_file_pattern")) ? $.plus("|", $.at(dev, "state_file_pattern")) : ""));
  for ([cid, c] of $.iter($.items($.at(t, "criteria")))) {
    if (!$.in_(cid, known)) {
      $.append(fails, `${$.str(tid)}: ${$.str(cid)} is not in inception/user-stories.md`);
      continue;
    }
    if ($.T($.at(c, "text")) && !$.in_(norm($.at(c, "text")), norm($.at(known, cid))) && !$.in_(norm($.at(known, cid)), norm($.at(c, "text")))) {
      $.append(fails, `${$.str(tid)}: ${$.str(cid)} is reworded; copy it from user-stories.md (a change to it is a CR, R3)`);
    }
    if (!$.T(re.search(String.raw`(?i)\bgiven\b.*\bwhen\b.*\bthen\b`, $.at(known, cid)))) {
      $.append(warns, `${$.str(tid)}: ${$.str(cid)} is not in Given/When/Then form`);
    }
    if (!$.in_($.at(c, "level"), D.LEVELS)) {
      $.append(fails, `${$.str(tid)}: ${$.str(cid)} level '${$.str($.at(c, "level"))}' is not unit, int, contract or e2e`);
    }
  }
  if ($.T($.bitand(classes, $.set(BOUNDARY))) && $.T($.at(t, "criteria")) && $.arr($.values($.at(t, "criteria"))).every((c) => $.at(c, "level") === "unit")) {
    $.append(warns, `${$.str(tid)}: it touches ${$.join(", ", $.sorted($.bitand(classes, $.set(BOUNDARY))))}, yet every criterion is unit-level; a boundary needs an int, contract or e2e test`);
  }
  // data
  if (!$.T($.at(t, "data"))) {
    $.append(fails, `${$.str(tid)}: Data touched has no rows (write \`| none | - | none |\` when it touches nothing)`);
  }
  for (d of $.iter($.at(t, "data"))) {
    if (!$.in_($.at(d, "class"), CLASSES)) {
      $.append(fails, `${$.str(tid)}: data class '${$.str($.at(d, "class"))}' is not one of ${$.join(", ", CLASSES)}`);
    }
    if ($.at(d, "class") === "cloud-write" && !($.arr(allowed_writes).some((rx) => $.T(re.search(rx, $.at(d, "data"), re.I))))) {
      $.append(fails, `${$.str(tid)}: '${$.str($.at(d, "data"))}' is a cloud-service write that is not in [develop] allowed_cloud_writes; it needs the owner's explicit decision before a ticket (Forbidden)`);
    }
  }
  if ($.in_("local-state", classes) && $.arr($.at(t, "data")).some((d) => ($.at(d, "class") === "local-state") && ($.at(d, "access") === "write")) && !$.T(re.search(state_rx, $.at(t, "rollback")))) {
    $.append(warns, `${$.str(tid)}: it writes local state; say in Rollback what happens to the state file after a revert`);
  }
  // files and tier
  const rows = D.tier_rows(repo);
  const spec = ($.T($.at(t, "unit")) ? S.read(os.path.join(F, "construction", $.at(t, "unit"), "spec.md")) : "");
  let top = 1;
  for (const [f, action] of $.iter($.items($.at(t, "files")))) {
    exists = os.path.exists(os.path.join(repo, f));
    if (action === "change" && !exists) {
      $.append(fails, `${$.str(tid)}: ${$.str(f)} is marked change, but it does not exist`);
    } else if (action === "create" && exists && (built = D.built_since_g2(repo, F, $.at(t, "unit"), f)) == null) {
      $.append(warns, `${$.str(tid)}: ${$.str(f)} is marked create and it exists; git cannot tell since when (a shallow clone, or the file is ignored)`);
    } else if (action === "create" && exists && !$.T(built)) {
      $.append(fails, `${$.str(tid)}: ${$.str(f)} is marked create, but it already exists`);
    }
    if ($.T(spec) && !$.in_(f, spec)) {
      $.append(warns, `${$.str(tid)}: ${$.str(f)} is not in ${$.str($.at(t, "unit"))}'s spec; update the spec or drop it`);
    }
    top = $.max(top, D.tier_of(f, rows));
  }
  if (!$.T($.at(t, "files")) && $.T(D.h2($.at(t, "text"), "Files"))) {
    $.append(fails, `${$.str(tid)}: the Files table has no rows`);
  }
  if ($.in_("secret-values", classes)) {
    top = 3;
  }
  if ($.at(t, "tier") == null) {
    $.append(fails, `${$.str(tid)}: Risk tier has no \`Tier: 1|2|3\` line`);
  } else if ($.lt($.at(t, "tier"), top)) {
    $.append(fails, `${$.str(tid)}: declared Tier ${$.str($.at(t, "tier"))}, but its files or data make it Tier ${$.str(top)}`);
  }
  // flag
  if (!$.T($.at(t, "flag"))) {
    $.append(fails, `${$.str(tid)}: no \`Flag:\` line under ## Flag`);
  } else if ($.T(re.match(String.raw`(?i)none\b`, $.at(t, "flag"))) && !$.T(re.match(String.raw`(?i)none\s*[:,-]\s*\S`, $.at(t, "flag")))) {
    $.append(fails, `${$.str(tid)}: \`Flag: none\` needs a reason (\`none: <why it ships whole>\`)`);
  }
  // entry criteria
  if ($.T(entry)) {
    if ($.at(t, "status") !== "ready") {
      $.append(fails, `${$.str(tid)}: Status is '${$.str($.or($.at(t, "status"), () => "missing"))}', not Ready`);
    }
    g2 = $.arr(S.gates(F)).filter((g) => $.at(g, "gate") === "G2" && $.startswith($.at(g, "decision"), "approved") && (!$.T($.at(t, "unit")) || $.in_($.at(t, "unit"), $.get(g, "scope", "")) || !$.T(S.ids("uow", $.get(g, "scope", "")))));
    if (!(g2.length > 0)) {
      $.append(fails, (`${$.str(tid)}: G2 (spec and contract) is not approved for ${$.str($.or($.at(t, "unit"), () => "its unit"))} in gates.md (R1)` + ($.arr(S.gates(F)).some((g) => $.at(g, "gate") === "G2" && $.eq($.at(g, "decision"), S.IN_ADVANCE)) ? ": it was given in advance, and strict mode is on" : "")));
    }
    if ($.T($.at(t, "unit")) && !os.path.isfile(os.path.join(F, "construction", $.at(t, "unit"), "spec.md"))) {
      $.append(fails, `${$.str(tid)}: ${$.str($.at(t, "unit"))} has no spec.md (aidlc-agent-spec)`);
    }
  }
  return t;
}

export function main() {
  let tdir, ids, got, covered, stories, need, ac, t;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { required: true, help: "feature folder, number (003) or name" });
  ap.add_argument("--ticket", { help: "T-nnn" });
  ap.add_argument("--all", { action: "store_true", help: "every ticket, and criteria no ticket covers" });
  ap.add_argument("--entry", { action: "store_true", help: "also the Develop entry criteria" });
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = $.or(a.repo, () => $.get(cfg, "_repo_root", "."));
  const F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg));
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  if (!$.T(a.ticket) && !$.T(a.all)) {
    sys.exit("name a --ticket T-nnn or pass --all");
  }
  const [fails, warns] = [[], []];
  if ($.T(a.all)) {
    tdir = os.path.join(F, "construction", "tickets");
    ids = (os.path.isdir(tdir) ? $.sorted($.arr(os.listdir(tdir)).filter((f) => $.T(re.match(String.raw`T-\d+\.md$`, f))).map((f) => $.slice(f, null, -3))) : []);
    if (!(ids.length > 0)) {
      $.append(fails, "no tickets in construction/tickets/ (slice the spec with aidlc-ticket-contract)");
    }
    got = ids.map((i) => check_one(F, i, repo, a.entry, fails, warns, cfg));
    covered = $.set(got.filter((t) => $.T(t)).flatMap((t) => $.list($.at(t, "criteria"))));
    stories = S.stories(F);
    need = $.set($.arr(S.tasks(F)).flatMap((task) => $.arr($.at(task, "stories")).flatMap((sid) => $.list($.get($.get(stories, sid, $.dict()), "acs", $.dict())))));
    for (ac of $.iter($.sorted($.minus(need, covered)))) {
      $.append(fails, `${$.str(ac)} is in a task's story but in no ticket`);
    }
    $.print(`${$.str($.len(ids))} ticket(s), ${$.str($.len(covered))}/${$.str($.len(need))} criteria covered`);
  } else {
    t = check_one(F, a.ticket, repo, a.entry, fails, warns, cfg);
    if ($.T(t)) {
      $.print(`${os.path.relpath($.at(t, "path"))}: ${$.str($.len($.at(t, "criteria")))} criteria, ${$.str($.len($.at(t, "files")))} file(s), Tier ${$.str($.at(t, "tier"))}`);
    }
  }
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
