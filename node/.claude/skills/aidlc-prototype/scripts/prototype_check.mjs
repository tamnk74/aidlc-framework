#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-prototype/scripts/prototype_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, glob, html, os, re, sys } = $.std;
const __doc__ = `Check a throwaway prototype: design tokens only, basic accessibility, no network, real alternatives.

Usage: prototype_check.mjs <design/prototypes/P-nn-slug> [--root aidlc/specs/NNN-slug] [--tokens path/to/tokens.css]

The folder is resolved inside the feature when --root is given. Every *.html in it is checked; the
variants are the variant-*.html files. A verbatim copy of the tokens file inlined in a page is ignored, so
inlining the design system is the expected way to use it.
FAIL: a raw colour (#hex, rgb(), hsl(), a named colour) outside :root; var(--x) not in the tokens file;
      no lang on <html>; <img> without alt; an input, select or textarea with no label; a button or link
      with no text and no aria-label; outline none/0 in a rule with no other focus style; a remote
      <script src>, <link href> or fetch(); fewer than two variants; a README with no Question line.
WARN: a <div>/<span> with onclick; tabindex above 0; a variant that never says empty or error;
      the keyboard and screen-reader pass not filled in.
The tokens file is --tokens, else \`[design] tokens\` in aidlc/config.toml, else the first tokens.css
found under design-hub/, design/ or src/ (exit 1 with a message when none exists).
Exit 1 on any FAIL. Automated checks cover only part of WCAG 2.2 AA: a person still tests by hand.
`;

// shared readers
export const NAMED = $.tuple([
  "red", "blue", "green", "black", "white", "gray", "grey", "orange", "yellow", "purple", "pink",
  "navy", "teal", "silver", "maroon", "olive", "lime", "aqua", "fuchsia", "brown", "gold", "crimson",
]);
export const COLOR_PROPS = "(?:color|background(?:-color)?|border(?:-[a-z]+)*-?color|border|fill|stroke|outline(?:-color)?|box-shadow|text-shadow)";
export const RAW = re.compile(String.raw`#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(`);
/** Collect what the accessibility checks need from one page. */
export class Page extends html.parser.HTMLParser {
  constructor() {
    super({ convert_charrefs: true });
    const self = this;
    let $$1, $$2, $$3, $$4, $$5, $$6, $$7;
    [$$4, $$3, $$2, $$1] = [false, $.set(), [], []];
    self.lang = $$4;
    self.ids_labelled = $$3;
    self.problems = $$2;
    self.warns = $$1;
    [$$7, $$6, $$5] = [[], [], $.dict()];
    self.inputs = $$7;
    self.stack = $$6;
    self.text = $$5;
  }

  handle_starttag(tag, attrs) {
    const self = this;
    let labelled;
    const a = $.dict(attrs);
    if (tag === "html" && $.T($.get(a, "lang"))) {
      self.lang = true;
    }
    if (tag === "img" && !$.in_("alt", a)) {
      $.append(self.problems, `<img src=${$.str($.get(a, "src", "?"))}> has no alt`);
    }
    if (tag === "label" && $.T($.get(a, "for"))) {
      $.add(self.ids_labelled, $.at(a, "for"));
    }
    if ($.in_(tag, $.tuple(["input", "select", "textarea"])) && !$.in_($.get(a, "type"), $.tuple(["hidden", "submit", "button"]))) {
      labelled = $.or($.get(a, "aria-label"), () => $.or($.get(a, "aria-labelledby"), () => $.arr(self.stack).some(([t, _]) => t === "label")));
      $.append(self.inputs, $.tuple([$.get(a, "id"), $.bool(labelled), $.or($.get(a, "name"), () => $.or($.get(a, "id"), () => tag))]));
    }
    if ($.in_(tag, $.tuple(["div", "span"])) && $.in_("onclick", a)) {
      $.append(self.warns, `<${$.str(tag)} onclick> is not reachable by keyboard: use <button>`);
    }
    if ($.T(re.fullmatch(String.raw`\d+`, $.or($.get(a, "tabindex", ""), () => ""))) && $.gt($.int($.at(a, "tabindex")), 0)) {
      $.append(self.warns, `tabindex=${$.str($.at(a, "tabindex"))} changes the tab order`);
    }
    if (tag === "script" && $.T(re.match("(?i)(https?:)?//", $.or($.get(a, "src", ""), () => "")))) {
      $.append(self.problems, `remote script ${$.str($.at(a, "src"))}: a prototype makes no network calls`);
    }
    if (tag === "link" && $.T(re.match("(?i)(https?:)?//", $.or($.get(a, "href", ""), () => "")))) {
      $.append(self.problems, `remote stylesheet ${$.str($.at(a, "href"))}: inline the design system instead`);
    }
    if ($.in_(tag, $.tuple(["button", "a"]))) {
      $.append(self.stack, $.tuple([tag, a]));
      $.put(self.text, $.len(self.stack), "");
    } else if (tag === "label") {
      $.append(self.stack, $.tuple([tag, a]));
    }
  }

