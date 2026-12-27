#!/usr/bin/env node
// Made from framework/.claude/skills/aidlc-tier-review/scripts/tier_check.py by tools/to_node.py. Do not edit it: change that file and run the tool.
import $ from "../../aidlc-workflow-status/scripts/aidlc_rt.mjs";
import * as D from "../../aidlc-workflow-status/scripts/aidlc_develop.mjs";
import * as S from "../../aidlc-workflow-status/scripts/aidlc_specs.mjs";
import * as aidlc_config from "../../aidlc-workflow-status/scripts/aidlc_config.mjs";
const { argparse, os, re, sys } = $.std;
const __file__ = $.file(import.meta.url);
const __doc__ = `Find a change's risk tier and the review standard it needs; with --review, check the human review record.

Usage:
  tier_check.mjs [--base main] [--repo .]                                       the tier of the change
  tier_check.mjs --root NNN --ticket T-003 [--base main] --review [construction/reviews/T-003.md]

Each changed code file gets the highest tier whose glob matches in docs/aidlc/risk-tiers.md (Tier 2 when
none does); the change takes the highest. With --root and --ticket it is that ticket's own change: its commits, when the
branch holds several tickets or the ticket is already merged. The standard is in references/reviewer-checklist.md.

FAIL: --ticket, and nothing that belongs to it was found.
--review FAIL: no record; its \`Tier:\` lower than the change's; an item of the checklist up to that tier
      missing or not ticked; no \`Reviewed by: <name> on <YYYY-MM-DD>\` line, or an AI name (R4); the
      reviewer wrote a commit of the change by hand (\`Model: none\`, or code with no model named; an agent's commit is
      the agent's) (R6); Tier 3 and a changed Tier 3 file not listed
      under Line by line; Verified by hand empty.
--review WARN: no \`AI pre-review:\` line; the ticket declares a lower tier than the change has.
Exit 1 on any FAIL. Evidence for Gate G3; the approval is the reviewer's own words (R4).
`;

// shared readers
export const CHECKLIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references", "reviewer-checklist.md");
export const STANDARD = $.dict([
  [1, "an AI pre-review and a person's read of the intent"],
  [2, "a person reads every changed line of non-test code and its tests"],
  [3, "a person who did not write it reviews every Tier 3 line, line by line (threat model at G2)"],
]);
export function items(upto) {
  let body;
  const text = S.read(CHECKLIST);
  let out = [];
  for (const n of $.iter($.range(1, $.plus(upto, 1)))) {
    body = $.or(D.h2(text, `Tier ${$.str(n)}`), () => "");
    out = $.iadd(out, $.splitlines(body).filter((l) => $.startswith($.strip(l), "- [ ]")).map((l) => re.sub(String.raw`^- \[ \]\s*`, "", $.strip(l))));
  }
  return out;
}

/** First eight words, lower-cased and stripped of punctuation: enough to find a ticked copy. */
export function key(item) {
  return $.join(" ", $.slice($.split(re.sub(String.raw`[^\w\s/-]`, " ", $.lower(item))), null, 8));
}

