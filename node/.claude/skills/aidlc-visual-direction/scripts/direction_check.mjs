#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-visual-direction/scripts/direction_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, colorsys, glob, json, os, re, sys } = $.std;
const __doc__ = `Check the visual directions of a feature, or the colours of one token file.

Usage: direction_check.mjs --root aidlc/specs/NNN-slug
       direction_check.mjs --tokens design-hub/tokens.json

--root reads design/visual-direction.md and design/directions/<a|b|c>.tokens.json.
FAIL: an unfilled <placeholder>; no Subject, Audience or Job line; not two or three directions; a direction with no
      Comes from, Memorable or Given up, or without its token file or specimen; a decided status or a choice with no
      \`Chosen by: <name> on <date>. VD-X\`; and, per token file, a missing colour role, no $pairs, a pair under its
      contrast in any theme (text 4.5, large 3, ui 3), a pair or alias that names no token.
WARN: a common default font; body text under 16px, any size under 12px; two directions that nearly match; no choice yet.
--tokens runs the token part alone; there a missing role or $pairs is a WARN, since an existing system has its own names.
Contrast is WCAG 2 relative luminance. Colours must be #hex or rgb(); a transparent one cannot be judged and fails.
Exit 1 on any FAIL. It measures contrast, not whether a direction is any good: a person looks at the specimens.
`;

// shared readers
export const ROLES = $.tuple([
  "color.surface.default", "color.text.default", "color.text.muted", "color.text.on-action", "color.action.primary",
  "color.border.control", "color.focus", "color.status.error",
]);
export const MINIMUM = $.dict({ text: 4.5, large: $.float(3.0), ui: $.float(3.0) });
export const DEFAULT_FONTS = $.tuple(["inter", "roboto", "arial", "helvetica", "system-ui", "-apple-system", "sans-serif", "open sans"]);
export const ALIAS = re.compile(String.raw`^\{([^{}]+)\}$`);
export function* flatten(node, path = $.tuple([])) {
  for (const [k, v] of $.iter($.items(node))) {
    if ($.isinstance(v, $.dict) && !$.startswith(k, "$")) {
      if ($.in_("$value", v)) {
        yield $.tuple([$.join(".", $.plus(path, $.tuple([k]))), v]);
      } else {
        yield* flatten(v, $.plus(path, $.tuple([k])));
      }
    }
  }
}

/** The literal behind an alias chain, or None when it ends nowhere. */
export function resolve(value, values, seen = $.tuple([])) {
  const m = $.match(ALIAS, $.strip($.str(value)));
  if (!$.T(m)) {
    return value;
  }
  const name = m.group(1);
  return ($.in_(name, seen) || !$.in_(name, values) ? null : resolve($.at(values, name), values, $.plus(seen, $.tuple([name]))));
}

export function rgb(value) {
  let h;
  const s = $.lower($.strip($.str(value)));
  let m = re.fullmatch("#([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})", s);
  if ($.T(m)) {
    h = ($.len(m.group(1)) > 4 ? m.group(1) : $.join("", $.arr(m.group(1)).map((c) => $.times(c, 2))));
    return ($.len(h) === 8 && $.slice(h, 6) !== "ff" ? null : $.tuple($.arr($.tuple([0, 2, 4])).map((i) => $.int($.slice(h, i, $.plus(i, 2)), 16))));
  }
  m = re.fullmatch(String.raw`rgba?\(\s*(\d+)[\s,]+(\d+)[\s,]+(\d+)(?:\s*[,/]\s*([\d.]+)(%?))?\s*\)`, s);
  if ($.T(m) && (m.group(4) == null || $.eq($.float(m.group(4)), ($.T(m.group(5)) ? 100 : 1)))) {
    return $.tuple($.arr($.slice(m.groups(), null, 3)).map((x) => $.int(x)));
  }
  return null;
}

