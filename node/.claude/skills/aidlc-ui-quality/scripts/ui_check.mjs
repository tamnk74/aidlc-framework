#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-ui-quality/scripts/ui_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
import * as diff_guard from "../../aidlc-code-review/scripts/diff_guard.mjs";
const { argparse, collections, glob, os, re, subprocess, sys } = $.std;
const __file__ = $.file(import.meta.url);
const __doc__ = `Find UI defects in built interface code: names, labels, focus, zoom, motion. Reports file:line.

Usage: ui_check.mjs [--base main] [file or folder ...]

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
\`ui-check: ignore <rule>: <reason>\` in a comment on the line, or the line above, silences one rule there.
Exit 1 on any FAIL. It reads text, not a running page: a clean result is not a statement that the page is accessible.
`;

export const HERE = os.path.dirname(os.path.abspath(__file__));
export const [MARKUP, STYLES] = [$.tuple([".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte", ".astro"]), $.tuple([".css", ".scss", ".less"])];
export const SKIP = re.compile(String.raw`(^|/)(node_modules|dist|build|out|coverage|vendor|third_party|generated|\.[^/]+|aidlc|design-hub|storybook-static)/|\.min\.css$|\.(test|spec|stories)\.\w+$|(^|/)(__tests__|__mocks__|e2e)/`);
export const NO_CONTROL = $.set(["h1", "h2", "h3", "h4", "h5", "h6", "main", "section", "article", "div", "p", "svg", "dialog", "table", "ul", "ol", "nav", "form", "body"]);
export const NATIVE = $.set(["div", "span", "li", "td", "tr", "p", "section", "article", "img", "ul", "label", "h1", "h2", "h3", "h4"]);
export const EVENTS = $.dict({
  "@click": "onclick", "on:click": "onclick", "(click)": "onclick", "v-on:click": "onclick", "ng-click": "onclick",
  "@paste": "onpaste", "on:paste": "onpaste", "(paste)": "onpaste", "v-on:paste": "onpaste",
  "@keydown": "onkeydown", "on:keydown": "onkeydown", "v-on:keydown": "onkeydown", "(keydown)": "onkeydown",
  htmlfor: "for", classname: "class", "v-bind": "...", autocomplete: "autocomplete",
});
export const VAGUE = $.set(["submit", "ok", "click here", "here", "read more", "learn more", "more", "yes", "no"]);
export const PERSONAL = $.dict({ email: "email", password: "current-password or new-password", tel: "tel" });
export const COLOUR = re.compile(String.raw`#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b|\b(?:rgb|hsl)a?\(\s*[\d.]`);
export const REDUCED = re.compile("prefers-reduced-motion|motion-(?:reduce|safe):|useReducedMotion");
export const IGNORE = re.compile(String.raw`ui-check:\s*ignore\s+([\w-]+)\s*[:-]\s*(\w.*)`);
export const Tag = collections.namedtuple("Tag", "name attrs start end");
export function blank(m) {
  return re.sub(String.raw`[^\n]`, " ", m.group(0));
}

export function strip_comments(text, ext) {
  text = re.sub("(?s)<!--.*?-->", blank, text);
  if (!$.in_(ext, $.tuple([".html", ".htm"]))) {
    text = re.sub(String.raw`(?s)/\*.*?\*/`, blank, text);
  }
  if ($.in_(ext, $.tuple([".jsx", ".tsx", ".scss", ".less"]))) {
    text = re.sub(String.raw`(?m)(?:(?<=^)|(?<=[\s;{}(,]))//.*$`, blank, text);
  }
  return text;
}

/** The index just after the `>` that ends the tag opened before i, minding quotes and {braces}; None when there is none. */
export function close_of(text, i, limit = 6000) {
  let c;
  let [depth, quote] = [0, ""];
  for (const j of $.iter($.range(i, $.min($.len(text), $.plus(i, limit))))) {
    c = $.at(text, j);
    if ($.T(quote)) {
      quote = ($.eq(c, quote) && $.at(text, $.minus(j, 1)) !== "\\" ? "" : quote);
    } else if ($.in_(c, "\"'`")) {
      quote = c;
    } else if (c === "{") {
      depth += 1;
    } else if (c === "}") {
      depth -= 1;
    } else if (c === ">" && depth <= 0) {
      return $.plus(j, 1);
    }
  }
  return null;
}

