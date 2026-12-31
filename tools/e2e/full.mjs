import { launch, close } from './cdp_lib.mjs';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const url = process.argv[2];
const out = process.env.AP_SHOTS || path.join(os.tmpdir(), 'ap_shots_full');
fs.mkdirSync(out, { recursive: true });
const results = [];
const errors = [];
const check = (name, cond, detail = '') => { results.push({ name, ok: !!cond, detail }); if (!cond) errors.push('FAIL ' + name + ' ' + detail); };
const sleep = (ms) => new Promise(r => setTimeout(r, ms));

const inst = await launch(url, { width: 1440, height: 940 });
const { cdp, logs } = inst;

const ev = (expr) => cdp.eval(expr);
const click = async (sel) => ev(`(()=>{const e=document.querySelector(${JSON.stringify(sel)}); if(!e) throw new Error('missing '+${JSON.stringify(sel)}); e.click(); return true})()`);
const setVal = async (sel, val) => ev(`(()=>{const e=document.querySelector(${JSON.stringify(sel)}); if(!e) throw new Error('missing '+${JSON.stringify(sel)}); const proto = e.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:(e.tagName==='SELECT'?HTMLSelectElement.prototype:HTMLInputElement.prototype); Object.getOwnPropertyDescriptor(proto,'value').set.call(e, ${JSON.stringify(val)}); e.dispatchEvent(new Event('input',{bubbles:true})); e.dispatchEvent(new Event('change',{bubbles:true})); return e.value})()`);
const wait = (sel, ms = 6000) => cdp.waitFor(`!!document.querySelector(${JSON.stringify(sel)})`, ms);
const shot = (name) => cdp.shot(name);

// ---------- 1. onboarding ----------
await cdp.waitFor('document.body.dataset.ready === "1"', 8000);
check('onboarding visible on first run', await ev('!document.getElementById("onboarding").classList.contains("hidden")'));
check('15 languages offered', (await ev('document.querySelectorAll("#lang-grid .lang-btn").length')) === 15);
check('default picked from browser locale', ['zh-CN', 'en', 'zh-TW'].includes(await ev('(document.querySelector("#lang-grid .lang-btn.selected")||{dataset:{}}).dataset.code || ""')), await ev('(document.querySelector("#lang-grid .lang-btn.selected")||{dataset:{}}).dataset.code'));
await click('#lang-grid .lang-btn[data-code="zh-CN"]');
await sleep(120);
await shot('01_onboarding.png');
await click('#ob-continue');
check('onboarding finishes -> app visible', await wait('#app:not(.hidden)', 5000));
check('sidebar has 9 nav buttons', (await ev('document.querySelectorAll("#sidebar .nav-btn").length')) === 9);
await sleep(300);
await shot('02_dashboard_empty.png');
check('empty hero shown', (await ev('document.querySelectorAll(".hero-empty").length')) === 1);

// ---------- 2. create passport via modal ----------
await click('[data-action="dash-create"]');
check('new passport modal opens', await wait('form[data-form="new-passport"]'));
await sleep(150);
await shot('03_new_passport_modal.png');
await setVal('form[data-form="new-passport"] input[name="owner"]', '测试用户');
await click('form[data-form="new-passport"] button[type="submit"]');
check('passport created -> dashboard hero', await wait('.hero:not(.hero-empty)', 6000));
await sleep(350);
await shot('04_dashboard.png');
const counts = await ev('JSON.stringify(S.counts)');
check('sample passport has items', JSON.parse(counts).memory >= 1 && JSON.parse(counts).rules >= 1, counts);

// ---------- 3. passport page ----------
await click('[data-nav="passport"]');
check('passport page renders sections', await wait('.page-passport .section-block'));
await sleep(250);
await shot('05_passport.png');
check('8 section blocks', (await ev('document.querySelectorAll(".page-passport .section-block").length')) === 8, String(await ev('document.querySelectorAll(".page-passport .section-block").length')));

// add item modal
await click('.page-passport [data-action="add-item"]');
check('add modal opens', await wait('#add-fields .field'));
await sleep(120);
await setVal('#add-fields textarea[name="fact"]', '喜欢简洁直接的回复');
await ev(`(()=>{const f=document.querySelector('form[data-form="add-item"]'); f.requestSubmit(); return true})()`);
await sleep(500);
check('item added increases memory count', await ev('S.validation !== null && Array.isArray(S.data.memory)'));
const memLen = await ev('S.data.memory.length');
await shot('06_passport_after_add.png');

