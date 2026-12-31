#!/usr/bin/env python3
"""Check a planning round: the PRD, technical assessment and business alignment of each item, then capacity and readiness.

Usage: planning_check.py [--round <name>] [--step prd|assessment|alignment|capacity|readiness] [--item <initiative>] [--today YYYY-MM-DD]

Without --round it checks the open rounds in aidlc/product/planning/ (or the last one, when all are closed). `--item` with
`--step` checks one document and needs no round. Formats: the references/ folder of aidlc-planning-round,
aidlc-technical-assessment, aidlc-business-alignment and aidlc-capacity-check. It prints how far each item is in each step.
Round:      FAIL on a step with no deadline or nobody named, deadlines out of order, an item with no owner.
PRD:        FAIL on no business value, proposed solution, systems or timeline. product_check.py checks the rest of it.
Assessment: FAIL on a check point left out, a period with no year, not exactly one recommended option, a dependency with no owner.
Alignment:  FAIL on a Must capability with no decision, an MVP that no quarter delivers, an open decision with no owner.
Capacity:   FAIL on a wrong sum, no time kept for support, a team with more work than time, an item that starts before it can.
            WARN on a dependency nobody agreed to, and on effort far from the assessment's.
Readiness:  FAIL on an item with no verdict, one called ready with a step unfinished, a condition with no owner or date.
A missed deadline is a WARN. Nothing to read is a FAIL. Exit 1 on any FAIL. A PASS is evidence, never an approval (R4).
"""
import argparse, datetime, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "aidlc-workflow-status", "scripts"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "aidlc-product-requirements", "scripts"))
import aidlc_config, aidlc_planning as R, aidlc_product as P, aidlc_specs as S, product_check  # shared readers

SECTIONS = {
    "prd": ("business value", "proposed solution", "systems and integrations", "timeline"),
    "assessment": ("summary", "architecture outline", "options", "dependencies", "estimate", "constraints"),
    "alignment": ("solution", "scope", "business rules", "constraints and alternatives", "priority and timeline",
                  "quarterly deliverables", "decisions still open"),
    "capacity": ("capacity", "demand", "dependencies", "milestones", "roadmap"),
    "readiness": ("verdicts", "conditions", "decisions needed"),
}
POINTS = ("technical feasibility", "complexity", "estimated development", "dependency", "earliest start", "expected go-live", "key constraint")
FEASIBLE = re.compile(r"(?i)^(feasible|not feasible|unknown)\b")
LEVELS = ("low", "medium", "high")
READY = ("ready", "agreed", "asked", "unknown")
VERDICTS = ("ready", "ready with conditions", "not ready")
FAR = 0.25          # how far the effort may move from the assessment before somebody has to look
blank, number = product_check.blank, product_check.number


def period(v):
    """(first day, last day) of `2027-02-15`, `2027-02`, `2027`, `Q2 2027` or `2027-Q2`; None when no year is given."""
    v = v or ""
    q = re.search(r"\bQ([1-4])[ -]?(\d{4})\b", v, re.I) or re.search(r"\b(\d{4})[ -]?Q([1-4])\b", v, re.I)
    if q:
        a, b = int(q.group(1)), int(q.group(2))
        year, month, last = max(a, b), min(a, b) * 3 - 2, min(a, b) * 3
    else:
        m = re.search(r"\b(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?\b", v)
        if not m:
            return None
        if m.group(3):
            one = R.day(m.group(0))
            return (one, one) if one else None
        year, month, last = int(m.group(1)), int(m.group(2) or 1), int(m.group(2) or 12)
        if not 1 <= month <= 12:
            return None
    after = datetime.date(year + 1, 1, 1) if last == 12 else datetime.date(year, last + 1, 1)
    return datetime.date(year, month, 1), after - datetime.timedelta(days=1)


def quarter(v):
    """`Q2 2027` for either way of writing it, or ""."""
    q = re.match(r"\s*(?:Q([1-4])[ -]?(\d{4})|(\d{4})[ -]?Q([1-4]))\s*$", v or "", re.I)
    return f"Q{q.group(1) or q.group(4)} {q.group(2) or q.group(3)}" if q else ""


