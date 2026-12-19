#!/usr/bin/env python3
"""Check a throwaway prototype: design tokens only, basic accessibility, no network, real alternatives.

Usage: prototype_check.py <design/prototypes/P-nn-slug> [--root aidlc/specs/NNN-slug] [--tokens path/to/tokens.css]

The folder is resolved inside the feature when --root is given. Every *.html in it is checked; the
variants are the variant-*.html files. A verbatim copy of the tokens file inlined in a page is ignored, so
inlining the design system is the expected way to use it.
FAIL: a raw colour (#hex, rgb(), hsl(), a named colour) outside :root; var(--x) not in the tokens file;
      no lang on <html>; <img> without alt; an input, select or textarea with no label; a button or link
      with no text and no aria-label; outline none/0 in a rule with no other focus style; a remote
      <script src>, <link href> or fetch(); fewer than two variants; a README with no Question line.
WARN: a <div>/<span> with onclick; tabindex above 0; a variant that never says empty or error;
      the keyboard and screen-reader pass not filled in.
The tokens file is --tokens, else `[design] tokens` in aidlc/config.toml, else the first tokens.css
found under design-hub/, design/ or src/ (exit 1 with a message when none exists).
Exit 1 on any FAIL. Automated checks cover only part of WCAG 2.2 AA: a person still tests by hand.
"""
import argparse, glob, html.parser, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S  # shared readers

NAMED = ("red", "blue", "green", "black", "white", "gray", "grey", "orange", "yellow", "purple", "pink",
         "navy", "teal", "silver", "maroon", "olive", "lime", "aqua", "fuchsia", "brown", "gold", "crimson")