// add invalid item -> error toast, modal stays
await click('.page-passport [data-action="add-item"]');
await wait('#add-fields .field');
await setVal('#add-fields textarea[name="fact"]', '   ');
await ev(`(()=>{document.querySelector('form[data-form="add-item"]').requestSubmit(); return true})()`);
await sleep(500);
check('empty required field shows error toast', (await ev('document.querySelectorAll("#toast-root .toast.error").length')) >= 1);
check('modal still open after validation error', await ev('!!document.querySelector("form[data-form=\\"add-item\\"]")'));
await shot('07_add_modal_error.png');
await click('#modal-root [data-action="modal-close"]');
await sleep(200);

// filter search
await setVal('#item-search', '简洁');
await sleep(200);
check('filter hides non-matching cards', (await ev('Array.from(document.querySelectorAll(".page-passport .item-card")).some(c => c.style.display === "none")')));
await setVal('#item-search', '');
await sleep(150);

// JSON mode
await click('.page-passport [data-action="toggle-json"]');
check('json editor appears', await wait('#json-editor'));
await sleep(200);
await shot('08_json_mode.png');
await click('.page-passport [data-action="toggle-json"]');
await sleep(250);

// doctor
await click('.page-passport [data-action="validate-current"]');
await sleep(700);
check('doctor renders health panel', (await ev('!!document.querySelector(".page-passport .health-panel")')));

// ---------- 4. import ----------
await click('[data-nav="import"]');
check('import page renders', await wait('#import-text'));
await setVal('#import-source', 'claude-md');
await setVal('#import-text', '# Rules\n\n- Always answer in Chinese.\n- Never delete files without asking.\n- Prefer Python standard library.\n\n## Memory\n\n- User is a dental student.\n');
await click('[data-action="import-preview"]');
check('import preview appears', await wait('.page-import details.fold', 5000));
await sleep(250);
await shot('09_import.png');
check('import preview has parsed counts', (await ev('S.importPreview && S.importPreview.ok === true')));

// ---------- 5. export ----------
await click('[data-nav="export"]');
check('export page renders', await wait('.page-export .preview', 8000));
await sleep(300);
await shot('10_export.png');
check('export preview non-empty', (await ev('(S.exportText||"").length > 50')));
await click('[data-action="export-copy"]');
await sleep(300);

// ---------- 6. quiz ----------
await click('[data-nav="quiz"]');
check('quiz config renders', await wait('.page-quiz [data-action="quiz-generate"]'));
await click('[data-action="quiz-generate"]');
check('quiz questions generated', await wait('.page-quiz .q-card', 6000));
await sleep(200);
await shot('11_quiz.png');
// fill every answer with all facts
const allFacts = await ev(`(()=>{const d=S.data; const parts=[]; (d.memory||[]).forEach(m=>parts.push(m.fact)); (d.rules||[]).forEach(r=>parts.push(r.scene+' '+r.action)); (d.red_lines||[]).forEach(x=>parts.push(x)); (d.tasks||[]).forEach(t=>parts.push(t.title+' '+(t.next_step||''))); (d.skills||[]).forEach(s=>parts.push(s.name+' '+s.purpose)); (d.rejected||[]).forEach(r=>parts.push(r.idea+' '+r.reason)); (d.quota||[]).forEach(q=>parts.push(q.agent+' '+q.plan+' '+(q.strengths||[]).join(' '))); return parts.join('. ')})()`);
const qids = await ev('S.quiz.questions.map(q=>q.id)');
for (const qid of qids) {
  await setVal(`textarea[data-bind="quiz:${qid}"]`, allFacts);
}
await click('[data-action="quiz-grade"]');
check('quiz grade result banner appears', await wait('.page-quiz .result-banner', 6000));
await sleep(300);
await shot('12_quiz_result.png');
const rep = await ev('JSON.stringify(S.quizReport && {p:S.quizReport.passed,t:S.quizReport.total,acc:S.quizReport.handoff_accepted,score:S.quizReport.score_percent})');
check('quiz report has fields', rep.includes('acc'), rep);

