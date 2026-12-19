#!/usr/bin/env python3
"""Analyze JSON-lines logs: error patterns, latency and anomalies, read against a saved baseline.

Usage:
  log_scan.py <app.log ...> [--since 24h | --from ISO --to ISO] [--route "/orders/:id"]
              [--baseline aidlc/curate/baseline.json] [--save-baseline] [--alert] [--format md|json]
              [--ts-field ts] [--level-field level] [--msg-field msg] [--request-msg request]
              [--path-field path] [--method-field method] [--status-field status] [--code-field code]
              [--ms-field ms] [--error-field error] [--high-pattern REGEX]

Input: one JSON object per line ({ts, level, msg, ...}); a line with other text before the first `{` is read
from the `{`, a line with no JSON is counted and skipped. Field names default to the ones in brackets above
and can be renamed by flags. A request event is one whose message equals --request-msg (default `request`).
Every request path is folded into a template (the query string is dropped; numeric, UUID and long hex
segments become `:id`), so identifiers never reach the report; nor do error messages or field values: only
route templates, error codes, event names, counts, timings, and for an unhandled error the first file:line
frame.

Per route: requests, 5xx and 4xx by code, p50 and p95 latency. Per event: warn and error counts by name.
Anomalies (against the baseline when there is one, default <curate dir>/baseline.json):
  - any event whose message matches --high-pattern (default `unhandled|panic|fatal`);
  - a route whose 5xx rate is above twice its baseline and 5 points more, with 5+ requests;
  - a route whose p95 is 1.5x its baseline and 100 ms more, with 20+ requests;
  - an error code or warn/error event the baseline never saw.
With no request events in the window, the route sections print "skipped: no request events" and the
check says so instead of passing silently.
--save-baseline writes this window as the new baseline (do it on a known-good week).
--alert exits 1 when there is an anomaly (use it in a scheduled check). Read-only otherwise.
"""
import argparse, datetime, json, os, re, statistics, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_curate as C  # shared readers

ID_SEG = re.compile(r"^(\d+|[0-9a-fA-F]{8}-[0-9a-fA-F-]{27}|[0-9a-fA-F]{16,})$")
FRAME = re.compile(r"([\w./-]+\.\w{1,5}):(\d+)")


def fold(path):
    parts = str(path or "").split("?", 1)[0].split("/")
    return "/".join(":id" if ID_SEG.match(p) else p for p in parts) or "/"


def frame(text):
    """First file:line of a stack. An absolute path is cut to its longest tail that is a file of this repository
    (else its file name), so home folders and machine names never reach the report."""
    m = FRAME.search(text or "")
    if not m:
        return "?"
    path = m.group(1)
    if path.startswith("/") or re.match(r"^[A-Za-z]:", path):
        repo = aidlc_config.load().get("_repo_root", ".")
        parts = [x for x in re.split(r"[\\/]", path) if x]
        path = next(("/".join(parts[i:]) for i in range(len(parts)) if os.path.isfile(os.path.join(repo, *parts[i:]))), parts[-1])
    return f"{path}:{m.group(2)}"


def read_events(paths, f, since, until):
    """(events, skipped): events renamed to ts/level/msg/... from the configured field names."""
    events, skipped = [], 0
    for p in paths:
        with open(p, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                i = line.find("{")
                if i < 0:
                    skipped += 1 if line else 0
                    continue
                try:
                    e = json.loads(line[i:])
                except ValueError:
                    skipped += 1
                    continue
                if not isinstance(e, dict) or f["ts"] not in e or f["msg"] not in e:
                    skipped += 1
                    continue
                ts = str(e[f["ts"]])
                if (since and ts < since) or (until and ts > until):
                    continue
                events.append({k: e.get(f[k]) for k in f} | {"ts": ts})
    events.sort(key=lambda e: e["ts"])
    return events, skipped


def pct(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))] if v else None


