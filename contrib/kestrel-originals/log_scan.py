#!/usr/bin/env python3
"""Analyze Kestrel's JSON logs: error patterns, latency and anomalies, read against a saved baseline.

Usage:
  log_scan.py <kestrel.log ...> [--since 24h | --from ISO --to ISO] [--route /api/ctx/:context/pins]
              [--baseline aidlc/curate/baseline.json] [--save-baseline] [--alert] [--format md|json]

Input: the lines Kestrel writes to stderr, one JSON object each ({ts, level, msg, ...}); capture them with
`pnpm start --no-open 2>> ~/kestrel.log`. Every request path is folded into its route template from
src/server/http/routes.ts, so context, namespace and object names never reach the report; nor do error
messages or field values: only route templates, error codes, event names, counts, timings, and for an
unhandled error the first src/ frame (file:line).

Per route: requests, 5xx and 4xx by code, p50 and p95 latency. Per event: warn and error counts by name.
Anomalies (against the baseline when there is one, default <curate dir>/baseline.json):
  - any `unhandled` error (always), any state file that could not be read or written (`*-unreadable`,
    `*-unwritable`), a request to an unmatched /api path;
  - a route whose 5xx rate is above twice its baseline and 5 points more, with 5+ requests;
  - a route whose p95 is 1.5x its baseline and 100 ms more, with 20+ requests;
  - an error code or warn/error event the baseline never saw.
--save-baseline writes this window as the new baseline (do it on a known-good week).
--alert exits 1 when there is an anomaly (use it in a scheduled check). Read-only otherwise.
"""
import argparse, datetime, json, os, statistics, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_curate as C  # shared readers


def pct(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))] if v else None


def summarize(events, table):
    rt, ev, codes, unhandled, unmatched = {}, {}, {}, {}, 0
    for e in events:
        msg, lvl = e.get("msg", ""), e.get("level", "")
        if msg == "request":
            tpl = C.template(e.get("path", ""), e.get("method", ""), table)
            if tpl == "<unmatched>":
                unmatched += 1
            key = f"{e.get('method', '?')} {tpl}"
            r = rt.setdefault(key, {"n": 0, "e5": 0, "e4": {}, "ms": []})
            r["n"] += 1
            st = int(e.get("status") or 0)
            if st >= 500:
                r["e5"] += 1
            elif st >= 400:
                r["e4"][e.get("code", str(st))] = r["e4"].get(e.get("code", str(st)), 0) + 1
            if isinstance(e.get("ms"), (int, float)):
                r["ms"].append(e["ms"])
            if e.get("code"):
                codes[e["code"]] = codes.get(e["code"], 0) + 1
        elif msg == "unhandled":
            f = C.frame(e.get("error", ""))
            k = f"{C.template(e.get('path', ''), '', table)} at {f}"
            unhandled[k] = unhandled.get(k, 0) + 1
        if lvl in ("warn", "error") and msg != "request":
            ev[f"{lvl} {msg}"] = ev.get(f"{lvl} {msg}", 0) + 1
    routes = {k: {"requests": r["n"], "rate5xx": round(100 * r["e5"] / r["n"], 2) if r["n"] else 0, "errors5xx": r["e5"],
                  "errors4xx": r["e4"], "p50": pct(r["ms"], 50), "p95": pct(r["ms"], 95)} for k, r in rt.items()}
    span = (events[0]["ts"], events[-1]["ts"]) if events else ("", "")
    return {"from": span[0], "to": span[1], "events": len(events), "routes": routes, "codes": codes,
            "warn_error_events": ev, "unhandled": unhandled, "unmatched_requests": unmatched}


def anomalies(s, base):
    out = []
    for k, n in s["unhandled"].items():
        out.append(("high", f"unhandled error ×{n}: {k}"))
    for k, n in s["warn_error_events"].items():
        if k.endswith(("-unreadable", "-unwritable")):
            out.append(("high", f"{k} ×{n}: a state file could not be read or written (user data)"))
    if s["unmatched_requests"]:
        out.append(("medium", f"{s['unmatched_requests']} request(s) to an /api path no route matches (an old UI, a probe, or a removed route)"))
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
                out.append(("medium", f"error code {c} ×{n} is new (not in the baseline)"))
        for k, n in s["warn_error_events"].items():
            if k not in b.get("warn_error_events", {}):
                out.append(("medium", f"event `{k}` ×{n} is new (not in the baseline)"))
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
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = a.repo or cfg.get("_repo_root", ".")
    since = C.iso(datetime.datetime.now(datetime.timezone.utc) - C.parse_span(a.since)) if a.since else (C.iso(C.parse_when(a.frm)) if a.frm else None)
    until = C.iso(C.parse_when(a.to)) if a.to else None
    for p in a.logs:
        if not os.path.isfile(p):
            sys.exit(f"{p} not found")
    events, skipped = C.parse_logs(a.logs, since, until)
    table = C.routes(repo)
    s = summarize(events, table)
    if a.route:
        s["routes"] = {k: v for k, v in s["routes"].items() if k.split(" ", 1)[-1] == a.route}
    bpath = a.baseline or C.curate_dir(cfg, "baseline.json")
    base = None
    if os.path.isfile(bpath) and not a.save_baseline:
        with open(bpath, encoding="utf-8") as f:
            base = json.load(f)
    found = anomalies(s, base)
    if a.save_baseline:
        os.makedirs(os.path.dirname(bpath), exist_ok=True)
        with open(bpath, "w", encoding="utf-8") as f:
            json.dump(s, f, indent=2)
    if a.format == "json":
        print(json.dumps({"summary": s, "anomalies": [{"level": l, "what": w} for l, w in found],
                          "baseline": os.path.relpath(bpath) if base else None, "skipped_lines": skipped}, indent=2))
    else:
        print(f"# Log analysis: {s['from'][:19] or '-'} to {s['to'][:19] or '-'}\n")
        print(f"{s['events']} event(s), {skipped} non-JSON line(s) skipped; baseline: "
              f"{os.path.relpath(bpath) + ' (' + base.get('from', '')[:10] + ' to ' + base.get('to', '')[:10] + ')' if base else 'none (raw counts only; save one with --save-baseline on a good week)'}\n")
        print("## Anomalies\n")
        print("\n".join(f"- **{l}**: {w}" for l, w in found) or "None.")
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
