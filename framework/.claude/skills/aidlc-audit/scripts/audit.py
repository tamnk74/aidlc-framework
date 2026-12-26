#!/usr/bin/env python3
"""Audit the AI-DLC framework itself: what each skill run cost, how it went, and what to improve.

Usage:
  audit.py collect [--transcripts DIR ...]      # read Claude Code transcripts into aidlc/audit/*.csv
  audit.py report [--root NNN] [--since DATE] [--out FILE] [--format md|json] [--check]
  audit.py review                               # start aidlc/audit/reviews/AR-<date>.md from the report
  audit.py review --check FILE                  # actions need an owner, done actions a place they landed

What it measures, and from where:
- Runs: one row per AI-DLC skill or /aidlc command run, read from Claude Code's session transcripts
  (~/.claude/projects/<project>/*.jsonl). A run starts when a person types an AI-DLC command or the model
  calls an AI-DLC skill, and ends at the next one, at an idle gap (audit.idle_minutes) or at the end of the
  session. Subagents count towards the run that started them. A model that opens a skill's SKILL.md or runs its script
  without calling the skill has used it too: that is a run of kind "read", and it ends after READ_GAP tool calls in a
  row that touch nothing of AI-DLC, so the product work that follows is not counted with it. The status, doctor and gate
  scripts start no run. Sessions started in a worktree of the repository are read as well.
- Cost: Claude Code's own cost per model for the session (its cost-state record), split over the messages
  by token weight. No price list lives here, so it stays right when prices change. Sessions without a
  cost-state record have tokens but no cost: they show as unpriced, never as $0.00, and while there are any the
  AI-DLC share of the work is measured in output tokens instead.
- Outcomes: the spec folders, through aidlc_metrics.py (stories, test cases, tasks, gates, change requests).

Privacy: prompts, answers and arguments are never stored; only names, counts, times and the feature number.
Standard library only.
"""
import argparse, collections, csv, datetime, glob, json, os, re, statistics, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_develop, aidlc_metrics, aidlc_specs as S  # noqa: E402

AIDLC = re.compile(r"^(aidlc[a-z-]*|design-hub-[a-z-]+)$")
# Slash commands are entry points; the phase is the one they route to.
COMMAND_PHASE = {"aidlc-new": "1 Analyze", "aidlc-analyze": "1 Analyze", "aidlc-ideate": "2 Ideate",
                 "aidlc-develop": "3 Develop", "aidlc-fix": "3 Develop", "aidlc-launch": "4 Launch",
                 "aidlc-curate": "5 Curate", "aidlc-audit": "Framework"}
# Token weights relative to plain input, the shape of Anthropic's prices: they only split a cost that
# Claude Code already computed, so the absolute price never matters.
WEIGHT = {"input": 1.0, "cache_write_5m": 1.25, "cache_write_1h": 2.0, "cache_read": 0.1, "output": 5.0}
RUN_FIELDS = ["run", "session", "start", "end", "active_min", "kind", "name", "feature", "phase", "model",
              "api_calls", "input_tokens", "cache_write_tokens", "cache_read_tokens", "output_tokens",
              "cost_usd", "subagents", "tool_calls", "tool_errors", "user_turns", "files_changed", "turns_left_out"]
SESSION_FIELDS = ["session", "start", "end", "cost_usd", "aidlc_cost_usd", "framework_cost_usd", "output_tokens",
                  "aidlc_output_tokens", "framework_output_tokens", "runs"]
# Work on the framework itself is neither product work inside AI-DLC nor product work outside it (AR-5).
FRAMEWORK_PATHS = [".claude/", ".aidlc/", "aidlc/audit/", "aidlc/knowledge/", "aidlc/config.toml", "CLAUDE.md"]
# A turn whose tools touch none of these did other work, even inside a skill run (AR-1).
AIDLC_PATH = re.compile(r"aidlc/|aidlc-docs/|\.claude/(?:skills|commands|agents)/(?:aidlc|design-hub)|\.aidlc/|design-hub/")
# Running the tests is AI-DLC work too (test execution, release readiness, the bug-fix lane).
TEST_RUN = re.compile(r"scripts/smoke|smoke[-\w]*\.sh|playwright|npm (?:run )?test|test:e2e|vitest|results_tool|release_gate|predeploy_check")
# A prompt that names an AI-DLC ID is about AI-DLC work, whatever its tools touch.
AIDLC_ID = re.compile(r"\b(?:DEF-\d{4}|TC-\d{3}|US-\d{3}|NFR-\d{3}|FR-\d{3}|T-\d{3}|UOW-\d+|CR-\d{3}|AR-\d+|G[1-5])\b")
# Opening a skill's instructions, or running one of its scripts (not: editing them, or searching in them).
SKILL_DOC = re.compile(r"\.claude/skills/((?:aidlc|design-hub)-[a-z-]+)/SKILL\.md$")
SKILL_RUN = re.compile(r"\bpython3?(?:\.\d+)?\s+[\"']?[^\s\"';|&]*/((?:aidlc|design-hub)-[a-z-]+)/scripts/\w+\.py")
SKILL_CAT = re.compile(r"\b(?:cat|head|sed -n \S+)\s+[^;|&]*?/((?:aidlc|design-hub)-[a-z-]+)/SKILL\.md")
READ_GAP = 12
ACTIVE_GAP_MIN = 5  # a pause longer than this is not counted as active time
# Read-only status runs never wait for an answer, so the next prompt starts something else.
ONE_TURN = {"aidlc", "aidlc-workflow-status"}
HARNESS = ("<task-notification>", "<ide_opened_file>", "<ide_selection>", "<local-command-", "<system-reminder>",
           "This session is being continued", "[Request interrupted")


