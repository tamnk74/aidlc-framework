#!/usr/bin/env python3
"""Check a technical breakdown: components with one owner per piece of data, a seam per dependency, steps in a workable order.

Usage: breakdown_check.py --root aidlc/specs/NNN-slug [--file construction/breakdown.md] [--repo .]

Reads the `## Components` (CMP-n), `## Seams` (SEAM-n) and `## Steps` (STEP-n) tables, and construction/tasks.md once it exists.
FAIL: no Status line; an Outcome, Today or Cuts not made section missing or empty; no component row; a duplicate or unknown ID;
      an empty Responsibility; a component that serves no requirement and does not say what it `keeps:`; data with two owners; a dependency cycle; a dependency with no seam; a seam with no contract, failure
      behaviour or proof; a file that does not exist and is not marked `(new)`; an unknown with no SPK-n;
      a component in no step; a step that needs itself or a later one; a step with no Verify or Undo;
      tasks planned with no steps; a step with no task; a task that depends on a task of a later step.
WARN: a file or folder in two components; a file named under Today that is in no component; a Must story or FR no component
      serves; an SPK-n with no row in spikes.md yet, still open once there are steps, or already answered; more than nine
      components; no steps yet; a seam nobody depends on; a component built before one it depends on; a one-way step, and one with
      steps after it that go both ways; a task that names no step.
Exit 1 on any FAIL. It shows the breakdown is consistent, not that the cuts are good: a person judges that.
"""
import argparse, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_develop as D, aidlc_specs as S  # shared readers

SERVED = r"(?<![\w-])(?:N?FR-\d+|US-\d+(?:\.\d+)?)"
ONE_WAY = re.compile(r"(?i)^one-way\b\W*")
NEVER = re.compile(r"(?i)^(it |this |that )?(won't|will not|can't|cannot|can not|never|does not|doesn't)( ever)?( fails?| happens?)?\W*$")


def empty(v):
    return v.strip().strip(".").lower() in ("", "-", "–", "—", "none", "n/a", "tbd", "todo", "?") or bool(re.fullmatch(r"<[^>]*>", v.strip()))


def cids(kind, text):
    """Every ID of one kind in a cell, in order, without repeats."""
    return list(dict.fromkeys(re.findall(rf"(?<![\w-]){kind}-\d+\b", text)))


def cycle(graph):
    """One dependency cycle as a list of IDs, or []."""
    done = set()

    def walk(n, path):
        if n in path:
            return path[path.index(n):] + [n]
        if n in done:
            return []
        for m in graph.get(n, ()):
            if found := walk(m, path + [n]):
                return found
        done.add(n)
        return []

    return next((c for n in graph if (c := walk(n, []))), [])


def owned(cell):
    """{normal form: as written} of an Owns cell. Brackets hold parts of the data: `products` (sku, price) is products.sku and products.price."""
    out = {}
    plain = lambda v: " ".join(v.replace("`", "").lower().split())
    for d in [] if empty(cell) else re.split(r",(?![^()]*\))", cell):
        head, _, parts = d.partition("(")
        name = head.split("`")[1] if head.count("`") >= 2 else head      # `refunds` table: what is in backticks is the name
        key = re.sub(r" (tables?|columns?|files?|topics?|caches?|queues?|buckets?)$", "", plain(name))
        if key:
            out.update({f"{key}.{plain(p)}": d.strip() for p in re.split(r"[,;]", parts.rstrip(") ")) if plain(p)} or {key: d.strip()})
    return out


def inside(a, b, sep):
    """a and b are the same thing, or one is part of the other (`products` and `products.on_hand`, `src/` and `src/a.py`)."""
    a, b = a.rstrip(sep), b.rstrip(sep)
    return a == b or a.startswith(b + sep) or b.startswith(a + sep)


def files(cell):
    """[(path, is new)] from a Files cell: `a/b.ts` (new), `src/c/`"""
    return [(p.strip(), bool(new)) for p, new in re.findall(r"`([^`]+)`(\s*\(new\))?", cell)]


def by_id(rows, col, fails):
    """The rows keyed by their ID, with a FAIL for each ID used twice."""
    out = {}
    for r in rows:
        i = r.get(col) or next(iter(r.values()))
        if i in out:
            fails.append(f"{i}: duplicate ID")
        out.setdefault(i, r)
    return out


