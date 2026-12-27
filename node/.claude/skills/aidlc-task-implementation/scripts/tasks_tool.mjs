#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-task-implementation/scripts/tasks_tool.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, glob, os, re, sys } = $.std;
/*Work with an AI-DLC tasks.md: list ready tasks, print task context, update status.

Usage:
  tasks_tool.mjs next    tasks.md [--unit UOW-1]
  tasks_tool.mjs context tasks.md T-003 [--root aidlc/specs/NNN-slug]   (default: the folder above construction/)
  tasks_tool.mjs status  tasks.md T-003 todo|in-progress|done|blocked [--note "text"]
Task rows are markdown table rows starting with | T- ; optional Status and Notes columns. */

// project config: aidlc/config.toml
export const adr_dir = aidlc_config.adr_dir;
export const STATUSES = $.set(["todo", "in-progress", "done", "blocked"]);
export function cells(line) {
  return $.split($.strip($.strip(line), "|"), "|").map((c) => $.strip(c));
}

export function fmt(cs) {
  return (("| " + $.join(" | ", cs)) + " |");
}

export function load(path) {
  let low, j;
  const lines = $.split($.open(path, { encoding: "utf-8" }).read(), "\n");
  for (const [i, ln] of $.iter($.enumerate(lines))) {
    if ($.startswith($.strip(ln), "|")) {
      low = $.arr(cells(ln)).map((c) => $.lower(c));
      if ($.in_("id", low) && $.in_("depends", low) && $.in_("est", low)) {
        j = $.plus(i, 1);
        while ($.lt(j, $.len(lines)) && $.startswith($.strip($.at(lines, j)), "|")) {
          j = $.iadd(j, 1);
        }
        return $.tuple([lines, i, j]);  // header index, end (exclusive)
      }
    }
  }
  sys.exit("No task table found (needs ID, Depends, Est columns)");
}

export function rows(lines, h, end) {
  let c, r;
  const header = $.arr(cells($.at(lines, h))).map((c) => $.lower(c));
  const out = [];
  for (const k of $.iter($.range($.plus(h, 2), end))) {
    c = cells($.at(lines, k));
    if ($.T(re.match(String.raw`^T-\w+`, $.at(c, 0)))) {
      r = $.dict($.zip(header, c));
      $.put(r, "_line", k);
      $.append(out, r);
    }
  }
  return $.tuple([header, out]);
}

export function norm_status(r) {
  const s = S.task_status($.get(r, "status"));
  return ($.in_(s, STATUSES) ? s : "todo");
}

export function deps(r) {
  return re.split(String.raw`[,\s]+`, $.get(r, "depends", "")).filter((x) => $.T(x) && x !== "-");
}

export function cmd_next(a) {
  let r, s;
  const [lines, h, end] = $.unpack(load(a.tasks), 3);
  const [_, rs] = $.unpack(rows(lines, h, end), 2);
  const st = $.dict($.arr(rs).map((r) => [$.at(r, "id"), norm_status(r)]));
  const [ready, running] = [[], []];
  for (r of $.iter(rs)) {
    if ($.T(a.unit) && !$.eq($.get(r, "unit"), a.unit)) {
      continue;
    }
    s = $.at(st, $.at(r, "id"));
    if (s === "in-progress") {
      $.append(running, r);
    } else if (s === "todo" && $.arr(deps(r)).every((d) => $.get(st, d) === "done")) {
      $.append(ready, r);
    }
  }
  $.print("In progress:");
  $.print(($.join("\n", running.map((r) => `  ${$.str($.at(r, "id"))} ${$.str($.get(r, "title"))} (${$.str($.get(r, "est"))})`)) || "  none"));
  $.print("Ready (dependencies done):");
  $.print(($.join("\n", ready.map((r) => `  ${$.str($.at(r, "id"))} ${$.str($.get(r, "title"))} (${$.str($.get(r, "est"))}, ${$.str($.get(r, "type", ""))})`)) || "  none"));
  const blocked = $.arr(rs).filter((r) => $.at(st, $.at(r, "id")) === "blocked");
  if (blocked.length > 0) {
    $.print("Blocked:");
    $.print($.join("\n", blocked.map((r) => `  ${$.str($.at(r, "id"))} ${$.str($.get(r, "title"))} ${$.str($.get(r, "notes", ""))}`)));
  }
}

