#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-pipeline-change/scripts/pipeline_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as L from "../../aidlc-workflow-status/scripts/aidlc_launch.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, glob, os, re, sys } = $.std;
const __doc__ = `Check the pipeline and container definitions: least privilege, no AI deploy path, and a person read every change.

Usage: pipeline_check.mjs [--repo .] [--files .github/workflows/ci.yml Dockerfile ...]
       pipeline_check.mjs --root NNN --base main      also: each changed definition was read by a person

Files: .github/workflows/*.yml|yaml, Dockerfile, compose.yaml (default: all that exist). No PyYAML needed.

Workflows FAIL: no top-level \`permissions:\`; \`write-all\`, or a write permission at the top level (writes
  belong to the one job that needs them); a \`pull_request_target\` trigger; a secret other than GITHUB_TOKEN
  in a workflow that runs on pull_request; a deploy or publish step (docker push, an orchestrator apply or
  rollout, a cloud CLI deploy, git push, npm publish, terraform apply) in a workflow that does not run only on a \`v*\` tag or workflow_dispatch;
  piping a download into a shell (\`curl ... | sh\`).
Workflows WARN: a third-party action pinned to a tag, not a commit SHA; a job without timeout-minutes;
  a job-level write permission (say why in the review).
Dockerfile FAIL: a base image without a version or on \`latest\`; the final stage runs as root (no \`USER\`);
  \`ADD\` from a URL; a secret in ENV/ARG; copying a credentials directory into the image.
Dockerfile WARN: no HEALTHCHECK.
compose.yaml FAIL: a published port not bound to 127.0.0.1; a credentials directory mounted without \`:ro\`;
  \`privileged: true\`; \`network_mode: host\`.
With --root and --base, FAIL: a changed definition not listed in operations/release/pipeline-review.md with
  \`Read by: <name> on <YYYY-MM-DD>\` (a person, not the AI) — read before it takes effect.
Project settings, all optional, in the \`[pipeline]\` table of aidlc/config.toml:
  credential_dirs = [".ssh", ".aws", ".kube", ".azure", ".docker", ".gnupg"]   (the default list)
  bind_address    = "127.0.0.1"   published ports must bind to this; set "" to skip the port check
  deploy_pattern  = "<regex>"     extra command pattern that counts as a deploy or publish step
With no pipeline definition in the repository it prints "skipped: no pipeline definitions found".
Exit 1 on any FAIL.
`;

// shared readers
export const DEPLOY = re.compile(String.raw`\b(docker\s+push|\w+ctl\s+(apply|set|rollout|delete)|(aws|az|cdk|sls|serverless|firebase|vercel|netlify|fly|flyctl)\s+\S*\s*deploy|git\s+push|(npm|pnpm|yarn)\s+publish|helm\s+(install|upgrade)|terraform\s+apply|pulumi\s+up)\b`);
export const CRED_DIRS = [".ssh", ".aws", ".kube", ".azure", ".docker", ".gnupg"];
export const FIRST_PARTY = $.tuple(["actions/", "github/", "./"]);
export function definitions(repo) {
  let out = $.sorted(glob.glob(os.path.join(repo, ".github", "workflows", "*.y*ml")));
  out = $.iadd(out, $.arr($.tuple(["Dockerfile", "compose.yaml", "compose.yml", "docker-compose.yml"])).filter((f) => os.path.isfile(os.path.join(repo, f))).map((f) => os.path.join(repo, f)));
  return out.map((p) => os.path.relpath(p, repo));
}

export function top_block(text, key) {
  const m = re.search(`(?ms)^${$.str(key)}:[ \\t]*(.*?)$(.*?)(?=^\\S|\\Z)`, text);
  return ($.T(m) ? $.plus(m.group(1), m.group(2)) : null);
}

export function jobs(text) {
  const body = $.or(top_block(text, "jobs"), () => "");
  const parts = re.split(String.raw`(?m)^  (?=[\w-]+:\s*$)`, body);
  return $.arr($.slice(parts, 1)).map((p) => $.tuple([$.strip($.at($.split(p, ":"), 0)), p]));
}

