#!/usr/bin/env node
// Made from framework/.claude/skills/design-hub-review/scripts/audit_html.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
const { argparse, html, json, re, sys } = $.std;
/*Audit an HTML design against design tokens.

Usage: audit_html.mjs file.html [--tokens tokens.json] [--base 4] [--format md|json]
Checks: hard-coded colors, off-grid spacing, off-scale font sizes, contrast,
a11y structure (lang, viewport, h1, heading order, img alt, labels, button names),
Figma-readiness (data-figma-name on top-level sections). */

export const ALIAS = re.compile(String.raw`^\{([^{}]+)\}$`);
export const COLOR_RE = re.compile(String.raw`#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)|hsla?\([^)]*\)`);
// ---------- tokens ----------
export function* flatten(node, path = $.tuple([])) {
  for (const [k, v] of $.iter($.items(node))) {
    if ($.startswith(k, "$") && k !== "$value") {
      continue;
    }
    if ($.isinstance(v, $.dict)) {
      if ($.in_("$value", v)) {
        yield $.tuple([$.join(".", $.plus(path, $.tuple([k]))), v]);
      } else {
        yield* flatten(v, $.plus(path, $.tuple([k])));
      }
    }
  }
}

export function resolve(v, toks, seen = $.tuple([])) {
  const m = $.match(ALIAS, $.strip($.str(v)));
  if ($.T(m) && $.in_(m.group(1), toks) && !$.in_(m.group(1), seen)) {
    return resolve($.at($.at(toks, m.group(1)), "$value"), toks, $.plus(seen, $.tuple([m.group(1)])));
  }
  return v;
}

export function norm_color(s) {
  const c = parse_color(s);
  return (c == null ? null : $.tuple($.arr($.slice(c, null, 3)).map((x) => $.round(x))));
}

export function parse_color(s) {
  let h;
  s = $.lower($.strip($.str(s)));
  let m = re.match("^#([0-9a-f]{3,8})$", s);
  if ($.T(m)) {
    h = m.group(1);
    if ($.in_($.len(h), $.tuple([3, 4]))) {
      h = $.join("", $.arr(h).map((c) => $.times(c, 2)));
    }
    if ($.in_($.len(h), $.tuple([6, 8]))) {
      return $.tuple([$.int($.slice(h, 0, 2), 16), $.int($.slice(h, 2, 4), 16), $.int($.slice(h, 4, 6), 16)]);
    }
  }
  m = re.match(String.raw`^rgba?\(\s*(\d+)[ ,]+(\d+)[ ,]+(\d+)`, s);
  if ($.T(m)) {
    return $.tuple($.arr(m.groups()).map((x) => $.int(x)));
  }
  return null;
}

export function lum(c) {
  function f(x) {
    x = $.over(x, 255);
    return ($.le(x, 0.03928) ? $.over(x, 12.92) : $.pow($.over($.plus(x, 0.055), 1.055), 2.4));
  }
  const [r, g, b] = $.unpack($.slice(c, null, 3), 3);
  return $.plus($.plus($.times(0.2126, f(r)), $.times(0.7152, f(g))), $.times(0.0722, f(b)));
}

export function contrast(a, b) {
  const [la, lb] = [lum(a), lum(b)];
  const [hi, lo] = [$.max(la, lb), $.min(la, lb)];
  return $.over($.plus(hi, 0.05), $.plus(lo, 0.05));
}

// ---------- css ----------
export function split_decls(body) {
  let k, v;
  let [out, cur, depth] = [[], "", 0];
  for (const ch of $.iter(body)) {
    if (ch === "(") {
      depth += 1;
    } else if (ch === ")") {
      depth -= 1;
    }
    if (ch === ";" && depth === 0) {
      $.append(out, cur);
      cur = "";
    } else {
      cur = $.iadd(cur, ch);
    }
  }
  if ($.strip(cur)) {
    $.append(out, cur);
  }
  const res = [];
  for (const d of $.iter(out)) {
    if ($.in_(":", d)) {
      [k, v] = $.unpack($.split(d, ":", 1), 2);
      $.append(res, $.tuple([$.lower($.strip(k)), $.strip(v)]));
    }
  }
  return res;
}

