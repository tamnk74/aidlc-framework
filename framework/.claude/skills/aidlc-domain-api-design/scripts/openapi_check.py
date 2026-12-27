#!/usr/bin/env python3
"""Check an OpenAPI file for AI-DLC traceability and basic quality.

Usage: openapi_check.py openapi.yaml [--stories user-stories.md]
Checks: operationId unique, x-story present and known, success + error responses,
summary present, Must stories with no operation (when --stories given; for a file in construction/UOW-n/, the stories of that unit,
less those a "no API" note covers).
Exit 1 on errors.
"""
import argparse, json, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_specs as S  # shared readers

try:
    import yaml
except ImportError:
    yaml = None

METHODS = {"get", "post", "put", "patch", "delete"}


def load(path):
    t = open(path, encoding="utf-8").read()
    if path.endswith(".json"):
        return json.loads(t)
    if yaml is None:
        sys.exit("PyYAML is required for YAML files: pip install pyyaml --break-system-packages")
    return yaml.safe_load(t)


def stories_from(path):
    out = {}
    for p in re.split(r"(?m)^##\s+(?=US-\d+)", open(path, encoding="utf-8").read())[1:]:
        sid = re.match(r"US-\d+", p).group(0)
        pr = re.search(r"\*\*Priority:\*\*\s*(\w+)", p)
        out[sid] = pr.group(1).lower() if pr else "?"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--stories")
    a = ap.parse_args()
    spec = load(a.spec)
    stories = stories_from(a.stories) if a.stories else {}
    errors, warns, ids, used = [], [], {}, set()
    count = 0
    for path, item in (spec.get("paths") or {}).items():
        for m, op in (item or {}).items():
            if m not in METHODS:
                continue
            count += 1
            where = f"{m.upper()} {path}"
            oid = op.get("operationId")
            if not oid:
                errors.append(f"{where}: missing operationId")
            elif oid in ids:
                errors.append(f"{where}: duplicate operationId {oid} (also {ids[oid]})")
            else:
                ids[oid] = where
            if not op.get("summary"):
                warns.append(f"{where}: missing summary")
            xs = op.get("x-story")
            xs = [xs] if isinstance(xs, str) else (xs or [])
            if not xs:
                errors.append(f"{where}: missing x-story")
            for s in xs:
                used.add(s)
                if stories and s not in stories:
                    errors.append(f"{where}: unknown story {s}")
            codes = [str(c) for c in (op.get("responses") or {})]
            if not any(c.startswith("2") or c == "default" for c in codes):
                errors.append(f"{where}: no success response")
            if not any(c[:1] in "45" or c == "default" for c in codes):
                warns.append(f"{where}: no error responses declared")
    feature = os.path.dirname(os.path.dirname(os.path.abspath(a.stories))) if a.stories else ""
    unit = S.units(feature).get(os.path.basename(os.path.dirname(os.path.abspath(a.spec)))) if feature else None
    quiet = S.not_applicable(feature)["operation"] if feature else {}
    for s, pr in stories.items():
        if pr == "must" and s not in used and s not in quiet and (not unit or s in unit["stories"]):
            warns.append(f"Must story {s} has no operation (fine if it needs no API)")
    print(f"{count} operations checked")
    for e in errors:
        print("ERROR:", e)
    for w in warns:
        print("WARN:", w)
    if not errors:
        print("OK: no errors")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
