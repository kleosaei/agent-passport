# Agent Passport Format Specification v1.0

A passport is a single JSON file (`*.passport.json`) that carries everything a
new AI agent needs to take over from a previous one: who the user is, what to
remember, which rules to follow, what is still unfinished, what was already
rejected, and how much quota each agent has left.

Machine-readable schema: [`schema/passport.schema.json`](../schema/passport.schema.json).

## Design principles

1. **Confidence is explicit.** Every memory is `verified`, `unconfirmed` or
   `guess`. Guesses must never be treated as facts, and exporters keep the
   label visible.
2. **Rules are triggers.** A rule is `scene -> action` plus the `evidence`
   required to prove it was followed. "Be careful" is not a rule.
3. **Rejected ideas are recorded** (`rejected`) so a new agent does not
   revive a dead end the user already ruled out.
4. **No secrets, ever.** Passports are shared between agents. Passwords, API
   keys, tokens, verification codes, ID numbers and phone numbers are blocked
   by the privacy scanner on validate/export/import/merge.
5. **Quota is state, not credentials.** Record remaining percent, reset time
   and cost tier per agent so work can be routed to whoever still has budget.

## Fields

| Field | Type | Notes |
|---|---|---|
| `passport_version` | string | Must be `"1.0"` |
| `owner` | object | `display_name` (required), `language` (BCP-47, e.g. `zh-CN`) |
| `preferences` | object | `address_as`, `tone`, `report_length` |
| `memory[]` | list | `id`, `fact`, `confidence` (`verified`/`unconfirmed`/`guess`), `source`, `date`, optional `expires` (YYYY-MM-DD) |
| `rules[]` | list | `id`, `scene`, `action`, `evidence`, `severity` (`must`/`should`) |
| `red_lines[]` | list of string | Never cross, no exceptions |
| `skills[]` | list | `name`, `purpose`, `trigger`, `path` |
| `tasks[]` | list | `id`, `title`, `status` (`todo`/`doing`/`done`/`cancelled`/`parked`), `next_step`, optional `due` (YYYY-MM-DD) |
| `rejected[]` | list | `idea`, `reason`, `date` |
| `quota[]` | list | `agent`, `plan`, `remaining_percent` (0-100), `reset_at`, `cost_tier` (`free`/`cheap`/`paid`), `strengths[]` |
| `handoff_checklist[]` | list of string | What the receiving agent must confirm |

`validate` enforces: `owner.display_name`, memory `fact` + valid `confidence`,
unique ids across `memory`/`rules`/`tasks`, rule `scene` + `action` + valid
`severity` (if present), task `title` + valid `status`, quota `agent` +
numeric `remaining_percent` 0-100 + valid `cost_tier`, skill `name` +
`purpose`, rejected `idea`, and list types for `red_lines` /
`handoff_checklist` / `skills` / `rejected`. Expired memory (`expires`) and
overdue open tasks (`due`) produce warnings (localized), as do `guess`
memories and a missing `red_lines` list.

After the manual checks, `validate` also runs the bundled JSON Schema
(`agent_passport/passport.schema.json`, identical to
`schema/passport.schema.json`) through a small stdlib validator covering
`type`, `required`, `properties`, `items`, `enum`, `const`, `minimum`,
`maximum` and `minLength`. Conformance tests assert both sides flag the same
invalid inputs, so the schema is no longer decorative.

## Language

The passport content itself is language-neutral UTF-8 JSON. `owner.language`
is a BCP-47 tag; 15 UI languages ship built in: `en`, `zh-CN`, `zh-TW`, `ja`,
`ko`, `es`, `fr`, `de`, `ru`, `pt`, `it`, `vi`, `th`, `ar`, `he` (`ar`/`he`
are RTL). Message catalogs are JSON resources under
`agent_passport/locales/<code>.json`; `unit.*` entries encode plural forms
(`one|other`, or `one|few|many` for Russian).

- **Generated content** (`export`, `verify --quiz`, `init`) is written in
  `owner.language` (or the system language if unset). `--lang` overrides it.
- **CLI messages** follow `--lang`, then `AGENT_PASSPORT_LANG`, then the OS
  locale, falling back to English.
- **Keyword extraction** for quizzes and quota routing works on any script:
  Latin/Cyrillic/Hangul words are tokenized (Hangul particles stripped), CJK
  runs use overlapping character bigrams (common particle bigrams skipped).
  Up to 16 keywords are sampled evenly across the whole sentence. Matching
  folds Traditional↔Simplified Chinese, strips Latin diacritics and is
  punctuation-insensitive for CJK.
- **Grading threshold**: an item passes when it matches at least 50% of its
  expected keywords (and at least 2 when there are 2 or more); `--strict`
  raises the ratio to 75%. A single-keyword item needs that keyword. Items
  with no extractable keywords are skipped.

## Handoff protocol

1. Exporting agent: `passport validate` then `passport export --to <target>`.
2. Receiving agent reads the prompt pack and answers the acceptance quiz:
   `passport verify passport.json --quiz quiz.json`.
3. Grade: `passport verify passport.json --answers answers.json [--strict]`.
   Handoff is accepted only when every question passes. Guesses and expired
   memories are never quizzed. A quiz carries a `quiz_id` fingerprint; the
   recommended answer shape is
   `{"quiz_id": "<from the quiz>", "answers": {"q-m1": "..."}}`. When a
   `quiz_id` is present and differs from the current quiz the answers are
   rejected unless `--ignore-quiz-id` is passed (protects against grading old
   answers against a changed passport). Plain JSON lists (positional),
   `{question_id: answer}` objects, `{"answers": [...]}` and objects with
   `answer`/`text` fields are still accepted.