export class Page extends html.parser.HTMLParser {
  constructor() {
    super();
    const self = this;
    let $$1, $$2, $$3, $$4;
    [$$4, $$3, $$2, $$1] = [[], [], [], false];
    self.styles = $$4;
    self.inline = $$3;
    self.tags = $$2;
    self._in_style = $$1;
    self.text_stack = [];
  }

  handle_starttag(tag, attrs) {
    const self = this;
    const a = $.dict(attrs);
    const line = $.at(self.getpos(), 0);
    $.append(self.tags, $.tuple([tag, a, line, $.len(self.text_stack)]));
    if ($.in_("style", a) && tag !== "style") {
      $.append(self.inline, $.tuple([$.at(a, "style"), line, `<${$.str(tag)}>`]));
    }
    if (tag === "style") {
      self._in_style = true;
      self._style_line = line;
    }
    $.append(self.text_stack, tag);
  }

  handle_endtag(tag) {
    const self = this;
    if (tag === "style") {
      self._in_style = false;
    }
    if ($.T(self.text_stack)) {
      $.pop(self.text_stack);
    }
  }

  handle_data(data) {
    const self = this;
    if ($.T(self._in_style)) {
      $.append(self.styles, $.tuple([data, self._style_line]));
    }
  }

}

export function* css_blocks(css) {
  css = re.sub(String.raw`/\*.*?\*/`, "", css, { flags: re.S });
  for (const m of $.iter(re.finditer(String.raw`([^{}]+)\{([^{}]*)\}`, css))) {
    yield $.tuple([$.strip(m.group(1)), split_decls(m.group(2))]);
  }
}

