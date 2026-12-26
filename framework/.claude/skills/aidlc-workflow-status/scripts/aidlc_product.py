#!/usr/bin/env python3
"""Read the product level: what the Product Owner decides before a feature folder exists.

aidlc/product/<initiative>/ holds market-research.md, prd.md and epics.md. aidlc/product/roadmap.md ranks the epics of
every initiative. `[product] dir` in aidlc/config.toml moves the folder. Shared by product_check.py and aidlc_status.py,
so both read these files the same way. No output of its own: import it. A missing file reads as empty.
"""
import os, re

import aidlc_config, aidlc_specs as S

DOCS = {"research": "market-research.md", "prd": "prd.md", "epics": "epics.md"}
APPROVED = re.compile(r"^Approved by (\S.*?) on (\d{4}-\d{2}-\d{2})\b", re.I)
NOT_A_PERSON = re.compile(r"(?i)\b(claude|the ai|assistant|agent)\b|^<|^(the )?(product owner|po|owner|user|team|stakeholders?|management)$")


def folder(cfg=None):
    cfg = cfg or aidlc_config.load()
    return os.path.join(cfg["_repo_root"], (cfg.get("product") or {}).get("dir") or "aidlc/product")


def initiatives(cfg=None):
    """The initiative folders that hold at least one product document."""
    root = folder(cfg)
    names = sorted(os.listdir(root)) if os.path.isdir(root) else []
    return [os.path.join(root, n) for n in names if any(os.path.isfile(os.path.join(root, n, f)) for f in DOCS.values())]


def text_of(path):
    """A document without its HTML comments and fenced blocks: an example inside them is not content."""
    return re.sub(r"(?s)<!--.*?-->|^```.*?^```", "", S.read(path), flags=re.M)


def state(path):
    """missing, draft, approved, or unclear (a Status line that is neither, or an approval with no person or date)."""
    if not os.path.isfile(path):
        return "missing"
    m = re.search(r"(?mi)^Status:[ \t]*(.*)$", S.read(path))
    said = m.group(1).strip() if m else ""
    ok = APPROVED.match(said)
    return "draft" if said.lower().startswith("draft") else "approved" if ok and not NOT_A_PERSON.search(ok.group(1)) else "unclear"


def ids(prefix, text):
    """Every `<prefix>-n` in a text, in order, without repeats. `CAP-1..CAP-4` is expanded; `EP-1.2` is a story, not EP-1;
    `other/EP-1` belongs to another initiative."""
    for lo, hi in re.findall(rf"(?<![\w/]){prefix}-(\d+)\s*\.\.\s*{prefix}-(\d+)\b", text):
        if 0 < int(hi) - int(lo) < 100:
            text += " " + " ".join(f"{prefix}-{n:0{len(lo)}d}" for n in range(int(lo), int(hi) + 1))
    return list(dict.fromkeys(re.findall(rf"(?<![\w/]){prefix}-\d+\b(?!\.\d)", text)))


def rows(text, title, prefix=None):
    """Table rows under the `## ` heading that contains `title`; with a prefix, only those whose first cell is its id."""
    return S.table_rows(S.section(text, title), rf"^{prefix}-\d+$" if prefix else r"\S")


def first(row):
    return next(iter(row.values()), "")


def field(part, name):
    """A `**Name:** value` field, which may run over several lines or share one with other fields (`|` between them)."""
    m = re.search(rf"\*\*{name}:\*\*[ \t]*(.*?)(?=\s*\|\s*\*\*|\n\s*\*\*|\n\s*\n|\n\s*[|#]|\Z)", part, re.S)
    return " ".join(m.group(1).split()) if m else ""


def epics(initiative):
    """[{id, title, outcome, serves, priority, depends, done, feature, features, stories: [row]}] in file order."""
    out = []
    for part in re.split(r"(?m)^##\s+(?=EP-\d+)", text_of(os.path.join(initiative, DOCS["epics"])))[1:]:
        part = re.split(r"(?m)^##\s", part)[0]
        head = part.splitlines()[0]
        eid = re.match(r"EP-\d+", head).group(0)
        feature = field(part, "Feature")
        out.append({"id": eid, "title": head[len(eid):].lstrip(": ").strip(), "outcome": field(part, "Outcome"),
                    "serves": ids("CAP", field(part, "Serves")), "priority": field(part, "Priority"),
                    "depends": field(part, "Depends on"), "done": field(part, "Done when"),
                    "feature": feature, "features": re.findall(r"(?<!\d)\d{3}-[a-z0-9][\w-]*", feature),
                    "stories": S.table_rows(part, r"^EP-\d+\.\d+$")})
    return out