4. Optional semantic judge: `--judge-cmd "command"` (or
   `AGENT_PASSPORT_JUDGE_CMD`) sends `{"passport", "language", "quiz_id",
   "questions", "answers"}` JSON on stdin to your command; it must print JSON
   such as `{"accepted": true, "passed": 3, "total": 3}` or a `results` list.

## Importing markdown

`passport import CLAUDE.md --from claude-md` understands YAML front matter
(`name`/`display_name`/`owner`, `language`/`lang`, `tone`, `report_length`,
`address_as`), fenced code blocks (ignored), unordered (`- * + •`), ordered
(`1.`, `1)`, `1、`) and Chinese-numbered (`一、`) lists, indented nested
sub-bullets (appended to the parent item), multi-line continuations, headings
and inline prefixes in all built-in languages:

- Red lines: `## Red lines` / `## 红线` / `红线：...` / `禁止：...`
- Tasks: `## Tasks` / `## 任务` / `任务：...`, checkbox bullets (`- [ ]`,
  `- [x]`), and `title, next: step` / `任务，下一步是…` next-step notes
- Memory: `## Memory` / `## 记忆` / `记忆：...`
- Rejected: `## Rejected` / `## 否决`
- Skills: `## Skills` / `## 技能`
- Quota: `## Quota` + `- doubao: 70% free 2027-01-01` (optional reset date)
- Rules: any other bullet; `场景：动作` splits into `scene` / `action`; the
  default evidence text is localized to the detected document language
- Handoff checklists are ignored (they are not tasks)

If no red lines are found they stay empty (a warning is shown); the tool does
not inject template text. Files may be UTF-8 (with or without BOM), GB18030
or Big5.

## Quota routing

`passport quota passport.json --task "coding"` scores each agent:
`remaining_percent - cost_penalty (free 0 / cheap 10 / paid 25) + 30 per matched strength`.
Highest score is recommended. This keeps free quota working first and saves
paid quota for tasks only that agent does well. Strengths match by word token
or CJK substring, so `--task "做个视频"` matches the strength `视频`.
A quota entry whose `reset_at` date is in the past is reported as expired
and treated as 0% remaining for scoring. `plan` is carried through in the
result. `passport quota --json` returns the full ranked list.

## Mutations, snapshots and profiles

- `passport add <kind> ...` and `passport done <task_id> [--status] [--next]`
  edit the passport in place. Each mutation validates and privacy-scans the
  result first, then snapshots the previous file and writes atomically
  (temp file + rename).
- Snapshots live in `<passport>.snapshots/<timestamp>.json`;
  `passport log [file]` lists them and `passport restore <snapshot|latest>
  [file]` restores one (the pre-restore state is snapshotted too).
  `export`/`import`/`merge` refuse to overwrite an existing file unless
  `--force` is given.
- Profiles: `passport profile create <name> [--lang L] [--from FILE]`,
  `use <name>`, `current`, `list` store passports under
  `$AGENT_PASSPORT_HOME/profiles/` (default `~/.agent-passport/`). When a
  profile is active, single-file commands may omit the path.
- `passport doctor [file] [--stale-days 30]` reports errors, privacy
  findings, stale `unconfirmed` memories, expired quota/memory and overdue
  tasks; exit code 1 on errors or privacy findings (suitable for CI /
  pre-commit). `passport mcp [file]` serves `passport_get`,
  `passport_validate`, `passport_export`, `passport_quiz`, `passport_grade`
  and `passport_quota` over stdio MCP (newline-delimited JSON-RPC 2.0).

## Desktop GUI (v3.0)

- `passport gui [--no-window] [--port N] [--browser auto|edge|chrome|default]`
  starts a stdlib-only HTTP server bound to `127.0.0.1` and opens the bundled
  single-page app in an Edge/Chrome `--app` window using a dedicated profile
  under `$AGENT_PASSPORT_HOME/gui-window-profile` (default browser if neither
  is installed). `Start Agent Passport.bat` is the double-click entry point on
  Windows and prefers the windowless `pythonw.exe`.
- First run shows a language picker (15 languages, RTL aware) before the app;
  the selection is stored in `$AGENT_PASSPORT_HOME/gui-settings.json`
  together with theme (`system|light|dark`), UI language, last opened file and
  recent files. The GUI has no external resources and sends nothing off-host.
- The front-end (`agent_passport/gui/`) is vanilla HTML/CSS/JS with its own
  locale catalogs (`gui/locales/<code>.json`) that mirror the CLI catalog keys.
  It talks to `/api/<action>` endpoints; GET actions are read-only queries and
  POST actions map one-to-one onto `GuiService` methods for init, add, edit,
  done, delete, import (preview/save), export, quiz create/grade, quota, diff,
  merge, restore, snapshot preview, profiles (create/use/rename), validate,
  doctor, settings, file listing/reading and quit.
- GUI mutations reuse the CLI engine: validate + privacy-scan before saving,
  snapshot the previous file, write atomically. `edit` updates an existing item
  in place by section + key (keeping ids; renaming a quota `agent` or profile
  rejects collisions with 409), `snapshot_preview` returns a snapshot's parsed
  time, size, counts and full data without modifying anything, and
  `profile_rename` renames a profile file while keeping the active profile and
  recent-files list consistent.
- Errors use a uniform envelope `{"ok": false, "error": "...", "code": "..."}`
  with `400` for bad input/JSON, `404` for missing resources/endpoints and
  `409` for conflicts.

## Versioning

Breaking changes bump the major version in `passport_version`. Tools must
refuse unknown major versions rather than guessing.