/** Lower-cased names to raw values. A spread or bound object becomes `...`: what it holds is not known here. */
export function attributes(raw) {
  let j, depth, inner, m, name, value, eq;
  let [out, i] = [$.dict(), 0];
  while ($.lt(i, $.len(raw))) {
    if ($.at(raw, i) === "{") {
      [j, depth] = [i, 0];
      while ($.lt(j, $.len(raw))) {
        depth = $.iadd(depth, $.get($.dict({ "{": 1, "}": -1 }), $.at(raw, j), 0));
        j = $.iadd(j, 1);
        if (!$.T(depth)) {
          break;
        }
      }
      inner = $.strip($.slice(raw, $.plus(i, 1), $.minus(j, 1)));
      $.put(out, ($.T(re.fullmatch(String.raw`[\w-]+`, inner)) ? $.lower(inner) : "..."), inner);
      i = j;
      continue;
    }
    m = $.match(re.compile(String.raw`[^\s=>{\"'/]+`), raw, i);
    if (!$.T(m)) {
      i = $.iadd(i, 1);
      continue;
    }
    [name, i, value] = [$.lower(m.group(0)), m.end(), ""];
    eq = $.match(re.compile(String.raw`\s*=\s*`), raw, i);
    if ($.T(eq)) {
      i = eq.end();
      if ($.lt(i, $.len(raw)) && $.in_($.at(raw, i), "\"'")) {
        j = $.find(raw, $.at(raw, i), $.plus(i, 1));
        j = ($.lt(j, 0) ? $.len(raw) : j);
        [value, i] = [$.slice(raw, $.plus(i, 1), j), $.plus(j, 1)];
      } else if ($.lt(i, $.len(raw)) && $.at(raw, i) === "{") {
        [j, depth] = [i, 0];
        while ($.lt(j, $.len(raw))) {
          depth = $.iadd(depth, $.get($.dict({ "{": 1, "}": -1 }), $.at(raw, j), 0));
          j = $.iadd(j, 1);
          if (!$.T(depth)) {
            break;
          }
        }
        [value, i] = [$.slice(raw, i, j), j];
      } else {
        m = $.match(re.compile(String.raw`[^\s>]*`), raw, i);
        [value, i] = [m.group(0), m.end()];
      }
    }
    name = $.get(EVENTS, $.at($.split(name, "."), 0), name);
    name = re.sub(String.raw`^(v-bind:|bind:|:)|^\[|\]$`, "", name);
    $.put(out, $.get(EVENTS, name, name), value);
  }
  return out;
}

export function* tags(text, html) {
  let end;
  for (const m of $.iter(re.finditer(String.raw`<([A-Za-z][\w.:-]*)`, text))) {
    end = close_of(text, m.end());
    if ($.T(end)) {
      yield Tag(($.T(html) ? $.lower(m.group(1)) : m.group(1)), attributes($.slice(text, m.end(), $.minus(end, 1))), m.start(), end);
    }
  }
}

/** The file with everything but its styles blanked, so positions stay true. */
export function css_of(text, ext) {
  if ($.in_(ext, STYLES)) {
    return text;
  }
  let [out, last] = [[], 0];
  for (const m of $.iter(re.finditer("(?is)<style[^>]*>(.*?)</style>", text))) {
    out = $.iadd(out, [re.sub(String.raw`[^\n]`, " ", $.slice(text, last, m.start(1))), m.group(1)]);
    last = m.end(1);
  }
  return ($.join("", out) + re.sub(String.raw`[^\n]`, " ", $.slice(text, last)));
}

/** True, False or None (cannot tell) for a button's or link's accessible name; and its plain text. */
export function named(tag, text, html) {
  const a = tag.attrs;
  if ($.arr($.tuple(["aria-label", "aria-labelledby", "title", "...", "children", "v-text", "v-html", "dangerouslysetinnerhtml"])).some((k) => $.in_(k, a))) {
    return $.tuple([true, ""]);
  }
  if ($.at(text, $.minus(tag.end, 2)) === "/" && !$.T(html)) {
    return $.tuple([false, ""]);
  }
  const stop = $.search(re.compile(`</${re.escape(tag.name)}\\s*>`, ($.T(html) ? re.I : 0)), text, tag.end);
  if (!$.T(stop)) {
    return $.tuple([null, ""]);
  }
  const inner = $.slice(text, tag.end, stop.start());
  let [spans, last, plain] = [$.list(tags(inner, html)), 0, ""];
  for (const t of $.iter(spans)) {
    if ($.lt(t.start, last)) {
      continue;
    }
    [plain, last] = [$.plus(plain, $.slice(inner, last, t.start)), t.end];
    if ((t.name === "img" && $.strip($.get(t.attrs, "alt", ""), "{}'\" ")) || $.in_("aria-label", t.attrs) || t.name === "slot") {
      return $.tuple([true, ""]);
    }
    if ($.isupper($.at(t.name, 0)) && !$.T(re.search("(?i)icon|svg", t.name))) {
      return $.tuple([null, ""]);  // a component that may well hold the text
    }
  }
  plain = re.sub("</[^>]*>", " ", $.plus(plain, $.slice(inner, last)));
  if ($.in_("{", plain)) {
    return $.tuple([true, ""]);
  }
  const words = re.sub(String.raw`&[#\w]+;`, " ", plain);
  return $.tuple([$.bool(re.search(String.raw`[^\W_]`, words)), $.strip(re.sub(String.raw`\s+`, " ", words))]);
}

