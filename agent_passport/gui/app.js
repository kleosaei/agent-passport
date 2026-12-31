/* Agent Passport desktop GUI — vanilla JS single-page app (no dependencies) */
'use strict';

const $ = (sel, root) => (root || document).querySelector(sel);
const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));

const LANGS = ['en', 'zh-CN', 'zh-TW', 'ja', 'ko', 'es', 'fr', 'de', 'ru', 'pt', 'it', 'vi', 'th', 'ar', 'he'];
const EXPORT_TARGETS = ['claude', 'codex', 'deepseek', 'doubao', 'generic', 'cursor', 'windsurf', 'gemini'];
const EXPORT_TARGET_NAMES = {
  claude: 'Claude', codex: 'Codex', deepseek: 'DeepSeek', doubao: 'Doubao',
  generic: 'Generic', cursor: 'Cursor', windsurf: 'Windsurf', gemini: 'Gemini',
};
const EXPORT_SECTIONS = ['memory', 'rules', 'red_lines', 'skills', 'tasks', 'rejected', 'checklist'];
const TASK_STATUSES = ['todo', 'doing', 'done', 'cancelled', 'parked'];
const ADD_KINDS = ['memory', 'rule', 'task', 'redline', 'rejected', 'skill', 'quota'];
const SECTION_KIND = {
  memory: 'memory', rules: 'rule', tasks: 'task', red_lines: 'redline',
  rejected: 'rejected', skills: 'skill', quota: 'quota', handoff_checklist: 'checklist',
};
const EXPORT_SECTION_LABELS = {
  memory: 'section.memory', rules: 'section.rules', red_lines: 'section.red_lines',
  skills: 'section.skills', tasks: 'section.tasks', rejected: 'section.rejected',
  checklist: 'section.checklist',
};
const SIDEBAR_PAGES = ['dashboard', 'passport', 'import', 'export', 'quiz', 'quota', 'merge', 'history', 'settings'];

const S = {
  page: 'dashboard', bootstrap: null, languages: [], i18n: {}, settings: {}, lang: 'en', dir: 'ltr',
  onboardPick: '', home: '', defaultFile: '',
  file: '', exists: false, data: null, validation: null, counts: {}, summary: {}, profiles: [], currentProfile: '',
  jsonMode: false, jsonDraft: '', searchQuery: '', doctor: null,
  importText: '', importSource: 'generic-md', importPath: '', importForce: false, importOwner: '',
  importLoadedPath: '', importPreview: null,
  exportTarget: 'claude', exportLanguage: '', exportRedact: false, exportExclude: [], exportMaxChars: '',
  exportPath: '', exportForce: false, exportText: '', exportSuggested: '', exportSaved: '',
  quizLanguage: '', quizStrict: false, quiz: null, quizAnswers: {}, quizReport: null, quizError: '',
  quotaTask: '', quotaRanked: null, quotaLoaded: false,
  mergeB: '', mergeStrategy: 'first', mergeAbort: false, mergeOutput: '', mergeForce: false, mergeResult: null,
  snapshots: null, snapshotError: '',
  profileName: '', profileLang: '', profileFrom: '',
};
const F = { fb: null, addKind: 'memory' };

const ICONS = {
  dashboard: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  passport: '<rect x="4" y="3" width="16" height="18" rx="2.5"/><circle cx="12" cy="10" r="2.4"/><path d="M8.4 16.4c.8-1.5 2.1-2.2 3.6-2.2s2.8.7 3.6 2.2"/>',
  import: '<path d="M12 3v12"/><path d="M7.5 10.5L12 15l4.5-4.5"/><path d="M4 19h16"/>',
  export: '<path d="M12 16V4"/><path d="M7.5 8.5L12 4l4.5 4.5"/><path d="M4 19h16"/>',
  quiz: '<rect x="4" y="3" width="16" height="18" rx="2.5"/><path d="M8 8h8M8 12h5"/><path d="M8 16l1.5 1.5L12.2 15"/>',
  quota: '<path d="M4 20V10"/><path d="M10 20V4"/><path d="M16 20v-7"/><path d="M3 20h18"/>',
  merge: '<circle cx="6" cy="5" r="2.2"/><circle cx="6" cy="19" r="2.2"/><circle cx="18" cy="12" r="2.2"/><path d="M6 7.2v9.6"/><path d="M8.2 7.5c2.5.4 5 1.6 7.6 3.6"/><path d="M8.2 16.5c2.5-.4 5-1.6 7.6-3.6"/>',
  history: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/>',
  settings: '<path d="M4 6h9M17 6h3M4 12h3M11 12h9M4 18h10M18 18h2"/><circle cx="15" cy="6" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="16" cy="18" r="2"/>',
  folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  trash: '<path d="M4 7h16"/><path d="M9 7V4h6v3"/><path d="M6.5 7l1 13h9l1-13"/><path d="M10 11v6M14 11v6"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  x: '<path d="M6 6l12 12M18 6L6 18"/>',
  alert: '<path d="M12 3l9.5 17h-19z"/><path d="M12 9v5"/><circle cx="12" cy="17.2" r=".9" fill="currentColor" stroke="none"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6"/><circle cx="12" cy="7.6" r=".9" fill="currentColor" stroke="none"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>',
  moon: '<path d="M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  refresh: '<path d="M20 11a8 8 0 1 0-2.3 6.3"/><path d="M20 4v7h-7"/>',
  copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/>',
  edit: '<path d="M4 20h4l11-11-4-4L4 16z"/><path d="M13.5 6.5l4 4"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
  'arrow-left': '<path d="M19 12H5"/><path d="M11 6l-6 6 6 6"/>',
  'arrow-right': '<path d="M5 12h14"/><path d="M13 6l6 6-6 6"/>',
  up: '<path d="M12 19V5"/><path d="M6 11l6-6 6 6"/>',
  file: '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/>',
  external: '<path d="M14 4h6v6"/><path d="M20 4l-9 9"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
  shield: '<path d="M12 3l8 3v6c0 5-3.4 8-8 9-4.6-1-8-4-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
  play: '<path d="M7 4l13 8-13 8z"/>',
  save: '<path d="M5 4h11l3 3v13H5z"/><path d="M8 4v5h7V4"/><rect x="8" y="13" width="8" height="5"/>',
  logout: '<path d="M10 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h5"/><path d="M15 8l4 4-4 4"/><path d="M19 12H9"/>',
  sparkles: '<path d="M12 3l1.6 4.4L18 9l-4.4 1.6L12 15l-1.6-4.4L6 9l4.4-1.6z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/>',
  star: '<path d="M12 3l2.7 5.7 6.3.8-4.6 4.3 1.2 6.2L12 17l-5.6 3 1.2-6.2L3 9.5l6.3-.8z"/>',
};

function icon(name, size, cls) {
  const s = size || 18;
  const body = ICONS[name] || ICONS.info;
  return `<svg class="ico ${cls || ''}" width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${body}</svg>`;
}

function esc(v) {
  return String(v === null || v === undefined ? '' : v).replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[c]));
}

function t(key, vars) {
  const table = S.i18n[S.lang] || {};
  const fallback = S.i18n.en || {};
  let text = table[key];
  if (text === undefined || text === null) text = fallback[key];
  if (text === undefined || text === null) text = key;
  if (vars) {
    for (const k of Object.keys(vars)) text = text.split('{' + k + '}').join(String(vars[k]));
  }
  return text;
}

function isRtl(code) {
  const l = S.languages.find(x => x.code === code);
  return !!(l && l.rtl);
}

function basename(p) {
  if (!p) return '';
  const parts = String(p).split(/[\\/]/).filter(Boolean);
  return parts.length ? parts[parts.length - 1] : String(p);
}

function dirname(p) {
  if (!p) return '';
  const s = String(p);
  const i = Math.max(s.lastIndexOf('\\'), s.lastIndexOf('/'));
  if (i < 0) return '';
  if (i === 0) return s.slice(0, 1);
  if (i === 2 && s[1] === ':') return s.slice(0, 3);
  return s.slice(0, i);
}

function joinPath(dir, name) {
  const sep = dir.includes('\\') && !dir.includes('/') ? '\\' : '/';
  if (!dir) return name;
  return dir.replace(/[\\/]$/, '') + sep + name;
}

function fmtSize(n) {
  if (n === null || n === undefined) return '';
  if (n < 1024) return n + ' B';
  if (n < 1024 * 1024) return (n / 1024).toFixed(1) + ' KB';
  return (n / 1024 / 1024).toFixed(1) + ' MB';
}

