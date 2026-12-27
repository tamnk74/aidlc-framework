#!/usr/bin/env python3
"""Find UI defects in built interface code: names, labels, focus, zoom, motion. Reports file:line.

Usage: ui_check.py [--base main] [file or folder ...]

With --base, only what touches a line the change added is reported (commits since the merge base, uncommitted and new
files). With no path, every tracked UI file: .html .htm .jsx .tsx .vue .svelte .astro .css .scss .less, without tests,
stories, builds, vendored code, aidlc/ and design-hub/.
FAIL  img-alt       <img> with no alt                      field-label  a field with no label
      control-name  a button or link with no name          focus-gone   outline removed, nothing in its place
      zoom-blocked  the viewport forbids zoom               paste-blocked  a field refuses paste
      page-lang     <html> with no lang
WARN  click-div     a click handler on a plain element     link-no-href  an <a> that acts as a button
      tab-order     tabindex above 0                       autocomplete  a personal field without autocomplete
      transition-all, layout-motion, no-reduced-motion     vague-label   "Submit", "Click here"
      raw-colour    a colour that is no token (only when the project has a tokens file)
`ui-check: ignore <rule>: <reason>` in a comment on the line, or the line above, silences one rule there.
Exit 1 on any FAIL. It reads text, not a running page: a clean result is not a statement that the page is accessible.
"""
import argparse, collections, glob, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "..", d, "scripts") for d in ("aidlc-workflow-status", "aidlc-code-review")]
import aidlc_config  # noqa: E402
from diff_guard import added_lines  # noqa: E402

MARKUP, STYLES = (".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte", ".astro"), (".css", ".scss", ".less")
SKIP = re.compile(r"(^|/)(node_modules|dist|build|out|coverage|vendor|third_party|generated|\.[^/]+|aidlc|design-hub|storybook-static)/|"
                  r"\.min\.css$|\.(test|spec|stories)\.\w+$|(^|/)(__tests__|__mocks__|e2e)/")
NO_CONTROL = {"h1", "h2", "h3", "h4", "h5", "h6", "main", "section", "article", "div", "p", "svg", "dialog", "table", "ul", "ol", "nav", "form", "body"}
NATIVE = {"div", "span", "li", "td", "tr", "p", "section", "article", "img", "ul", "label", "h1", "h2", "h3", "h4"}
EVENTS = {"@click": "onclick", "on:click": "onclick", "(click)": "onclick", "v-on:click": "onclick", "ng-click": "onclick",
          "@paste": "onpaste", "on:paste": "onpaste", "(paste)": "onpaste", "v-on:paste": "onpaste",
          "@keydown": "onkeydown", "on:keydown": "onkeydown", "v-on:keydown": "onkeydown", "(keydown)": "onkeydown",
          "htmlfor": "for", "classname": "class", "v-bind": "...", "autocomplete": "autocomplete"}