def components(text, F, repo, fails, warns):
    rows = by_id(S.table_rows(S.section(text, "Components"), r"^CMP-\d+$"), "id", fails)
    stories = S.stories(F)
    known = set(S.requirements(F)) | set(stories) | {ac for s in stories.values() for ac in s["acs"]}
    spikes = {r.get("id"): r.get("status", "").strip().lower() for r in S.table_rows(S.read(os.path.join(F, "construction", "spikes.md")), r"^SPK-\d+$")}
    ordered = bool(S.table_rows(S.section(text, "Steps"), r"^STEP-\d+$"))
    owner, at, served, graph = {}, {}, set(), {}
    for c, r in rows.items():
        if empty(r.get("responsibility", "")):
            fails.append(f"{c}: no Responsibility: say in one sentence what it does")
        ids = re.findall(SERVED, r.get("serves", ""))
        served |= {i.split(".")[0] for i in ids}
        if not ids and not re.search(r"(?i)\bkeeps:\s*\w", r.get("serves", "")):
            fails.append(f"{c}: Serves names no FR, NFR or US ID. New work needs one (R1); for something that only has to go on working, write `keeps: <what>`")
        fails += [f"{c}: Serves cites {i}, which this feature does not have" for i in ids if i not in known]
        for key, said in owned(r.get("owns", "")).items():
            for other, (who, theirs) in owner.items():
                if who != c and inside(key, other, "."):
                    fails.append(f"{c}: owns {said}, and {who} owns {theirs}: one of them is the only writer, the other asks it"
                                 + ("" if key == other else ". If each owns some columns, name them: `table` (a, b)"))
                    break
            owner.setdefault(key, (c, said))
        for path, new in files(r.get("files", "")):
            if not new and not os.path.exists(os.path.join(repo, path)):
                fails.append(f"{c}: {path} does not exist (mark it `(new)`, or correct the path)")
            for other, who in at.items():
                if who != c and inside(path, other, "/"):
                    warns.append(f"{path} ({c}) and {other} ({who}) overlap: they cannot be built at the same time")
            at.setdefault(path, c)
        graph[c] = cids("CMP", r.get("depends on", ""))
        fails += [f"{c}: depends on {d}, which is not in the table" for d in graph[c] if d not in rows]
        if not empty(r.get("unknowns", "")):
            asked = cids("SPK", r["unknowns"])
            if not asked:
                fails.append(f"{c}: the unknown '{r['unknowns'][:60]}' has no SPK-n (run aidlc-spike)")
            for s in asked:
                if s not in spikes:
                    (fails if ordered else warns).append(f"{c}: {s} has no row in construction/spikes.md" + ("" if ordered else " yet: aidlc-spike is next"))
                elif spikes[s] in ("planned", "running"):
                    if ordered:
                        warns.append(f"{c}: {s} is not answered, and its answer can change the order of the steps")
                else:
                    warns.append(f"{c}: {s} is {spikes[s]}: take it out of Unknowns, and check what the answer changes here")
    if loop := cycle(graph):
        fails.append("dependency cycle: " + " -> ".join(loop) + " (merge them, or turn one dependency round with an event or a callback)")
    if len(rows) > 9:
        warns.append(f"{len(rows)} components: probably more than one feature; propose separate feature folders")
    # served by its own ID or by an FR it traces to. An NFR is shared by many stories, so it does not count
    left = [s for s, d in stories.items() if S.is_must(d) and s not in served and not served & {t for t in d["traces"] if t.startswith("FR")}]
    left += [i for i, d in S.requirements(F).items() if i.startswith("FR") and d["priority"] == "Must" and i not in served
             and not any(i in s["traces"] for k, s in stories.items() if k in served)]
    if rows and left:
        warns.append(f"no component serves {', '.join(left)}: add it, or say under `## Outcome` that it is outside this breakdown")
    here = S.section(text, "Components")      # a line below the table may say why a file belongs to nobody
    seen = [p for p in dict.fromkeys(re.findall(r"`([\w./-]+\.\w+)(?::[\d,-]+)?`", S.section(text, "Today")))
            if os.path.isfile(os.path.join(repo, p)) and not p.endswith(".md") and not D.is_test(p)]
    loose = [p for p in seen if f"`{p}`" not in here and not any(inside(p, f, "/") for f in at)]
    if rows and loose:
        warns.append(f"named under Today, but in no component: {', '.join(loose)}. Who changes them, or why do they not change?")
    return rows, graph


def seams(text, rows, graph, fails, warns):
    out = by_id(S.table_rows(S.section(text, "Seams"), r"^SEAM-\d+$"), "id", fails)
    joined = set()
    for s, r in out.items():
        ends = cids("CMP", r.get("between", ""))
        if len(ends) != 2:
            fails.append(f"{s}: Between must be `CMP-a -> CMP-b`, where CMP-a depends on CMP-b")
        else:
            joined.add(tuple(ends))
            fails += [f"{s}: {e} is not in the components table" for e in ends if e not in rows]
            if all(e in rows for e in ends) and ends[1] not in graph[ends[0]]:
                back = ends[0] in graph[ends[1]]
                warns.append(f"{s}: {ends[0]} does not say it depends on {ends[1]}" + (" (the arrow points the wrong way?)" if back else ""))
        for col, ask in (("contract", "the function, route, event or table, by name"),
                         ("when it fails", "what the caller does when the other side is slow, wrong or gone"),
                         ("proved by", "the test that needs only one side")):
            if empty(r.get(col, "")):
                fails.append(f"{s}: no `{col.capitalize()}`: name {ask}")
            elif col == "when it fails" and NEVER.match(r[col]):
                fails.append(f"{s}: '{r[col]}' is a hope: name {ask}")
    for c, deps in graph.items():
        fails += [f"{c} depends on {d}, but no seam says how they meet" for d in deps if d in rows and (c, d) not in joined]
    return out


