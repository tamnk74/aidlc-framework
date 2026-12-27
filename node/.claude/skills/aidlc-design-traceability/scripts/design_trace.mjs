#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-design-traceability/scripts/design_trace.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
const { argparse, datetime, glob, os, re, sys } = $.std;
/*Check that every acceptance criterion lands on a screen spec and on an element of the HTML design.

Usage:
  design_trace.mjs --root NNN [--unit UOW-1] [--out ...]
  design_trace.mjs --stories aidlc/specs/NNN-slug/inception/user-stories.md --design aidlc/specs/NNN-slug/design       [--units aidlc/specs/NNN-slug/inception/units-of-work.md --unit UOW-1 ...] [--all-priorities]       [--out aidlc/specs/NNN-slug/design/traceability.md]

Reads: screen specs (design/screens/** /SCR-*.md), HTML (design/html/SCR-*.html, data-screen / data-ac
attributes), and "no screen" / "no UI" story notes in design/flows.md and design/design-brief.md.
A project that goes from the screen specs straight to code says so in one of those two files, with the reason:
`No HTML designs: <why>`. Then a criterion on a screen spec is enough, and the design lead accepts that at G2.
Scope: Must stories by default (--all-priorities for all), limited to --unit units if given.
Writes a matrix ending with "Result: PASS" or "Result: FAIL". Exit 1 on FAIL. */

// shared readers
export function unit_stories(path, units) {
  let uid, m;
  let keep = $.set();
  for (const block of $.iter($.slice(re.split(String.raw`(?m)^##\s+(?=UOW-\d+)`, $.open(path, { encoding: "utf-8" }).read()), 1))) {
    uid = re.match(String.raw`UOW-\d+`, block).group(0);
    if ($.in_(uid, units)) {
      m = re.search(String.raw`\*\*Stories:\*\*([^\n]+)`, block);
      keep = $.ior(keep, $.set(re.findall(String.raw`US-\d+`, ($.T(m) ? m.group(1) : ""))));
    }
  }
  return keep;
}