# ---------- collect ----------

def transcript_dir(root):
    """Claude Code keeps a project's sessions under ~/.claude/projects/<path with every symbol as '-'>."""
    return os.path.expanduser(os.path.join("~", ".claude", "projects", re.sub(r"[^A-Za-z0-9]", "-", root)))


def load(path):
    out = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def when(rec):
    try:
        return datetime.datetime.fromisoformat(rec["timestamp"].replace("Z", "+00:00"))
    except (KeyError, ValueError, AttributeError):
        return None


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return ""


def is_prompt(rec):
    """A user record a person typed (not a tool result, not a reminder the harness added)."""
    if rec.get("type") != "user" or rec.get("isSidechain") or rec.get("isMeta"):
        return False
    c = (rec.get("message") or {}).get("content")
    if isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
        return False
    t = text_of(c).strip()
    # Text the harness adds on the person's behalf is not a turn they took.
    return bool(t) and not t.startswith(HARNESS)


def weighted(u):
    cc = u.get("cache_creation") or {}
    w1h = cc.get("ephemeral_1h_input_tokens", 0)
    w5m = cc.get("ephemeral_5m_input_tokens", u.get("cache_creation_input_tokens", 0) - w1h)
    return (u.get("input_tokens", 0) * WEIGHT["input"] + w5m * WEIGHT["cache_write_5m"] + w1h * WEIGHT["cache_write_1h"]
            + u.get("cache_read_input_tokens", 0) * WEIGHT["cache_read"] + u.get("output_tokens", 0) * WEIGHT["output"])


def rates(records):
    """USD per weighted token, per model, from the session's last cost-state record."""
    cs = [r for r in records if r.get("type") == "cost-state"]
    if not cs:
        return {}
    out = {}
    for model, m in (cs[-1].get("modelUsage") or {}).items():
        w = weighted({"input_tokens": m.get("inputTokens", 0), "output_tokens": m.get("outputTokens", 0),
                      "cache_read_input_tokens": m.get("cacheReadInputTokens", 0),
                      "cache_creation_input_tokens": m.get("cacheCreationInputTokens", 0),
                      "cache_creation": {"ephemeral_1h_input_tokens": m.get("cacheCreationEphemeral1hInputTokens", 0),
                                         "ephemeral_5m_input_tokens": m.get("cacheCreationEphemeral5mInputTokens", 0)}})
        if w:
            out[model] = m.get("costUSD", 0) / w
    return out


def messages(records):
    """One entry per API message: a message split over several records carries the same id and usage."""
    by = {}
    for r in records:
        m = r.get("message") if r.get("type") == "assistant" else None
        if m and m.get("usage") and m.get("id"):
            by[m["id"]] = (r, m)
    return list(by.values())


def marker(rec):
    """(kind, name, args) when this record starts an AI-DLC run."""
    if rec.get("isSidechain"):
        return None
    if rec.get("type") == "user":
        t = text_of((rec.get("message") or {}).get("content"))
        m = re.search(r"<command-name>/?([^<]+)</command-name>", t)
        if m and AIDLC.match(m.group(1).strip()):
            a = re.search(r"<command-args>(.*?)</command-args>", t, re.S)
            return ("command", m.group(1).strip(), a.group(1) if a else "")
    if rec.get("type") == "assistant":
        for b in (rec.get("message") or {}).get("content") or []:
            if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "Skill":
                name = str((b.get("input") or {}).get("skill", "")).split(":")[-1]
                if AIDLC.match(name):
                    return ("skill", name, str((b.get("input") or {}).get("args", "")))
    return None


def quiet_marker(rec):
    """("read", name, args) when this record opens an AI-DLC skill's instructions or runs its script without the Skill tool."""
    if rec.get("type") != "assistant" or rec.get("isSidechain"):
        return None
    for b in (rec.get("message") or {}).get("content") or []:
        if not isinstance(b, dict) or b.get("type") != "tool_use":
            continue
        inp = b.get("input") or {}
        cmd = str(inp.get("command", "")) if b.get("name") == "Bash" else ""
        m = SKILL_DOC.search(str(inp.get("file_path", ""))) if b.get("name") == "Read" else SKILL_CAT.search(cmd) or SKILL_RUN.search(cmd)
        if m and m.group(1) not in ONE_TURN:
            root = re.search(r"--root\s+(\S+)", cmd)
            return "read", m.group(1), root.group(1) if root else ""
    return None


def blocks(rec):
    c = (rec.get("message") or {}).get("content")
    return [b for b in c if isinstance(b, dict)] if isinstance(c, list) else []


def touches(rec):
    """How many tool calls of this record had nothing to do with AI-DLC; -1 when one had. Running the tests does not count
    here: people and agents do that all day, in a lane or not."""
    ins = tool_inputs([rec])
    return -1 if any(AIDLC_PATH.search(i) for i in ins) else len(ins)


