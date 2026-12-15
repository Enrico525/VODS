// Teste de fumaça: abre o Studio num Chrome headless, espera o preview carregar,
// aperta play e confere que o tempo avança. Uso: node testes/smoke-studio.mjs [url]
import puppeteer from 'puppeteer-core';
import { homedir } from 'node:os';
import { join } from 'node:path';
import assert from 'node:assert/strict';

const url = process.argv[2] ?? 'http://localhost:3002/#project/projeto-exemplo';
const chrome = process.env.CHROME_PATH ?? join(homedir(),
  '.cache/hyperframes/chrome/chrome-headless-shell/win64-158.0.8127.107/chrome-headless-shell-win64/chrome-headless-shell.exe');

const browser = await puppeteer.launch({ executablePath: chrome, defaultViewport: { width: 1600, height: 900 } });
try {
  const page = await browser.newPage();
  await page.goto(url, { waitUntil: 'networkidle2' });
  // Preview pronto = a timeline deixou de mostrar o estado vazio e o tempo total ficou > 0.
  await page.waitForFunction(() => /\/\s*00:(?!00)\d\d/.test(document.body.innerText), { timeout: 120000 });
  await page.screenshot({ path: 'testes/studio.png' });
  const before = await page.evaluate(() => document.body.innerText.match(/(\d\d:\d\d)\s*\/\s*\d\d:\d\d/)?.[1]);
  await page.keyboard.press('Space');
  await new Promise(r => setTimeout(r, 2500));
  const after = await page.evaluate(() => document.body.innerText.match(/(\d\d:\d\d)\s*\/\s*\d\d:\d\d/)?.[1]);
  await page.screenshot({ path: 'testes/studio-playing.png' });
  console.log({ before, after });
  assert.notEqual(before, after, 'o play não avançou o tempo');
  console.log('OK: preview carregou e o play avança');
} finally {
  await browser.close();
}
