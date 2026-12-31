import { launch, close } from './cdp_lib.mjs';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const url = process.argv[2];
const out = process.env.AP_SHOTS || path.join(os.tmpdir(), 'ap_shots_new');
fs.mkdirSync(out, { recursive: true });
const results = [];
const check = (name, cond, detail = '') => { results.push({ name, ok: !!cond, detail }); if (!cond) console.error('FAIL ' + name + ' ' + detail); };
const sleep = (ms) => new Promise(r => setTimeout(r, ms));

const inst = await launch(url, { width: 1440, height: 940 });
const { cdp, logs } = inst;
const ev = (expr) => cdp.eval(expr);
const click = async (sel) => ev(`(()=>{const e=document.querySelector(${JSON.stringify(sel)}); if(!e) throw new Error('missing '+${JSON.stringify(sel)}); e.click(); return true})()`);
const setVal = async (sel, val) => ev(`(()=>{const e=document.querySelector(${JSON.stringify(sel)}); if(!e) throw new Error('missing '+${JSON.stringify(sel)}); const proto = e.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:(e.tagName==='SELECT'?HTMLSelectElement.prototype:HTMLInputElement.prototype); Object.getOwnPropertyDescriptor(proto,'value').set.call(e, ${JSON.stringify(val)}); e.dispatchEvent(new Event('input',{bubbles:true})); e.dispatchEvent(new Event('change',{bubbles:true})); return e.value})()`);
const wait = (sel, ms = 6000) => cdp.waitFor(`!!document.querySelector(${JSON.stringify(sel)})`, ms);
const shot = (name) => cdp.shot(name);

// boot + language + create passport
await cdp.waitFor('document.body.dataset.ready === "1"', 8000);
await click('#lang-grid .lang-btn[data-code="zh-CN"]');
await sleep(120);
await click('#ob-continue');
await wait('#app:not(.hidden)', 5000);
await click('[data-action="dash-create"]');
await wait('form[data-form="new-passport"]');
await setVal('form[data-form="new-passport"] input[name="owner"]', '功能测试');
await click('form[data-form="new-passport"] button[type="submit"]');
check('passport created', await wait('.hero:not(.hero-empty)', 6000));
await sleep(350);
const titleAfterCreate = await ev('document.title');
check('document title carries owner name', titleAfterCreate.includes('Agent Passport') && titleAfterCreate.includes('功能测试'), titleAfterCreate);

// --- R1 dashboard stat click jumps to section
check('dashboard stats are buttons', (await ev('document.querySelectorAll(".grid.stats button.stat-link").length')) === 6);
await click('.grid.stats button.stat-link[data-section="tasks"]');
check('stat click navigates to passport', await wait('.page-passport .section-block', 5000));
check('target section highlighted', await ev('!!document.querySelector("#sec-tasks.flash")'));
check('sidebar marks current page with aria-current',
  (await ev('(document.querySelector("#sidebar [aria-current=\\"page\\"]")||{dataset:{}}).dataset.nav')) === 'passport',
  await ev('(document.querySelector("#sidebar [aria-current=\\"page\\"]")||{dataset:{}}).dataset.nav'));
await sleep(250);
await shot('n01_goto_section.png');

// --- R2 edit memory item
await click('.item-card [data-action="edit-item"][data-section="memory"]');
check('edit modal opens prefilled', await wait('#edit-fields textarea[name="fact"]'));
const pref = await ev(`document.querySelector('#edit-fields textarea[name="fact"]').value`);
check('edit prefilled with existing fact', pref.length > 0, pref.slice(0, 40));
await setVal('#edit-fields textarea[name="fact"]', '编辑后的记忆：喜欢简洁直接的回复');
await ev(`(()=>{document.querySelector('form[data-form="edit-item"]').requestSubmit(); return true})()`);
await sleep(700);
check('memory fact updated', (await ev('S.data.memory[0].fact')) === '编辑后的记忆：喜欢简洁直接的回复', await ev('JSON.stringify(S.data.memory[0])'));
check('edit modal closed after save', await ev(`!document.querySelector('form[data-form="edit-item"]')`));
await shot('n02_after_edit.png');

// --- R3 edit task status -> done (while a search filter is active)
await setVal('#item-search', '示例');
await sleep(250);
check('search filter hides unrelated cards', await ev('document.querySelectorAll(".page-passport .item-card:not([style*=\\"none\\"])").length') >= 1);
await click('.item-card [data-action="edit-item"][data-section="tasks"]');
await wait('#edit-fields select[name="status"]');
await setVal('#edit-fields select[name="status"]', 'done');
await ev(`(()=>{document.querySelector('form[data-form="edit-item"]').requestSubmit(); return true})()`);
await sleep(700);
check('task status changed to done', (await ev('S.data.tasks[0].status')) === 'done', await ev('JSON.stringify(S.data.tasks[0])'));
check('search keyword survives an edit', (await ev('S.searchQuery')) === '示例' && (await ev('document.getElementById("item-search").value')) === '示例',
  await ev('JSON.stringify({q:S.searchQuery, v:document.getElementById("item-search").value})'));