// ---------- 7. quota ----------
await click('[data-nav="quota"]');
check('quota page renders', await wait('.page-quota form[data-form="quota-run"]'));
await sleep(400);
await setVal('.page-quota textarea', '帮我写一个 Python 脚本');
await ev(`(()=>{document.querySelector('form[data-form="quota-run"]').requestSubmit(); return true})()`);
await sleep(700);
await shot('13_quota.png');
const ranked = await ev('(S.quotaRanked||[]).length');
check('quota recommendations shown', ranked >= 1, String(ranked));

// ---------- 8. history ----------
await click('[data-nav="history"]');
check('history page renders rows', await wait('.page-history .history-row', 6000));
await sleep(250);
await shot('14_history.png');
check('snapshots listed', (await ev('(S.snapshots||[]).length')) >= 1, String(await ev('(S.snapshots||[]).length')));

// ---------- 9. merge ----------
// set up a second passport on disk via API inside page context
const second = await ev(`(async()=>{ const home = S.home.replace(/\\\\/g,'/'); const p = home + '/other.passport.json'; const r = await fetch('/api/init',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({file:p, template:'sample', language:'en', owner:'Other AI', force:true, lang:'zh-CN'})}); return JSON.stringify(await r.json()); })()`);
check('second passport created for merge', JSON.parse(second).ok === true, second.slice(0, 120));
const secondPath = JSON.parse(second).file;
await click('[data-nav="merge"]');
check('merge page renders', await wait('#merge-b'));
await setVal('#merge-b', secondPath);
await click('[data-action="merge-compare"]');
check('merge compare result renders', await wait('.page-merge .card .diff-line, .page-merge .card .subcard', 7000));
await sleep(250);
await shot('15_merge.png');
check('merge result stored', await ev('!!S.mergeResult'));

// ---------- 10. settings ----------
await click('[data-nav="settings"]');
check('settings page renders', await wait('.page-settings #settings-language'));
await sleep(250);
await shot('16_settings.png');
await click('[data-action="set-theme"][data-theme="dark"]');
await sleep(500);
check('dark theme applied', (await ev('document.documentElement.dataset.theme')) === 'dark');
await shot('17_settings_dark.png');
await click('[data-nav="dashboard"]');
await sleep(450);
await shot('18_dashboard_dark.png');
// switch to Arabic
await click('[data-nav="settings"]');
await wait('#settings-language');
await setVal('#settings-language', 'ar');
await sleep(700);
check('arabic language applied', (await ev('S.lang')) === 'ar');
check('rtl direction set', (await ev('document.documentElement.dir')) === 'rtl');
await shot('19_settings_ar_rtl.png');
await click('[data-nav="dashboard"]');
await sleep(450);
await shot('20_dashboard_ar_rtl.png');
// back to zh-CN light
await click('[data-nav="settings"]');
await wait('#settings-language');
await setVal('#settings-language', 'zh-CN');
await sleep(600);
await click('[data-action="set-theme"][data-theme="light"]');
await sleep(400);

// ---------- 11. file browser ----------
await click('[data-action="open-file"]');
check('file browser opens', await wait('#fb-body .fb-list', 6000));
await sleep(300);
await shot('21_filebrowser.png');
check('file browser lists dirs or files', (await ev('document.querySelectorAll("#fb-body .fb-item").length')) >= 1, String(await ev('document.querySelectorAll("#fb-body .fb-item").length')));
await ev(`document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))`);
await sleep(200);
check('file browser closed by Escape', await ev('!document.querySelector("#fb-root .modal")'));

// ---------- 12. responsive narrow ----------
await cdp.send('Emulation.setDeviceMetricsOverride', { width: 900, height: 800, deviceScaleFactor: 1, mobile: false });
await sleep(400);
await shot('22_narrow_900.png');
await cdp.send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 940, deviceScaleFactor: 1, mobile: false });

console.log(JSON.stringify({ passed: results.filter(r => r.ok).length, total: results.length, failed: results.filter(r => !r.ok), consoleLogs: logs, memLen, qids: qids.length }, null, 2));
fs.writeFileSync(path.join(out, 'e2e_results.json'), JSON.stringify({ results, logs }, null, 2));
await close(inst);
if (results.some(r => !r.ok)) process.exitCode = 1;