export function contrast(a, b) {
  function lum(c) {
    const [r, g, b] = $.unpack($.arr(c).map((x) => ($.le($.over(x, 255), 0.04045) ? $.over($.over(x, 255), 12.92) : $.pow($.over($.plus($.over(x, 255), 0.055), 1.055), 2.4))), 3);
    return $.plus($.plus($.times(0.2126, r), $.times(0.7152, g)), $.times(0.0722, b));
  }
  const [hi, lo] = $.unpack($.sorted($.tuple([lum(a), lum(b)]), { reverse: true }), 2);
  return $.over($.plus(hi, 0.05), $.plus(lo, 0.05));
}

export function px(value) {
  const m = re.fullmatch(String.raw`([\d.]+)(px|rem)`, $.strip($.str(value)));
  return ($.T(m) ? $.times($.float(m.group(1)), (m.group(2) === "rem" ? 16 : 1)) : null);
}

/** (fails, warns, looks): looks is (first font, hue of the action colour), to compare directions. */
export function check_tokens(path, strict) {
  let v, f, data, tokens, e, p, fg, bg, kind, missing, a, b, bad, ratio, t, size;
  const [name, fails, warns] = [os.path.basename(path), [], []];
  try {
    const $$1 = $.open(path, { encoding: "utf-8" });
    f = $.enter($$1);
    try {
      data = json.load(f);
    } finally {
      $.exit($$1);
    }
    tokens = $.dict(flatten(data));
    $.assert_($.T(tokens));
  } catch ($$e) {
    if ($.is_error($$e, $.OSError, $.ValueError, $.AttributeError, $.AssertionError)) {
      e = $$e;
      return $.tuple([[`${name}: not a readable token file (${$.str($.or(e, () => "no tokens in it"))})`], [], null]);
    } else {
      throw $$e;
    }
  }
  const values = $.dict($.arr($.items(tokens)).map(([p, t]) => [p, $.at(t, "$value")]));
  const themes = $.dict({ default: values });
  for (const [theme, over] of $.iter($.items($.or($.get(data, "$themes"), () => $.dict())))) {
    for (p of $.iter(over)) {
      if (!$.in_(p, values)) {
        $.append(fails, `${name}: theme ${$.str(theme)} overrides ${$.str(p)}, which is no token`);
      }
    }
    $.put(themes, theme, $.dict([...$.items(values), ...$.items(over)]));
  }
  for (const [theme, vals] of $.iter($.items(themes))) {
    for ([p, v] of $.iter($.items(vals))) {
      if (resolve(v, vals) == null) {
        $.append(fails, `${name}: ${$.str(p)} is ${$.str(v)} in theme ${$.str(theme)}, an alias to no token`);
      }
    }
  }
  const soft = ($.T(strict) ? fails : warns);
  for (const r of $.iter(ROLES)) {
    if (!$.in_(r, values)) {
      $.append(soft, `${name}: no ${$.str(r)}`);
    }
  }
  const pairs = $.or($.get(data, "$pairs"), () => []);
  if (!$.T(pairs)) {
    $.append(soft, `${name}: no $pairs, so no contrast was checked`);
  }
  let [used, done] = [$.set(), 0];
  for (const pair of $.iter(pairs)) {
    if (!($.isinstance(pair, $.list) && $.len(pair) === 3 && $.in_($.at(pair, 2), MINIMUM))) {
      $.append(fails, `${name}: $pairs entry ${json.dumps(pair)} is not [foreground, background, text|large|ui]`);
      continue;
    }
    [fg, bg, kind] = $.unpack(pair, 3);
    used = $.ior(used, $.set([fg, bg]));
    missing = $.arr($.tuple([fg, bg])).filter((p) => !$.in_(p, values));
    if (missing.length > 0) {
      $.append(fails, `${name}: $pairs names ${$.join(", ", missing)}, which is no token`);
      continue;
    }
    for (const [theme, vals] of $.iter($.items(themes))) {
      [a, b] = $.unpack($.arr($.tuple([fg, bg])).map((p) => rgb(resolve($.at(vals, p), vals))), 2);
      if (a == null || b == null) {
        bad = (a == null ? fg : bg);
        $.append(fails, `${name}: ${$.str(bad)} (${$.str(resolve($.at(vals, bad), vals))}) in theme ${$.str(theme)} is not a solid #hex or rgb() colour, so its contrast is not known`);
        continue;
      }
      done += 1;
      ratio = contrast(a, b);
      if ($.lt(ratio, $.at(MINIMUM, kind))) {
        $.append(fails, `${name}: ${$.str(fg)} on ${$.str(bg)} is ${$.fmt($.over($.int($.times(ratio, 100)), 100), ".2f")}:1 in theme ${$.str(theme)}, needs ${$.fmt($.at(MINIMUM, kind), "g")}:1 (${$.str(kind)})`);
      }
    }
  }
  if ($.T(pairs)) {
    for (const r of $.iter(ROLES)) {
      if ($.in_(r, values) && !$.in_(r, used)) {
        $.append(soft, `${name}: ${$.str(r)} is in no $pairs entry, so its contrast is not checked`);
      }
    }
  }
  const fonts = $.arr($.values(tokens)).filter((t) => $.get(t, "$type") === "fontFamily").map((t) => $.str(resolve($.at(t, "$value"), values)));
  const first = (fonts.length > 0 ? $.lower($.strip($.at($.split($.at(fonts, 0), ","), 0), " '\"")) : "");
  if (!first) {
    $.append(soft, `${name}: no fontFamily token`);
  } else if ($.in_(first, DEFAULT_FONTS)) {
    $.append(warns, `${name}: ${first} is a common default; say in the direction why this product needs it`);
  }
  for ([p, t] of $.iter($.items(tokens))) {
    size = ($.T(re.search("font.*size", p)) ? px(resolve($.at(t, "$value"), values)) : null);
    if ($.T(size) && ($.lt(size, 12) || ($.lt(size, 16) && $.endswith(p, "body")))) {
      $.append(warns, `${name}: ${$.str(p)} is ${$.fmt(size, "g")}px`);
    }
  }
  const action = rgb(resolve($.get(values, "color.action.primary"), values));
  $.print(`${name}: ${$.str($.len(tokens))} tokens, ${$.str(done)} contrast checks over ${$.str($.len(themes))} theme(s)`);
  return $.tuple([fails, warns, $.tuple([first, ($.T(action) ? $.times($.at(colorsys.rgb_to_hls(...$.arr($.arr(action).map((x) => $.over(x, 255)))), 0), 360) : null)])]);
}

