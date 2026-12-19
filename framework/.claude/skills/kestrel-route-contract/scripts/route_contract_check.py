#!/usr/bin/env python3
"""Check a Kestrel unit contract (openapi.yaml) against the code and Kestrel's safety contract.

Usage: route_contract_check.py <construction/UOW-n/openapi.yaml> [--repo .]

Each operation must carry the x-kestrel-* fields described in the kestrel-route-contract skill.
FAIL: a path outside /api/; read or stream that is not GET; a missing or unknown x-kestrel field value;
      a change with guard none, no required `confirm` in the body, or without the guard's error codes;
      guardDelete on anything but pods or deployments; a Google Cloud write other than the two that
      exist; an error code not in src/server and not in x-kestrel-new-errors; `new` for a route that
      routes.ts has, `changed` for one it does not; no request example (when there is a body) or no
      success response example; an operation with a body or query parameters and no x-kestrel-zod.
WARN: production allowed-with-warning (check the six README exceptions by hand); a Secret-like response
      field on a secret route; a `new:` response type; a guard on a read.
Exit 1 on any FAIL. Requires PyYAML, as openapi_check.py does.
"""
import argparse, glob, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S  # shared readers

try:
    import yaml
except ImportError:
    yaml = None

METHODS = ("get", "post", "put", "patch", "delete")
KINDS = ("read", "change", "action", "stream")
GUARDS = ("guardWrite", "guardDelete", "guardCloudWrite", "none")
PRODUCTION = ("refused", "allowed-with-warning")
GOOGLE = ("read-only", "write: cloud-run-traffic", "write: gke-node-pool-size")
GUARD_ERRORS = {"guardWrite": ["WRITES_DISABLED", "CONFIRMATION_MISMATCH"],
                "guardCloudWrite": ["WRITES_DISABLED", "CONFIRMATION_MISMATCH"],
                "guardDelete": ["DELETES_DISABLED", "CONFIRMATION_MISMATCH"]}
SECRETISH = ("data", "stringData", "value", "values", "token", "password")


def error_codes(repo):
    codes = set()
    for f in glob.glob(os.path.join(repo, "src", "server", "**", "*.ts"), recursive=True):
        if not f.endswith(".test.ts"):
            codes |= set(re.findall(r"AppError\(\s*'([A-Z][A-Z_]+)'", S.read(f)))
    return codes


def existing_routes(repo):
    """{(method, regex)} for each route in routes.ts (`{ method: 'GET', path: '/api/...' }`)."""
    text = S.read(os.path.join(repo, "src", "server", "http", "routes.ts"))
    out = set()
    for m, p in re.findall(r"method:\s*'(GET|POST|PUT|PATCH|DELETE)'\s*,\s*path:\s*'(/api/[^']*)'", text):
        out.add((m.lower(), "^" + re.sub(r":\w+", "[^/]+", p) + "/?$"))
    return out


def route_exists(routes, method, path):
    concrete = re.sub(r"\{\w+\}", "x", path)
    return any(m == method and re.match(rx, concrete) for m, rx in routes)


def has_example(node):
    """True when a request body or response object carries an example anywhere inside it."""
    if isinstance(node, dict):
        return any(k in ("example", "examples") for k in node) or any(has_example(v) for v in node.values())
    if isinstance(node, list):
        return any(has_example(v) for v in node)
    return False


def props(schema, depth=0):
    if not isinstance(schema, dict) or depth > 6:
        return set()
    out = set((schema.get("properties") or {}).keys())
    for v in (schema.get("properties") or {}).values():
        out |= props(v, depth + 1)
    for k in ("items", "additionalProperties"):
        out |= props(schema.get(k), depth + 1)
    for k in ("allOf", "oneOf", "anyOf"):
        for s in schema.get(k) or []:
            out |= props(s, depth + 1)
    return out


def resolve(spec, node):
    if isinstance(node, dict) and "$ref" in node:
        cur = spec
        for part in node["$ref"].lstrip("#/").split("/"):
            cur = (cur or {}).get(part)
        return cur or {}
    return node or {}


