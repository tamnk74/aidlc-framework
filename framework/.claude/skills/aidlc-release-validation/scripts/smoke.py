#!/usr/bin/env python3
"""Smoke-test and health-check a running release, read-only, and record the result with the release.

Usage: SMOKE_TOKEN=<token> smoke.py --url https://staging.example.com [--ring NAME] [--token-env SMOKE_TOKEN]
                [--token-header Authorization] [--token-prefix "Bearer "] [--checks checks.json]
                [--allow-remote] [--root NNN --rc HEAD --record]

Checks come from `--checks <file.json>` or the `[smoke]` table of aidlc/config.toml (`checks = [...]`,
optional `token_env`, `token_header`, `token_prefix`). Each check is
  {"path": "/health", "status": 200, "json_key": "status", "json_value": "ok", "auth": true}
(`status` defaults to 200; `json_key` and `json_value` are optional; `auth` sends the token). With no
checks configured it only GETs `/` and reports the status ("skipped: no checks configured").

The token is read from the environment variable named by --token-env (default SMOKE_TOKEN) only; it is
never printed or recorded, and never accepted in --url. A check that needs a token but finds none FAILs.
Only GET requests are sent. Plain http is allowed only to 127.0.0.1 or localhost; any other host needs
--allow-remote (and https is expected). No response may contain something that looks like a secret
(private key, cloud key, bearer token, password).
--record writes operations/release/validation-<ring>.json (URL, ring, RC commit, results, time).
Exit 1 on any FAIL. Evidence for Gate G5 and the Launch exit.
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


def get(base, path, headers=None, timeout=10):
    u = urllib.parse.urlparse(base)
    port = u.port or (443 if u.scheme == "https" else 80)
    cls = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
    conn = cls(u.hostname, port, timeout=timeout)
    t0 = time.time()
    try:
        conn.request("GET", (u.path.rstrip("/") + path) or "/", headers=dict(headers or {}))
        r = conn.getresponse()
        body = r.read(2_000_000).decode("utf-8", errors="replace")
        return r.status, r.getheader("Content-Type", ""), body, round((time.time() - t0) * 1000)
    finally:
        conn.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", required=True)
    ap.add_argument("--ring", default="candidate", help="the environment or ring name from the deployment plan")
    ap.add_argument("--token-env", default=None)
    ap.add_argument("--token-header", default=None)
    ap.add_argument("--token-prefix", default=None)
    ap.add_argument("--checks", default=None, help="JSON file with a list of checks")
    ap.add_argument("--allow-remote", action="store_true")
    ap.add_argument("--root", default=None)
    ap.add_argument("--rc", default="HEAD")
    ap.add_argument("--record", action="store_true")
    a = ap.parse_args()
    cfg = aidlc_config.load()
    sm = cfg.get("smoke", {}) if isinstance(cfg.get("smoke"), dict) else {}
    if a.checks:
        with open(a.checks, encoding="utf-8") as fh:
            checks = json.load(fh)
    else:
        checks = sm.get("checks", [])
    token_env = a.token_env or sm.get("token_env", "SMOKE_TOKEN")
    header = a.token_header or sm.get("token_header", "Authorization")
    prefix = a.token_prefix if a.token_prefix is not None else sm.get("token_prefix", "Bearer ")
    u = urllib.parse.urlparse(a.url.split("#")[0])
    local = u.hostname in ("127.0.0.1", "localhost")
    if u.scheme not in ("http", "https") or not u.hostname:
        sys.exit("--url must be http(s)://host[:port]")
    if not local and not a.allow_remote:
        sys.exit("smoke.py talks to localhost by default; pass --allow-remote to check another host")
    if u.scheme == "http" and not local:
        sys.exit("plain http is only allowed to localhost; use https")
    if "token=" in a.url:
        sys.exit(f"do not pass the token in --url; set {token_env} instead")
    token = os.environ.get(token_env, "")
    base = f"{u.scheme}://{u.hostname}" + (f":{u.port}" if u.port else "") + u.path.rstrip("/")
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

    try:
        if not checks:
            print("skipped: no checks configured ([smoke] in aidlc/config.toml or --checks); only GET / is run")
            st, ct, body, ms = get(base, "/")
            check("GET /", 200 <= st < 400, f"{st} {ct.split(';')[0]} in {ms} ms")
            scan("/", body)
        for c in checks:
            path = c.get("path", "/")
            want = int(c.get("status", 200))
            hdr = {}
            if c.get("auth"):
                if not token:
                    check(f"GET {path}", False, f"needs a token: set {token_env}")
                    continue
                hdr[header] = prefix + token
            st, ct, body, ms = get(base, path, hdr)
            ok, detail = st == want, f"{st} (want {want}) in {ms} ms"
            if ok and c.get("json_key"):
                try:
                    val = json.loads(body)
                    for part in str(c["json_key"]).split("."):
                        val = val[part]
                    if "json_value" in c and val != c["json_value"]:
                        ok, detail = False, f"{c['json_key']} is not the expected value"
                except (ValueError, KeyError, TypeError, IndexError):
                    ok, detail = False, f"{c['json_key']} missing from the JSON body"
            check(f"GET {path}", ok, detail)
            scan(path, body)
    except (OSError, http.client.HTTPException) as e:
        check("target is reachable", False, f"{base}: {e}")
    rec = None
    if a.record:
        F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg)) if a.root else None
        if not F:
            sys.exit("--record needs --root NNN")
        repo = cfg.get("_repo_root", ".")
        rec = {"ring": a.ring, "url": base, "rc": L.sha(repo, a.rc),
               "at": datetime.datetime.now().isoformat(timespec="seconds"), "passed": not fails, "results": results}
        L.write_json(L.release_dir(F, f"validation-{a.ring}.json"), rec)
        print(f"Recorded in {os.path.relpath(L.release_dir(F, f'validation-{a.ring}.json'))}")
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
