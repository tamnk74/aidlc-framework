#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-log-analysis/scripts/log_scan.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as C from "../../aidlc-workflow-status/scripts/aidlc_curate.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, datetime, json, os, re, sys } = $.std;
const __doc__ = `Analyze JSON-lines logs: error patterns, latency and anomalies, read against a saved baseline.

Usage:
  log_scan.mjs <app.log ...> [--since 24h | --from ISO --to ISO] [--route "/orders/:id"]
              [--baseline aidlc/curate/baseline.json] [--save-baseline] [--alert] [--format md|json]
              [--ts-field ts] [--level-field level] [--msg-field msg] [--request-msg request]
              [--path-field path] [--method-field method] [--status-field status] [--code-field code]
              [--ms-field ms] [--error-field error] [--high-pattern REGEX]

Input: one JSON object per line ({ts, level, msg, ...}); a line with other text before the first \`{\` is read
from the \`{\`, a line with no JSON is counted and skipped. Field names default to the ones in brackets above
and can be renamed by flags. A request event is one whose message equals --request-msg (default \`request\`).
Every request path is folded into a template (the query string is dropped; numeric, UUID and long hex
segments become \`:id\`), so identifiers never reach the report; nor do error messages or field values: only
route templates, error codes, event names, counts, timings, and for an unhandled error the first file:line
frame.

Per route: requests, 5xx and 4xx by code, p50 and p95 latency. Per event: warn and error counts by name.
Anomalies (against the baseline when there is one, default <curate dir>/baseline.json):
  - any event whose message matches --high-pattern (default \`unhandled|panic|fatal\`);
  - a route whose 5xx rate is above twice its baseline and 5 points more, with 5+ requests;
  - a route whose p95 is 1.5x its baseline and 100 ms more, with 20+ requests;
  - an error code or warn/error event the baseline never saw.
With no request events in the window, the route sections print "skipped: no request events" and the
check says so instead of passing silently.
--save-baseline writes this window as the new baseline (do it on a known-good week).
--alert exits 1 when there is an anomaly (use it in a scheduled check). Read-only otherwise.
`;

// shared readers
export const ID_SEG = re.compile(String.raw`^(\d+|[0-9a-fA-F]{8}-[0-9a-fA-F-]{27}|[0-9a-fA-F]{16,})$`);
export const FRAME = re.compile(String.raw`([\w./-]+\.\w{1,5}):(\d+)`);
export function fold(path) {
  const parts = $.split($.at($.split($.str($.or(path, () => "")), "?", 1), 0), "/");
  return ($.join("/", parts.map((p) => ($.T($.match(ID_SEG, p)) ? ":id" : p))) || "/");
}

/** First file:line of a stack. An absolute path is cut to its longest tail that is a file of this repository
 * (else its file name), so home folders and machine names never reach the report. */
export function frame(text) {
  let repo, parts;
  const m = $.search(FRAME, $.or(text, () => ""));
  if (!$.T(m)) {
    return "?";
  }
  let path = m.group(1);
  if ($.startswith(path, "/") || $.T(re.match("^[A-Za-z]:", path))) {
    repo = $.get(aidlc_config.load(), "_repo_root", ".");
    parts = re.split(String.raw`[\\/]`, path).filter((x) => $.T(x));
    path = $.first($.range($.len(parts)), (i) => (os.path.isfile(os.path.join(repo, ...$.arr($.slice(parts, i))))), (i) => $.join("/", $.slice(parts, i)), $.at(parts, -1));
  }
  return `${$.str(path)}:${$.str(m.group(2))}`;
}

