/* One-command GUI end-to-end runner.
 *
 *   node tools/e2e/run.mjs            # run full.mjs + new.mjs, each on a fresh home
 *   node tools/e2e/run.mjs --shots D  # also keep screenshots in directory D
 *
 * Needs Node 22+ (built-in WebSocket) and a Chromium-based browser (Edge/Chrome).
 * Python is located through AP_PYTHON, python3/python on PATH, common Windows
 * install folders and the bundled Doubao sandbox runtime.
 */
import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const PROJECT = path.resolve(HERE, '..', '..');
const sleep = (ms) => new Promise(r => setTimeout(r, ms));

function findPython() {
  const candidates = [];
  if (process.env.AP_PYTHON) candidates.push(process.env.AP_PYTHON);
  candidates.push('python3', 'python');
  const env = process.env;
  const globDirs = (root, suffix) => {
    try {
      return fs.readdirSync(root).sort().reverse().map(name => path.join(root, name, suffix));
    } catch (e) { return []; }
  };
  if (env.LOCALAPPDATA) {
    candidates.push(...globDirs(path.join(env.LOCALAPPDATA, 'Programs', 'Python'), 'python.exe'));
    candidates.push(...globDirs(path.join(env.LOCALAPPDATA, 'Doubao', 'User Data', 'sandbox_runtime', 'bases'), path.join('python', 'python.exe')));
  }
  for (const cand of candidates) {
    const probe = spawnSync(cand, ['--version'], { encoding: 'utf8' });
    if (probe.status === 0 && /Python 3\.\d+/.test((probe.stdout || '') + (probe.stderr || ''))) return cand;
  }
  return null;
}

async function waitForPort(file, timeoutMs = 20000) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeoutMs) {
    if (fs.existsSync(file)) {
      const txt = fs.readFileSync(file, 'utf8').trim();
      if (txt) return txt;
    }
    await sleep(120);
  }
  throw new Error('GUI test server did not report a port');
}

async function runSuite(python, suite, shotsRoot) {
  const base = fs.mkdtempSync(path.join(os.tmpdir(), 'ap_e2e_'));
  const home = path.join(base, 'home');
  const portFile = path.join(base, 'port.txt');
  const shots = shotsRoot ? path.join(shotsRoot, suite.replace(/\.mjs$/, '')) : path.join(base, 'shots');
  fs.mkdirSync(home, { recursive: true });
  fs.mkdirSync(shots, { recursive: true });

  const server = spawn(python, [path.join(HERE, 'server.py'), home, portFile], { stdio: 'ignore' });
  let code = 1;
  try {
    const port = await waitForPort(portFile);
    const run = spawn(process.execPath, [path.join(HERE, suite), `http://127.0.0.1:${port}/`],
      { stdio: 'inherit', env: { ...process.env, AP_SHOTS: shots } });
    code = await new Promise((res) => run.on('exit', (c) => res(c === null ? 1 : c)));
  } finally {
    try { server.kill(); } catch (e) { /* already stopped */ }
  }
  const resultFile = path.join(shots, suite === 'full.mjs' ? 'e2e_results.json' : 'e2e_new_results.json');
  let summary = { passed: 0, total: 0, failed: [] };
  if (fs.existsSync(resultFile)) {
    const data = JSON.parse(fs.readFileSync(resultFile, 'utf8'));
    summary = { passed: data.results.filter(r => r.ok).length, total: data.results.length, failed: data.results.filter(r => !r.ok).map(r => r.name) };
  }
  return { suite, code, passed: summary.passed, total: summary.total, failed: summary.failed, shots, home };
}

const args = process.argv.slice(2);
let shotsRoot = null;
const sIdx = args.indexOf('--shots');
if (sIdx >= 0 && args[sIdx + 1]) shotsRoot = path.resolve(args[sIdx + 1]);

const python = findPython();
if (!python) {
  console.error('Python 3.9+ not found. Set AP_PYTHON to a python executable.');
  process.exit(2);
}
let failed = 0;
let passedChecks = 0;
let totalChecks = 0;
for (const suite of ['full.mjs', 'new.mjs']) {
  const res = await runSuite(python, suite, shotsRoot);
  passedChecks += res.passed;
  totalChecks += res.total;
  const ok = res.code === 0 && res.total > 0 && res.failed.length === 0;
  console.log(`${ok ? 'PASS' : 'FAIL'} ${suite}: ${res.passed}/${res.total} checks (exit ${res.code})`);
  if (res.failed.length) console.log('  failed: ' + res.failed.join('; '));
  if (shotsRoot) console.log('  screenshots: ' + res.shots);
  if (!ok) failed += 1;
}
console.log(`TOTAL ${passedChecks}/${totalChecks} checks, suites failed: ${failed}`);
process.exit(failed ? 1 : 0);