def skill_phases(cfg):
    """Skill name -> phase, read from the skill map (first row wins for a skill used in two phases)."""
    path = os.path.join(cfg["_repo_root"], cfg["framework"]["skills_dir"], "aidlc-workflow-status", "references", "skill-map.md")
    out = {}
    for line in S.read(path).splitlines():
        c = S.cells(line)
        if len(c) >= 3 and re.match(r"^\d|^After|^All", c[0]):
            for name in re.findall(r"\b((?:aidlc|design-hub)-[a-z-]+[a-z])\b", c[2]):
                out.setdefault(name, re.sub(r"\s*·.*", "", c[0]))
    return out


def feature_of(args, inputs, branches, features):
    """The feature a run served: its arguments, else the spec folder it used most, else its git branch.
    `features` maps a number to its folder slug ("003" -> "grpc-internal-calls")."""
    m = re.search(r"\b(\d{3})(?:-[a-z0-9-]+)?\b", args or "")
    if m and m.group(1) in features:
        return m.group(1)
    seen = collections.Counter(re.findall(r"specs/(\d{3})-", " ".join(inputs)))
    seen = {k: v for k, v in seen.items() if k in features}
    if seen:
        return max(seen, key=seen.get)
    for branch, _ in collections.Counter(b for b in branches if b).most_common():
        # The whole name first: branches and folders are numbered apart (branch feat/004-x can belong to folder 003-x).
        name = re.sub(r"^\d{3}-", "", branch.split("/")[-1])
        for nnn, slug in features.items():
            if slug and slug == name:
                return nnn
        for nnn in features:
            if re.search(rf"(?<!\d){nnn}-", branch):
                return nnn
        for nnn, slug in sorted(features.items(), key=lambda x: -len(x[1] or "")):
            if slug and f"-{slug}-" in f"-{name}-":
                return nnn
    return ""


def tool_inputs(recs):
    return [json.dumps(b.get("input") or {}) for r in recs for b in (r.get("message") or {}).get("content") or []
            if isinstance(b, dict) and b.get("type") == "tool_use"]


def trim(recs, min_share):
    """Keep the turns that served the run: the first one, plain conversation (answering the skill's
    questions), turns whose prompt names an AI-DLC ID, and turns where at least `min_share` of the tool
    calls touch AI-DLC files or run the tests. A share, not "any": other work often reads one AI-DLC
    file on the way. Returns (kept records, turns left out)."""
    turns, cur = [], []
    for r in recs:
        if cur and is_prompt(r):
            turns.append(cur); cur = []
        cur.append(r)
    if cur:
        turns.append(cur)
    kept, out = list(turns[0]), 0
    for t in turns[1:]:
        ins = tool_inputs(t)
        prompt = text_of((t[0].get("message") or {}).get("content"))
        hits = sum(bool(AIDLC_PATH.search(i) or TEST_RUN.search(i)) for i in ins)
        if not ins or AIDLC_ID.search(prompt) or hits / len(ins) >= min_share:
            kept += t
        else:
            out += 1
    return kept, out


def unseen(recs, seen):
    """The records no earlier session file holds. A forked or resumed session starts with a copy of the one it came from,
    so the same work would count once per copy. `seen` is filled along the way."""
    out, mine = [], set()
    for r in recs:
        if r.get("type") in ("user", "assistant"):
            key = (r.get("message") or {}).get("id") or (r.get("timestamp"), text_of((r.get("message") or {}).get("content"))[:200])
            if key in seen:
                continue
            mine.add(key)
        out.append(r)
    seen |= mine
    return out


def original_first(path):
    """Sort key: a file with a cost record before its copies without one, then the older file."""
    with open(path, "rb") as f:
        priced = any(b'"cost-state"' in line for line in f)
    return not priced, os.path.getmtime(path), path


