#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-workflow-status/scripts/aidlc_specs.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "./aidlc_rt.mjs";
import * as aidlc_config from "./aidlc_config.mjs";
const { csv, glob, os, re, subprocess } = $.std;
/*Read one feature's spec folder into plain dicts.

Shared by aidlc_trace.mjs, aidlc_gate.mjs, aidlc_metrics.mjs and aidlc_doctor.mjs, so they all read the
artifacts the same way. No output of its own: import it.

Every function takes the feature folder (aidlc/specs/NNN-slug) and returns an empty value when the
artifact does not exist yet. A missing artifact is a fact to report, not an error. */

export const ID = $.dict({
  ac: String.raw`US-\d+\.\d+`, us: String.raw`US-\d+`, fr: String.raw`FR-\d+`, nfr: String.raw`NFR-\d+`, uow: String.raw`UOW-\d+`,
  tc: String.raw`TC-\d+`, task: String.raw`T-\d+`, def: String.raw`DEF-\d+`, scr: String.raw`SCR-\d+`, adr: String.raw`ADR-\d+`,
  cr: String.raw`CR-\d+`, tm: String.raw`TM-\d+`, pm: String.raw`PM-\d+`, fb: String.raw`FB-\d+`,
  // Phase 1 Analyze: sources, extracted statements, themes, contradictions, gaps, risks, questions
  src: String.raw`SRC-\d+`, ex: String.raw`EX-\d+`, th: String.raw`TH-\d+`, con: String.raw`CON-\d+`, gap: String.raw`GAP-\d+`,
  rk: String.raw`RK-\d+`, oq: String.raw`OQ-\d+`, dec: String.raw`DEC-\d+`,
});
export const OPEN_DEFECT = $.tuple(["open", "in-progress", "fixed", "reopened"]);
export function read(path) {
  let f;
  if (!os.path.isfile(path)) {
    return "";
  }
  const $$1 = $.open(path, { encoding: "utf-8", errors: "ignore" });
  f = $.enter($$1);
  try {
    return f.read();
  } finally {
    $.exit($$1);
  }
}

export function write(path, text) {
  let f;
  const $$2 = $.open(path, "w", { encoding: "utf-8" });
  f = $.enter($$2);
  try {
    f.write(text);
  } finally {
    $.exit($$2);
  }
}

/** Every ID of one kind in a text, in order, without repeats. A range `TC-030..TC-035` is expanded. */
export function ids(kind, text) {
  let pre, lo, _, hi, $$3;
  const pat = $.at(ID, kind);
  for (const [a, b] of $.iter(re.findall(`\\b(${$.str(pat)})\\s*\\.\\.\\s*(${$.str(pat)})\\b`, text))) {
    [[pre, lo], [_, hi]] = [$.rsplit(a, "-", 1), $.rsplit(b, "-", 1)];
    if ($.isdigit(lo) && $.isdigit(hi) && ($.lt(0, ($$3 = $.minus($.int(hi), $.int(lo)))) && $.lt($$3, 500))) {
      text = $.iadd(text, (" " + $.join(" ", $.arr($.range($.int(lo), $.plus($.int(hi), 1))).map((n) => `${$.str(pre)}-${$.fmt(n, `0${$.str($.len(lo))}d`)}`))));
    }
  }
  const out = [];
  for (const m of $.iter(re.findall((kind !== "us" ? `(?<![\\w/])${$.str(pat)}\\b` : `(?<![\\w/])${$.str(pat)}\\b(?!\\.\\d)`), text))) {
    if (!$.in_(m, out)) {
      $.append(out, m);
    }
  }
  return out;
}

/** A table row's cells; `\|` is a literal pipe inside a cell, as GitHub renders it. */
export function cells(line) {
  let body = $.strip(line);
  body = ($.startswith(body, "|") ? $.slice(body, 1) : body);
  body = ($.endswith(body, "|") && !$.endswith(body, String.raw`\|`) ? $.slice(body, null, -1) : body);
  return re.split(String.raw`(?<!\\)\|`, body).map((c) => $.replace($.strip(c), String.raw`\|`, "|"));
}

export const RULE_ROW = re.compile(String.raw`^\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?$`);
/** Markdown table rows whose first cell matches, as dicts keyed by the lower-cased header. The header is the row above
 * the `|---|` line, so a row that does not match is skipped and never taken for the header of the rows below it. Inside a
 * table, a row of dashes is a row with nothing in it; a second header needs a full `---` and must not be a row we look for. */
export function table_rows(text, first_col_re) {
  let [header, ruled, out] = [null, false, []];
  const lines = $.splitlines(text).map((ln) => $.strip(ln));
  for (const [s, below] of $.iter($.zip(lines, $.plus($.slice(lines, 1), [""])))) {
    if (!$.startswith(s, "|")) {
      [header, ruled] = $.unpack(($.T(s) ? $.tuple([header, ruled]) : $.tuple([null, false])), 2);
    } else if ($.T($.match(RULE_ROW, s))) {
      ruled = $.bool(header);
    } else if ($.startswith(below, "|") && $.T($.match(RULE_ROW, below)) && (!$.T(ruled) || ($.in_("---", below) && (!$.T(re.match(first_col_re, $.at(cells(s), 0))) || $.lower($.at(cells(s), 0)) === $.at(header, 0))))) {
      [header, ruled] = [$.arr(cells(s)).map((x) => $.lower(x)), false];
    } else if ($.T(re.match(first_col_re, $.at(cells(s), 0)))) {
      if ($.T(header)) {
        $.append(out, $.dict($.zip(header, cells(s))));
      }
    } else if (!$.T(ruled)) {
      // a table written without its `|---|` line
      header = $.arr(cells(s)).map((x) => $.lower(x));
    }
  }
  return out;
}

