"""Static content for the offline report. No templates or evidence in script or style."""
SCRIPT = """'use strict';
const html = document.documentElement;
const element = id => document.getElementById(id);
const filter = element('filter');
const expand = element('expand');
const rows = Array.from(document.querySelectorAll('details.entry'));

function refresh() {
  const visible = rows.filter(row => !row.hidden);
  element('count').textContent = visible.length;
  element('empty').hidden = visible.length > 0;
  expand.disabled = !visible.length;
  expand.setAttribute('aria-pressed', !!visible.length && visible.every(row => row.open));
}
function theme(dark) {
  html.dataset.theme = dark ? 'dark' : 'light';
  element('theme').setAttribute('aria-pressed', dark);
}
filter.addEventListener('change', () => {
  for (const row of rows) row.hidden = !!filter.value && !row.dataset.filters.split(' ').includes(filter.value);
  refresh();
});
expand.addEventListener('click', () => {
  const open = expand.getAttribute('aria-pressed') !== 'true';
  for (const row of rows) if (!row.hidden) row.open = open;
  refresh();
});
let pending = false;
element('list').addEventListener('toggle', () => {
  if (pending) return;
  pending = true;
  requestAnimationFrame(() => { pending = false; refresh(); });
}, true);
element('theme').addEventListener('click', () => theme(html.dataset.theme !== 'dark'));
element('language').addEventListener('click', () => {
  html.lang = html.lang === 'en' ? 'zh' : 'en';
  filter.options[0].textContent = html.lang === 'zh' ? '全部' : 'All';
});
theme(window.matchMedia('(prefers-color-scheme: dark)').matches);
filter.value = '';
refresh();
html.classList.add('enhanced');"""

