#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-workflow-status/scripts/aidlc_curate.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "./aidlc_rt.mjs";
import * as S from "./aidlc_specs.mjs";
import * as aidlc_config from "./aidlc_config.mjs";
const { datetime, glob, os, re } = $.std;
/*Shared readers for the Phase 5 (Curate) checkers: time helpers, defects across
features, the learned-rules library and the curate folder.

Not a command. Imported by log_scan.mjs, incident_triage.mjs, pir_check.mjs, rule_eval.mjs, learn_metrics.mjs,
instruction_check.mjs, doc_drift.mjs, debt_scan.mjs and curate_dashboard.mjs. Standard library only.

Settings come from `[curate]` in aidlc/config.toml (defaults here):
  dir = "aidlc/curate"            baseline, triage drafts, the dashboard, instruction reviews
  instruction_review_days = 90    how old the last instruction-file review may be
  correction_review_days = 180    a learned correction older than this is re-checked */

export const DEFAULTS = $.dict({ dir: "aidlc/curate", instruction_review_days: 90, correction_review_days: 180 });
export const LEARNED = ".claude/skills/aidlc-code-review/references/learned-rules.md";
export const EVALS = ".claude/skills/aidlc-code-review/evals";
export function settings(cfg) {
  const out = $.dict(DEFAULTS);
  $.update(out, $.or($.get($.or(cfg, () => $.dict()), "curate", $.dict()), () => $.dict()));
  return out;
}

export function curate_dir(cfg, ...parts) {
  return os.path.join($.get(cfg, "_repo_root", "."), $.at(settings(cfg), "dir"), ...$.arr(parts));
}

// --- time ---------------------------------------------------------------------------------------
export function iso(dt) {
  return dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S");
}

/** '2026-12-17T10:00', '2026-12-17 10:00' or 'now' -> aware datetime (UTC when no zone). */
export function parse_when(s) {
  if ($.in_(s, $.tuple([null, "", "now"]))) {
    return datetime.datetime.now(datetime.timezone.utc);
  }
  const d = datetime.datetime.fromisoformat($.replace($.replace(s, " ", "T"), "Z", "+00:00"));
  return ($.T(d.tzinfo) ? d : $.replace(d, { tzinfo: datetime.timezone.utc }));
}

export function parse_span(s) {
  const m = re.fullmatch(String.raw`(\d+)\s*([mhd])`, $.or(s, () => ""));
  if (!$.T(m)) {
    throw $.error(new $.ValueError(`'${$.str(s)}' is not a span like 30m, 24h or 7d`));
  }
  return datetime.timedelta({ ...$.kwobj($.dict([[$.at($.dict({ m: "minutes", h: "hours", d: "days" }), m.group(2)), $.int(m.group(1))]])) });
}

/** The first src/ frame of a stack, as file:line only: never the message, which may carry data. */
export function frame(stack) {
  const m = re.search(String.raw`(src/[\w./-]+\.tsx?):(\d+)`, $.or(stack, () => ""));
  return ($.T(m) ? `${$.str(m.group(1))}:${$.str(m.group(2))}` : "?");
}

// --- features, defects, flags --------------------------------------------------------------------
export function features(cfg) {
  return S.feature_folders(aidlc_config.specs_root(cfg));
}

export function all_defects(cfg) {
  let t, field, env, date;
  const out = [];
  for (const F of $.iter(features(cfg))) {
    for (const d of $.iter(S.defects(F))) {
      t = S.read($.at(d, "file"));
      field = (n) => $.strip($.at($.or(re.search(`(?mi)^${$.str(n)}:\\s*(.+)`, t), () => [null, ""]), 1));
      env = re.search(String.raw`(?i)Environment:\s*([^|\n]+)`, t);
      date = re.search(String.raw`(?i)\bDate:\s*(\d{4}-\d{2}-\d{2})`, t);
      $.update(d, $.dict({
        feature: os.path.basename(F), class: $.strip($.strip($.lower(field("Defect class")), "-")),
        env: ($.T(env) ? $.lower($.strip(env.group(1))) : ""), date: ($.T(date) ? date.group(1) : ""),
        escaped: ($.bool(re.search(String.raw`(?i)^Escaped:\s*yes`, t, re.M)) || $.bool($.and(env, () => re.search(String.raw`(?i)\b(production|main|user)\b`, env.group(1))))),
      }));
      $.append(out, d);
    }
  }
  return out;
}

/** [{id, rule, class, source, added, status, enforced, applies, pattern}] from the review agent's learned-rules
 * library. status: proposed | active | retired. applies: globs, `!glob` excludes. */
export function learned_rules(repo) {
  let pat;
  const out = [];
  for (const r of $.iter(S.table_rows(S.read(os.path.join(repo, LEARNED)), String.raw`^LR-\d+$`))) {
    pat = $.strip($.get(r, "pattern", ""));
    $.append(out, $.dict({
      id: $.get(r, "id", ""), rule: $.get(r, "rule", ""), class: $.lower($.strip($.get(r, "class", ""))),
      source: $.get(r, "source", ""), added: $.strip($.get(r, "added", "")),
      status: $.lower($.strip($.get(r, "status", "active"))),
      enforced: $.lower($.strip($.get(r, "enforced by", $.get(r, "enforced", "")))),
      applies: $.split($.get(r, "applies to", "")).filter((g) => !$.in_($.strip(g, "`"), $.tuple(["", "-"]))).map((g) => $.strip(g, "`")),
      pattern: ($.startswith(pat, "`") && $.endswith(pat, "`") ? $.slice(pat, 1, -1) : ($.in_(pat, $.tuple(["-", ""])) ? "" : pat)),
    }));
  }
  return out;
}

/** fnmatch with `**` spanning folders and `** /` also matching no folder. */
export function glob_match(path, pat) {
  const rx = $.replace($.replace($.replace($.replace(re.escape(pat), String.raw`\*\*/`, "(?:.*/)?"), String.raw`\*\*`, ".*"), String.raw`\*`, "[^/]*"), String.raw`\?`, "[^/]");
  return re.fullmatch(rx, path) != null;
}

export function applies(path, globs) {
  const inc = $.arr(globs).filter((g) => !$.startswith(g, "!"));
  const exc = $.arr(globs).filter((g) => $.startswith(g, "!")).map((g) => $.slice(g, 1));
  return ((!(inc.length > 0) || inc.some((g) => $.T(glob_match(path, g)))) && !exc.some((g) => $.T(glob_match(path, g))));
}

export function postmortems(cfg) {
  const out = [];
  for (const F of $.iter(features(cfg))) {
    for (const p of $.iter($.sorted(glob.glob(os.path.join(F, "operations", "postmortems", "PM-*.md"))))) {
      $.append(out, $.tuple([F, p]));
    }
  }
  return out;
}