def collect_session(path, cfg, phases, features, seen):
    whole = load(path)
    recs = unseen(whole, seen)
    copied = len(recs) < len(whole)      # its cost record then covers work that another session has already paid for
    session = os.path.basename(path)[:-6]
    rate = rates(recs)
    main = [r for r in recs if r.get("type") in ("user", "assistant") and not r.get("isSidechain") and when(r)]
    main.sort(key=when)
    idle = datetime.timedelta(minutes=float(cfg.get("audit", {}).get("idle_minutes", 60)))
    # 1. cut the main thread into runs
    phase_of = lambda name: phases.get(name) or COMMAND_PHASE.get(name, "Orchestration")
    runs, cur, last_t = [], None, None
    for r in main:
        t, mk = when(r), marker(r)
        quiet = None if mk else quiet_marker(r)
        # Inside a run that was called by name, opening another skill or running its checker is part of that run.
        if quiet and (not cur or (cur["kind"] == "read" and cur["name"] != quiet[1])):
            mk = quiet
        if cur and cur["kind"] == "read" and not mk:
            n = touches(r)
            cur["idle"] = 0 if n < 0 else cur["idle"] + n
            cur["useful"] = len(cur["recs"]) + 1 if n < 0 else cur["useful"]
            if cur["idle"] >= READ_GAP:
                runs.append(cur); cur = None
        # Build work lives outside aidlc/, so a Develop run ends when the branch changes instead of being trimmed.
        moved = cur and phase_of(cur["name"]) == "3 Develop" and r.get("gitBranch") and cur["branch"] \
            and r["gitBranch"] != cur["branch"]
        if cur and (mk or (last_t and t - last_t > idle) or moved or (cur["name"] in ONE_TURN and is_prompt(r))):
            runs.append(cur); cur = None
        if mk:
            cur = {"kind": mk[0], "name": mk[1], "args": mk[2], "recs": [], "branch": r.get("gitBranch"), "idle": 0, "useful": 1}
        if cur:
            cur["recs"].append(r)
        last_t = t
    if cur:
        runs.append(cur)
    for run in runs:
        run["left_out"] = 0
        if run["kind"] == "read":
            kept, rest = run["recs"][:run["useful"]], run["recs"][run["useful"]:]
            calls = {b.get("id") for r in kept for b in blocks(r) if b.get("type") == "tool_use"}
            run["recs"] = kept + [r for r in rest if any(b.get("type") == "tool_result" and b.get("tool_use_id") in calls for b in blocks(r))]
        if phase_of(run["name"]) != "3 Develop":
            run["recs"], run["left_out"] = trim(run["recs"], float(cfg.get("audit", {}).get("min_turn_share", 0.25)))
    # 2. subagents belong to the run whose Agent call started them
    tool_run = {}
    for i, run in enumerate(runs):
        for r in run["recs"]:
            for b in (r.get("message") or {}).get("content") or []:
                if isinstance(b, dict) and b.get("type") == "tool_use":
                    tool_run[b.get("id")] = i
    sub_msgs = collections.defaultdict(list)
    for meta in glob.glob(os.path.join(os.path.dirname(path), session, "subagents", "*.meta.json")):
        try:
            i = tool_run.get(json.load(open(meta)).get("toolUseId"))
        except ValueError:
            i = None
        if i is not None:
            sub_msgs[i].append(messages(load(meta[:-len(".meta.json")] + ".jsonl")))
    # 3. measure each run
    rows = []
    for i, run in enumerate(runs):
        msgs = messages(run["recs"]) + [m for sub in sub_msgs[i] for m in sub]
        tok = collections.Counter()
        cost, priced, models = 0.0, True, collections.Counter()
        for _, m in msgs:
            u = m["usage"]
            tok["in"] += u.get("input_tokens", 0); tok["cw"] += u.get("cache_creation_input_tokens", 0)
            tok["cr"] += u.get("cache_read_input_tokens", 0); tok["out"] += u.get("output_tokens", 0)
            models[m.get("model", "")] += u.get("output_tokens", 0)
            if m.get("model") in rate:
                cost += weighted(u) * rate[m["model"]]
            elif u.get("output_tokens"):
                priced = False
        tools, errors, files, inputs = 0, 0, set(), []
        for r in run["recs"]:
            for b in (r.get("message") or {}).get("content") or []:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "tool_use":
                    tools += 1
                    inp = b.get("input") or {}
                    inputs.append(json.dumps(inp))
                    if b.get("name") in ("Write", "Edit", "NotebookEdit") and inp.get("file_path"):
                        files.add(inp["file_path"])
                elif b.get("type") == "tool_result" and b.get("is_error"):
                    errors += 1
        times = [when(r) for r in run["recs"]]
        active = sum(min((b - a).total_seconds(), ACTIVE_GAP_MIN * 60) for a, b in zip(times, times[1:])) / 60
        name = run["name"]
        rows.append({
            "run": f"{session[:8]}-{i + 1}", "session": session,
            "start": times[0].isoformat(timespec="seconds"), "end": times[-1].isoformat(timespec="seconds"),
            "active_min": round(active, 1), "kind": run["kind"], "name": name,
            "feature": feature_of(run["args"], inputs, [r.get("gitBranch") for r in run["recs"]], features),
            "phase": phase_of(name),
            "model": models.most_common(1)[0][0] if models else "",
            "api_calls": len(msgs), "input_tokens": tok["in"], "cache_write_tokens": tok["cw"],
            "cache_read_tokens": tok["cr"], "output_tokens": tok["out"],
            "cost_usd": round(cost, 4) if rate and priced else "",
            "subagents": len(sub_msgs[i]), "tool_calls": tools, "tool_errors": errors,
            "user_turns": sum(is_prompt(r) for r in run["recs"][1:]), "files_changed": len(files),
            "turns_left_out": run["left_out"],
        })
    # 4. turns outside every run that worked on the framework itself (.claude/, aidlc tooling): their cost
    #    is left out of the AI-DLC share, so the share measures product work only
    in_run = {id(r) for run in runs for r in run["recs"]}
    fw = re.compile("|".join(re.escape(p) for p in cfg.get("audit", {}).get("framework_paths") or FRAMEWORK_PATHS))
    share = float(cfg.get("audit", {}).get("min_turn_share", 0.25))
    turns, cur = [], []
    for r in main:
        if id(r) in in_run:
            if cur:
                turns.append(cur); cur = []
            continue
        if cur and is_prompt(r):
            turns.append(cur); cur = []
        cur.append(r)
    if cur:
        turns.append(cur)
    framework, framework_out = 0.0, 0
    for t in turns:
        ins = tool_inputs(t)
        if ins and sum(bool(fw.search(i)) for i in ins) / len(ins) >= share:
            framework += sum(weighted(m["usage"]) * rate.get(m.get("model"), 0) for _, m in messages(t))
            framework_out += sum(m["usage"].get("output_tokens", 0) for _, m in messages(t))
    # 5. the session as a whole, so the AI-DLC share of all AI work is known
    total = sum(v.get("costUSD", 0) for v in ([r for r in recs if r.get("type") == "cost-state"][-1:] or [{}])[0].get("modelUsage", {}).values()) if rate else ""
    subs = [m for f in glob.glob(os.path.join(os.path.dirname(path), session, "subagents", "*.jsonl")) for m in messages(load(f))]
    if rate:
        # An open session's cost record lags its messages: never report less than the messages add up to.
        total = max(0 if copied else total, sum(weighted(m["usage"]) * rate.get(m.get("model"), 0) for _, m in messages(recs) + subs))
    stamps = [when(r) for r in main]
    sess = {"session": session, "start": stamps[0].isoformat(timespec="seconds") if stamps else "",
            "end": stamps[-1].isoformat(timespec="seconds") if stamps else "",
            "cost_usd": round(total, 4) if total != "" else "",
            "aidlc_cost_usd": round(sum(r["cost_usd"] or 0 for r in rows), 4) if rate else "",
            "framework_cost_usd": round(framework, 4) if rate else "",
            "output_tokens": sum(m["usage"].get("output_tokens", 0) for _, m in messages(recs) + subs),
            "aidlc_output_tokens": sum(r["output_tokens"] for r in rows), "framework_output_tokens": framework_out, "runs": len(rows)}
    return rows, sess