/** [(level, rule, start, end, message)] with character positions. */
export function scan(path, original, tokens_known) {
  let pos, found, labels, t, a, at, open_to_us, hidden, before, inside, ident, hint, kind, ok, words, css, sel, body, m, bare, lost, quiet;
  const [ext, out] = [$.lower($.at(os.path.splitext(path), 1)), []];
  const html = $.in_(ext, $.tuple([".html", ".htm"]));
  const text = strip_comments(original, ext);
  const add = (level, rule, start, end, msg) => $.append(out, $.tuple([level, rule, start, end, msg]));
  if ($.in_(ext, MARKUP)) {
    found = $.list(tags(text, html));
    labels = $.set(found.filter((t) => $.in_("for", t.attrs)).map((t) => $.strip($.at(t.attrs, "for"), "{}'\" ")));
    for (t of $.iter(found)) {
      [a, at] = [t.attrs, $.tuple([t.start, t.end])];
      open_to_us = !$.in_("...", a);
      if (t.name === "html" && !$.T($.get(a, "lang")) && open_to_us) {
        add("FAIL", "page-lang", ...$.arr(at), "<html> has no lang: a screen reader guesses the pronunciation");
      }
      if (t.name === "meta" && $.T(re.search(String.raw`user-scalable\s*=\s*(no|0)|maximum-scale\s*=\s*1(\.0*)?\b`, $.get(a, "content", "")))) {
        add("FAIL", "zoom-blocked", ...$.arr(at), "the viewport forbids zooming");
      }
      if (t.name === "img" && !$.in_("alt", a) && open_to_us) {
        add("FAIL", "img-alt", ...$.arr(at), "<img> has no alt (alt=\"\" when it is decoration)");
      }
      hidden = ($.in_("hidden", a) && !$.in_($.at(a, "hidden"), $.tuple(["{false}", "false"])));  // out of everybody's reach, so it needs no name
      if ($.in_(t.name, $.tuple(["input", "select", "textarea"])) && open_to_us && !hidden && !$.in_($.strip($.get(a, "type", ""), "{}'\" "), $.tuple(["hidden", "submit", "button", "reset", "image"]))) {
        before = $.slice(text, null, t.start);
        inside = $.len(re.findall(String.raw`(?i)<label\b`, before)) > $.len(re.findall(String.raw`(?i)</label\s*>`, before));
        ident = $.strip($.get(a, "id", ""), "{}'\" ");
        if (!(inside || (ident && $.in_(ident, labels)) || $.T($.bitand($.set(["aria-label", "aria-labelledby", "title"]), $.set(a))))) {
          hint = ($.in_("placeholder", a) ? " (a placeholder is not a label)" : "");
          if (ident && !html) {
            add("WARN", "field-label", ...$.arr(at), `<${$.str(t.name)}> has the id ${ident}, and no label in this file names it${hint}`);
          } else {
            add("FAIL", "field-label", ...$.arr(at), `<${$.str(t.name)}> has no label${hint}`);
          }
        }
        kind = $.strip($.get(a, "type", ""), "{}'\" ");
        if ($.in_(kind, PERSONAL) && !$.in_("autocomplete", a)) {
          add("WARN", "autocomplete", ...$.arr(at), `<input type="${kind}"> has no autocomplete (${$.str($.at(PERSONAL, kind))}), if it asks for the user's own`);
        }
      }
      if (!hidden && (t.name === "button" || (t.name === "a" && ($.in_("href", a) || $.in_("onclick", a))))) {
        [ok, words] = $.unpack(named(t, text, html), 2);
        if (ok === false) {
          add("FAIL", "control-name", ...$.arr(at), (`<${$.str(t.name)}> has no name: give it text or aria-label` + ($.T(words) ? ` (\`${$.str(words)}\` is not read as words)` : "")));
        } else if ($.in_($.rstrip($.lower(words), ".… "), VAGUE)) {
          add("WARN", "vague-label", ...$.arr(at), `"${$.str(words)}" does not say what will happen`);
        }
      }
      if (t.name === "a" && $.in_("onclick", a) && !$.in_("href", a) && open_to_us) {
        add("WARN", "link-no-href", ...$.arr(at), "<a> without href is not in the tab order: use <button>, or give it an href");
      }
      if ($.in_(t.name, NATIVE) && $.in_("onclick", a) && open_to_us && !($.in_("role", a) && $.in_("tabindex", a) && $.arr(a).some((k) => $.startswith(k, "onkey"))) && !$.T(re.search(String.raw`(?i)^\{?\s*\(?\w*\)?\s*=>\s*\w+\.(stopPropagation|preventDefault)\(\)\s*\}?$`, $.at(a, "onclick")))) {
        add("WARN", "click-div", ...$.arr(at), `<${$.str(t.name)}> with a click handler cannot be used from the keyboard: use <button>`);
      }
      if ($.T(re.fullmatch(String.raw`[1-9]\d*`, $.strip($.get(a, "tabindex", ""), "{}'\" ")))) {
        add("WARN", "tab-order", ...$.arr(at), `tabindex ${$.str($.at(a, "tabindex"))} moves this out of the reading order`);
      }
      if ($.in_("onpaste", a) && $.in_("preventdefault", $.lower($.at(a, "onpaste")))) {
        add("FAIL", "paste-blocked", ...$.arr(at), "pasting is blocked: password managers and people who cannot type need it");
      }
      css = $.get(a, "class", "");
      if ($.T(re.search(String.raw`(?<![\w:-])(?:focus(?:-visible)?:)?outline-(?:none|hidden|0)\b`, css)) && !$.T(re.search(String.raw`focus(?:-visible|-within)?:(?!outline-(?:none|hidden|0)\b)(?:ring|outline|border|shadow|bg|underline)`, css))) {
        add("FAIL", "focus-gone", ...$.arr(at), "the focus outline is removed and nothing replaces it");
      }
      if ($.T(re.search(String.raw`(?<![\w-])transition-all\b`, css))) {
        add("WARN", "transition-all", ...$.arr(at), "transition-all animates everything that changes: name the properties");
      }
      if ($.T(tokens_known) && $.T($.search(COLOUR, $.join(" ", $.arr($.tuple(["style", "fill", "stroke", "color", "bgcolor"])).map((k) => $.get(a, k, "")))))) {
        add("WARN", "raw-colour", ...$.arr(at), "a colour that is no token");
      }
    }
  }
  css = css_of(text, ext);
  const rules = $.arr(re.finditer(String.raw`([^{};]+)\{([^{}]*)\}`, css)).map((m) => $.tuple([m.group(1), m.group(2), m.start(2)]));
  const focus = rules.flatMap(([sel, body, _]) => $.split(sel, ",").filter((s) => $.in_(":focus", s) && !$.T(re.fullmatch(String.raw`\s*outline\s*:\s*(none|0)\s*;?\s*`, body))).map((s) => $.strip(s)));
  for ([sel, body, pos] of $.iter(rules)) {
    m = re.search(String.raw`\boutline\s*:\s*(?:none|0)\b`, body);
    if ($.T(m) && !$.T(re.search("box-shadow|(?<!-)border|outline-color|background|text-decoration", body)) && !$.T(re.search(String.raw`:focus:not\(:focus-visible\)|tabindex=[\"']?-1`, sel))) {
      bare = $.split(sel, ",").map((s) => re.sub(":focus(-visible|-within)?.*", "", $.strip(s)));
      lost = $.arr($.zip(bare, $.split(sel, ","))).filter(([b, s]) => !($.T(b) && focus.some((f) => $.startswith(f, b) && f !== $.strip(s)))).map(([b, s]) => b);
      // A heading or a section gets focus from a script only, and `svg :focus` clears a default that the parts style one by one.
      quiet = (b) => ($.in_($.lower($.at($.split($.at($.split($.at(re.split(String.raw`[\s>+~]+`, $.strip(b)), -1), "."), 0), "["), 0)), NO_CONTROL) || $.and(focus, () => (!$.T(b) || $.endswith(b, " "))));
      if (lost.length > 0 && lost.every((b) => $.T(quiet(b)))) {
        add("WARN", "focus-gone", $.plus(pos, m.start()), $.plus(pos, m.end()), `\`${$.str($.slice($.at($.splitlines($.strip(sel)), -1), null, 50))}\` removes the focus outline: fine when only a script puts the focus there; everything a person can tab to must show it`);
      } else if (lost.length > 0) {
        add("FAIL", "focus-gone", $.plus(pos, m.start()), $.plus(pos, m.end()), `\`${$.str($.slice($.at($.splitlines($.strip(sel)), -1), null, 50))}\` removes the focus outline and nothing replaces it`);
      }
    }
    for (m of $.iter(re.finditer(String.raw`\btransition(?:-property)?\s*:([^;]*)`, body))) {
      if ($.T(re.search(String.raw`(?<![\w-])all(?![\w-])`, m.group(1)))) {
        add("WARN", "transition-all", $.plus(pos, m.start()), $.plus(pos, m.end()), "transition: all animates everything that changes: name the properties");
      } else if ($.T(re.search(String.raw`(?<![\w-])(?:width|height|top|left|right|bottom|margin|padding)(?![\w-])`, m.group(1)))) {
        add("WARN", "layout-motion", $.plus(pos, m.start()), $.plus(pos, m.end()), "animating size or position re-lays the page out at every frame: use transform");
      }
    }
  }
  if ($.T(tokens_known)) {
    for (m of $.iter(re.finditer(String.raw`(?<![\w-])([\w-]+)\s*:\s*([^;{}]+)`, css))) {
      if (!$.startswith(m.group(1), "--") && $.T($.search(COLOUR, m.group(2)))) {
        add("WARN", "raw-colour", m.start(), m.end(), `${$.str(m.group(1))}: ${$.rstrip($.search(COLOUR, m.group(2)).group(0), "(0123456789. ")} is no token`);
      }
    }
  }
  for (m of $.iter(re.finditer(String.raw`@keyframes\b|(?<![\w-])animation(?:-name)?\s*:\s*(?!none)|(?<![\w-])transition\s*:[^;{}]*\btransform\b`, css))) {
    add("MOTION", "no-reduced-motion", m.start(), m.end(), "motion, and nothing in the project answers prefers-reduced-motion");
  }
  return $.tuple([out, $.bool($.search(REDUCED, text))]);
}