/** missing, draft or validated, from the document's `Status:` line. */
export function doc_state(path) {
  if (!os.path.isfile(path)) {
    return "missing";
  }
  const m = re.search(String.raw`(?mi)^Status:\s*([A-Za-z]+)`, read(path));
  return ($.T(m) && $.startswith($.lower(m.group(1)), "valid") ? "validated" : "draft");
}

export function has_status_line(path) {
  return $.bool(re.search(String.raw`(?mi)^Status:\s*\S`, read(path)));
}

/** {US-001: {title, priority, traces: [FR/NFR ids], acs: {US-001.1: text}}} */
export function stories(feature) {
  return stories_in(os.path.join(feature, "inception", "user-stories.md"));
}

/** stories() of one user-stories.md. Every checker reads stories through here: a shape one of them could not read
 * counted as "no criteria", and then its coverage check passed on nothing. */
export function stories_in(path) {
  let head, sid, pr, tr, acs, given, on, heading, notes, m;
  const out = $.dict();
  for (const part of $.iter($.slice(re.split(String.raw`(?m)^##\s+(?=US-\d+)`, read(path)), 1))) {
    head = $.at($.splitlines(part), 0);
    sid = re.match(String.raw`US-\d+`, head).group(0);
    pr = re.search(String.raw`\*\*Priority:\*\*\s*(\w+)`, part);
    tr = re.search(String.raw`\*\*Traces to:\*\*\s*(.+)`, part);
    [acs, given, on, heading, notes] = [$.dict(), $.dict(), false, false, false];
    for (const line of $.iter($.splitlines(part))) {
      // What a story says under Notes is about its criteria, and is not one of them.
      if ($.T(re.match(String.raw`(?i)(?:(?:#{3,}\s*|\*\*)notes?\b|notes?\s*:)`, line))) {
        [on, notes] = [false, true];
        continue;
      }
      if (notes && !$.T(re.match(String.raw`(?i)(?:#{3,}\s*|\*\*)?acceptance criteria`, line))) {
        continue;
      }
      // A list item that starts with its own id is a criterion, with or without the heading. The first reading of
      // an id stands: a later line that starts with it only mentions it.
      m = re.match(`^\\s*(?:\\d+\\.|[-*])\\s+(?:\\*\\*)?(${$.str(sid)}\\.\\d+):?(?:\\*\\*)?:?\\s+(.+)`, line);
      if ($.T(m)) {
        $.setdefault(acs, m.group(1), $.strip(m.group(2)));
        continue;
      }
      if ($.T(re.search("acceptance criteria", line, re.I))) {
        [on, heading, notes] = [true, true, false];
        continue;
      }
      m = re.match(String.raw`^\s*(\d+)\.\s+(.+)`, line);
      if ($.T(m) && $.T(re.match(String.raw`(?:\*\*)?Given\b`, m.group(2)))) {
        $.setdefault(given, `${$.str(sid)}.${$.str(m.group(1))}`, $.strip(m.group(2)));
      }
      if (on) {
        if ($.T(m)) {
          $.setdefault(acs, `${$.str(sid)}.${$.str(m.group(1))}`, $.strip(m.group(2)));
        } else if ($.startswith(line, "**") && $.T(acs)) {
          on = false;
        }
      }
    }
    if (!heading || !$.T(acs)) {
      // written without the heading: its Given/When/Then items are criteria too
      for (const [ac, text] of $.iter($.items(given))) {
        $.setdefault(acs, ac, text);
      }
      acs = $.dict($.sorted($.items(acs), { key: (kv) => $.int($.at($.rsplit($.at(kv, 0), ".", 1), 1)) }));
    }
    $.put(out, sid, $.dict({
      title: $.strip($.lstrip($.slice(head, $.len(sid)), ": ")), priority: ($.T(pr) ? pr.group(1) : "?"),
      traces: ($.T(tr) ? $.plus(ids("fr", tr.group(1)), ids("nfr", tr.group(1))) : []), acs: acs,
    }));
  }
  return out;
}

/** Must, or no priority written: what nobody ranked is not optional. */
export function is_must(story) {
  return ($.at(story, "priority") === "?" || $.startswith($.lower($.at(story, "priority")), "must"));
}

/** {FR-001: {text, priority}, NFR-001: {...}} from the requirement tables, or from a list (`- FR-001 ...`) under a
 * heading that says Requirements, Functional or Non-functional. */