  handle_data(data) {
    const self = this;
    for (const depth of $.iter(self.text)) {
      $.put(self.text, depth, $.iadd($.at(self.text, depth), data));
    }
  }

  handle_endtag(tag) {
    const self = this;
    let t, a, depth, words;
    if ($.T(self.stack) && $.eq($.at($.at(self.stack, -1), 0), tag)) {
      [t, a] = $.unpack($.pop(self.stack), 2);
      depth = ($.len(self.stack) + 1);
      words = ($.in_(t, $.tuple(["button", "a"])) ? $.pop(self.text, depth, "") : "");
      if ($.in_(t, $.tuple(["button", "a"])) && !$.strip(words) && !($.T($.get(a, "aria-label")) || $.T($.get(a, "aria-labelledby")) || $.T($.get(a, "title")))) {
        $.append(self.problems, `<${$.str(t)}> with no text and no aria-label`);
      }
    }
  }

  finish() {
    const self = this;
    for (const [iid, labelled, name] of $.iter(self.inputs)) {
      if (!$.T(labelled) && !$.in_(iid, self.ids_labelled)) {
        $.append(self.problems, `input '${$.str(name)}' has no label`);
      }
    }
  }

}

export function styles(text) {
  return (($.join("\n", re.findall("(?is)<style[^>]*>(.*?)</style>", text)) + "\n") + $.join("\n", re.findall("(?is)style=\"([^\"]*)\"", text)));
}