/** (events, skipped): events renamed to ts/level/msg/... from the configured field names. */
export function read_events(paths, f, since, until) {
  let fh, line, i, e, ts;
  let [events, skipped] = [[], 0];
  for (const p of $.iter(paths)) {
    const $$1 = $.open(p, { encoding: "utf-8", errors: "replace" });
    fh = $.enter($$1);
    try {
      for (line of $.iter(fh)) {
        line = $.strip(line);
        i = $.find(line, "{");
        if ($.lt(i, 0)) {
          skipped += ($.T(line) ? 1 : 0);
          continue;
        }
        try {
          e = json.loads($.slice(line, i));
        } catch ($$e) {
          if ($.is_error($$e, $.ValueError)) {
            skipped += 1;
            continue;
          } else {
            throw $$e;
          }
        }
        if (!$.isinstance(e, $.dict) || !$.in_($.at(f, "ts"), e) || !$.in_($.at(f, "msg"), e)) {
          skipped += 1;
          continue;
        }
        ts = $.str($.at(e, $.at(f, "ts")));
        if (($.T(since) && $.lt(ts, since)) || ($.T(until) && $.gt(ts, until))) {
          continue;
        }
        $.append(events, $.bitor($.dict($.arr(f).map((k) => [k, $.get(e, $.at(f, k))])), $.dict({ ts: ts })));
      }
    } finally {
      $.exit($$1);
    }
  }
  $.sort(events, { key: (e) => $.at(e, "ts") });
  return $.tuple([events, skipped]);
}

export function pct(v, p) {
  v = $.sorted(v);
  return ($.T(v) ? $.at(v, $.min(($.len(v) - 1), $.int($.round($.times($.over(p, 100), ($.len(v) - 1)))))) : null);
}

export function summarize(events, request_msg, high_rx) {
  let msg, lvl, key, r, st, code, k;
  const [rt, ev, codes, high] = [$.dict(), $.dict(), $.dict(), $.dict()];
  for (const e of $.iter(events)) {
    [msg, lvl] = [$.str($.or($.get(e, "msg"), () => "")), $.or($.get(e, "level"), () => "")];
    if (msg === request_msg) {
      key = `${$.str($.or($.get(e, "method"), () => "?"))} ${$.str(fold($.get(e, "path")))}`;
      r = $.setdefault(rt, key, $.dict({ n: 0, e5: 0, e4: $.dict(), ms: [] }));
      $.put(r, "n", $.iadd($.at(r, "n"), 1));
      st = $.int($.or($.get(e, "status"), () => 0));
      code = $.str($.or($.get(e, "code"), () => st));
      if ($.ge(st, 500)) {
        $.put(r, "e5", $.iadd($.at(r, "e5"), 1));
      } else if ($.ge(st, 400)) {
        $.put($.at(r, "e4"), code, $.plus($.get($.at(r, "e4"), code, 0), 1));
      }
      if ($.isinstance($.get(e, "ms"), $.tuple([$.int, $.float]))) {
        $.append($.at(r, "ms"), $.at(e, "ms"));
      }
      if ($.T($.get(e, "code"))) {
        $.put(codes, $.at(e, "code"), $.plus($.get(codes, $.at(e, "code"), 0), 1));
      }
    } else if ($.T($.search(high_rx, msg))) {
      k = `${msg} at ${$.str(frame($.str($.or($.get(e, "error"), () => ""))))}`;
      $.put(high, k, $.plus($.get(high, k, 0), 1));
    }
    if ($.in_(lvl, $.tuple(["warn", "error"])) && msg !== request_msg) {
      $.put(ev, `${$.str(lvl)} ${msg}`, $.plus($.get(ev, `${$.str(lvl)} ${msg}`, 0), 1));
    }
  }
  const routes = $.dict($.arr($.items(rt)).map(([k, r]) => [k, $.dict({
    requests: $.at(r, "n"), rate5xx: ($.T($.at(r, "n")) ? $.round($.over($.times(100, $.at(r, "e5")), $.at(r, "n")), 2) : 0), errors5xx: $.at(r, "e5"),
    errors4xx: $.at(r, "e4"), p50: pct($.at(r, "ms"), 50), p95: pct($.at(r, "ms"), 95),
  })]));
  const span = ($.T(events) ? $.tuple([$.at($.at(events, 0), "ts"), $.at($.at(events, -1), "ts")]) : $.tuple(["", ""]));
  return $.dict({
    from: $.at(span, 0), to: $.at(span, 1), events: $.len(events), routes: routes, codes: codes,
    warn_error_events: ev, high_events: high,
  });
}

