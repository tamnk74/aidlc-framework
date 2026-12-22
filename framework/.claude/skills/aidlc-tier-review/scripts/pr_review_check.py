#!/usr/bin/env python3
"""Read the G3 approval from the GitHub pull request: did a person who did not write the change approve the code as it is now?

Usage: pr_review_check.py [--pr 42] [--base main] [--repo .]

Used when [review] source = "pull_request" in aidlc/config.toml (gate G3 runs it). Without --pr it takes the pull request of
the current branch. It asks GitHub through the `gh` command line (installed and signed in), and only reads.

An approval counts when all of these hold:
  - it is that reviewer's latest verdict, and the reviewer has write access to the repository;
  - the reviewer is a person, not a bot, and neither opened the pull request nor is an author or co-author of a commit in it (R6);
  - no code changed after it: later commits may touch only the specs folder (the gate row, the review record).
FAIL: GitHub cannot be read; the pull request is closed, a draft, or aimed at another branch; the checkout is not what was
      pushed; someone's latest verdict asks for changes; no approval counts.
WARN: the base branch is not protected on GitHub; an author or co-author who is not tied to a GitHub account.
Exit 1 on any FAIL. Evidence for Gate G3; the approver's name goes in the gate log only on their word (R4).
"""
import argparse, json, os, re, subprocess, sys
from urllib.parse import quote

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_develop as D  # shared readers

API = "repos/{owner}/{repo}"        # gh fills these in from the checkout's remote (or GH_REPO)
CO_AUTHOR = re.compile(r"(?im)^Co-authored-by:\s*(.+?)\s*<([^>]*)>\s*$")
NOREPLY = re.compile(r"(?i)^(?:\d+\+)?([^@]+)@users\.noreply\.github\.com$")


class Unreadable(Exception):
    pass


