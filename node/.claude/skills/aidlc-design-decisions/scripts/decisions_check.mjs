#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-design-decisions/scripts/decisions_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, glob, os, re, sys } = $.std;
const __doc__ = `Check a feature's design note: every decision has real options, a challenge, a person's choice and its ADR.

Usage: decisions_check.mjs --root aidlc/specs/NNN-slug [--file construction/design-note.md]

Reads the \`## Decisions\` table (rows start with \`| D-n\`) and one \`## D-n:\` section per decision.
FAIL: duplicate IDs; unknown status; a Drives ID that is not in the brief (requirements, stories);
      a decision past \`open\` with fewer than two options; a rejected option with no reason;
      a \`chosen\` decision with no \`Chosen by:\` line; a chosen decision with \`ADR needed: yes\` and no
      ADR, or an ADR that does not exist; a Tier 3 decision and no construction/threat-model.md.
WARN: decisions still \`open\` or \`proposed\` (G2 cannot freeze them); a decision past \`open\` with no
      \`Against the favourite\` text; an ADR still \`proposed\`; a Drives cell that names no ID.
Exit 1 on any FAIL. The result is evidence for Gate G2, not an approval.
`;

// shared readers
export const STATUSES = $.tuple(["open", "proposed", "chosen", "deferred"]);
export const DRIVE_ID = String.raw`(?:N?FR-\d+|US-\d+(?:\.\d+)?)`;
export function yes(v) {
  return $.in_($.lower($.strip(v)), $.tuple(["yes", "y", "true"]));
}

/** {D-1: body} for each `## D-n` heading. */
export function decision_sections(text) {
  const out = $.dict();
  for (const part of $.iter($.slice(re.split(String.raw`(?m)^## (?=D-\d+\b)`, text), 1))) {
    $.put(out, re.match(String.raw`D-\d+`, part).group(0), part);
  }
  return out;
}

/** The text under `### <title>` inside one decision section. */
export function sub(body, title) {
  const m = re.search(`(?ms)^###\\s+${$.str(title)}\\s*$(.*?)(?=^###\\s|\\Z)`, body);
  return ($.T(m) ? $.strip(m.group(1)) : "");
}

export function adr_file(adr_dir, adr_id) {
  const num = $.at($.split(adr_id, "-"), 1);
  const hits = $.plus(glob.glob(os.path.join(adr_dir, `${$.str(num)}-*.md`)), glob.glob(os.path.join(adr_dir, `${$.fmt($.int(num), "04d")}-*.md`)));
  return (hits.length > 0 ? $.at(hits, 0) : null);
}