export function main() {
  let f, p, said, sid, scr, ac, t, m, scrs, built, res, missing_html;
  const ap = argparse.ArgumentParser();
  ap.add_argument("--root", { help: "feature folder, number (003) or name; fills in the paths below" });
  ap.add_argument("--stories");
  ap.add_argument("--design");
  ap.add_argument("--units");
  ap.add_argument("--unit", { action: "append", default: [] });
  ap.add_argument("--all-priorities", { action: "store_true" });
  ap.add_argument("--out");
  const a = ap.parse_args();
  S.root_defaults(ap, a, $.dict({
    stories: $.tuple(["inception/user-stories.md", true]), design: $.tuple(["design", true]),
    units: $.tuple(["inception/units-of-work.md", false]),
  }));
  const stories = S.stories_in(a.stories);
  const known_acs = $.set($.arr($.values(stories)).flatMap((s) => $.list($.at(s, "acs"))));
  let scope = $.set($.arr($.items(stories)).filter(([sid, s]) => $.T(a.all_priorities) || $.T(S.is_must(s))).map(([sid, s]) => sid));
  if ($.T(a.unit)) {
    if (!$.T(a.units)) {
      sys.exit("--unit needs --units <units-of-work.md>");
    }
    scope = $.iand(scope, unit_stories(a.units, $.set(a.unit)));
  }
  let [no_ui, specs_only] = [$.dict(), ""];
  for (const f of $.iter($.tuple(["flows.md", "design-brief.md"]))) {
    p = os.path.join(a.design, f);
    if (os.path.exists(p)) {
      for (const ln of $.iter($.open(p, { encoding: "utf-8" }))) {
        said = re.match(String.raw`(?i)[\s>*_-]*no html designs?[\s*_]*[:,][\s*_]*(\S.+)`, ln);
        specs_only = $.or(specs_only, () => ($.T(said) ? $.strip(said.group(1)) : ""));
        if ($.T(re.search(String.raw`no (screen|ui)\b`, ln, re.I))) {
          for (sid of $.iter(re.findall(String.raw`US-\d+`, ln))) {
            $.put(no_ui, sid, $.slice($.strip(ln), null, 80));
          }
        }
      }
    }
  }
  const [spec_acs, spec_files] = [$.dict(), $.dict()];  // ac -> set(SCR); SCR -> path
  for (const f of $.iter(glob.glob(os.path.join(a.design, "screens", "**", "SCR-*.md"), { recursive: true }))) {
    scr = re.match(String.raw`SCR-\d+`, os.path.basename(f)).group(0);
    $.put(spec_files, scr, f);
    for (ac of $.iter($.set(re.findall(String.raw`US-\d+\.\d+`, $.open(f, { encoding: "utf-8" }).read())))) {
      $.add($.setdefault(spec_acs, ac, $.set()), scr);
    }
  }
  const [html_acs, html_files, warns] = [$.dict(), $.dict(), []];  // ac -> set(SCR)
  for (const f of $.iter(glob.glob(os.path.join(a.design, "html", "*.html")))) {
    if ($.endswith(f, "index.html")) {
      continue;
    }
    t = $.open(f, { encoding: "utf-8" }).read();
    m = re.search(String.raw`data-screen="(SCR-\d+)"`, t);
    if (!$.T(m)) {
      $.append(warns, `${os.path.basename(f)}: no data-screen attribute`);
      continue;
    }
    scr = m.group(1);
    $.put(html_files, scr, f);
    for (const attr of $.iter(re.findall("data-ac=\"([^\"]*)\"", t))) {
      for (ac of $.iter($.split(attr))) {
        $.add($.setdefault(html_acs, ac, $.set()), scr);
      }
    }
  }
  const [rows, fails] = [[], []];
  for (sid of $.iter($.sorted(scope, { key: (x) => $.int($.slice(x, 3)) }))) {
    for (ac of $.iter($.at($.at(stories, sid), "acs"))) {
      if ($.in_(sid, no_ui)) {
        $.append(rows, $.tuple([ac, $.at($.at(stories, sid), "priority"), "no UI", "-", "N/A"]));
        continue;
      }
      scrs = $.sorted($.get(spec_acs, ac, []));
      built = $.sorted($.get(html_acs, ac, []));
      if (!(scrs.length > 0)) {
        res = "FAIL: no screen spec";
      } else if (!(built.length > 0) && $.T(specs_only)) {
        res = "PASS";
      } else if (!(built.length > 0)) {
        missing_html = scrs.filter((s) => !$.in_(s, html_files));
        res = (missing_html.length > 0 ? "FAIL: screen not built" : "FAIL: no data-ac element");
      } else {
        res = "PASS";
      }
      if (res !== "PASS") {
        $.append(fails, `${$.str(ac)} ${$.str($.slice(res, 6))}`);
      }
      $.append(rows, $.tuple([ac, $.at($.at(stories, sid), "priority"), ($.join(", ", scrs) || "-"), ($.join(", ", built) || "-"), res]));
    }
  }
  const unknown = $.sorted($.minus($.bitor($.set(spec_acs), $.set(html_acs)), known_acs));
  for (ac of $.iter(unknown)) {
    $.append(fails, `${$.str(ac)} is referenced by the design but is not a known acceptance criterion`);
  }
  for ([scr, f] of $.iter($.sorted($.items(spec_files)))) {
    if (!($.arr($.values(spec_acs)).some((v) => $.in_(scr, v)))) {
      $.append(warns, `${$.str(scr)}: screen spec serves no acceptance criterion`);
    }
  }
  if ($.T(specs_only)) {
    $.append(warns, `no HTML designs (${$.str($.slice(specs_only, null, 120))}): nobody has seen these screens before they are built, so the design lead accepts that by name`);
  } else if (!$.T(html_files) && $.T(spec_files)) {
    $.append(warns, "no HTML design exists for any screen. Build them (aidlc-html-design), or write `No HTML designs: <why>` in design/design-brief.md");
  }
  const result = (fails.length > 0 ? "FAIL" : "PASS");
  let out = [
    `# Design traceability`, `Generated: ${$.str(datetime.date.today())} by design_trace.mjs`,
    (`Scope: ${($.T(a.all_priorities) ? "all priorities" : "Must stories")}` + ($.T(a.unit) ? `, units ${$.join(", ", a.unit)}` : "")),
    "", "| AC | Priority | Screen spec | HTML | Result |", "|---|---|---|---|---|",
  ];
  out = $.iadd(out, rows.map((r) => `| ${$.join(" | ", r)} |`));
  if (fails.length > 0) {
    out = $.iadd(out, $.plus(["", "## Failures"], fails.map((x) => `- ${$.str(x)}`)));
  }
  if (warns.length > 0) {
    out = $.iadd(out, $.plus(["", "## Warnings"], warns.map((x) => `- ${$.str(x)}`)));
  }
  const total = $.len(rows.filter((r) => $.at(r, 4) !== "N/A"));
  const ok = $.len(rows.filter((r) => $.at(r, 4) === "PASS"));
  out = $.iadd(out, ["", `Coverage: ${$.str(ok)}/${$.str(total)} criteria traced to a ${($.T(specs_only) ? "screen spec" : "designed element")}`, `Result: ${result}`]);
  const text = ($.join("\n", out) + "\n");
  if ($.T(a.out)) {
    $.open(a.out, "w", { encoding: "utf-8" }).write(text);
  }
  $.print(text);
  sys.exit((fails.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