def read_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path, fields, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def audit_dir(cfg):
    return os.path.join(cfg["_repo_root"], cfg.get("audit", {}).get("dir", "aidlc/audit"))


def checkouts(root):
    """This folder and the other worktrees of the repository: a session started in one of them is this project's too."""
    listed = [ln[9:] for ln in aidlc_develop.git(root, "worktree", "list", "--porcelain").splitlines() if ln.startswith("worktree ")]
    return list(dict.fromkeys([root, *listed]))


def cmd_collect(cfg, a):
    own = cfg.get("audit", {}).get("transcripts_dir")
    dirs = [d for group in a.transcripts or [] for d in group] or ([own] if own else [transcript_dir(p) for p in checkouts(cfg["_repo_root"])])
    files = sorted({f for d in dirs for f in glob.glob(os.path.join(os.path.expanduser(d), "*.jsonl"))}, key=original_first)
    seen = set()
    if not files:
        sys.exit(f"no transcripts in {', '.join(dirs)} (pass --transcripts DIR)")
    phases = skill_phases(cfg)
    features = {os.path.basename(f)[:3]: os.path.basename(f)[4:] for f in S.feature_folders(aidlc_config.specs_root(cfg))}
    out = audit_dir(cfg)
    runs_path, sess_path = os.path.join(out, "runs.csv"), os.path.join(out, "sessions.csv")
    new_runs, new_sess = [], []
    for f in files:
        rows, sess = collect_session(f, cfg, phases, features, seen)
        new_runs += rows
        new_sess.append(sess)
    # Keep rows of sessions this machine no longer has (another person's laptop, cleaned-up transcripts).
    here = {s["session"] for s in new_sess}
    runs = [r for r in read_csv(runs_path) if r["session"] not in here] + new_runs
    sess = [s for s in read_csv(sess_path) if s["session"] not in here] + new_sess
    runs.sort(key=lambda r: r["start"]); sess.sort(key=lambda s: s["start"])
    write_csv(runs_path, RUN_FIELDS, runs)
    write_csv(sess_path, SESSION_FIELDS, sess)
    print(f"{len(files)} session(s) read, {len(new_runs)} AI-DLC run(s) found; "
          f"{len(runs)} run(s) in {os.path.relpath(runs_path, cfg['_repo_root'])}")


# ---------- report ----------