export function anomalies(s, base) {
  let br;
  const out = [];
  for (const [k, n] of $.iter($.items($.at(s, "high_events")))) {
    $.append(out, $.tuple(["high", `${$.str(k)} x${$.str(n)}`]));
  }
  const b = $.or(base, () => $.dict());
  for (const [k, r] of $.iter($.items($.at(s, "routes")))) {
    br = $.get($.get(b, "routes", $.dict()), k);
    if ($.T(br)) {
      if ($.ge($.at(r, "requests"), 5) && $.gt($.at(r, "rate5xx"), $.max($.times(2, $.at(br, "rate5xx")), $.plus($.at(br, "rate5xx"), 5)))) {
        $.append(out, $.tuple(["high", `${$.str(k)}: 5xx rate ${$.str($.at(r, "rate5xx"))}% vs baseline ${$.str($.at(br, "rate5xx"))}%`]));
      }
      if ($.ge($.at(r, "requests"), 20) && $.T($.get(br, "p95")) && $.T($.at(r, "p95")) && $.gt($.at(r, "p95"), $.max($.times(1.5, $.at(br, "p95")), $.plus($.at(br, "p95"), 100)))) {
        $.append(out, $.tuple(["medium", `${$.str(k)}: p95 ${$.str($.at(r, "p95"))} ms vs baseline ${$.str($.at(br, "p95"))} ms`]));
      }
    } else if ($.T(base) && $.T($.at(r, "errors5xx"))) {
      $.append(out, $.tuple(["high", `${$.str(k)}: ${$.str($.at(r, "errors5xx"))} server error(s) on a route the baseline never saw`]));
    }
  }
  if ($.T(base)) {
    for (const [c, n] of $.iter($.items($.at(s, "codes")))) {
      if (!$.in_(c, $.get(b, "codes", $.dict()))) {
        $.append(out, $.tuple(["medium", `error code ${$.str(c)} x${$.str(n)} is new (not in the baseline)`]));
      }
    }
    for (const [k, n] of $.iter($.items($.at(s, "warn_error_events")))) {
      if (!$.in_(k, $.get(b, "warn_error_events", $.dict()))) {
        $.append(out, $.tuple(["medium", `event \`${$.str(k)}\` x${$.str(n)} is new (not in the baseline)`]));
      }
    }
  }
  const order = $.dict({ high: 0, medium: 1 });
  return $.sorted($.fromkeys(out), { key: (x) => $.at(order, $.at(x, 0)) });
}

