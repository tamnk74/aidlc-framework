#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-html-design/scripts/build_index.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
const { html, os, re, sys } = $.std;
const __doc__ = `Build index.html for a folder of AI-DLC HTML screen designs.

Usage: build_index.mjs aidlc/specs/NNN-slug/design/html
Lists each SCR-*.html with its title, the stories (data-story) and states (data-state) it shows.
`;

export function main() {
  let f, t, scr, title, stories, states;
  if ($.len(sys.argv) !== 2) {
    sys.exit(__doc__);
  }
  const d = $.at(sys.argv, 1);
  const items = [];
  for (f of $.iter($.sorted(os.listdir(d)))) {
    if (!$.endswith(f, ".html") || f === "index.html") {
      continue;
    }
    t = $.open(os.path.join(d, f), { encoding: "utf-8" }).read();
    scr = re.search(String.raw`data-screen="(SCR-\d+)"`, t);
    title = $.or(re.search("<h1[^>]*>(.*?)</h1>", t, re.S), () => re.search("<title>(.*?)</title>", t, re.S));
    stories = $.sorted($.set(re.findall("data-story=\"([^\"]*)\"", t).flatMap((attr) => $.list($.split(attr)))));
    states = $.sorted($.set(re.findall("data-state=\"([^\"]*)\"", t)));
    $.append(items, $.tuple([
      ($.T(scr) ? scr.group(1) : "?"), ($.T(title) ? $.strip(re.sub("<[^>]+>", "", title.group(1))) : f),
      f, stories, states,
    ]));
  }
  const rows = $.join("\n", items.map(([s, t, f, st, sa]) => `<tr><td>${$.str(html.escape(s))}</td><td><a href="${$.str(html.escape(f))}">${$.str(html.escape(t))}</a></td><td>${$.str($.or(html.escape($.join(", ", st)), () => "-"))}</td><td>${$.str($.or(html.escape($.join(", ", sa)), () => "-"))}</td></tr>`));
  const page = `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Screen designs</title>
<style>body{font:16px/1.5 system-ui,sans-serif;margin:2rem;color:#1a1a1a}table{border-collapse:collapse}
th,td{border:1px solid #ccc;padding:.4rem .8rem;text-align:left}th{background:#f3f3f3}</style></head>
<body><h1>Screen designs</h1><p>${$.str($.len(items))} screens. Each element carries data-story and data-ac IDs.</p>
<table><thead><tr><th>Screen</th><th>Name</th><th>Stories</th><th>States</th></tr></thead>
<tbody>
${rows}
</tbody></table></body></html>
`;
  $.open(os.path.join(d, "index.html"), "w", { encoding: "utf-8" }).write(page);
  $.print(`Wrote ${os.path.join(d, "index.html")} with ${$.str($.len(items))} screens`);
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