def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def money(v):
    return f"${v:,.2f}"


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def analyse(cfg, a):
    out = audit_dir(cfg)
    runs, sess = read_csv(os.path.join(out, "runs.csv")), read_csv(os.path.join(out, "sessions.csv"))
    if not runs and not sess:
        sys.exit("no audit data yet: run `audit.py collect` first")
    if a.since:
        runs = [r for r in runs if r["start"][:10] >= a.since]
        sess = [s for s in sess if s["start"][:10] >= a.since]
    root = aidlc_config.specs_root(cfg)
    feats = S.feature_folders(root)
    if a.root:
        F = S.resolve_feature(a.root, root)
        if not F:
            sys.exit(f"no feature folder for {a.root}")
        feats = [F]
        runs = [r for r in runs if r["feature"] == os.path.basename(F)[:3]]
    lim = {"budget_usd_per_feature": 0, "max_cost_per_run_usd": 0, "max_reruns": 3,
           "max_tool_error_rate": 0.10, "max_user_turns": 8, "min_aidlc_share": 0.5}
    lim.update(cfg.get("audit", {}))
    outcomes = {os.path.basename(F)[:3]: (os.path.basename(F), aidlc_metrics.measure(F, cfg["specs"]["gate_log"])) for F in feats}

    by_skill = collections.defaultdict(list)
    for r in runs:
        by_skill[r["name"]].append(r)
    skills = []
    for name, rs in sorted(by_skill.items(), key=lambda kv: -sum(num(r["cost_usd"]) for r in kv[1])):
        tools = sum(num(r["tool_calls"]) for r in rs)
        reads = sum(num(r["cache_read_tokens"]) for r in rs)
        inputs = reads + sum(num(r["input_tokens"]) + num(r["cache_write_tokens"]) for r in rs)
        per_feature = collections.Counter(r["feature"] for r in rs if r["feature"])
        skills.append({
            "name": name, "phase": rs[0]["phase"], "runs": len(rs), "cost": sum(num(r["cost_usd"]) for r in rs),
            "median_cost": statistics.median(priced) if (priced := [num(r["cost_usd"]) for r in rs if r["cost_usd"] != ""]) else None,
            "median_min": round(statistics.median(num(r["active_min"]) for r in rs), 1),
            "unpriced": sum(r["cost_usd"] == "" for r in rs),
            "output": sum(num(r["output_tokens"]) for r in rs),
            "user_turns": sum(num(r["user_turns"]) for r in rs) / len(rs),
            "error_rate": (sum(num(r["tool_errors"]) for r in rs) / tools) if tools else 0.0,
            "cache_hit": reads / inputs if inputs else 0.0,
            "reruns": {f: n for f, n in per_feature.items() if n > 1},
        })

    by_feature = collections.defaultdict(lambda: collections.defaultdict(float))
    for r in runs:
        f = r["feature"] or "-"
        by_feature[f][r["phase"]] += num(r["cost_usd"])
        by_feature[f]["_total"] += num(r["cost_usd"])
        by_feature[f]["_min"] += num(r["active_min"])
        by_feature[f]["_runs"] += 1
        by_feature[f]["_unpriced"] += r["cost_usd"] == ""

    total = sum(num(s["cost_usd"]) for s in sess)
    aidlc = sum(num(s["aidlc_cost_usd"]) for s in sess)
    framework = sum(num(s.get("framework_cost_usd")) for s in sess)
    product = total - framework  # the share counts product work only: framework work has no lane to skip
    unpriced = [s for s in sess if s["cost_usd"] == "" and num(s["output_tokens"])]
    inside, basis = (aidlc / product if product > 0 else None), "AI spend"
    known = [s for s in sess if s.get("aidlc_output_tokens") not in (None, "")]
    if unpriced and (len(known) == len(sess) or inside is None):   # part of the money is unknown: compare tokens. Not when
        # older rows have no token columns: then the money is what most sessions have in common.
        made = sum(num(s["output_tokens"]) - num(s["framework_output_tokens"]) for s in known)
        inside, basis = (sum(num(s["aidlc_output_tokens"]) for s in known) / made if made > 0 else None), "output tokens"
    findings = []

    def find(signal, evidence, kind, target):
        findings.append({"id": f"F-{len(findings) + 1}", "signal": signal, "evidence": evidence, "kind": kind, "target": target})

    for s in skills:
        if lim["max_cost_per_run_usd"] and (s["median_cost"] or 0) > num(lim["max_cost_per_run_usd"]):
            find("costly skill", f"{s['name']}: median {money(s['median_cost'])} a run over {s['runs']} runs "
                 f"(limit {money(num(lim['max_cost_per_run_usd']))})", "framework", f"{s['name']}/SKILL.md: load less context, split the step")
        for f, n in s["reruns"].items():
            if n >= int(lim["max_reruns"]):
                find("rework", f"{s['name']} ran {n} times on feature {f}", "framework",
                     f"{s['name']}: what did the first run miss? A question or a check to add")
        if s["error_rate"] > num(lim["max_tool_error_rate"]) and s["runs"] >= 2:
            find("tool errors", f"{s['name']}: {s['error_rate']:.0%} of tool calls failed", "framework",
                 f"{s['name']}: wrong script paths, flags or permissions in its instructions")
        if s["user_turns"] > num(lim["max_user_turns"]):
            find("back-and-forth", f"{s['name']}: {s['user_turns']:.1f} user turns a run", "framework",
                 f"{s['name']}: ask fewer, better questions up front, or offer defaults")
    for f, v in by_feature.items():
        if f != "-" and lim["budget_usd_per_feature"] and v["_total"] > num(lim["budget_usd_per_feature"]):
            find("over budget", f"feature {f}: {money(v['_total'])} (budget {money(num(lim['budget_usd_per_feature']))})",
                 "project", "the feature's scope or units; the costliest skills above")
    for f, (folder, m) in outcomes.items():
        g = m["gates"]
        if g["with_conditions"] or g["rejected"]:
            find("gate not clean", f"{folder}: {g['with_conditions']} gate(s) approved with conditions, {g['rejected']} rejected",
                 "framework", "the gate pack: a check that would have caught it before the meeting")
        if m["requirements"]["change_requests"]:
            find("spec changed after freeze", f"{folder}: {m['requirements']['change_requests']} change request(s)",
                 "framework", "aidlc-requirements-analysis question bank, or the G2 checks")
        tp = m["traceability"]["complete_pct"]
        if tp is not None and tp < 100 and g["furthest"] in ("G2", "G3", "G4", "G5"):
            find("trace gap after freeze", f"{folder}: traceability {tp}% after {g['furthest']}", "project",
                 "the missing links in aidlc_trace.py")
    if inside is not None and inside < num(lim["min_aidlc_share"]) and not a.root:
        find("work outside AI-DLC", f"{inside:.0%} of product {basis} ran inside AI-DLC skills or commands", "team",
             "lane_check.py for the commits it left in no lane; small changes and fixes go through /aidlc-fast and /aidlc-fix")
    for f, (folder, m) in outcomes.items():
        if m["gates"]["delegated"]:
            find("gate read by nobody", f"{folder}: {m['gates']['delegated']} gate(s) approved by delegation", "team",
                 "who reads what before the next gate, Tier 3 first")
        if m["build"]["done"] and not m["build"]["code_reviews_g3"]:
            find("no code review", f"{folder}: {m['build']['done']} task(s) done, no G3 recorded", "team", "/aidlc-gate G3 per change (R6)")
    return {"runs": runs, "sessions": sess, "skills": skills, "by_feature": by_feature, "outcomes": outcomes,
            "total": total, "aidlc": aidlc, "framework": framework, "product": product, "inside": inside, "basis": basis, "unpriced": len(unpriced), "findings": findings, "limits": lim}