export function snippet(text, n = 40) {
  const ls = $.split($.strip(text), "\n");
  return ($.join("\n", $.slice(ls, null, n)) + ($.gt($.len(ls), n) ? "\n..." : ""));
}

export function cmd_context(a) {
  let i, txt, m, rtxt, hit, num, fs, l;
  const [lines, h, end] = $.unpack(load(a.tasks), 3);
  const [_, rs] = $.unpack(rows(lines, h, end), 2);
  const by = $.dict($.arr(rs).map((r) => [$.at(r, "id"), r]));
  if (!$.in_(a.id, by)) {
    sys.exit(`${$.str(a.id)} not found`);
  }
  const t = $.at(by, a.id);
  const root = $.or(a.root, () => os.path.dirname(os.path.dirname(os.path.abspath(a.tasks))));
  $.print(`# Task ${$.str($.at(t, "id"))}: ${$.str($.get(t, "title"))}\n`);
  $.print(`Unit: ${$.str($.get(t, "unit", "-"))} | Est: ${$.str($.get(t, "est"))} | Type: ${$.str($.get(t, "type", "-"))} | Status: ${$.str(norm_status(t))}`);
  $.print(`Stories: ${$.str($.get(t, "stories", "-"))} | NFRs: ${$.str($.get(t, "nfrs", "-"))} | Refs: ${$.str($.get(t, "refs", "-"))}\n`);
  $.print("## Dependencies");
  for (const d of $.iter(deps(t))) {
    $.print(`- ${$.str(d)} ${$.str(($.in_(d, by) ? $.get($.at(by, d), "title") : "(unknown)"))}: ${$.str(($.in_(d, by) ? norm_status($.at(by, d)) : "?"))}`);
  }
  if (!$.T(deps(t))) {
    $.print("- none");
  }
  // stories
  const sf = os.path.join(root, "inception", "user-stories.md");
  if (os.path.exists(sf)) {
    txt = $.open(sf, { encoding: "utf-8" }).read();
    for (const sid of $.iter(re.findall(String.raw`US-\d+`, $.get(t, "stories", "")))) {
      m = re.search(`(?ms)^##\\s+${$.str(sid)}\\b.*?(?=^##\\s+US-|\\Z)`, txt);
      $.print(`\n## ${$.str(sid)}\n${$.str(($.T(m) ? snippet(m.group(0), 30) : "not found in user-stories.md"))}`);
    }
  }
  const rf = os.path.join(root, "inception", "requirements.md");
  if (os.path.exists(rf)) {
    rtxt = $.split($.open(rf, { encoding: "utf-8" }).read(), "\n");
    for (const nid of $.iter(re.findall(String.raw`NFR-\d+`, $.get(t, "nfrs", "")))) {
      hit = rtxt.filter((l) => $.in_(nid, l));
      $.print((`\n## ${$.str(nid)}\n` + (hit.length > 0 ? $.join("\n", $.slice(hit, null, 3)) : "not found in requirements.md")));
    }
  }
  const refs = $.get(t, "refs", "");
  for (const adr of $.iter(re.findall(String.raw`ADR-\d+`, refs))) {
    num = $.zfill($.at($.split(adr, "-"), 1), 4);
    fs = glob.glob(os.path.join(adr_dir(root), `${num}-*.md`));
    if (fs.length > 0) {
      txt = $.open($.at(fs, 0), { encoding: "utf-8" }).read();
      m = re.search(String.raw`(?ms)^##\s+Decision\s*\n(.*?)(?=^##|\Z)`, txt);
      $.print(`\n## ${$.str(adr)} (${os.path.basename($.at(fs, 0))})\n${$.str(($.T(m) ? $.strip(m.group(1)) : snippet(txt, 12)))}`);
    }
  }
  for (const scr of $.iter(re.findall(String.raw`SCR-\d+`, refs))) {
    for (const f of $.iter(glob.glob(os.path.join(root, "design", "**", `${$.str(scr)}*`), { recursive: true }))) {
      $.print(`\n## ${$.str(scr)} file: ${$.str(f)}`);
    }
  }
  for (const op of $.iter(re.split(String.raw`[,\s]+`, refs).filter((x) => $.T(re.match("^[a-z][A-Za-z0-9]+$", x))))) {
    for (const f of $.iter(glob.glob(os.path.join(root, "construction", "**", "openapi.y*ml"), { recursive: true }))) {
      txt = $.split($.open(f, { encoding: "utf-8" }).read(), "\n");
      for ([i, l] of $.iter($.enumerate(txt))) {
        if ($.T(re.search(`operationId:\\s*${$.str(op)}\\b`, l))) {
          $.print((`\n## operation ${$.str(op)} (${$.str(f)}:${$.str($.plus(i, 1))})\n` + $.join("\n", $.slice(txt, $.max(0, $.minus(i, 3)), $.plus(i, 12)))));
        }
      }
    }
  }
  for (const f of $.iter(glob.glob(os.path.join(root, "construction", "**", "domain-model.md"), { recursive: true }))) {
    if ($.T($.get(t, "unit", "")) && $.in_($.at(t, "unit"), f)) {
      $.print(`\n## domain model: ${$.str(f)}`);
    }
  }
}

