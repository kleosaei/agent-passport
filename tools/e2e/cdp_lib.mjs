/* Minimal Chrome DevTools Protocol helper for the GUI end-to-end checks.
 * No npm dependencies: uses Node 22's built-in WebSocket / fetch.
 * Browser discovery: AP_BROWSER env var, then Edge / Chrome / Chromium in
 * their usual Windows, macOS and Linux locations.
 */
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

function browserCandidates() {
  if (process.env.AP_BROWSER) return [process.env.AP_BROWSER];
  const list = [];
  const env = process.env;
  if (process.platform === 'win32') {
    if (env['PROGRAMFILES(X86)']) list.push(path.join(env['PROGRAMFILES(X86)'], 'Microsoft', 'Edge', 'Application', 'msedge.exe'));
    if (env.PROGRAMFILES) list.push(path.join(env.PROGRAMFILES, 'Microsoft', 'Edge', 'Application', 'msedge.exe'));
    if (env.LOCALAPPDATA) list.push(path.join(env.LOCALAPPDATA, 'Microsoft', 'Edge', 'Application', 'msedge.exe'));
    if (env.PROGRAMFILES) list.push(path.join(env.PROGRAMFILES, 'Google', 'Chrome', 'Application', 'chrome.exe'));
    if (env['PROGRAMFILES(X86)']) list.push(path.join(env['PROGRAMFILES(X86)'], 'Google', 'Chrome', 'Application', 'chrome.exe'));
    if (env.LOCALAPPDATA) list.push(path.join(env.LOCALAPPDATA, 'Google', 'Chrome', 'Application', 'chrome.exe'));
  } else if (process.platform === 'darwin') {
    list.push('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome');
    list.push('/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge');
    list.push('/Applications/Chromium.app/Contents/MacOS/Chromium');
  } else {
    list.push('/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/microsoft-edge');
  }
  return list;
}

const BROWSER = browserCandidates().find(p => fs.existsSync(p));
const OUT = process.env.AP_SHOTS || path.join(os.tmpdir(), 'ap_shots');
const WIDTH = Number(process.argv[4] || 1440);
const HEIGHT = Number(process.argv[5] || 940);
fs.mkdirSync(OUT, { recursive: true });

const sleep = (ms) => new Promise(r => setTimeout(r, ms));

class CDP {
  constructor(wsUrl) { this.wsUrl = wsUrl; this.id = 0; this.pending = new Map(); this.handlers = []; }
  async open() {
    this.ws = new WebSocket(this.wsUrl);
    await new Promise((res, rej) => { this.ws.onopen = res; this.ws.onerror = rej; });
    this.ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.id && this.pending.has(msg.id)) {
        const { res, rej } = this.pending.get(msg.id); this.pending.delete(msg.id);
        if (msg.error) rej(new Error(msg.error.message)); else res(msg.result);
      } else if (msg.method) { for (const h of this.handlers) h(msg); }
    };
  }
  send(method, params = {}) {
    const id = ++this.id;
    return new Promise((res, rej) => { this.pending.set(id, { res, rej }); this.ws.send(JSON.stringify({ id, method, params })); });
  }
  on(fn) { this.handlers.push(fn); }
  async eval(expr, awaitPromise = true) {
    const r = await this.send('Runtime.evaluate', { expression: expr, awaitPromise, returnByValue: true });
    if (r.exceptionDetails) throw new Error('EVAL: ' + (r.exceptionDetails.exception?.description || r.exceptionDetails.text));
    return r.result.value;
  }
  async shot(name) {
    const r = await this.send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false });
    const file = path.join(OUT, name);
    fs.writeFileSync(file, Buffer.from(r.data, 'base64'));
    return file;
  }
}

export async function launch(url, opts = {}) {
  if (!BROWSER) throw new Error('No Chromium-based browser found (set AP_BROWSER to msedge/chrome path)');
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'ap_cdp_'));
  const args = [
    '--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`,
    '--no-first-run', '--no-default-browser-check', '--disable-gpu', '--hide-scrollbars',
    `--window-size=${opts.width || WIDTH},${opts.height || HEIGHT}`,
    '--disable-features=Translate', 'about:blank',
  ];
  const proc = spawn(BROWSER, args, { stdio: 'ignore' });
  const portFile = path.join(profile, 'DevToolsActivePort');
  let port = 0;
  for (let i = 0; i < 100; i++) {
    if (fs.existsSync(portFile)) {
      const txt = fs.readFileSync(portFile, 'utf8').split('\n');
      if (txt[0]) { port = Number(txt[0]); break; }
    }
    await sleep(100);
  }
  if (!port) throw new Error('browser did not open debugging port');
  const resp = await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' });
  const target = await resp.json();
  const cdp = new CDP(target.webSocketDebuggerUrl);
  await cdp.open();
  await cdp.send('Page.enable');
  await cdp.send('Runtime.enable');
  await cdp.send('Log.enable');
  await cdp.send('Emulation.setDeviceMetricsOverride', { width: opts.width || WIDTH, height: opts.height || HEIGHT, deviceScaleFactor: 1, mobile: false });
  const logs = [];
  cdp.on(msg => {
    if (msg.method === 'Runtime.exceptionThrown') logs.push({ type: 'exception', text: msg.params.exceptionDetails.exception?.description || msg.params.exceptionDetails.text });
    if (msg.method === 'Runtime.consoleAPICalled' && ['error', 'warning'].includes(msg.params.type)) logs.push({ type: msg.params.type, text: msg.params.args.map(a => a.value ?? a.description).join(' ') });
    if (msg.method === 'Log.entryAdded' && msg.params.entry.level === 'error') logs.push({ type: 'log', text: msg.params.entry.text + ' ' + (msg.params.entry.url || '') });
  });
  await cdp.send('Page.navigate', { url });
  cdp.waitFor = async (expr, timeout = 8000) => {
    const t0 = Date.now();
    while (Date.now() - t0 < timeout) {
      try { if (await cdp.eval(expr)) return true; } catch (e) { /* page may still be loading */ }
      await sleep(80);
    }
    return false;
  };
  await cdp.waitFor('document.readyState === "complete"');
  return { cdp, proc, port, logs, profile, targetId: target.id, browser: BROWSER };
}

export async function close(instance) {
  try { await instance.cdp.send('Browser.close'); } catch (e) { /* already gone */ }
  try { instance.proc.kill(); } catch (e) { /* already gone */ }
  try { if (instance.profile) fs.rmSync(instance.profile, { recursive: true, force: true }); } catch (e) { /* temp dir */ }
}