export function main() {
  let r, did, status, drives, body, options, verdict, choice, adrs, f;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { required: true, help: "feature folder, number (003) or name" });
  ap.add_argument("--file", { default: os.path.join("construction", "design-note.md") });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg));
  if (!$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  const path = os.path.join(F, a.file);
  if (!os.path.isfile(path)) {
    sys.exit(`${path} not found: write it with the aidlc-design-decisions skill`);
  }
  const text = S.read(path);
  const rows = S.table_rows(S.section(text, "Decisions"), String.raw`^D-\d+$`);
  if (!$.T(rows)) {
    sys.exit("No decision rows found (the `## Decisions` table needs rows starting with | D-n)");
  }
  const sections = decision_sections(text);
  let known = $.set(S.requirements(F));
  for (const [sid, st] of $.iter($.items(S.stories(F)))) {
    known = $.ior(known, $.set([sid, ...$.arr($.at(st, "acs"))]));
  }
  const adr_dir = aidlc_config.adr_dir(F, cfg);
  const threat_model = os.path.isfile(os.path.join(F, "construction", "threat-model.md"));
  const [fails, warns, seen] = [[], [], $.set()];
  for (r of $.iter(rows)) {
    [did, status] = [$.get(r, "id", ""), $.lower($.strip($.get(r, "status", "")))];
    if ($.in_(did, seen)) {
      $.append(fails, `${$.str(did)}: duplicate ID`);
    }
    $.add(seen, did);
    if (!$.in_(status, STATUSES)) {
      $.append(fails, `${$.str(did)}: status '${status}' is not one of ${$.join(", ", STATUSES)}`);
      continue;
    }
    drives = re.findall(DRIVE_ID, $.get(r, "drives", ""));
    if (!(drives.length > 0)) {
      $.append(warns, `${$.str(did)}: Drives names no FR, NFR or US ID; a decision no requirement forces may not be needed`);
    }
    if ($.T(known)) {
      for (const d of $.iter(drives)) {
        if (!$.in_(d, known)) {
          $.append(fails, `${$.str(did)}: Drives cites ${$.str(d)}, which is not in the brief`);
        }
      }
    }
    if ($.T(yes($.get(r, "tier 3", ""))) && !threat_model) {
      $.append(fails, `${$.str(did)}: Tier 3 decision but no construction/threat-model.md (run aidlc-threat-model)`);
    }
    if ($.in_(status, $.tuple(["open", "proposed"]))) {
      $.append(warns, `${$.str(did)}: still ${status}; G2 cannot freeze a spec with it`);
    }
    if (status === "open") {
      continue;
    }
    body = $.get(sections, did, "");
    if (!$.T(body)) {
      $.append(fails, `${$.str(did)}: no \`## ${$.str(did)}:\` section with the options`);
      continue;
    }
    options = S.table_rows(sub(body, "Options"), "^[A-Z]$");
    if (status !== "deferred" && $.len(options) < 2) {
      $.append(fails, `${$.str(did)}: ${$.str($.len(options))} option(s); write at least two viable ones`);
    }
    for (const o of $.iter(options)) {
      verdict = $.strip($.get(o, "verdict", ""));
      if (($.startswith($.lower(verdict), "rejected") && $.len($.strip($.at($.split(verdict, ":", 1), -1))) < 3) || $.lower(verdict) === "rejected") {
        $.append(fails, `${$.str(did)}: option ${$.str($.get(o, "option", "?"))} is rejected without a reason`);
      }
    }
    if (!$.T(sub(body, "Against the favourite"))) {
      $.append(warns, `${$.str(did)}: no \`Against the favourite\` (dispatch aidlc-design-critic-agent in challenge mode)`);
    }
    if (status === "chosen") {
      choice = sub(body, "Choice");
      if (!$.T(re.search(String.raw`Chosen by:\s*\S`, choice)) || $.T(re.search(String.raw`Chosen by:\s*<`, choice))) {
        $.append(fails, `${$.str(did)}: chosen, but no \`Chosen by: <name> on <date>\` line (R4: a person chooses)`);
      }
      adrs = re.findall(String.raw`ADR-\d+`, $.get(r, "adr", ""));
      if ($.T(yes($.get(r, "adr needed", ""))) && !(adrs.length > 0)) {
        $.append(fails, `${$.str(did)}: chosen with ADR needed: yes, but no ADR (run aidlc-adr-records)`);
      }
      for (const adr of $.iter(adrs)) {
        f = adr_file(adr_dir, adr);
        if (!$.T(f)) {
          $.append(fails, `${$.str(did)}: ${$.str(adr)} has no file in ${os.path.relpath(adr_dir)}`);
        } else if ($.T(re.search(String.raw`(?mi)^\**Status:?\**:?\s*proposed`, S.read(f)))) {
          $.append(warns, `${$.str(did)}: ${$.str(adr)} is still proposed; the Architect accepts it`);
        }
      }
    }
  }
  $.print((`${$.str($.len(rows))} decisions: ` + $.join(", ", $.arr(STATUSES).map((s) => `${$.str($.sum($.arr(rows).filter((r) => $.lower($.get(r, "status", "")) === s).map((r) => 1)))} ${$.str(s)}`))));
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