export function requirements(feature) {
  let pr, vals;
  const [out, text] = [$.dict(), read(os.path.join(feature, "inception", "requirements.md"))];
  for (const part of $.iter($.slice(re.split("(?m)^## ", text), 1))) {
    if ($.T(re.search("(?i)requirement|functional", $.at($.splitlines(part), 0)))) {
      for (const m of $.iter(re.finditer(String.raw`(?m)^[-*]\s+(?:\*\*)?(N?FR-\d+):?(?:\*\*)?:?\s+(.+(?:\n[ \t]+\S.*)*)`, part))) {
        pr = re.search(String.raw`\b(Must|Should|Could|Won't)\b`, m.group(2));
        $.setdefault(out, m.group(1), $.dict({ text: $.join(" ", $.split(m.group(2))), priority: ($.T(pr) ? pr.group(1) : "?") }));
      }
    }
  }
  for (const r of $.iter(table_rows(text, String.raw`^N?FR-\d+$`))) {
    vals = $.list($.values(r));
    pr = $.first(vals, (v) => ($.in_(v, $.tuple(["Must", "Should", "Could", "Won't"]))), (v) => v, "?");
    $.put(out, $.at(vals, 0), $.dict({ text: ($.len(vals) > 1 ? $.max($.slice(vals, 1), { key: $.len }) : ""), priority: pr }));
  }
  return out;
}

/** The body of the first `## ` section whose heading contains the title (case ignored). */
export function section(text, title) {
  for (const part of $.iter($.slice(re.split("(?m)^## ", text), 1))) {
    if ($.in_($.lower(title), $.lower($.at($.splitlines(part), 0)))) {
      return part;
    }
  }
  return "";
}

/** Rows of the requirements' "Open questions" table that are not marked resolved, answered or closed. In the question
 * itself the word counts only as a mark, starting a sentence: "has not accepted the terms?" is still open. */
export function open_questions(feature) {
  const rows = table_rows(section(read(os.path.join(feature, "inception", "requirements.md")), "open questions"), String.raw`^(OQ|Q)-?[\d.]+`);
  const word = String.raw`(resolved|answered|closed|accepted|deferred)\b`;
  function closed(column, cell) {
    if (!$.in_("question", column)) {
      return re.search(word, cell, re.I);
    }
    const marks = re.finditer((String.raw`(?:^|[.?!]\s+|[-:(—]\s*|\*\*|~~)` + word), cell, re.I);
    return $.arr(marks).some((m) => $.isupper($.at(m.group(1), 0)));
  }
  return $.arr(rows).filter((r) => !($.arr($.items(r)).some(([k, v]) => $.T(closed(k, v)))));
}

/** Ids of the assumptions (A-n, in a table or a list) that say nowhere that a person confirmed them. */
export function unvalidated(feature) {
  const part = section(read(os.path.join(feature, "inception", "requirements.md")), "assumptions");
  const rows = $.dict($.arr(table_rows(part, String.raw`^A-\d+$`)).flatMap((r) => [$.next($.iter($.values(r)))].map((r_id) => [r_id, $.get(r, "validated", "")])));
  for (const m of $.iter(re.finditer(String.raw`(?m)^[-*]\s+(?:\*\*)?(A-\d+)\b(.*(?:\n[ \t]+\S.*)*)`, part))) {
    $.setdefault(rows, m.group(1), $.at($.or(re.search(String.raw`(?i)[^.;(]*\b(?:validated|confirmed)\b[^.;)]*`, m.group(2)), () => [""]), 0));
  }
  return $.arr($.items(rows)).filter(([i, said]) => !$.T(re.search(String.raw`(?i)\b(yes|validated|confirmed|accepted)\b`, said)) || $.T(re.search(String.raw`(?i)\b(not|un)\s*-?(validated|confirmed|accepted)\b`, said))).map(([i, said]) => i);
}

export function _inception_rows(feature, name, first_col_re, title = null) {
  const text = read(os.path.join(feature, "inception", name));
  return table_rows(($.T(title) ? section(text, title) : text), first_col_re);
}

/** Rows of inception/sources.md (SRC-nn), keyed by the lower-cased header. */
export function sources(feature) {
  return _inception_rows(feature, "sources.md", String.raw`^SRC-\d+$`);
}

/** Rows of inception/extracted.md (EX-nnn): kind, statement, source, speaker, quote, confidence, used by. */
export function extracted(feature) {
  return _inception_rows(feature, "extracted.md", String.raw`^EX-\d+$`);
}

/** Theme rows (TH-n) of inception/research-synthesis.md. */
export function themes(feature) {
  return _inception_rows(feature, "research-synthesis.md", String.raw`^TH-\d+$`);
}

/** Contradiction rows (CON-n) of inception/research-synthesis.md. */
export function contradictions(feature) {
  return _inception_rows(feature, "research-synthesis.md", String.raw`^CON-\d+$`);
}

/** Gap rows (GAP-nn) of inception/gap-analysis.md. */
export function gaps(feature) {
  return _inception_rows(feature, "gap-analysis.md", String.raw`^GAP-\d+$`);
}

/** Decision rows (DEC-n) of inception/validation.md: conflicts and questions settled by a named person. */
export function decisions(feature) {
  return _inception_rows(feature, "validation.md", String.raw`^DEC-\d+$`);
}

/** Risk register rows (RK-nn) in the Risks section of inception/requirements.md. */
export function risks(feature) {
  return _inception_rows(feature, "requirements.md", String.raw`^RK-\d+$`, "risks");
}

/** Every OQ-n defined in the requirements' open questions table (open or closed). */
export function question_ids(feature) {
  const rows = table_rows(section(read(os.path.join(feature, "inception", "requirements.md")), "open questions"), String.raw`^OQ-\d+$`);
  return $.arr(rows).map((r) => $.at($.list($.values(r)), 0));
}

