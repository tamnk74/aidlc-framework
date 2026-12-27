#!/usr/bin/env node
// Read the AI-DLC framework files in ../framework/.claude into the runbook, so the reference never drifts:
//   src/generated/catalog.json         commands, skills, checkers, gates, lanes, phase criteria (used by components)
//   src/content/docs/reference/*.md    the generated reference pages
//   src/content/docs/framework/*.md    the other pages beside framework.md
// All are git-ignored and rebuilt by `pnpm dev`, `pnpm build` and `pnpm sync`. Never edit them by hand:
// change the command, skill, framework.md or the page beside it, then run the sync again.
import { mkdirSync, readdirSync, readFileSync, writeFileSync, existsSync, statSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const runbook = join(here, '..');
const pkg = join(runbook, '..');
const repo = join(pkg, 'framework'); // the framework in its installed layout: .claude/, docs/aidlc/
const claude = join(repo, '.claude');
const framework = join(claude, 'skills', 'aidlc-workflow-status', 'references', 'framework.md');

const read = (p) => (existsSync(p) ? readFileSync(p, 'utf8') : '');
const PHASES = { 1: 'Analyze', 2: 'Ideate', 3: 'Develop', 4: 'Launch', 5: 'Curate' };

/** `key: value` lines of a file's leading `---` block. Values are single-line in this repo. */
function frontMatter(text) {
  const m = text.match(/^---\n([\s\S]*?)\n---\n?/);
  const out = {};
  if (!m) return { fm: out, body: text };
  for (const line of m[1].split('\n')) {
    const kv = line.match(/^([\w-]+):\s*(.*)$/);
    if (kv) out[kv[1]] = kv[2].replace(/^"(.*)"$/, '$1').trim();
  }
  return { fm: out, body: text.slice(m[0].length) };
}

/** The phase a command or skill belongs to, read from its description ("AI-DLC Phase 2 ..."). 0 = any time. */
function phaseOf(text) {
  const m = text.match(/Phase (\d)\b/);
  return m ? Number(m[1]) : 0;
}

/** Rows of the first markdown table after a heading that starts with `title`. */
function tableAfter(text, title) {
  const at = text.indexOf(title);
  if (at < 0) return [];
  const lines = text.slice(at).split('\n').slice(1);
  const rows = [];
  let header = null;
  for (const line of lines) {
    const s = line.trim();
    if (!s.startsWith('|')) {
      if (header) break;
      continue;
    }
    const cells = s.replace(/^\||\|$/g, '').split(/(?<!\\)\|/).map((c) => c.trim().replace(/\\\|/g, '|'));
    if (!header) header = cells.map((c) => c.toLowerCase());
    else if (!/^[-: ]+$/.test(cells.join(''))) rows.push(Object.fromEntries(header.map((h, i) => [h, cells[i] ?? ''])));
  }
  return rows;
}

// ---- commands
const commandsDir = join(claude, 'commands');
const commands = readdirSync(commandsDir)
  .filter((f) => f.endsWith('.md'))
  .sort()
  .map((f) => {
    const { fm, body } = frontMatter(read(join(commandsDir, f)));
    const name = `/${f.slice(0, -3)}`;
    return { name, args: fm['argument-hint'] ?? '', description: fm.description ?? '', phase: phaseOf(fm.description ?? ''), body: body.trim() };
  });

// ---- skills, and the checker scripts inside them
const skillsDir = join(claude, 'skills');
const skills = [];
const checkers = [];
for (const d of readdirSync(skillsDir).sort()) {
  const file = join(skillsDir, d, 'SKILL.md');
  if (!existsSync(file)) continue;
  const { fm } = frontMatter(read(file));
  const description = fm.description ?? '';
  const role = (description.match(/^([A-Z][\w ,/]+?) skill\b/) || [])[1] ?? '';
  skills.push({ name: fm.name ?? d, role, description, phase: phaseOf(description) });
  const scripts = join(skillsDir, d, 'scripts');
  if (!existsSync(scripts) || !statSync(scripts).isDirectory()) continue;
  for (const s of readdirSync(scripts).sort()) {
    if (!s.endsWith('.py') || s.startsWith('_')) continue;
    const doc = (read(join(scripts, s)).match(/"""([\s\S]*?)"""/) || [])[1] ?? '';
    const lines = doc.trim().split('\n');
    const usage = (lines.find((l) => l.startsWith('Usage:')) ?? '').replace(/^Usage:\s*/, '');
    checkers.push({ script: s, skill: d, path: relative(repo, join(scripts, s)), summary: lines[0] ?? '', usage });
  }
}

// ---- framework.md: gates, phase criteria, lanes, rules
const fw = read(framework);
const gates = tableAfter(fw, '## 3. Gates').map((r) => ({
  gate: r['gate'].replace(/\*\*/g, ''),
  when: r['when'],
  evidence: r['evidence the ai prepares'],
  approvers: r['approvers'],
}));
const criteria = tableAfter(fw, '### Entry and exit criteria per phase').map((r) => ({
  phase: r['phase'],
  entry: r['ready to start when'],
  exit: r['done when'],
}));
const lanes = tableAfter(fw, '## 9. Lanes').map((r) => ({ lane: r['lane'].replace(/\*\*/g, ''), when: r['when'], path: r['phases and skills'] }));
const rules = [...fw.matchAll(/^- \*\*(R\d+) ([^*]+)\*\*\s*(.*)$/gm)].map((m) => ({ id: m[1], title: m[2].trim().replace(/\.$/, ''), text: m[3] }));

// ---- people from the config template (a project names them in aidlc/config.toml; names are hints, approvals are given in the conversation)
const people = {};
const cfg = read(join(pkg, 'templates', 'config.toml'));
const block = cfg.split(/^\[people\]\s*$/m)[1]?.split(/^\[/m)[0] ?? '';
for (const m of block.matchAll(/^(\w+)\s*=\s*"([^"]*)"/gm)) people[m[1]] = m[2].replace(/\{\{person\}\}/, 'named in [people]');

const catalog = { generatedAt: new Date().toISOString(), commands, skills, checkers, gates, criteria, lanes, rules, people };
mkdirSync(join(runbook, 'src', 'generated'), { recursive: true });
writeFileSync(join(runbook, 'src', 'generated', 'catalog.json'), JSON.stringify(catalog, null, 2) + '\n');

// ---- reference pages
const ref = join(runbook, 'src', 'content', 'docs', 'reference');
mkdirSync(ref, { recursive: true });
const cell = (s) => String(s ?? '').replace(/\|/g, '\\|').replace(/\n/g, ' ');
const banner = (src) =>
  `:::note[Generated]\nBuilt from \`${src}\` by \`runbook/scripts/sync.mjs\`. To change it, edit the source and run \`pnpm sync\`.\n:::\n`;
const phaseName = (n) => (n ? `${n} ${PHASES[n]}` : 'Any time');

let md = `---\ntitle: Commands\ndescription: Every AI-DLC slash command in this repository, by phase.\n---\n\n${banner('.claude/commands/*.md')}\n`;
md += `Type these in Claude Code. Each one runs as its owning role and stops at every gate.\n\n`;
for (const p of [0, 1, 2, 3, 4, 5]) {
  const list = commands.filter((c) => c.phase === p);
  if (!list.length) continue;
  md += `## ${phaseName(p)}\n\n| Command | Arguments | What it does |\n|---|---|---|\n`;
  for (const c of list) md += `| \`${c.name}\` | ${c.args ? `\`${cell(c.args)}\`` : ''} | ${cell(c.description)} |\n`;
  md += '\n';
}
md += `## What each command does, step by step\n\n`;
for (const c of commands) md += `### \`${c.name}\`\n\n${c.body.replace(/^#+ /gm, '')}\n\n`;
writeFileSync(join(ref, 'commands.md'), md);

md = `---\ntitle: Skills\ndescription: Every AI-DLC skill installed in this repository, by phase and role.\n---\n\n${banner('.claude/skills/*/SKILL.md')}\n`;
md += `A skill runs when a command names it, or when you describe its work ("write test cases for 001").\n\n`;
for (const p of [1, 2, 3, 4, 5, 0]) {
  const list = skills.filter((s) => s.phase === p);
  if (!list.length) continue;
  md += `## ${phaseName(p)}\n\n| Skill | Role | What it does |\n|---|---|---|\n`;
  for (const s of list) md += `| \`${s.name}\` | ${cell(s.role)} | ${cell(s.description.split('. Use whenever')[0])}. |\n`;
  md += '\n';
}
writeFileSync(join(ref, 'skills.md'), md);

md = `---\ntitle: Checkers\ndescription: The scripts that check each artifact, and how to run them.\n---\n\n${banner('.claude/skills/*/scripts/*.py')}\n`;
md += `Run them from the repository root with Python 3.11+. They exit 1 on a FAIL. A PASS is evidence for a gate, never an approval.\n\n`;
md += `| Script | Skill | Checks | Usage |\n|---|---|---|---|\n`;
for (const c of checkers) md += `| \`${c.script}\` | \`${c.skill}\` | ${cell(c.summary)} | ${c.usage ? `\`${cell(c.usage)}\`` : ''} |\n`;
writeFileSync(join(ref, 'checkers.md'), md);

// ---- the pages beside framework.md: the same text, with a site header and links that work here
const BASE = '/aidlc-framework';
const SOURCE = 'https://github.com/tamnk74/aidlc-framework/blob/main/framework/.claude/skills/aidlc-workflow-status/references';
const PAGES = {
  'theory.md': { to: 'framework/theory', title: 'Theory', description: 'Why the framework works this way: draft, check and decide, spec before code, evidence, risk, and the five phases as five questions.' },
  'principles.md': { to: 'framework/principles', title: 'Principles', description: 'Iterative, composable, context-aware, AI-augmented and non-linear, and the six working principles the framework commits to.' },
  'policy.md': { to: 'framework/policy', title: 'Policy', description: 'Who is accountable, what an agent may do, which data it may see, how approvals and exceptions work, and what each project decides.' },
  'maturity.md': { to: 'framework/maturity', title: 'Maturity model', description: 'Five levels from ad-hoc to optimized, four dimensions, the evidence for each, and how to move up.', figure: ['maturity.svg', 'The five maturity levels, from L1 Ad-hoc and Reactive at the base to L5 Optimized and Autonomous at the top'] },
  'capabilities.md': { to: 'framework/capabilities', title: 'Capability matrix', description: 'Twelve capability domains against the five phases: the skill that covers each, and what stays yours.' },
  'rules.md': { to: 'reference/rules', title: `Rules R1-R${rules.length}`, description: 'Each rule with its reason, what it asks of you, how strongly it is held, how it gets broken, and its exceptions.' },
};
for (const [file, page] of Object.entries(PAGES)) {
  const text = read(join(dirname(framework), file));
  if (!text) throw new Error(`runbook sync: ${file} is missing beside framework.md`);
  const body = text
    .replace(/^# .*\n+/, '')
    .replace(/\]\(([\w-]+\.md)(#[\w-]+)?\)/g, (_, to, hash = '') => (PAGES[to] ? `](${BASE}/${PAGES[to].to}/${hash})` : `](${SOURCE}/${to}${hash})`));
  const at = join(runbook, 'src', 'content', 'docs', `${page.to}.md`);
  mkdirSync(dirname(at), { recursive: true });
  const figure = page.figure ? `[![${page.figure[1]}](${BASE}/diagrams/${page.figure[0]})](${BASE}/diagrams/${page.figure[0]})\n\n` : '';
  writeFileSync(at, `---\ntitle: ${page.title}\ndescription: "${page.description}"\n---\n\n${banner(`references/${file}`)}\n${figure}${body}`);
}

console.log(`runbook sync: ${commands.length} commands, ${skills.length} skills, ${checkers.length} checkers, ${gates.length} gates, ${lanes.length} lanes, ${rules.length} rules`);