export function git(repo, ...args) {
  const p = subprocess.run(["git", "-C", repo, ...$.arr(args)], { capture_output: true, text: true });
  return ($.eq(p.returncode, 0) ? p.stdout : null);
}

export function ui_files(repo) {
  let listed = git(repo, "ls-files", "--cached", "--others", "--exclude-standard");
  if (listed == null) {
    listed = $.join("\n", $.arr(os.walk(repo)).flatMap(([d, ds, fs]) => $.arr(fs).filter((f) => !$.in_("node_modules", d)).map((f) => os.path.relpath(os.path.join(d, f), repo))));
  }
  return $.sorted($.set($.splitlines(listed).filter((f) => $.endswith($.lower(f), $.plus(MARKUP, STYLES)) && !$.T($.search(SKIP, f)) && os.path.isfile(os.path.join(repo, f)))));
}

/** {file: the lines the change added}. Uncommitted lines are counted in the file as it is now. */
export function added(repo, base) {
  const point = $.or(git(repo, "merge-base", base, "HEAD"), () => git(repo, "merge-base", $.plus("origin/", base), "HEAD"));
  if (point == null) {
    sys.exit(`no merge base with ${$.str(base)}: name the branch this change will merge into with --base`);
  }
  const lines = collections.defaultdict($.set);
  for (const [f, n, _] of $.iter(diff_guard.added_lines($.or(git(repo, "diff", $.strip(point), "--unified=0", "--no-ext-diff", "--no-color"), () => "")))) {
    $.add($.at(lines, f), n);
  }
  for (const f of $.iter($.splitlines($.or(git(repo, "ls-files", "--others", "--exclude-standard"), () => "")))) {
    $.put(lines, f, null);  // a new file: every line
  }
  return lines;
}