function todayIsoLocal() {
  const d = new Date();
  const p = x => String(x).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

function guessClientLang() {
  const raw = (navigator.language || 'en').toLowerCase();
  if (raw.startsWith('zh')) return /(tw|hk|mo|hant)/.test(raw) ? 'zh-TW' : 'zh-CN';
  for (const code of S.languages) if (code.code.toLowerCase() === raw) return code.code;
  const base = raw.split('-')[0];
  const found = S.languages.find(x => x.code.toLowerCase().split('-')[0] === base);
  return found ? found.code : 'en';
}

/* ------------------------------------------------------------------ API */
async function api(path, body) {
  const opts = { method: body === undefined ? 'GET' : 'POST', cache: 'no-store', headers: {} };
  if (body !== undefined) {
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(Object.assign({ lang: S.lang }, body));
  }
  let res;
  try {
    res = await fetch(path, opts);
  } catch (e) {
    const err = new Error(t('err_network'));
    err.code = 'network';
    throw err;
  }
  let data = null;
  try { data = await res.json(); } catch (e) { throw new Error(t('err_bad_response')); }
  if (!res.ok || data.ok === false) {
    const err = new Error(data.error || ('HTTP ' + res.status));
    err.code = data.code || 'error';
    err.payload = data;
    err.status = res.status;
    throw err;
  }
  return data;
}

function toast(msg, type) {
  const root = $('#toast-root');
  if (!root) return;
  while (root.children.length >= 4) root.removeChild(root.firstElementChild);
  const el = document.createElement('div');
  el.className = 'toast ' + (type || 'success');
  const ic = type === 'error' ? 'alert' : (type === 'info' ? 'info' : 'check');
  el.innerHTML = `${icon(ic, 16)}<span>${esc(msg)}</span>`;
  el.addEventListener('click', () => el.remove());
  root.appendChild(el);
  setTimeout(() => { if (el.isConnected) el.remove(); }, type === 'error' ? 5200 : 3200);
}

function handleError(err) {
  const msg = (err && err.message) ? err.message : t('common.error');
  toast(msg, 'error');
  if (err && err.payload && err.payload.validation) {
    S.validation = err.payload.validation;
    if (S.page === 'passport' && !S.jsonMode) renderPage();
  }
}

async function withBusy(el, fn) {
  if (el) { el.disabled = true; el.classList.add('busy'); }
  try {
    return await fn();
  } catch (err) {
    handleError(err);
    return null;
  } finally {
    if (el && el.isConnected) { el.disabled = false; el.classList.remove('busy'); }
  }
}

/* ------------------------------------------------------------- settings */
async function saveSettings(patch) {
  const res = await api('/api/settings', patch);
  S.settings = res.settings;
  if (S.bootstrap) S.bootstrap.settings = res.settings;
  return res;
}

function applyTheme() {
  const pref = S.settings.theme || 'system';
  const sysDark = !!(window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
  document.documentElement.dataset.theme = (pref === 'dark' || (pref === 'system' && sysDark)) ? 'dark' : 'light';
}

function syncLangDocument() {
  document.documentElement.lang = S.lang;
  document.documentElement.dir = isRtl(S.lang) ? 'rtl' : 'ltr';
}

/* ------------------------------------------------------------ onboarding */
function showOnboarding() {
  $('#app').classList.add('hidden');
  $('#onboarding').classList.remove('hidden');
  const ver = S.bootstrap && S.bootstrap.version ? ('v' + S.bootstrap.version + ' · Desktop') : 'Desktop';
  $('#ob-version').textContent = ver;
  if (!S.onboardPick) S.onboardPick = guessClientLang();
  renderLangGrid();
  updateOnboardLang();
}

function renderLangGrid() {
  const grid = $('#lang-grid');
  if (!grid) return;
  grid.innerHTML = S.languages.map(l => {
    const sel = l.code === S.onboardPick;
    return `<button type="button" class="lang-btn ${sel ? 'selected' : ''}" role="option" aria-selected="${sel}" data-action="ob-lang" data-code="${esc(l.code)}">
      <span><span class="lang-native">${esc(l.name)}</span><span class="lang-code">${esc(l.code)}${l.rtl ? ' · RTL' : ''}</span></span>
      <span class="tick">${icon('check', 13)}</span></button>`;
  }).join('');
}

function updateOnboardLang() {
  const code = S.onboardPick || 'en';
  document.documentElement.lang = code;
  document.documentElement.dir = isRtl(code) ? 'rtl' : 'ltr';
  const table = S.i18n[code] || S.i18n.en || {};
  const fallback = S.i18n.en || {};
  $('#ob-continue-label').textContent = table['lang.continue'] || fallback['lang.continue'] || 'Continue';
  $('#ob-note').textContent = table['lang.note'] || fallback['lang.note'] || '';
  $('#ob-continue').disabled = !S.onboardPick;
}

async function finishOnboarding() {
  if (!S.onboardPick) return;
  const res = await api('/api/settings', { language: S.onboardPick, onboarded: true });
  S.settings = res.settings;
  S.lang = res.settings.language;
  syncLangDocument();
  await enterApp();
}

async function enterApp() {
  if (!S.settings.language || !S.i18n[S.settings.language]) {
    S.lang = (S.bootstrap && S.bootstrap.language) || 'en';
  } else {
    S.lang = S.settings.language;
  }
  syncLangDocument();
  $('#onboarding').classList.add('hidden');
  $('#app').classList.remove('hidden');
  applyTheme();
  S.page = 'dashboard';
  if (S.file) {
    await openFile(S.file, { noRender: true, silent: true });
  } else {
    resetPassportState();
  }
  renderAll();
}

/* ------------------------------------------------------------ file state */
function resetPassportState() {
  S.exists = false; S.data = null; S.validation = null; S.counts = {}; S.summary = {};
  S.jsonMode = false; S.jsonDraft = ''; S.searchQuery = ''; S.doctor = null;
  afterPassportChange();
}

function afterPassportChange() {
  S.quiz = null; S.quizReport = null; S.quizAnswers = {}; S.quizError = '';
  S.quizLanguage = (S.data && S.data.owner && S.data.owner.language) || '';
  S.quotaRanked = null; S.quotaLoaded = false;
  S.exportText = ''; S.exportSuggested = ''; S.exportSaved = ''; S.exportPath = ''; S.exportLanguage = '';
  S.doctor = null; S.snapshots = null; S.snapshotError = '';
  S.mergeB = ''; S.mergeResult = null; S.mergeOutput = '';
}

function applyOpen(res) {
  if (res.file) S.file = res.file;
  if (res.data !== undefined) S.data = res.data;
  if (res.settings) { S.settings = res.settings; if (S.bootstrap) S.bootstrap.settings = res.settings; }
  S.exists = true;
  S.validation = res.validation || null;
  S.counts = res.counts || {};
  S.summary = res.summary || {};
  S.jsonMode = false; S.jsonDraft = ''; S.searchQuery = '';
  afterPassportChange();
}

async function openFile(path, opts) {
  opts = opts || {};
  if (!path) return false;
  try {
    const res = await api('/api/passport', { file: path });
    S.file = res.file || path;
    if (res.exists) {
      S.exists = true; S.data = res.data; S.validation = res.validation;
      S.counts = res.counts || {}; S.summary = res.summary || {};
      S.jsonMode = false; S.jsonDraft = ''; S.searchQuery = '';
      afterPassportChange();
    } else {
      resetPassportState();
      S.file = res.file || path;
      S.exists = false;
    }
    await refreshProfiles();
    if (!opts.noRender) renderAll();
    if (opts.toast) toast(t('toast_opened', { name: basename(S.file) }));
    return true;
  } catch (e) {
    if (!opts.silent) toast(e.message, 'error');
    return false;
  }
}

async function refreshProfiles() {
  try {
    const res = await api('/api/profiles');
    S.profiles = res.profiles || [];
    S.currentProfile = res.current || '';
  } catch (e) { /* non-fatal */ }
}

function statusBadge() {
  if (!S.exists || !S.data) return `<span class="pill">${esc(t('dash.file_missing'))}</span>`;
  const v = S.validation || { errors: [], warnings: [], findings: [] };
  if ((v.errors && v.errors.length) || (v.findings && v.findings.length)) {
    return `<span class="pill red">${icon('alert', 11)}${esc(t('status.invalid'))}</span>`;
  }
  if (v.warnings && v.warnings.length) {
    return `<span class="pill amber">${icon('alert', 11)}${esc(t('status.warnings'))}</span>`;
  }
  return `<span class="pill green">${icon('check', 11)}${esc(t('status.valid'))}</span>`;
}

function defaultImportPath() {
  return joinPath(S.home || '', 'imported.passport.json');
}

/* ------------------------------------------------------------ shell render */
function renderAll() {
  updateDocumentTitle();
  renderSidebar();
  renderTopbar();
  renderPage();
}

function updateDocumentTitle() {
  const base = 'Agent Passport';
  const name = (S.exists && S.data) ? (((S.data.owner || {}).display_name) || basename(S.file)) : '';
  document.title = name ? (name + ' · ' + base) : (base + ' — Desktop');
}

function renderSidebar() {
  const side = $('#sidebar');
  if (!side) return;
  const navItems = SIDEBAR_PAGES.map(p => {
    const active = S.page === p;
    return `<button class="nav-btn ${active ? 'active' : ''}" data-nav="${p}" type="button"${active ? ' aria-current="page"' : ''}>${icon(p, 18, 'nav-ico')}<span>${esc(t('nav.' + p))}</span></button>`;
  }).join('');
  let mini = '';
  if (S.exists && S.data) {
    const c = S.counts || {};
    mini = `<div class="passport-mini">
      <div class="mini-top"><span class="mini-label">${esc(t('nav.passport'))}</span>${statusBadge()}</div>
      <div class="mini-name">${esc((S.data.owner && S.data.owner.display_name) || basename(S.file))}</div>
      <div class="mini-path" title="${esc(S.file)}">${esc(S.file)}</div>
      <div class="mini-counts"><span class="mini-chip">${esc(t('section.memory'))} ${c.memory || 0}</span><span class="mini-chip">${esc(t('section.rules'))} ${c.rules || 0}</span><span class="mini-chip">${esc(t('section.tasks'))} ${c.tasks || 0}</span></div>
    </div>`;
  } else {
    mini = `<div class="passport-mini"><div class="mini-top"><span class="mini-label">${esc(t('nav.passport'))}</span></div><div class="mini-path">${esc(t('dash.no_passport'))}</div></div>`;
  }
  const langName = (S.languages.find(l => l.code === S.lang) || {}).name || S.lang;
  side.innerHTML = `
    <div class="side-brand"><span class="brand-mark" aria-hidden="true"></span><div><div class="name">Agent Passport</div><span class="sub">Desktop</span></div></div>
    ${mini}
    <nav class="nav" aria-label="${esc(t('nav.dashboard'))}">${navItems}</nav>
    <div class="side-foot">
      <div class="mini-lang">${icon('globe', 14)}<span>${esc(langName)}${S.lang ? ' · ' + esc(S.lang) : ''}</span></div>
    </div>`;
}

function pageSubtitleKey(page) {
  return page + '.subtitle';
}

function renderTopbar() {
  const tb = $('#topbar');
  if (!tb) return;
  const page = S.page;
  const themeIcon = document.documentElement.dataset.theme === 'dark' ? 'sun' : 'moon';
  const themeTitle = t('topbar.theme');
  const chipName = S.exists ? ((S.data && S.data.owner && S.data.owner.display_name) || basename(S.file)) : basename(S.file) || 'passport.json';
  tb.innerHTML = `
    <div class="page-heading"><h1>${esc(t('nav.' + page))}</h1><p>${esc(t(pageSubtitleKey(page)))}</p></div>
    <div class="top-actions">
      <button class="file-chip" type="button" data-action="open-file" title="${esc(S.file || t('topbar.open'))}">${icon('folder', 15)}<span class="chip-name">${esc(chipName)}</span>${statusBadge()}</button>
      <button class="icon-btn" type="button" data-action="open-palette" title="${esc(t('palette.title'))} (Ctrl+K)" aria-label="${esc(t('palette.title'))}">${icon('search', 17)}</button>
      <button class="icon-btn" type="button" data-action="theme-toggle" title="${esc(themeTitle)}" aria-label="${esc(themeTitle)}">${icon(themeIcon, 17)}</button>
    </div>`;
}

function renderPage() {
  const content = $('#content');
  if (!content) return;
  let html = '';
  switch (S.page) {
    case 'dashboard': html = renderDashboard(); break;
    case 'passport': html = renderPassport(); break;
    case 'import': html = renderImport(); break;
    case 'export': html = renderExport(); break;
    case 'quiz': html = renderQuiz(); break;
    case 'quota': html = renderQuota(); break;
    case 'merge': html = renderMerge(); break;
    case 'history': html = renderHistory(); break;
    case 'settings': html = renderSettings(); break;
    default: html = renderDashboard();
  }
  content.innerHTML = `<div class="page page-${esc(S.page)}">${html}</div>`;
  if (S.page === 'passport' && S.searchQuery) filterCards(S.searchQuery);
  if (S.page === 'import') bindImportDrop();
}

async function navigate(page) {
  S.page = page;
  renderSidebar();
  renderTopbar();
  const content = $('#content');
  if (content) content.scrollTop = 0;
  await enterPage(page);
  if (S.page !== page) return;
  renderSidebar();
  renderTopbar();
  renderPage();
}

async function enterPage(page) {
  if (page === 'settings') {
    S.settingsStaleInit = true;
  }
  if (page === 'history' && S.exists) {
    S.snapshots = null;
    await loadSnapshots();
  }
  if (page === 'quota' && S.exists && !S.quotaLoaded) {
    await loadQuota();
  }
  if (page === 'export' && S.exists && !S.exportText) {
    try { await generateExport(); } catch (e) { /* shown in page/toast later */ }
  }
}

/* --------------------------------------------------------------- dashboard */
function emptyHero() {
  return `<div class="hero hero-empty">
    <div class="hero-ico">${icon('shield', 30)}</div>
    <h2>${esc(t('dash.empty_title'))}</h2>
    <p>${esc(t('dash.empty_desc'))}</p>
    <div class="hero-actions">
      <button class="btn primary big" type="button" data-action="dash-create">${icon('plus', 17)} ${esc(t('dash.create'))}</button>
      <button class="btn big" type="button" data-action="open-file">${icon('folder', 17)} ${esc(t('dash.open'))}</button>
      <button class="btn big" type="button" data-action="dash-import">${icon('import', 17)} ${esc(t('dash.import'))}</button>
    </div>
  </div>`;
}

function renderDashboard() {
  if (!S.exists || !S.data) return emptyHero();
  const owner = (S.data.owner && S.data.owner.display_name) || '';
  const ownerLang = (S.data.owner && S.data.owner.language) || '';
  const c = S.counts || {};
  const v = S.validation || {};
  const bad = (v.errors && v.errors.length) || (v.findings && v.findings.length);
  const warn = v.warnings && v.warnings.length;
  const statusKey = bad ? 'status.invalid' : (warn ? 'status.warnings' : 'status.valid');
  const statusText = bad ? t('status.invalid') : (warn ? t('status.warnings') : t('status.valid'));
  const statDefs = [
    ['memory', c.memory || 0, 'sparkles'],
    ['rules', c.rules || 0, 'shield'],
    ['tasks', c.tasks || 0, 'check'],
    ['quota', c.quota || 0, 'quota'],
    ['red_lines', c.red_lines || 0, 'alert'],
    ['skills', c.skills || 0, 'star'],
  ];
  const stats = statDefs.map(d => `<button class="stat stat-link" type="button" data-action="goto-section" data-section="${d[0]}" title="${esc(t('section.' + d[0]))}">
      <div class="stat-top"><span>${esc(t('section.' + d[0]))}</span><span class="stat-ico">${icon(d[2], 15)}</span></div>
      <div class="stat-value">${d[1]}</div></button>`).join('');

  const tasks = (S.data.tasks || []).filter(x => x && typeof x === 'object' && ['todo', 'doing'].includes(x.status));
  const taskRows = tasks.slice(0, 6).map(x => `<div class="task-line">
      <span class="pill ${x.status === 'doing' ? 'blue' : ''}">${esc(t('task.' + x.status))}</span>
      <div class="grow"><div class="t-title">${esc(x.title || '')}</div>
      ${x.next_step ? `<div class="t-meta">${esc(t('field.next_step'))}: ${esc(x.next_step)}</div>` : ''}
      ${x.due ? `<div class="t-meta">${esc(t('field.due'))}: ${esc(x.due)}${x.due < todayIsoLocal() ? ' · ' + esc(t('status.expired')) : ''}</div>` : ''}</div>
    </div>`).join('');

  const recent = (S.settings.recent || []).filter(p => p).slice(0, 5);
  const recentRows = recent.map(p => `<button class="recent-line" type="button" data-action="recent-open" data-path="${esc(p)}">
      ${icon('file', 16)}<div class="grow"><div class="r-name">${esc(basename(p))}</div><div class="r-path">${esc(dirname(p))}</div></div></button>`).join('');

  const quotas = Array.isArray(S.data.quota) ? S.data.quota : [];
  const quotaRows = quotas.slice(0, 6).map(q => {
    const pct = Math.max(0, Math.min(100, Number(q.remaining_percent) || 0));
    const expired = q.reset_at && q.reset_at < todayIsoLocal();
    return `<div class="task-line"><div class="grow">
        <div class="row between"><div class="t-title">${esc(q.agent || '')} ${planPill(q)} ${expired ? `<span class="pill red">${esc(t('quota.expired'))}</span>` : ''}</div><span class="muted small">${expired ? 0 : pct}%</span></div>
        <div class="quota-bar ${(pct < 20 || expired) ? 'low' : ''}"><span style="width:${expired ? 0 : pct}%"></span></div>
      </div></div>`;
  }).join('');

  return `
    <div class="hero">
      <div class="grow"><div class="eyebrow">${esc(t('dash.eyebrow'))}</div><h2>${esc(owner || '—')}</h2>
        <div class="hero-path">${esc(S.file)}</div>
        <div class="row" style="margin-top:12px">${statusBadge()}<span class="pill indigo">${icon('globe', 11)}${esc(ownerLang || S.lang)}</span><span class="pill">${esc(fmtSize((S.summary || {}).size))}</span>${statusText !== t('status.valid') ? `<span class="muted small">${esc(statusText)}</span>` : ''}</div>
      </div>
      <div class="hero-actions">
        <button class="btn" type="button" data-action="validate-current">${icon('shield', 16)} ${esc(t('passport.health'))}</button>
        <button class="btn primary" type="button" data-nav="passport">${icon('passport', 16)} ${esc(t('dash.view_passport'))}</button>
      </div>
    </div>
    <div class="grid stats">${stats}</div>
    <div class="card" style="margin-top:16px">
      <div class="card-head"><div><h2 class="card-title">${esc(t('dash.quick'))}</h2></div></div>
      <div class="quick-grid">
        <button class="quick-btn" type="button" data-action="dash-add"><span class="stat-ico">${icon('plus', 16)}</span><span>${esc(t('dash.quick_add'))}</span></button>
        <button class="quick-btn" type="button" data-action="dash-export"><span class="stat-ico">${icon('export', 16)}</span><span>${esc(t('nav.export'))}</span></button>
        <button class="quick-btn" type="button" data-action="dash-quiz"><span class="stat-ico">${icon('quiz', 16)}</span><span>${esc(t('nav.quiz'))}</span></button>
        <button class="quick-btn" type="button" data-action="dash-import"><span class="stat-ico">${icon('import', 16)}</span><span>${esc(t('nav.import'))}</span></button>
      </div>
    </div>
    <div class="grid two" style="margin-top:16px">
      <div class="card"><div class="card-head"><h2 class="card-title">${esc(t('dash.open_tasks'))}</h2><button class="btn small ghost" type="button" data-nav="passport">${esc(t('common.view'))}</button></div>
        ${taskRows || `<div class="empty" style="padding:20px">${esc(t('dash.no_open_tasks'))}</div>`}</div>
      <div class="card"><div class="card-head"><h2 class="card-title">${esc(t('dash.recent'))}</h2></div>
        ${recentRows || `<div class="empty" style="padding:20px">${esc(t('dash.recent_empty'))}</div>`}</div>
    </div>
    <div class="card" style="margin-top:16px"><div class="card-head"><h2 class="card-title">${esc(t('dash.quota_overview'))}</h2><button class="btn small ghost" type="button" data-nav="quota">${esc(t('quota.recommend'))}</button></div>
      ${quotaRows || `<div class="empty" style="padding:20px">${esc(t('dash.no_quota'))}</div>`}</div>`;
}

/* ---------------------------------------------------------------- passport */
function healthPanel(v, extraDoctor) {
  if (!v) return '';
  const errors = v.errors || [];
  const warnings = v.warnings || [];
  const findings = v.findings || [];
  const bad = errors.length || findings.length;
  const warn = !bad && warnings.length;
  const cls = bad ? 'bad' : (warn ? 'warn' : 'ok');
  const title = bad ? t('passport.health_bad') : (warn ? t('passport.health_warn') : t('passport.health_ok'));
  const ico = bad ? 'alert' : (warn ? 'alert' : 'shield');
  let items = '';
  errors.forEach(x => { items += `<li>${esc(x)}</li>`; });
  findings.forEach(f => { items += `<li><b>${esc(t('passport.privacy_title'))}</b> · ${esc(f.kind)}: ${esc(f.preview)}</li>`; });
  warnings.forEach(x => { items += `<li>${esc(x)}</li>`; });
  return `<div class="health-panel ${cls}">
    <h3>${icon(ico, 16)} ${esc(title)}</h3>
    ${extraDoctor ? `<div class="small muted">${esc(t('passport.stale_days_note', { n: extraDoctor.stale_days }))}</div>` : ''}
    ${items ? `<ul class="issue-list">${items}</ul>` : `<div class="small muted">${esc(t('passport.no_issues'))}</div>`}
  </div>`;
}

function planPill(q) {
  const plan = q && q.plan ? String(q.plan) : '';
  if (!plan) return '';
  if (plan.toLowerCase() === String(q.cost_tier || 'free').toLowerCase()) return '';
  return `<span class="pill">${esc(plan)}</span>`;
}

function keyForItem(section, item) {
  if (item && typeof item === 'object') {
    if (section === 'memory' || section === 'rules' || section === 'tasks') return item.id || '';
    if (section === 'quota') return item.agent || '';
    if (section === 'skills') return item.name || '';
    if (section === 'rejected') return item.idea || '';
    return JSON.stringify(item);
  }
  return String(item);
}

function renderItem(section, item, idx) {
  let main = '';
  let key = keyForItem(section, item);
  if (section === 'memory') {
    const conf = item.confidence || 'unconfirmed';
    const cls = conf === 'verified' ? 'green' : (conf === 'guess' ? 'amber' : 'blue');
    main = `<div class="item-title">${esc(item.fact || '')}</div>
      <div class="item-meta"><span class="pill ${cls}">${esc(t('conf.' + conf))}</span><span class="pill">${esc(item.id || '')}</span>${item.source ? `<span class="muted small">${esc(t('field.source'))}: ${esc(item.source)}</span>` : ''}${item.date ? `<span class="muted small">${esc(item.date)}</span>` : ''}${item.expires ? `<span class="muted small">${esc(t('field.expires'))}: ${esc(item.expires)}${item.expires < todayIsoLocal() ? ' · ' + esc(t('status.expired')) : ''}</span>` : ''}</div>`;
  } else if (section === 'rules') {
    main = `<div class="item-title"><span class="pill indigo">${esc(item.scene || '')}</span> ${esc(item.action || '')}</div>
      <div class="item-meta"><span class="pill ${item.severity === 'must' ? 'red' : ''}">${esc(t('severity.' + (item.severity || 'must')))}</span><span class="pill">${esc(item.id || '')}</span>${item.evidence ? `<span class="muted small">${esc(t('field.evidence'))}: ${esc(item.evidence)}</span>` : ''}</div>`;
  } else if (section === 'red_lines') {
    main = `<div class="item-title">${esc(item)}</div>`;
  } else if (section === 'skills') {
    main = `<div class="item-title">${esc(item.name || '')}</div><div class="item-sub">${esc(item.purpose || '')}</div>
      <div class="item-meta">${item.trigger ? `<span class="pill">${esc(t('field.trigger'))}: ${esc(item.trigger)}</span>` : ''}${item.path ? `<span class="muted small mono">${esc(item.path)}</span>` : ''}</div>`;
  } else if (section === 'tasks') {
    const st = item.status || 'todo';
    const overdue = item.due && item.due < todayIsoLocal() && ['todo', 'doing'].includes(st);
    main = `<div class="item-title">${esc(item.title || '')}</div>
      ${item.next_step ? `<div class="item-sub">${esc(t('field.next_step'))}: ${esc(item.next_step)}</div>` : ''}
      <div class="item-meta"><span class="pill">${esc(item.id || '')}</span>${item.due ? `<span class="pill ${overdue ? 'red' : ''}">${esc(t('field.due'))}: ${esc(item.due)}${overdue ? ' · ' + esc(t('status.expired')) : ''}</span>` : ''}</div>`;
  } else if (section === 'rejected') {
    main = `<div class="item-title">${esc(item.idea || '')}</div>${item.reason ? `<div class="item-sub">${esc(item.reason)}</div>` : ''}<div class="item-meta">${item.date ? `<span class="muted small">${esc(item.date)}</span>` : ''}</div>`;
  } else if (section === 'quota') {
    const pct = Math.max(0, Math.min(100, Number(item.remaining_percent) || 0));
    const expired = item.reset_at && item.reset_at < todayIsoLocal();
    main = `<div class="item-title">${esc(item.agent || '')} ${planPill(item)} ${expired ? `<span class="pill red">${esc(t('quota.expired'))}</span>` : ''}</div>
      <div class="item-meta"><span class="pill">${esc(t('tier.' + (item.cost_tier || 'free')))}</span><span class="muted small">${expired ? 0 : pct}% ${esc(t('quota.remaining'))}</span>${item.reset_at ? `<span class="muted small">${esc(t('field.reset_at'))}: ${esc(item.reset_at)}</span>` : ''}${(item.strengths || []).length ? `<span class="muted small">${esc((item.strengths || []).join(', '))}</span>` : ''}</div>
      <div class="quota-bar ${(pct < 20 || expired) ? 'low' : ''}" style="max-width:280px"><span style="width:${expired ? 0 : pct}%"></span></div>`;
  } else if (section === 'handoff_checklist') {
    main = `<div class="item-title">${esc(item)}</div>`;
  }
  let tools = '';
  if (section === 'tasks' && item && typeof item === 'object') {
    tools += `<select class="select sm" data-change="task-status" data-id="${esc(item.id)}" aria-label="${esc(t('field.status'))}">${TASK_STATUSES.map(s => `<option value="${s}" ${item.status === s ? 'selected' : ''}>${esc(t('task.' + s))}</option>`).join('')}</select>`;
  }
  if (SECTION_KIND[section]) {
    tools += `<button class="icon-btn small" type="button" data-action="edit-item" data-section="${esc(section)}" data-key="${esc(key)}" title="${esc(t('passport.edit_item'))}" aria-label="${esc(t('passport.edit_item'))}">${icon('edit', 15)}</button>`;
  }
  tools += `<button class="icon-btn small danger" type="button" data-action="delete-item" data-section="${esc(section)}" data-key="${esc(key)}" title="${esc(t('common.delete'))}" aria-label="${esc(t('common.delete'))}">${icon('trash', 15)}</button>`;
  const hay = (typeof item === 'string' ? item : JSON.stringify(item)).toLowerCase();
  return `<div class="item-card" data-search="${esc(hay)}"><div class="item-main">${main}</div><div class="item-tools">${tools}</div></div>`;
}

function renderPassport() {
  if (!S.exists || !S.data) return emptyHero();
  const v = S.validation || { errors: [], warnings: [], findings: [] };
  const toolbar = `<div class="toolbar">
      <div class="row">
        <input id="item-search" class="input" style="width:230px" type="search" placeholder="${esc(t('passport.search_placeholder'))}" value="${esc(S.searchQuery)}" data-filter="items" autocomplete="off">
      </div>
      <div class="card-actions">
        <button class="btn" type="button" data-action="validate-current">${icon('shield', 16)} ${esc(t('passport.validate'))}</button>
        <button class="btn" type="button" data-action="toggle-json">${icon('edit', 16)} ${esc(S.jsonMode ? t('passport.back_view') : t('passport.json_mode'))}</button>
        <button class="btn primary" type="button" data-action="add-item" data-kind="memory">${icon('plus', 16)} ${esc(t('passport.add_item'))}</button>
      </div>
    </div>`;
  if (S.jsonMode) {
    const text = S.jsonDraft || JSON.stringify(S.data, null, 2);
    return `${toolbar}
      ${healthPanel(v, S.doctor)}
      <div class="card">
        <div class="card-head"><div><h2 class="card-title">${esc(t('passport.json_title'))}</h2><p class="sub">${esc(t('passport.json_hint'))}</p></div>
          <div class="card-actions"><button class="btn" type="button" data-action="format-json">${icon('sparkles', 15)} ${esc(t('passport.format'))}</button><button class="btn" type="button" data-action="toggle-json">${esc(t('common.cancel'))}</button><button class="btn primary" type="button" data-action="json-save">${icon('save', 15)} ${esc(t('passport.save_json'))}</button></div></div>
        <textarea id="json-editor" class="json-editor" spellcheck="false" autocomplete="off">${esc(text)}</textarea>
      </div>`;
  }
  const sections = [
    { key: 'memory', kind: 'memory', ico: 'sparkles' },
    { key: 'rules', kind: 'rule', ico: 'shield' },
    { key: 'red_lines', kind: 'redline', ico: 'alert' },
    { key: 'tasks', kind: 'task', ico: 'check' },
    { key: 'quota', kind: 'quota', ico: 'quota' },
    { key: 'skills', kind: 'skill', ico: 'star' },
    { key: 'rejected', kind: 'rejected', ico: 'x' },
    { key: 'handoff_checklist', kind: null, ico: 'check' },
  ];
  const blocks = sections.map(sec => {
    const items = Array.isArray(S.data[sec.key]) ? S.data[sec.key] : [];
    const rows = items.map((item, i) => renderItem(sec.key, item, i)).join('');
    return `<section class="section-block" id="sec-${sec.key}">
      <div class="section-head"><h3><span class="sec-ico">${icon(sec.ico, 16)}</span>${esc(t('section.' + sec.key))}<span class="count">${items.length}</span></h3>
        ${sec.kind ? `<button class="btn small subtle" type="button" data-action="add-item" data-kind="${sec.kind}">${icon('plus', 13)} ${esc(t('common.add'))}</button>` : ''}</div>
      ${rows || `<div class="items-empty">${esc(t('passport.no_items'))}</div>`}
    </section>`;
  }).join('');
  return `${toolbar}${healthPanel(v, S.doctor)}<div id="search-empty" class="items-empty search-empty"${S.searchQuery ? '' : ' hidden'}>${esc(t('passport.no_match'))}</div>${blocks}`;
}

function filterCards(q) {
  q = (q || '').trim().toLowerCase();
  let visible = 0;
  $$('#content .item-card').forEach(card => {
    const show = (!q || (card.dataset.search || '').includes(q));
    card.style.display = show ? '' : 'none';
    if (show) visible++;
  });
  const empty = document.getElementById('search-empty');
  if (empty) empty.hidden = !(q && visible === 0);
}

async function runDoctorAction() {
  const res = await api('/api/doctor', { file: S.file, stale_days: S.settings.stale_days || 30 });
  S.doctor = res;
  S.validation = {
    errors: res.errors || [], warnings: res.warnings || [], findings: res.findings || [],
    valid: !(res.errors || []).length, privacy_ok: !(res.findings || []).length, ok: !!res.ok_health,
  };
  if (S.page !== 'passport') { await navigate('passport'); } else { renderAll(); }
  const issueCount = S.validation.errors.length + S.validation.findings.length + S.validation.warnings.length;
  toast(issueCount ? t('passport.health_warn') : t('passport.health_ok'), issueCount > 0 ? 'info' : 'success');
}

/* ------------------------------------------------------------------ import */
function renderImportPreview() {
  const p = S.importPreview;
  if (!p) return '';
  const c = p.counts || {};
  const chips = ['memory', 'rules', 'red_lines', 'tasks', 'quota', 'skills', 'rejected'].map(k => `<span class="pill indigo">${esc(t('section.' + k))} ${c[k] || 0}</span>`).join('');
  return `<div class="card" style="margin-top:16px">
    <div class="card-head"><div><h2 class="card-title">${esc(t('import.preview_title'))}</h2><p class="sub">${esc(t('import.preview_hint'))}</p></div>${p.language ? `<span class="pill">${icon('globe', 11)}${esc(p.language)}</span>` : ''}</div>
    <div class="chips" style="margin-bottom:12px">${chips}</div>
    ${healthPanel(p.validation)}
    <details class="fold"><summary>${esc(t('import.parsed_json'))}</summary><pre class="preview">${esc(JSON.stringify(p.data, null, 2))}</pre></details>
  </div>`;
}

function renderImport() {
  const sources = ['claude-md', 'agents-md', 'generic-md'];
  return `<div class="card">
    <div class="card-head"><div><h2 class="card-title">${esc(t('import.title'))}</h2></div></div>
    <div class="stack">
      <div class="form-grid">
        <div class="field"><label>${esc(t('import.source'))}</label><select id="import-source" class="select" data-bind="importSource">${sources.map(s => `<option value="${s}" ${S.importSource === s ? 'selected' : ''}>${esc(t('import.src_' + s))}</option>`).join('')}</select></div>
        <div class="field"><label>${esc(t('import.load_file'))}</label><div class="row"><button class="btn" type="button" data-action="import-browse-file">${icon('folder', 16)} ${esc(t('common.browse'))}</button><span class="muted small" style="overflow-wrap:anywhere">${esc(S.importLoadedPath)}</span></div></div>
      </div>
      <div class="field"><label>${esc(t('import.paste'))}</label><textarea id="import-text" class="textarea" style="min-height:210px" data-bind="importText" placeholder="${esc(t('import.paste_placeholder'))}">${esc(S.importText)}</textarea><div class="small muted drop-hint">${esc(t('import.drop_hint'))}</div></div>
      <div class="form-grid">
        <div class="field"><label>${esc(t('import.owner'))}</label><input id="import-owner" class="input" data-bind="importOwner" value="${esc(S.importOwner)}" placeholder="${esc(t('import.owner_ph'))}"></div>
        <div class="field"><label>${esc(t('import.save_as'))}</label><div class="input-group"><input id="import-path" class="input" data-bind="importPath" value="${esc(S.importPath || defaultImportPath())}"><button class="btn" type="button" data-action="import-browse-output">${esc(t('common.browse'))}</button></div></div>
      </div>
      <label class="check"><input type="checkbox" data-bind="importForce" ${S.importForce ? 'checked' : ''}> ${esc(t('common.overwrite'))}</label>
      <div class="row"><button class="btn" type="button" data-action="import-preview">${icon('search', 16)} ${esc(t('import.preview'))}</button><button class="btn primary" type="button" data-action="import-save">${icon('save', 16)} ${esc(t('import.save'))}</button></div>
    </div>
  </div>${renderImportPreview()}`;
}

function bindImportDrop() {
  const ta = document.getElementById('import-text');
  if (!ta) return;
  const over = (e) => { e.preventDefault(); ta.classList.add('drop-active'); };
  const leave = () => ta.classList.remove('drop-active');
  ta.addEventListener('dragover', over);
  ta.addEventListener('dragenter', over);
  ta.addEventListener('dragleave', leave);
  ta.addEventListener('drop', (e) => {
    e.preventDefault();
    ta.classList.remove('drop-active');
    const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (!f) return;
    const reader = new FileReader();
    reader.onload = () => {
      S.importText = String(reader.result || '');
      S.importLoadedPath = f.name || '';
      S.importPreview = null;
      renderPage();
      toast(t('import.loaded', { name: f.name || '' }), 'info');
    };
    reader.onerror = () => toast(t('common.error'), 'error');
    reader.readAsText(f);
  });
}

/* ------------------------------------------------------------------ export */
function langOptions(selected, includeAuto, autoLabel) {
  let html = '';
  if (includeAuto) html += `<option value="">${esc(autoLabel || '')}</option>`;
  html += S.languages.map(l => `<option value="${esc(l.code)}" ${l.code === selected ? 'selected' : ''}>${esc(l.name)} (${esc(l.code)})</option>`).join('');
  return html;
}

function renderExport() {
  if (!S.exists || !S.data) return emptyHero();
  const targetOpts = EXPORT_TARGETS.map(x => `<option value="${x}" ${S.exportTarget === x ? 'selected' : ''}>${esc(EXPORT_TARGET_NAMES[x])}</option>`).join('');
  const excludeChecks = EXPORT_SECTIONS.map(sec => `<label class="check"><input type="checkbox" data-change="export-exclude" value="${sec}" ${S.exportExclude.includes(sec) ? 'checked' : ''}> ${esc(t(EXPORT_SECTION_LABELS[sec]))}</label>`).join('');
  const preview = S.exportText
    ? `<pre class="preview">${esc(S.exportText)}</pre>`
    : `<div class="empty"><p>${esc(t('export.preview_empty'))}</p><button class="btn small primary" type="button" data-action="export-generate">${esc(t('export.generate'))}</button></div>`;
  return `<div class="card">
    <div class="card-head"><div><h2 class="card-title">${esc(t('export.settings_title'))}</h2></div><button class="btn small" type="button" data-action="export-generate">${icon('refresh', 15)} ${esc(t('export.generate'))}</button></div>
    <div class="form-grid cols-3">
      <div class="field"><label>${esc(t('export.target'))}</label><select id="export-target" class="select" data-bind="exportTarget">${targetOpts}</select></div>
      <div class="field"><label>${esc(t('export.language'))}</label><select class="select" data-bind="exportLanguage">${langOptions(S.exportLanguage, true, t('export.passport_language'))}</select></div>
      <div class="field"><label>${esc(t('export.max_chars'))}</label><input class="input" type="number" min="0" step="100" data-bind="exportMaxChars" value="${esc(S.exportMaxChars)}" placeholder="0"></div>
      <div class="span-2"><label class="field-label">${esc(t('export.exclude'))}</label><div class="opt-grid" style="margin-top:8px">${excludeChecks}</div></div>
      <div class="field"><label class="field-label">${esc(t('export.options'))}</label><label class="check"><input type="checkbox" data-bind="exportRedact" ${S.exportRedact ? 'checked' : ''}> ${esc(t('export.redact'))}</label></div>
    </div>
    <hr class="divider">
    <div class="form-grid">
      <div class="field"><label>${esc(t('export.output'))}</label><div class="input-group"><input id="export-path" class="input" data-bind="exportPath" value="${esc(S.exportPath || S.exportSuggested || '')}" placeholder="${esc(t('export.output_ph'))}"><button class="btn" type="button" data-action="export-browse">${esc(t('common.browse'))}</button></div></div>
      <div class="field"><label class="field-label">${esc(t('export.actions'))}</label><div class="row"><label class="check"><input type="checkbox" data-bind="exportForce" ${S.exportForce ? 'checked' : ''}> ${esc(t('common.overwrite'))}</label></div><div class="row" style="margin-top:6px"><button class="btn primary" type="button" data-action="export-save">${icon('save', 16)} ${esc(t('export.save'))}</button><button class="btn" type="button" data-action="export-copy">${icon('copy', 16)} ${esc(t('export.copy'))}</button></div></div>
    </div>
  </div>
  <div class="card" style="margin-top:16px">
    <div class="card-head"><div><h2 class="card-title">${esc(t('export.preview'))}</h2><p class="sub">${S.exportText ? esc(t('export.chars', { n: S.exportText.length })) : esc(t('export.preview_sub'))}</p></div>${S.exportText ? `<span class="pill indigo">${esc(EXPORT_TARGET_NAMES[S.exportTarget] || S.exportTarget)}</span>` : ''}</div>
    ${preview}
  </div>`;
}

async function generateExport() {
  const payload = {
    file: S.file, target: S.exportTarget || 'claude', language: S.exportLanguage || '',
    redact: !!S.exportRedact, exclude: S.exportExclude || [],
    max_chars: S.exportMaxChars ? Number(S.exportMaxChars) : 0, save: false,
  };
  const res = await api('/api/export', payload);
  S.exportText = res.text || '';
  S.exportSuggested = res.suggested_path || '';
  if (!S.exportPath) S.exportPath = S.exportSuggested;
  S.exportSaved = '';
}

/* -------------------------------------------------------------------- quiz */
function renderQuizResult(report) {
  if (!report) return '';
  const ok = !!report.handoff_accepted;
  return `<div class="result-banner ${ok ? 'green' : 'red'}">
    <div><h3>${icon(ok ? 'check' : 'x', 18)} ${esc(ok ? t('quiz.accepted') : t('quiz.rejected'))}</h3>
      <div class="small">${esc(t('quiz.passed_line', { p: report.passed, n: report.total, ratio: Math.round((report.min_ratio || 0.5) * 100) }))}</div></div>
    <div class="score">${esc(report.score_percent)}%</div>
  </div>`;
}

function renderQuiz() {
  if (!S.exists || !S.data) return emptyHero();
  const ownerLang = (S.data.owner && S.data.owner.language) || S.lang;
  const config = `<div class="card">
    <div class="card-head"><div><h2 class="card-title">${esc(t('quiz.config_title'))}</h2></div></div>
    <div class="form-grid cols-3">
      <div class="field"><label>${esc(t('quiz.language'))}</label><select class="select" data-bind="quizLanguage">${langOptions(S.quizLanguage, true, t('export.passport_language') + ' (' + (ownerLang || 'en') + ')')}</select></div>
      <div class="field"><label class="field-label">${esc(t('quiz.options'))}</label><label class="check"><input type="checkbox" data-bind="quizStrict" ${S.quizStrict ? 'checked' : ''}> ${esc(t('quiz.strict'))}</label></div>
      <div class="field" style="justify-content:flex-end"><button class="btn primary" type="button" data-action="quiz-generate">${icon('play', 15)} ${esc(t('quiz.generate'))}</button></div>
    </div>
  </div>`;
  if (!S.quiz) return config;
  const questions = S.quiz.questions || [];
  if (!questions.length) return `${config}<div class="card" style="margin-top:16px"><div class="empty"><h3>${esc(t('quiz.no_questions'))}</h3><p>${esc(t('quiz.no_questions_hint'))}</p></div></div>`;
  const reportById = {};
  if (S.quizReport) (S.quizReport.results || []).forEach(r => { reportById[r.id] = r; });
  const cards = questions.map((q, i) => {
    const r = reportById[q.id];
    const ans = S.quizAnswers[q.id] || '';
    let result = '';
    if (r) {
      result = `<div class="item-meta" style="margin-top:8px">${r.passed ? `<span class="pill green">${icon('check', 11)}${esc(t('quiz.pass'))}</span>` : `<span class="pill red">${icon('x', 11)}${esc(t('quiz.fail'))}</span>`}${r.required ? `<span class="muted small">${esc(t('quiz.required', { n: r.required }))}</span>` : ''}</div>
        ${(r.matched || []).length ? `<div class="small muted" style="margin-top:6px">${esc(t('quiz.matched'))}</div><div class="kw-chips">${r.matched.map(k => `<span class="kw hit">${esc(k)}</span>`).join('')}</div>` : ''}
        ${(r.expected_keywords || []).length ? `<div class="small muted" style="margin-top:6px">${esc(t('quiz.expected'))}</div><div class="kw-chips">${r.expected_keywords.map(k => `<span class="kw ${(r.matched || []).includes(k) ? 'hit' : ''}">${esc(k)}</span>`).join('')}</div>` : ''}`;
    }
    return `<div class="q-card">
      <div class="q-head"><span class="q-num">${i + 1}</span><div class="grow"><div class="q-text">${esc(q.question)}</div><div class="q-type">${esc(q.id)} · ${esc(q.type)}</div></div>${r ? (r.passed ? `<span class="pill green">${icon('check', 11)}${esc(t('quiz.pass'))}</span>` : `<span class="pill red">${icon('x', 11)}${esc(t('quiz.fail'))}</span>`) : ''}</div>
      <textarea class="textarea" data-bind="quiz:${esc(q.id)}" placeholder="${esc(t('quiz.answer_placeholder'))}">${esc(ans)}</textarea>
      ${result}
    </div>`;
  }).join('');
  return `${config}
    <div class="card" style="margin-top:16px">
      <div class="card-head"><div><h2 class="card-title">${esc(t('quiz.questions_title', { n: questions.length }))}</h2><p class="sub mono">quiz_id: ${esc(S.quiz.quiz_id)} · ${esc(S.quiz.language)}</p></div><button class="btn small ghost" type="button" data-action="quiz-retry">${icon('refresh', 15)} ${esc(t('quiz.retry'))}</button></div>
      ${S.quizError ? `<div class="health-panel bad"><h3>${icon('alert', 16)} ${esc(t('common.error'))}</h3><div class="small">${esc(S.quizError)}</div></div>` : ''}
      ${renderQuizResult(S.quizReport)}
      ${cards}
      <div class="row" style="margin-top:16px"><button class="btn primary" type="button" data-action="quiz-grade">${icon('check', 16)} ${esc(t('quiz.grade'))}</button></div>
    </div>`;
}

/* ------------------------------------------------------------------- quota */
async function loadQuota() {
  try {
    const res = await api('/api/quota', { file: S.file, task: S.quotaTask || '' });
    S.quotaRanked = res.ranked || [];
    S.quotaHas = !!res.has_quota;
    S.quotaLoaded = true;
  } catch (e) {
    S.quotaRanked = [];
    S.quotaHas = true;
    S.quotaLoaded = true;
    toast(e.message, 'error');
  }
}

function renderQuotaCard(q, idx) {
  const pct = Math.max(0, Math.min(100, Number(q.remaining_percent) || 0));
  const effective = q.expired ? 0 : pct;
  return `<div class="quota-card">
    <span class="rank-badge">#${idx + 1}</span>
    <div class="grow">
      <div class="row between"><div class="row" style="gap:7px"><strong>${esc(q.agent || '')}</strong>${planPill(q)}<span class="pill indigo">${esc(t('tier.' + (q.cost_tier || 'free')))}</span>${q.expired ? `<span class="pill red">${esc(t('quota.expired'))}</span>` : ''}</div><span class="pill green">${esc(t('quota.score'))} ${esc(q.score)}</span></div>
      <div class="quota-bar ${(effective < 20) ? 'low' : ''}"><span style="width:${effective}%"></span></div>
      <div class="item-meta"><span class="muted small">${esc(t('quota.remaining'))}: ${effective}%${q.expired ? ' ' + esc(t('quota.expired_hint')) : ''}</span>${q.reset_at ? `<span class="muted small">${esc(t('field.reset_at'))}: ${esc(q.reset_at)}</span>` : ''}</div>
      ${(q.matched_strengths || []).length ? `<div class="kw-chips">${q.matched_strengths.map(s => `<span class="kw hit">${esc(s)}</span>`).join('')}</div>` : ''}
    </div>
  </div>`;
}

function renderQuota() {
  if (!S.exists || !S.data) return emptyHero();
  const rank = S.quotaRanked || [];
  let result = '';
  if (S.quotaLoaded) {
    if (rank.length) {
      result = `<div class="section-block"><div class="section-head"><h3>${icon('quota', 16)} ${esc(t('quota.rank_title', { n: rank.length }))}</h3></div>${rank.map(renderQuotaCard).join('')}</div>`;
    } else {
      result = `<div class="card" style="margin-top:16px"><div class="empty"><h3>${esc(t('quota.empty'))}</h3><p>${esc(t('quota.empty_hint'))}</p><button class="btn primary small" type="button" data-action="quota-add">${icon('plus', 14)} ${esc(t('quota.add'))}</button></div></div>`;
    }
  }
  return `<div class="card">
    <div class="card-head"><div><h2 class="card-title">${esc(t('quota.task_title'))}</h2></div></div>
    <form data-form="quota-run" class="stack">
      <textarea class="textarea" data-bind="quotaTask" placeholder="${esc(t('quota.task_placeholder'))}">${esc(S.quotaTask)}</textarea>
      <div class="row"><button class="btn primary" type="submit">${icon('sparkles', 16)} ${esc(t('quota.recommend'))}</button></div>
    </form>
  </div>${result}`;
}

/* ------------------------------------------------------------------- merge */
function defaultMergeOutput() {
  return joinPath(dirname(S.file) || S.home || '', 'merged.passport.json');
}

function renderMergeResult() {
  const r = S.mergeResult;
  if (!r) return '';
  const conflicts = r.conflicts || [];
  const changes = r.changes || [];
  const conflictHtml = conflicts.length
    ? conflicts.map(c => `<div class="conflict-card"><strong>${esc(c.section)}${c.key ? ' / ' + esc(c.key) : ''}</strong><pre>${esc(c.detail || JSON.stringify(c, null, 2))}</pre></div>`).join('')
    : `<div class="subcard small muted">${esc(t('merge.no_conflicts'))}</div>`;
  const diffHtml = changes.length
    ? changes.map(x => `<div class="diff-line">${esc(x)}</div>`).join('')
    : `<div class="subcard small muted">${esc(t('merge.no_diff'))}</div>`;
  let banner = '';
  if (r.saved) banner = `<div class="health-panel ok"><h3>${icon('check', 16)} ${esc(t('merge.merged'))}</h3><div class="small mono">${esc(r.saved)}</div></div>`;
  else if (r.aborted) banner = `<div class="health-panel warn"><h3>${icon('alert', 16)} ${esc(t('merge.aborted'))}</h3><div class="small">${esc(t('merge.aborted_hint'))}</div></div>`;
  return `<div class="card" style="margin-top:16px">
    ${banner}
    <div class="card-head"><div><h2 class="card-title">${esc(t('merge.conflicts_title'))}</h2><p class="sub">${esc(t('merge.conflict_hint'))}</p></div><span class="pill ${conflicts.length ? 'amber' : 'green'}">${conflicts.length}</span></div>
    ${conflictHtml}
    <hr class="divider">
    <div class="card-head"><h2 class="card-title">${esc(t('merge.diff_title'))}</h2><span class="pill">${changes.length}</span></div>
    ${diffHtml}
  </div>`;
}

function renderMerge() {
  if (!S.exists || !S.data) return emptyHero();
  return `<div class="card">
    <div class="card-head"><div><h2 class="card-title">${esc(t('merge.config_title'))}</h2></div></div>
    <div class="form-grid">
      <div class="field"><label>${esc(t('merge.file_a'))}</label><input class="input" value="${esc(S.file)}" disabled></div>
      <div class="field"><label>${esc(t('merge.file_b'))}</label><div class="input-group"><input id="merge-b" class="input" data-bind="mergeB" value="${esc(S.mergeB)}" placeholder="other.passport.json"><button class="btn" type="button" data-action="merge-browse-b">${esc(t('common.browse'))}</button></div></div>
      <div class="field"><label>${esc(t('merge.strategy'))}</label><select class="select" data-bind="mergeStrategy"><option value="first" ${S.mergeStrategy === 'first' ? 'selected' : ''}>${esc(t('merge.keep_a'))}</option><option value="second" ${S.mergeStrategy === 'second' ? 'selected' : ''}>${esc(t('merge.keep_b'))}</option></select></div>
      <div class="field"><label class="field-label">&nbsp;</label><label class="check" style="margin-top:8px"><input type="checkbox" data-bind="mergeAbort" ${S.mergeAbort ? 'checked' : ''}> ${esc(t('merge.abort_on_conflict'))}</label></div>
      <div class="field"><label>${esc(t('merge.output'))}</label><div class="input-group"><input id="merge-output" class="input" data-bind="mergeOutput" value="${esc(S.mergeOutput || defaultMergeOutput())}"><button class="btn" type="button" data-action="merge-browse-output">${esc(t('common.browse'))}</button></div></div>
      <div class="field"><label class="field-label">&nbsp;</label><label class="check" style="margin-top:8px"><input type="checkbox" data-bind="mergeForce" ${S.mergeForce ? 'checked' : ''}> ${esc(t('common.overwrite'))}</label></div>
    </div>
    <div class="row" style="margin-top:16px"><button class="btn" type="button" data-action="merge-compare">${icon('search', 16)} ${esc(t('merge.compare'))}</button><button class="btn primary" type="button" data-action="merge-run">${icon('merge', 16)} ${esc(t('merge.run'))}</button></div>
  </div>${renderMergeResult()}`;
}

/* ----------------------------------------------------------------- history */
async function loadSnapshots() {
  try {
    const res = await api('/api/snapshots', { file: S.file });
    S.snapshots = res.snapshots || [];
    S.snapshotError = '';
  } catch (e) {
    S.snapshots = [];
    S.snapshotError = e.message;
  }
}

function renderHistory() {
  if (!S.exists || !S.data) return emptyHero();
  if (S.snapshots === null) return `<div class="loading-box"><span class="spinner"></span>${esc(t('common.loading'))}</div>`;
  if (S.snapshotError) {
    return `<div class="health-panel bad"><h3>${icon('alert', 16)} ${esc(t('common.error'))}</h3><div class="small">${esc(S.snapshotError)}</div></div><button class="btn" type="button" data-action="history-refresh">${icon('refresh', 15)} ${esc(t('common.retry'))}</button>`;
  }
  const snaps = S.snapshots || [];
  const rows = snaps.map(s => `<div class="history-row">
      <div class="grow"><div class="h-name">${esc(s.name)}</div><div class="h-meta">${esc((s.modified || '').replace('T', ' '))} · ${esc(fmtSize(s.size))}${s.latest ? ' · ' + esc(t('history.latest')) : ''}</div></div>
      <div class="row" style="gap:7px">
        <button class="btn small subtle" type="button" data-action="history-preview" data-name="${esc(s.name)}">${icon('search', 14)} ${esc(t('history.preview'))}</button>
        <button class="btn small" type="button" data-action="history-restore" data-name="${esc(s.name)}">${icon('history', 14)} ${esc(t('history.restore'))}</button>
      </div>
    </div>`).join('');
  return `<div class="card">
    <div class="card-head"><div><h2 class="card-title">${esc(t('history.title'))}</h2></div><button class="btn small" type="button" data-action="history-refresh">${icon('refresh', 15)} ${esc(t('common.refresh'))}</button></div>
    ${rows || `<div class="empty"><div class="empty-ico">${icon('history', 32)}</div><h3>${esc(t('history.empty'))}</h3><p>${esc(t('history.empty_hint'))}</p></div>`}
  </div>`;
}

/* ---------------------------------------------------------------- settings */
function renderSettings() {
  const privacy = S.settings.privacy_rules || '';
  const stale = S.settings.stale_days || 30;
  const theme = S.settings.theme || 'system';
  const langOpts = S.languages.map(l => `<option value="${esc(l.code)}" ${S.lang === l.code ? 'selected' : ''}>${esc(l.name)} (${esc(l.code)})</option>`).join('');
  const profileRows = (S.profiles || []).map(p => `<div class="profile-card ${p.active ? 'active' : ''}">
      <div class="grow"><div style="font-weight:650">${esc(p.name)} ${p.active ? `<span class="pill green">${esc(t('settings.current'))}</span>` : ''}</div><div class="mono muted" style="font-size:11px;overflow-wrap:anywhere;direction:ltr;text-align:start">${esc(p.path)}</div></div>
      <div class="row" style="gap:7px;flex:none">
        <button class="btn small subtle" type="button" data-action="profile-rename" data-name="${esc(p.name)}" title="${esc(t('settings.rename_title'))}">${icon('edit', 13)} ${esc(t('settings.rename_profile'))}</button>
        ${p.active ? '' : `<button class="btn small" type="button" data-action="profile-use" data-name="${esc(p.name)}">${esc(t('settings.use_profile'))}</button>`}
      </div>
    </div>`).join('');
  const profileLangOpts = S.languages.map(l => `<option value="${esc(l.code)}" ${S.lang === l.code ? 'selected' : ''}>${esc(l.name)}</option>`).join('');
  return `<div class="stack" style="max-width:860px">
    <div class="card">
      <div class="card-head"><h2 class="card-title">${esc(t('settings.general_title'))}</h2></div>
      <div class="setting-row">
        <div class="s-text"><h3>${icon('globe', 14)} ${esc(t('settings.language'))}</h3><p>${esc(t('settings.language_hint'))}</p></div>
        <div class="s-control"><select id="settings-language" class="select" data-change="settings-language">${langOpts}</select></div>
      </div>
      <div class="setting-row">
        <div class="s-text"><h3>${icon('sun', 14)} ${esc(t('settings.theme'))}</h3><p>${esc(t('settings.theme_hint'))}</p></div>
        <div class="s-control"><div class="seg">
          <button type="button" class="${theme === 'system' ? 'active' : ''}" data-action="set-theme" data-theme="system">${esc(t('settings.theme_system'))}</button>
          <button type="button" class="${theme === 'light' ? 'active' : ''}" data-action="set-theme" data-theme="light">${esc(t('settings.theme_light'))}</button>
          <button type="button" class="${theme === 'dark' ? 'active' : ''}" data-action="set-theme" data-theme="dark">${esc(t('settings.theme_dark'))}</button>
        </div></div>
      </div>
    </div>

    <div class="card">
      <div class="card-head"><h2 class="card-title">${esc(t('settings.health_title'))}</h2></div>
      <form data-form="settings-save" class="stack">
        <div class="setting-row">
          <div class="s-text"><h3>${esc(t('settings.stale_days'))}</h3><p>${esc(t('settings.stale_hint'))}</p></div>
          <div class="s-control"><input id="settings-stale-days" class="input" type="number" min="1" max="3650" value="${esc(stale)}"></div>
        </div>
        <div class="setting-row">
          <div class="s-text"><h3>${esc(t('settings.privacy_rules'))}</h3><p>${esc(t('settings.privacy_hint'))}</p></div>
          <div class="s-control"><div class="input-group"><input id="settings-privacy-rules" class="input" value="${esc(privacy)}" placeholder="${esc(t('settings.privacy_ph'))}"><button class="btn" type="button" data-action="settings-privacy-browse">${esc(t('common.browse'))}</button></div></div>
        </div>
        <div class="row"><button class="btn primary" type="submit">${icon('save', 15)} ${esc(t('common.save'))}</button></div>
      </form>
    </div>

    <div class="card">
      <div class="card-head"><div><h2 class="card-title">${esc(t('settings.profiles'))}</h2><p class="sub">${esc(t('settings.profile_hint'))}</p></div></div>
      ${profileRows || `<div class="items-empty" style="margin-bottom:12px">${esc(t('settings.no_profiles'))}</div>`}
      <form data-form="profile-create" style="margin-top:12px">
        <div class="form-grid cols-3">
          <div class="field"><label>${esc(t('settings.profile_name'))}</label><input id="profile-name" name="name" class="input" placeholder="work" autocomplete="off"></div>
          <div class="field"><label>${esc(t('settings.language'))}</label><select id="profile-lang" name="language" class="select">${profileLangOpts}</select></div>
          <div class="field"><label>${esc(t('settings.profile_from'))}</label><div class="input-group"><input id="profile-from" name="from_file" class="input" placeholder="${esc(t('settings.profile_from_ph'))}"><button class="btn" type="button" data-action="profile-from-browse">${esc(t('common.browse'))}</button></div></div>
        </div>
        <button class="btn primary" type="submit" style="margin-top:12px">${icon('plus', 15)} ${esc(t('settings.create_profile'))}</button>
      </form>
    </div>

    <div class="card">
      <div class="card-head"><h2 class="card-title">${esc(t('settings.about'))}</h2></div>
      <div class="setting-row">
        <div class="s-text"><h3>${esc(t('app.title'))}</h3><p>${esc(t('app.tagline'))}</p></div>
        <div class="s-control" style="text-align:end"><span class="pill indigo">v${esc((S.bootstrap || {}).version || '')}</span></div>
      </div>
      <div class="setting-row">
        <div class="s-text"><h3>${esc(t('settings.app_folder'))}</h3><p class="mono" style="direction:ltr;text-align:start;overflow-wrap:anywhere">${esc(S.home)}</p></div>
        <div class="s-control"><button class="btn" type="button" data-action="settings-open-folder">${icon('folder', 15)} ${esc(t('settings.open_folder'))}</button></div>
      </div>
      <div class="setting-row">
        <div class="s-text"><h3>${esc(t('settings.reset_language'))}</h3><p>${esc(t('settings.reset_hint'))}</p></div>
        <div class="s-control"><button class="btn" type="button" data-action="reset-onboarding">${icon('globe', 15)} ${esc(t('settings.reset_language'))}</button></div>
      </div>
      <div class="setting-row">
        <div class="s-text"><h3>${esc(t('app.quit'))}</h3><p>${esc(t('settings.quit_hint'))}</p></div>
        <div class="s-control"><button class="btn danger" type="button" data-action="quit-app">${icon('logout', 15)} ${esc(t('app.quit'))}</button></div>
      </div>
    </div>
  </div>`;
}

/* ----------------------------------------------------------------- modals */
function openModal(title, bodyHtml, opts) {
  opts = opts || {};
  $('#modal-root').innerHTML = `<div class="modal-backdrop" data-action="modal-close"></div>
    <div class="modal ${opts.wide ? 'wide' : ''}" role="dialog" aria-modal="true">
      <div class="modal-head"><h2>${esc(title)}</h2><button class="icon-btn small" type="button" data-action="modal-close" aria-label="${esc(t('common.close'))}">${icon('x', 16)}</button></div>
      <div class="modal-body">${bodyHtml}</div>
    </div>`;
  document.body.classList.add('modal-open');
}

function closeModal() {
  $('#modal-root').innerHTML = '';
  document.body.classList.remove('modal-open');
}

function confirmModal(message, onConfirm, danger) {
  openModal(t('common.confirm'), `<p class="confirm-text">${esc(message)}</p>
    <div class="modal-actions"><button class="btn ghost" type="button" data-action="modal-close">${esc(t('common.cancel'))}</button><button class="btn ${danger === false ? 'primary' : 'danger'}" type="button" id="confirm-yes">${esc(t('common.confirm'))}</button></div>`);
  const yes = $('#confirm-yes');
  if (yes) yes.addEventListener('click', async () => {
    closeModal();
    try { await onConfirm(); } catch (e) { handleError(e); }
  });
}

function openNewPassportModal() {
  const defPath = S.defaultFile || joinPath(S.home || '', 'passport.json');
  const langOpts = S.languages.map(l => `<option value="${esc(l.code)}" ${l.code === S.lang ? 'selected' : ''}>${esc(l.name)} (${esc(l.code)})</option>`).join('');
  openModal(t('dash.create'), `<form data-form="new-passport" class="stack">
      <div class="field"><label>${esc(t('field.owner_name'))}</label><input name="owner" class="input" placeholder="${esc(t('field.owner_ph'))}" autocomplete="off"></div>
      <div class="form-grid">
        <div class="field"><label>${esc(t('field.language'))}</label><select name="language" class="select">${langOpts}</select></div>
        <div class="field"><label>${esc(t('field.template'))}</label><select name="template" class="select"><option value="sample">${esc(t('new.sample'))}</option><option value="blank">${esc(t('new.blank'))}</option></select></div>
      </div>
      <div class="field"><label>${esc(t('field.save_path'))}</label><div class="input-group"><input id="np-file" name="file" class="input" value="${esc(defPath)}"><button class="btn" type="button" data-action="np-browse">${esc(t('common.browse'))}</button></div></div>
      <label class="check"><input type="checkbox" name="force"> ${esc(t('common.overwrite'))}</label>
      <div class="modal-actions"><button class="btn ghost" type="button" data-action="modal-close">${esc(t('common.cancel'))}</button><button class="btn primary" type="submit">${icon('plus', 15)} ${esc(t('dash.create'))}</button></div>
    </form>`);
}

function addFieldHtml(name, kind, required, extra) {
  // kind: text | textarea | select | number | date
  extra = extra || {};
  const value = extra.value === undefined || extra.value === null ? '' : String(extra.value);
  const label = esc(t('field.' + name)) + (required ? '<span class="req">*</span>' : '');
  const req = required ? 'required' : '';
  if (kind === 'textarea') {
    return `<div class="field ${extra.span ? 'span-2' : ''}"><label>${label}</label><textarea name="${esc(name)}" class="textarea" ${req}>${esc(value)}</textarea></div>`;
  }
  if (kind === 'select') {
    const opts = extra.options.map(o => `<option value="${esc(o[0])}" ${String(o[0]) === value ? 'selected' : ''}>${esc(o[1])}</option>`).join('');
    return `<div class="field"><label>${label}</label><select name="${esc(name)}" class="select">${opts}</select></div>`;
  }
  if (kind === 'number') {
    return `<div class="field"><label>${label}</label><input name="${esc(name)}" class="input" type="number" min="0" max="100" step="1" ${req} value="${esc(value)}"></div>`;
  }
  if (kind === 'date') {
    return `<div class="field"><label>${label}</label><input name="${esc(name)}" class="input" type="date" value="${esc(value)}"></div>`;
  }
  return `<div class="field ${extra.span ? 'span-2' : ''}"><label>${label}</label><input name="${esc(name)}" class="input" ${req} autocomplete="off" value="${esc(value)}"></div>`;
}

function renderKindFields(kind, values, boxId, opts) {
  const box = document.getElementById(boxId || 'add-fields');
  if (!box) return;
  const v = Object.assign({}, values || {});
  opts = opts || {};
  if (Array.isArray(v.strengths)) v.strengths = v.strengths.join(', ');
  const confOpts = ['unconfirmed', 'verified', 'guess'].map(x => [x, t('conf.' + x)]);
  const sevOpts = ['must', 'should'].map(x => [x, t('severity.' + x)]);
  const tierOpts = ['free', 'cheap', 'paid'].map(x => [x, t('tier.' + x)]);
  let html = '';
  if (kind === 'memory') {
    html = addFieldHtml('fact', 'textarea', true, { span: true, value: v.fact }) +
      addFieldHtml('confidence', 'select', false, { options: confOpts, value: v.confidence || 'unconfirmed' }) +
      addFieldHtml('source', 'text', false, { value: v.source }) +
      addFieldHtml('date', 'date', false, { value: v.date }) +
      addFieldHtml('expires', 'date', false, { value: v.expires });
  } else if (kind === 'rule') {
    html = addFieldHtml('scene', 'text', true, { value: v.scene }) + addFieldHtml('severity', 'select', false, { options: sevOpts, value: v.severity || 'must' }) +
      addFieldHtml('action', 'textarea', true, { span: true, value: v.action }) + addFieldHtml('evidence', 'text', false, { span: true, value: v.evidence });
  } else if (kind === 'task') {
    const taskOpts = (opts.allStatuses ? TASK_STATUSES : ['todo', 'doing']).map(x => [x, t('task.' + x)]);
    html = addFieldHtml('title', 'text', true, { span: true, value: v.title }) +
      addFieldHtml('status', 'select', false, { options: taskOpts, value: v.status || 'todo' }) +
      addFieldHtml('due', 'date', false, { value: v.due }) +
      addFieldHtml('next_step', 'textarea', false, { span: true, value: v.next_step });
  } else if (kind === 'redline' || kind === 'checklist') {
    html = addFieldHtml('text', 'textarea', true, { span: true, value: v.text });
  } else if (kind === 'rejected') {
    html = addFieldHtml('idea', 'text', true, { span: true, value: v.idea }) + addFieldHtml('reason', 'textarea', false, { span: true, value: v.reason });
  } else if (kind === 'skill') {
    html = addFieldHtml('name', 'text', true, { value: v.name }) + addFieldHtml('trigger', 'text', false, { value: v.trigger }) +
      addFieldHtml('purpose', 'textarea', true, { span: true, value: v.purpose }) + addFieldHtml('path', 'text', false, { span: true, value: v.path });
  } else if (kind === 'quota') {
    html = addFieldHtml('agent', 'text', true, { value: v.agent }) + addFieldHtml('percent', 'number', true, { value: v.percent }) +
      addFieldHtml('plan', 'text', false, { value: v.plan }) + addFieldHtml('tier', 'select', false, { options: tierOpts, value: v.tier || v.cost_tier || 'free' }) +
      addFieldHtml('reset_at', 'date', false, { value: v.reset_at }) + addFieldHtml('strengths', 'text', false, { span: true, value: v.strengths });
  }
  box.className = 'form-grid';
  box.innerHTML = html;
}

function renderAddFields(kind) {
  renderKindFields(kind, {}, 'add-fields');
}

function editableItem(section, key) {
  const items = (S.data && Array.isArray(S.data[section])) ? S.data[section] : [];
  for (const it of items) {
    if (it && typeof it === 'object') { if (String(keyForItem(section, it)) === String(key)) return it; }
    else if (String(it) === String(key)) return it;
  }
  return null;
}

function openEditModal(section, key) {
  if (!S.exists || !S.data) { toast(t('dash.no_passport'), 'info'); return; }
  const item = editableItem(section, key);
  if (item === null || item === undefined) { toast(t('err_no_item'), 'error'); return; }
  const kind = SECTION_KIND[section];
  if (!kind) return;
  let values = {};
  if (kind === 'redline' || kind === 'checklist') {
    values = { text: String(item) };
  } else if (item && typeof item === 'object') {
    values = Object.assign({}, item);
    if (kind === 'quota') { values.percent = item.remaining_percent; values.tier = item.cost_tier || 'free'; }
  }
  openModal(t('passport.edit_title'), `<form data-form="edit-item" data-section="${esc(section)}" data-kind="${esc(kind)}" class="stack">
      <input type="hidden" name="_key" value="${esc(key)}">
      <div id="edit-fields" class="form-grid"></div>
      <div class="modal-actions"><button class="btn ghost" type="button" data-action="modal-close">${esc(t('common.cancel'))}</button><button class="btn primary" type="submit">${icon('save', 15)} ${esc(t('common.save'))}</button></div>
    </form>`);
  renderKindFields(kind, values, 'edit-fields', { allStatuses: kind === 'task' });
}

/* -------------------------------------------------------------- palette */
function openPalette() {
  const items = SIDEBAR_PAGES.map(p => {
    const label = t('nav.' + p) + ' ' + t(p + '.subtitle');
    return `<button class="palette-item" type="button" data-action="palette-go" data-page="${p}" data-search="${esc(label.toLowerCase())}">${icon(p, 17)}<span class="grow"><span class="p-title">${esc(t('nav.' + p))}</span><span class="p-sub">${esc(t(p + '.subtitle'))}</span></span></button>`;
  }).join('');
  openModal(t('palette.title'), `<div class="palette">
      <input id="palette-input" class="input" type="search" placeholder="${esc(t('palette.placeholder'))}" autocomplete="off">
      <div class="palette-list" id="palette-list">${items}</div>
      <div class="items-empty" id="palette-empty" hidden>${esc(t('palette.empty'))}</div>
    </div>`);
  const inp = document.getElementById('palette-input');
  if (inp) {
    inp.focus();
    inp.addEventListener('input', () => filterPalette(inp.value));
    inp.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        const first = document.querySelector('#palette-list .palette-item:not([hidden])');
        if (first) first.click();
      }
    });
  }
}