def body_schema(spec, op):
    content = (resolve(spec, op.get("requestBody")).get("content") or {})
    media = content.get("application/json") or next(iter(content.values()), {}) if content else {}
    return resolve(spec, (media or {}).get("schema"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    if yaml is None:
        sys.exit("PyYAML is required: pip install pyyaml")
    if not os.path.isfile(a.spec):
        sys.exit(f"{a.spec} not found: write it with aidlc-domain-api-design and this skill")
    repo = a.repo or aidlc_config.load().get("_repo_root", ".")
    spec = yaml.safe_load(S.read(a.spec)) or {}
    codes, routes = error_codes(repo), existing_routes(repo)
    fails, warns, count = [], [], 0
    for path, item in (spec.get("paths") or {}).items():
        shared_params = (item or {}).get("parameters") or []
        for method, op in (item or {}).items():
            if method not in METHODS or not isinstance(op, dict):
                continue
            count += 1
            w = f"{method.upper()} {path}"
            f = lambda k: str(op.get(f"x-kestrel-{k}", "")).strip()
            kind, guard, change = f("kind"), f("guard"), f("change")
            if not path.startswith("/api/"):
                fails.append(f"{w}: Kestrel's API lives under /api/")
            for key, allowed in (("kind", KINDS), ("guard", GUARDS), ("change", ("new", "changed"))):
                if f(key) not in allowed:
                    fails.append(f"{w}: x-kestrel-{key} '{f(key)}' is not one of {', '.join(allowed)}")
            if kind in ("read", "stream") and method != "get":
                fails.append(f"{w}: a {kind} is a GET")
            exists = route_exists(routes, method, path)
            if change == "new" and exists:
                fails.append(f"{w}: marked new, but routes.ts already has it (use `changed`)")
            if change == "changed" and not exists:
                fails.append(f"{w}: marked changed, but routes.ts has no such route (use `new`)")
            body = body_schema(spec, op)
            params = [resolve(spec, p) for p in shared_params + (op.get("parameters") or [])]
            if (body or any(p.get("in") == "query" for p in params)) and not f("zod"):
                fails.append(f"{w}: no x-kestrel-zod: name the zod schema that validates the input")
            if not f("response"):
                fails.append(f"{w}: no x-kestrel-response: name the type in src/shared/types.ts")
            elif f("response").startswith("new:"):
                warns.append(f"{w}: new response type {f('response')[4:].strip()}: add it to src/shared/types.ts")
            errs = op.get("x-kestrel-errors") or []
            errs = [errs] if isinstance(errs, str) else errs
            new_errs = op.get("x-kestrel-new-errors") or {}
            new_errs = set(new_errs if isinstance(new_errs, (list, dict)) else [new_errs])
            for e in errs:
                if e not in codes and e not in new_errs:
                    fails.append(f"{w}: error code {e} is not in src/server; reuse one or declare it in x-kestrel-new-errors")
            if kind == "change":
                if guard == "none":
                    fails.append(f"{w}: a change runs through guardWrite, guardDelete or guardCloudWrite")
                if "confirm" not in (body.get("properties") or {}) or "confirm" not in (body.get("required") or []):
                    fails.append(f"{w}: a change needs a required `confirm` (the typed name) in its body")
                prod = f("production")
                if prod not in PRODUCTION:
                    fails.append(f"{w}: x-kestrel-production '{prod}' is not one of {', '.join(PRODUCTION)}")
                need = GUARD_ERRORS.get(guard, []) + (["PRODUCTION_READ_ONLY"] if prod == "refused" else [])
                for e in need:
                    if e not in errs:
                        fails.append(f"{w}: {guard} can answer {e}; list it in x-kestrel-errors")
                if prod == "allowed-with-warning":
                    warns.append(f"{w}: allowed on production; check it is one of the six README exceptions and shows the warning")
            elif guard not in ("none", ""):
                warns.append(f"{w}: a {kind} with {guard}; guards are for changes")
            if guard == "guardDelete" and not re.search(r"/(pods|deployments)\b", path):
                fails.append(f"{w}: Kestrel deletes only Deployments and Pods")
            g = f("google")
            if g and g not in GOOGLE:
                fails.append(f"{w}: x-kestrel-google '{g}': the only Google Cloud writes are Cloud Run traffic and GKE node pool size; "
                             "a new one needs the person's explicit decision")
            if guard == "guardCloudWrite" and not g.startswith("write:"):
                fails.append(f"{w}: guardCloudWrite but x-kestrel-google names no write")
            if g.startswith("write:") and guard != "guardCloudWrite":
                fails.append(f"{w}: a Google Cloud write runs through guardCloudWrite")
            if body and not has_example(resolve(spec, op.get("requestBody"))):
                fails.append(f"{w}: no request example")
            ok = {str(c): resolve(spec, r) for c, r in (op.get("responses") or {}).items() if str(c).startswith("2")}
            if not any(has_example(r) for r in ok.values()):
                fails.append(f"{w}: no success response example")
            if re.search(r"secret", path, re.I):
                for r in ok.values():
                    for media in (r.get("content") or {}).values():
                        leak = props(resolve(spec, media.get("schema"))) & set(SECRETISH)
                        if leak:
                            warns.append(f"{w}: response has {', '.join(sorted(leak))} on a secret route; never return a Secret's values")
    if not count:
        sys.exit(f"{a.spec}: no operations")
    print(f"{count} operation(s) checked against {len(codes)} error codes and {len(routes)} routes")
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
