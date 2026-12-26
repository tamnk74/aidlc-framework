#!/usr/bin/env python3
"""Check the visual directions of a feature, or the colours of one token file.

Usage: direction_check.py --root aidlc/specs/NNN-slug
       direction_check.py --tokens design-hub/tokens.json

--root reads design/visual-direction.md and design/directions/<a|b|c>.tokens.json.
FAIL: an unfilled <placeholder>; no Subject, Audience or Job line; not two or three directions; a direction with no
      Comes from, Memorable or Given up, or without its token file or specimen; a decided status or a choice with no
      `Chosen by: <name> on <date>. VD-X`; and, per token file, a missing colour role, no $pairs, a pair under its
      contrast in any theme (text 4.5, large 3, ui 3), a pair or alias that names no token.
WARN: a common default font; body text under 16px, any size under 12px; two directions that nearly match; no choice yet.
--tokens runs the token part alone; there a missing role or $pairs is a WARN, since an existing system has its own names.
Contrast is WCAG 2 relative luminance. Colours must be #hex or rgb(); a transparent one cannot be judged and fails.
Exit 1 on any FAIL. It measures contrast, not whether a direction is any good: a person looks at the specimens.
"""
import argparse, colorsys, glob, json, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S  # shared readers

ROLES = ("color.surface.default", "color.text.default", "color.text.muted", "color.text.on-action", "color.action.primary",
         "color.border.control", "color.focus", "color.status.error")
MINIMUM = {"text": 4.5, "large": 3.0, "ui": 3.0}
DEFAULT_FONTS = ("inter", "roboto", "arial", "helvetica", "system-ui", "-apple-system", "sans-serif", "open sans")
ALIAS = re.compile(r"^\{([^{}]+)\}$")


def flatten(node, path=()):
    for k, v in node.items():
        if isinstance(v, dict) and not k.startswith("$"):
            if "$value" in v:
                yield ".".join(path + (k,)), v
            else:
                yield from flatten(v, path + (k,))


def resolve(value, values, seen=()):
    """The literal behind an alias chain, or None when it ends nowhere."""
    m = ALIAS.match(str(value).strip())
    if not m:
        return value
    name = m.group(1)
    return None if name in seen or name not in values else resolve(values[name], values, seen + (name,))


def rgb(value):
    s = str(value).strip().lower()
    m = re.fullmatch(r"#([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})", s)
    if m:
        h = m.group(1) if len(m.group(1)) > 4 else "".join(c * 2 for c in m.group(1))
        return None if len(h) == 8 and h[6:] != "ff" else tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.fullmatch(r"rgba?\(\s*(\d+)[\s,]+(\d+)[\s,]+(\d+)(?:\s*[,/]\s*([\d.]+)(%?))?\s*\)", s)
    if m and (m.group(4) is None or float(m.group(4)) == (100 if m.group(5) else 1)):
        return tuple(int(x) for x in m.groups()[:3])
    return None


def contrast(a, b):
    def lum(c):
        r, g, b = (x / 255 / 12.92 if x / 255 <= 0.04045 else ((x / 255 + 0.055) / 1.055) ** 2.4 for x in c)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def px(value):
    m = re.fullmatch(r"([\d.]+)(px|rem)", str(value).strip())
    return float(m.group(1)) * (16 if m.group(2) == "rem" else 1) if m else None


def check_tokens(path, strict):
    """(fails, warns, looks): looks is (first font, hue of the action colour), to compare directions."""
    name, fails, warns = os.path.basename(path), [], []
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        tokens = dict(flatten(data))
        assert tokens
    except (OSError, ValueError, AttributeError, AssertionError) as e:
        return [f"{name}: not a readable token file ({e or 'no tokens in it'})"], [], None
    values = {p: t["$value"] for p, t in tokens.items()}
    themes = {"default": values}
    for theme, over in (data.get("$themes") or {}).items():
        for p in over:
            if p not in values:
                fails.append(f"{name}: theme {theme} overrides {p}, which is no token")
        themes[theme] = {**values, **over}
    for theme, vals in themes.items():
        for p, v in vals.items():
            if resolve(v, vals) is None:
                fails.append(f"{name}: {p} is {v} in theme {theme}, an alias to no token")
    soft = fails if strict else warns
    for r in ROLES:
        if r not in values:
            soft.append(f"{name}: no {r}")
    pairs = data.get("$pairs") or []
    if not pairs:
        soft.append(f"{name}: no $pairs, so no contrast was checked")
    used, done = set(), 0
    for pair in pairs:
        if not (isinstance(pair, list) and len(pair) == 3 and pair[2] in MINIMUM):
            fails.append(f"{name}: $pairs entry {json.dumps(pair)} is not [foreground, background, text|large|ui]")
            continue
        fg, bg, kind = pair
        used |= {fg, bg}
        missing = [p for p in (fg, bg) if p not in values]
        if missing:
            fails.append(f"{name}: $pairs names {', '.join(missing)}, which is no token")
            continue
        for theme, vals in themes.items():
            a, b = (rgb(resolve(vals[p], vals)) for p in (fg, bg))
            if a is None or b is None:
                bad = fg if a is None else bg
                fails.append(f"{name}: {bad} ({resolve(vals[bad], vals)}) in theme {theme} is not a solid #hex or rgb() colour, so its contrast is not known")
                continue
            done += 1
            ratio = contrast(a, b)
            if ratio < MINIMUM[kind]:
                fails.append(f"{name}: {fg} on {bg} is {int(ratio * 100) / 100:.2f}:1 in theme {theme}, needs {MINIMUM[kind]:g}:1 ({kind})")
    if pairs:
        for r in ROLES:
            if r in values and r not in used:
                soft.append(f"{name}: {r} is in no $pairs entry, so its contrast is not checked")
    fonts = [str(resolve(t["$value"], values)) for t in tokens.values() if t.get("$type") == "fontFamily"]
    first = fonts[0].split(",")[0].strip(" '\"").lower() if fonts else ""
    if not first:
        soft.append(f"{name}: no fontFamily token")
    elif first in DEFAULT_FONTS:
        warns.append(f"{name}: {first} is a common default; say in the direction why this product needs it")
    for p, t in tokens.items():
        size = px(resolve(t["$value"], values)) if re.search(r"font.*size", p) else None
        if size and (size < 12 or size < 16 and p.endswith("body")):
            warns.append(f"{name}: {p} is {size:g}px")
    action = rgb(resolve(values.get("color.action.primary"), values))
    print(f"{name}: {len(tokens)} tokens, {done} contrast checks over {len(themes)} theme(s)")
    return fails, warns, (first, colorsys.rgb_to_hls(*(x / 255 for x in action))[0] * 360 if action else None)


