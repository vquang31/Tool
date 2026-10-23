import { chromium } from 'playwright';
import { spawn } from 'node:child_process';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import mock from '../games/mock/pack.js';
import jam from '../games/jam-sort/pack.js';
import { exportPlayable } from '../kit/exporter.js';

const server = spawn(process.execPath, ['node_modules/vite/bin/vite.js', '--host', '127.0.0.1', '--port', '4178'], { stdio: ['ignore', 'pipe', 'pipe'] });
await new Promise((resolve, reject) => { const timer = setTimeout(() => reject(new Error('vite timeout')), 15000); const ready = (chunk) => { if (String(chunk).includes('4178')) { clearTimeout(timer); resolve(); } }; server.stdout.on('data', ready); server.stderr.on('data', ready); server.on('exit', (code) => reject(new Error(`vite exited ${code}`))); });
const browser = await chromium.launch({ headless: true, args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
fs.mkdirSync('test-results', { recursive: true });
try {
  for (const game of ['mock', 'jam-sort']) {
    const page = await browser.newPage({ viewport: { width: game === 'mock' ? 1280 : 390, height: game === 'mock' ? 720 : 844 } }); const errors = [];
    page.on('pageerror', (e) => errors.push(String(e))); page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
    await page.goto(`http://127.0.0.1:4178/?game=${game}`); await page.waitForFunction(() => window.__studio?.ready); assert.equal(await page.evaluate(() => window.__studio.pack), game);
    await page.getByRole('button', { name: 'Game' }).click();
    if (game === 'mock') { await page.getByRole('button', { name: 'Analysis' }).click(); await page.getByRole('button', { name: 'Run bot' }).click(); }
    else assert.equal(await page.evaluate(() => window.__studio.pack), 'jam-sort');
    await page.screenshot({ path: `test-results/studio-${game}.png` }); assert.deepEqual(errors, []); await page.close();
  }
  for (const pack of [mock, jam]) {
    const page = await browser.newPage({ viewport: { width: 390, height: 844 } }), errors = [];
    page.on('pageerror', (e) => errors.push(String(e))); const out = exportPlayable(pack, pack.plugin.newProject(), 'generic'); await page.setContent(out.html); await page.waitForSelector('canvas'); assert.deepEqual(errors, []); await page.close();
  }
  const adapter = await browser.newPage();
  await adapter.setContent(exportPlayable(mock, mock.plugin.newProject(), 'mraid').html);
  assert.equal(await adapter.evaluate(() => { window.__called = ''; window.mraid = { open: (url) => { window.__called = url; } }; window.openStore('https://store.test'); return window.__called; }), 'https://store.test');
  await adapter.close();
} finally { await browser.close(); server.kill(); }
console.log('BROWSER PASS: mock/jam editor and exported-playable flows, MRAID adapter mock');