export function main() {
  let p, t, v, n, m, k, is_def_block, fg, bg, key, px, r, size, d, fix, prop, val, h, l, at, _, sev, items, f;
  const ap = argparse.ArgumentParser();
  ap.add_argument("html");
  ap.add_argument("--tokens");
  ap.add_argument("--base", { type: $.float });
  ap.add_argument("--format", { default: "md", choices: ["md", "json"] });
  const a = ap.parse_args();
  const src = $.open(a.html, { encoding: "utf-8" }).read();
  const page = new Page();
  page.feed(src);
  let toks = $.dict();
  if ($.T(a.tokens)) {
    toks = $.dict(flatten(json.load($.open(a.tokens))));
  }
  const [color_to_token, scale_px] = [$.dict(), $.set()];
  let base = a.base;
  for ([p, t] of $.iter($.items(toks))) {
    v = resolve($.at(t, "$value"), toks);
    if ($.get(t, "$type") === "color") {
      n = norm_color(v);
      if ($.T(n) && (!$.in_(n, color_to_token) || ($.in_($.at($.split(p, "."), 0), $.tuple(["color"])) && $.in_(".", p) && $.arr($.tuple(["text", "surface", "action", "border", "bg"])).some((w) => $.in_(w, p))))) {
        $.put(color_to_token, n, p);
      }
    }
    if (p === "spacing.base" && base == null) {
      m = re.match(String.raw`([\d.]+)px`, $.str(v));
      base = ($.T(m) ? $.float(m.group(1)) : null);
    }
    if ($.get(t, "$type") === "dimension" && $.in_("font", p) && $.in_("size", p)) {
      m = re.match(String.raw`^([\d.]+)(px|rem)$`, $.strip($.str(v)));
      if ($.T(m)) {
        $.add(scale_px, $.times($.float(m.group(1)), (m.group(2) === "rem" ? 16 : 1)));
      }
    }
  }
  base = $.or(base, () => 4);
  // custom property defs (from :root-like blocks) for var resolution
  const defs = $.dict();
  const blocks = [];
  for (const [css, line] of $.iter(page.styles)) {
    for (const [sel, decls] of $.iter(css_blocks(css))) {
      $.append(blocks, $.tuple([sel, decls, line, false]));
      for ([k, v] of $.iter(decls)) {
        if ($.startswith(k, "--")) {
          $.setdefault(defs, k, v);
        }
      }
    }
  }
  for (const [st, line, el] of $.iter(page.inline)) {
    $.append(blocks, $.tuple([$.plus(el, " inline"), split_decls(st), line, true]));
  }
  function res_color(v, depth = 0) {
    v = $.strip(v);
    const m = re.match(String.raw`var\((--[\w-]+)(?:,\s*(.*))?\)$`, v);
    if ($.T(m) && $.lt(depth, 8)) {
      if ($.in_(m.group(1), defs)) {
        return res_color($.at(defs, m.group(1)), $.plus(depth, 1));
      }
      return ($.T(m.group(2)) ? res_color(m.group(2), $.plus(depth, 1)) : null);
    }
    return ($.T(parse_color(v)) ? parse_color(v) : null);
  }
  const findings = [];
  function add(sev, rule, where, msg, fix = "") {
    $.append(findings, $.dict({ severity: sev, rule: rule, where: where, message: msg, fix: fix }));
  }
  const [seen_hard, seen_space, seen_font] = [$.dict(), $.dict(), $.dict()];
  const spacing_props = re.compile("^(padding|margin)(-(top|right|bottom|left|inline|block)(-(start|end))?)?$|^(row-|column-)?gap$");
  for (const [sel, decls, line, inline] of $.iter(blocks)) {
    is_def_block = ($.T(decls) ? $.arr(decls).every(([k, _]) => $.startswith(k, "--")) : false);
    fg = bg = null;
    for ([k, v] of $.iter(decls)) {
      if ($.startswith(k, "--")) {
        continue;
      }
      if (!$.in_("var(", v) || $.T($.search(COLOR_RE, re.sub(String.raw`var\([^)]*\)`, "", v)))) {
        for (const cm of $.iter($.findall(COLOR_RE, re.sub(String.raw`var\([^)]*\)`, "", v)))) {
          key = $.lower(cm);
          n = norm_color(cm);
          $.setdefault(seen_hard, key, $.dict({ count: 0, tok: ($.T(n) ? $.get(color_to_token, n) : null), where: `${$.str(sel)} (line ${$.str(line)})` }));
          $.put($.at(seen_hard, key), "count", $.iadd($.at($.at(seen_hard, key), "count"), 1));
        }
      }
      if ($.T($.match(spacing_props, k)) && !$.in_("var(", v) && !$.in_("calc(", v)) {
        for (const num of $.iter(re.findall(String.raw`(-?[\d.]+)px`, v))) {
          n = $.abs($.float(num));
          if ($.T(n) && !$.eq($.mod(n, base), 0) && !$.eq(n, 1)) {
            key = `${$.str(k)}:${$.str(num)}px`;
            $.setdefault(seen_space, key, $.dict({ count: 0, where: `${$.str(sel)} (line ${$.str(line)})` }));
            $.put($.at(seen_space, key), "count", $.iadd($.at($.at(seen_space, key), "count"), 1));
          }
        }
      }
      if (k === "font-size" && !$.in_("var(", v)) {
        m = re.match(String.raw`^([\d.]+)(px|rem)$`, $.strip(v));
        if ($.T(m) && $.T(scale_px)) {
          px = $.times($.float(m.group(1)), (m.group(2) === "rem" ? 16 : 1));
          if (!$.in_(px, scale_px)) {
            key = $.strip(v);
            $.setdefault(seen_font, key, $.dict({ count: 0, where: `${$.str(sel)} (line ${$.str(line)})` }));
            $.put($.at(seen_font, key), "count", $.iadd($.at($.at(seen_font, key), "count"), 1));
          }
        }
      }
      if (k === "color") {
        fg = res_color(v);
      }
      if ($.in_(k, $.tuple(["background", "background-color"]))) {
        bg = $.or(res_color(($.in_(" ", v) && !$.in_("var(", v) ? $.at($.split(v), 0) : v)), () => bg);
      }
    }
    if ($.T(fg) && $.T(bg)) {
      r = contrast(fg, bg);
      size = $.first(decls, ([k, v]) => (k === "font-size"), ([k, v]) => v, "");
      if ($.lt(r, 4.5)) {
        add(($.lt(r, 3) ? "Blocker" : "Major"), "Contrast", `${$.str(sel)} (line ${$.str(line)})`, `Text/background contrast is ${$.fmt(r, ".2f")}:1 (needs 4.5:1, or 3:1 for large text).`, "Pick a text/surface token pair that meets AA.");
      }
    }
  }
  for ([k, d] of $.iter($.items(seen_hard))) {
    fix = ($.T($.at(d, "tok")) ? `Use var(--${$.replace($.at(d, "tok"), ".", "-")})` : "Not in the system: use the nearest semantic token or propose a new one");
    add("Major", "Hard-coded color", $.at(d, "where"), `${$.str(k)} used directly (${$.str($.at(d, "count"))}x).`, fix);
  }
  for ([k, d] of $.iter($.items(seen_space))) {
    [prop, val] = $.unpack($.split(k, ":"), 2);
    add("Major", "Off-grid spacing", $.at(d, "where"), `${$.str(prop)} ${$.str(val)} is not a multiple of ${$.fmt(base, "g")}px (${$.str($.at(d, "count"))}x).`, "Use a spacing token.");
  }
  for ([k, d] of $.iter($.items(seen_font))) {
    add("Major", "Off-scale type", $.at(d, "where"), `font-size ${$.str(k)} is not in the type scale (${$.str($.at(d, "count"))}x).`, "Use a font-size token.");
  }
  // structure / a11y
  const tags = page.tags;
  const html_attrs = $.first(tags, ([t, a, , _]) => (t === "html"), ([t, a, , _]) => a, null);
  if (html_attrs != null && !$.T($.get(html_attrs, "lang"))) {
    add("Major", "Accessibility", "<html>", "Missing lang attribute.", "Add lang=\"en\" (or the content language).");
  }
  if (!($.arr(tags).some(([t, a, , _]) => t === "meta" && $.get(a, "name") === "viewport"))) {
    add("Minor", "Responsive", "<head>", "Missing viewport meta tag.", "Add width=device-width, initial-scale=1.");
  }
  const hs = $.arr(tags).filter(([t, a, l, _]) => $.T(re.fullmatch("h[1-6]", t))).map(([t, a, l, _]) => $.tuple([$.int($.at(t, 1)), l]));
  if (!hs.some(([h, _]) => $.eq(h, 1))) {
    add("Major", "Accessibility", "document", "No h1 heading.", "Add one h1 describing the page.");
  }
  if ($.gt($.sum(hs.filter(([h, _]) => $.eq(h, 1)).map(([h, _]) => 1)), 1)) {
    add("Minor", "Accessibility", "document", "More than one h1.", "Use a single h1.");
  }
  let prev = 0;
  for ([h, l] of $.iter(hs)) {
    if ($.T(prev) && $.gt(h, $.plus(prev, 1))) {
      add("Minor", "Accessibility", `line ${$.str(l)}`, `Heading level jumps from h${$.str(prev)} to h${$.str(h)}.`, "Do not skip levels.");
    }
    prev = h;
  }
  for ([t, at, l, _] of $.iter(tags)) {
    if (t === "img" && !$.in_("alt", at)) {
      add("Major", "Accessibility", `<img> line ${$.str(l)}`, "Image without alt attribute.", "Add alt text (alt=\"\" if decorative).");
    }
  }
  const label_for = $.set($.arr(tags).filter(([t, at, , _]) => t === "label").map(([t, at, , _]) => $.get(at, "for")));
  for ([t, at, l, _] of $.iter(tags)) {
    if ($.in_(t, $.tuple(["input", "select", "textarea"])) && !$.in_($.get(at, "type"), $.tuple(["hidden", "submit", "button"]))) {
      if (!($.in_($.get(at, "id"), label_for) && $.T($.get(at, "id"))) && !$.T($.get(at, "aria-label")) && !$.T($.get(at, "aria-labelledby"))) {
        add("Major", "Accessibility", `<${$.str(t)}> line ${$.str(l)}`, "Form field has no associated label.", "Add <label for> or aria-label.");
      }
    }
  }
  if ($.in_("<style", src) && !$.T(re.search(String.raw`:focus-visible|:focus\b`, src))) {
    add("Major", "Accessibility", "CSS", "No :focus / :focus-visible styles found.", "Add a visible focus style from tokens.");
  }
  if (!$.in_("prefers-reduced-motion", src) && $.T(re.search(String.raw`animation\s*:|transition\s*:`, src))) {
    add("Minor", "Accessibility", "CSS", "Motion used without a prefers-reduced-motion rule.", "Add a reduced-motion override.");
  }
  // figma readiness
  const top = $.arr(tags).filter(([t, at, l, d]) => $.in_(t, $.tuple(["main", "section", "header", "footer", "nav"])) && $.le(d, 3)).map(([t, at, l, d]) => $.tuple([t, at, l]));
  const unnamed = top.filter(([t, at, l]) => !$.T($.get(at, "data-figma-name"))).map(([t, at, l]) => l);
  if (top.length > 0 && unnamed.length > 0) {
    add("Minor", "Figma readiness", `lines ${$.join(", ", $.map($.str, $.slice(unnamed, null, 6)))}`, `${$.str($.len(unnamed))} top-level section(s) lack data-figma-name.`, "Add data-figma-name=\"Page / Section\".");
  }
  for (const [sel, decls, line, inline] of $.iter(blocks)) {
    for ([k, v] of $.iter(decls)) {
      if ((k === "mix-blend-mode" && v !== "normal") || (k === "position" && $.in_(v, $.tuple(["fixed", "sticky"])))) {
        add("Minor", "Figma readiness", `${$.str(sel)} (line ${$.str(line)})`, `${$.str(k)}: ${$.str(v)} does not map cleanly to Figma.`, "Use flow layout / absolute inside a frame.");
      }
    }
  }
  const order = $.dict({ Blocker: 0, Major: 1, Minor: 2 });
  $.sort(findings, { key: (f) => $.at(order, $.at(f, "severity")) });
  const counts = $.dict($.arr(order).map((s) => [s, $.sum(findings.filter((f) => $.eq($.at(f, "severity"), s)).map((f) => 1))]));
  if ($.method(a, "format") === "json") {
    $.print(json.dumps($.dict({ counts: counts, findings: findings }), { indent: 2 }));
  } else {
    $.print(`# Audit: ${$.str(a.html)}\n`);
    $.print(`Blocker: ${$.str($.at(counts, "Blocker"))} | Major: ${$.str($.at(counts, "Major"))} | Minor: ${$.str($.at(counts, "Minor"))}\n`);
    for (sev of $.iter(order)) {
      items = findings.filter((f) => $.eq($.at(f, "severity"), sev));
      if (items.length > 0) {
        $.print(`## ${$.str(sev)}`);
        for (f of $.iter(items)) {
          $.print((`- **${$.str($.at(f, "rule"))}** at ${$.str($.at(f, "where"))}: ${$.str($.at(f, "message"))}` + ($.T($.at(f, "fix")) ? ` Fix: ${$.str($.at(f, "fix"))}` : "")));
        }
        $.print();
      }
    }
    if (!(findings.length > 0)) {
      $.print("No findings.");
    }
  }
  sys.exit(($.T($.at(counts, "Blocker")) ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
