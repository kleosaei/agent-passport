# Changelog

## 3.0.0 - 2026-12-31

**Desktop release**: a full local GUI for people who would rather click than
type commands. 132 unit tests and 78 real-browser checks pass. CLI and
passport format 1.0 stay backward compatible; every existing command works as
before and `--version` now reports 3.0.0.

### Added — desktop app (`passport gui` / `Start Agent Passport.bat`)

- **No-install window**: a Python stdlib-only local server on `127.0.0.1`
  plus an Edge/Chrome `--app=` borderless window (falls back to the default
  browser). Window state lives in `<passport home>/gui-window-profile`, so the
  user's normal browser profile is never touched.
- **First launch asks for language first**: 15 languages (including RTL
  Arabic/Hebrew) on a dedicated onboarding screen before any passport is
  created; the choice is stored in settings and can be changed later.
- **9 pages, all features findable at a glance** — Dashboard, Passport,
  Import, Export, Handoff quiz, Quota router, Compare & merge, History,
  Settings:
  - **Dashboard**: health status, counts for every section, six clickable stat
    cards that jump to the matching section, doctor findings, quick actions.
  - **Passport**: sectioned cards for memory, rules, red lines, tasks, quota,
    skills, rejected ideas and handoff checklist; add, **edit in place**
    (per-kind forms prefilled with current values), inline task status,
    delete with confirmation, live search with a "no match" hint, raw JSON
    editor, validation + privacy scan results.
  - **Import**: paste text, drag a file onto the box, or pick one with the
    built-in file browser; source/owner/language options, preview of what
    would be imported, save (or force-overwrite).
  - **Export**: target (Claude/Codex/DeepSeek/Doubao/Generic/Cursor/Windsurf/
    Gemini), language override, redact secrets, section toggles, max chars,
    live preview, save to file.
  - **Handoff quiz**: create a quiz for the chosen language, answer it inline,
    grade it (normal/strict) and see per-question results.
  - **Quota router**: enter a task, rank agents by remaining quota, plan/cost
    and matched strengths.
  - **Compare & merge**: diff two passports, merge into a third file with
    first/second/abort conflict strategies and preview.
  - **History**: every snapshot with time and size, **read-only preview** of
    the full snapshot JSON (taken-at, counts, contents) and restore from the
    preview or the list.
  - **Settings**: language, theme (system/light/dark), active passport,
    profiles (create, switch, **rename**), doctor report, open data folder,
    quit app.
- **Keyboard & navigation**: `Ctrl/Cmd+K` quick-jump palette to any page,
  `Esc` closes dialogs, focus-visible rings, reduced-motion support, toasts
  capped at four, document title shows the active passport owner.
- **Interactive polish**: sidebar `aria-current`, search terms survive edits
  and deletes, stat cards flash their target section, friendly empty states.
- **Windows launcher**: `Start Agent Passport.bat` finds Python (PATH, `py`
  launcher, common install folders, or the bundled Doubao runtime), prefers
  the windowless `pythonw.exe` interpreter, and opens the app window without
  leaving a console window behind.

### Added — server-side GUI actions

- `edit` (`GuiService.edit_item`): in-place editing for memory, rules, tasks
  (any status, due/next_step), red lines, rejected ideas, skills, quota
  (percent validation, duplicate rename rejected with 409) and handoff
  checklist items; every save takes a snapshot first and re-runs validation +
  privacy scanning.
- `snapshot_preview`: read-only inspection of any snapshot (parsed timestamp,
  size, counts, owner/language, full data).
- `profile_rename`: rename a profile file, keep "current" pointing at the new
  name, update settings/recent files, reject duplicates and invalid names.

### Added — tests & tooling

- `tests/test_gui_service.py` and `tests/test_gui_server.py` (38 new tests,
  132 total): 15-language key/placeholder parity between GUI and CLI catalogs,
  settings validation, add/edit/delete for every section kind, quota and
  privacy errors, snapshot preview + restore round-trip, profile
  create/use/rename, file-listing filters, HTTP API envelope and status codes,
  malformed request handling.
- `tools/e2e/`: dependency-free real-browser end-to-end suite (42 + 36
  checks) driven over the Chrome DevTools Protocol against headless Edge or
  Chrome; `node tools/e2e/run.mjs` runs both suites on fresh homes.

### Fixed

- GUI catalog gaps: 61 leftover untranslated keys in 10 languages, missing
  Japanese/Korean error and stale-day strings, missing `gui` entry in CLI
  help catalogs.
- GUI blockers found while building the E2E suite: server action map missed
  `passport`/`profiles`/`snapshots`, three service handlers rejected the
  `payload` argument, the onboarding continue button lacked its action hook,
  and non-English initial locales were incomplete.