def summarize(events, request_msg, high_rx):
    rt, ev, codes, high = {}, {}, {}, {}
    for e in events:
        msg, lvl = str(e.get("msg") or ""), e.get("level") or ""
        if msg == request_msg:
            key = f"{e.get('method') or '?'} {fold(e.get('path'))}"
            r = rt.setdefault(key, {"n": 0, "e5": 0, "e4": {}, "ms": []})
            r["n"] += 1
            st = int(e.get("status") or 0)
            code = str(e.get("code") or st)
            if st >= 500:
                r["e5"] += 1
            elif st >= 400:
                r["e4"][code] = r["e4"].get(code, 0) + 1
            if isinstance(e.get("ms"), (int, float)):
                r["ms"].append(e["ms"])
            if e.get("code"):
                codes[e["code"]] = codes.get(e["code"], 0) + 1
        elif high_rx.search(msg):
            k = f"{msg} at {frame(str(e.get('error') or ''))}"
            high[k] = high.get(k, 0) + 1
        if lvl in ("warn", "error") and msg != request_msg:
            ev[f"{lvl} {msg}"] = ev.get(f"{lvl} {msg}", 0) + 1
    routes = {k: {"requests": r["n"], "rate5xx": round(100 * r["e5"] / r["n"], 2) if r["n"] else 0, "errors5xx": r["e5"],
                  "errors4xx": r["e4"], "p50": pct(r["ms"], 50), "p95": pct(r["ms"], 95)} for k, r in rt.items()}
    span = (events[0]["ts"], events[-1]["ts"]) if events else ("", "")
    return {"from": span[0], "to": span[1], "events": len(events), "routes": routes, "codes": codes,
            "warn_error_events": ev, "high_events": high}


