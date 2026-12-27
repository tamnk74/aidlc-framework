#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-release-validation/scripts/smoke.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as L from "../../aidlc-workflow-status/scripts/aidlc_launch.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, datetime, http, json, os, re, sys, time, urllib } = $.std;
const __doc__ = `Smoke-test and health-check a running release, read-only, and record the result with the release.

Usage: SMOKE_TOKEN=<token> smoke.mjs --url https://staging.example.com [--ring NAME] [--token-env SMOKE_TOKEN]
                [--token-header Authorization] [--token-prefix "Bearer "] [--checks checks.json]
                [--allow-remote] [--root NNN --rc HEAD --record]

Checks come from \`--checks <file.json>\` or the \`[smoke]\` table of aidlc/config.toml (\`checks = [...]\`,
optional \`token_env\`, \`token_header\`, \`token_prefix\`). Each check is
  {"path": "/health", "status": 200, "json_key": "status", "json_value": "ok", "auth": true}
(\`status\` defaults to 200; \`json_key\` and \`json_value\` are optional; \`auth\` sends the token). With no
checks configured it only GETs \`/\` and reports the status ("skipped: no checks configured").

The token is read from the environment variable named by --token-env (default SMOKE_TOKEN) only; it is
never printed or recorded, and never accepted in --url. A check that needs a token but finds none FAILs.
Only GET requests are sent. Plain http is allowed only to 127.0.0.1 or localhost; any other host needs
--allow-remote (and https is expected). No response may contain something that looks like a secret
(private key, cloud key, bearer token, password).
--record writes operations/release/validation-<ring>.json (URL, ring, RC commit, results, time).
Exit 1 on any FAIL. Evidence for Gate G5 and the Launch exit.
`;

// shared readers
export const SECRETISH = [
  $.tuple([re.compile("-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"), "a private key"]),
  $.tuple([re.compile("AKIA[0-9A-Z]{16}"), "an AWS access key"]),
  $.tuple([re.compile("AIza[0-9A-Za-z_-]{35}"), "a Google API key"]),
  $.tuple([re.compile(String.raw`ya29\.[0-9A-Za-z_-]{20,}`), "a Google OAuth token"]),
  $.tuple([re.compile(String.raw`(?i)\"(client_secret|password|private_key)\"\s*:\s*\"[^\"]{6,}\"`), "a credential field with a value"]),
  $.tuple([re.compile(String.raw`(?i)bearer\s+[A-Za-z0-9._-]{20,}`), "a bearer token"]),
];
export function get(base, path, headers = null, timeout = 10) {
  let r, body;
  const u = urllib.parse.urlparse(base);
  const port = $.or(u.port, () => (u.scheme === "https" ? 443 : 80));
  const cls = (u.scheme === "https" ? http.client.HTTPSConnection : http.client.HTTPConnection);
  const conn = cls(u.hostname, port, { timeout: timeout });
  const t0 = time.time();
  try {
    conn.request("GET", ($.plus($.rstrip(u.path, "/"), path) || "/"), { headers: $.dict($.or(headers, () => $.dict())) });
    r = conn.getresponse();
    body = $.decode(r.read(2000000), "utf-8", { errors: "replace" });
    return $.tuple([r.status, r.getheader("Content-Type", ""), body, $.round($.times($.minus(time.time(), t0), 1000))]);
  } finally {
    conn.close();
  }
}

