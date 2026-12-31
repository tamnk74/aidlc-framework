#!/usr/bin/env node
// Draw the AI-DLC cycle as SVG images into public/diagrams/:
//   cycle.svg      the whole cycle: start, five phases, five gates, the loop back, every command and skill per phase
//   handoffs.svg   who hands what to whom: roles down the side, phases across, gates between
//   phase-1..5.svg one phase from its first step to its gate: role, command, skill and output of each step
//   connect.svg    what each phase hands the next, and the ways work goes back (follows phases/connect.mdx)
//   maturity.svg   the five maturity levels as a pyramid (the text of each follows references/maturity.md)
// Command and skill names per phase are read from src/generated/catalog.json (written by sync.mjs), so they never
// drift from the framework. The steps, roles and hand-offs are written here from framework.md section 2 and the role pages.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const runbook = join(here, '..');
const out = join(runbook, 'public', 'diagrams');
const catalog = JSON.parse(readFileSync(join(runbook, 'src', 'generated', 'catalog.json'), 'utf8'));
mkdirSync(out, { recursive: true });

// ---- palette: one colour per role, one for the human gates, one for what the AI prepares
const ROLE = {
  'Product Owner': '#b45309',
  Analyst: '#0e7490',
  Designer: '#be185d',
  Architect: '#6d28d9',
  QA: '#15803d',
  Developer: '#1d4ed8',
  Operations: '#475569',
  'AI agent': '#64748b',
  Reviewer: '#0f766e',
  'Release approver': '#9a3412',
};
const GATE = '#b91c1c';
const INK = '#0f172a';
const MUTED = '#475569';
const LINE = '#cbd5e1';
const PAPER = '#ffffff';
const SANS = "system-ui, -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif";
const MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace";

const PHASES = [
  { n: 1, name: 'Analyze', aim: 'Turn an intent into validated requirements, stories and units of work', roles: ['Analyst', 'Product Owner'] },
  { n: 2, name: 'Ideate', aim: 'Write the rest of the spec: screens, architecture, contracts, test cases, plan', roles: ['Designer', 'Architect', 'QA', 'Developer'] },
  { n: 3, name: 'Develop', aim: 'Build each ticket test-first against the frozen spec, in small reviewed batches', roles: ['Developer', 'AI agent'] },
  { n: 4, name: 'Launch', aim: 'Prove the build meets the spec, then ship it safely and undoably', roles: ['QA', 'Designer', 'Operations'] },
  { n: 5, name: 'Curate', aim: 'Run it, learn from it, feed the next cycle', roles: ['Operations', 'Product Owner'] },
];
const GATES = [
  { id: 'G1', name: 'Requirements Signoff', who: 'Product Owner (+ Analyst)', gives: 'brief, stories, units, NFRs' },
  { id: 'G2', name: 'Spec Freeze', who: 'Architect, Product Owner, QA lead, Design lead (UI)', gives: 'frozen spec, contracts, tasks, test cases' },
  { id: 'G3', name: 'Code Review', who: 'a person who did not write the change', gives: 'merged, reviewed tickets' },
  { id: 'G4', name: 'Release Readiness', who: 'Product Owner, QA lead', gives: 'GO / NO-GO, known issues, risk owners' },
  { id: 'G5', name: 'Deployment Approval', who: 'Release approver', gives: 'approved plan; the owner releases' },
];