export function main() {
  let p, inside, f, fh, text, found, answers, source, colours, first, span, near, more;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("paths", { nargs: "*" });
  ap.add_argument("--base");
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = os.path.realpath($.get(cfg, "_repo_root", "."));
  const project = ui_files(repo);
  let chosen = project;
  if ($.T(a.paths)) {
    chosen = [];
    for (p of $.iter(a.paths)) {
      if (!os.path.exists(p)) {
        sys.exit(`${$.str(p)} not found`);
      }
      inside = (os.path.isdir(p) ? $.arr(os.walk(p)).flatMap(([d, ds, fs]) => $.arr(fs).filter((f) => !$.in_("node_modules", d)).map((f) => os.path.join(d, f))) : [p]);
      chosen = $.iadd(chosen, inside.filter((f) => $.endswith($.lower(f), $.plus(MARKUP, STYLES))).map((f) => os.path.relpath(os.path.realpath(f), repo)));
    }
    if ($.arr(a.paths).some((p) => os.path.isdir(p))) {
      chosen = $.arr(chosen).filter((f) => $.in_(f, project) || !$.T($.search(SKIP, f)));
    }
  }
  const lines = ($.T(a.base) ? added(repo, a.base) : null);
  if (lines != null) {
    chosen = $.arr(chosen).filter((f) => $.in_(f, lines));
  }
  if (!$.T(chosen)) {
    $.print(("Result: SKIPPED, no UI file " + ($.T(a.base) ? "in this change" : "found")));
    return;
  }
  const tokens = $.or($.get($.or($.get(cfg, "design", $.dict()), () => $.dict()), "tokens", ""), () => $.first($.sorted(glob.glob(os.path.join(repo, "design-hub", "tokens.css"))), (p) => true, (p) => os.path.relpath(p, repo), ""));
  let [fails, warns, silenced, motion, reduced] = [[], [], 0, [], false];
  for (f of $.iter($.sorted($.bitor($.set(chosen), $.set(project))))) {
    const $$1 = $.open(os.path.join(repo, f), { encoding: "utf-8", errors: "ignore" });
    fh = $.enter($$1);
    try {
      text = fh.read();
    } finally {
      $.exit($$1);
    }
    if (!$.in_(f, chosen)) {
      reduced = $.or(reduced, () => $.bool($.search(REDUCED, text)));
      continue;
    }
    [found, answers] = $.unpack(scan(f, text, ($.bool(tokens) && os.path.normpath(tokens) !== os.path.normpath(f))), 2);
    reduced = $.or(reduced, () => answers);
    [source, colours] = [$.splitlines(text), []];
    for (const [level, rule, start, end, msg] of $.iter(found)) {
      first = $.plus($.count(text, "\n", 0, start), 1);
      span = $.range(first, $.plus($.count(text, "\n", 0, $.max(start, $.minus(end, 1))), 2));
      if (lines != null && $.at(lines, f) != null && !$.T($.bitand($.at(lines, f), $.set(span)))) {
        continue;
      }
      near = $.arr($.tuple([$.minus(first, 1), ...$.arr(span)])).filter((n) => ($.lt(0, n) && $.le(n, $.len(source)))).map((n) => $.search(IGNORE, $.at(source, $.minus(n, 1))));
      if (near.some((m) => $.T(m) && $.eq(m.group(1), rule))) {
        silenced += 1;
      } else if (level === "MOTION") {
        $.append(motion, `${$.str(f)}:${$.str(first)} ${$.str(rule)}: ${$.str(msg)}`);
      } else if (rule === "raw-colour") {
        $.append(colours, $.tuple([first, msg]));
      } else {
        $.append((level === "FAIL" ? fails : warns), `${$.str(f)}:${$.str(first)} ${$.str(rule)}: ${$.str(msg)}`);
      }
    }
    if (colours.length > 0) {
      more = ($.len(colours) > 1 ? ` (+${$.str(($.len(colours) - 1))} more in this file)` : "");
      $.append(warns, `${$.str(f)}:${$.str($.at($.at(colours, 0), 0))} raw-colour: ${$.str($.at($.at(colours, 0), 1))}${more}`);
    }
  }
  if (motion.length > 0 && !$.T(reduced)) {
    $.append(warns, $.at(motion, 0));
  }
  $.print(((`${$.str($.len($.set(chosen)))} UI file(s) read` + ($.T(a.base) ? `, lines added since ${$.str(a.base)}` : "")) + (silenced ? `, ${$.str(silenced)} finding(s) ignored with a reason` : "")));
  for (const x of $.iter(fails)) {
    $.print("FAIL:", x);
  }
  for (const x of $.iter(warns)) {
    $.print("WARN:", x);
  }
  $.print(`Result: ${(fails.length > 0 ? "FAIL" : "PASS")}, ${$.str($.len(fails))} to fix, ${$.str($.len(warns))} to look at. Keyboard, widths, zoom and screen reader: not measured here`);
  sys.exit((fails.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
