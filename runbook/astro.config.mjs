// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';

// The AI-DLC framework's runbook. Published on GitHub Pages by .github/workflows/pages.yml; `pnpm dev` serves it locally.
// `site` and `base` follow the repository (https://tamnk74.github.io/aidlc-framework/); change both if it moves.
export default defineConfig({
  site: 'https://tamnk74.github.io',
  base: '/aidlc-framework',
  server: { host: '127.0.0.1', port: 4321 },
  integrations: [
    starlight({
      title: 'AI-DLC framework',
      description: 'Install the AI-DLC spec-driven framework in any project, and run its phases, gates, lanes and checks.',
      social: [{ icon: 'github', label: 'GitHub', href: 'https://github.com/tamnk74/aidlc-framework' }],
      customCss: ['./src/styles/runbook.css'],
      sidebar: [
        { label: 'Install', items: ['install', 'install/from-github', 'install/install', 'install/upgrade', 'install/node', 'install/adopt', 'install/profiles'] },
        { label: 'Start here', items: ['start/visual-map', 'start/how-it-works', 'start/first-feature', 'start/runs', 'start/daily'] },
        { label: 'The framework', items: ['framework/theory', 'framework/principles', 'framework/policy', 'reference/rules', 'framework/maturity', 'framework/capabilities'] },
        {
          label: 'Phases',
          items: ['phases/connect', 'phases/analyze', 'phases/ideate', 'phases/develop', 'phases/launch', 'phases/curate'],
        },
        { label: 'Gates', items: ['gates'] },
        {
          label: 'Roles',
          items: ['roles', 'roles/product-owner', 'roles/architect', 'roles/designer', 'roles/developer', 'roles/qa', 'roles/operations'],
        },
        { label: 'Lanes', items: ['lanes/small-change', 'lanes/bug-fix', 'lanes/change-request', 'lanes/spike-and-security'] },
        { label: 'Operate', items: ['operate/checks', 'operate/incidents', 'operate/guard', 'operate/troubleshooting', 'operate/maintain'] },
        { label: 'Reference', items: ['reference/commands', 'reference/skills', 'reference/checkers'] },
      ],
    }),
  ],
});