// ---- the steps of each phase, in order (framework.md section 2). A step with `when` is optional: most features skip it, so it has
// no number, a dashed border, and the condition written on it.
const STEPS = {
  1: [
    { t: 'Start one level up: the product', when: 'several features, or a real doubt that it is worth building', role: 'Product Owner', cmd: ['/aidlc-product', '/aidlc-market', '/aidlc-prd', '/aidlc-epics', '/aidlc-roadmap'], skill: 'aidlc-market-research, product-requirements, epic-breakdown, roadmap-priorities', out: 'Market findings, a PRD, epics with their user stories, one ranked roadmap. The Product Owner approves each; none is a gate. Each epic becomes one feature' },
    { t: 'Plan several initiatives by a date', when: 'a planning round with deadlines, such as a quarter', role: 'Product Owner', cmd: ['/aidlc-planning', '/aidlc-assess', '/aidlc-align', '/aidlc-capacity', '/aidlc-planning-review'], skill: 'aidlc-planning-round, technical-assessment, business-alignment, capacity-check', out: 'For each initiative an assessment by the Architect and an MVP agreed with the business, then team capacity and a readiness verdict. None is a gate' },
    { t: 'State the intent', role: 'Product Owner', cmd: ['/aidlc-new'], skill: 'aidlc-workflow-status', out: 'A feature folder and the lane (feature, small change, bug fix, ...)' },
    { t: 'Gather and extract', role: 'Analyst', cmd: ['/aidlc-extract'], skill: 'aidlc-requirements-extraction', out: 'Sources classified, every statement quoted' },
    { t: 'Synthesize (two or more sources)', role: 'Analyst', cmd: ['/aidlc-synthesize'], skill: 'aidlc-research-synthesis', out: 'One reconciled view, conflicts named' },
    { t: 'Analyze', role: 'Analyst', cmd: ['/aidlc-analyze'], skill: 'aidlc-requirements-analysis', out: 'requirements, user stories (Given/When/Then), units of work' },
    { t: 'Ask what is missing', role: 'AI agent', cmd: ['/aidlc-questions'], skill: 'aidlc-question-sweep', out: 'Questions from a fresh-context analyst; each has an owner' },
    { t: 'Risks and gaps', role: 'Analyst', cmd: ['/aidlc-risks', '/aidlc-gaps'], skill: 'aidlc-risk-identification, aidlc-gap-analysis', out: 'Every risk owned; no high gap left open' },
    { t: 'Brief and validate', role: 'Product Owner', cmd: ['/aidlc-brief', '/aidlc-validate'], skill: 'aidlc-requirements-brief, aidlc-stakeholder-validation', out: 'Requirements brief with the validation decisions' },
    { gate: 0 },
  ],
  2: [
    { t: 'Decide what the brief leaves open', role: 'Architect', cmd: ['/aidlc-decisions', '/aidlc-options', '/aidlc-adr'], skill: 'aidlc-design-decisions, aidlc-adr-records', out: 'Each D-n: options, a critic argues against, a person chooses; key ADRs' },
    { t: 'Design track (UI only)', role: 'Designer', cmd: ['/aidlc-direction', '/aidlc-prototype', '/aidlc-critique'], skill: 'aidlc-visual-direction, screen-specs, html-design, design-critique', out: 'Screen specs and HTML designs, each element traced to a criterion' },
    { t: 'Break down complex work', when: 'the change is too complex to slice into tasks', role: 'Architect', cmd: ['/aidlc-breakdown', '/aidlc-spike'], skill: 'aidlc-technical-breakdown, spike, build-sequence', out: 'Components and the seams between them, answers to what nobody knew, and steps that each leave the system working. A person confirms the cuts and the order' },
    { t: 'Architecture track', role: 'Architect', cmd: ['/aidlc-diagram', '/aidlc-contract'], skill: 'aidlc-architecture-design, diagrams, domain-api-design, threat-model', out: 'Architecture, diagrams, OpenAPI contract per unit, threat model' },
    { t: 'Test track', role: 'QA', cmd: ['/aidlc-ideate'], skill: 'aidlc-test-strategy, aidlc-test-case-design', out: 'Test plan with exit numbers; a case for every Must criterion and NFR' },
    { t: 'One spec per unit', role: 'Developer', cmd: ['/aidlc-spec'], skill: 'aidlc-agent-spec', out: 'A spec an agent can build from, no open questions' },
    { t: 'Plan the work', role: 'Developer', cmd: ['/aidlc-ideate'], skill: 'aidlc-task-breakdown', out: 'Ordered, traced tasks grouped into bolts' },
    { t: 'Run every Ideate check', role: 'AI agent', cmd: ['/aidlc-ideate-check'], skill: 'aidlc-design-critic-agent (validate mode)', out: 'One table of PASS / FAIL, and what the design misses' },
    { gate: 1 },
  ],
  3: [
    { t: 'Slice into tickets', role: 'Developer', cmd: ['/aidlc-tickets'], skill: 'aidlc-ticket-contract', out: 'Criteria with test levels, data, tier, flag, rollback' },
    { t: 'Plan the ticket, a person approves', role: 'Developer', cmd: ['/aidlc-plan'], skill: 'aidlc-task-plan', out: 'A plan approved before the first line of code' },
    { t: 'Write the tests first', role: 'Developer', cmd: ['/aidlc-tests'], skill: 'aidlc-tdd-acceptance', out: 'Failing tests per criterion; the red run is recorded' },
    { t: 'Build', role: 'Developer', cmd: ['/aidlc-build'], skill: 'aidlc-task-implementation, aidlc-agent-run', out: 'Small batch, inside the plan. Tier 1-2 tickets may go to a coder agent in a worktree' },
    { t: 'Mutation check on critical code', role: 'AI agent', cmd: ['/aidlc-mutate'], skill: 'aidlc-mutation-gate', out: 'Tests prove they would fail if the code were wrong' },
    { t: 'Review at its tier', role: 'AI agent', cmd: ['/aidlc-review'], skill: 'aidlc-code-review, aidlc-tier-review', out: 'A fresh-context reviewer reports against the spec; Tier 3 is read line by line' },
    { t: 'Run the Develop check', role: 'AI agent', cmd: ['/aidlc-develop-check'], skill: 'aidlc-delivery-report', out: 'Ticket, plan, test-first, batch and tier checks in one table' },
    { gate: 2 },
  ],
  4: [
    { t: 'Collect the release candidate', role: 'Operations', cmd: ['/aidlc-rc'], skill: 'aidlc-release-candidate', out: 'Manifest of merged tickets, flags, rollbacks; release notes' },
    { t: 'Assure it', role: 'QA', cmd: ['/aidlc-assure'], skill: 'aidlc-release-assurance (+ release critic agent)', out: 'Full suite on this exact candidate; gaps become tests' },
    { t: 'Execute the tests, judge from the spec', role: 'QA', cmd: ['/aidlc-launch'], skill: 'aidlc-test-execution, aidlc-release-readiness', out: 'Results, defects, design review, a GO / NO-GO recommendation' },
    { gate: 3 },
    { t: 'Review the design on the running build (UI only)', role: 'Designer', cmd: [], skill: 'aidlc-design-traceability (verify mode)', out: 'MATCH or MISMATCH for every screen and state, recorded for the readiness report' },
    { t: 'Plan the release and its undo', role: 'Operations', cmd: ['/aidlc-release-plan', '/aidlc-pipeline', '/aidlc-migration', '/aidlc-rollback'], skill: 'aidlc-deployment-plan, pipeline-change, state-migration', out: 'Deployment plan; rollback rehearsed on this candidate' },
    { gate: 4 },
    { t: 'Validate after the release', role: 'Operations', cmd: ['/aidlc-rollout', '/aidlc-smoke', '/aidlc-flags', '/aidlc-launch-check'], skill: 'aidlc-release-validation', out: 'Smoke test on the live ring; every flag fully on gets a removal ticket' },
  ],
  5: [
    { t: 'Watch the signals', role: 'Operations', cmd: ['/aidlc-dashboard', '/aidlc-logs'], skill: 'aidlc-log-analysis, aidlc-delivery-metrics', out: 'Errors and latency against a saved baseline' },
    { t: 'Handle an incident', role: 'Operations', cmd: ['/aidlc-triage', '/aidlc-rca', '/aidlc-pir'], skill: 'aidlc-incident-response (+ triage agent, read-only)', out: 'Hypothesis with evidence; the owner mitigates and accepts the root cause; post-incident review' },
    { t: 'Learn', role: 'Developer', cmd: ['/aidlc-learn', '/aidlc-skillify'], skill: 'aidlc-learn-loop', out: 'A rule with fixtures, proposed until a person accepts it' },
    { t: 'Keep it true', role: 'Developer', cmd: ['/aidlc-docs', '/aidlc-instructions', '/aidlc-debt', '/aidlc-perf'], skill: 'aidlc-living-docs, instruction-review, tech-debt', out: 'Docs matching the code, reviewed instructions, ranked debt' },
    { t: 'Review the cycle', role: 'Operations', cmd: ['/aidlc-metrics', '/aidlc-curate-check'], skill: 'aidlc-retrospective, aidlc-ops-feedback-loop', out: 'Metrics, retrospective actions, the improvement backlog' },
    { t: 'Rank the backlog and start again', role: 'Product Owner', cmd: ['/aidlc-new'], skill: 'aidlc-workflow-status', out: 'The top item becomes the next intent' },
  ],
};

