#!/usr/bin/env python3
"""Audit an HTML design against design tokens.

Usage: audit_html.py file.html [--tokens tokens.json] [--base 4] [--format md|json]
Checks: hard-coded colors, off-grid spacing, off-scale font sizes, contrast,
a11y structure (lang, viewport, h1, heading order, img alt, labels, button names),
Figma-readiness (data-figma-name on top-level sections).
"""
import argparse, json, re, sys
from html.parser import HTMLParser

ALIAS = re.compile(r"^\{([^{}]+)\}$")
COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)|hsla?\([^)]*\)")


# ---------- tokens ----------
def flatten(node, path=()):
    for k, v in node.items():
        if k.startswith("$") and k != "$value":
            continue
        if isinstance(v, dict):
            if "$value" in v:
                yield ".".join(path + (k,)), v
            else:
                yield from flatten(v, path + (k,))


def resolve(v, toks, seen=()):
    m = ALIAS.match(str(v).strip())
    if m and m.group(1) in toks and m.group(1) not in seen:
        return resolve(toks[m.group(1)]["$value"], toks, seen + (m.group(1),))
    return v


def norm_color(s):
    c = parse_color(s)
    return None if c is None else tuple(round(x) for x in c[:3])


def parse_color(s):
    s = str(s).strip().lower()
    m = re.match(r"^#([0-9a-f]{3,8})$", s)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) in (6, 8):
            return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    m = re.match(r"^rgba?\(\s*(\d+)[ ,]+(\d+)[ ,]+(\d+)", s)
    if m:
        return tuple(int(x) for x in m.groups())
    return None


def lum(c):
    def f(x):
        x /= 255
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    r, g, b = c[:3]
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a, b):
    la, lb = lum(a), lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


# ---------- css ----------
def split_decls(body):
    out, cur, depth = [], "", 0
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == ";" and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur)
    res = []
    for d in out:
        if ":" in d:
            k, v = d.split(":", 1)
            res.append((k.strip().lower(), v.strip()))
    return res


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.styles, self.inline, self.tags, self._in_style = [], [], [], False
        self.text_stack = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        line = self.getpos()[0]
        self.tags.append((tag, a, line, len(self.text_stack)))
        if "style" in a and tag != "style":
            self.inline.append((a["style"], line, f"<{tag}>"))
        if tag == "style":
            self._in_style = True
            self._style_line = line
        self.text_stack.append(tag)

    def handle_endtag(self, tag):
        if tag == "style":
            self._in_style = False
        if self.text_stack:
            self.text_stack.pop()

    def handle_data(self, data):
        if self._in_style:
            self.styles.append((data, self._style_line))