- `_profile_list()` now defaults to the *current* profile when no active name
  is passed, so create/rename responses report the `active` flag correctly.
- The import file picker now really lists `.cursorrules` / `.windsurfrules`
  (dotfiles have no suffix, so the extension whitelist had been hiding them).
- File picker hides `*.snapshots` directories; `.bat` launcher suppresses
  `chcp` noise on systems without it and pauses on errors.
- The `--version` test no longer hard-codes `2.0.0` (it reads
  `agent_passport.__version__`), caught by the clean-directory package check.

### Changed

- `pyproject.toml`: version 3.0.0; package data now ships the GUI HTML/CSS/JS,
  favicon and `gui/locales/*.json` so `pip install .` produces a working
  desktop app.
- CLI/UI locale files and help text updated; README (EN + zh-CN), `docs/SPEC.md`
  and new `docs/GUI_ITERATIONS.md` (full 50-round improvement log).

## 2.0.0 - 2026-12-31

Hardening + workflow release: stricter grading, safer merge/export, write
commands, snapshots, profiles, MCP server, 15 languages and a modular core.
All 94 tests pass. Backward compatible with passport format 1.0.

### Fixed / hardened

- **Grading cannot be trivially bypassed**: pass threshold raised from
  `keywords // 3` to 50% of expected keywords (at least 2 when there are 2+),
  `--strict` raises it to 75%; keyword cap raised from 8 to 16 and candidates
  are sampled evenly across the whole sentence (tail words now count).
- **Quiz/answer binding**: every quiz carries a `quiz_id`; answers with a
  mismatched `quiz_id` are rejected unless `--ignore-quiz-id`. Quiz
  instructions now recommend the `{"quiz_id", "answers": {id: answer}}` object
  and answers are aligned by question id (order-independent).
- `merge` and `diff` now run full `validate_passport` (structure + schema +
  privacy) on inputs; `merge` also validates the merged result.
- `merge` conflict reports include kept/dropped values; `--on-conflict
  first|second|abort` selects the winner or aborts without writing; differing
  `owner`/`preferences`/`red_lines`/`handoff_checklist` are reported too.
- Output overwrite protection (`--force`) is now consistent across `init`,
  `import`, `merge` and `export`.
- **Privacy scanner**: Chinese `密码：…`/`密码是…` and `密钥：…` assignments,
  PGP private key blocks, AWS secret access keys, e-mail addresses,
  international phone numbers, credit-card Luhn validation (kills order-number
  false positives), dedupe; custom rules via `--privacy-rules FILE` or
  `AGENT_PASSPORT_PRIVACY_RULES`.
- **Schema ↔ validate alignment**: `validate_passport` runs the bundled JSON
  schema validator as a final pass; schema adds `minLength`, `expires` and
  `due`; conformance tests keep both sides in sync; the schema is shipped
  inside the package too.
- **Language edge cases**: Traditional↔Simplified Chinese folding, Latin
  diacritic folding (`música` ≈ `musica`), Korean particle stripping
  (`코딩을` ≈ `코딩`), Japanese hiragana stop-bigrams.
- `import` handles YAML front matter (`name`, `language`, `tone`, …), fenced
  code blocks, ordered/Chinese-numbered lists, nested sub-bullets, multi-line
  continuations, localized default evidence and wider language hints.
- `quota` detects expired `reset_at` dates (treated as 0% remaining, marked
  `expired`, shown in CLI) and carries the new `plan` field.
- Default export filenames: `claude`→`CLAUDE.md`, `codex`→`AGENTS.md`,
  `gemini`→`GEMINI.md`, `cursor`→`.cursorrules`, `windsurf`→`.windsurfrules`.

### Added

- **Write commands**: `passport add memory|rule|task|redline|rejected|skill|quota`,
  `passport done <task_id> [--status] [--next]` (atomic writes with snapshots).
- **Export controls**: `--redact`, `--exclude sections`, `--max-chars N`;
  new targets `cursor`, `windsurf`, `gemini`.
- **Snapshots**: every mutating command snapshots to `<passport>.snapshots/`;
  `passport log [file]`, `passport restore <snapshot|latest> [file]`.
- **`passport doctor [file] [--stale-days N]`**: CI/pre-commit health check
  (validation, privacy, stale unconfirmed memory, expired quota/memory,
  overdue tasks); exit 1 on errors or privacy findings.
- **Profiles**: `passport profile list|create <name> [--lang] [--from FILE]|use <name>|current`;
  single-file commands accept no path and use the active profile
  (`AGENT_PASSPORT_HOME` overrides `~/.agent-passport`).