export function main() {
  let F, hits, p, name, text, css, css_no_root, page, low, x;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("folder");
  ap.add_argument("--root", { help: "feature folder, number (003) or name" });
  ap.add_argument("--tokens", { default: null, help: "design tokens CSS (default: [design] tokens, else the first tokens.css under design-hub/, design/ or src/)" });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = $.get(cfg, "_repo_root", ".");
  let folder = a.folder;
  if ($.T(a.root) && !os.path.isdir(folder)) {
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg));
    folder = ($.T(F) ? os.path.join(F, folder) : folder);
  }
  if (!os.path.isdir(folder)) {
    sys.exit(`${$.str(folder)} not found: build the prototype with the aidlc-prototype skill`);
  }
  let tokens_path = $.or(a.tokens, () => $.get($.or($.get(cfg, "design", $.dict()), () => $.dict()), "tokens", ""));
  if ($.T(tokens_path) && !$.T(os.path.isabs(tokens_path))) {
    tokens_path = os.path.join(repo, tokens_path);
  }
  if (!$.T(tokens_path)) {
    for (const top of $.iter($.tuple(["design-hub", "design", "src"]))) {
      hits = $.sorted(glob.glob(os.path.join(repo, top, "**", "tokens.css"), { recursive: true }));
      if (hits.length > 0) {
        tokens_path = $.at(hits, 0);
        break;
      }
    }
  }
  if (!$.T(tokens_path)) {
    sys.exit("no design tokens CSS found under design-hub/, design/ or src/: name it with --tokens or [design] tokens in aidlc/config.toml");
  }
  const tokens_css = S.read(tokens_path);
  if (!$.T(tokens_css)) {
    sys.exit(`${$.str(tokens_path)} not found or empty: name the design tokens with --tokens`);
  }
  const tokens = $.set(re.findall(String.raw`--([\w-]+)\s*:`, tokens_css));
  let [fails, warns] = [[], []];
  const pages = $.sorted(glob.glob(os.path.join(folder, "*.html")));
  const variants = pages.filter((p) => $.T(re.match(String.raw`variant-[a-z]\.html$`, os.path.basename(p))));
  if ($.len(variants) < 2) {
    $.append(fails, `${$.str($.len(variants))} variant(s): build two or three variant-<a|b|c>.html to compare`);
  }
  const readme = S.read(os.path.join(folder, "README.md"));
  if (!$.T(re.search(String.raw`(?m)^\**Question:?\**:?\s*[^\s<]`, readme))) {
    $.append(fails, "README.md has no `**Question:**` line: a prototype answers one named question");
  }
  const passes = S.table_rows(S.section(readme, "Keyboard and screen-reader"), "^[A-Z]$");
  if (!$.T(passes) || $.arr(passes).some((r) => !$.strip($.get(r, "by, date", "")))) {
    $.append(warns, "the keyboard and screen-reader pass is not filled in (a person does it, not the script)");
  }
  for (p of $.iter(pages)) {
    name = os.path.basename(p);
    text = $.replace(S.read(p), $.strip(tokens_css), "");
    css = styles(text);
    css_no_root = re.sub(String.raw`(?s):root\s*\{.*?\}`, "", re.sub(String.raw`(?s)@media[^{]*\{\s*:root\s*\{.*?\}\s*\}`, "", css));
    for (const m of $.iter($.finditer(RAW, css_no_root))) {
      $.append(fails, `${name}: raw colour '${$.strip($.slice(css_no_root, m.start(), $.plus(m.start(), 12)))}...': use a var(--token)`);
    }
    for (const m of $.iter(re.finditer(`(?i)\\b${COLOR_PROPS}\\s*:\\s*([^;}\\"]*)`, css_no_root))) {
      for (const word of $.iter(re.findall("[a-z]+", $.lower(m.group(1))))) {
        if ($.in_(word, NAMED)) {
          $.append(fails, `${name}: named colour '${$.str(word)}': use a var(--token)`);
        }
      }
    }
    for (const v of $.iter($.sorted($.set(re.findall(String.raw`var\(\s*--([\w-]+)`, text))))) {
      if (!$.in_(v, tokens)) {
        $.append(fails, `${name}: var(--${$.str(v)}) is not in ${os.path.relpath(tokens_path, repo)} (propose it in the README)`);
      }
    }
    for (const rule of $.iter(re.findall(String.raw`(?s)([^{}]*)\{([^{}]*)\}`, css))) {
      if ($.T(re.search(String.raw`outline\s*:\s*(none|0)\b`, $.at(rule, 1))) && !$.T(re.search("box-shadow|border|outline-color|text-decoration", $.at(rule, 1)))) {
        $.append(fails, `${name}: \`${$.str($.slice($.strip($.at(rule, 0)), null, 40))}\` removes the focus outline with no replacement`);
      }
    }
    if ($.T(re.search(String.raw`\bfetch\(|XMLHttpRequest|new WebSocket|EventSource\(`, text))) {
      $.append(fails, `${name}: network call; a prototype uses fake data inline`);
    }
    page = new Page();
    page.feed(text);
    page.finish();
    if (!$.T(page.lang)) {
      $.append(fails, `${name}: <html> has no lang`);
    }
    fails = $.iadd(fails, $.arr(page.problems).map((x) => `${name}: ${$.str(x)}`));
    warns = $.iadd(warns, $.arr(page.warns).map((x) => `${name}: ${$.str(x)}`));
    if ($.in_(p, variants)) {
      low = $.lower(re.sub("<[^>]+>", " ", text));
      for (const state of $.iter($.tuple(["empty", "error"]))) {
        if (!$.in_(state, low)) {
          $.append(warns, `${name}: never shows an ${$.str(state)} state`);
        }
      }
    }
  }
  $.print(`${$.str($.len(pages))} page(s), ${$.str($.len(variants))} variant(s) checked in ${$.str(folder)}`);
  for (x of $.iter(fails)) {
    $.print("FAIL:", x);
  }
  for (x of $.iter(warns)) {
    $.print("WARN:", x);
  }
  $.print("Result:", (fails.length > 0 ? "FAIL" : "PASS"));
  sys.exit((fails.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