/** {UOW-1: {title, stories: [US ids], nfrs: [NFR ids]}} */
export function units(feature) {
  let head, uid, st, nf;
  const out = $.dict();
  const text = read(os.path.join(feature, "inception", "units-of-work.md"));
  for (const part of $.iter($.slice(re.split(String.raw`(?m)^##\s+(?=UOW-\d+)`, text), 1))) {
    head = $.at($.splitlines(part), 0);
    uid = re.match(String.raw`UOW-\d+`, head).group(0);
    st = re.search(String.raw`\*\*Stories:\*\*\s*(.+)`, part);
    nf = re.search(String.raw`\*\*Applicable NFRs:\*\*\s*(.+)`, part);
    $.put(out, uid, $.dict({
      title: $.strip(re.sub(String.raw`\s*\(build order.*`, "", $.lstrip($.slice(head, $.len(uid)), ": "))),
      stories: ($.T(st) ? ids("us", st.group(1)) : []), nfrs: ($.T(nf) ? ids("nfr", nf.group(1)) : []),
    }));
  }
  return out;
}

/** The runbook files: operations/runbooks/*.md, and operations/runbook*.md of a feature that needs only one or two. */
export function runbooks(feature) {
  const at = os.path.join(feature, "operations");
  return $.sorted($.plus(glob.glob(os.path.join(at, "runbooks", "*.md")), glob.glob(os.path.join(at, "runbook*.md"))));
}

/** {SCR-001: {file, acs: [AC ids the spec cites], html: bool}} */
export function screens(feature) {
  let sid, html, acs;
  const out = $.dict();
  for (const f of $.iter($.sorted(glob.glob(os.path.join(feature, "design", "screens", "**", "SCR-*.md"), { recursive: true })))) {
    sid = re.match(String.raw`SCR-\d+`, os.path.basename(f)).group(0);
    html = glob.glob(os.path.join(feature, "design", "html", $.plus(sid, "-*.html")));
    acs = ids("ac", read(f));
    for (const h of $.iter(html)) {
      for (const attr of $.iter(re.findall("data-ac=\"([^\"]*)\"", read(h)))) {
        acs = $.iadd(acs, $.arr(ids("ac", attr)).filter((a) => !$.in_(a, acs)));
      }
    }
    $.put(out, sid, $.dict({ file: f, acs: acs, html: $.bool(html) }));
  }
  return out;
}

/** [{id, stories, file}] from OpenAPI (operationId + x-story) and .proto (rpc + a `// US-nnn` comment). */
export function operations(feature) {
  let i, op, xs, lines, api, ln, m, near;
  const out = [];
  for (const f of $.iter($.sorted(glob.glob(os.path.join(feature, "construction", "*", "openapi.y*ml"))))) {
    for (const block of $.iter($.slice(re.split(String.raw`(?m)^(?=\s+operationId:)`, read(f)), 1))) {
      op = re.match(String.raw`\s+operationId:\s*(\S+)`, block);
      xs = re.search(String.raw`x-story:\s*(\[[^\]]*\]|.+)`, block);
      $.append(out, $.dict({ id: op.group(1), stories: ($.T(xs) ? ids("us", xs.group(1)) : []), file: f }));
    }
  }
  for (const f of $.iter($.sorted(glob.glob(os.path.join(feature, "construction", "*", "*.proto"))))) {
    lines = $.splitlines(read(f));
    // A .proto has no x-story field: the story is in a comment above the rpc, or in the RPC
    // table of the api.md next to it (first cell is the RPC name).
    api = $.dict($.splitlines(read(os.path.join(os.path.dirname(f), "api.md"))).filter((ln) => $.startswith($.strip(ln), "| `")).map((ln) => [$.at($.split($.strip($.at(cells(ln), 0), "` "), "."), -1), ln]));
    for ([i, ln] of $.iter($.enumerate(lines))) {
      m = re.match(String.raw`\s*rpc\s+(\w+)`, ln);
      if ($.T(m)) {
        near = $.join(" ", $.arr($.slice(lines, $.max(0, $.minus(i, 4)), $.plus(i, 1))).filter((x) => $.in_("//", x)));
        $.append(out, $.dict({ id: m.group(1), stories: $.or(ids("us", near), () => ids("us", $.get(api, m.group(1), ""))), file: f }));
      }
    }
  }
  return out;
}

export const NA_SCREEN = re.compile(String.raw`\bno (?:screen|ui)\b`, re.I);
export const NA_API = re.compile(String.raw`\bno (?:api|operation|rpc|unit design)\b`, re.I);
export const NA_STORY = re.compile(String.raw`\bno story\b`, re.I);
/** What the owners marked as needing no screen or no API, so the trace shows n/a instead of a gap.
 *
 * - No screen: a line saying "no UI" or "no screen" with US-nnn in design/flows.md or design/design-brief.md
 *   (the Designer; design_trace.mjs reads the same lines).
 * - No API: a line saying "no API", "no RPC", "no operation" or "no unit design" with US-nnn or UOW-n in
 *   construction/architecture.md, construction/<unit>/api.md or construction/trace-notes.md (the Architect;
 *   trace-notes.md is for notes added after Spec Freeze, so a validated document stays untouched). A unit
 *   named there needs no API operation for its stories and no unit design folder.
 * - No story: a line saying "no story" with FR-nnn in inception/trace-notes.md (the Product Owner), for a
 *   requirement that is a constraint on the work, such as a build order, rather than something a user does.
 * Returns {"screen": {US: line}, "operation": {US: line}, "units": {UOW: line}, "story": {FR: line}}. */