function filterPalette(q) {
  q = (q || '').trim().toLowerCase();
  let n = 0;
  $$('#palette-list .palette-item').forEach(b => {
    const show = !q || (b.dataset.search || '').includes(q);
    b.hidden = !show;
    if (show) n++;
  });
  const empty = document.getElementById('palette-empty');
  if (empty) empty.hidden = n > 0;
}

function openRenameProfileModal(old) {
  openModal(t('settings.rename_title'), `<form data-form="profile-rename" class="stack">
      <input type="hidden" name="_old" value="${esc(old)}">
      <div class="field"><label>${esc(t('settings.new_name'))}</label><input name="new_name" class="input" value="${esc(old)}" autocomplete="off" required></div>
      <p class="small muted">${esc(t('settings.rename_hint'))}</p>
      <div class="modal-actions"><button class="btn ghost" type="button" data-action="modal-close">${esc(t('common.cancel'))}</button><button class="btn primary" type="submit">${icon('save', 15)} ${esc(t('common.save'))}</button></div>
    </form>`);
}

function openAddModal(kind) {
  if (!S.exists || !S.data) { toast(t('dash.no_passport'), 'info'); return; }
  F.addKind = ADD_KINDS.includes(kind) ? kind : 'memory';
  const kindOpts = ADD_KINDS.map(k => `<option value="${k}" ${F.addKind === k ? 'selected' : ''}>${esc(t('kind.' + k))}</option>`).join('');
  openModal(t('passport.add_item'), `<form data-form="add-item" data-kind="${esc(F.addKind)}" class="stack">
      <div class="field"><label>${esc(t('passport.select_kind'))}</label><select id="add-kind" class="select" data-change="add-kind">${kindOpts}</select></div>
      <div id="add-fields" class="form-grid"></div>
      <div class="modal-actions"><button class="btn ghost" type="button" data-action="modal-close">${esc(t('common.cancel'))}</button><button class="btn primary" type="submit">${icon('plus', 15)} ${esc(t('common.add'))}</button></div>
    </form>`);
  renderAddFields(F.addKind);
}

