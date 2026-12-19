#!/usr/bin/env python3
"""Shared readers for the Phase 5 (Curate) checkers: time helpers, defects across
features, the learned-rules library and the curate folder.

Not a command. Imported by log_scan.py, incident_triage.py, pir_check.py, rule_eval.py, learn_metrics.py,
instruction_check.py, doc_drift.py, debt_scan.py and curate_dashboard.py. Standard library only.

Settings come from `[curate]` in aidlc/config.toml (defaults here):
  dir = "aidlc/curate"            baseline, triage drafts, the dashboard, instruction reviews
  instruction_review_days = 90    how old the last instruction-file review may be
  correction_review_days = 180    a learned correction older than this is re-checked
"""
import datetime, glob, json, os, re

import aidlc_config, aidlc_specs as S

DEFAULTS = {"dir": "aidlc/curate", "instruction_review_days": 90, "correction_review_days": 180}
LEARNED = ".claude/skills/aidlc-code-review/references/learned-rules.md"
EVALS = ".claude/skills/aidlc-code-review/evals"


def settings(cfg):
    out = dict(DEFAULTS)
    out.update((cfg or {}).get("curate", {}) or {})
    return out


def curate_dir(cfg, *parts):
    return os.path.join(cfg.get("_repo_root", "."), settings(cfg)["dir"], *parts)


# --- time ---------------------------------------------------------------------------------------


def iso(dt):
    return dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def parse_when(s):
    """'2026-12-17T10:00', '2026-12-17 10:00' or 'now' -> aware datetime (UTC when no zone)."""
    if s in (None, "", "now"):
        return datetime.datetime.now(datetime.timezone.utc)
    d = datetime.datetime.fromisoformat(s.replace(" ", "T").replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=datetime.timezone.utc)


def parse_span(s):
    m = re.fullmatch(r"(\d+)\s*([mhd])", s or "")
    if not m:
        raise ValueError(f"'{s}' is not a span like 30m, 24h or 7d")
    return datetime.timedelta(**{{"m": "minutes", "h": "hours", "d": "days"}[m.group(2)]: int(m.group(1))})


def frame(stack):
    """The first src/ frame of a stack, as file:line only: never the message, which may carry data."""
    m = re.search(r"(src/[\w./-]+\.tsx?):(\d+)", stack or "")
    return f"{m.group(1)}:{m.group(2)}" if m else "?"


# --- features, defects, flags --------------------------------------------------------------------

def features(cfg):
    return S.feature_folders(aidlc_config.specs_root(cfg))


def all_defects(cfg):
    out = []
    for F in features(cfg):
        for d in S.defects(F):
            t = S.read(d["file"])
            field = lambda n: (re.search(rf"(?mi)^{n}:\s*(.+)", t) or [None, ""])[1].strip()
            env = re.search(r"(?i)Environment:\s*([^|\n]+)", t)
            date = re.search(r"(?i)\bDate:\s*(\d{4}-\d{2}-\d{2})", t)
            d.update({"feature": os.path.basename(F), "class": field("Defect class").lower().strip("-").strip(),
                      "env": env.group(1).strip().lower() if env else "", "date": date.group(1) if date else "",
                      "escaped": bool(re.search(r"(?i)^Escaped:\s*yes", t, re.M)) or
                                 bool(env and re.search(r"(?i)\b(production|main|user)\b", env.group(1)))})
            out.append(d)
    return out


def learned_rules(repo):
    """[{id, rule, class, source, added, status, enforced, applies, pattern}] from the review agent's learned-rules
    library. status: proposed | active | retired. applies: globs, `!glob` excludes."""
    out = []
    for r in S.table_rows(S.read(os.path.join(repo, LEARNED)), r"^LR-\d+$"):
        pat = r.get("pattern", "").strip()
        out.append({"id": r.get("id", ""), "rule": r.get("rule", ""), "class": r.get("class", "").strip().lower(),
                    "source": r.get("source", ""), "added": r.get("added", "").strip(),
                    "status": r.get("status", "active").strip().lower(),
                    "enforced": r.get("enforced by", r.get("enforced", "")).strip().lower(),
                    "applies": [g.strip("`") for g in r.get("applies to", "").split() if g.strip("`") not in ("", "-")],
                    "pattern": pat[1:-1] if pat.startswith("`") and pat.endswith("`") else ("" if pat in ("-", "") else pat)})
    return out


def glob_match(path, pat):
    """fnmatch with `**` spanning folders and `**/` also matching no folder."""
    rx = re.escape(pat).replace(r"\*\*/", "(?:.*/)?").replace(r"\*\*", ".*").replace(r"\*", "[^/]*").replace(r"\?", "[^/]")
    return re.fullmatch(rx, path) is not None


def applies(path, globs):
    inc = [g for g in globs if not g.startswith("!")]
    exc = [g[1:] for g in globs if g.startswith("!")]
    return (not inc or any(glob_match(path, g) for g in inc)) and not any(glob_match(path, g) for g in exc)


def postmortems(cfg):
    out = []
    for F in features(cfg):
        for p in sorted(glob.glob(os.path.join(F, "operations", "postmortems", "PM-*.md"))):
            out.append((F, p))
    return out
