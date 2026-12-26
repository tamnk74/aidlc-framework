#!/usr/bin/env python3
"""Check a feature's spikes: a real question with a pass mark and a time box, and an answer that rests on evidence.

Usage: spike_check.py --root aidlc/specs/NNN-slug [--file construction/spikes.md]

Reads the `## Spikes` table (rows start with `| SPK-n`) and one `## SPK-n:` section per spike.
FAIL: no spike row; a duplicate ID; an unknown status; a question that does not end in `?`; no pass mark, method or owner;
      no time box in hours, or more than 16; nothing under Blocks, or an ID there that does not exist (`intent` is allowed,
      for a spike in its own lane); no `If yes` or `If no`; an answered or inconclusive spike with no Evidence or Answer, and
      an answered one with nothing under What it changes; a dropped one with no reason; a decision already `chosen`
      while a spike that blocks it is open.
WARN: spikes not answered yet (G2 cannot freeze what they block); evidence with no block that shows a command and its output;
      an answer that is not yes, no or a number.
Exit 1 on any FAIL. The result is evidence for Gate G2, not an approval.
"""
import argparse, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S  # shared readers

STATUSES = ("planned", "running", "answered", "inconclusive", "dropped")
MAX_HOURS = 16
BLOCKED = r"(?<![\w-])(?:N?FR-\d+|US-\d+(?:\.\d+)?|RK-\d+|OQ-\d+|CMP-\d+|UOW-\d+|D-\d+|A-\d+)"


def empty(v):
    return v.strip().strip(".").lower() in ("", "-", "–", "—", "none", "n/a", "tbd", "todo", "?") or bool(re.fullmatch(r"<[^>]*>", v.strip()))


def sub(body, title):
    """The text under `### <title>` inside one spike's section."""
    m = re.search(rf"(?ims)^###\s+{title}\s*$(.*?)(?=^###\s|\Z)", body)
    return m.group(1).strip() if m else ""


def hours(v):
    """`6h`, `90 min`, `1 day` as hours; None when it is no length of time."""
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(h|hours?|m|min|minutes?|d|days?)\b", v, re.I)
    return float(m.group(1)) * {"h": 1, "m": 1 / 60, "d": 8}[m.group(2)[0].lower()] if m else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True, help="feature folder, number (003) or name")
    ap.add_argument("--file", default=os.path.join("construction", "spikes.md"))
    a = ap.parse_args()
    F = S.resolve_feature(a.root, aidlc_config.specs_root(aidlc_config.load()))
    if not F:
        sys.exit(f"no feature folder matches '{a.root}'")
    path = os.path.join(F, a.file)
    if not os.path.isfile(path):
        sys.exit(f"{path} not found: write it with the aidlc-spike skill")
    text = S.read(path)
    rows = S.table_rows(S.section(text, "Spikes"), r"^SPK-\d+$")
    bodies = {re.match(r"SPK-\d+", p).group(0): p for p in re.split(r"(?m)^## (?=SPK-\d+\b)", text)[1:]}
    J = lambda *x: os.path.join(F, *x)
    chosen = {r.get("id"): r.get("status", "").strip().lower()
              for r in S.table_rows(S.section(S.read(J("construction", "design-note.md")), "Decisions"), r"^D-\d+$")}
    stories = S.stories(F)
    known = set(S.requirements(F)) | set(stories) | {ac for s in stories.values() for ac in s["acs"]} | set(chosen) | set(S.units(F)) \
        | {r.get("id") for r in S.table_rows(S.section(S.read(J("construction", "breakdown.md")), "Components"), r"^CMP-\d+$")} \
        | set(re.findall(r"(?<![\w-])(?:RK|OQ|A)-\d+\b", S.read(J("inception", "requirements.md"))))
    fails, warns, seen = [], [], set()
    if not rows:
        fails.append("no spike could be read (the `## Spikes` table needs rows starting with | SPK-n)")
    for r in rows:
        i, status, body = r.get("id", ""), r.get("status", "").strip().lower(), bodies.get(r.get("id", ""), "")
        if i in seen:
            fails.append(f"{i}: duplicate ID")
        seen.add(i)
        if status not in STATUSES:
            fails.append(f"{i}: status '{status}' is not one of {', '.join(STATUSES)}")
        if status == "dropped":
            if empty(r.get("result", "")):
                fails.append(f"{i}: dropped with no reason in the Result cell")
            continue
        if not r.get("question", "").rstrip("*_` ").endswith("?"):
            fails.append(f"{i}: the question is not a question: ask one that yes, no or a number answers")
        for col, ask in (("pass mark", "the number or observation that means yes, written before the run"),
                         ("method", "the smallest experiment that could prove you wrong"), ("owner", "who runs it")):
            if empty(r.get(col, "")):
                fails.append(f"{i}: no {col.capitalize()}: {ask}")
        h = hours(r.get("time box", ""))
        if h is None:
            fails.append(f"{i}: no time box in hours")
        elif h > MAX_HOURS:
            fails.append(f"{i}: a time box of {h:g} h is over {MAX_HOURS} h: split the question")
        blocks = re.findall(BLOCKED, r.get("blocks", ""))
        if not blocks and not re.search(r"(?i)\bintent\b", r.get("blocks", "")):
            fails.append(f"{i}: Blocks names nothing that waits for the answer, so there is no reason to run it")
        fails += [f"{i}: blocks {b}, which this feature does not have" for b in blocks if b not in known]
        for word in ("yes", "no"):
            if not re.search(rf"(?i)\bif {word}\b[\s:*_]*\w", body):
                fails.append(f"{i}: its section does not say what the plan does `If {word}`")
        if status in ("planned", "running"):
            warns.append(f"{i}: {status}; G2 cannot freeze what it blocks ({', '.join(blocks) or 'the intent'})")
            fails += [f"{b} is chosen, but {i}, which it waits for, is not answered" for b in blocks if chosen.get(b) == "chosen"]
        elif status in ("answered", "inconclusive"):
            proof = sub(body, "Evidence")
            if empty(proof):
                fails.append(f"{i}: {status} with no `### Evidence`: what was run, and what came out")
            elif not re.search(r"(?m)^(?: {4}|\t)\S|^\s*```|^\|", proof):
                warns.append(f"{i}: the evidence shows no command with its output (an indented or fenced block, or a table)")
            if status == "answered" and not empty(sub(body, "Answer")) and not re.search(r"(?i)\b(yes|no)\b|\d", sub(body, "Answer")):
                warns.append(f"{i}: the answer is not yes, no or a number")
            if empty(sub(body, "Answer")):
                fails.append(f"{i}: {status} with no `### Answer`" + (": say what happens now without the answer" if status == "inconclusive" else ""))
            if status == "answered" and empty(sub(body, "What it changes")):
                fails.append(f"{i}: answered, but `### What it changes` names nothing: update what it blocked")
    print(f"{len(rows)} spike(s): " + ", ".join(f"{n} {s}" for s in STATUSES if (n := sum(r.get("status", "").strip().lower() == s for r in rows))))
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