def order(initiative):
    """The epic ids in the numbered list under `## Order` of epics.md (`1. EP-2: why`)."""
    m = re.search(r"(?ms)^##[ \t]+Order[ \t]*$(.*?)(?=^## |\Z)", text_of(os.path.join(initiative, DOCS["epics"])))
    return re.findall(r"(?m)^\s*\d+\.\s+[*`]*(EP-\d+)\b", m.group(1)) if m else []


def cited(feature, name, folders):
    """What a feature's inception files cite of the initiative `name`: {"EP-1", "EP-1.2"}. `shop/EP-1.2` always counts; a bare
    `EP-1.2` counts only in a feature that one of the initiative's epics points at (`folders`)."""
    out = set()
    inception = os.path.join(feature, "inception")
    for f in sorted(os.listdir(inception)) if os.path.isdir(inception) else []:
        text = S.read(os.path.join(inception, f)) if f.endswith(".md") else ""
        out |= set(re.findall(rf"(?<![\w/-]){re.escape(name)}/(EP-\d+(?:\.\d+)?)\b", text))
        if os.path.basename(feature) in folders:
            out |= set(re.findall(r"(?<![\w/])EP-\d+(?:\.\d+)?\b", text))
    return out


def roadmap(cfg=None):
    """The rows of aidlc/product/roadmap.md, highest rank first as written."""
    return S.table_rows(text_of(os.path.join(folder(cfg), "roadmap.md")), r"^\d+$")


def next_step(initiative, cfg):
    name = os.path.basename(initiative)
    at = {k: state(os.path.join(initiative, f)) for k, f in DOCS.items()}
    found, kinds = epics(initiative), list(DOCS)
    for n, k in enumerate(kinds):       # the first document nobody approved, unless a later one was: that settled it
        if at[k] in ("draft", "unclear") and not any(at[x] == "approved" for x in kinds[n + 1:]):
            return f"the Product Owner reviews {name}/{DOCS[k]}"
    if not found:
        return f"/aidlc-epics {name}" if at["prd"] == "approved" else f"/aidlc-prd {name}, if the research says go"
    specs = aidlc_config.specs_root(cfg)
    for e in found:         # one feature at a time: the table of features already says what an unapproved one needs next
        for f in e["features"]:
            if not any(g["gate"] == "G1" and g["decision"].startswith("approved") for g in S.gates(os.path.join(specs, f), cfg["specs"]["gate_log"])):
                return f"G1 of {f} ({e['id']}), before another epic starts"
    waiting = {e["id"] for e in found if not e["features"]}
    ranked = [r.get("item", "").strip("` ") for r in roadmap(cfg)]
    turn = [i.split("/", 1)[1] for i in ranked if i.startswith(name + "/")] + order(initiative) + [e["id"] for e in found]
    return next((f"/aidlc-new {name}/{e}" for e in turn if e in waiting), "")


def summary(cfg=None):
    """One line per initiative for the status overview: its documents, its epics, and what comes next."""
    cfg = cfg or aidlc_config.load()
    out = []
    for d in initiatives(cfg):
        found = epics(d)
        said = [f"{label} {state(os.path.join(d, DOCS[k]))}" for k, label in (("research", "market research"), ("prd", "PRD"))
                if os.path.isfile(os.path.join(d, DOCS[k]))]
        if found:
            begun = [f"{e['id']} in {', '.join(e['features'])}" for e in found if e["features"]]
            said.append(f"{len(found)} epic(s), {len(begun)} started" + (f" ({'; '.join(begun)})" if begun else ""))
        step = next_step(d, cfg)
        out.append(f"{os.path.basename(d)}: {'; '.join(said)}" + (f". Next: {step}" if step else ""))
    return out
