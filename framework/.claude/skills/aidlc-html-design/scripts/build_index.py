#!/usr/bin/env python3
"""Build index.html for a folder of AI-DLC HTML screen designs.

Usage: build_index.py aidlc/specs/NNN-slug/design/html
Lists each SCR-*.html with its title, the stories (data-story) and states (data-state) it shows.
"""
import html, os, re, sys


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    d = sys.argv[1]
    items = []
    for f in sorted(os.listdir(d)):
        if not f.endswith(".html") or f == "index.html":
            continue
        t = open(os.path.join(d, f), encoding="utf-8").read()
        scr = re.search(r'data-screen="(SCR-\d+)"', t)
        title = re.search(r"<h1[^>]*>(.*?)</h1>", t, re.S) or re.search(r"<title>(.*?)</title>", t, re.S)
        stories = sorted({s for attr in re.findall(r'data-story="([^"]*)"', t) for s in attr.split()})
        states = sorted(set(re.findall(r'data-state="([^"]*)"', t)))
        items.append((scr.group(1) if scr else "?", re.sub(r"<[^>]+>", "", title.group(1)).strip() if title else f,
                      f, stories, states))
    rows = "\n".join(
        f'<tr><td>{html.escape(s)}</td><td><a href="{html.escape(f)}">{html.escape(t)}</a></td>'
        f'<td>{html.escape(", ".join(st)) or "-"}</td><td>{html.escape(", ".join(sa)) or "-"}</td></tr>'
        for s, t, f, st, sa in items)
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Screen designs</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;margin:2rem;color:#1a1a1a}}table{{border-collapse:collapse}}
th,td{{border:1px solid #ccc;padding:.4rem .8rem;text-align:left}}th{{background:#f3f3f3}}</style></head>
<body><h1>Screen designs</h1><p>{len(items)} screens. Each element carries data-story and data-ac IDs.</p>
<table><thead><tr><th>Screen</th><th>Name</th><th>Stories</th><th>States</th></tr></thead>
<tbody>
{rows}
</tbody></table></body></html>
"""
    open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(page)
    print(f"Wrote {os.path.join(d, 'index.html')} with {len(items)} screens")


if __name__ == "__main__":
    main()
