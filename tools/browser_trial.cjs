/** Local Chromium checks for an installed CLI. Only bundled fictional data is used. */
'use strict';
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { pathToFileURL, fileURLToPath } = require('node:url');
const { parseArgs } = require('node:util');
const { chromium } = require('playwright-core');

const { values } = parseArgs({ options: {
  cli: { type: 'string' }, chromium: { type: 'string' },
  out: { type: 'string' }, memory: { type: 'boolean' }, mermaid: { type: 'string' },
} });
const root = path.resolve(__dirname, '..');
const sample = name => path.join(root, 'acceptance', name);
const cli = path.resolve(values.cli);
const python = path.join(path.dirname(cli), 'python');
const executablePath = path.resolve(values.chromium);
const label = 'Sample </script><img src=x onerror="window.injected=true"> & 中文 ' + 'W'.repeat(12000);

function generate(tmp, out) {
  const env = { HOME: tmp, PATH: '/usr/bin:/bin', LC_ALL: 'C.UTF-8', PYTHONDONTWRITEBYTECODE: '1' };
  const run = (command, args) => execFileSync(command, args, { cwd: tmp, env, encoding: 'utf8' });
  const pages = [];
  function add(name, args, count, status, matches, options = []) {
    const body = run(cli, [...args, '--format', 'html', ...options]);
    const file = path.join(out, name + '.html');
    fs.writeFileSync(file, body, { flag: 'wx', mode: 0o600 });
    pages.push({ name, url: pathToFileURL(file).href, count, status, matches });
  }
  const example = sample('synthetic/evidence.json');
  add('audit', ['audit', '--input', example], 4, 'FIX', 1);
  const input = JSON.parse(fs.readFileSync(example));
  input.cases[0].id = label;
  input.cases[1].id = 'Batch A';
  input.cases[2].id = 'Batch  A';
  const file = path.join(tmp, 'long.json');
  fs.writeFileSync(file, JSON.stringify(input));
  add('long', ['audit', '--input', file], 4, 'RECOVER', 1, ['--include-labels', '--lang', 'zh']);
  const review = JSON.parse(run(python, ['-I', '-B', sample('panel_demo.py'), 'run', '--binary', cli]));
  assert.equal(review.dissent.length, 1);
  assert.equal(review.reliability.adjudication.serious_dismissals, 1);
  add('review', ['review', 'report', '--store', 'run/store', '--reference', 'run/ref.json'], 2, 'dissent', 1);
  // An open finding can also be disputed. Both filters must find it.
  const store = path.join(tmp, 'linked');
  fs.mkdirSync(store, {mode: 0o700});
  const ledger = path.join(store, 'ledger.jsonl');
  fs.copyFileSync(sample('linked/ledger.jsonl'), ledger);
  fs.chmodSync(ledger, 0o600);
  const linked = ['review', 'report', '--store', store];
  const original = JSON.parse(run(cli, [...linked, '--format', 'json']));
  const {decision} = Object.values(original.latest_adjudication).find(row => row.decision.outcome === 'confirm');
  const note = {format: 'review-note-1', material: original.material, author: 'owner',
    decision: {...decision, outcome: 'dismiss', severity: null, reason: 'Earlier draft.',
               evidence: 'One value.', counterevidence: ['Previous draft requested one copy.']}};
  const noteFile = path.join(tmp, 'note.json');
  fs.writeFileSync(noteFile, JSON.stringify(note));
  run(cli, ['review', 'append', '--store', store, '--input', noteFile]);
  const dispute = JSON.parse(run(cli, [...linked, '--format', 'json']));
  assert.equal(dispute.unresolved.length, 4);
  assert.equal(dispute.dissent.length, 1);
  add('disputed', linked, dispute.findings.length, 'unresolved', dispute.unresolved.length);
  for (const name of fs.readdirSync(sample('probe')).sort()) {
    if (name.endsWith('.json')) run(cli, ['probe', 'import', '--store', 'trials', '--input', sample('probe/' + name)]);
  }
  add('probe', ['probe', 'report', '--store', 'trials', '--period', 'pilot01'], 5, 'FAIL', 1);
  const args = ['probe', 'compare', '--store', 'trials', '--baseline', 'pilot01', '--current', 'missing'];
  const signals = JSON.parse(run(cli, [...args, '--format', 'json'])).signals;
  assert(signals.length > 0 && signals.every(row => row.status === 'INSUFFICIENT'));
  add('compare', args, signals.length, 'INSUFFICIENT', signals.length);
  add('empty', ['probe', 'report', '--store', 'trials', '--period', 'missing'], 0, null, 0);
  return pages;
}