def render(cfg, a, d):
    runs, out = d["runs"], []
    dates = sorted(r["start"][:10] for r in runs) or ["-"]
    out.append(f"# AI-DLC audit ({datetime.date.today().isoformat()})\n")
    out.append(f"Period {dates[0]} to {dates[-1]}" + (f", feature {a.root}" if a.root else "")
               + f". {len(d['sessions'])} session(s), {len(runs)} AI-DLC run(s). Data: `aidlc/audit/runs.csv`.\n")
    if not a.root:
        part = "" if d["inside"] is None else f"{d['inside']:.0%} of product {d['basis']}"
        cash = lambda x: "unpriced" if d["unpriced"] and not x else money(x)
        if d["total"]:
            out.append(f"All AI spend: **{money(d['total'])}**; on the framework itself: {cash(d['framework'])}; "
                       f"product work inside AI-DLC skills and commands: **{cash(d['aidlc'])}**{f' ({part})' if part else ''}.\n")
        elif part:
            out.append(f"Product work inside AI-DLC skills and commands: **{part}**.\n")
        if d["unpriced"]:
            out.append(f"{d['unpriced']} of {len(d['sessions'])} session(s) have no cost record, so what they cost is not known: any "
                       "amount here leaves them out, and " + ("the share is in output tokens.\n" if d["basis"] == "output tokens" else "the share leaves them out too.\n"))
    out.append("## 1. Spend by feature and phase\n")
    phases = sorted({r["phase"] for r in runs})
    rows = []
    for f, v in sorted(d["by_feature"].items()):
        total = money(v["_total"]) if v["_total"] or not v["_unpriced"] else "unpriced"
        rows.append([f, *[money(v[p]) if v[p] else "" for p in phases], total, f"{v['_min'] / 60:.1f}", int(v["_runs"])])
    out.append(table(["Feature", *phases, "Total", "Active h", "Runs"], rows) + "\n")
    blank = [r for r in runs if not r["feature"]]
    if runs:
        cost = sum(num(r["cost_usd"]) for r in runs)
        out.append(f"Runs without a feature: {len(blank)} of {len(runs)}"
                   + (f" ({sum(num(r['cost_usd']) for r in blank) / cost:.0%} of AI-DLC cost)" if cost else "")
                   + f". Turns left out of runs because they did other work: {sum(int(num(r.get('turns_left_out'))) for r in runs)}.\n")
    unpriced = sum(r["cost_usd"] == "" for r in runs)
    if unpriced:
        out.append(f"{unpriced} run(s) have tokens but no cost yet (their session has no cost record, for example "
                   "one still open): their cost cells are low or blank.\n")
    out.append("## 2. Per skill and command\n")
    out.append(table(["Skill / command", "Phase", "Runs", "Cost", "Median $/run", "Median min", "Output tokens",
                      "User turns/run", "Tool errors", "Cache hit", "Re-runs (feature×n)"],
                     [[s["name"], s["phase"], s["runs"], "unpriced" if s["unpriced"] == s["runs"] else money(s["cost"]) + (f" ({s['unpriced']} unpriced)" if s["unpriced"] else ""),
                       "" if s["median_cost"] is None else money(s["median_cost"]), s["median_min"],
                       f"{int(s['output']):,}", f"{s['user_turns']:.1f}", f"{s['error_rate']:.0%}", f"{s['cache_hit']:.0%}",
                       ", ".join(f"{f}×{n}" for f, n in s["reruns"].items())] for s in d["skills"]]) + "\n")
    out.append("## 3. What the spend produced\n")
    rows = []
    for f, (folder, m) in sorted(d["outcomes"].items()):
        cost = d["by_feature"].get(f, {}).get("_total", 0)
        per = lambda n: money(cost / n) if cost and n else ""
        rows.append([folder, money(cost) if cost else "", m["requirements"]["stories"], per(m["requirements"]["stories"]),
                     m["tests"]["cases"], per(m["tests"]["cases"]), f"{m['build']['done']}/{m['build']['tasks']}",
                     per(m["build"]["done"]), m["gates"]["furthest"],
                     f"{m['gates']['with_conditions']}/{m['gates']['rejected']}", m["requirements"]["change_requests"],
                     "" if m["traceability"]["complete_pct"] is None else f"{m['traceability']['complete_pct']}%"])
    out.append(table(["Feature", "Cost", "Stories", "$/story", "Test cases", "$/case", "Tasks done", "$/task",
                      "Gate", "Conditions/rejected", "CRs", "Trace"], rows) + "\n")
    top = sorted(runs, key=lambda r: (-num(r["cost_usd"]), -num(r["output_tokens"])))[:5]
    out.append("## 4. Costliest runs\n")
    out.append(table(["Run", "Date", "Skill / command", "Feature", "Cost", "Active min", "API calls", "Subagents", "Files"],
                     [[r["run"], r["start"][:10], r["name"], r["feature"], money(num(r["cost_usd"])) if r["cost_usd"] != "" else "unpriced", r["active_min"],
                       r["api_calls"], r["subagents"], r["files_changed"]] for r in top]) + "\n")
    out.append("## 5. Findings\n")
    if d["findings"]:
        out.append(table(["ID", "Signal", "Evidence", "Kind", "Where to look"],
                         [[f["id"], f["signal"], f["evidence"], f["kind"], f["target"]] for f in d["findings"]]) + "\n")
    else:
        out.append("None against the limits in `aidlc/config.toml` `[audit]`.\n")
    out.append("Findings are signals, not verdicts: the review (`audit.py review`) decides with the people "
               "which ones become actions. Costs split Claude Code's own session cost by token weight.")
    return "\n".join(out) + "\n"