export function workflow(path, text, fails, warns, extra = null) {
  let jp, writes, s, action, ref;
  const on = $.or(top_block(text, "on"), () => $.or(top_block(text, "'on'"), () => $.or(top_block(text, "\"on\""), () => "")));
  const perms = top_block(text, "permissions");
  if (perms == null) {
    $.append(fails, `${$.str(path)}: no top-level \`permissions:\` (default token rights are too broad)`);
  } else if ($.in_("write-all", perms) || $.T(re.search(String.raw`:\s*write\b`, perms))) {
    $.append(fails, `${$.str(path)}: write permission at the top level; give it only to the job that needs it`);
  }
  if ($.in_("pull_request_target", on)) {
    $.append(fails, `${$.str(path)}: \`pull_request_target\` runs untrusted code with secrets`);
  }
  const on_pr = $.bool(re.search(String.raw`\bpull_request\b`, on));
  const tag_only = ($.bool(re.search("tags:", on)) && !$.T(re.search(String.raw`\b(pull_request|branches)\b`, on)));
  const manual_only = ($.startswith($.strip(on), "workflow_dispatch") && !$.in_("push", on) && !$.in_("pull_request", on));
  for (const [name, body] of $.iter(jobs(text))) {
    if (!$.in_("timeout-minutes", body)) {
      $.append(warns, `${$.str(path)}: job ${$.str(name)} has no timeout-minutes`);
    }
    jp = re.search(String.raw`(?m)^    permissions:(.*?)(?=^    \S|\Z)`, body, re.S);
    if ($.T(jp) && $.T(re.search(String.raw`:\s*write\b`, jp.group(1)))) {
      writes = $.join(", ", re.findall(String.raw`([\w-]+):\s*write`, jp.group(1)));
      $.append(warns, `${$.str(path)}: job ${$.str(name)} has write permission (${writes}); justify it in the review`);
    }
    for (const line of $.iter($.splitlines(body))) {
      s = $.strip(line);
      if (($.T($.search(DEPLOY, s)) || ($.T(extra) && $.T($.search(extra, s)))) && !$.startswith(s, "#") && !(tag_only || manual_only)) {
        $.append(fails, `${$.str(path)}: job ${$.str(name)} deploys or publishes (\`${$.str($.slice(s, null, 60))}\`) on a trigger other than a \`v*\` tag or a manual run (R9)`);
      }
      if ($.T(re.search(String.raw`(curl|wget)[^|]*\|\s*(ba|z)?sh\b`, s))) {
        $.append(fails, `${$.str(path)}: job ${$.str(name)} pipes a download into a shell`);
      }
      if (on_pr) {
        for (const sec of $.iter(re.findall(String.raw`secrets\.(\w+)`, s))) {
          if (sec !== "GITHUB_TOKEN") {
            $.append(fails, `${$.str(path)}: job ${$.str(name)} uses secrets.${$.str(sec)} in a workflow that runs on pull_request`);
          }
        }
      }
    }
  }
  for (const m of $.iter(re.finditer(String.raw`(?m)^\s*-?\s*uses:\s*([^\s@]+)@(\S+)`, text))) {
    [action, ref] = [m.group(1), m.group(2)];
    if (!$.startswith(action, FIRST_PARTY) && !$.T(re.fullmatch("[0-9a-f]{40}", ref))) {
      $.append(warns, `${$.str(path)}: ${$.str(action)}@${$.str(ref)} is pinned to a tag; pin third-party actions to a commit SHA`);
    }
  }
}

export function dockerfile(path, text, fails, warns, creds = CRED_DIRS) {
  let img;
  const stages = re.split(String.raw`(?im)^FROM\s+`, text);
  for (const m of $.iter(re.finditer(String.raw`(?im)^FROM\s+(\S+)`, text))) {
    img = m.group(1);
    if ($.lower(img) === "scratch" || ($.T(re.match(String.raw`^[\w-]+$`, img)) && $.arr($.slice(stages, 1)).some((s) => ($.in_(" AS ", $.upper(s))) && ($.eq(img, $.at($.split(s), -1)))))) {
      continue;
    }
    if (!$.in_(":", $.at($.split(img, "/"), -1)) && !$.in_("@sha256:", img)) {
      $.append(fails, `${$.str(path)}: base image ${$.str(img)} has no version`);
    } else if ($.endswith(img, ":latest")) {
      $.append(fails, `${$.str(path)}: base image ${$.str(img)} uses latest`);
    }
  }
  const final = ($.len(stages) > 1 ? $.at(stages, -1) : text);
  const users = re.findall(String.raw`(?im)^USER\s+(\S+)`, final);
  if (!(users.length > 0) || $.in_($.at(users, -1), $.tuple(["root", "0"]))) {
    $.append(fails, `${$.str(path)}: the final stage runs as root; add a non-root USER`);
  }
  if ($.T(re.search(String.raw`(?im)^ADD\s+https?://`, text))) {
    $.append(fails, `${$.str(path)}: ADD from a URL; download in a build stage and check it`);
  }
  if ($.T(re.search(String.raw`(?im)^(ENV|ARG)\s+\S*(TOKEN|SECRET|PASSWORD|PASSWD|API_?KEY)\S*\s*=\s*\S`, text))) {
    $.append(fails, `${$.str(path)}: a secret set in ENV or ARG is baked into the image`);
  }
  if ($.T(re.search(((String.raw`(?im)^COPY\s+.*(` + $.join("|", $.arr(creds).map((c) => re.escape(c)))) + ")"), text))) {
    $.append(fails, `${$.str(path)}: copies a credentials directory into the image (NEVER: mount it read-only at run time)`);
  }
  if (!$.T(re.search(String.raw`(?im)^HEALTHCHECK\b`, text))) {
    $.append(warns, `${$.str(path)}: no HEALTHCHECK`);
  }
}