export function not_applicable(feature) {
  let f;
  const out = $.dict({ screen: $.dict(), operation: $.dict(), units: $.dict(), story: $.dict() });
  for (const ln of $.iter($.splitlines(read(os.path.join(feature, "inception", "trace-notes.md"))))) {
    if ($.T($.search(NA_STORY, ln))) {
      for (const fid of $.iter(re.findall(String.raw`FR-\d+`, ln))) {
        $.setdefault($.at(out, "story"), fid, $.slice($.strip(ln), null, 100));
      }
    }
  }
  for (f of $.iter($.tuple(["flows.md", "design-brief.md"]))) {
    for (const ln of $.iter($.splitlines(read(os.path.join(feature, "design", f))))) {
      if ($.T($.search(NA_SCREEN, ln))) {
        for (const sid of $.iter(re.findall(String.raw`US-\d+`, ln))) {
          $.setdefault($.at(out, "screen"), sid, $.slice($.strip(ln), null, 100));
        }
      }
    }
  }
  const files = $.plus($.arr($.tuple(["architecture.md", "trace-notes.md"])).map((f) => os.path.join(feature, "construction", f)), $.sorted(glob.glob(os.path.join(feature, "construction", "*", "api.md"))));
  for (f of $.iter(files)) {
    for (const ln of $.iter($.splitlines(read(f)))) {
      if ($.T($.search(NA_API, ln))) {
        for (const sid of $.iter(re.findall(String.raw`US-\d+`, ln))) {
          $.setdefault($.at(out, "operation"), sid, $.slice($.strip(ln), null, 100));
        }
        for (const uid of $.iter(re.findall(String.raw`UOW-\d+`, ln))) {
          $.setdefault($.at(out, "units"), uid, $.slice($.strip(ln), null, 100));
        }
      }
    }
  }
  for (const [uid, d] of $.iter($.items(units(feature)))) {
    if ($.in_(uid, $.at(out, "units"))) {
      for (const sid of $.iter($.at(d, "stories"))) {
        $.setdefault($.at(out, "operation"), sid, $.at($.at(out, "units"), uid));
      }
    }
  }
  return out;
}

/** The test case table(s) of a test-cases.md as written, one dict per TC row, keyed by the lower-cased header. */
export function test_case_rows(path) {
  return table_rows(read(path), String.raw`^TC-\d+`);
}

/** The AC and NFR ids a test case row says it proves, in its Covers or Proves column. */
export function covered(row) {
  const cov = $.or($.get(row, "covers"), () => $.or($.get(row, "proves"), () => ""));
  return $.plus(ids("ac", cov), ids("nfr", cov));
}

/** [{id, covers: [AC and NFR ids], priority, type, level, auto, title}] */
export function test_cases(feature) {
  return $.arr(test_case_rows(os.path.join(feature, "qa", "test-cases.md"))).map((r) => $.dict({
    id: $.get(r, "id", ""), covers: covered(r), title: $.or($.get(r, "title"), () => $.get(r, "case", "")),
    priority: $.get(r, "priority", "?"), type: $.get(r, "type", ""), level: $.get(r, "level", ""),
    auto: $.get(r, "auto", ""),
  }));
}

/** {TC-001: latest row} from qa/results.csv (the last row per test case wins). */
export function results(feature) {
  let f;
  const [path, out] = [os.path.join(feature, "qa", "results.csv"), $.dict()];
  if (os.path.isfile(path)) {
    const $$4 = $.open(path, { newline: "", encoding: "utf-8" });
    f = $.enter($$4);
    try {
      for (const row of $.iter(csv.DictReader(f))) {
        if ($.T($.get(row, "tc"))) {
          $.put(out, $.strip($.at(row, "tc")), row);
        }
      }
    } finally {
      $.exit($$4);
    }
  }
  return out;
}

/** [{id, title, status, severity, tcs, acs, file}] */
export function defects(feature) {
  let t, field, head;
  const out = [];
  for (const f of $.iter($.sorted(glob.glob(os.path.join(feature, "qa", "defects", "DEF-*.md"))))) {
    t = read(f);
    field = (name) => $.strip($.at($.or(re.search(`(?mi)^${$.str(name)}:\\s*(.+)`, t), () => [null, ""]), 1));
    head = re.match(String.raw`#\s*(DEF-\d+):?\s*(.*)`, t);
    $.append(out, $.dict({
      id: ($.T(head) ? head.group(1) : $.slice(os.path.basename(f), null, 8)), title: ($.T(head) ? head.group(2) : ""),
      status: ($.T(field("Status")) ? $.lower($.at($.split(field("Status")), 0)) : "?"),
      severity: ($.T(field("Severity")) ? $.at($.split(field("Severity")), 0) : "?"),
      tcs: ids("tc", field("Test case")), acs: ids("ac", field("Acceptance criterion")), file: f,
    }));
  }
  return out;
}

export const SAME_STATUS = $.dict({
  doing: "in-progress", wip: "in-progress", started: "in-progress", ongoing: "in-progress", active: "in-progress",
  finished: "done", complete: "done", completed: "done", built: "done", open: "todo", ready: "todo", planned: "todo",
  waiting: "blocked",
});
/** todo, in-progress, done or blocked for the word in a task's Status cell; a word nobody knows is returned as written.
 * Every reader asks here: one that took `doing` for `todo` offered a running task as the next one to start. */