export function main() {
  let p, t, path, text, m, ticked, name, who, human, authors, lbl, hand, x;
  const ap = argparse.ArgumentParser({ description: __doc__, formatter_class: argparse.RawDescriptionHelpFormatter });
  ap.add_argument("--root", { default: null });
  ap.add_argument("--ticket", { default: null });
  ap.add_argument("--base", { default: null });
  ap.add_argument("--review", { nargs: "?", const: "", default: null, help: "the review record (default construction/reviews/T-nnn.md)" });
  ap.add_argument("--repo", { default: null });
  const a = ap.parse_args();
  const cfg = aidlc_config.load();
  const repo = $.or(a.repo, () => $.get(cfg, "_repo_root", "."));
  const base = $.or(a.base, () => $.get($.get(cfg, "project", $.dict()), "default_branch", "main"));
  if (!$.T(D.is_git(repo))) {
    sys.exit(`${$.str(repo)} is not a git repository`);
  }
  const F = ($.T(a.root) ? S.resolve_feature(a.root, aidlc_config.specs_root(cfg)) : null);
  if ($.T(a.root) && !$.T(F)) {
    sys.exit(`no feature folder matches '${$.str(a.root)}'`);
  }
  const own = ($.T(F) && $.T(a.ticket) ? D.ticket_change(repo, base, F, a.ticket, cfg) : null);
  if ($.T(own) && !$.T($.at(own, "how"))) {
    $.print("FAIL:", D.nothing_to_review(F, a.ticket, base));
    $.print("Result: FAIL");
    sys.exit(1);
  }
  const rows = D.tier_rows(repo);
  const found = ($.T(own) ? $.at(own, "files") : D.changed(repo, base));
  if (!$.T(found)) {
    $.print(`Nothing changed against ${$.str(base)}, so there is no tier to give. For work that is already merged, pass --root and --ticket`);
  }
  const ch = $.arr(found).filter((p) => $.T(D.is_code(p)));
  const tiers = $.dict(ch.map((p) => [p, D.tier_of(p, rows)]));
  const tier = ($.T(tiers) ? $.max($.values(tiers)) : 1);
  const t3 = $.sorted($.arr($.items(tiers)).filter(([p, t]) => $.ge(t, 3)).map(([p, t]) => p));
  const [fails, warns] = [[], []];
  $.print(`Change ${($.T(own) ? $.plus(($.plus("of ", a.ticket) + ", "), $.at(own, "how")) : $.plus("vs ", base))}: ${$.str($.len(ch))} file(s), Tier ${$.str(tier)}: ${$.str($.at(STANDARD, tier))}`);
  for (p of $.iter($.sorted(ch, { key: (x) => $.tuple([$.neg($.at(tiers, x)), x]) }))) {
    $.print(`  Tier ${$.str($.at(tiers, p))}  ${$.str(p)}  (${$.str(D.tier_reason(p, rows))})`);
  }
  if ($.T(F) && $.T(a.ticket)) {
    t = D.ticket(F, a.ticket);
    if ($.T(t) && $.T($.at(t, "tier")) && $.lt($.at(t, "tier"), tier)) {
      $.append(warns, `the ticket says Tier ${$.str($.at(t, "tier"))}, the change is Tier ${$.str(tier)}: update the ticket`);
    }
  }
  if (a.review != null) {
    if (!($.T(F) && $.T(a.ticket)) && !$.T(a.review)) {
      sys.exit("--review needs --root and --ticket, or a path");
    }
    path = $.or(a.review, () => os.path.join(F, "construction", "reviews", `${$.str(a.ticket)}.md`));
    if (!$.T(os.path.isabs(path)) && !os.path.isfile(path) && $.T(F)) {
      path = os.path.join(F, path);
    }
    text = S.read(path);
    if (!$.T(text)) {
      $.append(fails, `no review record at ${os.path.relpath(path)} (template: aidlc-tier-review/references/review-record-template.md)`);
    } else {
      m = re.search(String.raw`(?im)^\s*Tier:\s*([123])\b`, text);
      if (!$.T(m)) {
        $.append(fails, "the record has no `Tier:` line");
      } else if ($.lt($.int(m.group(1)), tier)) {
        $.append(fails, `reviewed as Tier ${$.str(m.group(1))}, but the change is Tier ${$.str(tier)}`);
      }
      ticked = $.set($.splitlines(text).filter((l) => $.T(re.match(String.raw`^\s*- \[[xX]\]`, l))).map((l) => key(re.sub(String.raw`^\s*- \[[xX]\]\s*`, "", l))));
      for (const it of $.iter(items(tier))) {
        if (!$.in_(key(it), ticked)) {
          $.append(fails, `checklist item not ticked: ${$.str($.slice(it, null, 90))}`);
        }
      }
      name = re.search(String.raw`(?m)^\s*Reviewed by:\s*(?P<n>[^,\n]+?)\s+on\s+\d{4}-\d{2}-\d{2}`, text);
      if (!$.T(name)) {
        $.append(fails, "no `Reviewed by: <name> on <YYYY-MM-DD>` line: the reviewer writes or says it (R4)");
      } else {
        who = $.strip(name.group("n"));
        if ($.T(D.is_ai(who))) {
          $.append(fails, `reviewed by '${who}': an AI never approves a change (R4, R6)`);
        }
        // The author of a commit is who wrote the code: the git identity, unless the commit names the model that
        // wrote it. A commit that names none counts as written by hand when it changes code.
        human = $.arr(($.T(own) ? $.at(own, "commits") : D.commits(repo, base))).filter((c) => $.T(re.search(String.raw`(?im)^Model:\s*none\b`, $.at(c, "body"))) || (!$.T(D.by_agent(c)) && $.splitlines(D.git(repo, "show", "--name-only", "--format=", $.at(c, "sha"))).some((p) => ($.T(p)) && ($.T(D.is_code(p))))));
        authors = $.bitor($.set(human.map((c) => $.lower($.at(c, "author")))), $.set(human.map((c) => $.lower($.at(c, "email")))));
        if ($.in_($.lower(who), authors) || $.arr(authors).some((x) => $.lower(who) === $.at($.split(x, "@"), 0))) {
          $.append(fails, `${who} wrote part of this change by hand (\`Model: none\`, or no model named); the reviewer must not be its author (R6)`);
        }
      }
      if ($.ge(tier, 3)) {
        lbl = $.or(D.h2(text, "Line by line"), () => "");
        for (p of $.iter(t3)) {
          if (!$.in_(p, lbl)) {
            $.append(fails, `Tier 3 file ${$.str(p)} is not listed under Line by line`);
          }
        }
      }
      hand = $.strip(re.sub("(?s)<!--.*?-->", "", $.or(D.h2(text, "Verified by hand"), () => "")));
      if (!hand) {
        $.append(fails, "Verified by hand is empty: say what a person checked beyond the tests");
      }
      if (!$.T(re.search(String.raw`(?im)^\s*AI pre-review:\s*\S`, text))) {
        $.append(warns, "no `AI pre-review:` line (run aidlc-code-review first)");
      }
    }
  }
  for (x of $.iter(fails)) {
    $.print("FAIL:", x);
  }
  for (x of $.iter(warns)) {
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
