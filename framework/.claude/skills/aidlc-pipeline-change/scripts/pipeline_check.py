#!/usr/bin/env python3
"""Check the pipeline and container definitions: least privilege, no AI deploy path, and a person read every change.

Usage: pipeline_check.py [--repo .] [--files .github/workflows/ci.yml Dockerfile ...]
       pipeline_check.py --root NNN --base main      also: each changed definition was read by a person

Files: .github/workflows/*.yml|yaml, Dockerfile, compose.yaml (default: all that exist). No PyYAML needed.

Workflows FAIL: no top-level `permissions:`; `write-all`, or a write permission at the top level (writes
  belong to the one job that needs them); a `pull_request_target` trigger; a secret other than GITHUB_TOKEN
  in a workflow that runs on pull_request; a deploy or publish step (docker push, kubectl apply, gcloud
  deploy, git push, npm publish) in a workflow that does not run only on a `v*` tag or workflow_dispatch;
  piping a download into a shell (`curl ... | sh`).
Workflows WARN: a third-party action pinned to a tag, not a commit SHA; a job without timeout-minutes;
  a job-level write permission (say why in the review).
Dockerfile FAIL: a base image without a version or on `latest`; the final stage runs as root (no `USER`);
  `ADD` from a URL; a secret in ENV/ARG; copying a kubeconfig or gcloud config into the image.
Dockerfile WARN: no HEALTHCHECK.
compose.yaml FAIL: a published port not bound to 127.0.0.1; a kubeconfig or gcloud mount without `:ro`;
  `privileged: true`; `network_mode: host`.
With --root and --base, FAIL: a changed definition not listed in operations/release/pipeline-review.md with
  `Read by: <name> on <YYYY-MM-DD>` (a person, not the AI) — read before it takes effect.
Exit 1 on any FAIL.
"""
import argparse, glob, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "aidlc-workflow-status", "scripts"))
import aidlc_config, aidlc_specs as S, aidlc_develop as D, aidlc_launch as L  # shared readers

DEPLOY = re.compile(r"\b(docker\s+push|kubectl\s+(apply|set|rollout|delete)|gcloud\s+\S*\s*(deploy|run\s+deploy)|git\s+push|npm\s+publish|pnpm\s+publish|helm\s+(install|upgrade)|terraform\s+apply)\b")
FIRST_PARTY = ("actions/", "github/", "./")


def definitions(repo):
    out = sorted(glob.glob(os.path.join(repo, ".github", "workflows", "*.y*ml")))
    out += [os.path.join(repo, f) for f in ("Dockerfile", "compose.yaml", "compose.yml", "docker-compose.yml") if os.path.isfile(os.path.join(repo, f))]
    return [os.path.relpath(p, repo) for p in out]


def top_block(text, key):
    m = re.search(rf"(?ms)^{key}:[ \t]*(.*?)$(.*?)(?=^\S|\Z)", text)
    return (m.group(1) + m.group(2)) if m else None


def jobs(text):
    body = top_block(text, "jobs") or ""
    parts = re.split(r"(?m)^  (?=[\w-]+:\s*$)", body)
    return [(p.split(":")[0].strip(), p) for p in parts[1:]]


def workflow(path, text, fails, warns):
    on = top_block(text, "on") or top_block(text, "'on'") or top_block(text, '"on"') or ""
    perms = top_block(text, "permissions")
    if perms is None:
        fails.append(f"{path}: no top-level `permissions:` (default token rights are too broad)")
    elif "write-all" in perms or re.search(r":\s*write\b", perms):
        fails.append(f"{path}: write permission at the top level; give it only to the job that needs it")
    if "pull_request_target" in on:
        fails.append(f"{path}: `pull_request_target` runs untrusted code with secrets")
    on_pr = bool(re.search(r"\bpull_request\b", on))
    tag_only = bool(re.search(r"tags:", on)) and not re.search(r"\b(pull_request|branches)\b", on)
    manual_only = on.strip().startswith("workflow_dispatch") and "push" not in on and "pull_request" not in on
    for name, body in jobs(text):
        if "timeout-minutes" not in body:
            warns.append(f"{path}: job {name} has no timeout-minutes")
        jp = re.search(r"(?m)^    permissions:(.*?)(?=^    \S|\Z)", body, re.S)
        if jp and re.search(r":\s*write\b", jp.group(1)):
            writes = ", ".join(re.findall(r"([\w-]+):\s*write", jp.group(1)))
            warns.append(f"{path}: job {name} has write permission ({writes}); justify it in the review")
        for line in body.splitlines():
            s = line.strip()
            if DEPLOY.search(s) and not s.startswith("#") and not (tag_only or manual_only):
                fails.append(f"{path}: job {name} deploys or publishes (`{s[:60]}`) on a trigger other than a `v*` tag or a manual run (R9)")
            if re.search(r"(curl|wget)[^|]*\|\s*(ba|z)?sh\b", s):
                fails.append(f"{path}: job {name} pipes a download into a shell")
            if on_pr:
                for sec in re.findall(r"secrets\.(\w+)", s):
                    if sec != "GITHUB_TOKEN":
                        fails.append(f"{path}: job {name} uses secrets.{sec} in a workflow that runs on pull_request")
    for m in re.finditer(r"(?m)^\s*-?\s*uses:\s*([^\s@]+)@(\S+)", text):
        action, ref = m.group(1), m.group(2)
        if not action.startswith(FIRST_PARTY) and not re.fullmatch(r"[0-9a-f]{40}", ref):
            warns.append(f"{path}: {action}@{ref} is pinned to a tag; pin third-party actions to a commit SHA")