/* ---------------------------------------------------------- file browser */
function closeFileBrowser() {
  const root = $('#fb-root');
  if (root) root.innerHTML = '';
  F.fb = null;
}

async function openFileBrowser(opts) {
  const fbRoot = $('#fb-root');
  F.fb = {
    mode: opts.mode || 'open', exts: (opts.exts || []).map(x => x.toLowerCase()),
    onPick: opts.onPick, dir: '', parent: '', shortcuts: [], dirs: [], files: [],
  };
  const title = opts.title || t(opts.mode === 'dir' ? 'files.dir_title' : 'files.open_title');
  fbRoot.innerHTML = `<div class="modal-backdrop" data-action="fb-close"></div>
    <div class="modal wide" role="dialog" aria-modal="true">
      <div class="modal-head"><h2>${esc(title)}</h2><button class="icon-btn small" type="button" data-action="fb-close" aria-label="${esc(t('common.close'))}">${icon('x', 16)}</button></div>
      <div class="modal-body" id="fb-body"><div class="loading-box"><span class="spinner"></span>${esc(t('files.loading'))}</div></div>
    </div>`;
  await fbLoad(opts.start || S.home || '', true);
}

async function fbLoad(dir, allowFallback) {
  if (!F.fb) return;
  try {
    const res = await api('/api/fs_list', { dir: dir || '' });
    if (!F.fb) return;
    F.fb.dir = res.dir || '';
    F.fb.parent = res.parent || '';
    F.fb.shortcuts = res.shortcuts || [];
    F.fb.dirs = res.dirs || [];
    F.fb.files = res.files || [];
    fbRender();
  } catch (e) {
    if (!F.fb) return;
    if (allowFallback && !F.fb.dir && S.home) { await fbLoad(S.home, false); return; }
    toast(e.message, 'error');
  }
}

