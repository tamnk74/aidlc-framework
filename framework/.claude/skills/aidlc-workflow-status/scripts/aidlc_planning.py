#!/usr/bin/env python3
"""Read a planning round: which initiatives are planned together, through which steps, by when, and how far each one is.

aidlc/product/planning/<round>/ holds round.md (steps, deadlines, items), capacity.md and readiness.md; each item is an
initiative folder of aidlc/product/ with its prd.md, assessment.md and alignment.md. Shared by planning_check.py and
aidlc_status.py, so both read a round the same way. No output of its own: import it. A missing file reads as empty.
"""
import datetime, os, re

import aidlc_product as P, aidlc_specs as S

# step -> (its document, the command that writes it, whether one document covers every item)
STEPS = {"prd": ("prd.md", "/aidlc-prd", False), "assessment": ("assessment.md", "/aidlc-assess", False),
         "alignment": ("alignment.md", "/aidlc-align", False), "capacity": ("capacity.md", "/aidlc-capacity", True),
         "readiness": ("readiness.md", "/aidlc-planning-review", True)}
STATES = {"missing": "not started", "draft": "draft", "unclear": "draft", "approved": "done"}
LISTS = {"capacity": "roadmap", "readiness": "verdicts"}     # where a shared document names each item


def rounds(cfg):
    """The round folders, oldest name first."""
    root = os.path.join(P.folder(cfg), "planning")
    names = sorted(os.listdir(root)) if os.path.isdir(root) else []
    return [os.path.join(root, n) for n in names if os.path.isfile(os.path.join(root, n, "round.md"))]


def is_open(d):
    return P.state(os.path.join(d, "readiness.md")) != "approved"


def item(row):
    return row.get("item", "").strip("` ")


def steps(d):
    """The rows of the round's Steps table, each with its step as `key`."""
    found = S.table_rows(S.section(P.text_of(os.path.join(d, "round.md")), "steps"), r"^\d+$")
    return [{**r, "key": r.get("document", "").strip("` ").lower().removesuffix(".md")} for r in found]


def items(d, every=False):
    """The items of the round; with `every`, also those taken out of it."""
    found = [r for r in P.rows(P.text_of(os.path.join(d, "round.md")), "items") if item(r)]
    return [r for r in found if every or r.get("in round", "").strip().lower().startswith("yes")]


def path_of(d, key, name, cfg):
    return os.path.join(d if STEPS[key][2] else os.path.join(P.folder(cfg), name), STEPS[key][0])


def reviewed(path):
    """A `Reviewed with: <person> on <date>` line: a draft PRD that the business owner has seen."""
    m = re.search(r"(?mi)^Reviewed with:[ \t]*(\S.*?) on \d{4}-\d{2}-\d{2}\b", S.read(path))
    return bool(m) and not P.NOT_A_PERSON.search(m.group(1))


def progress(d, key, name, cfg):
    """How far one item is in one step: not started, draft or done."""
    path = path_of(d, key, name, cfg)
    if key in LISTS and name not in [item(r) for r in P.rows(P.text_of(path), LISTS[key])]:
        return "not started"
    return "done" if key == "prd" and reviewed(path) else STATES[P.state(path)]


def day(v):
    """A full date (2027-01-12), or None."""
    try:
        return datetime.date.fromisoformat((v or "").strip()) if re.match(r"\s*\d{4}-\d{2}-\d{2}\s*$", v or "") else None
    except ValueError:
        return None


def summary(cfg, today=None):
    """One line for each open round: the first step that is not finished, what is late, and what comes next."""
    today, out = today or datetime.date.today(), []
    for d in rounds(cfg):
        if not is_open(d):
            continue
        name, listed, plan = os.path.basename(d), [item(r) for r in items(d)], [s for s in steps(d) if s["key"] in STEPS]
        said, late, step = f"planning {name}: {len(listed)} item(s)", [], ""
        for s in plan:
            left = [(i, at) for i in listed for at in [progress(d, s["key"], i, cfg)] if at != "done"]
            due = day(s.get("deadline"))
            if left and due and due < today:
                late.append(f"step {P.first(s)} ({s['key']})")
            if left and not step:
                doc, command, shared = STEPS[s["key"]]
                said += f"; step {P.first(s)} of {len(plan)} ({s['key']}) {len(listed) - len(left)} done, due {s.get('deadline', '')}"
                new = [i for i, at in left if at == "not started"]
                at = os.path.relpath(path_of(d, s["key"], left[0][0], cfg), P.folder(cfg)).replace(os.sep, "/")
                step = f"{command} {name if shared else new[0]}" if new else f"{at}, for review by {s.get('who', '')}"
        if not listed or not plan:
            step = f"/aidlc-planning {name}, to fill in its steps and items"
        out.append(said + (f". Late: {', '.join(late)}" if late else "") + (f". Next: {step}" if step else ""))
    return out