def dockerfile(path, text, fails, warns):
    stages = re.split(r"(?im)^FROM\s+", text)
    for m in re.finditer(r"(?im)^FROM\s+(\S+)", text):
        img = m.group(1)
        if img.lower() == "scratch" or re.match(r"^[\w-]+$", img) and any(img == s.split()[-1] for s in stages[1:] if " AS " in s.upper()):
            continue
        if ":" not in img.split("/")[-1] and "@sha256:" not in img:
            fails.append(f"{path}: base image {img} has no version")
        elif img.endswith(":latest"):
            fails.append(f"{path}: base image {img} uses latest")
    final = stages[-1] if len(stages) > 1 else text
    users = re.findall(r"(?im)^USER\s+(\S+)", final)
    if not users or users[-1] in ("root", "0"):
        fails.append(f"{path}: the final stage runs as root; add a non-root USER")
    if re.search(r"(?im)^ADD\s+https?://", text):
        fails.append(f"{path}: ADD from a URL; download in a build stage and check it")
    if re.search(r"(?im)^(ENV|ARG)\s+\S*(TOKEN|SECRET|PASSWORD|PASSWD|API_?KEY)\S*\s*=\s*\S", text):
        fails.append(f"{path}: a secret set in ENV or ARG is baked into the image")
    if re.search(r"(?im)^COPY\s+.*(\.kube|gcloud)", text):
        fails.append(f"{path}: copies a kubeconfig or gcloud config into the image (NEVER: mount it read-only)")
    if not re.search(r"(?im)^HEALTHCHECK\b", text):
        warns.append(f"{path}: no HEALTHCHECK")


def compose(path, text, fails, warns):
    for m in re.finditer(r"(?m)^\s*-\s*['\"]?([^'\"\n]+?)['\"]?\s*$", text):
        item = m.group(1).strip()
        start = text.rfind("\n", 0, m.start())
        section = re.findall(r"(?m)^\s{4}(\w+):\s*$", text[:start + 1])
        sec = section[-1] if section else ""
        if sec == "ports" and not item.startswith(("127.0.0.1:", "localhost:")):
            fails.append(f"{path}: port {item} is not bound to 127.0.0.1 (NEVER change the bind address)")
        if sec == "volumes" and re.search(r"\.kube|gcloud", item) and not item.endswith(":ro"):
            fails.append(f"{path}: {item} is mounted writable (NEVER write the user's kubeconfig or gcloud config)")
    if re.search(r"(?m)^\s*privileged:\s*true", text):
        fails.append(f"{path}: privileged: true")
    if re.search(r"(?m)^\s*network_mode:\s*['\"]?host", text):
        fails.append(f"{path}: network_mode: host")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--files", nargs="*", default=None)
    ap.add_argument("--root", default=None)
    ap.add_argument("--base", default=None)
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = aidlc_config.load()
    repo = a.repo or cfg.get("_repo_root", ".")
    files = a.files if a.files else definitions(repo)
    fails, warns = [], []
    for f in files:
        text = S.read(os.path.join(repo, f))
        if not text:
            fails.append(f"{f}: not found")
        elif f.startswith(".github/workflows/"):
            workflow(f, text, fails, warns)
        elif os.path.basename(f).startswith("Dockerfile"):
            dockerfile(f, text, fails, warns)
        elif "compose" in os.path.basename(f):
            compose(f, text, fails, warns)
    if a.root and a.base:
        F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg))
        if not F:
            sys.exit(f"no feature folder matches '{a.root}'")
        changed = [p for p in D.changed(repo, a.base) if p in definitions(repo)]
        review = S.read(L.release_dir(F, "pipeline-review.md"))
        m = re.search(r"(?m)^\s*Read by:\s*([^,\n]+?)\s+on\s+(\d{4}-\d{2}-\d{2})", review)
        for p in changed:
            if not review or p not in review:
                fails.append(f"{p} changed; a person must read it before it takes effect (list it in operations/release/pipeline-review.md)")
        if changed and review and (not m or D.is_ai(m.group(1))):
            fails.append("pipeline-review.md has no `Read by: <name> on <YYYY-MM-DD>` from a person (R4)")
        print(f"{len(changed)} pipeline definition(s) changed since {a.base}")
    fails, warns = list(dict.fromkeys(fails)), list(dict.fromkeys(warns))
    print(f"{len(files)} definition(s) checked: {', '.join(files)}")
    for x in fails:
        print("FAIL:", x)
    for x in warns:
        print("WARN:", x)
    print("Result:", "FAIL" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