def gh(repo, *args):
    try:
        p = subprocess.run(["gh", *args], cwd=repo, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    except FileNotFoundError:
        raise Unreadable("the GitHub command line `gh` is not installed: install it and run `gh auth login`")
    except subprocess.TimeoutExpired:
        raise Unreadable("GitHub did not answer within a minute")
    if p.returncode != 0:
        raise Unreadable((p.stderr.strip() or p.stdout.strip() or f"gh exited {p.returncode}").splitlines()[0][:200])
    try:
        return json.loads(p.stdout)
    except ValueError:
        raise Unreadable("gh did not answer with JSON")


def pages(repo, path, most=5):
    out = []
    for n in range(1, most + 1):
        got = gh(repo, "api", f"{path}?per_page=100&page={n}")
        out += got
        if len(got) < 100:
            break
    return out


def fetch(repo, number, base):
    """What the check needs, from GitHub's REST API (GraphQL is not open to every session)."""
    if not number:
        found = gh(repo, "api", f"{API}/pulls?state=all&head={{owner}}:{quote(D.branch(repo), safe='')}")
        if not found:
            raise Unreadable(f"branch {D.branch(repo)} has no pull request: open one, or name it with --pr (gate scope 'T-003, PR #42')")
        number = next((p for p in found if p["state"] == "open"), found[0])["number"]
    pr = gh(repo, "api", f"{API}/pulls/{number}")
    latest = {}                                       # each person's last verdict; a comment does not replace one
    for r in pages(repo, f"{API}/pulls/{number}/reviews"):
        if r["state"] in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED"):
            user = r.get("user") or {}
            latest[(user.get("login") or "(deleted account)").lower()] = {"who": user.get("login") or "(deleted account)", "type": user.get("type"),
                                                                        "state": r["state"], "at": r.get("commit_id") or ""}
    for v in latest.values():
        if v["state"] != "DISMISSED" and v["type"] == "User":
            v["access"] = gh(repo, "api", f"{API}/collaborators/{v['who']}/permission").get("permission")
    pr["_reviews"], pr["_commits"] = list(latest.values()), pages(repo, f"{API}/pulls/{number}/commits")
    pr["_protected"] = gh(repo, "api", f"{API}/branches/{quote(base, safe='')}").get("protected")
    return pr


def writers(pr):
    """({login: what they wrote}, [names with no GitHub account]) of everyone behind the change."""
    out, unknown = {((pr.get("user") or {}).get("login") or "").lower(): "opened the pull request"}, []
    for c in pr["_commits"]:
        sha = c["sha"][:9]
        if (c.get("author") or {}).get("login"):
            out.setdefault(c["author"]["login"].lower(), f"wrote commit {sha}")
        else:
            unknown.append((sha, c["commit"]["author"]["name"]))
        for name, email in CO_AUTHOR.findall(c["commit"]["message"]):
            m = NOREPLY.match(email)
            if m:
                out.setdefault(m.group(1).lower(), f"co-wrote commit {sha}")
            else:
                unknown.append((sha, name))
    return out, [(s, n) for s, n in unknown if not D.is_ai(n)]


def code_since(repo, old, new, specs):
    """Files outside the specs folder that differ between two commits; None when a commit is not in this checkout."""
    if old == new:
        return []
    p = subprocess.run(["git", "-C", repo, "diff", "--name-only", "--no-renames", old, new, "--"], capture_output=True, text=True)
    return [f for f in p.stdout.splitlines() if f and not f.startswith(specs.strip("/") + "/")] if p.returncode == 0 else None


def judge(pr, repo, base, specs):
    """(approvers, fails, warns)"""
    fails, warns, good, why_not = [], [], [], []
    head = pr["head"]["sha"]
    if pr["state"] == "closed" and not pr.get("merged"):
        fails.append("the pull request is closed without a merge")
    if pr.get("draft"):
        fails.append("the pull request is still a draft")
    if pr["base"]["ref"] != base:
        fails.append(f"it merges into {pr['base']['ref']}, not {base}")
    moved = code_since(repo, D.git(repo, "rev-parse", "HEAD").strip(), head, specs)
    if moved is None:
        fails.append(f"the pull request's last commit {head[:9]} is not in this checkout: fetch it")
    elif moved:
        fails.append(f"this checkout is not what the pull request holds ({', '.join(moved[:3])}): push or pull, then check again")
    if pr.get("commits", 0) > len(pr["_commits"]):
        fails.append(f"GitHub lists only {len(pr['_commits'])} of its {pr['commits']} commits, so its authors cannot all be known: slice it thinner")
    wrote, unknown = writers(pr)
    for sha, name in unknown:
        warns.append(f"commit {sha}: {name} is not tied to a GitHub account, so check that this is not the reviewer")
    for r in pr["_reviews"]:
        who, at = r["who"], r["at"]
        if r["state"] == "DISMISSED":
            why_not.append(f"{who}'s review was dismissed")
        elif r["type"] != "User":
            why_not.append(f"{who} is not a person")
        elif r.get("access") not in ("admin", "write"):
            why_not.append(f"{who} has no write access")
        elif r["state"] == "CHANGES_REQUESTED":
            fails.append(f"{who} asked for changes: answer them, and {who} reviews again")
        elif who.lower() in wrote:
            why_not.append(f"{who} {wrote[who.lower()]} (R6)")
        else:
            later = code_since(repo, at, head, specs) if at else None
            if later is None:
                why_not.append(f"{who} approved {at[:9] or 'an unknown commit'}, which is not in this checkout, so what changed since cannot be told")
            elif later:
                why_not.append(f"{who} approved {at[:9]}, and code changed since ({', '.join(later[:3])}{' ...' if len(later) > 3 else ''})")
            else:
                good.append(f"{who} at {at[:9]}")
    if not good:
        fails.append("no approval counts" + (": " + "; ".join(why_not) if why_not else " yet: nobody has approved it")
                     + ". Someone who did not write the change reviews it on GitHub")
    if not pr["_protected"]:
        warns.append(f"GitHub does not report {base} as protected: require a review there, so the merge button waits for one too")
    return good, fails, list(dict.fromkeys(warns))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pr", type=int, default=None, help="its number (default: the pull request of the current branch)")
    ap.add_argument("--base", default=None)
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = os.path.abspath(a.repo or cfg.get("_repo_root", "."))
    base = a.base or cfg.get("project", {}).get("default_branch", "main")
    base = base[len("origin/"):] if base.startswith("origin/") else base
    try:
        pr = fetch(repo, a.pr, base)
    except Unreadable as e:
        print(f"FAIL: the review cannot be read from GitHub: {e}")
        print("Result: FAIL")
        sys.exit(1)
    good, fails, warns = judge(pr, repo, base, cfg["specs"]["root"])
    print(f"PR #{pr['number']} {pr['html_url']}: {'merged' if pr.get('merged') else pr['state']}, last commit {pr['head']['sha'][:9]}")
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result: FAIL" if fails else f"Result: PASS, approved by {', '.join(good)}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
