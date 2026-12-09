import { defineConfig } from 'vitepress'
import taskLists from 'markdown-it-task-lists'

const week = (n, title, days) => ({
  text: `Week ${n}: ${title}`,
  collapsed: true,
  items: [
    { text: `Week ${n} overview`, link: `/week-${n}/` },
    ...days.map((d, i) => ({ text: `Day ${i + 1}: ${d}`, link: `/week-${n}/day-${i + 1}` })),
  ],
})

export default defineConfig({
  lang: 'en-IN',
  title: 'Harness Engineering',
  description: 'An 8-week, project-based course: from a bare model to a harness you trust.',
  lastUpdated: false,
  // Build into docs/dist, where static hosts look, whichever command starts the build.
  outDir: './dist',
  ignoreDeadLinks: false,
  markdown: {
    lineNumbers: false,
    config: (md) => md.use(taskLists),
  },
  head: [
    ['meta', { name: 'theme-color', content: '#5b3cc4' }],
    ['link', { rel: 'icon', type: 'image/svg+xml', href: '/favicon.svg' }],
  ],
  themeConfig: {
    outline: [2, 3],
    search: {
      provider: 'local',
      options: {
        // Lesson titles read "Day 3: ...", which is ambiguous in a list of search results.
        // In the search index only, the title also names the week.
        async _render(src, env, md) {
          const html = md.renderAsync ? await md.renderAsync(src, env) : md.render(src, env)
          if (env.frontmatter?.search === false) return ''
          const lesson = /^week-(\d)\/day-\d\.md$/.exec(env.relativePath)
          return lesson ? html.replace(/(<h1[^>]*>)/, `$1Week ${lesson[1]}, `) : html
        },
      },
    },
    nav: [
      { text: 'Start here', link: '/start/how-this-course-works' },
      { text: 'Roadmap', link: '/start/roadmap' },
      { text: 'Glossary', link: '/reference/glossary' },
    ],
    sidebar: [
      {
        text: 'Start here',
        items: [
          { text: 'How this course works', link: '/start/how-this-course-works' },
          { text: 'The project: Sahayak', link: '/start/the-project' },
          { text: 'Setup and budget', link: '/start/setup' },
          { text: 'The roadmap, week by week', link: '/start/roadmap' },
        ],
      },
      week(1, 'The harness', ['Model versus harness', 'Scaffolding and state', 'Capability surface and affordances',
        'The agent loop', 'Thin or thick', 'Build day, the first scorecard']),
      week(2, 'The system prompt', ['Role and scope', 'Standing rules', 'Refusal rules', 'The output contract',
        'Layers, style and AGENTS.md', 'Build day, red team']),
      week(3, 'Tools and schemas', ['Function calling', 'JSON Schemas', 'Result shaping',
        'Error payloads and naming', 'Tool budgets and MCP', 'Build day, an agent that acts']),
      week(4, 'Context and memory', ['The context window', 'Retrieval', 'Vector stores', 'Scratchpads and compaction',
        'Memory files and handoff notes', 'Build day, the long conversation']),
      week(5, 'The loop and the environment', ['Budgets and halting rules', 'Retry policy and loop guards',
        'Resume points', 'Filesystem scope and working directory', 'Network, shell and containers', 'Build day, chaos drills']),
      week(6, 'Gates and verifiers', ['Allow, deny and least privilege', 'Ask-first rules and dry runs',
        'Kill switch and hooks', 'Tests, linters and types', 'The second agent', 'Build day, the full harness']),
      week(7, 'Observability and failure modes', ['Traces and step logs', 'Cost, failure tags and alerts',
        'Replay, dashboards and OpenTelemetry', 'Confusion, skips and confident errors', 'Loops, rot and drift',
        'Build day, failure review']),
      week(8, 'Evaluation and testing', ['Golden tasks', 'Regression sets and repeat runs', 'Time to done and human review',
        'Harness ablation', 'The ship gate', 'Capstone, ship it, then rebuild it']),
      {
        text: 'Reference',
        items: [
          { text: 'Glossary', link: '/reference/glossary' },
          { text: 'Roadmap checklist', link: '/reference/checklist' },
          { text: 'Real incidents index', link: '/reference/incidents' },
          { text: 'Sources and further study', link: '/reference/sources' },
        ],
      },
    ],
    docFooter: { prev: 'Previous', next: 'Next' },
    footer: { message: 'Harness Engineering: an 8-week, project-based course.' },
  },
})