COLOR_PROPS = r"(?:color|background(?:-color)?|border(?:-[a-z]+)*-?color|border|fill|stroke|outline(?:-color)?|box-shadow|text-shadow)"
RAW = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(")


class Page(html.parser.HTMLParser):
    """Collect what the accessibility checks need from one page."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang, self.ids_labelled, self.problems, self.warns = False, set(), [], []
        self.inputs, self.stack, self.text = [], [], {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html" and a.get("lang"):
            self.lang = True
        if tag == "img" and "alt" not in a:
            self.problems.append(f"<img src={a.get('src', '?')}> has no alt")
        if tag == "label" and a.get("for"):
            self.ids_labelled.add(a["for"])
        if tag in ("input", "select", "textarea") and a.get("type") not in ("hidden", "submit", "button"):
            labelled = a.get("aria-label") or a.get("aria-labelledby") or any(t == "label" for t, _ in self.stack)
            self.inputs.append((a.get("id"), bool(labelled), a.get("name") or a.get("id") or tag))
        if tag in ("div", "span") and "onclick" in a:
            self.warns.append(f"<{tag} onclick> is not reachable by keyboard: use <button>")
        if re.fullmatch(r"\d+", a.get("tabindex", "") or "") and int(a["tabindex"]) > 0:
            self.warns.append(f"tabindex={a['tabindex']} changes the tab order")
        if tag == "script" and re.match(r"(?i)(https?:)?//", a.get("src", "") or ""):
            self.problems.append(f"remote script {a['src']}: a prototype makes no network calls")
        if tag == "link" and re.match(r"(?i)(https?:)?//", a.get("href", "") or ""):
            self.problems.append(f"remote stylesheet {a['href']}: inline the design system instead")
        if tag in ("button", "a"):
            self.stack.append((tag, a))
            self.text[len(self.stack)] = ""
        elif tag == "label":
            self.stack.append((tag, a))

    def handle_data(self, data):
        for depth in self.text:
            self.text[depth] += data

    def handle_endtag(self, tag):
        if self.stack and self.stack[-1][0] == tag:
            t, a = self.stack.pop()
            depth = len(self.stack) + 1
            words = self.text.pop(depth, "") if t in ("button", "a") else ""
            if t in ("button", "a") and not words.strip() and not (a.get("aria-label") or a.get("aria-labelledby") or a.get("title")):
                self.problems.append(f"<{t}> with no text and no aria-label")

    def finish(self):
        for iid, labelled, name in self.inputs:
            if not labelled and iid not in self.ids_labelled:
                self.problems.append(f"input '{name}' has no label")


def styles(text):
    return "\n".join(re.findall(r"(?is)<style[^>]*>(.*?)</style>", text)) + "\n" + \
        "\n".join(re.findall(r'(?is)style="([^"]*)"', text))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("--root", help="feature folder, number (003) or name")
    ap.add_argument("--tokens", default=None, help="design tokens CSS (default: [design] tokens, else the first tokens.css under design-hub/, design/ or src/)")
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = cfg.get("_repo_root", ".")
    folder = a.folder
    if a.root and not os.path.isdir(folder):
        F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg))
        folder = os.path.join(F, folder) if F else folder
    if not os.path.isdir(folder):
        sys.exit(f"{folder} not found: build the prototype with the aidlc-prototype skill")
    tokens_path = a.tokens or (cfg.get("design", {}) or {}).get("tokens", "")
    if tokens_path and not os.path.isabs(tokens_path):
        tokens_path = os.path.join(repo, tokens_path)
    if not tokens_path:
        for top in ("design-hub", "design", "src"):
            hits = sorted(glob.glob(os.path.join(repo, top, "**", "tokens.css"), recursive=True))
            if hits:
                tokens_path = hits[0]
                break
    if not tokens_path:
        sys.exit("no design tokens CSS found under design-hub/, design/ or src/: name it with --tokens or [design] tokens in aidlc/config.toml")
    tokens_css = S.read(tokens_path)
    if not tokens_css:
        sys.exit(f"{tokens_path} not found or empty: name the design tokens with --tokens")
    tokens = set(re.findall(r"--([\w-]+)\s*:", tokens_css))
    fails, warns = [], []
    pages = sorted(glob.glob(os.path.join(folder, "*.html")))
    variants = [p for p in pages if re.match(r"variant-[a-z]\.html$", os.path.basename(p))]
    if len(variants) < 2:
        fails.append(f"{len(variants)} variant(s): build two or three variant-<a|b|c>.html to compare")
    readme = S.read(os.path.join(folder, "README.md"))
    if not re.search(r"(?m)^\**Question:?\**:?\s*[^\s<]", readme):
        fails.append("README.md has no `**Question:**` line: a prototype answers one named question")
    passes = S.table_rows(S.section(readme, "Keyboard and screen-reader"), r"^[A-Z]$")
    if not passes or any(not r.get("by, date", "").strip() for r in passes):
        warns.append("the keyboard and screen-reader pass is not filled in (a person does it, not the script)")
    for p in pages:
        name = os.path.basename(p)
        text = S.read(p).replace(tokens_css.strip(), "")
        css = styles(text)
        css_no_root = re.sub(r"(?s):root\s*\{.*?\}", "", re.sub(r"(?s)@media[^{]*\{\s*:root\s*\{.*?\}\s*\}", "", css))
        for m in RAW.finditer(css_no_root):
            fails.append(f"{name}: raw colour '{css_no_root[m.start():m.start() + 12].strip()}...': use a var(--token)")
        for m in re.finditer(rf"(?i)\b{COLOR_PROPS}\s*:\s*([^;}}\"]*)", css_no_root):
            for word in re.findall(r"[a-z]+", m.group(1).lower()):
                if word in NAMED:
                    fails.append(f"{name}: named colour '{word}': use a var(--token)")
        for v in sorted(set(re.findall(r"var\(\s*--([\w-]+)", text))):
            if v not in tokens:
                fails.append(f"{name}: var(--{v}) is not in {os.path.relpath(tokens_path, repo)} (propose it in the README)")
        for rule in re.findall(r"(?s)([^{}]*)\{([^{}]*)\}", css):
            if re.search(r"outline\s*:\s*(none|0)\b", rule[1]) and not re.search(r"box-shadow|border|outline-color|text-decoration", rule[1]):
                fails.append(f"{name}: `{rule[0].strip()[:40]}` removes the focus outline with no replacement")
        if re.search(r"\bfetch\(|XMLHttpRequest|new WebSocket|EventSource\(", text):
            fails.append(f"{name}: network call; a prototype uses fake data inline")
        page = Page()
        page.feed(text)
        page.finish()
        if not page.lang:
            fails.append(f"{name}: <html> has no lang")
        fails += [f"{name}: {x}" for x in page.problems]
        warns += [f"{name}: {x}" for x in page.warns]
        if p in variants:
            low = re.sub(r"<[^>]+>", " ", text).lower()
            for state in ("empty", "error"):
                if state not in low:
                    warns.append(f"{name}: never shows an {state} state")
    print(f"{len(pages)} page(s), {len(variants)} variant(s) checked in {folder}")
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