def say(name):
    return name if re.match(r"[\w-]+$", name) else f"'{name}'"


def told(row, col):
    return row.get(col, "").strip()


class Plan(product_check.Check):
    def named(self, where, text, title, need=()):
        """The rows of a table with the cells in `need` filled in; a row is called by its first cell."""
        found = [r for r in P.rows(text, title) if not blank(P.first(r))]
        for r in found:
            for col in need:
                if blank(told(r, col)):
                    self.fail(f"{where}: {say(P.first(r))} has no {col}")
        return found

    def one_of(self, where, what, value, allowed):
        ok = value.lower() in allowed
        if not ok:
            self.fail(f"{where}: {what} '{value}' is not {', '.join(allowed[:-1])} or {allowed[-1]}")
        return ok

    def span(self, where, who, start, live):
        """Both periods name a year, and the go-live does not come first."""
        a, b = period(start), period(live)
        for what, v, p in (("start", start, a), ("go-live", live, b)):
            if not p:
                self.fail(f"{where}: {who} {what} '{v}' names no year (2027-02, Q2 2027)")
        if a and b and b[1] < a[0]:
            self.fail(f"{where}: {who} goes live before it starts")

    def resolved(self, where, name, text):
        d = os.path.join(P.folder(self.cfg), name)
        known = self.defined(d) | {e["id"] for e in P.epics(d)}
        lost = [i for prefix in (*product_check.HOME, "EP") for i in P.ids(prefix, text) if i not in known]
        if lost:
            self.fail(f"{where} cites {', '.join(lost)}, which nothing in {name}/ defines")

    # ---- the round itself
    def round_file(self, d):
        where, path = f"planning/{os.path.basename(d)}/round.md", os.path.join(d, "round.md")
        self.document(path, ("steps", "items"))
        before, seen = None, []
        for s in R.steps(d):
            n, due = P.first(s), R.day(s.get("deadline"))
            if s["key"] not in R.STEPS:
                self.fail(f"{where}: step {n} document '{s['key']}' is not one of {', '.join(R.STEPS)}")
            seen.append(s["key"])
            if blank(told(s, "who")):
                self.fail(f"{where}: step {n} names nobody")
            if not due:
                self.fail(f"{where}: step {n} has no deadline (YYYY-MM-DD)")
            elif before and due < before[1]:
                self.fail(f"{where}: step {n} is due before step {before[0]}")
            before = (n, due) if due else before
        for key in R.STEPS:
            if key not in seen:
                self.fail(f"{where}: no step for {key}")
        names = [R.item(r) for r in R.items(d, True)]
        for i in sorted({i for i in names if names.count(i) > 1}):
            self.fail(f"{where}: {i} is listed twice")
        if not R.items(d):
            self.fail(f"{where}: no item is in the round")
        for r in R.items(d, True):
            if not re.match(r"(?i)(yes\b|no\b.*\w{3})", told(r, "in round")):
                self.fail(f"{where}: {R.item(r)} is out of the round with no reason (`yes`, or `no: why`)")
        self.named(where, P.text_of(path), "items", ("owner", "business owner"))

    def late(self, d, today):
        for s in R.steps(d):
            due = R.day(s.get("deadline"))
            if s["key"] in R.STEPS and due and due < today:
                left = [f"{i} is {at}" for i in map(R.item, R.items(d)) for at in [R.progress(d, s["key"], i, self.cfg)] if at != "done"]
                if left:
                    self.warn(f"{os.path.basename(d)}: step {P.first(s)} ({s['key']}) was due {due.isoformat()}: {', '.join(left)}")

    # ---- the documents of one item
    def assessment(self, name, where, text):
        said = {P.first(r).lower(): (list(r.values()) + [""])[1].strip() for r in P.rows(text, "summary")}
        for point in POINTS:
            if blank(said.get(point, "")):
                self.fail(f"{where}: the summary has no '{point.capitalize()}'")
                said[point] = ""
        if said["technical feasibility"] and not FEASIBLE.match(said["technical feasibility"]):
            self.fail(f"{where}: technical feasibility starts with feasible, not feasible or unknown, then says why")
        if said["complexity"]:
            self.one_of(where, "complexity", said["complexity"], LEVELS)
        if said["estimated development"] and not re.search(r"\d.*(day|week|month|bolt|sprint)", said["estimated development"], re.I):
            self.fail(f"{where}: estimated development '{said['estimated development']}' has no number and unit")
        if said["earliest start"] and said["expected go-live"]:
            self.span(where, "expected", said["earliest start"], said["expected go-live"])
        picks = [r for r in self.named(where, text, "options", ("costs", "effort")) if told(r, "recommended").lower().startswith("yes")]
        if len(picks) != 1:
            self.fail(f"{where}: {len(picks)} options are recommended; recommend one")
        for r in self.named(where, text, "dependencies", ("what we need", "owner", "ready by")):
            self.one_of(where, f"{say(P.first(r))} state", told(r, "state"), READY)
        parts = self.named(where, text, "estimate", ("based on",))
        if not parts:
            self.fail(f"{where}: no part of the estimate can be read")
        for r in parts:
            low, likely, high = (number(r.get(c)) for c in ("low", "likely", "high"))
            if low is None or likely is None or high is None or not low <= likely <= high:
                self.fail(f"{where}: {say(P.first(r))} needs low, likely and high in that order, as numbers")

    def alignment(self, name, where, text):
        caps = P.rows(P.text_of(os.path.join(P.folder(self.cfg), name, "prd.md")), "capabilities", "CAP")
        scope, mvp = {}, []
        for r in P.rows(text, "scope"):
            for i in P.ids("CAP", P.first(r)):
                scope[i] = told(r, "in").lower()
                if self.one_of(where, f"{i} in", told(r, "in"), ("mvp", "later", "out")) and scope[i] != "mvp" and blank(told(r, "why")):
                    self.fail(f"{where}: {i} is left out with no reason")
                if scope[i] == "mvp":
                    mvp.append(i)
        silent = [P.first(r) for r in caps if P.first(r) not in scope]
        if silent:
            self.fail(f"{where}: the scope says nothing about {', '.join(silent)}")
        if not mvp:
            self.fail(f"{where}: nothing is in the MVP")
        self.named(where, text, "business rules", ("decided by",))
        shown = []
        for r in self.named(where, text, "quarterly deliverables", ("deliverable", "shown by")):
            shown += P.ids("CAP", told(r, "covers"))
            if not quarter(P.first(r)):
                self.fail(f"{where}: quarter '{P.first(r)}' is not written like Q2 2027")
        lost = [i for i in mvp if i not in shown]
        if lost:
            self.fail(f"{where}: no quarter delivers {', '.join(lost)}")
        self.named(where, text, "decisions still open", ("owner", "needed by", "if nobody decides"))

    # ---- the documents of the whole round
    def capacity(self, d, where, text):
        if not re.search(r"(?m)^Unit:[ \t]*\w", text):
            self.fail(f"{where}: no `Unit:` line (person-weeks, bolts)")
        room, need = {}, {}
        for r in self.named(where, text, "capacity"):
            at = f"{P.first(r)} {quarter(r.get('quarter')) or told(r, 'quarter')}"
            n = [number(r.get(c)) for c in ("people", "weeks", "time off", "ongoing work", "support and bau", "available")]
            if None in n or not quarter(r.get("quarter")):
                self.fail(f"{where}: {at} needs a quarter (Q2 2027) and a number in every column")
                continue
            left = n[0] * n[1] - n[2] - n[3] - n[4]
            if abs(left - n[5]) > 0.05:
                self.fail(f"{where}: {at} has {left:g} available, not {n[5]:g}")
            if n[4] <= 0:
                self.fail(f"{where}: {at} keeps nothing for support and daily work; no team has none")
            room[at] = left
        plan = {R.item(r): r for r in P.rows(text, "roadmap")}
        chosen = [i for i, r in plan.items() if told(r, "decision").lower() == "in"]
        effort = {}
        for r in P.rows(text, "demand"):
            i, team, size = R.item(r), told(r, "team"), number(r.get("effort"))
            at = f"{team} {quarter(r.get('quarter')) or told(r, 'quarter')}"
            if i not in chosen:
                continue
            if size is None or size <= 0:
                self.fail(f"{where}: {i} effort for {at} is not a number above 0")
                continue
            if at not in room:
                self.fail(f"{where}: no capacity row for {at}, which {i} needs")
            if blank(told(r, "confirmed by")):
                self.fail(f"{where}: nobody from {team} confirmed the effort of {i}")
            need[at] = need.get(at, 0) + size
            effort[i] = effort.get(i, 0) + size
        for at, size in need.items():
            if at in room and size > room[at] + 0.05:
                self.fail(f"{where}: {at} is over by {size - room[at]:g}: {size:g} wanted, {room[at]:g} available")
        dated = [R.item(r) for r in P.rows(text, "milestones") if quarter(r.get("quarter")) and not blank(told(r, "milestone"))]
        for i in map(R.item, R.items(d)):
            if i not in plan:
                self.fail(f"{where}: {i} is not in the roadmap")
                continue
            r = plan[i]
            if not self.one_of(where, f"{i} decision", told(r, "decision"), ("in", "later", "drop")):
                continue
            if i not in chosen:
                if blank(told(r, "why")):
                    self.fail(f"{where}: {i} is '{told(r, 'decision')}' with no reason")
                continue
            self.span(where, i, told(r, "start"), told(r, "go-live"))
            if i not in effort:
                self.fail(f"{where}: {i} is in, with no demand on any team")
            if i not in dated:
                self.fail(f"{where}: {i} is in, with no milestone in a quarter")
            self.against_assessment(where, i, r, effort.get(i))
        for r in self.named(where, text, "dependencies", ("needs", "from", "ready by")):
            i, what, live = R.item(r), told(r, "needs"), period(told(plan.get(R.item(r), {}), "go-live"))
            if self.one_of(where, f"'{what}' state", told(r, "state"), READY) and i in chosen:
                if told(r, "state").lower() in ("asked", "unknown"):
                    self.warn(f"{where}: '{what}' is not agreed yet, and {i} is in")
                ready = period(told(r, "ready by"))
                if ready and live and ready[0] > live[1]:
                    self.fail(f"{where}: '{what}' is ready after {i} goes live")

    def against_assessment(self, where, i, row, effort):
        """The final plan next to the first estimate: a start that was not possible, or an effort that moved a lot."""
        text = P.text_of(os.path.join(P.folder(self.cfg), i, "assessment.md"))
        first = next((list(r.values())[1] for r in P.rows(text, "summary") if P.first(r).lower() == "earliest start" and len(r) > 1), "")
        can, does = period(first), period(told(row, "start"))
        if can and does and does[1] < can[0]:
            self.fail(f"{where}: {i} starts before its assessment says it can ({first})")
        likely = sum(number(r.get("likely")) or 0 for r in P.rows(text, "estimate"))
        if likely and effort and abs(effort - likely) > FAR * likely and blank(told(row, "why")):
            self.warn(f"{where}: {i} needs {effort:g} here and {likely:g} in its assessment; say why in the roadmap")

    def readiness(self, d, where, text):
        verdict = {R.item(r): r for r in self.named(where, text, "verdicts", ("verdict", "why"))}
        terms = [r for r in P.rows(text, "conditions") if R.item(r) in verdict]
        for i in map(R.item, R.items(d)):
            said = told(verdict.get(i, {}), "verdict").lower()
            if i not in verdict:
                self.fail(f"{where}: {i} has no verdict")
            elif said and self.one_of(where, f"{i} verdict", said, VERDICTS):
                if said == "ready":
                    for key in ("prd", "assessment", "alignment", "capacity"):
                        at = R.progress(d, key, i, self.cfg)
                        if at != "done":
                            self.fail(f"{where}: {i} is called ready, but its {key} is {at}")
                if said == "ready with conditions" and i not in [R.item(r) for r in terms]:
                    self.fail(f"{where}: {i} is ready with conditions, and none is written")
        for r in terms:
            if blank(told(r, "owner")):
                self.fail(f"{where}: the condition on {R.item(r)} has no owner")
            if not R.day(told(r, "due")):
                self.fail(f"{where}: the condition on {R.item(r)} has no due date (YYYY-MM-DD)")

    def step(self, key, name, path, d, must):
        """One document: `name` is its initiative, or None for a document of the whole round `d`."""
        where = os.path.relpath(path, P.folder(self.cfg)).replace(os.sep, "/")
        if not os.path.isfile(path):
            if must:
                self.fail(f"{where} does not exist")
            return
        there = re.search(r"(?m)^Already aligned:[ \t]*(\S.*)$", P.text_of(path)) if key == "alignment" else None
        text = self.document(path, () if there else SECTIONS[key])
        if there:
            if P.state(path) != "approved":
                self.fail(f"{where}: already aligned, but no business owner is named in `Status: Approved by <person> on <date>`")
            self.note(f"{where}: skipped: already aligned ({there.group(1).strip()})")
        elif text and name:
            self.resolved(where, name, text)
            if key == "assessment":
                self.assessment(name, where, text)
            elif key == "alignment":
                self.alignment(name, where, text)
        elif text and key == "capacity":
            self.capacity(d, where, text)
        elif text:
            self.readiness(d, where, text)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--round", help="one round: its folder name in aidlc/product/planning/")
    ap.add_argument("--step", choices=[*R.STEPS], help="one step, whose documents must exist (default: every one that exists)")
    ap.add_argument("--item", help="one initiative; with --step it needs no round")
    ap.add_argument("--today", help="the date to compare deadlines with (default: today)")
    a = ap.parse_args()
    today = R.day(a.today) if a.today else datetime.date.today()
    if not today:
        ap.error("--today is a date like 2027-01-12")
    c = Plan(aidlc_config.load())
    every = R.rounds(c.cfg)
    if a.round:
        every = [d for d in every if os.path.basename(d) == a.round]
    else:
        every = [d for d in every if R.is_open(d)] or every[-1:]
    grid = []
    if a.item and a.step and not R.STEPS[a.step][2]:
        c.step(a.step, a.item, os.path.join(P.folder(c.cfg), a.item, R.STEPS[a.step][0]), None, True)
        every = []
    elif not every:
        c.fail(f"no round.md in {os.path.relpath(P.folder(c.cfg), c.cfg['_repo_root'])}/planning/{a.round or '<round>'}/: start with /aidlc-planning")
    for d in every:
        c.round_file(d)
        names = [i for i in map(R.item, R.items(d)) if a.item in (None, i)]
        if a.item and not names:
            c.fail(f"{a.item} is not in the round {os.path.basename(d)}")
        for key, (_, _, shared) in R.STEPS.items():
            if a.step in (None, key):
                for i in [None] if shared else names:
                    c.step(key, i, R.path_of(d, key, i or "", c.cfg), d, a.step == key)
        if not a.step:
            c.late(d, today)
        grid += [f"\n| {os.path.basename(d)} | {' | '.join(R.STEPS)} |", "|---" * (len(R.STEPS) + 1) + "|"]
        grid += [f"| {i} | {' | '.join(R.progress(d, key, i, c.cfg) for key in R.STEPS)} |" for i in names]
    print(f"# Planning check ({', '.join(c.read) or 'nothing read'})\n")
    print("\n".join(c.found) or "No findings.")
    if grid:
        print("\n".join(grid))
    print(f"\nResult: {'FAIL' if c.fails else 'PASS'} ({c.fails} error(s), {c.warns} warning(s))")
    sys.exit(1 if c.fails else 0)


if __name__ == "__main__":
    main()