export function main() {
  let fh, checks, st, ct, body, ms, path, want, hdr, ok, detail, val, e, F, repo;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--url", { required: true });
  ap.add_argument("--ring", { default: "candidate", help: "the environment or ring name from the deployment plan" });
  ap.add_argument("--token-env", { default: null });
  ap.add_argument("--token-header", { default: null });
  ap.add_argument("--token-prefix", { default: null });
  ap.add_argument("--checks", { default: null, help: "JSON file with a list of checks" });
  ap.add_argument("--allow-remote", { action: "store_true" });
  ap.add_argument("--root", { default: null });
  ap.add_argument("--rc", { default: "HEAD" });
  ap.add_argument("--record", { action: "store_true" });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const sm = ($.isinstance($.get(cfg, "smoke"), $.dict) ? $.get(cfg, "smoke", $.dict()) : $.dict());
  if ($.T(a.checks)) {
    const $$1 = $.open(a.checks, { encoding: "utf-8" });
    fh = $.enter($$1);
    try {
      checks = json.load(fh);
    } finally {
      $.exit($$1);
    }
  } else {
    checks = $.get(sm, "checks", []);
  }
  const token_env = $.or(a.token_env, () => $.get(sm, "token_env", "SMOKE_TOKEN"));
  const header = $.or(a.token_header, () => $.get(sm, "token_header", "Authorization"));
  const prefix = (a.token_prefix != null ? a.token_prefix : $.get(sm, "token_prefix", "Bearer "));
  const u = urllib.parse.urlparse($.at($.split(a.url, "#"), 0));
  const local = $.in_(u.hostname, $.tuple(["127.0.0.1", "localhost"]));
  if (!$.in_(u.scheme, $.tuple(["http", "https"])) || !$.T(u.hostname)) {
    sys.exit("--url must be http(s)://host[:port]");
  }
  if (!local && !$.T(a.allow_remote)) {
    sys.exit("smoke.mjs talks to localhost by default; pass --allow-remote to check another host");
  }
  if (u.scheme === "http" && !local) {
    sys.exit("plain http is only allowed to localhost; use https");
  }
  if ($.in_("token=", a.url)) {
    sys.exit(`do not pass the token in --url; set ${$.str(token_env)} instead`);
  }
  const token = $.get(os.environ, token_env, "");
  const base = ((`${$.str(u.scheme)}://${$.str(u.hostname)}` + ($.T(u.port) ? `:${$.str(u.port)}` : "")) + $.rstrip(u.path, "/"));
  const [results, fails] = [[], []];
  function check(name, ok, detail = "") {
    $.append(results, $.dict({ check: name, ok: $.bool(ok), detail: detail }));
    $.print(`${($.T(ok) ? "PASS" : "FAIL")}  ${$.str(name)}${($.T(detail) ? $.plus(": ", detail) : "")}`);
    if (!$.T(ok)) {
      $.append(fails, name);
    }
  }
  function scan(path, body) {
    for (const [rx, what] of $.iter(SECRETISH)) {
      if ($.T($.search(rx, body))) {
        check(`${$.str(path)} leaks no secret`, false, `the response contains ${$.str(what)}`);
        return;
      }
    }
  }
  try {
    if (!$.T(checks)) {
      $.print("skipped: no checks configured ([smoke] in aidlc/config.toml or --checks); only GET / is run");
      [st, ct, body, ms] = $.unpack(get(base, "/"), 4);
      check("GET /", ($.le(200, st) && $.lt(st, 400)), `${$.str(st)} ${$.str($.at($.split(ct, ";"), 0))} in ${$.str(ms)} ms`);
      scan("/", body);
    }
    for (const c of $.iter(checks)) {
      path = $.get(c, "path", "/");
      want = $.int($.get(c, "status", 200));
      hdr = $.dict();
      if ($.T($.get(c, "auth"))) {
        if (!$.T(token)) {
          check(`GET ${$.str(path)}`, false, `needs a token: set ${$.str(token_env)}`);
          continue;
        }
        $.put(hdr, header, $.plus(prefix, token));
      }
      [st, ct, body, ms] = $.unpack(get(base, path, hdr), 4);
      [ok, detail] = [$.eq(st, want), `${$.str(st)} (want ${$.str(want)}) in ${$.str(ms)} ms`];
      if (ok && $.T($.get(c, "json_key"))) {
        try {
          val = json.loads(body);
          for (const part of $.iter($.split($.str($.at(c, "json_key")), "."))) {
            val = $.at(val, part);
          }
          if ($.in_("json_value", c) && !$.eq(val, $.at(c, "json_value"))) {
            [ok, detail] = [false, `${$.str($.at(c, "json_key"))} is not the expected value`];
          }
        } catch ($$e) {
          if ($.is_error($$e, $.ValueError, $.KeyError, $.TypeError, $.IndexError)) {
            [ok, detail] = [false, `${$.str($.at(c, "json_key"))} missing from the JSON body`];
          } else {
            throw $$e;
          }
        }
      }
      check(`GET ${$.str(path)}`, ok, detail);
      scan(path, body);
    }
  } catch ($$e) {
    if ($.is_error($$e, $.OSError, http.client.HTTPException)) {
      e = $$e;
      check("target is reachable", false, `${base}: ${$.str(e)}`);
    } else {
      throw $$e;
    }
  }
  let rec = null;
  if ($.T(a.record)) {
    F = ($.T(a.root) ? S.resolve_feature(a.root, aidlc_config.specs_root(cfg)) : null);
    if (!$.T(F)) {
      sys.exit("--record needs --root NNN");
    }
    repo = $.get(cfg, "_repo_root", ".");
    rec = $.dict({
      ring: a.ring, url: base, rc: L.sha(repo, a.rc),
      at: datetime.datetime.now().isoformat({ timespec: "seconds" }), passed: !(fails.length > 0), results: results,
    });
    L.write_json(L.release_dir(F, `validation-${$.str(a.ring)}.json`), rec);
    $.print(`Recorded in ${os.path.relpath(L.release_dir(F, `validation-${$.str(a.ring)}.json`))}`);
  }
  $.print("Result:", (fails.length > 0 ? "FAIL" : "PASS"));
  sys.exit((fails.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