- **MCP server**: `passport mcp [file]` — stdio JSON-RPC server with
  `passport_get`, `passport_validate`, `passport_export`, `passport_quiz`,
  `passport_grade`, `passport_quota`.
- **External judge hook**: `verify --judge-cmd "…"` (or
  `AGENT_PASSPORT_JUDGE_CMD`) sends passport+quiz+answers JSON on stdin to any
  command that prints JSON `{"accepted", "passed", "total"}`.
- Time dimension: memory `expires` and task `due` produce localized warnings.
- CLI: `--version`, global `--json` machine-readable output, `--privacy-rules`.
- **6 new languages** (pt, it, vi, th, ar, he) → 15 total; Arabic/Hebrew RTL
  metadata (`is_rtl`); translator-friendly catalogs split into
  `agent_passport/locales/*.json`; localized plurals (`unit.*`, Russian
  1/2/5 forms); privacy labels for every scanner kind.
- Code split into `text`, `schema`, `template`, `validate`, `exporter`,
  `importer`, `quiz`, `quota`, `diffmerge`, `store`, `doctor`, `mcp` modules
  (all old `agent_passport.cli` names still importable).
- CI workflow (`.github/workflows/ci.yml`) with Python 3.9–3.13 matrix and
  coverage run; `.gitignore` now excludes `*.snapshots/`.

## 1.1.0 - 2026-12-31

Multilingual release: 9 languages, real CJK support, import/validation
upgrades and a bigger privacy scanner.

### Added

- **9-language support** (`en`, `zh-CN`, `zh-TW`, `ja`, `ko`, `es`, `fr`,
  `de`, `ru`) for the CLI, validation errors, privacy report, `init`
  template, exported prompt packs and acceptance quizzes
  (`agent_passport/i18n.py`).
- `--lang` flag (before or after the subcommand) and `AGENT_PASSPORT_LANG`
  environment variable; without them the UI follows the OS locale and
  export/quiz content follows the passport's `owner.language`.
- Chinese example passport: `examples/example.passport.zh-CN.json`.
- Privacy patterns for Google API keys, Slack tokens, JWT tokens and
  GitHub fine-grained PATs.
- `verify --answers` also accepts a JSON object mapping question id to
  answer, or a list of `{"answer": ...}` objects.

### Fixed

- **Chinese/Japanese passports could never pass `verify`**: keyword
  extraction only matched `[a-z0-9]`, so pure-CJK items produced zero
  keywords and were always graded as failed. CJK text now uses character
  bigrams (plus normalized substring matching), and ungradable items are
  skipped instead of making the handoff impossible.
- `quota --task` now matches Chinese strengths/tasks (e.g. `视频`, `写代码`)
  instead of tokenizing with `[a-z]+` only.
- `import` recognizes headings and inline prefixes (`任务：`, `红线：`,
  `记忆：`, `否决：`) in all supported languages, accepts checkbox tasks,
  splits `title, next: step` / `任务，下一步是…`, parses simple quota lines
  and ignores handoff checklists. It no longer injects the English template
  red line when a document has none, and detects the document language.
- Reading files tries UTF-8 (with BOM), UTF-8, GB18030 and Big5; missing or
  malformed files print a friendly message instead of a traceback.
- `validate` now checks `severity` (`must`/`should`), duplicate ids across
  all sections, required `id`/`title`/`agent`/`name`/`purpose`/`idea`
  fields, and list types of `red_lines`/`handoff_checklist`.
- Unknown `--lang` values exit with code 2 and a clear message.
- Placeholder collisions in translated messages (`key=`, `lang=`) fixed by
  making `t()`'s own parameters positional-only.
- `diff` now covers the `rejected` section and skips items without keys.

### Changed

- Privacy findings with identical matches are reported once.

### Tests

- 25 → 50 tests: all-language catalog completeness, Chinese end-to-end
  (quiz, grading, quota routing, export, CLI output), multilingual import,
  extra validation and privacy cases.

## 1.0.0 - 2026-12-31

First complete release: handoff passport + quota routing + acceptance
verification in one tool.

- Passport format v1.0 with JSON Schema and spec (`docs/SPEC.md`)
- CLI (stdlib only): `init`, `validate`, `export` (claude / codex / deepseek /
  doubao / generic), `import` (CLAUDE.md / AGENTS.md / generic markdown),
  `quota` (status + task routing recommendation), `verify` (acceptance quiz
  generation and grading), `diff`, `merge` with conflict report
- Privacy scanner blocking API keys, tokens, passwords, private keys,
  ID numbers, phone numbers and verification codes on
  validate/export/import/merge
- Confidence-labelled memory: guesses are exported as guesses and never
  quizzed as facts
- Rejected-ideas record so new agents do not revive dead ends
- Test suite covering all commands end to end
