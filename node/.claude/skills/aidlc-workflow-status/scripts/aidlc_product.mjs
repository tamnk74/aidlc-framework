#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-workflow-status/scripts/aidlc_product.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "./aidlc_rt.mjs";
import * as S from "./aidlc_specs.mjs";
import * as aidlc_config from "./aidlc_config.mjs";
const { os, re } = $.std;
/*Read the product level: what the Product Owner decides before a feature folder exists.

aidlc/product/<initiative>/ holds market-research.md, prd.md and epics.md. aidlc/product/roadmap.md ranks the epics of
every initiative. `[product] dir` in aidlc/config.toml moves the folder. Shared by product_check.mjs and aidlc_status.mjs,
so both read these files the same way. No output of its own: import it. A missing file reads as empty. */

export const DOCS = $.dict({ research: "market-research.md", prd: "prd.md", epics: "epics.md" });
export const APPROVED = re.compile(String.raw`^Approved by (\S.*?) on (\d{4}-\d{2}-\d{2})\b`, re.I);
export const NOT_A_PERSON = re.compile(String.raw`(?i)\b(claude|the ai|assistant|agent)\b|^<|^(the )?(product owner|po|owner|user|team|stakeholders?|management)$`);
export function folder(cfg = null) {
  cfg = $.or(cfg, () => aidlc_config.load());
  return os.path.join($.at(cfg, "_repo_root"), $.or($.get($.or($.get(cfg, "product"), () => $.dict()), "dir"), () => "aidlc/product"));
}

/** The initiative folders that hold at least one product document. */
export function initiatives(cfg = null) {
  const root = folder(cfg);
  const names = (os.path.isdir(root) ? $.sorted(os.listdir(root)) : []);
  return names.filter((n) => $.arr($.values(DOCS)).some((f) => os.path.isfile(os.path.join(root, n, f)))).map((n) => os.path.join(root, n));
}

/** A document without its HTML comments and fenced blocks: an example inside them is not content. */
export function text_of(path) {
  return re.sub("(?s)<!--.*?-->|^```.*?^```", "", S.read(path), { flags: re.M });
}

/** missing, draft, approved, or unclear (a Status line that is neither, or an approval with no person or date). */
export function state(path) {
  if (!os.path.isfile(path)) {
    return "missing";
  }
  const m = re.search(String.raw`(?mi)^Status:[ \t]*(.*)$`, S.read(path));
  const said = ($.T(m) ? $.strip(m.group(1)) : "");
  const ok = $.match(APPROVED, said);
  return ($.startswith($.lower(said), "draft") ? "draft" : ($.T(ok) && !$.T($.search(NOT_A_PERSON, ok.group(1))) ? "approved" : "unclear"));
}

/** Every `<prefix>-n` in a text, in order, without repeats. `CAP-1..CAP-4` is expanded; `EP-1.2` is a story, not EP-1;
 * `other/EP-1` belongs to another initiative. */
export function ids(prefix, text) {
  let $$1;
  for (const [lo, hi] of $.iter(re.findall(`(?<![\\w/])${$.str(prefix)}-(\\d+)\\s*\\.\\.\\s*${$.str(prefix)}-(\\d+)\\b`, text))) {
    if (($.lt(0, ($$1 = $.minus($.int(hi), $.int(lo)))) && $.lt($$1, 100))) {
      text = $.iadd(text, (" " + $.join(" ", $.arr($.range($.int(lo), $.plus($.int(hi), 1))).map((n) => `${$.str(prefix)}-${$.fmt(n, `0${$.str($.len(lo))}d`)}`))));
    }
  }
  return $.list($.fromkeys(re.findall(`(?<![\\w/])${$.str(prefix)}-\\d+\\b(?!\\.\\d)`, text)));
}

/** Table rows under the `## ` heading that contains `title`; with a prefix, only those whose first cell is its id. */
export function rows(text, title, prefix = null) {
  return S.table_rows(S.section(text, title), ($.T(prefix) ? `^${$.str(prefix)}-\\d+$` : String.raw`\S`));
}

export function first(row) {
  return $.next($.iter($.values(row)), "");
}

/** A `**Name:** value` field, which may run over several lines or share one with other fields (`|` between them). */
export function field(part, name) {
  const m = re.search(`\\*\\*${$.str(name)}:\\*\\*[ \\t]*(.*?)(?=\\s*\\|\\s*\\*\\*|\\n\\s*\\*\\*|\\n\\s*\\n|\\n\\s*[|#]|\\Z)`, part, re.S);
  return ($.T(m) ? $.join(" ", $.split(m.group(1))) : "");
}

/** [{id, title, outcome, serves, priority, depends, done, feature, features, stories: [row]}] in file order. */
export function epics(initiative) {
  let part, head, eid, feature;
  const out = [];
  for (part of $.iter($.slice(re.split(String.raw`(?m)^##\s+(?=EP-\d+)`, text_of(os.path.join(initiative, $.at(DOCS, "epics")))), 1))) {
    part = $.at(re.split(String.raw`(?m)^##\s`, part), 0);
    head = $.at($.splitlines(part), 0);
    eid = re.match(String.raw`EP-\d+`, head).group(0);
    feature = field(part, "Feature");
    $.append(out, $.dict({
      id: eid, title: $.strip($.lstrip($.slice(head, $.len(eid)), ": ")), outcome: field(part, "Outcome"),
      serves: ids("CAP", field(part, "Serves")), priority: field(part, "Priority"),
      depends: field(part, "Depends on"), done: field(part, "Done when"),
      feature: feature, features: re.findall(String.raw`(?<!\d)\d{3}-[a-z0-9][\w-]*`, feature),
      stories: S.table_rows(part, String.raw`^EP-\d+\.\d+$`),
    }));
  }
  return out;
}