// ---- tiny SVG toolkit
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const wrap = (s, max) => {
  const lines = [];
  let cur = '';
  for (const w of String(s).split(/\s+/)) {
    if (cur && (cur + ' ' + w).length > max) {
      lines.push(cur);
      cur = w;
    } else cur = cur ? cur + ' ' + w : w;
  }
  if (cur) lines.push(cur);
  return lines;
};
const text = (x, y, s, { size = 13, weight = 400, fill = INK, anchor = 'start', mono = false, italic = false } = {}) =>
  `<text x="${x}" y="${y}" font-family="${mono ? MONO : SANS}" font-size="${size}" font-weight="${weight}" fill="${fill}" text-anchor="${anchor}"${italic ? ' font-style="italic"' : ''}>${esc(s)}</text>`;
const lines = (x, y, arr, o = {}) => arr.map((l, i) => text(x, y + i * ((o.size ?? 13) + 4), l, o)).join('');
const rect = (x, y, w, h, { fill = PAPER, stroke = LINE, r = 10, sw = 1, dash = '' } = {}) =>
  `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"${dash ? ` stroke-dasharray="${dash}"` : ''}/>`;
const chipW = (s, size = 11, mono = true) => Math.ceil(s.length * (mono ? size * 0.61 : size * 0.56)) + 14;
const chip = (x, y, s, { fill = '#f1f5f9', color = INK, mono = true, size = 11 } = {}) => {
  const w = chipW(s, size, mono);
  return { w, svg: rect(x, y, w, 20, { fill, stroke: 'none', r: 10 }) + text(x + 7, y + 14, s, { size, fill: color, mono }) };
};
/** Chips wrapped inside a width; returns svg and the height used. */
const chips = (x, y, items, width, opt = {}) => {
  let cx = x;
  let cy = y;
  let svg = '';
  for (const it of items) {
    const c = chip(0, 0, it, opt);
    if (cx + c.w > x + width && cx > x) {
      cx = x;
      cy += 26;
    }
    svg += chip(cx, cy, it, opt).svg;
    cx += c.w + 6;
  }
  return { svg, h: cy + 20 - y };
};
const roleChip = (x, y, role) => {
  const w = Math.ceil(role.length * 6.4) + 18;
  return { w, svg: rect(x, y, w, 20, { fill: ROLE[role], stroke: 'none', r: 10 }) + text(x + 9, y + 14, role, { size: 11, weight: 600, fill: '#fff' }) };
};
const diamond = (cx, cy, r, label) =>
  `<polygon points="${cx},${cy - r} ${cx + r},${cy} ${cx},${cy + r} ${cx - r},${cy}" fill="${GATE}"/>` + text(cx, cy + 5, label, { size: 14, weight: 700, fill: '#fff', anchor: 'middle' });
