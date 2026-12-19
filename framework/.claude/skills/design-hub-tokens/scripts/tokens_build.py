#!/usr/bin/env python3
"""Build tokens.css and figma-variables.json from a DTCG-style tokens.json.

Usage: tokens_build.py tokens.json [--out DIR]
"""
import argparse, json, os, re, sys

ALIAS = re.compile(r"^\{([^{}]+)\}$")


def flatten(node, path=()):
    """Yield (dotted_path, token_dict) for every token (a dict with $value)."""
    for k, v in node.items():
        if k.startswith("$") and k != "$value":
            continue
        if isinstance(v, dict):
            if "$value" in v:
                yield ".".join(path + (k,)), v
            else:
                yield from flatten(v, path + (k,))


def css_name(p):
    return "--" + re.sub(r"[^a-zA-Z0-9]+", "-", p).strip("-").lower()


def to_css_value(val, tokens, warnings, where):
    if isinstance(val, (int, float)):
        return str(val)
    m = ALIAS.match(str(val).strip())
    if m:
        ref = m.group(1)
        if ref not in tokens:
            warnings.append(f"unresolved alias {{{ref}}} in {where}")
        return f"var({css_name(ref)})"
    return str(val)


def resolve(val, tokens, seen=()):
    m = ALIAS.match(str(val).strip())
    if not m:
        return val
    ref = m.group(1)
    if ref in seen or ref not in tokens:
        return val
    return resolve(tokens[ref].get("$value"), tokens, seen + (ref,))


def check(tok, path, warnings):
    t, v = tok.get("$type"), tok.get("$value")
    if isinstance(v, str) and ALIAS.match(v.strip()):
        return
    if t == "color" and not re.match(r"^(#([0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})|rgba?\(.*\)|hsla?\(.*\))$", str(v).strip()):
        warnings.append(f"{path}: '{v}' is not a valid color")
    if t == "dimension" and not re.match(r"^-?\d*\.?\d+(px|rem|em|%)?$", str(v).strip()):
        warnings.append(f"{path}: '{v}' is not a valid dimension")
    if t is None:
        warnings.append(f"{path}: missing $type")


def hex_to_rgba(h):
    h = h.strip().lstrip("#")
    if len(h) in (3, 4):
        h = "".join(c * 2 for c in h)
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    a = int(h[6:8], 16) / 255 if len(h) == 8 else 1
    return {"r": round(r, 4), "g": round(g, 4), "b": round(b, 4), "a": round(a, 4)}


def figma_value(tok, tokens):
    t = tok.get("$type")
    v = tok.get("$value")
    m = ALIAS.match(str(v).strip())
    if m:
        return {"alias": m.group(1).replace(".", "/")}
    if t == "color":
        s = str(v).strip()
        return hex_to_rgba(s) if s.startswith("#") else s
    if t in ("dimension", "number", "duration", "fontWeight"):
        num = re.match(r"^-?\d*\.?\d+", str(v).strip())
        if num:
            n = float(num.group(0))
            if str(v).strip().endswith("rem"):
                n *= 16
            return int(n) if n == int(n) else n
    return str(v)


def figma_type(tok):
    return {"color": "COLOR", "dimension": "FLOAT", "number": "FLOAT", "duration": "FLOAT",
            "fontWeight": "FLOAT"}.get(tok.get("$type"), "STRING")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tokens")
    ap.add_argument("--out", default=".")
    a = ap.parse_args()
    data = json.load(open(a.tokens))
    tokens = dict(flatten(data))
    warnings = []
    os.makedirs(a.out, exist_ok=True)

    lines = ["/* Generated from tokens.json. Do not edit by hand. */", ":root {"]
    for p, tok in tokens.items():
        check(tok, p, warnings)
        lines.append(f"  {css_name(p)}: {to_css_value(tok['$value'], tokens, warnings, p)};")
    lines.append("}")
    for theme, overrides in data.get("$themes", {}).items():
        body = []
        for p, v in overrides.items():
            if p not in tokens:
                warnings.append(f"theme {theme}: unknown token {p}")
            body.append(f"  {css_name(p)}: {to_css_value(v, tokens, warnings, f'theme {theme}/{p}')};")
        lines.append(f'\n[data-theme="{theme}"] {{\n' + "\n".join(body) + "\n}")
        if theme == "dark":
            lines.append("@media (prefers-color-scheme: dark) {\n  :root:not([data-theme=\"light\"]) {\n"
                         + "\n".join("  " + b for b in body) + "\n  }\n}")
    open(os.path.join(a.out, "tokens.css"), "w").write("\n".join(lines) + "\n")

    modes = ["default"] + list(data.get("$themes", {}).keys())
    colls = {}
    for p, tok in tokens.items():
        group = p.split(".")[0]
        entry = colls.setdefault(group, {"name": group, "modes": modes, "variables": []})
        values = {"default": figma_value(tok, tokens)}
        for th, ov in data.get("$themes", {}).items():
            if p in ov:
                values[th] = figma_value({"$type": tok.get("$type"), "$value": ov[p]}, tokens)
        entry["variables"].append({"name": p.replace(".", "/"), "type": figma_type(tok),
                                   "description": tok.get("$description", ""), "values": values})
    json.dump({"collections": list(colls.values())}, open(os.path.join(a.out, "figma-variables.json"), "w"), indent=2)

    print(f"{len(tokens)} tokens -> {a.out}/tokens.css, {a.out}/figma-variables.json")
    for w in warnings:
        print("WARNING:", w)
    sys.exit(0)


if __name__ == "__main__":
    main()