VAGUE = {"submit", "ok", "click here", "here", "read more", "learn more", "more", "yes", "no"}
PERSONAL = {"email": "email", "password": "current-password or new-password", "tel": "tel"}
COLOUR = re.compile(r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b|\b(?:rgb|hsl)a?\(\s*[\d.]")
REDUCED = re.compile(r"prefers-reduced-motion|motion-(?:reduce|safe):|useReducedMotion")
IGNORE = re.compile(r"ui-check:\s*ignore\s+([\w-]+)\s*[:-]\s*(\w.*)")
Tag = collections.namedtuple("Tag", "name attrs start end")


def blank(m):
    return re.sub(r"[^\n]", " ", m.group(0))


def strip_comments(text, ext):
    text = re.sub(r"(?s)<!--.*?-->", blank, text)
    if ext not in (".html", ".htm"):
        text = re.sub(r"(?s)/\*.*?\*/", blank, text)
    if ext in (".jsx", ".tsx", ".scss", ".less"):
        text = re.sub(r"(?m)(?:(?<=^)|(?<=[\s;{}(,]))//.*$", blank, text)
    return text


def close_of(text, i, limit=6000):
    """The index just after the `>` that ends the tag opened before i, minding quotes and {braces}; None when there is none."""
    depth, quote = 0, ""
    for j in range(i, min(len(text), i + limit)):
        c = text[j]
        if quote:
            quote = "" if c == quote and text[j - 1] != "\\" else quote
        elif c in "\"'`":
            quote = c
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif c == ">" and depth <= 0:
            return j + 1
    return None


def attributes(raw):
    """Lower-cased names to raw values. A spread or bound object becomes `...`: what it holds is not known here."""
    out, i = {}, 0
    while i < len(raw):
        if raw[i] == "{":
            j, depth = i, 0
            while j < len(raw):
                depth += {"{": 1, "}": -1}.get(raw[j], 0)
                j += 1
                if not depth:
                    break
            inner = raw[i + 1:j - 1].strip()
            out[inner.lower() if re.fullmatch(r"[\w-]+", inner) else "..."] = inner
            i = j
            continue
        m = re.compile(r"[^\s=>{\"'/]+").match(raw, i)
        if not m:
            i += 1
            continue
        name, i, value = m.group(0).lower(), m.end(), ""
        eq = re.compile(r"\s*=\s*").match(raw, i)
        if eq:
            i = eq.end()
            if i < len(raw) and raw[i] in "\"'":
                j = raw.find(raw[i], i + 1)
                j = len(raw) if j < 0 else j
                value, i = raw[i + 1:j], j + 1
            elif i < len(raw) and raw[i] == "{":
                j, depth = i, 0
                while j < len(raw):
                    depth += {"{": 1, "}": -1}.get(raw[j], 0)
                    j += 1
                    if not depth:
                        break
                value, i = raw[i:j], j
            else:
                m = re.compile(r"[^\s>]*").match(raw, i)
                value, i = m.group(0), m.end()
        name = EVENTS.get(name.split(".")[0], name)
        name = re.sub(r"^(v-bind:|bind:|:)|^\[|\]$", "", name)
        out[EVENTS.get(name, name)] = value
    return out


def tags(text, html):
    for m in re.finditer(r"<([A-Za-z][\w.:-]*)", text):
        end = close_of(text, m.end())
        if end:
            yield Tag(m.group(1).lower() if html else m.group(1), attributes(text[m.end():end - 1]), m.start(), end)


def css_of(text, ext):
    """The file with everything but its styles blanked, so positions stay true."""
    if ext in STYLES:
        return text
    out, last = [], 0
    for m in re.finditer(r"(?is)<style[^>]*>(.*?)</style>", text):
        out += [re.sub(r"[^\n]", " ", text[last:m.start(1)]), m.group(1)]
        last = m.end(1)
    return "".join(out) + re.sub(r"[^\n]", " ", text[last:])


def named(tag, text, html):
    """True, False or None (cannot tell) for a button's or link's accessible name; and its plain text."""
    a = tag.attrs
    if any(k in a for k in ("aria-label", "aria-labelledby", "title", "...", "children", "v-text", "v-html", "dangerouslysetinnerhtml")):
        return True, ""
    if text[tag.end - 2] == "/" and not html:
        return False, ""
    stop = re.compile(rf"</{re.escape(tag.name)}\s*>", re.I if html else 0).search(text, tag.end)
    if not stop:
        return None, ""
    inner = text[tag.end:stop.start()]
    spans, last, plain = list(tags(inner, html)), 0, ""
    for t in spans:
        if t.start < last:
            continue
        plain, last = plain + inner[last:t.start], t.end
        if t.name == "img" and t.attrs.get("alt", "").strip("{}'\" ") or "aria-label" in t.attrs or t.name == "slot":
            return True, ""
        if t.name[0].isupper() and not re.search(r"(?i)icon|svg", t.name):
            return None, ""                             # a component that may well hold the text
    plain = re.sub(r"</[^>]*>", " ", plain + inner[last:])
    if "{" in plain:
        return True, ""
    words = re.sub(r"&[#\w]+;", " ", plain)
    return bool(re.search(r"[^\W_]", words)), re.sub(r"\s+", " ", words).strip()


def scan(path, original, tokens_known):
    """[(level, rule, start, end, message)] with character positions."""
    ext, out = os.path.splitext(path)[1].lower(), []
    html = ext in (".html", ".htm")
    text = strip_comments(original, ext)
    add = lambda level, rule, start, end, msg: out.append((level, rule, start, end, msg))
    if ext in MARKUP:
        found = list(tags(text, html))
        labels = {t.attrs["for"].strip("{}'\" ") for t in found if "for" in t.attrs}
        for t in found:
            a, at = t.attrs, (t.start, t.end)
            open_to_us = "..." not in a
            if t.name == "html" and not a.get("lang") and open_to_us:
                add("FAIL", "page-lang", *at, "<html> has no lang: a screen reader guesses the pronunciation")
            if t.name == "meta" and re.search(r"user-scalable\s*=\s*(no|0)|maximum-scale\s*=\s*1(\.0*)?\b", a.get("content", "")):
                add("FAIL", "zoom-blocked", *at, "the viewport forbids zooming")
            if t.name == "img" and "alt" not in a and open_to_us:
                add("FAIL", "img-alt", *at, '<img> has no alt (alt="" when it is decoration)')
            hidden = "hidden" in a and a["hidden"] not in ("{false}", "false")      # out of everybody's reach, so it needs no name
            if t.name in ("input", "select", "textarea") and open_to_us and not hidden and a.get("type", "").strip("{}'\" ") not in ("hidden", "submit", "button", "reset", "image"):
                before = text[:t.start]
                inside = len(re.findall(r"(?i)<label\b", before)) > len(re.findall(r"(?i)</label\s*>", before))
                ident = a.get("id", "").strip("{}'\" ")
                if not (inside or ident and ident in labels or {"aria-label", "aria-labelledby", "title"} & set(a)):
                    hint = " (a placeholder is not a label)" if "placeholder" in a else ""
                    if ident and not html:
                        add("WARN", "field-label", *at, f"<{t.name}> has the id {ident}, and no label in this file names it{hint}")
                    else:
                        add("FAIL", "field-label", *at, f"<{t.name}> has no label{hint}")
                kind = a.get("type", "").strip("{}'\" ")
                if kind in PERSONAL and "autocomplete" not in a:
                    add("WARN", "autocomplete", *at, f'<input type="{kind}"> has no autocomplete ({PERSONAL[kind]}), if it asks for the user\'s own')
            if not hidden and (t.name == "button" or t.name == "a" and ("href" in a or "onclick" in a)):
                ok, words = named(t, text, html)
                if ok is False:
                    add("FAIL", "control-name", *at, f"<{t.name}> has no name: give it text or aria-label" + (f" (`{words}` is not read as words)" if words else ""))
                elif words.lower().rstrip(".… ") in VAGUE:
                    add("WARN", "vague-label", *at, f'"{words}" does not say what will happen')
            if t.name == "a" and "onclick" in a and "href" not in a and open_to_us:
                add("WARN", "link-no-href", *at, "<a> without href is not in the tab order: use <button>, or give it an href")
            if t.name in NATIVE and "onclick" in a and open_to_us and not ("role" in a and "tabindex" in a and any(k.startswith("onkey") for k in a)) \
                    and not re.search(r"(?i)^\{?\s*\(?\w*\)?\s*=>\s*\w+\.(stopPropagation|preventDefault)\(\)\s*\}?$", a["onclick"]):
                add("WARN", "click-div", *at, f"<{t.name}> with a click handler cannot be used from the keyboard: use <button>")
            if re.fullmatch(r"[1-9]\d*", a.get("tabindex", "").strip("{}'\" ")):
                add("WARN", "tab-order", *at, f"tabindex {a['tabindex']} moves this out of the reading order")
            if "onpaste" in a and "preventdefault" in a["onpaste"].lower():
                add("FAIL", "paste-blocked", *at, "pasting is blocked: password managers and people who cannot type need it")
            css = a.get("class", "")
            if re.search(r"(?<![\w:-])(?:focus(?:-visible)?:)?outline-(?:none|hidden|0)\b", css) and \
                    not re.search(r"focus(?:-visible|-within)?:(?!outline-(?:none|hidden|0)\b)(?:ring|outline|border|shadow|bg|underline)", css):
                add("FAIL", "focus-gone", *at, "the focus outline is removed and nothing replaces it")
            if re.search(r"(?<![\w-])transition-all\b", css):
                add("WARN", "transition-all", *at, "transition-all animates everything that changes: name the properties")
            if tokens_known and COLOUR.search(" ".join(a.get(k, "") for k in ("style", "fill", "stroke", "color", "bgcolor"))):
                add("WARN", "raw-colour", *at, "a colour that is no token")
    css = css_of(text, ext)
    rules = [(m.group(1), m.group(2), m.start(2)) for m in re.finditer(r"([^{};]+)\{([^{}]*)\}", css)]
    focus = [s.strip() for sel, body, _ in rules for s in sel.split(",")
             if ":focus" in s and not re.fullmatch(r"\s*outline\s*:\s*(none|0)\s*;?\s*", body)]
    for sel, body, pos in rules:
        m = re.search(r"\boutline\s*:\s*(?:none|0)\b", body)
        if m and not re.search(r"box-shadow|(?<!-)border|outline-color|background|text-decoration", body) \
                and not re.search(r":focus:not\(:focus-visible\)|tabindex=[\"']?-1", sel):
            bare = [re.sub(r":focus(-visible|-within)?.*", "", s.strip()) for s in sel.split(",")]
            lost = [b for b, s in zip(bare, sel.split(",")) if not (b and any(f.startswith(b) and f != s.strip() for f in focus))]
            # A heading or a section gets focus from a script only, and `svg :focus` clears a default that the parts style one by one.
            quiet = lambda b: re.split(r"[\s>+~]+", b.strip())[-1].split(".")[0].split("[")[0].lower() in NO_CONTROL or (focus and (not b or b.endswith(" ")))
            if lost and all(quiet(b) for b in lost):
                add("WARN", "focus-gone", pos + m.start(), pos + m.end(), f"`{sel.strip().splitlines()[-1][:50]}` removes the focus outline: fine when only "
                    "a script puts the focus there; everything a person can tab to must show it")
            elif lost:
                add("FAIL", "focus-gone", pos + m.start(), pos + m.end(), f"`{sel.strip().splitlines()[-1][:50]}` removes the focus outline and nothing replaces it")
        for m in re.finditer(r"\btransition(?:-property)?\s*:([^;]*)", body):
            if re.search(r"(?<![\w-])all(?![\w-])", m.group(1)):
                add("WARN", "transition-all", pos + m.start(), pos + m.end(), "transition: all animates everything that changes: name the properties")
            elif re.search(r"(?<![\w-])(?:width|height|top|left|right|bottom|margin|padding)(?![\w-])", m.group(1)):
                add("WARN", "layout-motion", pos + m.start(), pos + m.end(), "animating size or position re-lays the page out at every frame: use transform")
    if tokens_known:
        for m in re.finditer(r"(?<![\w-])([\w-]+)\s*:\s*([^;{}]+)", css):
            if not m.group(1).startswith("--") and COLOUR.search(m.group(2)):
                add("WARN", "raw-colour", m.start(), m.end(), f"{m.group(1)}: {COLOUR.search(m.group(2)).group(0).rstrip('(0123456789. ')} is no token")
    for m in re.finditer(r"@keyframes\b|(?<![\w-])animation(?:-name)?\s*:\s*(?!none)|(?<![\w-])transition\s*:[^;{}]*\btransform\b", css):
        add("MOTION", "no-reduced-motion", m.start(), m.end(), "motion, and nothing in the project answers prefers-reduced-motion")
    return out, bool(REDUCED.search(text))


def git(repo, *args):
    p = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)
    return p.stdout if p.returncode == 0 else None


def ui_files(repo):
    listed = git(repo, "ls-files", "--cached", "--others", "--exclude-standard")
    if listed is None:
        listed = "\n".join(os.path.relpath(os.path.join(d, f), repo) for d, ds, fs in os.walk(repo) for f in fs if "node_modules" not in d)
    return sorted({f for f in listed.splitlines() if f.lower().endswith(MARKUP + STYLES) and not SKIP.search(f) and os.path.isfile(os.path.join(repo, f))})


def added(repo, base):
    """{file: the lines the change added}. Uncommitted lines are counted in the file as it is now."""
    point = git(repo, "merge-base", base, "HEAD") or git(repo, "merge-base", "origin/" + base, "HEAD")
    if point is None:
        sys.exit(f"no merge base with {base}: name the branch this change will merge into with --base")
    lines = collections.defaultdict(set)
    for f, n, _ in added_lines(git(repo, "diff", point.strip(), "--unified=0", "--no-ext-diff", "--no-color") or ""):
        lines[f].add(n)
    for f in (git(repo, "ls-files", "--others", "--exclude-standard") or "").splitlines():
        lines[f] = None                                   # a new file: every line
    return lines


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--base")
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = os.path.realpath(cfg.get("_repo_root", "."))
    project = ui_files(repo)
    chosen = project
    if a.paths:
        chosen = []
        for p in a.paths:
            if not os.path.exists(p):
                sys.exit(f"{p} not found")
            inside = [os.path.join(d, f) for d, ds, fs in os.walk(p) for f in fs if "node_modules" not in d] if os.path.isdir(p) else [p]
            chosen += [os.path.relpath(os.path.realpath(f), repo) for f in inside if f.lower().endswith(MARKUP + STYLES)]
        if any(os.path.isdir(p) for p in a.paths):
            chosen = [f for f in chosen if f in project or not SKIP.search(f)]
    lines = added(repo, a.base) if a.base else None
    if lines is not None:
        chosen = [f for f in chosen if f in lines]
    if not chosen:
        print("Result: SKIPPED, no UI file " + ("in this change" if a.base else "found"))
        return
    tokens = (cfg.get("design", {}) or {}).get("tokens", "") or next(
        (os.path.relpath(p, repo) for p in sorted(glob.glob(os.path.join(repo, "design-hub", "tokens.css")))), "")
    fails, warns, silenced, motion, reduced = [], [], 0, [], False
    for f in sorted(set(chosen) | set(project)):
        with open(os.path.join(repo, f), encoding="utf-8", errors="ignore") as fh:
            text = fh.read()
        if f not in chosen:
            reduced = reduced or bool(REDUCED.search(text))
            continue
        found, answers = scan(f, text, bool(tokens) and os.path.normpath(tokens) != os.path.normpath(f))
        reduced = reduced or answers
        source, colours = text.splitlines(), []
        for level, rule, start, end, msg in found:
            first = text.count("\n", 0, start) + 1
            span = range(first, text.count("\n", 0, max(start, end - 1)) + 2)
            if lines is not None and lines[f] is not None and not lines[f] & set(span):
                continue
            near = [IGNORE.search(source[n - 1]) for n in (first - 1, *span) if 0 < n <= len(source)]
            if any(m and m.group(1) == rule for m in near):
                silenced += 1
            elif level == "MOTION":
                motion.append(f"{f}:{first} {rule}: {msg}")
            elif rule == "raw-colour":
                colours.append((first, msg))
            else:
                (fails if level == "FAIL" else warns).append(f"{f}:{first} {rule}: {msg}")
        if colours:
            more = f" (+{len(colours) - 1} more in this file)" if len(colours) > 1 else ""
            warns.append(f"{f}:{colours[0][0]} raw-colour: {colours[0][1]}{more}")
    if motion and not reduced:
        warns.append(motion[0])
    print(f"{len(set(chosen))} UI file(s) read" + (f", lines added since {a.base}" if a.base else "") + (f", {silenced} finding(s) ignored with a reason" if silenced else ""))
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print(f"Result: {'FAIL' if fails else 'PASS'}, {len(fails)} to fix, {len(warns)} to look at. Keyboard, widths, zoom and screen reader: not measured here")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