export function cmd_status(a) {
  let c, sep, ni;
  if (!$.in_(a.status, STATUSES)) {
    sys.exit(`status must be one of ${$.str($.sorted(STATUSES))}`);
  }
  const [lines, h, end] = $.unpack(load(a.tasks), 3);
  let [header, rs] = $.unpack(rows(lines, h, end), 2);
  if (!$.in_("status", header)) {
    // add column
    $.put(lines, h, fmt($.plus(cells($.at(lines, h)), ["Status"])));
    $.put(lines, $.plus(h, 1), fmt($.plus(cells($.at(lines, $.plus(h, 1))), ["---"])));
    for (const r of $.iter(rs)) {
      $.put(lines, $.at(r, "_line"), fmt($.plus(cells($.at(lines, $.at(r, "_line"))), ["todo"])));
    }
    header = $.plus(header, ["status"]);
  }
  const idx = $.index(header, "status");
  let done = false;
  for (const r of $.iter(rs)) {
    if ($.eq($.at(r, "id"), a.id)) {
      c = cells($.at(lines, $.at(r, "_line")));
      while ($.le($.len(c), idx)) {
        $.append(c, "");
      }
      $.put(c, idx, a.status);
      if ($.T($.bound(a, "note"))) {
        if (!$.in_("notes", header)) {
          $.put(lines, h, fmt($.plus(cells($.at(lines, h)), ["Notes"])));
          $.put(lines, $.plus(h, 1), fmt($.plus(cells($.at(lines, $.plus(h, 1))), ["---"])));
          for (const rr of $.iter(rs)) {
            $.put(lines, $.at(rr, "_line"), fmt($.plus(cells($.at(lines, $.at(rr, "_line"))), [""])));
          }
          $.append(c, "");
          $.append(header, "notes");
          sep = cells($.at(lines, h));
        }
        ni = $.index(header, "notes");
        while ($.le($.len(c), ni)) {
          $.append(c, "");
        }
        $.put(c, ni, $.bound(a, "note"));
      }
      $.put(lines, $.at(r, "_line"), fmt(c));
      done = true;
    }
  }
  if (!done) {
    sys.exit(`${$.str(a.id)} not found`);
  }
  $.open(a.tasks, "w", { encoding: "utf-8" }).write($.join("\n", lines));
  $.print(`${$.str(a.id)} -> ${$.str(a.status)}`);
}

export function main() {
  const ap = argparse.ArgumentParser();
  const sp = ap.add_subparsers({ dest: "cmd", required: true });
  const n = sp.add_parser("next");
  n.add_argument("tasks");
  n.add_argument("--unit");
  const c = sp.add_parser("context");
  c.add_argument("tasks");
  c.add_argument("id");
  c.add_argument("--root", { help: "feature spec folder; default: two levels above tasks.md" });
  const s = sp.add_parser("status");
  s.add_argument("tasks");
  s.add_argument("id");
  s.add_argument("status");
  s.add_argument("--note");
  const a = ap.parse_args();
  ($.at($.dict({ next: cmd_next, context: cmd_context, status: cmd_status }), a.cmd))(a);
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