/** The epic ids in the numbered list under `## Order` of epics.md (`1. EP-2: why`). */
export function order(initiative) {
  const m = re.search(String.raw`(?ms)^##[ \t]+Order[ \t]*$(.*?)(?=^## |\Z)`, text_of(os.path.join(initiative, $.at(DOCS, "epics"))));
  return ($.T(m) ? re.findall("(?m)^\\s*\\d+\\.\\s+[*`]*(EP-\\d+)\\b", m.group(1)) : []);
}

/** What a feature's inception files cite of the initiative `name`: {"EP-1", "EP-1.2"}. `shop/EP-1.2` always counts; a bare
 * `EP-1.2` counts only in a feature that one of the initiative's epics points at (`folders`). */
export function cited(feature, name, folders) {
  let text;
  let out = $.set();
  const inception = os.path.join(feature, "inception");
  for (const f of $.iter((os.path.isdir(inception) ? $.sorted(os.listdir(inception)) : []))) {
    text = ($.endswith(f, ".md") ? S.read(os.path.join(inception, f)) : "");
    out = $.ior(out, $.set(re.findall(`(?<![\\w/-])${re.escape(name)}/(EP-\\d+(?:\\.\\d+)?)\\b`, text)));
    if ($.in_(os.path.basename(feature), folders)) {
      out = $.ior(out, $.set(re.findall(String.raw`(?<![\w/])EP-\d+(?:\.\d+)?\b`, text)));
    }
  }
  return out;
}

/** The rows of aidlc/product/roadmap.md, highest rank first as written. */
export function roadmap(cfg = null) {
  return S.table_rows(text_of(os.path.join(folder(cfg), "roadmap.md")), String.raw`^\d+$`);
}

export function next_step(initiative, cfg) {
  let n, k, e, f;
  const name = os.path.basename(initiative);
  const at = $.dict($.arr($.items(DOCS)).map(([k, f]) => [k, state(os.path.join(initiative, f))]));
  const [found, kinds] = [epics(initiative), $.list(DOCS)];
  for ([n, k] of $.iter($.enumerate(kinds))) {
    // the first document nobody approved, unless a later one was: that settled it
    if ($.in_($.at(at, k), $.tuple(["draft", "unclear"])) && !($.arr($.slice(kinds, $.plus(n, 1))).some((x) => $.at(at, x) === "approved"))) {
      return `the Product Owner reviews ${name}/${$.str($.at(DOCS, k))}`;
    }
  }
  if (!$.T(found)) {
    return ($.at(at, "prd") === "approved" ? `/aidlc-epics ${name}` : `/aidlc-prd ${name}, if the research says go`);
  }
  const specs = aidlc_config.specs_root(cfg);
  for (e of $.iter(found)) {
    // one feature at a time: the table of features already says what an unapproved one needs next
    for (f of $.iter($.at(e, "features"))) {
      if (!($.arr(S.gates(os.path.join(specs, f), $.at($.at(cfg, "specs"), "gate_log"))).some((g) => $.at(g, "gate") === "G1" && $.startswith($.at(g, "decision"), "approved")))) {
        return `G1 of ${$.str(f)} (${$.str($.at(e, "id"))}), before another epic starts`;
      }
    }
  }
  const waiting = $.set($.arr(found).filter((e) => !$.T($.at(e, "features"))).map((e) => $.at(e, "id")));
  const ranked = $.arr(roadmap(cfg)).map((r) => $.strip($.get(r, "item", ""), "` "));
  const turn = $.plus($.plus(ranked.filter((i) => $.startswith(i, (name + "/"))).map((i) => $.at($.split(i, "/", 1), 1)), order(initiative)), $.arr(found).map((e) => $.at(e, "id")));
  return $.first(turn, (e) => ($.in_(e, waiting)), (e) => `/aidlc-new ${name}/${$.str(e)}`, "");
}

/** One line per initiative for the status overview: its documents, its epics, and what comes next. */
export function summary(cfg = null) {
  let found, said, begun, step;
  cfg = $.or(cfg, () => aidlc_config.load());
  const out = [];
  for (const d of $.iter(initiatives(cfg))) {
    found = epics(d);
    said = $.arr($.tuple([$.tuple(["research", "market research"]), $.tuple(["prd", "PRD"])])).filter(([k, label]) => os.path.isfile(os.path.join(d, $.at(DOCS, k)))).map(([k, label]) => `${$.str(label)} ${$.str(state(os.path.join(d, $.at(DOCS, k))))}`);
    if ($.T(found)) {
      begun = $.arr(found).filter((e) => $.T($.at(e, "features"))).map((e) => `${$.str($.at(e, "id"))} in ${$.join(", ", $.at(e, "features"))}`);
      $.append(said, (`${$.str($.len(found))} epic(s), ${$.str($.len(begun))} started` + (begun.length > 0 ? ` (${$.join("; ", begun)})` : "")));
    }
    step = next_step(d, cfg);
    $.append(out, (`${os.path.basename(d)}: ${$.join("; ", said)}` + ($.T(step) ? `. Next: ${$.str(step)}` : "")));
  }
  return out;
}