export function task_status(said) {
  const word = (re.sub(String.raw`[\s_]+`, "-", $.lower($.strip($.strip($.or(said, () => "")), "*`"))) || "todo");
  return $.get(SAME_STATUS, word, word);
}

/** [{id, title, unit, stories, nfrs, depends, est, status, refs}] */
export function tasks(feature) {
  const out = [];
  for (const r of $.iter(table_rows(read(os.path.join(feature, "construction", "tasks.md")), String.raw`^T-\d+$`))) {
    $.setdefault(r, "depends", $.get(r, "depends on"));  // the small-change lane's shorter table
    if (!$.in_("est", r) && $.at(r, "depends") == null) {
      continue;
    }
    $.put(r, "depends", $.or($.at(r, "depends"), () => ""));
    $.append(out, $.dict({
      id: $.get(r, "id", ""), title: $.or($.get(r, "title"), () => $.get(r, "task", "")), unit: $.get(r, "unit", ""),
      stories: ids("us", $.get(r, "stories", "")), nfrs: ids("nfr", $.get(r, "nfrs", "")),
      depends: ids("task", $.get(r, "depends", "")), est: $.get(r, "est", ""),
      status: task_status($.get(r, "status")),
      refs: $.get(r, "refs", ""),
    }));
  }
  return out;
}

/** {T-nnn: [short hash, ...]} for this feature's tasks named in commit messages on `branch`, newest first.
 *
 * A commit names a task of feature NNN when its message says "NNN/T-007" (the trailer
 * "Task: NNN/T-007" from aidlc-task-implementation), or says a bare "T-007" and changes files in the
 * feature's own folder (task IDs are per feature, so a bare ID elsewhere may be another feature's).
 * Empty when there is no git or no such branch: the check is a hint, never a failure. */
export function task_commits(feature, branch = "main") {
  let top, log, parts, sha, msg, files, named;
  feature = os.path.abspath(feature);
  const num = $.slice(os.path.basename(feature), null, 3);
  try {
    top = $.strip(subprocess.run(["git", "-C", feature, "rev-parse", "--show-toplevel"], { capture_output: true, text: true, timeout: 10 }).stdout);
    if (!top) {
      return $.dict();
    }
    log = subprocess.run(["git", "-C", top, "log", branch, "--format=%x1e%h%x1f%B%x1f", "--name-only"], { capture_output: true, text: true, timeout: 30 }).stdout;
  } catch ($$e) {
    if ($.is_error($$e, $.OSError, subprocess.SubprocessError)) {
      return $.dict();
    } else {
      throw $$e;
    }
  }
  const rel = ($.replace(os.path.relpath(os.path.realpath(feature), os.path.realpath(top)), os.sep, "/") + "/");
  const out = $.dict();
  for (const rec of $.iter($.slice($.split(log, "\u001e"), 1))) {
    parts = $.split(rec, "\u001f");
    if ($.len(parts) < 3) {
      continue;
    }
    [sha, msg, files] = [$.strip($.at(parts, 0)), $.at(parts, 1), $.split($.at(parts, 2))];
    named = $.set(re.findall(`\\b${$.str(num)}/(T-\\d+)\\b`, msg));
    if (files.some((f) => $.startswith(f, rel))) {
      named = $.ior(named, $.set(re.findall(String.raw`(?<![\w/])(T-\d+)\b`, msg)));
    }
    for (const tid of $.iter(named)) {
      $.append($.setdefault(out, tid, []), sha);
    }
  }
  return out;
}

export function hours(est) {
  est = $.upper($.strip(est));
  const m = re.match(String.raw`^([\d.]+)`, est);
  return $.get($.dict({ S: 4, M: 8, L: 16, XL: 32 }), est, ($.T(m) ? $.float(m.group(1)) : 0));
}

export const IN_ADVANCE = "in-advance";  // what gates() says of an approval that strict mode does not accept
/** The gate log as it counts, oldest first. In strict mode an approval given in advance is none: its decision reads
 * `in-advance`, not `approved`, until a person approves. Every question "may this go on?" is asked of these rows.
 * `base`: the branch a change will merge into, whose strict mode counts too. */
export function gates(feature, gate_log = "gates.md", base = "") {
  const rows = gate_rows(feature, gate_log);
  const early = unread(rows);
  if ($.T(early)) {
    if ($.T(aidlc_config.strict(undefined, base))) {
      for (const r of $.iter(early)) {
        $.put(r, "decision", IN_ADVANCE);
      }
    }
  }
  return rows;
}

/** Why `gate` does not count as approved in the rows of gates(), or "" when it does. */
export function why_not(rows, gate) {
  if ($.arr(rows).some((r) => $.eq($.at(r, "gate"), gate) && $.startswith($.at(r, "decision"), "approved"))) {
    return "";
  }
  const early = $.arr(rows).filter((r) => $.eq($.at(r, "gate"), gate) && $.at(r, "decision") === IN_ADVANCE);
  return (early.length > 0 ? `approved in advance on ${$.str($.get($.at(early, -1), "date", "?"))} by ${$.str($.get($.at(early, -1), "approver", "?"))}, which strict mode does not accept: a named person decides on the evidence` : "not approved");
}