def field(text, name):
    m = re.search(rf"(?mi)^\**{name}\b[^:\n]*:\**[ \t]*(\S.*)$", text)
    return m.group(1).strip() if m else ""


def check_feature(F):
    doc = os.path.join(F, "design", "visual-direction.md")
    text = re.sub(r"(?s)<!--.*?-->", "", S.read(doc))
    if not text:
        sys.exit(f"{doc} not found: write it with the aidlc-visual-direction skill")
    fails, warns = [], []
    for ln in re.findall(r"(?m)^.*<[a-zA-Z][^<>\n]* [^<>\n]*>.*$", text):
        fails.append(f"unfilled placeholder: {ln.strip()[:80]}")
    for name in ("Subject", "Audience", "Job"):
        if not field(text.split("\n## ")[0], name):
            fails.append(f"no **{name}** line at the top: a direction with no subject is a default")
    parts = {m.group(1): m.group(2) for m in re.finditer(r"(?ms)^## VD-([A-Z])\b(.*?)(?=^## |\Z)", text)}
    if not 2 <= len(parts) <= 3:
        fails.append(f"{len(parts)} direction(s): write two or three, `## VD-A: <name>`")
    looks = {}
    folder = os.path.join(F, "design", "directions")
    for letter, body in sorted(parts.items()):
        for name in ("Comes from", "Memorable", "Given up"):
            if not field(body, name):
                fails.append(f"VD-{letter} has no **{name}** line")
        if not os.path.isfile(os.path.join(folder, f"{letter.lower()}.html")):
            fails.append(f"VD-{letter} has no specimen design/directions/{letter.lower()}.html")
        tokens = os.path.join(folder, f"{letter.lower()}.tokens.json")
        if not os.path.isfile(tokens):
            fails.append(f"VD-{letter} has no design/directions/{letter.lower()}.tokens.json")
            continue
        f, w, looks[letter] = check_tokens(tokens, strict=True)
        fails += f
        warns += w
    known = [(k, v) for k, v in looks.items() if v and v[1] is not None]
    for i, (a, (font, hue)) in enumerate(known):
        for b, (font2, hue2) in known[i + 1:]:
            if font == font2 and min(abs(hue - hue2), 360 - abs(hue - hue2)) < 20:
                warns.append(f"VD-{a} and VD-{b} share a font and nearly the same action hue: are they two directions?")
    chosen = re.search(r"(?m)^\**Chosen by:\**[ \t]*([^\s<].*?) on (\d{4}-\d\d-\d\d)\b.*?\bVD-([A-Z])\b", text)
    decided = re.search(r"(?mi)^Status:\s*(decided|validated)", text)
    if chosen and chosen.group(3) not in parts:
        fails.append(f"the choice names VD-{chosen.group(3)}, which is not in the document")
    if not chosen and (decided or re.search(r"(?m)^\**Chosen by:", text)):
        fails.append("no `Chosen by: <name> on <YYYY-MM-DD>. VD-X`: a person chooses the direction (R4)")
    elif not chosen:
        warns.append("no direction chosen yet: show the specimens and ask")
    elif not glob.glob(os.path.join(aidlc_config.load().get("_repo_root", "."), "design-hub", "tokens.json")):
        warns.append("chosen, but design-hub/tokens.json does not exist yet (step 6)")
    return fails, warns


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    what = ap.add_mutually_exclusive_group(required=True)
    what.add_argument("--root", help="feature folder, number (003) or name")
    what.add_argument("--tokens", help="check the colours of one token file")
    a = ap.parse_args()
    if a.tokens:
        fails, warns, _ = check_tokens(a.tokens, strict=False)
    else:
        F = S.resolve_feature(a.root, aidlc_config.specs_root(aidlc_config.load()))
        if not F:
            sys.exit(f"no feature {a.root}")
        fails, warns = check_feature(F)
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
