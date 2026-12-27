#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-domain-api-design/scripts/openapi_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
const { argparse, json, os, re, sys, yaml } = $.std;
/*Check an OpenAPI file for AI-DLC traceability and basic quality.

Usage: openapi_check.mjs openapi.yaml [--stories user-stories.md]
Checks: operationId unique, x-story present and known, success + error responses,
summary present, Must stories with no operation (when --stories given; for a file in construction/UOW-n/, the stories of that unit,
less those a "no API" note covers).
Exit 1 on errors. */

// shared readers
export const METHODS = $.set(["get", "post", "put", "patch", "delete"]);
export function load(path) {
  const t = $.open(path, { encoding: "utf-8" }).read();
  if ($.endswith(path, ".json")) {
    return json.loads(t);
  }
  if (yaml == null) {
    sys.exit("PyYAML is required for YAML files: pip install pyyaml --break-system-packages");
  }
  return yaml.safe_load(t);
}

export function stories_from(path) {
  let sid, pr;
  const out = $.dict();
  for (const p of $.iter($.slice(re.split(String.raw`(?m)^##\s+(?=US-\d+)`, $.open(path, { encoding: "utf-8" }).read()), 1))) {
    sid = re.match(String.raw`US-\d+`, p).group(0);
    pr = re.search(String.raw`\*\*Priority:\*\*\s*(\w+)`, p);
    $.put(out, sid, ($.T(pr) ? $.lower(pr.group(1)) : "?"));
  }
  return out;
}

export function main() {
  let where, oid, xs, codes;
  const ap = argparse.ArgumentParser();
  ap.add_argument("spec");
  ap.add_argument("--stories");
  const a = ap.parse_args();
  const spec = load(a.spec);
  const stories = ($.T(a.stories) ? stories_from(a.stories) : $.dict());
  const [errors, warns, ids, used] = [[], [], $.dict(), $.set()];
  let count = 0;
  for (const [path, item] of $.iter($.items($.or($.get(spec, "paths"), () => $.dict())))) {
    for (const [m, op] of $.iter($.items($.or(item, () => $.dict())))) {
      if (!$.in_(m, METHODS)) {
        continue;
      }
      count += 1;
      where = `${$.upper(m)} ${$.str(path)}`;
      oid = $.get(op, "operationId");
      if (!$.T(oid)) {
        $.append(errors, `${where}: missing operationId`);
      } else if ($.in_(oid, ids)) {
        $.append(errors, `${where}: duplicate operationId ${$.str(oid)} (also ${$.str($.at(ids, oid))})`);
      } else {
        $.put(ids, oid, where);
      }
      if (!$.T($.get(op, "summary"))) {
        $.append(warns, `${where}: missing summary`);
      }
      xs = $.get(op, "x-story");
      xs = ($.isinstance(xs, $.str) ? [xs] : $.or(xs, () => []));
      if (!$.T(xs)) {
        $.append(errors, `${where}: missing x-story`);
      }
      for (const s of $.iter(xs)) {
        $.add(used, s);
        if ($.T(stories) && !$.in_(s, stories)) {
          $.append(errors, `${where}: unknown story ${$.str(s)}`);
        }
      }
      codes = $.arr($.or($.get(op, "responses"), () => $.dict())).map((c) => $.str(c));
      if (!codes.some((c) => $.startswith(c, "2") || c === "default")) {
        $.append(errors, `${where}: no success response`);
      }
      if (!codes.some((c) => $.in_($.slice(c, null, 1), "45") || c === "default")) {
        $.append(warns, `${where}: no error responses declared`);
      }
    }
  }
  const feature = ($.T(a.stories) ? os.path.dirname(os.path.dirname(os.path.abspath(a.stories))) : "");
  const unit = (feature ? $.get(S.units(feature), os.path.basename(os.path.dirname(os.path.abspath(a.spec)))) : null);
  const quiet = (feature ? $.at(S.not_applicable(feature), "operation") : $.dict());
  for (const [s, pr] of $.iter($.items(stories))) {
    if (pr === "must" && !$.in_(s, used) && !$.in_(s, quiet) && (!$.T(unit) || $.in_(s, $.at(unit, "stories")))) {
      $.append(warns, `Must story ${$.str(s)} has no operation (fine if it needs no API)`);
    }
  }
  $.print(`${$.str(count)} operations checked`);
  for (const e of $.iter(errors)) {
    $.print("ERROR:", e);
  }
  for (const w of $.iter(warns)) {
    $.print("WARN:", w);
  }
  if (!(errors.length > 0)) {
    $.print("OK: no errors");
  }
  sys.exit((errors.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