def cmd_report(cfg, a):
    d = analyse(cfg, a)
    if a.format == "json":
        d = {**d, "by_feature": {k: dict(v) for k, v in d["by_feature"].items()},
             "outcomes": {k: v[1] for k, v in d["outcomes"].items()}}
        d.pop("runs"); d.pop("sessions")
        print(json.dumps(d, indent=2, default=str))
    else:
        text = render(cfg, a, d)
        if a.out:
            os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
            S.write(a.out, text)
            print(f"wrote {a.out}")
        else:
            print(text, end="")
    if a.check and any(f["signal"] in ("over budget", "costly skill") for f in d["findings"]):
        sys.exit(1)


# ---------- review ----------

def cmd_review(cfg, a):
    rdir = os.path.join(audit_dir(cfg), "reviews")
    if a.check:
        text = S.read(a.check)
        problems = []
        for line in S.section(text, "5. Actions").splitlines():
            c = S.cells(line)
            if len(c) >= 6 and re.match(r"^AR-\d+", c[0]):
                owner, landed, status = c[3], c[4], c[5].lower()
                if status in ("agreed", "done") and owner in ("", "-", "<name>"):
                    problems.append(f"{c[0]}: {status}, but has no owner")
                if status == "done" and (landed in ("", "-") or "<" in landed):
                    problems.append(f"{c[0]}: done, but names nowhere it landed")
        print("\n".join(problems) or "review actions OK")
        sys.exit(1 if problems else 0)
    path = os.path.join(rdir, f"AR-{datetime.date.today().isoformat()}.md")
    if os.path.exists(path):
        sys.exit(f"{os.path.relpath(path, cfg['_repo_root'])} exists: edit it, or remove it first")
    d = analyse(cfg, a)
    report = render(cfg, a, d)
    prev = sorted(glob.glob(os.path.join(rdir, "AR-*.md")))
    held = ""
    if prev:
        rows = [l for l in S.section(S.read(prev[-1]), "5. Actions").splitlines() if re.match(r"^\|\s*AR-\d+", l)]
        held = f"From {os.path.basename(prev[-1])}:\n\n| Action | Held? (yes / no / partly, with evidence) |\n|---|---|\n" \
               + "\n".join(f"| {S.cells(l)[0]}: {S.cells(l)[1]} | |" for l in rows)
    tpl = S.read(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references", "review-template.md"))
    findings = "\n".join(f"| {f['id']} | {f['signal']}: {f['evidence']} | {f['kind']} | |" for f in d["findings"]) or "| - | no findings | | |"
    text = (tpl.replace("{date}", datetime.date.today().isoformat())
               .replace("{report}", report.split("\n", 1)[1].strip().replace("\n## ", "\n### "))
               .replace("{findings}", findings)
               .replace("{previous}", held or "First review: nothing to follow up."))
    os.makedirs(rdir, exist_ok=True)
    S.write(path, text)
    print(f"wrote {os.path.relpath(path, cfg['_repo_root'])}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("collect"); c.add_argument("--transcripts", nargs="*", action="append", help="folders of *.jsonl session files")
    r = sp.add_parser("report")
    r.add_argument("--root", help="one feature: folder, number (003) or name")
    r.add_argument("--since", help="only runs from this date (YYYY-MM-DD)")
    r.add_argument("--out"); r.add_argument("--format", default="md", choices=["md", "json"])
    r.add_argument("--check", action="store_true", help="exit 1 on a budget finding")
    v = sp.add_parser("review"); v.add_argument("--check", metavar="FILE"); v.add_argument("--since"); v.add_argument("--root")
    a = ap.parse_args()
    cfg = aidlc_config.load()
    {"collect": cmd_collect, "report": cmd_report, "review": cmd_review}[a.cmd](cfg, a)


if __name__ == "__main__":
    main()