export function compose(path, text, fails, warns, creds = CRED_DIRS, bind = "127.0.0.1") {
  let item, start, section, sec;
  for (const m of $.iter(re.finditer(String.raw`(?m)^\s*-\s*['\"]?([^'\"\n]+?)['\"]?\s*$`, text))) {
    item = $.strip(m.group(1));
    start = $.rfind(text, "\n", 0, m.start());
    section = re.findall(String.raw`(?m)^\s{4}(\w+):\s*$`, $.slice(text, null, $.plus(start, 1)));
    sec = (section.length > 0 ? $.at(section, -1) : "");
    if (sec === "ports" && $.T(bind) && !$.startswith(item, $.tuple([$.plus(bind, ":"), "localhost:"]))) {
      $.append(fails, `${$.str(path)}: port ${item} is not bound to ${$.str(bind)} (do not widen the bind address)`);
    }
    if (sec === "volumes" && $.arr(creds).some((c) => $.in_(c, item)) && !$.endswith(item, ":ro")) {
      $.append(fails, `${$.str(path)}: ${item} is mounted read-write (mount a credentials directory read-only)`);
    }
  }
  if ($.T(re.search(String.raw`(?m)^\s*privileged:\s*true`, text))) {
    $.append(fails, `${$.str(path)}: privileged: true`);
  }
  if ($.T(re.search(String.raw`(?m)^\s*network_mode:\s*['\"]?host`, text))) {
    $.append(fails, `${$.str(path)}: network_mode: host`);
  }
}

export function main() {
  let text, F, changed, review, m, p;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--files", { nargs: "*", default: null });
  ap.add_argument("--root", { default: null });
  ap.add_argument("--base", { default: null });
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = $.or(a.repo, () => $.get(cfg, "_repo_root", "."));
  const files = ($.T(a.files) ? a.files : definitions(repo));
  let [fails, warns] = [[], []];
  const pc = ($.isinstance($.get(cfg, "pipeline"), $.dict) ? $.get(cfg, "pipeline", $.dict()) : $.dict());
  const creds = $.arr($.or($.get(pc, "credential_dirs"), () => CRED_DIRS)).filter((c) => $.isinstance(c, $.str));
  const bind = $.get(pc, "bind_address", "127.0.0.1");
  const extra = ($.T($.get(pc, "deploy_pattern")) ? re.compile($.at(pc, "deploy_pattern")) : null);
  if (!$.T(files)) {
    $.print("skipped: no pipeline definitions found (.github/workflows, Dockerfile, compose file)");
  }
  for (const f of $.iter(files)) {
    text = S.read(os.path.join(repo, f));
    if (!$.T(text)) {
      $.append(fails, `${$.str(f)}: not found`);
    } else if ($.startswith(f, ".github/workflows/")) {
      workflow(f, text, fails, warns, extra);
    } else if ($.startswith(os.path.basename(f), "Dockerfile")) {
      dockerfile(f, text, fails, warns, creds);
    } else if ($.in_("compose", os.path.basename(f))) {
      compose(f, text, fails, warns, creds, bind);
    }
  }
  if ($.T(a.root) && $.T(a.base)) {
    F = S.resolve_feature(a.root, aidlc_config.specs_root(cfg));
    if (!$.T(F)) {
      sys.exit(`no feature folder matches '${$.str(a.root)}'`);
    }
    changed = $.arr(D.changed(repo, a.base)).filter((p) => $.in_(p, definitions(repo)));
    review = S.read(L.release_dir(F, "pipeline-review.md"));
    m = re.search(String.raw`(?m)^\s*Read by:\s*([^,\n]+?)\s+on\s+(\d{4}-\d{2}-\d{2})`, review);
    for (p of $.iter(changed)) {
      if (!$.T(review) || !$.in_(p, review)) {
        $.append(fails, `${$.str(p)} changed; a person must read it before it takes effect (list it in operations/release/pipeline-review.md)`);
      }
    }
    if (changed.length > 0 && $.T(review) && (!$.T(m) || $.T(D.is_ai(m.group(1))))) {
      $.append(fails, "pipeline-review.md has no `Read by: <name> on <YYYY-MM-DD>` from a person (R4)");
    }
    $.print(`${$.str($.len(changed))} pipeline definition(s) changed since ${$.str(a.base)}`);
  }
  [fails, warns] = [$.list($.fromkeys(fails)), $.list($.fromkeys(warns))];
  $.print(`${$.str($.len(files))} definition(s) checked: ${$.join(", ", files)}`);
  for (const x of $.iter(fails)) {
    $.print("FAIL:", x);
  }
  for (const x of $.iter(warns)) {
    $.print("WARN:", x);
  }
  $.print("Result:", (fails.length > 0 ? "FAIL" : "PASS"));
  sys.exit((fails.length > 0 ? 1 : 0));
}

if ($.is_main(import.meta.url)) {
  $.run(() => {
    main();
  });
}