def steps(text, rows, graph, fails, warns):
    out = by_id(S.table_rows(S.section(text, "Steps"), r"^STEP-\d+$"), "step", fails)
    order, built = {s: n for n, s in enumerate(out)}, {}
    for s, r in out.items():
        names = cids("CMP", r.get("components", ""))
        if not names:
            fails.append(f"{s}: names no CMP-n")
        for c in names:
            if c not in rows:
                fails.append(f"{s}: {c} is not in the components table")
            built.setdefault(c, s)
        for n in cids("STEP", r.get("needs", "")):
            if n not in order:
                fails.append(f"{s}: needs {n}, which is not in the table")
            elif order[n] >= order[s]:
                fails.append(f"{s}: needs {n}, which comes {'later' if n != s else 'at the same time: itself'}")
        if empty(r.get("true when it is done", "")):
            fails.append(f"{s}: does not say what is true when it is done")
        if empty(r.get("verify", "")):
            fails.append(f"{s}: no Verify: how does someone see that it worked?")
        undo = r.get("undo", "")
        if empty(undo) or empty(ONE_WAY.sub("", undo)):
            fails.append(f"{s}: no Undo: say how to go back, or `one-way: <why>`")
        elif ONE_WAY.match(undo):
            warns.append(f"{s} is one-way: it needs a backup, a rehearsal and a named person's decision (aidlc-state-migration)")
    both_ways = [s for s, r in out.items() if not ONE_WAY.match(r.get("undo", ""))]
    for s in out:
        after = [x for x in both_ways if order[x] > order[s]]
        if s not in both_ways and after:
            warns.append(f"{s} cannot be undone, and {', '.join(after)} still {'comes' if len(after) == 1 else 'come'} after it: put it last")
    fails += [f"{c}: no step builds it" for c in rows if out and c not in built]
    for c, s in built.items():
        for d in graph.get(c, ()):
            if d in built and order[built[d]] > order[s]:
                warns.append(f"{c} is built in {s}, before {d} ({built[d]}), which it depends on: {s} needs a stub for it")
    return out, order


def tasks(F, rows, order, fails, warns):
    listed = S.tasks(F)
    if not listed:
        return
    if not order:
        fails.append("tasks.md has tasks, but the components have no `## Steps`: put them in order first (aidlc-build-sequence)")
        return
    at, loose = {}, []
    for t in listed:
        cited = cids("STEP", t["refs"])
        fails.extend(f"{t['id']}: Refs cites {i}, which is not in the breakdown"
                     for i in cited + cids("CMP", t["refs"]) if i not in order and i not in rows)
        cited = [i for i in cited if i in order]
        if cited:
            at[t["id"]] = min(cited, key=order.get)
        else:
            loose.append(t["id"])
    fails += [f"{s}: no task builds it (name it in the task's Refs)" for s in order if s not in at.values()]
    for t in listed:
        for d in t["depends"]:
            if t["id"] in at and d in at and order[at[d]] > order[at[t["id"]]]:
                fails.append(f"{t['id']} ({at[t['id']]}) depends on {d}, which is in a later step ({at[d]})")
    if loose:
        warns.append(f"{len(loose)} task(s) name no STEP-n in Refs: {', '.join(loose[:8])}{' ...' if len(loose) > 8 else ''}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True, help="feature folder, number (003) or name")
    ap.add_argument("--file", default=os.path.join("construction", "breakdown.md"))
    ap.add_argument("--repo", default=None, help="repository root (default: found from the config)")
    a = ap.parse_args()
    cfg = aidlc_config.load()
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg))
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    path = os.path.join(F, a.file)
    if not os.path.isfile(path):
        sys.exit(f"{path} not found: write it with the aidlc-technical-breakdown skill")
    text, fails, warns = S.read(path), [], []
    if not S.has_status_line(path):
        fails.append("no `Status:` line")
    for title in ("Outcome", "Today", "Cuts not made"):
        if empty(S.section(text, title).partition("\n")[2]):
            fails.append(f"`## {title}` is missing or empty")
    rows, graph = components(text, F, a.repo or cfg.get("_repo_root", "."), fails, warns)
    if not rows:
        fails.append("no component could be read (the `## Components` table needs rows starting with | CMP-n)")
    joints = seams(text, rows, graph, fails, warns)
    order_rows, order = steps(text, rows, graph, fails, warns)
    if rows and not order_rows and not S.tasks(F):
        warns.append("no steps yet: put the components in order with aidlc-build-sequence")
    if rows:
        tasks(F, rows, order, fails, warns)
    print(f"{os.path.relpath(path)}: {len(rows)} component(s), {len(joints)} seam(s), {len(order_rows)} step(s)")
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