function fbRender() {
  const fb = F.fb;
  const body = $('#fb-body');
  if (!fb || !body) return;
  const exts = fb.exts || [];
  const files = fb.mode === 'dir' ? [] : (fb.files || []).filter(f => {
    if (!exts.length) return true;
    const n = (f.name || '').toLowerCase();
    return exts.some(x => n.endsWith(x));
  });
  const shortcuts = (fb.shortcuts || []).map(s => `<button class="btn small subtle" type="button" data-action="fb-shortcut" data-path="${esc(s.path)}">${esc(t('files.' + s.key))}</button>`).join('');
  const dirs = (fb.dirs || []).map(d => `<button class="fb-item" type="button" data-action="fb-dir" data-path="${esc(d.path)}">${icon('folder', 16, 'fb-ico')}<span class="fb-name">${esc(d.name)}</span></button>`).join('');
  const fileItems = files.map(f => `<button class="fb-item" type="button" data-action="fb-file" data-path="${esc(f.path)}">${icon('file', 16, 'fb-ico file')}<span class="fb-name">${esc(f.name)}</span><span class="fb-meta">${esc(fmtSize(f.size))}</span></button>`).join('');
  const up = fb.parent ? `<button class="fb-item" type="button" data-action="fb-dir" data-path="${esc(fb.parent)}">${icon('up', 16, 'fb-ico')}<span class="fb-name">..</span></button>` : '';
  const empty = (!dirs && !fileItems && !fb.parent) ? `<div class="empty" style="border:none;background:transparent">${esc(t('files.empty_dir'))}</div>` : '';
  body.innerHTML = `
    <form class="fb-path" data-form="fb-path">
      <input id="fb-path-input" class="input" value="${esc(fb.dir)}" placeholder="${esc(t('common.path'))}" autocomplete="off">
      <button class="btn small" type="submit">${esc(t('common.open'))}</button>
    </form>
    <div class="fb-shortcuts">${shortcuts}</div>
    <div class="fb-list">${up}${dirs}${fileItems}${empty}</div>
    <div class="fb-foot"><span class="fb-dir">${esc(fb.dir)}</span>${fb.mode === 'dir' ? `<button class="btn primary small" type="button" data-action="fb-pick-dir">${icon('check', 14)} ${esc(t('files.select_dir'))}</button>` : ''}</div>`;
}