const DEFS = `<defs>
  <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="${MUTED}"/></marker>
  <marker id="arrowRed" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="${GATE}"/></marker>
</defs>`;
const svgDoc = (w, h, title, desc, body) =>
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" role="img" aria-labelledby="t d">
<title id="t">${esc(title)}</title><desc id="d">${esc(desc)}</desc>
${DEFS}
<rect width="${w}" height="${h}" fill="#f8fafc"/>
${body}
</svg>
`;
const save = (name, svg) => writeFileSync(join(out, name), svg);
const legend = (x, y) =>
  rect(x, y, 14, 14, { fill: '#e2e8f0', stroke: '#94a3b8', r: 4 }) + text(x + 22, y + 12, 'the AI prepares', { size: 12, fill: MUTED }) +
  `<polygon points="${x + 150},${y + 7} ${x + 158},${y - 1} ${x + 166},${y + 7} ${x + 158},${y + 15}" fill="${GATE}"/>` +
  text(x + 174, y + 12, 'a person decides, in their own words (R4)', { size: 12, fill: MUTED });
const legendOptional = (x, y) =>
  rect(x, y, 14, 14, { fill: '#fff', stroke: MUTED, r: 4, dash: '3 2' }) + text(x + 22, y + 12, 'optional: most features skip it', { size: 12, fill: MUTED });

const cmdsOf = (n) => catalog.commands.filter((c) => c.phase === n).map((c) => c.name);
const skillsOf = (n) => catalog.skills.filter((s) => s.phase === n).map((s) => s.name.replace(/^aidlc-/, ''));

// =====================================================================================================
// 1. cycle.svg
// =====================================================================================================
function cycle() {
  const W = 1820;
  const colW = 292;
  const gap = 62;
  const x0 = 50;
  const top = 262;
  const colX = (i) => x0 + i * (colW + gap);
  const cards = PHASES.map((p, i) => {
    const x = colX(i);
    const cmds = cmdsOf(p.n);
    const skills = skillsOf(p.n);
    let y = top;
    let svg = '';
    const head = 70;
    // header
    svg += `<rect x="${x}" y="${y}" width="${colW}" height="${head}" rx="12" fill="${INK}"/>`;
    svg += text(x + 16, y + 28, `${p.n}  ${p.name}`, { size: 20, weight: 700, fill: '#fff' });
    svg += lines(x + 16, y + 48, wrap(p.aim, 44), { size: 11, fill: '#cbd5e1' });
    y += head + 14;
    // roles
    svg += text(x, y + 10, 'ROLES', { size: 10, weight: 700, fill: MUTED });
    let rx = x;
    let ry = y + 18;
    for (const r of p.roles) {
      const c = roleChip(rx, ry, r);
      if (rx + c.w > x + colW) {
        rx = x;
        ry += 26;
      }
      svg += roleChip(rx, ry, r).svg;
      rx += c.w + 6;
    }
    y = ry + 36;
    // commands
    svg += text(x, y + 10, `COMMANDS (${cmds.length})`, { size: 10, weight: 700, fill: MUTED });
    const cc = chips(x, y + 18, cmds, colW, { fill: '#e0f2fe', color: '#075985' });
    svg += cc.svg;
    y += 18 + cc.h + 16;
    // skills
    svg += text(x, y + 10, `SKILLS (${skills.length})`, { size: 10, weight: 700, fill: MUTED });
    const sc = chips(x, y + 18, skills, colW, { fill: '#f1f5f9', color: '#334155', size: 10 });
    svg += sc.svg;
    y += 18 + sc.h + 14;
    return { svg, bottom: y };
  });
  const bottom = Math.max(...cards.map((c) => c.bottom)) + 10;
  const cardH = bottom - top;
  let body = '';
  // title
  body += text(50, 56, 'The AI-DLC cycle', { size: 34, weight: 700 });
  body += text(50, 84, 'From one intent to production and back: five phases, five human gates, one ID thread (R12).', { size: 15, fill: MUTED });
  body += legend(50, 104);
  // start node, centred above the first phase, and the loop back along the top
  const c0 = colX(0) + colW / 2;
  body += rect(c0 - 125 - 40, 146, 250, 52, { fill: '#fef3c7', stroke: ROLE['Product Owner'], r: 26, sw: 2 });
  body += text(c0 - 40, 168, 'START: an intent', { size: 14, weight: 700, fill: '#92400e', anchor: 'middle' });
  body += text(c0 - 40, 186, '"who wants what, and why"  ·  /aidlc-new', { size: 11, fill: '#92400e', anchor: 'middle' });
  body += `<path d="M${c0 - 40} 198 V${top - 8}" fill="none" stroke="${MUTED}" stroke-width="1.8" marker-end="url(#arrow)"/>`;
  const loopY = 224;
  body += `<path d="M${colX(4) + colW / 2} ${top - 8} V${loopY} H${c0 + 60} V${top - 8}" fill="none" stroke="${MUTED}" stroke-width="1.8" stroke-dasharray="6 5" marker-end="url(#arrow)"/>`;
  body += rect(colX(2) + colW / 2 - 330, loopY - 15, 660, 30, { fill: '#fff', stroke: LINE, r: 15 });
  body += text(colX(2) + colW / 2, loopY + 5, 'Feedback, incidents and debt → improvement backlog → Product Owner ranks → /aidlc-new', { size: 12, fill: MUTED, anchor: 'middle' });
  // cards, backgrounds first
  PHASES.forEach((_, i) => {
    body += rect(colX(i) - 8, top - 8, colW + 16, cardH + 16, { fill: '#ffffff', stroke: LINE, r: 14 });
  });
  body += cards.map((c) => c.svg).join('');
  // gates between phases + after Curate
  const gy = top + 35;
  GATES.forEach((g, i) => {
    const gx = i < 4 ? colX(i) + colW + gap / 2 : colX(4) + colW + gap / 2 + 4;
    if (i < 4) {
      body += `<line x1="${gx}" y1="${gy + 22}" x2="${gx}" y2="${top + cardH}" stroke="${GATE}" stroke-width="1.4" stroke-dasharray="4 5"/>`;
    }
    body += diamond(gx, gy, 21, g.id);
  });
  // gate legend under cards
  const ly = top + cardH + 34;
  body += text(50, ly, 'THE FIVE GATES', { size: 12, weight: 700, fill: GATE });
  const gw = 340;
  let legendH = 0;
  GATES.forEach((g, i) => {
    const gx = 50 + i * (gw + 12);
    const wa = wrap(g.who, 34);
    const wb = wrap(g.gives, 34);
    const h = 66 + wa.length * 15 + 12 + wb.length * 15 + 12;
    legendH = Math.max(legendH, h);
    body += rect(gx, ly + 12, gw, h, { fill: '#fff', stroke: '#fecaca', r: 10 });
    body += diamond(gx + 26, ly + 40, 15, g.id);
    body += text(gx + 50, ly + 36, g.name, { size: 14, weight: 700 });
    body += text(gx + 50, ly + 52, i === 4 ? 'end of the cycle' : `end of ${PHASES[i].name}`, { size: 11, fill: MUTED });
    body += text(gx + 14, ly + 84, 'Approves', { size: 11, weight: 700, fill: MUTED });
    body += lines(gx + 80, ly + 84, wa, { size: 11 });
    const hy2 = ly + 84 + wa.length * 15 + 12;
    body += text(gx + 14, hy2, 'Hands on', { size: 11, weight: 700, fill: MUTED });
    body += lines(gx + 80, hy2, wb, { size: 11 });
  });
  // lanes + rules
  const by = ly + legendH + 50;
  body += text(50, by, 'LANES: pick the smallest that fits and say which', { size: 12, weight: 700, fill: MUTED });
  let lx = 50;
  for (const l of catalog.lanes) {
    const c = chip(lx, by + 10, l.lane, { fill: '#e2e8f0', color: INK, mono: false, size: 12 });
    body += c.svg;
    lx += c.w + 8;
  }
  const rulesY = by + 52;
  body += text(50, rulesY, 'RULES THAT HOLD ALL THE WAY ROUND', { size: 12, weight: 700, fill: MUTED });
  const rr = catalog.rules.map((r) => `${r.id} ${r.title}`);
  const rc = chips(50, rulesY + 10, rr, W - 100, { fill: '#fff', color: MUTED, mono: false, size: 11 });
  body += rc.svg;
  const H = rulesY + 10 + rc.h + 40;
  save('cycle.svg', svgDoc(W, H, 'The AI-DLC cycle', 'An intent enters Analyze, passes five phases and five human gates, reaches production, and feeds the next intent through the improvement backlog. Each phase lists its roles, commands and skills.', body));
}

// =====================================================================================================
// 2. handoffs.svg: the relay, one row per hand-off: who -> what (and how) -> who
// =====================================================================================================
const HANDOFFS = [
  { ph: 1, from: ['Product Owner'], to: ['Analyst'], what: 'The intent', items: 'Who wants what outcome, and why, in one or two sentences. It may come from a person, an issue, an approved epic, a defect pattern or the backlog.', how: '/aidlc-new <intent> opens the feature folder and picks the lane' },
  { ph: 1, from: ['Analyst', 'AI agent'], to: ['Product Owner'], what: 'Requirements, stories, units and the brief', items: 'Every statement quoted to a source. Stories as Given/When/Then. Questions closed or owned. Risks owned, no high gap open.', how: '/aidlc-brief  /aidlc-validate  /aidlc-questions' },
  { gate: 0, ph: 1, from: ['Product Owner'], to: ['Architect', 'Designer', 'QA'], what: 'G1 approved', items: 'Validated requirements: brief, stories, units of work and NFRs with numbers. Ideate starts in parallel.', how: '/aidlc-gate G1 NNN. The Product Owner says "G1 approved" (R4).' },
  { ph: 2, from: ['Designer'], to: ['Architect', 'QA', 'Developer'], what: 'Screen specs and HTML designs (UI only)', items: 'Every element traced to a criterion, and every state a screen can be in.', how: '/aidlc-prototype  design_trace.py PASS' },
  { ph: 2, from: ['Architect', 'AI agent'], to: ['Developer', 'QA'], what: 'Decisions, architecture, contracts, threat model', items: 'Each D-n chosen by a person after a critic argued against it. ADRs. One contract per unit. Threats with mitigations and proofs. Complex work only: components, seams and the build order.', how: '/aidlc-decisions  /aidlc-contract  /aidlc-diagram  /aidlc-adr  /aidlc-breakdown' },
  { ph: 2, from: ['QA'], to: ['Developer', 'Architect'], what: 'Test strategy and test cases', items: 'A case for every Must criterion and NFR, written before any code. Exit criteria with numbers.', how: '/aidlc-ideate  /aidlc-ideate-check' },
  { gate: 1, ph: 2, from: ['Architect', 'Product Owner', 'QA', 'Designer'], to: ['Developer'], what: 'G2 Spec Freeze', items: 'One spec per unit with no open questions, and ordered tasks. From now on a change needs a change request (R3).', how: '/aidlc-gate G2 NNN UOW-n  /aidlc-spec  /aidlc-cr' },
  { ph: 3, from: ['Developer', 'AI agent'], to: ['Reviewer'], what: 'A ticket ready for review', items: 'A diff inside the approved plan, a red then green test run, the mutation result and the reviewer agent\'s findings. A coder agent may build Tier 1-2 tickets in a worktree.', how: '/aidlc-review  /aidlc-develop-check  /aidlc-gate G3 NNN T-nnn' },
  { gate: 2, ph: 3, from: ['Reviewer'], to: ['Operations', 'QA'], what: 'G3 Code Review', items: 'Merged, reviewed tickets. The reviewer did not write the change (R6); Tier 3 is read line by line. Then the owner asks for the commit.', how: 'The reviewer says it in their own words' },
  { ph: 4, from: ['Operations'], to: ['QA'], what: 'The release candidate', items: 'A manifest of merged tickets with their flags and rollbacks, and the release notes.', how: '/aidlc-rc' },
  { ph: 4, from: ['QA', 'Designer'], to: ['Product Owner', 'Operations'], what: 'Release readiness report', items: 'The full suite on this exact candidate, defects, the design review, and a GO / NO-GO recommendation with known issues and risk owners.', how: '/aidlc-assure  /aidlc-launch  /aidlc-gate G4 NNN' },
  { gate: 3, ph: 4, from: ['Product Owner', 'QA'], to: ['Operations'], what: 'G4 Release Readiness', items: 'The recommendation and the known issues, each with a named owner.', how: 'The Product Owner and the QA lead say it' },
  { ph: 4, from: ['Operations'], to: ['Release approver'], what: 'The deployment plan', items: 'Rollback rehearsed on this candidate, pipeline and migration checks, runbooks.', how: '/aidlc-release-plan  /aidlc-rollback  /aidlc-pipeline  /aidlc-gate G5 NNN' },
  { gate: 4, ph: 4, from: ['Release approver'], to: ['Operations'], what: 'G5 Deployment Approval', items: 'The owner asks for the merge and releases it themselves; the AI never deploys (R9). Operations then validates the live system.', how: '/aidlc-rollout  /aidlc-smoke  /aidlc-flags  /aidlc-launch-check' },
  { ph: 5, from: ['Operations', 'AI agent'], to: ['Product Owner'], what: 'The improvement backlog', items: 'Feedback, post-incident actions and debt, each with its evidence, plus the rules learned (proposed until a person accepts them).', how: '/aidlc-dashboard  /aidlc-triage  /aidlc-rca  /aidlc-pir  /aidlc-learn' },
  { ph: 5, from: ['Product Owner'], to: ['Analyst'], what: 'The next intent', items: 'The top backlog item becomes the next intent, and the cycle starts again at Analyze.', how: '/aidlc-new <item>', loop: true },
];

function handoffs() {
  const W = 1500;
  const xBand = 40;
  const bandW = 46;
  const xFrom = 106;
  const colRole = 190;
  const xMid = 340;
  const midW = 770;
  const xTo = 1160;
  const top = 150;
  const gap = 14;
  const rows = HANDOFFS.map((r) => {
    const items = wrap(r.items, 108);
    const how = wrap(r.how, 112);
    const mid = 14 + 20 + items.length * 16 + 8 + how.length * 15 + 12;
    const side = Math.max(r.from.length, r.to.length) * 26 + 30;
    return { ...r, items, how, h: Math.max(84, mid, side) };
  });
  let y = top;
  rows.forEach((r) => {
    r.y = y;
    y += r.h + gap;
  });
  const H = y + 60;
  let body = '';
  body += text(40, 54, 'Who hands what to whom', { size: 34, weight: 700 });
  body += text(40, 82, 'The relay from the first intent to the next one. Each row is a hand-off: who gives, what they give, how it is checked, and who receives it.', { size: 15, fill: MUTED });
  body += legend(40, 104);
  // phase bands
  PHASES.forEach((p) => {
    const rs = rows.filter((r) => r.ph === p.n);
    if (!rs.length) return;
    const y0 = rs[0].y;
    const y1 = rs[rs.length - 1].y + rs[rs.length - 1].h;
    body += `<rect x="${xBand}" y="${y0}" width="${bandW}" height="${y1 - y0}" rx="10" fill="${INK}"/>`;
    body += `<text transform="translate(${xBand + 29},${(y0 + y1) / 2}) rotate(-90)" font-family="${SANS}" font-size="16" font-weight="700" fill="#fff" text-anchor="middle">${p.n}  ${esc(p.name)}</text>`;
  });
  const roleStack = (x, y0, list) => list.map((r, i) => roleChip(x, y0 + i * 26, r).svg).join('');
  rows.forEach((r, i) => {
    const isGate = r.gate !== undefined;
    const stroke = isGate ? GATE : LINE;
    body += rect(xFrom - 8, r.y, W - xFrom - 32, r.h, { fill: isGate ? '#fef2f2' : '#fff', stroke, r: 12, sw: isGate ? 2 : 1 });
    // from
    body += text(xFrom + 4, r.y + 14, 'FROM', { size: 9, weight: 700, fill: MUTED });
    body += roleStack(xFrom + 4, r.y + 20, r.from);
    // arrow from -> middle
    const my = r.y + r.h / 2;
    body += `<path d="M${xFrom + colRole - 20} ${my} H${xMid - 8}" stroke="${isGate ? GATE : MUTED}" stroke-width="2" marker-end="url(#${isGate ? 'arrowRed' : 'arrow'})"/>`;
    // middle
    if (isGate) body += diamond(xMid + 26, r.y + 36, 22, 'G' + (r.gate + 1));
    const mx = isGate ? xMid + 62 : xMid + 8;
    body += text(mx, r.y + 26, r.what, { size: 16, weight: 700, fill: isGate ? GATE : INK });
    body += lines(mx, r.y + 46, r.items, { size: 12 });
    const hy = r.y + 46 + r.items.length * 16 + 8;
    body += lines(mx, hy, r.how, { size: 11, mono: true, fill: '#075985' });
    // arrow middle -> to
    body += `<path d="M${xMid + midW + 8} ${my} H${xTo - 10}" stroke="${isGate ? GATE : MUTED}" stroke-width="2" marker-end="url(#${isGate ? 'arrowRed' : 'arrow'})"/>`;
    // to
    body += text(xTo + 4, r.y + 14, 'TO', { size: 9, weight: 700, fill: MUTED });
    body += roleStack(xTo + 4, r.y + 20, r.to);
    if (r.loop) body += text(xTo + 4, r.y + r.h - 8, '↻ back to row 1', { size: 11, weight: 600, fill: MUTED });
  });
  // footer
  const fy = y + 4;
  body += rect(40, fy - 10, W - 80, 40, { fill: INK, r: 12 });
  body += text(60, fy + 15, 'Behind every hand-off the AI prepares an evidence pack. A person approves it in their own words, and Claude records exactly that (R4).', { size: 13, fill: '#fff', weight: 600 });
  save('handoffs.svg', svgDoc(W, fy + 60, 'Who hands what to whom in the AI-DLC cycle', 'The relay from the first intent to the next. Each row is a hand-off: the giving roles, what they hand over, how it is checked, and the receiving roles. Red rows are the five human gates.', body));
}

// =====================================================================================================
// 3. phase-N.svg: one phase, step by step
// =====================================================================================================
function phase(p) {
  const W = 1320;
  const steps = STEPS[p.n];
  const rowH = 96;
  const optH = 118;
  const gateH = 120;
  const top = 168;
  let y = top;
  let body = '';
  const placed = [];
  let n = 0;
  for (const s of steps) {
    const wrapped = s.cmd && chips(0, 0, s.cmd, 580).h > 30 ? 22 : 0; // a second line of commands makes the row taller
    const h = (s.gate !== undefined ? gateH : s.when ? optH : rowH) + wrapped;
    placed.push({ s, y, h, n: s.gate === undefined && !s.when ? ++n : 0 });
    y += h + 26;
  }
  const H = y + 140;
  body += text(40, 54, `${p.n}  ${p.name}`, { size: 34, weight: 700 });
  body += text(40, 82, p.aim, { size: 15, fill: MUTED });
  body += legend(40, 104);
  if (steps.some((s) => s.when)) body += legendOptional(500, 104);
  let rx = 40;
  body += text(rx, 146, 'ROLES', { size: 10, weight: 700, fill: MUTED });
  rx += 52;
  for (const r of p.roles) {
    const c = roleChip(rx, 132, r);
    body += c.svg;
    rx += c.w + 8;
  }
  body += `<rect x="560" y="126" width="${W - 600}" height="30" rx="15" fill="#fff" stroke="${LINE}"/>`;
  body += text(580, 146, `${cmdsOf(p.n).length} commands · ${skillsOf(p.n).length} skills in this phase`, { size: 12, fill: MUTED });
  // column headers
  const xRole = 40;
  const xBody = 214;
  const xOut = 820;
  placed.forEach(({ s, y: yy, h, n: num }, idx) => {
    if (s.gate !== undefined) {
      const g = GATES[s.gate];
      body += rect(xRole, yy, W - 80, h, { fill: '#fef2f2', stroke: GATE, r: 14, sw: 2 });
      body += diamond(xRole + 60, yy + h / 2, 34, g.id);
      body += text(xBody - 30, yy + 36, `${g.id}  ${g.name}`, { size: 20, weight: 700, fill: GATE });
      body += text(xBody - 30, yy + 60, `A person decides: ${g.who}`, { size: 13 });
      body += text(xBody - 30, yy + 82, `Run /aidlc-gate ${g.id} NNN for the evidence pack. Claude records only the words the person says.`, { size: 12, fill: MUTED });
      body += text(xBody - 30, yy + 102, `Hands on: ${g.gives}`, { size: 12, weight: 700, fill: INK });
    } else {
      const col = ROLE[s.role];
      const down = s.when ? 20 : 0; // the condition takes a line of its own under the title
      body += rect(xRole, yy, W - 80, h, s.when ? { fill: '#fff', stroke: MUTED, r: 12, dash: '6 5' } : { fill: '#fff', stroke: LINE, r: 12 });
      if (!s.when) body += `<rect x="${xRole}" y="${yy}" width="8" height="${h}" rx="4" fill="${col}"/>`;
      body += s.when
        ? `<circle cx="${xRole + 38}" cy="${yy + 30}" r="15" fill="#fff" stroke="${col}" stroke-width="1.8" stroke-dasharray="4 3"/>` + text(xRole + 38, yy + 35, '+', { size: 17, weight: 700, fill: col, anchor: 'middle' })
        : `<circle cx="${xRole + 38}" cy="${yy + 30}" r="15" fill="${col}"/>` + text(xRole + 38, yy + 36, String(num), { size: 15, weight: 700, fill: '#fff', anchor: 'middle' });
      body += text(xRole + 14, yy + 66, s.role === 'AI agent' ? 'AI agent' : s.role, { size: 11, weight: 700, fill: col });
      body += text(xBody, yy + 28, s.t, { size: 16, weight: 700 });
      if (s.when) body += text(xBody, yy + 47, `Optional. Only when: ${s.when}`, { size: 12, fill: MUTED, italic: true });
      const cc = chips(xBody, yy + 40 + down, s.cmd, 580, { fill: '#e0f2fe', color: '#075985' });
      body += cc.svg;
      body += lines(xBody, yy + 40 + down + cc.h + 16, wrap(s.skill, 84), { size: 11, fill: MUTED, mono: true });
      body += text(xOut - 10, yy + 28, 'PRODUCES', { size: 10, weight: 700, fill: MUTED });
      body += lines(xOut - 10, yy + 46, wrap(s.out, 62), { size: 12 });
    }
    if (idx < placed.length - 1) {
      const ax = W / 2;
      body += `<path d="M${ax} ${yy + h} V${yy + h + 26}" stroke="${s.gate !== undefined ? GATE : MUTED}" stroke-width="2" marker-end="url(#${s.gate !== undefined ? 'arrowRed' : 'arrow'})"/>`;
    }
  });
  // hand-off banner
  const hy = y + 8;
  const g = GATES[p.n === 4 ? 4 : p.n - 1];
  const next = {
    1: 'Architect, Designer (UI) and QA start Ideate in parallel with the brief, stories, units and NFRs.',
    2: 'The Developer builds from the frozen spec. From now on a change needs /aidlc-cr (R3).',
    3: 'When every ticket in scope is merged, Operations collects the release candidate and QA assures it.',
    4: 'The owner asks for the merge and releases it themselves (R9). Operations then validates and hands the live system to Curate.',
    5: 'Feedback, incident actions and debt go to the improvement backlog. The Product Owner ranks it, and the top item becomes /aidlc-new.',
  }[p.n];
  body += rect(40, hy, W - 80, 66, { fill: INK, r: 12 });
  body += text(64, hy + 28, p.n === 5 ? 'HAND-OFF, AND THE LOOP BACK' : `HAND-OFF AFTER ${g.id}`, { size: 11, weight: 700, fill: '#94a3b8' });
  body += lines(64, hy + 48, wrap(next, 140), { size: 14, fill: '#fff', weight: 600 });
  save(`phase-${p.n}.svg`, svgDoc(W, hy + 106, `Phase ${p.n} ${p.name}`, `${p.aim}. Steps in order, with the role, command, skill and output of each, ending at its gate.${steps.filter((s) => s.when).map((s) => ` Optional step: ${s.t}, only when ${s.when}.`).join('')}`, body));
}

// =====================================================================================================
// 4. maturity.svg: the five levels, the highest at the top
// =====================================================================================================
const LEVELS = [
  { id: 'L5', name: 'Optimized & Autonomous', fill: '#6d28d9', ai: 'Proposes what to build; carries approved work between gates', people: 'Set direction, judge ethics and risk', gives: 'A direction: mostly yours to build' },
  { id: 'L4', name: 'Managed & Intelligent', fill: '#1d4ed8', ai: 'Works through most of the workflow', people: 'Govern and handle exceptions', gives: 'Measures, learn loop, audit; you bring the baseline' },
  { id: 'L3', name: 'Defined & Standardized', fill: '#0f766e', ai: 'Drafts and checks in every phase', people: 'Lead design and every critical decision', gives: 'Lanes, gates, checkers, guard, context store' },
  { id: 'L2', name: 'Initially Managed', fill: '#b45309', ai: 'Speeds up single tasks', people: 'Do most of the work and deciding', gives: 'Starting policy, definition of done, review' },
  { id: 'L1', name: 'Ad-hoc & Reactive', fill: '#b91c1c', ai: 'Little, or each person on their own', people: 'Decide from personal experience', gives: 'Where everyone starts' },
];

function maturity() {
  const W = 1320;
  const top = 168;
  const rowH = 96;
  const gap = 8;
  const cx = 330;
  const half = (i) => 70 + i * 44; // half the width of the pyramid at the top edge of row i
  const xAi = 660;
  const xGives = 990;
  let body = '';
  body += text(40, 54, 'AI-DLC maturity model', { size: 34, weight: 700 });
  body += text(40, 82, 'How well AI is built into the work, not how much of it is used. A person approves every gate at every level.', { size: 15, fill: MUTED });
  body += text(xAi, top - 24, 'AI DOES / PEOPLE DO', { size: 11, weight: 700, fill: MUTED });
  body += text(xGives, top - 24, 'WHAT THE FRAMEWORK GIVES', { size: 11, weight: 700, fill: MUTED });
  LEVELS.forEach((l, i) => {
    const y = top + i * (rowH + gap);
    const a = half(i);
    const b = half(i + 1) - (44 * gap) / (rowH + gap);
    body += rect(cx + b + 16, y, W - 40 - cx - b - 16, rowH, { fill: '#fff', stroke: LINE, r: 12 });
    body += `<polygon points="${cx - a},${y} ${cx + a},${y} ${cx + b},${y + rowH} ${cx - b},${y + rowH}" fill="${l.fill}"/>`;
    body += text(cx, y + 42, l.id, { size: 26, weight: 700, fill: '#fff', anchor: 'middle' });
    body += lines(cx, y + 66, wrap(l.name, i === 0 ? 14 : 30), { size: i === 0 ? 11 : 13, weight: 600, fill: '#fff', anchor: 'middle' });
    body += lines(xAi, y + 28, wrap(l.ai, 44), { size: 12 });
    body += lines(xAi, y + 66, wrap(l.people, 44), { size: 12, fill: MUTED });
    body += lines(xGives, y + 40, wrap(l.gives, 38), { size: 12, weight: 600 });
  });
  const fy = top + LEVELS.length * (rowH + gap) + 16;
  body += rect(40, fy, W - 80, 66, { fill: INK, r: 12 });
  body += text(64, fy + 28, 'ASSESSED ON FOUR DIMENSIONS, ONE PROJECT AT A TIME', { size: 11, weight: 700, fill: '#94a3b8' });
  body += text(64, fy + 50, 'Process · People · Technology · Data & Intelligence. The project is at its lowest dimension, and no level is skipped.', { size: 14, weight: 600, fill: '#fff' });
  save('maturity.svg', svgDoc(W, fy + 106, 'AI-DLC maturity model', `Five levels, from the base up. ${[...LEVELS].reverse().map((l) => `${l.id} ${l.name}: AI ${l.ai.toLowerCase()}; people ${l.people.toLowerCase()}.`).join(' ')}`, body));
}

// =====================================================================================================
// 5. connect.svg: forward by file, back by file
// =====================================================================================================
const FORWARD = [
  { gate: 'G1', what: 'Requirements brief, stories, units' },
  { gate: 'G2', what: 'Design note, ADRs, contracts, specs, test cases' },
  { gate: 'G3', what: 'Reviewed changes, each with tier, flag and rollback' },
  { gate: 'G4 G5', what: 'A running release and a way back' },
];
const BACK = [
  { from: 1, to: 0, what: 'open question (OQ-n)' },
  { from: 2, to: 1, what: 'change request (CR-nnn)' },
  { from: 3, to: 2, what: 'defect (DEF-nnnn)' },
  { from: 4, to: 0, what: 'next intent, and a rule for every later agent' },
];

function connect() {
  const W = 1500;
  const boxW = 180;
  const gapW = 130;
  const x = (i) => 40 + i * (boxW + gapW);
  const top = 190;
  const boxH = 84;
  const mid = top + boxH / 2;
  const bottom = top + boxH;
  let body = '';
  body += text(40, 54, 'How the phases connect', { size: 34, weight: 700 });
  body += text(40, 82, 'Forward and back, work moves as a file that somebody owns.', { size: 15, fill: MUTED });
  body += text(40, 120, 'Solid arrows go forward through a gate. Dashed arrows go back to the owner of the decision.', { size: 12, fill: MUTED });
  PHASES.forEach((p, i) => {
    body += rect(x(i), top, boxW, boxH, { fill: INK, stroke: 'none', r: 12 });
    body += text(x(i) + boxW / 2, mid + 7, `${p.n}  ${p.name}`, { size: 20, weight: 700, fill: '#fff', anchor: 'middle' });
  });
  FORWARD.forEach((f, i) => {
    const a = x(i) + boxW;
    const c = a + gapW / 2;
    body += `<path d="M${a} ${mid} H${x(i + 1) - 6}" stroke="${GATE}" stroke-width="2.2" marker-end="url(#arrowRed)"/>`;
    body += diamond(c, mid, 26, '');
    body += text(c, mid + 4, f.gate, { size: f.gate.length > 2 ? 10 : 14, weight: 700, fill: '#fff', anchor: 'middle' });
    body += lines(c, top - 38, wrap(f.what, 30), { size: 11, weight: 600, anchor: 'middle' });
  });
  BACK.forEach((b) => {
    const depth = bottom + (b.from - b.to > 1 ? 130 : 52);
    const sx = x(b.from) + boxW / 2 - 30;
    const ex = x(b.to) + boxW / 2 + (b.from - b.to > 1 ? -30 : 30);
    body += `<path d="M${sx} ${bottom} V${depth} H${ex} V${bottom + 8}" fill="none" stroke="${MUTED}" stroke-width="1.8" stroke-dasharray="6 5" marker-end="url(#arrow)"/>`;
    const label = b.what;
    const cx = (sx + ex) / 2;
    const w = chipW(label, 12, false) + 16;
    body += rect(cx - w / 2, depth - 13, w, 26, { fill: '#fff', stroke: LINE, r: 13 });
    body += text(cx, depth + 4, label, { size: 12, anchor: 'middle' });
  });
  save('connect.svg', svgDoc(W, bottom + 180, 'How the AI-DLC phases connect', `Forward: ${FORWARD.map((f, i) => `${PHASES[i].name} hands ${PHASES[i + 1].name} ${f.what} at ${f.gate}`).join('; ')}. Back: ${BACK.map((b) => `${PHASES[b.from].name} returns a ${b.what} to ${PHASES[b.to].name}`).join('; ')}.`, body));
}

cycle();
handoffs();
PHASES.forEach(phase);
connect();
maturity();
console.log('diagrams: cycle, handoffs, phase-1..5, connect, maturity written to public/diagrams/');