async function openReport(page, url) {
  // Managed desktops may prohibit file navigation. This explicit mode reads
  // only the generated fixtures and never counts as a file URL check.
  if (values.memory) await page.setContent(fs.readFileSync(fileURLToPath(url), 'utf8'));
  else await page.goto(url);
}

async function fit(page, name) {
  const widths = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
  assert(widths[0] <= widths[1], name + ' overflows: ' + widths);
}

async function checkControlContrast(page) {
  // A hovered button can hide a faint resting border.
  await page.mouse.move(0, 0);
  const controls = await page.locator('button:enabled, select:enabled').evaluateAll(nodes => nodes.map(node => {
    const style = getComputedStyle(node);
    const outside = getComputedStyle(node.closest('header') || document.body).backgroundColor;
    return [node.id, style.borderTopWidth, style.borderTopColor, style.backgroundColor, outside];
  }));
  function luminance(color) {
    const rgb = color.match(/^rgb\((\d+), (\d+), (\d+)\)$/);
    assert(rgb, 'Expected an opaque sRGB color: ' + color);
    const [r, g, b] = rgb.slice(1).map(v => v / 255)
      .map(v => v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }
  for (const [id, width, border, ...surfaces] of controls) {
    assert(parseFloat(width) > 0, id + ' has no visible border');
    for (const surface of surfaces) {
      const [a, b] = [border, surface].map(luminance);
      const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
      assert(ratio >= 3, id + ' border contrast below 3:1 against ' + surface + ' (' + ratio + ')');
    }
  }
}

async function check(page, {name, url, count, status, matches}, out) {
  await page.setViewportSize({width: 1280, height: 900});
  await openReport(page, url);
  const entries = page.locator('details.entry');
  const html = page.locator('html');
  assert.equal(await entries.count(), count);
  assert.equal(await page.locator('#count').textContent(), String(count));
  const initial = name === 'long' ? 'zh' : 'en';
  assert.equal(await html.getAttribute('lang'), initial);
  const all = page.locator('#filter option').first();
  assert.equal(await all.textContent(), initial === 'zh' ? '全部' : 'All');
  assert.equal(await html.getAttribute('data-theme'), 'light');
  await checkControlContrast(page);
  assert.equal(await page.locator('img, iframe, object, link, [onerror], [src]').count(), 0);
  assert.equal(await page.evaluate(() => Boolean(window.injected)), false);
  const target = page.locator('#language bdi:visible');
  assert.equal(await target.getAttribute('lang'), initial === 'en' ? 'zh' : 'en');
  if (name === 'long') {
    assert.equal(await entries.first().locator('strong').textContent(), label);
    const ids = await entries.locator('strong').allInnerTexts();
    assert(ids.includes('Batch A') && ids.includes('Batch  A'));
  }
  if (name === 'review') {
    for (const slot of ['G1A', 'G1B', 'G2', 'G3', 'G3-check']) {
      assert((await page.locator('main').textContent()).includes(slot));
    }
    await page.locator('details.extra').first().locator('summary').click();
    assert.equal(await page.locator('details.extra[open]').count(), 1);
    const changed = entries.filter({hasText:'G3 amendment'});
    assert.equal(await changed.count(), 1);
    assert.match(await changed.textContent(), /dismiss[\s\S]*confirm/);
  }
  if (count) {
    await entries.first().locator('summary').focus();
    await page.keyboard.press('Enter');
    assert.equal(await page.locator('.entry[open]').count(), 1);
    assert.equal(await entries.first().locator('dl').isVisible(), true);
  } else {
    assert(await page.locator('#empty').isVisible());
    assert(await page.locator('#expand').isDisabled());
  }
  await fit(page, name);
  if (['audit', 'review', 'compare'].includes(name)) {
    await page.screenshot({path: path.join(out, name + '.png'), fullPage: true});
  }
  await page.locator('#language').click();
  assert.equal(await html.getAttribute('lang'), initial === 'en' ? 'zh' : 'en');
  assert.equal(await all.textContent(), initial === 'en' ? '全部' : 'All');
  assert.equal(await page.locator('h1 span:visible').count(), 1);
  assert.equal(await target.getAttribute('lang'), initial);
  await page.locator('#theme').click();
  assert.equal(await html.getAttribute('data-theme'), 'dark');
  await checkControlContrast(page);
  if (count) {
    await page.locator('#filter').selectOption(status);
    assert.equal(await page.locator('.entry:visible').count(), matches);
    assert.equal(await page.locator('#count').textContent(), String(matches));
    if (name === 'disputed') {
      assert.equal(await page.locator('.entry[data-result=dissent]:visible').count(), 1);
      await page.locator('#filter').selectOption('dissent');
      assert.equal(await page.locator('.entry:visible').count(), 1);
      await page.locator('#filter').selectOption(status);
    }
    if (await page.locator('#expand').getAttribute('aria-pressed') === 'true') {
      await page.locator('#expand').click();
    }
    await page.locator('#expand').click();
    assert.equal(await page.locator('.entry[open]:visible').count(), matches);
    await page.locator('#expand').click();
    assert.equal(await page.locator('.entry[open]:visible').count(), 0);
    await page.locator('#filter').selectOption('');
    await page.locator('#expand').click();
    assert.equal(await page.locator('.entry[open]').count(), count);
  }
  for (const width of [820, 390, 320]) {
    await page.setViewportSize({ width, height: 844 });
    await fit(page, name);
    if (width === 390 && ['audit', 'probe'].includes(name)) {
      await page.screenshot({path: path.join(out, name + '-mobile.png')});
    }
  }
}


async function checkGuides(context, errors, out) {
  // Only the documentation trial loads this pinned, locally supplied renderer.
  // No report embeds Mermaid or depends on any other file.
  const page = await context.newPage();
  page.on('pageerror', error => errors.push(error.message));
  page.on('request', () => errors.push('unexpected diagram request'));
  await page.setViewportSize({width: 1200, height: 800});
  await page.addScriptTag({path: path.resolve(values.mermaid)});
  await page.evaluate(() => mermaid.initialize({
    startOnLoad: false, securityLevel: 'strict', flowchart: {htmlLabels: false}, theme: 'neutral',
  }));
  const diagrams = {};
  for (const name of ['architecture', 'configuration', 'examples']) {
    for (const suffix of ['', '_ZH']) {
      const stem = name + suffix;
      const text = fs.readFileSync(path.join(root, 'docs', stem + '.md'), 'utf8');
      const blocks = Array.from(text.matchAll(/^(\x60{3}|~{3})mermaid\n(.*?)^\1$/gms), match => match[2]);
      assert(blocks.length > 0);
      if (suffix) assert.equal(blocks.length, diagrams[name]);
      diagrams[stem] = blocks.length;
      for (const [i, code] of blocks.entries()) {
        const id = stem + '-' + i;
        const rendered = await page.evaluate(async ({code, id}) => {
          const {svg} = await mermaid.render(id, code);
          document.body.innerHTML = svg;
          const diagram = document.querySelector('svg');
          const bounds = diagram.viewBox.baseVal;
          return bounds.width > 0 && bounds.height > 0 &&
            diagram.querySelectorAll('.node, .actor').length >= 2 &&
            !diagram.querySelector('script, image, .error-icon');
        }, {code, id});
        assert(rendered, 'empty or invalid diagram ' + id);
        if (values.out) await page.locator('svg').first().screenshot({path: path.join(out, id + '.png')});
      }
    }
  }
  await page.close();
  return diagrams;
}

async function main() {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'sop-browser-'));
  let browser;
  try {
    const out = values.out ? path.resolve(values.out) : path.join(tmp, 'output');
    fs.mkdirSync(out, {mode: 0o700});
    const pages = generate(tmp, out);
    browser = await chromium.launch({executablePath, headless: true});
    const context = await browser.newContext({offline: true, colorScheme: 'light', serviceWorkers: 'block'});
    const errors = [];
    for (const item of pages) {
      const page = await context.newPage();
      page.setDefaultTimeout(7000);
      page.on('pageerror', error => errors.push(error.message));
      page.on('console', msg => { if (msg.type() === 'error') errors.push(msg.text()); });
      page.on('request', req => {
        if (!pages.some(row => req.url() === row.url && req.isNavigationRequest())) errors.push('unexpected request');
      });
      await check(page, item, out);
      await page.close();
    }
    const staticView = await browser.newPage({javaScriptEnabled: false, offline: true});
    await openReport(staticView, pages[0].url);
    assert.equal(await staticView.locator('.entry:visible').count(), 4);
    await staticView.locator('summary').first().click();
    assert(await staticView.locator('.entry dl').first().isVisible());
    assert.equal(await staticView.locator('button:visible').count(), 0);
    const diagrams = values.mermaid ? await checkGuides(context, errors, out) : null;
    assert.deepEqual(errors, []);
    console.log(JSON.stringify({format: 'browser-trial-1', chromium: browser.version(), scope: 'offline_synthetic',
      navigation: values.memory ? 'in_memory' : 'file_url',
      installed: execFileSync(cli, ['--version'], {encoding: 'utf8'}).trim(), reports: pages.map(row => row.name),
      viewports: [1280,820,390,320], unexpected_requests: 0, script_disabled: true, diagrams, errors}));
  } finally {
    if (browser) await browser.close();
    fs.rmSync(tmp, {recursive: true, force: true});
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