function setField(id, value) {
  const el = document.getElementById(id);
  if (el) {
    el.value = value;
    el.dispatchEvent(new Event('input', { bubbles: true }));
  }
}

function pickOutput(inputId, fallbackName) {
  const input = document.getElementById(inputId);
  const cur = input ? input.value : '';
  const start = cur ? dirname(cur) : (S.home || '');
  openFileBrowser({
    mode: 'dir', title: t('files.dir_title'), start,
    onPick: (dir) => {
      const name = basename(cur) || fallbackName || 'output.json';
      setField(inputId, joinPath(dir, name));
    },
  });
}

/* --------------------------------------------------------- state bindings */
function syncBoundInputs() {
  $$('[data-bind]').forEach(el => {
    const key = el.dataset.bind;
    const val = el.type === 'checkbox' ? el.checked : el.value;
    if (key.startsWith('quiz:')) S.quizAnswers[key.slice(5)] = val;
    else if (key in S) S[key] = val;
  });
}

function bindOne(el) {
  const key = el.dataset.bind;
  if (!key) return;
  const val = el.type === 'checkbox' ? el.checked : el.value;
  if (key.startsWith('quiz:')) S.quizAnswers[key.slice(5)] = val;
  else if (key in S) S[key] = val;
  if (el.id === 'json-editor') S.jsonDraft = el.value;
}