export function field(text, name) {
  const m = re.search(`(?mi)^\\**${$.str(name)}\\b[^:\\n]*:\\**[ \\t]*(\\S.*)$`, text);
  return ($.T(m) ? $.strip(m.group(1)) : "");
}

export function check_feature(F) {
  let tokens, f, w, $$2, $$3;
  const doc = os.path.join(F, "design", "visual-direction.md");
  const text = re.sub("(?s)<!--.*?-->", "", S.read(doc));
  if (!text) {
    sys.exit(`${doc} not found: write it with the aidlc-visual-direction skill`);
  }
  let [fails, warns] = [[], []];
  for (const ln of $.iter(re.findall(String.raw`(?m)^.*<[a-zA-Z][^<>\n]* [^<>\n]*>.*$`, text))) {
    $.append(fails, `unfilled placeholder: ${$.str($.slice($.strip(ln), null, 80))}`);
  }
  for (const name of $.iter($.tuple(["Subject", "Audience", "Job"]))) {
    if (!$.T(field($.at($.split(text, "\n## "), 0), name))) {
      $.append(fails, `no **${$.str(name)}** line at the top: a direction with no subject is a default`);
    }
  }
  const parts = $.dict($.arr(re.finditer(String.raw`(?ms)^## VD-([A-Z])\b(.*?)(?=^## |\Z)`, text)).map((m) => [m.group(1), m.group(2)]));
  if (!((2 <= ($$2 = $.len(parts)) && $$2 <= 3))) {
    $.append(fails, `${$.str($.len(parts))} direction(s): write two or three, \`## VD-A: <name>\``);
  }
  const looks = $.dict();
  const folder = os.path.join(F, "design", "directions");
  for (const [letter, body] of $.iter($.sorted($.items(parts)))) {
    for (const name of $.iter($.tuple(["Comes from", "Memorable", "Given up"]))) {
      if (!$.T(field(body, name))) {
        $.append(fails, `VD-${$.str(letter)} has no **${$.str(name)}** line`);
      }
    }
    if (!os.path.isfile(os.path.join(folder, `${$.lower(letter)}.html`))) {
      $.append(fails, `VD-${$.str(letter)} has no specimen design/directions/${$.lower(letter)}.html`);
    }
    tokens = os.path.join(folder, `${$.lower(letter)}.tokens.json`);
    if (!os.path.isfile(tokens)) {
      $.append(fails, `VD-${$.str(letter)} has no design/directions/${$.lower(letter)}.tokens.json`);
      continue;
    }
    [f, w, $$3] = $.unpack(check_tokens(tokens, true), 3);
    $.put(looks, letter, $$3);
    fails = $.iadd(fails, f);
    warns = $.iadd(warns, w);
  }
  const known = $.arr($.items(looks)).filter(([k, v]) => $.T(v) && $.at(v, 1) != null).map(([k, v]) => $.tuple([k, v]));
  for (const [i, [a, [font, hue]]] of $.iter($.enumerate(known))) {
    for (const [b, [font2, hue2]] of $.iter($.slice(known, $.plus(i, 1)))) {
      if ($.eq(font, font2) && $.lt($.min($.abs($.minus(hue, hue2)), $.minus(360, $.abs($.minus(hue, hue2)))), 20)) {
        $.append(warns, `VD-${$.str(a)} and VD-${$.str(b)} share a font and nearly the same action hue: are they two directions?`);
      }
    }
  }
  const chosen = re.search(String.raw`(?m)^\**Chosen by:\**[ \t]*([^\s<].*?) on (\d{4}-\d\d-\d\d)\b.*?\bVD-([A-Z])\b`, text);
  const decided = re.search(String.raw`(?mi)^Status:\s*(decided|validated)`, text);
  if ($.T(chosen) && !$.in_(chosen.group(3), parts)) {
    $.append(fails, `the choice names VD-${$.str(chosen.group(3))}, which is not in the document`);
  }
  if (!$.T(chosen) && ($.T(decided) || $.T(re.search(String.raw`(?m)^\**Chosen by:`, text)))) {
    $.append(fails, "no `Chosen by: <name> on <YYYY-MM-DD>. VD-X`: a person chooses the direction (R4)");
  } else if (!$.T(chosen)) {
    $.append(warns, "no direction chosen yet: show the specimens and ask");
  } else if (!$.T(glob.glob(os.path.join($.get(aidlc_config.load(), "_repo_root", "."), "design-hub", "tokens.json")))) {
    $.append(warns, "chosen, but design-hub/tokens.json does not exist yet (step 6)");
  }
  return $.tuple([fails, warns]);
}

export function main() {
  let fails, warns, _, F;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  const what = ap.add_mutually_exclusive_group({ required: true });
  what.add_argument("--root", { help: "feature folder, number (003) or name" });
  what.add_argument("--tokens", { help: "check the colours of one token file" });
  const a = ap.parse_args();
  if ($.T(a.tokens)) {
    [fails, warns, _] = $.unpack(check_tokens(a.tokens, false), 3);
  } else {
    F = S.resolve_feature(a.root, aidlc_config.specs_root(aidlc_config.load()));
    if (!$.T(F)) {
      sys.exit(`no feature ${$.str(a.root)}`);
    }
    [fails, warns] = $.unpack(check_feature(F), 2);
  }
  for (const x of $.iter(fails)) {
    $.print("FAIL:", x);
  }
  for (const x of $.iter(warns)) {
    $.print("WARN:", x);
  }
  $.print("Result:", ($.T(fails) ? "FAIL" : "PASS"));
  sys.exit(($.T(fails) ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