export function main() {
  let r, fh, bl, top, k, bp, e4, n;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("logs", { nargs: "+" });
  ap.add_argument("--since", { default: null, help: "a span back from now: 30m, 24h, 7d" });
  ap.add_argument("--from", { dest: "frm", default: null });
  ap.add_argument("--to", { default: null });
  ap.add_argument("--route", { default: null, help: "only this route template (detail view)" });
  ap.add_argument("--baseline", { default: null });
  ap.add_argument("--save-baseline", { action: "store_true" });
  ap.add_argument("--alert", { action: "store_true" });
  ap.add_argument("--format", { default: "md", choices: ["md", "json"] });
  ap.add_argument("--repo", { default: null });
  for (const [name, dflt] of $.iter($.tuple([
    $.tuple(["ts", "ts"]), $.tuple(["level", "level"]), $.tuple(["msg", "msg"]), $.tuple(["path", "path"]), $.tuple(["method", "method"]),
    $.tuple(["status", "status"]), $.tuple(["code", "code"]), $.tuple(["ms", "ms"]), $.tuple(["error", "error"]),
  ]))) {
    ap.add_argument(`--${$.str(name)}-field`, { default: dflt });
  }
  ap.add_argument("--request-msg", { default: "request" });
  ap.add_argument("--high-pattern", { default: "(?i)unhandled|panic|fatal" });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const f = $.dict($.arr($.tuple(["ts", "level", "msg", "path", "method", "status", "code", "ms", "error"])).map((k) => [k, $.getattr(a, `${$.str(k)}_field`)]));
  const since = ($.T(a.since) ? C.iso($.minus(datetime.datetime.now(datetime.timezone.utc), C.parse_span(a.since))) : ($.T(a.frm) ? C.iso(C.parse_when(a.frm)) : null));
  const until = ($.T(a.to) ? C.iso(C.parse_when(a.to)) : null);
  for (const p of $.iter(a.logs)) {
    if (!os.path.isfile(p)) {
      sys.exit(`${$.str(p)} not found`);
    }
  }
  const [events, skipped] = $.unpack(read_events(a.logs, f, since, until), 2);
  const s = summarize(events, a.request_msg, re.compile(a.high_pattern));
  if ($.T(a.route)) {
    $.put(s, "routes", $.dict($.arr($.items($.at(s, "routes"))).filter(([k, v]) => $.eq($.at($.split(k, " ", 1), -1), a.route)).map(([k, v]) => [k, v])));
  }
  const bpath = $.or(a.baseline, () => C.curate_dir(cfg, "baseline.json"));
  let base = null;
  if (os.path.isfile(bpath) && !$.T(a.save_baseline)) {
    const $$2 = $.open(bpath, { encoding: "utf-8" });
    fh = $.enter($$2);
    try {
      base = json.load(fh);
    } finally {
      $.exit($$2);
    }
  }
  const found = anomalies(s, base);
  if ($.T(a.save_baseline)) {
    os.makedirs(os.path.dirname(bpath), { exist_ok: true });
    const $$3 = $.open(bpath, "w", { encoding: "utf-8" });
    fh = $.enter($$3);
    try {
      json.dump(s, fh, { indent: 2 });
    } finally {
      $.exit($$3);
    }
  }
  if (!$.T(events)) {
    $.print("skipped: no events matched the field names and time window (check --ts-field/--msg-field and --since)");
  }
  if ($.method(a, "format") === "json") {
    $.print(json.dumps($.dict({
      summary: s, anomalies: $.arr(found).map(([l, w]) => $.dict({ level: l, what: w })),
      baseline: ($.T(base) ? os.path.relpath(bpath) : null), skipped_lines: skipped,
    }), { indent: 2 }));
  } else {
    $.print(`# Log analysis: ${$.str($.or($.slice($.at(s, "from"), null, 19), () => "-"))} to ${$.str($.or($.slice($.at(s, "to"), null, 19), () => "-"))}\n`);
    bl = ($.T(base) ? `${os.path.relpath(bpath)} (${$.str($.slice($.get(base, "from", ""), null, 10))} to ${$.str($.slice($.get(base, "to", ""), null, 10))})` : "none (raw counts only; save one with --save-baseline on a good week)");
    $.print(`${$.str($.at(s, "events"))} event(s), ${$.str(skipped)} non-JSON line(s) skipped; baseline: ${bl}\n`);
    $.print("## Anomalies\n");
    $.print(($.join("\n", $.arr(found).map(([l, w]) => `- **${$.str(l)}**: ${$.str(w)}`)) || "None."));
    if (!$.T($.at(s, "routes"))) {
      $.print(`
## Routes

skipped: no request events in the window`);
    } else {
      top = $.slice($.sorted($.items($.at(s, "routes")), { key: (kv) => $.tuple([$.neg($.at($.at(kv, 1), "errors5xx")), $.neg($.sum($.values($.at($.at(kv, 1), "errors4xx")))), $.neg($.or($.at($.at(kv, 1), "p95"), () => 0))]) }), null, 15);
      $.print(`
## Routes (most errors first)

| Route | Requests | 5xx | 5xx % | 4xx by code | p50 ms | p95 ms | Baseline p95 |
|---|---|---|---|---|---|---|---|`);
      for ([k, r] of $.iter(top)) {
        bp = $.get($.get($.get($.or(base, () => $.dict()), "routes", $.dict()), k, $.dict()), "p95", "-");
        e4 = ($.join(", ", $.sorted($.items($.at(r, "errors4xx")), { key: (x) => $.neg($.at(x, 1)) }).map(([c, n]) => `${$.str(c)} ${$.str(n)}`)) || "-");
        $.print(`| \`${$.str(k)}\` | ${$.str($.at(r, "requests"))} | ${$.str($.at(r, "errors5xx"))} | ${$.str($.at(r, "rate5xx"))} | ${e4} | ${$.str($.at(r, "p50"))} | ${$.str($.at(r, "p95"))} | ${$.str(bp)} |`);
      }
    }
    if ($.T($.at(s, "warn_error_events"))) {
      $.print(`
## Warnings and errors by event

| Event | Count |
|---|---|`);
      for ([k, n] of $.iter($.sorted($.items($.at(s, "warn_error_events")), { key: (x) => $.neg($.at(x, 1)) }))) {
        $.print(`| \`${$.str(k)}\` | ${$.str(n)} |`);
      }
    }
    if ($.T(a.save_baseline)) {
      $.print(`\nSaved this window as the baseline: ${os.path.relpath(bpath)}`);
    }
  }
  sys.exit(($.T(a.alert) && $.T(found) ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