async function copyText(text) {
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch (e) { /* fallthrough */ }
  try {
    const ta = document.createElement('textarea');
    ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
    document.body.appendChild(ta); ta.select();
    const ok = document.execCommand('copy');
    ta.remove();
    return ok;
  } catch (e) { return false; }
}

/* ------------------------------------------------------------- actions */
async function handleAction(action, el, ev) {
  if (action === 'modal-close') { closeModal(); return; }
  if (action === 'fb-close') { closeFileBrowser(); return; }
  if (action === 'ob-lang') {
    S.onboardPick = el.dataset.code || 'en';
    renderLangGrid(); updateOnboardLang();
    return;
  }
  if (action === 'ob-continue') {
    await withBusy(el, async () => {
      await finishOnboarding();
      toast(t('toast_lang_saved'), 'success');
    });
    return;
  }
  if (action === 'fb-shortcut' || action === 'fb-dir') { await fbLoad(el.dataset.path || '', false); return; }
  if (action === 'fb-up') { if (F.fb && F.fb.parent) await fbLoad(F.fb.parent, false); return; }
  if (action === 'fb-file') {
    if (!F.fb) return;
    const cb = F.fb.onPick;
    const path = el.dataset.path;
    closeFileBrowser();
    if (cb) await cb(path);
    return;
  }
  if (action === 'fb-pick-dir') {
    if (!F.fb) return;
    const cb = F.fb.onPick; const dir = F.fb.dir;
    closeFileBrowser();
    if (cb) await cb(dir);
    return;
  }

  if (action === 'open-file') {
    openFileBrowser({
      mode: 'open', exts: ['.json'], start: S.file || S.home || '',
      onPick: async (path) => { await openFile(path, { toast: true }); },
    });
    return;
  }
  if (action === 'recent-open') {
    await withBusy(el, async () => { await openFile(el.dataset.path, { toast: true }); });
    return;
  }
  if (action === 'dash-create') { openNewPassportModal(); return; }
  if (action === 'dash-import') { await navigate('import'); return; }
  if (action === 'dash-export') { await navigate('export'); return; }
  if (action === 'dash-quiz') { await navigate('quiz'); return; }
  if (action === 'dash-add') { await navigate('passport'); openAddModal('memory'); return; }
  if (action === 'quota-add') { await navigate('passport'); openAddModal('quota'); return; }
  if (action === 'theme-toggle') {
    const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    await withBusy(el, async () => {
      await saveSettings({ theme: next });
      applyTheme(); renderTopbar();
      if (S.page === 'settings') renderPage();
    });
    return;
  }
  if (action === 'validate-current') {
    if (!S.exists) return;
    await withBusy(el, async () => { await runDoctorAction(); });
    return;
  }
  if (action === 'toggle-json') {
    if (!S.data) return;
    if (S.jsonMode) { S.jsonMode = false; }
    else { S.jsonDraft = JSON.stringify(S.data, null, 2); S.jsonMode = true; }
    renderPage();
    return;
  }
  if (action === 'format-json') {
    const ta = $('#json-editor');
    const raw = ta ? ta.value : S.jsonDraft;
    try {
      S.jsonDraft = JSON.stringify(JSON.parse(raw), null, 2);
      if (ta) ta.value = S.jsonDraft;
      toast(t('passport.formatted'), 'info');
    } catch (e) { toast(t('passport.bad_json_js', { msg: e.message }), 'error'); }
    return;
  }
  if (action === 'json-save') {
    const ta = $('#json-editor');
    const text = ta ? ta.value : S.jsonDraft;
    await withBusy(el, async () => {
      const res = await api('/api/save_raw', { file: S.file, text });
      applyOpen(res);
      renderAll();
      toast(t('passport.saved_ok'));
    });
    return;
  }
  if (action === 'add-item') {
    syncBoundInputs();
    openAddModal(el.dataset.kind || 'memory');
    return;
  }
  if (action === 'delete-item') {
    const section = el.dataset.section; const key = el.dataset.key;
    const keepQuery = S.searchQuery;
    confirmModal(t('passport.delete_confirm'), async () => {
      const res = await api('/api/delete', { file: S.file, section, key });
      applyOpen(res); S.searchQuery = keepQuery; renderAll(); toast(t('passport.deleted'));
    });
    return;
  }
  if (action === 'edit-item') {
    openEditModal(el.dataset.section, el.dataset.key);
    return;
  }
  if (action === 'goto-section') {
    const sec = el.dataset.section;
    await navigate('passport');
    const target = document.getElementById('sec-' + sec);
    if (target) {
      if (target.scrollIntoView) target.scrollIntoView({ block: 'start', behavior: 'smooth' });
      target.classList.add('flash');
      setTimeout(() => { if (target.isConnected) target.classList.remove('flash'); }, 1500);
    }
    return;
  }
  if (action === 'open-palette') { openPalette(); return; }
  if (action === 'palette-go') {
    const page = el.dataset.page;
    closeModal();
    await navigate(page);
    return;
  }
  if (action === 'export-generate') {
    syncBoundInputs();
    await withBusy(el, async () => { await generateExport(); renderPage(); });
    return;
  }
  if (action === 'export-save') {
    syncBoundInputs();
    await withBusy(el, async () => {
      if (!S.exportText) await generateExport();
      const res = await api('/api/export', {
        file: S.file, target: S.exportTarget || 'claude', language: S.exportLanguage || '',
        redact: !!S.exportRedact, exclude: S.exportExclude || [],
        max_chars: S.exportMaxChars ? Number(S.exportMaxChars) : 0,
        save: true, output: S.exportPath || S.exportSuggested || '', force: !!S.exportForce,
      });
      S.exportText = res.text; S.exportSuggested = res.suggested_path || S.exportSuggested;
      S.exportSaved = res.saved || ''; S.exportPath = res.saved || S.exportPath;
      renderPage();
      toast(t('export.saved_to', { path: res.saved }));
    });
    return;
  }
  if (action === 'export-copy') {
    if (!S.exportText) { toast(t('export.preview_empty'), 'info'); return; }
    const ok = await copyText(S.exportText);
    toast(ok ? t('common.copied') : t('export.copy_failed'), ok ? 'success' : 'error');
    return;
  }
  if (action === 'export-browse') {
    pickOutput('export-path', S.exportSuggested ? basename(S.exportSuggested) : (S.exportTarget === 'claude' ? 'CLAUDE.md' : 'export.md'));
    return;
  }
  if (action === 'import-browse-file') {
    syncBoundInputs();
    openFileBrowser({
      mode: 'open', exts: ['.md', '.markdown', '.txt'], start: S.importLoadedPath || dirname(S.importPath) || S.home || '',
      onPick: async (path) => {
        try {
          const res = await api('/api/fs_read', { path });
          S.importText = res.text || ''; S.importLoadedPath = path; S.importPreview = null;
          renderPage(); toast(t('import.loaded', { name: res.name || basename(path) }));
        } catch (e) { toast(e.message, 'error'); }
      },
    });
    return;
  }
  if (action === 'import-browse-output') {
    syncBoundInputs();
    pickOutput('import-path', 'imported.passport.json');
    return;
  }
  if (action === 'import-preview') {
    syncBoundInputs();
    await withBusy(el, async () => {
      const res = await api('/api/import_preview', { text: S.importText || '', source: S.importSource || 'generic-md' });
      S.importPreview = res; S.validation = null;
      renderPage();
      toast(t('import.preview_ready'), 'info');
    });
    return;
  }
  if (action === 'import-save') {
    syncBoundInputs();
    await withBusy(el, async () => {
      const res = await api('/api/import_save', {
        text: S.importText || '', source: S.importSource || 'generic-md',
        owner: S.importOwner || '', file: S.importPath || defaultImportPath(), force: !!S.importForce,
      });
      applyOpen(res);
      S.importPreview = null; S.importText = ''; S.importLoadedPath = ''; S.importOwner = ''; S.importForce = false; S.importPath = '';
      await refreshProfiles();
      renderAll();
      toast(t('import.saved'));
      await navigate('dashboard');
    });
    return;
  }
  if (action === 'quiz-generate') {
    syncBoundInputs();
    await withBusy(el, async () => {
      const res = await api('/api/quiz_create', { file: S.file, language: S.quizLanguage || '' });
      S.quiz = res.quiz; S.quizReport = null; S.quizAnswers = {}; S.quizError = '';
      renderPage();
      if (!res.count) toast(t('quiz.no_questions'), 'info');
    });
    return;
  }
  if (action === 'quiz-grade') {
    syncBoundInputs();
    if (!S.quiz) return;
    const answers = {};
    (S.quiz.questions || []).forEach(q => {
      const ta = document.querySelector(`[data-bind="quiz:${q.id}"]`);
      answers[q.id] = ta ? ta.value : (S.quizAnswers[q.id] || '');
    });
    await withBusy(el, async () => {
      try {
        const res = await api('/api/quiz_grade', { file: S.file, language: S.quiz.language || S.quizLanguage || '', quiz_id: S.quiz.quiz_id, answers, strict: !!S.quizStrict });
        S.quizReport = res.report; S.quizError = '';
        renderPage();
        toast(res.report.handoff_accepted ? t('quiz.accepted') : t('quiz.rejected'), res.report.handoff_accepted ? 'success' : 'info');
      } catch (e) {
        if (e.code === 'quiz_mismatch') { S.quizError = e.message; renderPage(); return; }
        throw e;
      }
    });
    return;
  }
  if (action === 'quiz-retry') {
    S.quiz = null; S.quizReport = null; S.quizAnswers = {}; S.quizError = '';
    renderPage();
    return;
  }
  if (action === 'merge-browse-b') {
    syncBoundInputs();
    openFileBrowser({
      mode: 'open', exts: ['.json'], start: S.mergeB || dirname(S.file) || S.home || '',
      onPick: async (path) => {
        S.mergeB = path; S.mergeResult = null;
        if (S.page === 'merge') renderPage();
      },
    });
    return;
  }
  if (action === 'merge-browse-output') {
    syncBoundInputs();
    pickOutput('merge-output', 'merged.passport.json');
    return;
  }
  if (action === 'merge-compare') {
    syncBoundInputs();
    if (!S.mergeB) { toast(t('merge.need_b'), 'error'); return; }
    await withBusy(el, async () => {
      const res = await api('/api/merge', { a: S.file, b: S.mergeB, on_conflict: S.mergeStrategy === 'second' ? 'second' : 'first', preview: true });
      S.mergeResult = res;
      renderPage();
      toast(t('merge.compared'), 'info');
    });
    return;
  }
  if (action === 'merge-run') {
    syncBoundInputs();
    if (!S.mergeB) { toast(t('merge.need_b'), 'error'); return; }
    await withBusy(el, async () => {
      try {
        const res = await api('/api/merge', {
          a: S.file, b: S.mergeB, on_conflict: S.mergeAbort ? 'abort' : (S.mergeStrategy === 'second' ? 'second' : 'first'),
          output: S.mergeOutput || '', force: !!S.mergeForce,
        });
        if (res.saved) {
          const saved = res.saved;
          applyOpen(res.passport);
          S.mergeResult = res; S.mergeOutput = saved; S.mergeB = res.b_file || S.mergeB;
          await refreshProfiles();
          renderAll();
          toast(t('merge.merged'));
        } else {
          S.mergeResult = res;
          renderPage();
          toast(res.aborted ? t('merge.aborted') : t('merge.compared'), 'info');
        }
      } catch (e) {
        if (e.payload && (e.payload.conflicts || e.payload.changes)) {
          S.mergeResult = { conflicts: e.payload.conflicts || [], changes: e.payload.changes || [], saved: '', aborted: false };
          renderPage();
        }
        throw e;
      }
    });
    return;
  }
  if (action === 'history-refresh') {
    await withBusy(el, async () => { await loadSnapshots(); renderPage(); });
    return;
  }
  if (action === 'history-restore') {
    const name = el.dataset.name;
    confirmModal(t('history.restore_confirm', { name }), async () => {
      const res = await api('/api/restore', { file: S.file, which: name });
      applyOpen(res);
      await loadSnapshots();
      renderAll();
      toast(t('history.restored'));
    }, false);
    return;
  }
  if (action === 'history-preview') {
    const name = el.dataset.name;
    await withBusy(el, async () => {
      const res = await api('/api/snapshot_preview', { file: S.file, which: name });
      const c = res.counts || {};
      const chips = ['memory', 'rules', 'red_lines', 'tasks', 'quota', 'skills', 'rejected'].map(k => `<span class="pill indigo">${esc(t('section.' + k))} ${c[k] || 0}</span>`).join('');
      openModal(t('history.preview_title'), `<div class="stack">
          <div class="small muted mono" style="overflow-wrap:anywhere">${esc(res.name)}</div>
          <div class="small muted">${esc(t('history.taken_at'))}: ${esc(res.taken_at || '')} · ${esc(fmtSize(res.size))}</div>
          <div class="chips">${chips}</div>
          <p class="small muted" style="margin:0">${esc(t('history.preview_hint'))}</p>
          <pre class="preview" style="max-height:42vh;overflow:auto">${esc(JSON.stringify(res.data, null, 2))}</pre>
          <div class="modal-actions">
            <button class="btn ghost" type="button" data-action="modal-close">${esc(t('common.close'))}</button>
            <button class="btn primary" type="button" data-action="history-restore" data-name="${esc(res.name)}">${icon('history', 15)} ${esc(t('history.restore_this'))}</button>
          </div>
        </div>`, { wide: true });
    });
    return;
  }
  if (action === 'profile-rename') {
    openRenameProfileModal(el.dataset.name || '');
    return;
  }
  if (action === 'set-theme') {
    const theme = el.dataset.theme;
    await withBusy(el, async () => {
      await saveSettings({ theme });
      applyTheme(); renderTopbar(); renderPage();
    });
    return;
  }
  if (action === 'settings-privacy-browse') {
    openFileBrowser({
      mode: 'open', exts: ['.json', '.txt'], start: S.settings.privacy_rules ? dirname(S.settings.privacy_rules) : S.home || '',
      onPick: async (path) => {
        const inp = $('#settings-privacy-rules');
        if (inp) inp.value = path;
      },
    });
    return;
  }
  if (action === 'settings-open-folder') {
    await withBusy(el, async () => { await api('/api/reveal', { path: S.home || '' }); });
    return;
  }
  if (action === 'reset-onboarding') {
    confirmModal(t('settings.reset_hint'), async () => {
      await saveSettings({ onboarded: false });
      showOnboarding();
    }, false);
    return;
  }
  if (action === 'quit-app') {
    confirmModal(t('settings.quit_hint'), async () => {
      try { await fetch('/api/quit', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }); } catch (e) { /* window closes */ }
    });
    return;
  }
  if (action === 'profile-use') {
    const name = el.dataset.name;
    await withBusy(el, async () => {
      const res = await api('/api/profile_use', { name });
      applyOpen(res);
      S.profiles = res.profiles || S.profiles; S.currentProfile = res.current || name;
      await refreshProfiles();
      renderAll();
      toast(t('toast_profile_used', { name }));
    });
    return;
  }
  if (action === 'profile-from-browse') {
    openFileBrowser({
      mode: 'open', exts: ['.json'], start: S.home || '',
      onPick: async (path) => { setField('profile-from', path); },
    });
    return;
  }
  if (action === 'np-browse') {
    openFileBrowser({
      mode: 'dir', start: dirname($('#np-file') ? $('#np-file').value : '') || S.home || '',
      onPick: async (dir) => {
        const cur = $('#np-file') ? $('#np-file').value : '';
        setField('np-file', joinPath(dir, basename(cur) || 'passport.json'));
      },
    });
    return;
  }
}