CSS = """
:root {
  color-scheme: light;
  --bg: #f4f7f7; --panel: #fff; --ink: #122e37; --muted: #516972; --rule: #d9e3e5;
  --accent: #086856; --tint: #e5f3ee; --subtle: #f6f9f9; --focus: #008b7c; --control-border: #758a91;
  --red: #a12d37; --red-bg: #ffe9e8; --amber: #834408; --amber-bg: #fff0d4;
  --green: #12634d; --green-bg: #daf4e9; --blue: #31578c; --blue-bg: #e7effd;
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --bg: #0b181f; --panel: #12252f; --ink: #e3f1f1; --muted: #aac0c8; --rule: #314852;
  --accent: #77e3c5; --tint: #173e39; --subtle: #10212a; --focus: #6cebd3; --control-border: #607f89;
  --red: #ffb7bd; --red-bg: #482831; --amber: #ffcf8b; --amber-bg: #423523;
  --green: #97efc9; --green-bg: #16443d; --blue: #b7d6fc; --blue-bg: #223c57;
}
* {box-sizing: border-box}
body {margin: 0; background: var(--bg); color: var(--ink); font: 16px/1.55 system-ui, sans-serif;
  font-variant-numeric: tabular-nums; overflow-wrap: anywhere}
.wrap {width: min(1056px, 92%); margin-inline: auto}
[hidden], html[lang="en"] span[lang="zh"], html[lang="zh"] span[lang="en"],
html:not(.enhanced) .interactive, [aria-pressed="true"] .closed, [aria-pressed="false"] .opened {display: none}
h1, h2, p, dl, dd {margin: 0}
button, select {font: inherit; color: inherit; border: 1px solid var(--control-border); background: var(--panel);
  border-radius: 8px; cursor: pointer; padding: 8px 13px; min-height: 40px; max-width: 100%}
button:disabled {cursor: default; opacity: .55; border-color: var(--rule)}
button:hover:not(:disabled), select:hover {border-color: var(--accent); background: var(--tint)}
:focus-visible {outline: 3px solid var(--focus); outline-offset: 3px}
header {background: #102f36; color: #fff; border-bottom: 1px solid #27505a}
.bar, .brand, .utilities, .meta, .tools, .actions, .stages, footer, .extra summary {
  display: flex; align-items: center; gap: 10px}
.bar, .tools, footer, .extra summary {justify-content: space-between}
.bar {min-height: 72px; padding-block: 12px; flex-wrap: wrap}
.brand {font-size: 20px; font-weight: 740; letter-spacing: -.5px}
.utilities, .actions, .meta, footer {font-size: 14px}
header button {border-color: #74969d; background: #1b4049; color: #fff; --focus: #60e7c0}
header button:hover:not(:disabled), header button[aria-pressed="true"] {background: #32565f; border-color: #82e5cc}
.local {color: #a8e9d7; margin-right: 12px}
.intro {margin-block: 40px 24px}
h1 {font-size: clamp(29px,4vw,41px); line-height: 1.2; letter-spacing: -.04em; font-weight: 720}
.intro p {margin-top: 10px; max-width: 70ch; color: var(--muted)}
.stats {display: grid; grid-template-columns: repeat(4,minmax(0,1fr)); background: var(--panel);
  border-radius: 16px; border: 1px solid var(--rule); padding-block: 21px}
.stats div {padding-inline: clamp(12px,3vw,28px)}
.stats div+div {border-left: 1px solid var(--rule)}
.stats dt {color: var(--muted); font-size: 14px; font-weight: 550}
.stats dd {font-size: 32px; line-height: 1.2; margin-top: 6px; font-weight: 680}
.stats div:first-child dd {color: var(--accent)}
.meta {gap: 8px 26px; margin: 14px 0 18px; flex-wrap: wrap; color: var(--muted)}
.meta b {color: var(--ink); margin-left: 4px; font-weight: 600}
.warning, #empty {background: var(--amber-bg); color: var(--amber); padding: 13px 17px;
  border-radius: 10px; margin-block: 14px; font-size: 15px}
.tools {margin: 32px auto 14px; flex-wrap: wrap}
.actions {flex-wrap: wrap; font-weight: 550}
.actions label {color: var(--muted)}
#expand {color: var(--accent)}
h2 {font-size: 21px; letter-spacing: -.02em}
output {color: var(--accent); background: var(--tint); padding: 2px 9px; border-radius: 30px; font-size: 15px}
details {border: 1px solid var(--rule); background: var(--panel); border-radius: 13px; margin-bottom: 10px}
details[open] {border-color: var(--accent)}
summary {list-style: none; cursor: pointer; padding: 20px; border-radius: inherit}
summary::-webkit-details-marker {display: none}
summary:hover {background: var(--subtle)}
.arrow {border: solid var(--muted); border-width: 0 2px 2px 0; width: 9px; height: 9px;
  transform: rotate(45deg); flex: none; margin: -4px 4px 0 8px}
[open] .arrow {transform: rotate(225deg); margin-top: 4px}
.extra summary {font-size: 15px; color: var(--accent); font-weight: 600; padding-block: 13px}
.entry summary {display: grid; grid-template-columns: 156px minmax(0,1fr) auto 24px;
  align-items: center; gap: 16px}
.title {display: grid; min-width: 0; gap: 2px}
.title strong, .facts dt, .facts dd, .meta b {white-space: pre-wrap}
.title strong {font-weight: 660}
.title small {color: var(--muted); font-size: 14px}
.pill, .stage {font: 600 12px/1.5 ui-monospace, monospace; padding: 5px 9px; border-radius: 6px;
  color: var(--tone, var(--muted)); background: var(--wash, var(--bg)); justify-self: start}
.stage {background: none; padding: 0; white-space: nowrap}
.stage b {color: var(--muted)}
.stages {gap: 17px}
.red {--tone: var(--red); --wash: var(--red-bg)}
.amber {--tone: var(--amber); --wash: var(--amber-bg)}
.green {--tone: var(--green); --wash: var(--green-bg)}
.blue {--tone: var(--blue); --wash: var(--blue-bg)}
.facts {font-size: 14px; padding: 0 20px 12px}
.facts div {border-top: 1px solid var(--rule); padding: 10px 0; display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.25fr); gap: 16px}
.facts dt, footer {color: var(--muted)}
.facts dd {font-weight: 550}
footer {margin: 30px 0 45px; padding-top: 19px; border-top: 1px solid var(--rule); flex-wrap: wrap}
@media (max-width: 800px) {
  .entry summary {grid-template-columns: 156px minmax(0,1fr) 22px; gap: 8px 12px}
  .stages {grid-area: 2/2/3/3; flex-wrap: wrap; gap: 6px 12px}
  .stages:empty {display: none}
  .arrow {grid-area: 1/3/2/4}
  .local {display: none}
}
@media (max-width: 580px) {
  .bar {min-height: 60px}
  .brand {font-size: 17px; gap: 6px}
  .brand svg {width: 25px}
  .utilities {gap: 6px}
  .utilities button {font-size: 13px; padding: 6px 9px}
  .intro {margin: 26px 0 17px}
  .stats {grid-template-columns: repeat(2,minmax(0,1fr)); row-gap: 18px; padding-block: 16px}
  .stats div:nth-child(3) {border: none}
  .stats dd {font-size: 26px}
  .entry summary {padding: 15px; grid-template-columns: minmax(0,1fr) 22px; gap: 9px}
  .title, .stages {grid-column: 1/-1; grid-row: auto}
  .arrow {grid-column: 2/3}
  .actions {gap: 8px; font-size: 13px}
  .actions label {position: absolute; clip-path: inset(50%)}
  .actions select, .actions button {padding-inline: 7px}
  .facts {padding-inline: 15px}
  .facts div {grid-template-columns: 1fr; gap: 3px}
}
@media print {
  :root, :root[data-theme] {color-scheme: light; --ink: black; --bg: white; --muted: #333; --panel: white}
  .interactive, .arrow {display: none}
  .entry {break-inside: avoid}
}
"""