/** Every row of the gate log as it was written, oldest first: {gate, date, decision, approver, scope, evidence, notes}.
 * For history and for checking the log itself; what counts today is gates(). */
export function gate_rows(feature, gate_log = "gates.md") {
  const rows = table_rows(read(os.path.join(feature, gate_log)), String.raw`^G[1-5]\b`);
  for (const r of $.iter(rows)) {
    $.put(r, "gate", $.slice($.get(r, "gate", ""), null, 2));
    $.put(r, "decision", $.lower($.get(r, "decision", "")));
  }
  return rows;
}

/** Why this feature counts as built before Spec Freeze (R1), or "" when it was not. Built means a task is done.
 * Files hold dates, not times: on the same day only the gate row's own note can say the build came first. */
export function built_before_freeze(feature, gate_log = "gates.md") {
  if (!($.arr(tasks(feature)).some((t) => $.at(t, "status") === "done"))) {
    return "";
  }
  const g2 = $.arr(gates(feature, gate_log)).filter((r) => $.at(r, "gate") === "G2" && $.startswith($.at(r, "decision"), "approved"));
  if (!(g2.length > 0)) {
    return "no G2 approval";
  }
  const runs = $.sorted($.arr($.values(results(feature))).filter((r) => $.strip($.or($.get(r, "date"), () => ""))).map((r) => $.slice($.strip($.at(r, "date")), null, 10)));
  if (runs.length > 0 && $.lt($.at(runs, 0), $.get($.at(g2, 0), "date", ""))) {
    return `G2 on ${$.str($.at($.at(g2, 0), "date"))}, first test result on ${$.str($.at(runs, 0))}`;
  }
  const first = $.first(gates(feature, gate_log), (r) => ($.startswith($.at(r, "decision"), "approved")), (r) => r, $.dict());
  if ($.T(re.search("(?i)after the (build|merge)", $.plus($.plus($.get(first, "notes", ""), " "), $.get($.at(g2, 0), "notes", ""))))) {
    return "the gate log says G2 came after the build";
  }
  return "";
}

/** {folder: branch} for every git worktree of the repository, the main one first ({root: ""} without git). */
export function worktrees(root) {
  let text, path, branch;
  try {
    text = subprocess.run(["git", "-C", root, "worktree", "list", "--porcelain"], { capture_output: true, text: true, timeout: 10 }).stdout;
  } catch ($$e) {
    if ($.is_error($$e, $.OSError, subprocess.SubprocessError)) {
      text = "";
    } else {
      throw $$e;
    }
  }
  const out = $.dict();
  for (const block of $.iter($.split(text, "\n\n"))) {
    path = re.search("(?m)^worktree (.+)$", block);
    branch = re.search("(?m)^branch refs/heads/(.+)$", block);
    if ($.T(path) && os.path.isdir(path.group(1))) {
      $.put(out, path.group(1), ($.T(branch) ? branch.group(1) : ""));
    }
  }
  return $.or(out, () => $.dict([[root, ""]]));
}

/** An approval given in advance ("by standing delegation"): nobody read what it approves. It counts, except in strict mode
 * (gates()). Read from the approver cell; in the notes only the plain words "no person read" count, since notes delegate other things too. */
export function delegated(row) {
  return (($.startswith($.get(row, "decision", ""), "approved") || $.get(row, "decision") === IN_ADVANCE) && $.bool($.or(re.search(String.raw`(?i)\bby (a )?(standing )?delegation\b|\bstanding (delegation|approval)\b|\bby proxy\b`, $.get(row, "approver", "")), () => re.search(String.raw`(?i)\bno(body| person| one) (has )?read\b`, $.get(row, "notes", "")))));
}

/** The delegated approvals no person has approved since: a later row for the same gate, with the same scope or for the
 * whole feature, clears one. */
export function unread(rows) {
  function clears(late, row) {
    const scope = $.lower($.strip($.get(late, "scope", "")));
    return ($.eq($.at(late, "gate"), $.at(row, "gate")) && $.startswith($.at(late, "decision"), "approved") && !$.T(delegated(late)) && (scope === $.lower($.strip($.get(row, "scope", ""))) || $.in_(scope, $.tuple(["all", "whole feature"]))));
  }
  return $.arr($.enumerate(rows)).filter(([i, r]) => $.T(delegated(r)) && !($.arr($.slice(rows, $.plus(i, 1))).some((x) => $.T(clears(x, r))))).map(([i, r]) => r);
}

/** [{cr, date, change, driver, affects, status, approved by, notes}] */
export function change_requests(feature) {
  return table_rows(read(os.path.join(feature, "inception", "change-requests.md")), String.raw`^CR-\d+$`);
}

/** [{id, threat, stride, component, risk, mitigation, verified by, status}] from the threat model. */
export function threats(feature) {
  return table_rows(read(os.path.join(feature, "construction", "threat-model.md")), String.raw`^TM-\d+$`);
}