def anomalies(s, base):
    out = []
    for k, n in s["high_events"].items():
        out.append(("high", f"{k} x{n}"))
    b = base or {}
    for k, r in s["routes"].items():
        br = b.get("routes", {}).get(k)
        if br:
            if r["requests"] >= 5 and r["rate5xx"] > max(2 * br["rate5xx"], br["rate5xx"] + 5):
                out.append(("high", f"{k}: 5xx rate {r['rate5xx']}% vs baseline {br['rate5xx']}%"))
            if r["requests"] >= 20 and br.get("p95") and r["p95"] and r["p95"] > max(1.5 * br["p95"], br["p95"] + 100):
                out.append(("medium", f"{k}: p95 {r['p95']} ms vs baseline {br['p95']} ms"))
        elif base and r["errors5xx"]:
            out.append(("high", f"{k}: {r['errors5xx']} server error(s) on a route the baseline never saw"))
    if base:
        for c, n in s["codes"].items():
            if c not in b.get("codes", {}):
                out.append(("medium", f"error code {c} x{n} is new (not in the baseline)"))
        for k, n in s["warn_error_events"].items():
            if k not in b.get("warn_error_events", {}):
                out.append(("medium", f"event `{k}` x{n} is new (not in the baseline)"))
    order = {"high": 0, "medium": 1}
    return sorted(dict.fromkeys(out), key=lambda x: order[x[0]])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("logs", nargs="+")
    ap.add_argument("--since", default=None, help="a span back from now: 30m, 24h, 7d")
    ap.add_argument("--from", dest="frm", default=None)
    ap.add_argument("--to", default=None)
    ap.add_argument("--route", default=None, help="only this route template (detail view)")
    ap.add_argument("--baseline", default=None)
    ap.add_argument("--save-baseline", action="store_true")
    ap.add_argument("--alert", action="store_true")
    ap.add_argument("--format", default="md", choices=["md", "json"])
    ap.add_argument("--repo", default=None)
    for name, dflt in (("ts", "ts"), ("level", "level"), ("msg", "msg"), ("path", "path"), ("method", "method"),
                       ("status", "status"), ("code", "code"), ("ms", "ms"), ("error", "error")):
        ap.add_argument(f"--{name}-field", default=dflt)
    ap.add_argument("--request-msg", default="request")
    ap.add_argument("--high-pattern", default=r"(?i)unhandled|panic|fatal")
    a = ap.parse_args()
    cfg = aidlc_config.load()
    f = {k: getattr(a, f"{k}_field") for k in ("ts", "level", "msg", "path", "method", "status", "code", "ms", "error")}
    since = C.iso(datetime.datetime.now(datetime.timezone.utc) - C.parse_span(a.since)) if a.since else (C.iso(C.parse_when(a.frm)) if a.frm else None)
    until = C.iso(C.parse_when(a.to)) if a.to else None
    for p in a.logs:
        if not os.path.isfile(p):
            sys.exit(f"{p} not found")
    events, skipped = read_events(a.logs, f, since, until)
    s = summarize(events, a.request_msg, re.compile(a.high_pattern))
    if a.route:
        s["routes"] = {k: v for k, v in s["routes"].items() if k.split(" ", 1)[-1] == a.route}
    bpath = a.baseline or C.curate_dir(cfg, "baseline.json")
    base = None
    if os.path.isfile(bpath) and not a.save_baseline:
        with open(bpath, encoding="utf-8") as fh:
            base = json.load(fh)
    found = anomalies(s, base)
    if a.save_baseline:
        os.makedirs(os.path.dirname(bpath), exist_ok=True)
        with open(bpath, "w", encoding="utf-8") as fh:
            json.dump(s, fh, indent=2)
    if not events:
        print("skipped: no events matched the field names and time window (check --ts-field/--msg-field and --since)")
    if a.format == "json":
        print(json.dumps({"summary": s, "anomalies": [{"level": l, "what": w} for l, w in found],
                          "baseline": os.path.relpath(bpath) if base else None, "skipped_lines": skipped}, indent=2))
    else:
        print(f"# Log analysis: {s['from'][:19] or '-'} to {s['to'][:19] or '-'}\n")
        bl = f"{os.path.relpath(bpath)} ({base.get('from', '')[:10]} to {base.get('to', '')[:10]})" if base else "none (raw counts only; save one with --save-baseline on a good week)"
        print(f"{s['events']} event(s), {skipped} non-JSON line(s) skipped; baseline: {bl}\n")
        print("## Anomalies\n")
        print("\n".join(f"- **{l}**: {w}" for l, w in found) or "None.")
        if not s["routes"]:
            print("\n## Routes\n\nskipped: no request events in the window")
        else:
            top = sorted(s["routes"].items(), key=lambda kv: (-kv[1]["errors5xx"], -sum(kv[1]["errors4xx"].values()), -(kv[1]["p95"] or 0)))[:15]
            print("\n## Routes (most errors first)\n\n| Route | Requests | 5xx | 5xx % | 4xx by code | p50 ms | p95 ms | Baseline p95 |\n|---|---|---|---|---|---|---|---|")
            for k, r in top:
                bp = (base or {}).get("routes", {}).get(k, {}).get("p95", "-")
                e4 = ", ".join(f"{c} {n}" for c, n in sorted(r["errors4xx"].items(), key=lambda x: -x[1])) or "-"
                print(f"| `{k}` | {r['requests']} | {r['errors5xx']} | {r['rate5xx']} | {e4} | {r['p50']} | {r['p95']} | {bp} |")
        if s["warn_error_events"]:
            print("\n## Warnings and errors by event\n\n| Event | Count |\n|---|---|")
            for k, n in sorted(s["warn_error_events"].items(), key=lambda x: -x[1]):
                print(f"| `{k}` | {n} |")
        if a.save_baseline:
            print(f"\nSaved this window as the baseline: {os.path.relpath(bpath)}")
    sys.exit(1 if a.alert and found else 0)


if __name__ == "__main__":
    main()