def css_blocks(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        yield m.group(1).strip(), split_decls(m.group(2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("html")
    ap.add_argument("--tokens")
    ap.add_argument("--base", type=float)
    ap.add_argument("--format", default="md", choices=["md", "json"])
    a = ap.parse_args()

    src = open(a.html, encoding="utf-8").read()
    page = Page()
    page.feed(src)

    toks = {}
    if a.tokens:
        toks = dict(flatten(json.load(open(a.tokens))))
    color_to_token, scale_px = {}, set()
    base = a.base
    for p, t in toks.items():
        v = resolve(t["$value"], toks)
        if t.get("$type") == "color":
            n = norm_color(v)
            if n and (n not in color_to_token or p.split(".")[0] in ("color",) and "." in p and
                      any(w in p for w in ("text", "surface", "action", "border", "bg"))):
                color_to_token[n] = p
        if p == "spacing.base" and base is None:
            m = re.match(r"([\d.]+)px", str(v))
            base = float(m.group(1)) if m else None
        if t.get("$type") == "dimension" and "font" in p and "size" in p:
            m = re.match(r"^([\d.]+)(px|rem)$", str(v).strip())
            if m:
                scale_px.add(float(m.group(1)) * (16 if m.group(2) == "rem" else 1))
    base = base or 4

    # custom property defs (from :root-like blocks) for var resolution
    defs = {}
    blocks = []
    for css, line in page.styles:
        for sel, decls in css_blocks(css):
            blocks.append((sel, decls, line, False))
            for k, v in decls:
                if k.startswith("--"):
                    defs.setdefault(k, v)
    for st, line, el in page.inline:
        blocks.append((el + " inline", split_decls(st), line, True))

    def res_color(v, depth=0):
        v = v.strip()
        m = re.match(r"var\((--[\w-]+)(?:,\s*(.*))?\)$", v)
        if m and depth < 8:
            if m.group(1) in defs:
                return res_color(defs[m.group(1)], depth + 1)
            return res_color(m.group(2), depth + 1) if m.group(2) else None
        return parse_color(v) if parse_color(v) else None

    findings = []

    def add(sev, rule, where, msg, fix=""):
        findings.append({"severity": sev, "rule": rule, "where": where, "message": msg, "fix": fix})

    seen_hard, seen_space, seen_font = {}, {}, {}
    spacing_props = re.compile(r"^(padding|margin)(-(top|right|bottom|left|inline|block)(-(start|end))?)?$|^(row-|column-)?gap$")
    for sel, decls, line, inline in blocks:
        is_def_block = all(k.startswith("--") for k, _ in decls) if decls else False
        fg = bg = None
        for k, v in decls:
            if k.startswith("--"):
                continue
            if "var(" not in v or COLOR_RE.search(re.sub(r"var\([^)]*\)", "", v)):
                for cm in COLOR_RE.findall(re.sub(r"var\([^)]*\)", "", v)):
                    key = cm.lower()
                    n = norm_color(cm)
                    seen_hard.setdefault(key, {"count": 0, "tok": color_to_token.get(n) if n else None, "where": f"{sel} (line {line})"})
                    seen_hard[key]["count"] += 1
            if spacing_props.match(k) and "var(" not in v and "calc(" not in v:
                for num in re.findall(r"(-?[\d.]+)px", v):
                    n = abs(float(num))
                    if n and n % base != 0 and n != 1:
                        key = f"{k}:{num}px"
                        seen_space.setdefault(key, {"count": 0, "where": f"{sel} (line {line})"})
                        seen_space[key]["count"] += 1
            if k == "font-size" and "var(" not in v:
                m = re.match(r"^([\d.]+)(px|rem)$", v.strip())
                if m and scale_px:
                    px = float(m.group(1)) * (16 if m.group(2) == "rem" else 1)
                    if px not in scale_px:
                        key = v.strip()
                        seen_font.setdefault(key, {"count": 0, "where": f"{sel} (line {line})"})
                        seen_font[key]["count"] += 1
            if k == "color":
                fg = res_color(v)
            if k in ("background", "background-color"):
                bg = res_color(v.split()[0] if " " in v and "var(" not in v else v) or bg
        if fg and bg:
            r = contrast(fg, bg)
            size = next((v for k, v in decls if k == "font-size"), "")
            if r < 4.5:
                add("Blocker" if r < 3 else "Major", "Contrast", f"{sel} (line {line})",
                    f"Text/background contrast is {r:.2f}:1 (needs 4.5:1, or 3:1 for large text).",
                    "Pick a text/surface token pair that meets AA.")

    for k, d in seen_hard.items():
        fix = f"Use var(--{d['tok'].replace('.', '-')})" if d["tok"] else "Not in the system: use the nearest semantic token or propose a new one"
        add("Major", "Hard-coded color", d["where"], f"{k} used directly ({d['count']}x).", fix)
    for k, d in seen_space.items():
        prop, val = k.split(":")
        add("Major", "Off-grid spacing", d["where"], f"{prop} {val} is not a multiple of {base:g}px ({d['count']}x).",
            "Use a spacing token.")
    for k, d in seen_font.items():
        add("Major", "Off-scale type", d["where"], f"font-size {k} is not in the type scale ({d['count']}x).",
            "Use a font-size token.")

    # structure / a11y
    tags = page.tags
    html_attrs = next((a for t, a, _, _ in tags if t == "html"), None)
    if html_attrs is not None and not html_attrs.get("lang"):
        add("Major", "Accessibility", "<html>", "Missing lang attribute.", 'Add lang="en" (or the content language).')
    if not any(t == "meta" and a.get("name") == "viewport" for t, a, _, _ in tags):
        add("Minor", "Responsive", "<head>", "Missing viewport meta tag.", "Add width=device-width, initial-scale=1.")
    hs = [(int(t[1]), l) for t, a, l, _ in tags if re.fullmatch(r"h[1-6]", t)]
    if not any(h == 1 for h, _ in hs):
        add("Major", "Accessibility", "document", "No h1 heading.", "Add one h1 describing the page.")
    if sum(1 for h, _ in hs if h == 1) > 1:
        add("Minor", "Accessibility", "document", "More than one h1.", "Use a single h1.")
    prev = 0
    for h, l in hs:
        if prev and h > prev + 1:
            add("Minor", "Accessibility", f"line {l}", f"Heading level jumps from h{prev} to h{h}.", "Do not skip levels.")
        prev = h
    for t, at, l, _ in tags:
        if t == "img" and "alt" not in at:
            add("Major", "Accessibility", f"<img> line {l}", "Image without alt attribute.", 'Add alt text (alt="" if decorative).')
    label_for = {at.get("for") for t, at, _, _ in tags if t == "label"}
    for t, at, l, _ in tags:
        if t in ("input", "select", "textarea") and at.get("type") not in ("hidden", "submit", "button"):
            if not (at.get("id") in label_for and at.get("id")) and not at.get("aria-label") and not at.get("aria-labelledby"):
                add("Major", "Accessibility", f"<{t}> line {l}", "Form field has no associated label.", "Add <label for> or aria-label.")
    if "<style" in src and not re.search(r":focus-visible|:focus\b", src):
        add("Major", "Accessibility", "CSS", "No :focus / :focus-visible styles found.", "Add a visible focus style from tokens.")
    if "prefers-reduced-motion" not in src and re.search(r"animation\s*:|transition\s*:", src):
        add("Minor", "Accessibility", "CSS", "Motion used without a prefers-reduced-motion rule.", "Add a reduced-motion override.")

    # figma readiness
    top = [(t, at, l) for t, at, l, d in tags if t in ("main", "section", "header", "footer", "nav") and d <= 3]
    unnamed = [l for t, at, l in top if not at.get("data-figma-name")]
    if top and unnamed:
        add("Minor", "Figma readiness", f"lines {', '.join(map(str, unnamed[:6]))}",
            f"{len(unnamed)} top-level section(s) lack data-figma-name.", 'Add data-figma-name="Page / Section".')
    for sel, decls, line, inline in blocks:
        for k, v in decls:
            if k == "mix-blend-mode" and v != "normal" or (k == "position" and v in ("fixed", "sticky")):
                add("Minor", "Figma readiness", f"{sel} (line {line})", f"{k}: {v} does not map cleanly to Figma.", "Use flow layout / absolute inside a frame.")

    order = {"Blocker": 0, "Major": 1, "Minor": 2}
    findings.sort(key=lambda f: order[f["severity"]])
    counts = {s: sum(1 for f in findings if f["severity"] == s) for s in order}

    if a.format == "json":
        print(json.dumps({"counts": counts, "findings": findings}, indent=2))
    else:
        print(f"# Audit: {a.html}\n")
        print(f"Blocker: {counts['Blocker']} | Major: {counts['Major']} | Minor: {counts['Minor']}\n")
        for sev in order:
            items = [f for f in findings if f["severity"] == sev]
            if items:
                print(f"## {sev}")
                for f in items:
                    print(f"- **{f['rule']}** at {f['where']}: {f['message']}" + (f" Fix: {f['fix']}" if f["fix"] else ""))
                print()
        if not findings:
            print("No findings.")
    sys.exit(1 if counts["Blocker"] else 0)


if __name__ == "__main__":
    main()
