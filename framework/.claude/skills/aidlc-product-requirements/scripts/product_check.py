#!/usr/bin/env python3
"""Check the product documents above the features: market research, PRD, epics and roadmap (Phase 1 Analyze, product level).

Usage: product_check.py [--root <initiative>] [--only research|prd|epics|roadmap]

Without --root it checks every initiative in aidlc/product/ and the roadmap. Formats: the references/ folder of
aidlc-market-research, aidlc-product-requirements, aidlc-epic-breakdown and aidlc-roadmap-priorities.
All:      FAIL on a missing or empty section, template text left in, a `Status:` that is neither Draft nor `Approved by
          <person> on <date>`, an ID used twice, an ID that nothing defines, a question or assumption with no owner.
Research: FAIL on a source with no link or no date read, a finding with no source, a company's own claim called a fact,
          high confidence on fewer than two sources, a market figure with no working. WARN on old or undated sources.
PRD:      FAIL on an objective with no metric, no number in its target or no date, a capability that serves no objective
          or cites no evidence, an objective no capability serves, a first release that names no capability.
Epics:    FAIL on an epic with no outcome, no `Done when` or no story, a Must capability no epic serves, a dependency
          that is unknown or circular, an order that leaves one out or breaks a dependency, a feature folder that does not
          exist, and a feature that cites an epic or story this file does not have, or that its epic does not name. WARN on an
          epic of one story or too many, a story that is too big, one that names a layer of the system, one its feature never cites.
Roadmap:  FAIL on a wrong score, a higher place than a better score with no reason, an epic placed before one it depends on.
Nothing to read is a FAIL. Exit 1 on any FAIL. A PASS is evidence for the Product Owner, never an approval (R4).
"""
import argparse, datetime, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_product as P, aidlc_specs as S  # shared readers

SECTIONS = {
    "research": ("research questions", "sources", "findings", "market size", "competitors", "assumptions", "not find", "recommendation"),
    "prd": ("problem", "users", "objectives", "capabilities", "first release", "out of scope", "constraints", "assumptions",
            "open questions"),
}
HOME = {"SRC": ("sources", ("research", "prd")), "MF": ("findings", ("research",)), "OBJ": ("objectives", ("prd",)),
        "CAP": ("capabilities", ("prd",)), "A": ("assumptions", ("research", "prd", "epics")),
        "OQ": ("open questions", ("prd", "epics"))}
KINDS = ("official", "research", "press", "vendor", "listing", "review", "interview", "internal")
DATED = ("official", "research", "press")       # the others are live pages or conversations: the date read is what counts
INTERESTED = ("vendor",)
BASIS = ("fact", "claim", "estimate", "inference")
PRIORITY = ("must", "should", "could")
OLD_DAYS = 730
IMPACT = (3, 2, 1, 0.5, 0.25)
CONFIDENCE = (100, 80, 50)
HORIZON = ("now", "next", "later")
MAX_STORIES = 8
AS_A = re.compile(r"(?i)^as an? .+ i want .+ so (that )?.+")
LAYER = re.compile(r"(?i)\b(back-?end|front-?end|database|schema|apis?|infrastructure|set-?up|refactor\w*|testing|integration layer|ui)\b")
TEMPLATE_TEXT = re.compile(r"(?<![\w<])<(?!/|https?:|(?:a|img|details|summary|table|tr|td|th|div|span|br|p|b|i|em|strong|code|sub|sup)\b)[A-Za-z][^<>@\n]*>")


def blank(v):
    return not v or v.strip().lower() in ("-", "—", "n/a", "none", "tbd", "?", "pending") or v.strip().startswith("<")


def number(v):
    try:
        return float(re.sub(r"[,\s_%x×]", "", v or ""))
    except ValueError:
        return None


def date(v):
    """A date from `2026-03-14`, `2026-03` or `2026`; None when it is none of these."""
    m = re.match(r"\s*(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?\s*$", v or "")
    try:
        return datetime.date(int(m.group(1)), int(m.group(2) or 1), int(m.group(3) or 1)) if m else None
    except ValueError:
        return None