await setVal('#item-search', '');
await sleep(200);

// --- R4 search no-match hint
await setVal('#item-search', 'zzzz-no-such-item');
await sleep(250);
check('no-match hint visible', await ev('!document.getElementById("search-empty").hidden'));
check('all cards hidden', await ev('Array.from(document.querySelectorAll(".page-passport .item-card")).every(c => c.style.display === "none")'));
await shot('n03_search_empty.png');
await setVal('#item-search', '');
await sleep(200);
check('no-match hint hides after clear', await ev('document.getElementById("search-empty").hidden'));

// --- R5 palette Ctrl+K
await ev(`document.dispatchEvent(new KeyboardEvent('keydown',{key:'k',ctrlKey:true,bubbles:true}))`);
check('palette opens with Ctrl+K', await wait('#palette-input'));
check('palette lists 9 pages', (await ev('document.querySelectorAll("#palette-list .palette-item").length')) === 9);
await shot('n04_palette.png');
await setVal('#palette-input', '历史');
await sleep(200);
const visPages = await ev(`Array.from(document.querySelectorAll('#palette-list .palette-item')).filter(b=>!b.hidden).map(b=>b.dataset.page).join(',')`);
check('palette filters by text', visPages.split(',').includes('history'), visPages);
await ev(`document.getElementById('palette-input').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}))`);
check('Enter in palette navigates', await wait('.page-history', 5000));
check('palette closed after jump', await ev(`!document.querySelector('#palette-input')`));
await sleep(300);

// --- R6 snapshot preview + restore from preview
check('history rows show preview button', (await ev(`document.querySelectorAll('.history-row [data-action="history-preview"]').length`)) >= 1);
await click('.history-row [data-action="history-preview"]');
check('snapshot preview modal renders', await wait('#modal-root pre.preview', 5000));
const pvText = await ev(`document.querySelector('#modal-root pre.preview').textContent`);
check('preview contains passport JSON', pvText.includes('"owner"') && pvText.length > 80, String(pvText.length));
await sleep(200);
await shot('n05_snapshot_preview.png');
await click('#modal-root [data-action="history-restore"]');
check('confirm dialog replaces preview', await wait('#confirm-yes', 3000));
await click('#confirm-yes');
await sleep(1100);
check('modal closed after restore', await ev(`!document.querySelector('#modal-root .modal')`));
check('data still loaded after restore', await ev('!!(S.exists && S.data && S.data.owner)'));
await shot('n06_after_restore.png');

// --- R7 profile create + rename
await click('[data-nav="settings"]');
await wait('form[data-form="profile-create"]');
check('sidebar aria-current follows navigation',
  (await ev('(document.querySelector("#sidebar [aria-current=\\"page\\"]")||{dataset:{}}).dataset.nav')) === 'settings');
await setVal('#profile-name', 'work');
await ev(`(()=>{document.querySelector('form[data-form="profile-create"]').requestSubmit(); return true})()`);
await sleep(900);
check('profile created & active', (await ev('S.currentProfile')) === 'work', await ev('JSON.stringify({cur:S.currentProfile, profs:(S.profiles||[]).map(p=>p.name)})'));
check('rename buttons rendered', (await ev(`document.querySelectorAll('[data-action="profile-rename"]').length`)) >= 1);
await click('[data-action="profile-rename"][data-name="work"]');
check('rename modal opens', await wait('form[data-form="profile-rename"] input[name="new_name"]'));
await setVal('form[data-form="profile-rename"] input[name="new_name"]', 'study');
await ev(`(()=>{document.querySelector('form[data-form="profile-rename"]').requestSubmit(); return true})()`);
await sleep(900);
check('profile renamed & active', (await ev('S.currentProfile')) === 'study', await ev('JSON.stringify({cur:S.currentProfile, file:S.file})'));
check('renamed file active in S.file', (await ev('S.file')).includes('study.passport.json'), await ev('S.file'));
check('old profile name gone', !(await ev('(S.profiles||[]).map(p=>p.name).join(",")')).split(',').includes('work'), await ev('(S.profiles||[]).map(p=>p.name).join(",")'));
const titleAfterRename = await ev('document.title');
check('document title stays in sync after profile switch', titleAfterRename.includes('Agent Passport') && (titleAfterRename.includes('你的名字') || titleAfterRename.includes('study')), titleAfterRename);
await shot('n07_profile_renamed.png');

// --- R8 import drop hint visible
await click('[data-nav="import"]');
await wait('#import-text');
check('import drop hint rendered', (await ev(`(document.querySelector('.drop-hint')||{textContent:''}).textContent.length`)) > 5);

console.log(JSON.stringify({ passed: results.filter(r => r.ok).length, total: results.length, failed: results.filter(r => !r.ok), consoleLogs: logs }, null, 2));
fs.writeFileSync(path.join(out, 'e2e_new_results.json'), JSON.stringify({ results, logs }, null, 2));
await close(inst);
if (results.some(r => !r.ok)) process.exitCode = 1;
