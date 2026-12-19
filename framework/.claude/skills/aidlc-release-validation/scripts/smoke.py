#!/usr/bin/env python3
"""Smoke-test and health-check a running Kestrel, read-only, and record the result with the release.

Usage: KESTREL_SMOKE_TOKEN=<token> smoke.py --url http://127.0.0.1:7421 [--ring preview|main|image]
                [--expect-read-only] [--paths /api/contexts /api/fleet] [--root NNN --rc HEAD --record]

The token is read from the KESTREL_SMOKE_TOKEN environment variable only (the part after #token= in the
URL Kestrel printed); it is never printed or recorded. Only GET requests are sent, and only to 127.0.0.1
or localhost: a smoke test never changes a cluster, Google Cloud or the user's state.

Checks: the UI is served (/ returns HTML); /api/session answers with the token and reports the version
and whether writes are on; the API refuses a request without the token (403 BAD_TOKEN) and a foreign Host
header (403 BAD_HOST); each --paths route answers 200 with JSON within 10 s (default /api/contexts); no
response contains something that looks like a secret (private key, cloud key, bearer token, password).
--expect-read-only: FAIL unless the session says writes are off.
--record writes operations/release/validation-<ring>.json (URL, ring, RC commit, version, results, time).
Exit 1 on any FAIL. Evidence for Gate G5 (preview ring) and the Launch exit (main ring).
"""
import argparse, datetime, http.client, json, os, re, sys, time, urllib.parse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_launch as L  # shared readers

SECRETISH = [
    (re.compile(r"-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"), "a private key"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "an AWS access key"),
    (re.compile(r"AIza[0-9A-Za-z_-]{35}"), "a Google API key"),
    (re.compile(r"ya29\.[0-9A-Za-z_-]{20,}"), "a Google OAuth token"),
    (re.compile(r"(?i)\"(client_secret|password|private_key)\"\s*:\s*\"[^\"]{6,}\""), "a credential field with a value"),
    (re.compile(r"(?i)bearer\s+[A-Za-z0-9._-]{20,}"), "a bearer token"),
]


def get(base, path, token=None, host=None, timeout=10):
    u = urllib.parse.urlparse(base)
    conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=timeout)
    headers = {"Host": host or f"{u.hostname}:{u.port or 80}"}
    if token:
        headers["X-Kestrel-Token"] = token
    t0 = time.time()
    try:
        conn.request("GET", path, headers=headers)
        r = conn.getresponse()
        body = r.read(2_000_000).decode("utf-8", errors="replace")
        return r.status, r.getheader("Content-Type", ""), body, round((time.time() - t0) * 1000)
    finally:
        conn.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", required=True)
    ap.add_argument("--ring", default="preview", choices=["candidate", "preview", "main", "image"])
    ap.add_argument("--expect-read-only", action="store_true")
    ap.add_argument("--paths", nargs="*", default=["/api/contexts"])
    ap.add_argument("--root", default=None)
    ap.add_argument("--rc", default="HEAD")
    ap.add_argument("--record", action="store_true")
    a = ap.parse_args()
    u = urllib.parse.urlparse(a.url.split("#")[0])
    if u.hostname not in ("127.0.0.1", "localhost") or u.scheme != "http":
        sys.exit("smoke.py only talks to a local Kestrel (http://127.0.0.1:<port>)")
    if "token=" in a.url:
        sys.exit("do not pass the token in --url; set KESTREL_SMOKE_TOKEN instead")
    token = os.environ.get("KESTREL_SMOKE_TOKEN", "")
    base = f"http://{u.hostname}:{u.port or 80}"
    results, fails = [], []

    def check(name, ok, detail=""):
        results.append({"check": name, "ok": bool(ok), "detail": detail})
        print(f"{'PASS' if ok else 'FAIL'}  {name}{(': ' + detail) if detail else ''}")
        if not ok:
            fails.append(name)

    def scan(path, body):
        for rx, what in SECRETISH:
            if rx.search(body):
                check(f"{path} leaks no secret", False, f"the response contains {what}")
                return

    version, writes = None, None
    try:
        st, ct, body, ms = get(base, "/")
        check("UI is served", st == 200 and "html" in ct.lower(), f"{st} {ct.split(';')[0]} in {ms} ms")
        if not token:
            check("Session token given", False, "set KESTREL_SMOKE_TOKEN to the token Kestrel printed at start")
        else:
            st, ct, body, ms = get(base, "/api/session", token)
            sess = json.loads(body) if st == 200 and "json" in ct else {}
            version, writes = sess.get("version"), sess.get("writesEnabled")
            check("Session answers", st == 200 and version is not None, f"{st}, version {version}, writes {'on' if writes else 'off'}, {ms} ms")
            scan("/api/session", body)
            if a.expect_read_only:
                check("Writes are off (--read-only)", writes is False, f"writesEnabled={writes}")
        st, _, body, _ = get(base, "/api/session")
        check("API refuses a request without the token", st == 403 and "BAD_TOKEN" in body, f"{st}")
        st, _, body, _ = get(base, "/api/session", token or None, host="evil.example")
        check("API refuses a foreign Host header", st == 403 and "BAD_HOST" in body, f"{st}")
        if token:
            for p in a.paths:
                st, ct, body, ms = get(base, p, token)
                check(f"GET {p}", st == 200 and "json" in ct, f"{st} in {ms} ms")
                scan(p, body)
    except (OSError, http.client.HTTPException) as e:
        check("Kestrel is reachable", False, f"{base}: {e}")
    rec = None
    if a.record:
        cfg = aidlc_config.load()
        F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg)) if a.root else None
        if not F:
            sys.exit("--record needs --root NNN")
        repo = cfg.get("_repo_root", ".")
        rec = {"ring": a.ring, "url": base, "rc": L.sha(repo, a.rc), "version": version, "writes": writes,
               "at": datetime.datetime.now().isoformat(timespec="seconds"), "passed": not fails, "results": results}
        L.write_json(L.release_dir(F, f"validation-{a.ring}.json"), rec)
        print(f"Recorded in {os.path.relpath(L.release_dir(F, f'validation-{a.ring}.json'))}")
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