def plain_numbers(v):
    """The numbers in a text that can be read only one way: no `42.000`, `1.2M` or `30 million`. [] when any cannot."""
    if re.search(r"\d{1,3}(\.\d{3})+(?!\d)|\d\s*(k|m|bn|b|thousand|million|billion)\b", v, re.I):
        return []
    return [float(n.replace(",", "")) / (100 if pc else 1) for n, pc in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s*(%?)", v)]


def worked(v):
    """The product of a working such as `120,000 shops x 35% that sell online`; None when it is any other kind of sum."""
    parts = [plain_numbers(p) for p in re.split(r"\s+[xX*]\s+|\s*×\s*", v)]
    if len(parts) < 2 or any(len(p) != 1 for p in parts):
        return None
    out = 1
    for p in parts:
        out *= p[0]
    return out


class Check:
    def __init__(self, cfg):
        self.cfg, self.found, self.fails, self.warns, self.read = cfg, [], 0, 0, []

    def fail(self, msg):
        self.found.append(f"FAIL: {msg}")
        self.fails += 1

    def warn(self, msg):
        self.found.append(f"WARN: {msg}")
        self.warns += 1

    def note(self, msg):
        """What was not checked, and why. Not a fault, but never silent."""
        self.found.append(f"NOTE: {msg}")

    # ---- what every document has
    def document(self, path, sections=()):
        """The document's text after the checks all of them share, or "" when there is nothing to read."""
        rel, text = os.path.relpath(path, P.folder(self.cfg)), P.text_of(path)
        self.read.append(rel)
        if not text.strip():
            self.fail(f"{rel} is empty")
            return ""
        if P.state(path) == "unclear":
            self.fail(f"{rel}: write `Status: Draft`, or `Status: Approved by <person> on <YYYY-MM-DD>` once that person said so (R4)")
        for title in sections:
            part = S.section(text, title)
            if not part:
                self.fail(f"{rel}: no `## ` section on '{title}'")
            elif not "".join(part.splitlines()[1:]).strip():
                self.fail(f"{rel}: the section on '{title}' is empty; one line saying why is enough")
        left = TEMPLATE_TEXT.findall(text)
        if left:
            self.fail(f"{rel}: template text is still there: {', '.join(left[:3])}")
        return text

    def table(self, where, text, title, prefix, need=()):
        """Rows with a unique id, each with the cells in `need` filled in."""
        rows, seen = P.rows(text, title, prefix), set()
        for r in rows:
            i = P.first(r)
            if i in seen:
                self.fail(f"{where}: {i} is defined twice")
            seen.add(i)
            for col in need:
                if blank(r.get(col, "")):
                    self.fail(f"{where}: {i} has no {col}")
        return rows

    def ids_resolve(self, initiative, texts, only):
        """Every id a document cites is defined in this initiative, and in one place only."""
        known = {}
        for prefix, (title, homes) in HOME.items():
            at = {}
            for doc in homes:
                for r in P.rows(texts[doc], title, prefix):
                    at.setdefault(P.first(r), set()).add(P.DOCS[doc])
            for i, docs in at.items():
                if len(docs) > 1:
                    self.fail(f"{initiative}: {i} is defined in {' and '.join(sorted(docs))}; numbers run on across an initiative's files")
            known[prefix] = set(at)
        known["EP"] = {e["id"] for e in P.epics(os.path.join(P.folder(self.cfg), initiative))}
        for doc, text in texts.items():
            if only in (None, doc):
                for prefix, defined in known.items():
                    lost = [i for i in P.ids(prefix, text) if i not in defined]
                    if lost:
                        self.fail(f"{initiative}/{P.DOCS[doc]} cites {', '.join(lost)}, which nothing in {initiative}/ defines")

    def defined(self, d):
        """Every id the files of one initiative define."""
        texts = {k: P.text_of(os.path.join(d, f)) for k, f in P.DOCS.items()}
        return {P.first(r) for prefix, (title, homes) in HOME.items() for doc in homes for r in P.rows(texts[doc], title, prefix)}

    # ---- the four documents
    def research(self, name, text):
        where = f"{name}/market-research.md"
        sources = {}
        for r in self.table(where, text, "sources", "SRC", ("source", "link")):
            i, kind = P.first(r), r.get("kind", "").strip().lower()
            sources[i] = kind
            if kind not in KINDS:
                self.fail(f"{where}: {i} kind '{kind}' is not one of {', '.join(KINDS)}")
            read, published = date(r.get("read")), date(r.get("published"))
            if not re.match(r"\s*\d{4}-\d{2}-\d{2}\s*$", r.get("read", "")) or not read:
                self.fail(f"{where}: {i} has no date read (YYYY-MM-DD)")
            if not published and kind in DATED:
                self.warn(f"{where}: {i} has no publication date, so nobody can tell how old it is")
            elif published and read and (read - published).days > OLD_DAYS:
                self.warn(f"{where}: {i} was over two years old when it was read ({r['published'].strip()})")
            if kind not in ("interview", "internal") and not re.search(r"https?://\S+|\S+/\S+|\.\w{2,4}\b", r.get("link", "")):
                self.fail(f"{where}: {i} needs the address or file it was read from")
        findings = self.table(where, text, "findings", "MF", ("finding", "so what"))
        if not findings:
            self.fail(f"{where}: no finding (MF-n) can be read, so there is nothing to decide on")
        for r in findings:
            i, basis, sure = P.first(r), r.get("basis", "").strip().lower(), r.get("confidence", "").strip().lower()
            cited = P.ids("SRC", r.get("sources", ""))
            if basis not in BASIS:
                self.fail(f"{where}: {i} basis '{basis}' is not one of {', '.join(BASIS)}")
            if not cited and not (basis in ("inference", "estimate") and [m for m in P.ids("MF", " ".join(r.values())) if m != i]):
                self.fail(f"{where}: {i} cites no source; what nobody published or said is an assumption (A-n)")
            if basis == "fact" and cited and all(sources.get(c) in INTERESTED for c in cited):
                self.fail(f"{where}: {i} rests only on what a company says about itself: call it a claim, or find someone independent")
            if sure not in ("high", "medium", "low"):
                self.fail(f"{where}: {i} confidence '{sure}' is not high, medium or low")
            elif sure == "high" and (len(cited) < 2 or basis != "fact"):
                self.fail(f"{where}: {i} is called high confidence; that takes a fact from two sources or more")
        for r in P.rows(text, "market size"):
            if blank(r.get("how it is worked out", "")) or not re.search(r"\b(SRC|MF|A)-\d+", r.get("based on", "")):
                self.fail(f"{where}: market figure '{P.first(r)}' needs its working and the SRC-n, MF-n or A-n it is based on")
            elif (says := worked(r["how it is worked out"])) and (value := plain_numbers(r.get("value", ""))) and len(value) == 1 \
                    and abs(value[0] - says) > 0.1 * says:
                self.warn(f"{where}: market figure '{P.first(r)}' says {value[0]:,.0f}, but its working comes to {says:,.0f}")
        rivals = P.rows(text, "competitors")
        if not rivals:
            self.fail(f"{where}: no competitor or alternative; what people do today, by hand or not at all, is one")
        for r in rivals:
            if not re.search(r"\b(SRC|MF|A)-\d+", r.get("based on", "")):
                self.fail(f"{where}: '{P.first(r)}' is described with no source")
        self.table(where, text, "assumptions", "A", ("cheapest test", "owner"))
        advice = S.section(text, "recommendation")
        if advice and not (re.search(r"(?im)^[*\s]*Proposal:[*\s]*(go|no-go|learn more)\b", advice) and P.ids("MF", advice)):
            self.fail(f"{where}: the recommendation starts `Proposal: go`, `no-go` or `learn more`, and cites the findings (MF-n) behind it")

    def prd(self, name, text):
        where = f"{name}/prd.md"
        goals = self.table(where, text, "objectives", "OBJ", ("outcome", "metric", "baseline", "target", "by when"))
        if not goals:
            self.fail(f"{where}: no objective (OBJ-n) can be read, so no capability can be judged")
        for r in goals:
            if not blank(r.get("target", "")) and not re.search(r"\d", r["target"]):
                self.fail(f"{where}: {P.first(r)} target '{r['target']}' has no number, so nobody can say it was met")
            if not blank(r.get("by when", "")) and not re.search(r"\d{4}", r["by when"]):
                self.fail(f"{where}: {P.first(r)} by when '{r['by when']}' is not a date (2027-06, Q2 2027)")
            if not blank(r.get("baseline", "")) and not re.search(r"\d", r["baseline"]):
                self.warn(f"{where}: {P.first(r)} has no measured baseline; measure it before the first release, or the change cannot be shown")
        users = [P.first(r).lower() for r in P.rows(text, "users")]
        if not users:
            self.fail(f"{where}: no user can be read in the Users table")
        caps = self.table(where, text, "capabilities", "CAP", ("capability", "for", "evidence"))
        if not caps:
            self.fail(f"{where}: no capability (CAP-n) can be read")
        served = set()
        for r in caps:
            i, aims, why = P.first(r), P.ids("OBJ", r.get("serves", "")), r.get("evidence", "")
            served |= set(aims)
            if not blank(why) and not re.search(r"\b[A-Z]+-\d+", why):
                self.fail(f"{where}: {i} evidence '{why}' cites nothing (MF-n, SRC-nn, A-n, or 003/FB-002)")
            if not aims:
                self.fail(f"{where}: {i} serves no objective; give it one, or move it out of scope")
            if r.get("priority", "").strip().lower() not in PRIORITY:
                self.fail(f"{where}: {i} priority '{r.get('priority', '')}' is not Must, Should or Could")
            elif r["priority"].strip().lower() == "must" and P.ids("A", why) and not re.search(r"\b(?!A-)[A-Z]{2,}-\d+", why):
                self.warn(f"{where}: {i} is a Must that rests only on an assumption; test {', '.join(P.ids('A', why))} before building it")
            whom = r.get("for", "").lower()
            if users and whom and not re.search(r"\b(all|every\w*)\b", whom) and not any(u in whom or whom in u for u in users):
                self.warn(f"{where}: {i} is for '{r['for']}', who is not in the Users table")
        for r in goals:
            if P.first(r) not in served:
                self.fail(f"{where}: no capability serves {P.first(r)}")
        if len(caps) > 3 and all(r.get("priority", "").strip().lower() == "must" for r in caps):
            self.warn(f"{where}: every capability is a Must, so nothing is; which one would you ship without?")
        slice_ = S.section(text, "first release")
        if slice_ and not P.ids("CAP", slice_):
            self.fail(f"{where}: the first release names no capability (CAP-n)")
        self.table(where, text, "assumptions", "A", ("risk if wrong", "cheapest test", "owner"))
        self.table(where, text, "open questions", "OQ", ("question", "owner"))

    def epics(self, name, text, prd):
        here = os.path.join(P.folder(self.cfg), name)
        where, found = f"{name}/epics.md", P.epics(here)
        if not found:
            self.fail(f"{where}: no epic can be read (a heading `## EP-1: name`)")
            return
        listed = [e["id"] for e in found]
        for i in sorted({i for i in listed if listed.count(i) > 1}):
            self.fail(f"{where}: {i} is defined twice")
        caps = {P.first(r): r.get("priority", "").strip().lower() for r in P.rows(prd, "capabilities", "CAP")}
        source = (re.search(r"(?m)^From:[ \t]*(\S.*)$", text) or [None, ""])[1]
        if not source or source.startswith("<"):
            self.fail(f"{where}: no `From:` line; write prd.md, or the request itself in one or two sentences")
        elif not caps and re.match(r"`?(\S*/)?prd\.md", source):
            self.fail(f"{where}: comes from prd.md, but no capability (CAP-n) can be read there")
        elif not caps:
            self.note(f"{where}: skipped: there is no PRD, so nothing here says whether the epics cover the whole request; read them against it")
        folders = {os.path.basename(f): f for f in S.feature_folders(aidlc_config.specs_root(self.cfg))}
        for e in found:
            i = e["id"]
            for key, label in (("outcome", "Outcome"), ("done", "Done when"), ("depends", "Depends on"), ("feature", "Feature")):
                if not e[key] or e[key].startswith("<"):
                    self.fail(f"{where}: {i} has no **{label}:**")
            if e["priority"].lower() not in PRIORITY:
                self.fail(f"{where}: {i} priority '{e['priority']}' is not Must, Should or Could")
            if caps and not e["serves"]:
                self.fail(f"{where}: {i} serves no capability (CAP-n)")
            if LAYER.search(e["title"]):
                self.warn(f"{where}: {i} '{e['title']}' names a layer or an activity; an epic is something a user can do when it is finished")
            for f in e["features"]:
                if f not in folders:
                    self.fail(f"{where}: {i} points at the feature {f}, which has no folder")
            if not e["stories"]:
                self.fail(f"{where}: {i} has no story ({i}.1, {i}.2, ... in a table)")
            elif len(e["stories"]) == 1:
                self.warn(f"{where}: {i} has one story: make it part of another epic, or build it as a small change")
            if len(e["stories"]) > MAX_STORIES:
                self.warn(f"{where}: {i} has {len(e['stories'])} stories; over {MAX_STORIES}, split the epic")
            told, seen = set(), set()
            for s in e["stories"]:
                sid = P.first(s)
                told |= set(P.ids("CAP", s.get("serves", "")))
                if not sid.startswith(i + "."):
                    self.fail(f"{where}: {sid} is listed under {i}")
                if sid in seen:
                    self.fail(f"{where}: {sid} is defined twice")
                seen.add(sid)
                for col in ("story", "shown by"):
                    if blank(s.get(col, "")):
                        self.fail(f"{where}: {sid} has no {col}")
                told_as = s.get("story", "").strip()
                if told_as and not AS_A.match(told_as) and (told_as.isascii() or LAYER.search(told_as)):
                    self.warn(f"{where}: {sid} does not say who wants it and why (As a ..., I want ... so that ...)"
                              + (", and it names a layer of the system" if LAYER.search(told_as) else ""))
                if s.get("priority", "").strip().lower() not in PRIORITY:
                    self.fail(f"{where}: {sid} priority '{s.get('priority', '')}' is not Must, Should or Could")
                size = s.get("size", "").strip().upper()
                if size not in ("S", "M", "L"):
                    self.fail(f"{where}: {sid} size '{s.get('size', '')}' is not S, M or L")
                elif size == "L":
                    self.warn(f"{where}: {sid} is L; split it before its feature starts")
            quiet = [c for c in e["serves"] if caps and c not in told]
            if e["stories"] and quiet:
                self.warn(f"{where}: {i} serves {', '.join(quiet)}, but none of its stories does")
        covered = {c for e in found for c in e["serves"]}
        for c, priority in caps.items():
            if c not in covered:
                (self.fail if priority == "must" else self.warn)(f"{where}: no epic serves {c} ({priority or 'no priority'})")
        needs = {e["id"]: P.ids("EP", e["depends"]) for e in found}
        for i in needs:
            path, todo = set(), list(needs[i])
            while todo:
                n = todo.pop()
                if n not in path:
                    path.add(n)
                    todo += needs.get(n, [])
            if i in path:
                self.fail(f"{where}: {i} depends on itself through {', '.join(sorted(path))}; one of them has to be split")
        turn = P.order(here)
        if len(found) > 1:
            left = [i for i in dict.fromkeys(listed) if i not in turn]
            if left:
                self.fail(f"{where}: {', '.join(left)} not in the numbered list under `## Order` (1. EP-2: why it comes first)")
            for i in turn:
                early = [n for n in needs.get(i, []) if n in turn and turn.index(n) > turn.index(i)]
                if early and i not in needs.get(early[0], []):
                    self.fail(f"{where}: {i} comes before {', '.join(early)} in the order, and depends on it")
        self.table(where, text, "assumptions", "A", ("assumption", "cheapest test", "owner"))
        self.table(where, text, "open questions", "OQ", ("question", "owner"))
        self.handed_over(name, where, found, folders)

    def handed_over(self, name, where, found, folders):
        """Each epic and the feature it became still name each other, story by story."""
        known = {e["id"] for e in found} | {P.first(s) for e in found for s in e["stories"]}
        named = [f for e in found for f in e["features"]]
        for f, path in folders.items():
            cites = P.cited(path, name, named)
            lost = sorted(cites - known)
            if lost:
                self.fail(f"{where}: the feature {f} cites {', '.join(lost)}, which is not here")
            for i in sorted({c.split(".")[0] for c in cites if f not in named} & known):
                if re.search(rf"(?m)^From:.*\b{re.escape(name)}/{i}\b", S.read(os.path.join(path, "inception", "intent.md"))):
                    self.fail(f"{where}: the feature {f} was started from {i}, but its **Feature:** field does not say so")
            mine = [e for e in found if f in e["features"]]
            if len(mine) > 1:
                self.warn(f"{where}: {', '.join(e['id'] for e in mine)} point at one feature, {f}; an epic is one feature")
            if mine and S.stories(path):
                quiet = [P.first(s) for e in mine for s in e["stories"] if len(e["features"]) == 1 and P.first(s) not in cites]
                if quiet:
                    self.warn(f"{where}: the feature {f} never cites {', '.join(quiet)}; trace a story to it, or say in Out of scope why it was dropped")

    def roadmap(self):
        path = os.path.join(P.folder(self.cfg), "roadmap.md")
        if not self.document(path):
            return
        rows = P.roadmap(self.cfg)
        if not re.search(r"(?m)^Reach:[ \t]*[^<\s]", P.text_of(path)):
            self.fail("roadmap.md: no `Reach:` line; every row counts the same thing (Reach: orders per quarter), or the scores cannot be compared")
        if not rows:
            self.fail("roadmap.md: no ranked item can be read (a table whose first column is the rank)")
        known = {f"{os.path.basename(d)}/{e['id']}": e for d in P.initiatives(self.cfg) for e in P.epics(d)}
        defined = {os.path.basename(d): self.defined(d) for d in P.initiatives(self.cfg)}
        backlog = S.read(os.path.join(self.cfg["_repo_root"], "docs", "aidlc", "improvement-backlog.md"))
        place, last = {}, None
        for at, r in enumerate(rows, 1):
            item, where = r.get("item", "").strip("` "), f"roadmap.md: {r.get('rank', '?')} {r.get('item', '').strip('` ')}"
            if number(r.get("rank")) != at:
                self.fail(f"{where}: ranks run 1, 2, 3 from the top; this row is number {at}")
            if item in place:
                self.fail(f"{where}: is on the roadmap twice")
            if item.startswith("backlog:"):
                if item[8:].strip().lower() not in backlog.lower() or not item[8:].strip():
                    self.fail(f"{where}: is not a row of docs/aidlc/improvement-backlog.md")
            elif item not in known:
                self.fail(f"{where}: is neither <initiative>/EP-n nor `backlog: <item>`")
            else:
                home = item.split("/")[0]
                cites = [(home, i) for p in HOME for i in P.ids(p, r.get("evidence", ""))] + \
                    [c for c in re.findall(r"([\w-]+)/((?:%s)-\d+)\b" % "|".join(HOME), r.get("evidence", "")) if c[0] in defined]
                lost = [f"{d}/{i}" for d, i in cites if i not in defined[d]]
                if lost:
                    self.fail(f"{where}: evidence {', '.join(lost)} is not defined there")
            horizon = r.get("horizon", "").strip().lower()
            if horizon not in HORIZON:
                self.fail(f"{where}: horizon '{horizon}' is not now, next or later")
            place[item] = (HORIZON.index(horizon) if horizon in HORIZON else 0, at)
            reach, impact, sure, effort = (number(r.get(k)) for k in ("reach", "impact", "confidence", "effort"))
            if impact not in IMPACT:
                self.fail(f"{where}: impact '{r.get('impact', '')}' is not one of {', '.join(f'{x:g}' for x in IMPACT)}")
            if sure not in CONFIDENCE:
                self.fail(f"{where}: confidence '{r.get('confidence', '')}' is not 100%, 80% or 50%")
            elif sure > 50 and blank(r.get("evidence", "")):
                self.fail(f"{where}: confidence {sure:g}% with no evidence; without any it is 50%")
            if reach is None or not effort or effort < 0:
                self.fail(f"{where}: reach and effort must be numbers, and effort more than 0")
            if None in (reach, impact, sure) or not effort or effort < 0:
                continue
            score, said = reach * impact * sure / 100 / effort, number(r.get("score"))
            if said is None or abs(said - score) > max(0.05, score * 0.01):
                self.fail(f"{where}: the score is {score:.4g} (reach x impact x confidence / effort), not '{r.get('score', '')}'")
            if last is not None and score > last[0] and blank(last[1].get("why this place", "")):
                self.fail(f"roadmap.md: {last[1].get('item', '').strip('` ')} is placed above {item}, which scores higher; say why in `Why this place`")
            last = (score, r)
        for item, e in known.items():
            if item not in place:
                self.warn(f"roadmap.md: {item} is not on the roadmap")
                continue
            for dep in P.ids("EP", e["depends"]):
                other = f"{item.split('/')[0]}/{dep}"
                if other in place and place[other] > place[item]:
                    self.fail(f"roadmap.md: {item} comes before {other}, which it depends on")
        if sum(p[0] == 0 for p in place.values()) > 3:
            self.warn("roadmap.md: more than three items are 'now'; what is really being worked on?")

    def initiative(self, d, only):
        name = os.path.basename(d)
        texts = {k: P.text_of(os.path.join(d, f)) for k, f in P.DOCS.items()}
        for k, f in P.DOCS.items():
            path = os.path.join(d, f)
            if only not in (None, k):
                continue
            if not os.path.isfile(path):
                if only == k:
                    self.fail(f"{name}/{f} does not exist")
                continue
            if self.document(path, SECTIONS.get(k, ())):
                {"research": lambda t: self.research(name, t), "prd": lambda t: self.prd(name, t),
                 "epics": lambda t: self.epics(name, t, texts["prd"])}[k](texts[k])
        self.ids_resolve(name, texts, only)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", help="one initiative: its folder name in aidlc/product/, or a path")
    ap.add_argument("--only", choices=[*P.DOCS, "roadmap"], help="one document (default: every one that exists)")
    a = ap.parse_args()
    c = Check(aidlc_config.load())
    root = P.folder(c.cfg)
    dirs = P.initiatives(c.cfg)
    if a.root:
        d = os.path.normpath(a.root if os.path.isdir(a.root) else os.path.join(root, a.root))
        dirs = [x for x in dirs if os.path.realpath(x) == os.path.realpath(d)]
        if not dirs and a.only != "roadmap":
            c.fail(f"no market-research.md, prd.md or epics.md in {os.path.relpath(d, c.cfg['_repo_root'])}")
    if a.only != "roadmap":
        for d in dirs:
            c.initiative(d, a.only)
    if a.only == "roadmap" or not a.only and not a.root and os.path.isfile(os.path.join(root, "roadmap.md")):
        if os.path.isfile(os.path.join(root, "roadmap.md")):
            c.roadmap()
        else:
            c.fail("roadmap.md does not exist")
    if not c.read and not c.fails:
        c.fail(f"nothing to check in {os.path.relpath(root, c.cfg['_repo_root'])}: start with /aidlc-product")
    print(f"# Product check ({', '.join(c.read) or 'nothing read'})\n")
    print("\n".join(c.found) or "No findings.")
    print(f"\nResult: {'FAIL' if c.fails else 'PASS'} ({c.fails} error(s), {c.warns} warning(s))")
    sys.exit(1 if c.fails else 0)


if __name__ == "__main__":
    main()