export const TEST_EXTS = $.tuple([
  ".ts", ".tsx", ".js", ".jsx", ".mjs", ".py", ".sh", ".go", ".java", ".kt", ".rb", ".cs", ".php", ".rs",
  ".swift", ".feature",
]);
export const SKIP_DIRS = $.tuple(["node_modules", "dist", ".next", ".git", "coverage", "__pycache__"]);
// `025/US-001.2` names a feature for its own line; `(025)`, `feature 025` and `025 US-` also for the lines below.
export const OWN_LINE = re.compile(String.raw`(?<![\w.-])(\d{3})/(?=[A-Z]+-?\d)`);
export const SCOPE = re.compile(String.raw`\((\d{3})[),]|\b[Ff]eature (\d{3})\b|(?<![\w.-])(\d{3}) (?=US-)`);
export const AC_ID = re.compile(String.raw`US[-_ ]?(\d{1,3})[._](\d+)`);
/** [(line, AC id, feature numbers or None)]. IDs repeat across features, so an ID alone proves nothing. */
export function test_refs(text, features) {
  let above, owners;
  let [out, scope] = [[], null];
  for (const [i, line] of $.iter($.enumerate($.splitlines(text), 1))) {
    above = $.set($.findall(SCOPE, line).flatMap((m) => $.arr(m).filter((n) => $.in_(n, features))));
    scope = $.or(above, () => scope);
    owners = $.or($.bitor(above, $.set($.findall(OWN_LINE, line).filter((n) => $.in_(n, features)))), () => scope);
    out = $.iadd(out, $.findall(AC_ID, line).map(([a, b]) => $.tuple([i, `US-${$.fmt($.int(a), "03d")}.${$.str($.int(b))}`, owners])));
  }
  return out;
}

/** {AC id: [file:line]} for the IDs in test-like files under `dirs`.
 *
 * With `feature`, IDs that belong to another feature are left out. Pass a set as `weak` to collect the
 * criteria whose only proof names no feature. */
export function code_tests(dirs, feature = null, exts = TEST_EXTS, weak = null) {
  let line, owners, f, path, ac;
  const mine = ($.T(feature) ? $.slice(os.path.basename(os.path.normpath(feature)), null, 3) : null);
  const known = ($.T(feature) ? $.set($.arr(feature_folders(os.path.dirname(os.path.normpath(feature)))).map((f) => $.slice(os.path.basename(f), null, 3))) : $.set());
  const [named, unnamed] = [$.dict(), $.dict()];
  for (const d of $.iter(dirs)) {
    for (const [base, sub, files] of $.iter(os.walk(d))) {
      $.refill(sub, $.arr(sub).filter((s) => !$.in_(s, SKIP_DIRS)));
      for (f of $.iter($.sorted(files))) {
        path = os.path.join(base, f);
        if (!$.endswith(f, exts) || !$.T(re.search("(test|spec|smoke|e2e)", path, re.I))) {
          continue;
        }
        for ([line, ac, owners] of $.iter(test_refs(read(path), known))) {
          if (owners == null) {
            $.append($.setdefault(unnamed, ac, []), `${path}:${$.str(line)}`);
          } else if ($.in_(mine, owners)) {
            $.append($.setdefault(named, ac, []), `${path}:${$.str(line)}`);
          }
        }
      }
    }
  }
  if (weak != null) {
    $.update(weak, $.minus($.set(unnamed), $.set(named)));
  }
  return $.dict($.arr($.set([...$.arr(named), ...$.arr(unnamed)])).map((ac) => [ac, $.or($.get(named, ac), () => $.at(unnamed, ac))]));
}

/** A mistyped tests folder must not look like "no tests". */
export function need_folders(parser, dirs) {
  const gone = $.arr(dirs).filter((d) => !os.path.isdir(d));
  if (gone.length > 0) {
    parser.error(`no such tests folder: ${$.join(", ", gone)} (separate folders with spaces, relative to ${os.getcwd()})`);
  }
}

export function feature_folders(specs_root) {
  if (!os.path.isdir(specs_root)) {
    return [];
  }
  return $.sorted(os.listdir(specs_root)).filter((d) => $.T(re.match(String.raw`^\d{3}-`, d)) && os.path.isdir(os.path.join(specs_root, d))).map((d) => os.path.join(specs_root, d));
}

/** Accept a folder path, `003`, or `003-grpc-internal-calls`. */
export function resolve_feature(arg, specs_root) {
  let name;
  if ($.T(arg) && os.path.isdir(arg)) {
    return arg;
  }
  for (const f of $.iter(feature_folders(specs_root))) {
    name = os.path.basename(f);
    if ($.T(arg) && (name === arg || $.startswith(name, ($.rstrip(arg, "-") + "-")))) {
      return f;
    }
  }
  return null;
}

/** Let a checker take `--root 003`: fill each path that was not given from the feature folder.
 *
 * paths: {argument name: (path inside the feature, required)}. An optional file that does not exist stays unset. */
export function root_defaults(parser, args, paths) {
  let name, rel, feature, required, path;
  if ($.T(args.root)) {
    feature = resolve_feature(args.root, aidlc_config.specs_root());
    if (!$.T(feature)) {
      parser.error(`no feature folder matches '${$.str(args.root)}'`);
    }
    for ([name, [rel, required]] of $.iter($.items(paths))) {
      path = os.path.join(feature, rel);
      if (!$.T($.getattr(args, name)) && ($.T(required) || os.path.exists(path))) {
        $.setattr(args, name, path);
      }
    }
  }
  const missing = $.arr($.items(paths)).filter(([n, [_, required]]) => $.T(required) && !$.T($.getattr(args, n))).map(([n, [_, required]]) => n);
  if (missing.length > 0) {
    parser.error(`give --root NNN, or: ${$.join(", ", missing)}`);
  }
}
