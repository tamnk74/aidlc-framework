#!/usr/bin/env node
// Made from framework/.claude/skills/design-hub-tokens/scripts/tokens_build.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
const { argparse, json, os, re, sys } = $.std;
/*Build tokens.css and figma-variables.json from a DTCG-style tokens.json.

Usage: tokens_build.mjs tokens.json [--out DIR] */

export const ALIAS = re.compile(String.raw`^\{([^{}]+)\}$`);
/** Yield (dotted_path, token_dict) for every token (a dict with $value). */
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

export function css_name(p) {
  return ("--" + $.lower($.strip(re.sub("[^a-zA-Z0-9]+", "-", p), "-")));
}

export function to_css_value(val, tokens, warnings, where) {
  let ref;
  if ($.isinstance(val, $.tuple([$.int, $.float]))) {
    return $.str(val);
  }
  const m = $.match(ALIAS, $.strip($.str(val)));
  if ($.T(m)) {
    ref = m.group(1);
    if (!$.in_(ref, tokens)) {
      $.append(warnings, `unresolved alias {${$.str(ref)}} in ${$.str(where)}`);
    }
    return `var(${$.str(css_name(ref))})`;
  }
  return $.str(val);
}

export function resolve(val, tokens, seen = $.tuple([])) {
  const m = $.match(ALIAS, $.strip($.str(val)));
  if (!$.T(m)) {
    return val;
  }
  const ref = m.group(1);
  if ($.in_(ref, seen) || !$.in_(ref, tokens)) {
    return val;
  }
  return resolve($.get($.at(tokens, ref), "$value"), tokens, $.plus(seen, $.tuple([ref])));
}

export function check(tok, path, warnings) {
  const [t, v] = [$.get(tok, "$type"), $.get(tok, "$value")];
  if ($.isinstance(v, $.str) && $.T($.match(ALIAS, $.strip(v)))) {
    return;
  }
  if (t === "color" && !$.T(re.match(String.raw`^(#([0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})|rgba?\(.*\)|hsla?\(.*\))$`, $.strip($.str(v))))) {
    $.append(warnings, `${$.str(path)}: '${$.str(v)}' is not a valid color`);
  }
  if (t === "dimension" && !$.T(re.match(String.raw`^-?\d*\.?\d+(px|rem|em|%)?$`, $.strip($.str(v))))) {
    $.append(warnings, `${$.str(path)}: '${$.str(v)}' is not a valid dimension`);
  }
  if (t == null) {
    $.append(warnings, `${$.str(path)}: missing $type`);
  }
}

export function hex_to_rgba(h) {
  h = $.lstrip($.strip(h), "#");
  if ($.in_($.len(h), $.tuple([3, 4]))) {
    h = $.join("", $.arr(h).map((c) => $.times(c, 2)));
  }
  const [r, g, b] = $.unpack($.arr($.tuple([0, 2, 4])).map((i) => $.over($.int($.slice(h, i, $.plus(i, 2)), 16), 255)), 3);
  const a = ($.len(h) === 8 ? $.over($.int($.slice(h, 6, 8), 16), 255) : 1);
  return $.dict({ r: $.round(r, 4), g: $.round(g, 4), b: $.round(b, 4), a: $.round(a, 4) });
}

export function figma_value(tok, tokens) {
  let s, num, n;
  const t = $.get(tok, "$type");
  const v = $.get(tok, "$value");
  const m = $.match(ALIAS, $.strip($.str(v)));
  if ($.T(m)) {
    return $.dict({ alias: $.replace(m.group(1), ".", "/") });
  }
  if (t === "color") {
    s = $.strip($.str(v));
    return ($.startswith(s, "#") ? hex_to_rgba(s) : s);
  }
  if ($.in_(t, $.tuple(["dimension", "number", "duration", "fontWeight"]))) {
    num = re.match(String.raw`^-?\d*\.?\d+`, $.strip($.str(v)));
    if ($.T(num)) {
      n = $.float(num.group(0));
      if ($.endswith($.strip($.str(v)), "rem")) {
        n = $.times(n, 16);
      }
      return ($.eq(n, $.int(n)) ? $.int(n) : n);
    }
  }
  return $.str(v);
}

export function figma_type(tok) {
  return $.get($.dict({
    color: "COLOR", dimension: "FLOAT", number: "FLOAT", duration: "FLOAT",
    fontWeight: "FLOAT",
  }), $.get(tok, "$type"), "STRING");
}

export function main() {
  let body, group, entry, values;
  const ap = argparse.ArgumentParser();
  ap.add_argument("tokens");
  ap.add_argument("--out", { default: "." });
  const a = ap.parse_args();
  const data = json.load($.open(a.tokens));
  const tokens = $.dict(flatten(data));
  const warnings = [];
  os.makedirs(a.out, { exist_ok: true });
  const lines = ["/* Generated from tokens.json. Do not edit by hand. */", ":root {"];
  for (const [p, tok] of $.iter($.items(tokens))) {
    check(tok, p, warnings);
    $.append(lines, `  ${$.str(css_name(p))}: ${$.str(to_css_value($.at(tok, "$value"), tokens, warnings, p))};`);
  }
  $.append(lines, "}");
  for (const [theme, overrides] of $.iter($.items($.get(data, "$themes", $.dict())))) {
    body = [];
    for (const [p, v] of $.iter($.items(overrides))) {
      if (!$.in_(p, tokens)) {
        $.append(warnings, `theme ${$.str(theme)}: unknown token ${$.str(p)}`);
      }
      $.append(body, `  ${$.str(css_name(p))}: ${$.str(to_css_value(v, tokens, warnings, `theme ${$.str(theme)}/${$.str(p)}`))};`);
    }
    $.append(lines, ((`\n[data-theme="${$.str(theme)}"] {\n` + $.join("\n", body)) + "\n}"));
    if (theme === "dark") {
      $.append(lines, (("@media (prefers-color-scheme: dark) {\n  :root:not([data-theme=\"light\"]) {\n" + $.join("\n", body.map((b) => $.plus("  ", b)))) + "\n  }\n}"));
    }
  }
  $.open(os.path.join(a.out, "tokens.css"), "w").write(($.join("\n", lines) + "\n"));
  const modes = $.plus(["default"], $.list($.keys($.get(data, "$themes", $.dict()))));
  const colls = $.dict();
  for (const [p, tok] of $.iter($.items(tokens))) {
    group = $.at($.split(p, "."), 0);
    entry = $.setdefault(colls, group, $.dict({ name: group, modes: modes, variables: [] }));
    values = $.dict({ default: figma_value(tok, tokens) });
    for (const [th, ov] of $.iter($.items($.get(data, "$themes", $.dict())))) {
      if ($.in_(p, ov)) {
        $.put(values, th, figma_value($.dict({ "$type": $.get(tok, "$type"), "$value": $.at(ov, p) }), tokens));
      }
    }
    $.append($.at(entry, "variables"), $.dict({
      name: $.replace(p, ".", "/"), type: figma_type(tok),
      description: $.get(tok, "$description", ""), values: values,
    }));
  }
  json.dump($.dict({ collections: $.list($.values(colls)) }), $.open(os.path.join(a.out, "figma-variables.json"), "w"), { indent: 2 });
  $.print(`${$.str($.len(tokens))} tokens -> ${$.str(a.out)}/tokens.css, ${$.str(a.out)}/figma-variables.json`);
  for (const w of $.iter(warnings)) {
    $.print("WARNING:", w);
  }
  sys.exit(0);
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