/* --------------------------------------------------------------- forms */
async function handleForm(formName, form) {
  syncBoundInputs();
  if (formName === 'fb-path') {
    const v = $('#fb-path-input') ? $('#fb-path-input').value.trim() : '';
    if (v) await fbLoad(v, false);
    return;
  }
  if (formName === 'new-passport') {
    const fd = new FormData(form);
    await withBusy(form.querySelector('button[type="submit"]'), async () => {
      const res = await api('/api/init', {
        file: fd.get('file') || '', owner: fd.get('owner') || '', language: fd.get('language') || S.lang,
        template: fd.get('template') || 'sample', force: !!fd.get('force'),
      });
      applyOpen(res);
      if (res.file) S.defaultFile = res.file;
      closeModal();
      await refreshProfiles();
      renderAll();
      toast(t('toast_created'));
    });
    return;
  }
  if (formName === 'add-item') {
    const kind = form.dataset.kind || F.addKind || 'memory';
    const fd = new FormData(form);
    const data = {};
    for (const [k, v] of fd.entries()) { if (v !== '' && v !== null) data[k] = v; }
    if (kind === 'quota' && data.percent !== undefined) data.percent = Number(data.percent);
    await withBusy(form.querySelector('button[type="submit"]'), async () => {
      const res = await api('/api/add', { file: S.file, kind, data });
      applyOpen(res);
      closeModal();
      await refreshProfiles();
      renderAll();
      toast(t('passport.item_added'));
    });
    return;
  }
  if (formName === 'edit-item') {
    const section = form.dataset.section;
    const kind = form.dataset.kind || 'memory';
    const fd = new FormData(form);
    const key = String(fd.get('_key') || '');
    const data = {};
    if (kind === 'redline' || kind === 'checklist') {
      const ta = form.querySelector('textarea[name="text"]');
      data.text = ta ? ta.value : '';
    } else {
      for (const [k, v] of fd.entries()) {
        if (k === '_key') continue;
        if (v !== '' && v !== null) data[k] = v;
      }
    }
    if (kind === 'quota' && data.percent !== undefined) data.percent = Number(data.percent);
    const keepQuery = S.searchQuery;
    await withBusy(form.querySelector('button[type="submit"]'), async () => {
      const res = await api('/api/edit', { file: S.file, section, key, data });
      applyOpen(res);
      S.searchQuery = keepQuery;
      closeModal();
      await refreshProfiles();
      renderAll();
      toast(t('passport.item_updated'));
    });
    return;
  }
  if (formName === 'profile-rename') {
    const fd = new FormData(form);
    const old = String(fd.get('_old') || '');
    const newName = String(fd.get('new_name') || '').trim();
    if (!newName) { toast(t('settings.new_name'), 'error'); return; }
    await withBusy(form.querySelector('button[type="submit"]'), async () => {
      const res = await api('/api/profile_rename', { name: old, new_name: newName });
      closeModal();
      if (res.was_current) {
        if (res.path) await openFile(res.path, { noRender: true });
      }
      if (res.settings) { S.settings = res.settings; if (S.bootstrap) S.bootstrap.settings = res.settings; }
      await refreshProfiles();
      S.profiles = res.profiles || S.profiles;
      S.currentProfile = res.current || S.currentProfile;
      renderAll();
      toast(t('toast_profile_renamed', { name: newName }));
    });
    return;
  }
  if (formName === 'settings-save') {
    const stale = $('#settings-stale-days') ? $('#settings-stale-days').value : '30';
    const privacy = $('#settings-privacy-rules') ? $('#settings-privacy-rules').value.trim() : '';
    await withBusy(form.querySelector('button[type="submit"]'), async () => {
      const res = await api('/api/settings', { stale_days: stale, privacy_rules: privacy });
      S.settings = res.settings;
      renderPage();
      toast(t('common.saved'));
    });
    return;
  }
  if (formName === 'profile-create') {
    const fd = new FormData(form);
    const name = (fd.get('name') || '').trim();
    if (!name) { toast(t('settings.profile_name'), 'error'); return; }
    await withBusy(form.querySelector('button[type="submit"]'), async () => {
      const res = await api('/api/profile_create', {
        name, language: fd.get('language') || S.lang, from_file: (fd.get('from_file') || '').trim(), use: true,
      });
      S.profiles = res.profiles || S.profiles; S.currentProfile = res.current || name;
      await openFile(res.path, { noRender: true });
      renderAll();
      toast(t('toast_profile_created', { name }));
    });
    return;
  }
  if (formName === 'quota-run') {
    const btn = form.querySelector('button[type="submit"]');
    await withBusy(btn, async () => {
      const res = await api('/api/quota', { file: S.file, task: S.quotaTask || '' });
      S.quotaRanked = res.ranked || []; S.quotaHas = !!res.has_quota; S.quotaLoaded = true;
      renderPage();
    });
    return;
  }
}

/* ------------------------------------------------------------ change/input */
async function handleChange(el) {
  if (el.dataset.bind) bindOne(el);
  const ch = el.dataset.change;
  if (ch === 'export-exclude') {
    const sec = el.value;
    if (el.checked) { if (!S.exportExclude.includes(sec)) S.exportExclude.push(sec); }
    else { S.exportExclude = S.exportExclude.filter(x => x !== sec); }
    return;
  }
  if (ch === 'add-kind') {
    F.addKind = el.value;
    const form = el.closest('form');
    if (form) form.dataset.kind = F.addKind;
    renderAddFields(F.addKind);
    return;
  }
  if (ch === 'task-status') {
    const taskId = el.dataset.id;
    const status = el.value;
    await withBusy(el, async () => {
      const res = await api('/api/done', { file: S.file, task_id: taskId, status });
      applyOpen(res); renderAll();
      toast(t('passport.task_updated'));
    });
    return;
  }
  if (ch === 'settings-language') {
    const lang = el.value;
    await withBusy(el, async () => {
      await saveSettings({ language: lang });
      S.lang = lang;
      syncLangDocument();
      renderAll();
      toast(t('toast_lang_saved'));
    });
    return;
  }
}

function handleInput(el) {
  if (el.dataset.bind) bindOne(el);
  if (el.id === 'json-editor') S.jsonDraft = el.value;
  if (el.dataset.filter === 'items') {
    S.searchQuery = el.value;
    filterCards(el.value);
  }
}

/* ------------------------------------------------------------- global boot */
function bindGlobalEvents() {
  document.addEventListener('click', async (ev) => {
    const nav = ev.target.closest('[data-nav]');
    if (nav) { ev.preventDefault(); await navigate(nav.dataset.nav); return; }
    const btn = ev.target.closest('[data-action]');
    if (!btn || btn.disabled) return;
    ev.preventDefault();
    await handleAction(btn.dataset.action, btn, ev);
  });
  document.addEventListener('submit', async (ev) => {
    const form = ev.target.closest('form[data-form]');
    if (!form) return;
    ev.preventDefault();
    try { await handleForm(form.dataset.form, form); } catch (e) { handleError(e); }
  });
  document.addEventListener('input', (ev) => {
    const el = ev.target;
    if (el && (el.dataset && (el.dataset.bind || el.dataset.filter))) handleInput(el);
    else if (el && el.id === 'json-editor') S.jsonDraft = el.value;
  });
  document.addEventListener('change', async (ev) => {
    const el = ev.target;
    if (!el || !el.dataset) return;
    if (el.dataset.bind || el.dataset.change) {
      try { await handleChange(el); } catch (e) { handleError(e); }
    }
  });
  document.addEventListener('keydown', (ev) => {
    if ((ev.ctrlKey || ev.metaKey) && !ev.altKey && (ev.key === 'k' || ev.key === 'K')) {
      const appEl = $('#app');
      if (appEl && !appEl.classList.contains('hidden')) { ev.preventDefault(); openPalette(); }
      return;
    }
    if (ev.key === 'Escape') {
      if (F.fb) { closeFileBrowser(); return; }
      if ($('#modal-root') && $('#modal-root').innerHTML.trim()) closeModal();
    }
  });
  if (window.matchMedia) {
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    const onChange = () => {
      if ((S.settings.theme || 'system') === 'system') { applyTheme(); renderTopbar(); }
    };
    if (mq.addEventListener) mq.addEventListener('change', onChange);
  }
}

function showFatal(err) {
  document.body.innerHTML = `<div style="padding:40px;font-family:Segoe UI,sans-serif"><h1>Agent Passport</h1><p>Could not start the interface: ${esc(err && err.message ? err.message : String(err))}</p><p>Please restart the app.</p></div>`;
}

async function boot() {
  bindGlobalEvents();
  try {
    const [bs, i18nRes] = await Promise.all([api('/api/bootstrap'), api('/api/i18n')]);
    S.bootstrap = bs;
    S.languages = i18nRes.languages || bs.languages || [];
    S.i18n = i18nRes.strings || {};
    S.settings = bs.settings || {};
    S.profiles = bs.profiles || [];
    S.currentProfile = bs.current_profile || '';
    S.home = bs.home || '';
    S.defaultFile = bs.default_file || '';
    S.file = bs.file || '';
    S.lang = bs.settings.language || bs.language || 'en';
    S.onboardPick = bs.language || guessClientLang();
    if (bs.needs_language) {
      showOnboarding();
    } else {
      await enterApp();
    }
    document.body.dataset.ready = '1';
  } catch (e) {
    showFatal(e);
  }
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
else boot();
