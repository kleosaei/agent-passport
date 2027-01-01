# 🛂 Agent Passport

**Switch AI agents without losing your memory.**

Every time you move from Claude to Codex, from DeepSeek to Doubao, your new
agent knows *nothing*: not your preferences, not your red lines, not the task
you were halfway through, not the ideas you already rejected. You re-explain
yourself from zero — or paste a giant chat log and watch the important parts
get compressed away.

Agent Passport fixes that with one file: a **passport** your agents hand to
each other, containing confidence-labelled memory, trigger-style rules,
open tasks, rejected ideas, and per-agent quota status. The receiving agent
doesn't just read it — it has to **pass an acceptance quiz** before the
handoff counts.

[中文说明](README.zh-CN.md) · [Format spec](docs/SPEC.md) · MIT

## 30-second migration (real output)

```console
$ python3 -m agent_passport validate examples/example.passport.json
warning: memory m3 is a guess - do not treat as fact
OK: examples/example.passport.json is a valid passport (3 memory, 3 rules, 2 tasks, 3 quota entries)

$ python3 -m agent_passport export examples/example.passport.json --to codex --output AGENTS.md
Exported prompt pack for codex -> AGENTS.md

$ python3 -m agent_passport quota examples/example.passport.json --task "coding"
deepseek: 90% left, free, score 120.0, matched ['coding']
doubao: 70% left, free, score 70.0
claude: 35% left, paid, score 40.0, matched ['coding'], resets 2027-01-01
Recommended for 'coding': deepseek

$ python3 -m agent_passport verify examples/example.passport.json --quiz quiz.json
Wrote 9 acceptance questions -> quiz.json
```

Run it yourself: `bash examples/demo.sh`

## Languages

The CLI, validation errors, privacy report, `init` template, exported prompt
packs and acceptance quizzes are available in **15 languages**:

| Code | Language | Code | Language | Code | Language |
|---|---|---|---|---|---|
| `en` | English | `fr` | Français | `pt` | Português |
| `zh-CN` | 简体中文 | `de` | Deutsch | `it` | Italiano |
| `zh-TW` | 繁體中文 | `ru` | Русский | `vi` | Tiếng Việt |
| `ja` | 日本語 | `es` | Español | `th` | ไทย |
| `ko` | 한국어 | `ar` | العربية (RTL) | `he` | עברית (RTL) |

Catalogs are plain JSON files in `agent_passport/locales/`; pluralized units
(`unit.*`, including Russian 1/2/5 forms) and RTL metadata (`i18n.is_rtl`) are
built in. Matching folds Traditional↔Simplified Chinese, strips Latin
diacritics, strips Korean particles and ignores Japanese particle bigrams.

How the language is chosen:

- `--lang zh-CN` (before or after the subcommand) wins for both UI and content.
- Otherwise CLI messages follow `AGENT_PASSPORT_LANG`, then the OS locale,
  then English.
- Otherwise `export` / `verify --quiz` / `init` content follows the passport's
  `owner.language` (so a Chinese passport produces a Chinese quiz even on an
  English machine).

```bash
python3 -m agent_passport validate examples/example.passport.zh-CN.json --lang zh-CN
python3 -m agent_passport export examples/example.passport.zh-CN.json --to doubao --output DOUBAO.md
python3 -m agent_passport quota examples/example.passport.zh-CN.json --task "帮我做个视频"
```

Chinese/Japanese text has no spaces, so the quiz and quota matcher use
character bigrams instead of whitespace tokenization — `--task "做个视频"`
matches the strength `视频`, and Chinese answers are graded properly.

## Why not just paste the chat log?

| | Chat log paste | CLAUDE.md / AGENTS.md | **Agent Passport** |
|---|---|---|---|
| Works across vendors | ⚠️ manually | ❌ one tool each | ✅ claude / codex / deepseek / doubao / generic |
| Memory confidence (fact vs guess) | ❌ | ❌ | ✅ verified / unconfirmed / guess |
| Open tasks + next steps | ⚠️ buried | ❌ | ✅ structured |
| Rejected ideas (don't revive) | ❌ | ❌ | ✅ |
| Quota-aware task routing | ❌ | ❌ | ✅ |
| Handoff acceptance test | ❌ | ❌ | ✅ quiz + grading |
| Secret leak protection | ❌ | ❌ | ✅ privacy scanner blocks export |
| Multi-language (15 languages) | — | ❌ | ✅ UI + generated content |

## Install

No dependencies. Python 3.9+ standard library only. A Chromium-based browser
(Edge or Chrome) is used for the desktop window; without one the app falls
back to your default browser.

```bash
git clone https://github.com/kleosaei/agent-passport.git
cd agent-passport
python3 -m agent_passport --help
# or: pip install .  (provides the `passport` command)
```

On Windows you can simply double-click **`Start Agent Passport.bat`** — it
finds Python, starts the local server without a console window, and opens the
desktop app.

## Desktop app (GUI)

```bash
python3 -m agent_passport gui              # opens the desktop window
python3 -m agent_passport gui --no-window  # server only, prints the URL
```

The first screen asks you to choose one of **15 languages** (RTL included)
before anything else; the choice is remembered. The app is a local-only page
served on `127.0.0.1` and shown in a borderless Edge/Chrome `--app` window —
nothing leaves your computer, and the data lives in `~/.agent-passport`
(override with `AGENT_PASSPORT_HOME`).

Nine pages cover everything the CLI can do, with a `Ctrl/Cmd+K` quick-jump
palette to reach any of them:

| Page | What you can do |
|---|---|
| **Dashboard** | Health at a glance, section counts, six clickable stat cards that jump straight to a section, doctor findings |
| **Passport** | Add, edit (prefilled per-type forms) and delete every section item; inline task status; live search; raw JSON editor; validate + privacy scan |
| **Import** | Paste text, drag a file in, or pick one in the built-in browser; preview before saving |
| **Export** | Choose target, language, redact/exclude/size limits; live preview; save to disk |
| **Handoff quiz** | Generate a quiz for a language, answer inline, grade normal or strict |
| **Quota router** | Rank agents for a task by remaining quota, plan/cost and strengths |
| **Compare & merge** | Diff two passports and merge with first/second/abort conflict handling |
| **History** | Timeline of snapshots, read-only preview of any snapshot, one-click restore |
| **Settings** | Language, light/dark/system theme, profiles (create / switch / rename), doctor, open data folder, quit |

Edits and restores always take a snapshot first and re-run validation and
privacy scanning, so a bad change is one click away from being undone. See
[CHANGELOG.md](CHANGELOG.md) for the complete 3.0 feature list and
[docs/GUI_ITERATIONS.md](docs/GUI_ITERATIONS.md) for the 50-round build log.

## Quickstart

```bash
# 1. Create your passport and edit it (--lang zh-CN gives a Chinese template)
python3 -m agent_passport init --output passport.json

# 2. Validate structure + scan for secrets (export is blocked if any are found)
python3 -m agent_passport validate passport.json

# 3. Hand it to the next agent
python3 -m agent_passport export passport.json --to claude   # or codex/deepseek/doubao/generic

# 4. Already have a CLAUDE.md / AGENTS.md? Import it
python3 -m agent_passport import CLAUDE.md --from claude-md --output passport.json

# 5. Route work to whoever still has quota
python3 -m agent_passport quota passport.json --task "coding"

# 6. Make the receiving agent prove it read the passport
python3 -m agent_passport verify passport.json --quiz quiz.json
python3 -m agent_passport verify passport.json --answers answers.json   # HANDOFF ACCEPTED / NOT ACCEPTED

# 7. Compare and merge passports (e.g. from two machines)
python3 -m agent_passport diff a.passport.json b.passport.json
python3 -m agent_passport merge a.passport.json b.passport.json --output merged.passport.json --on-conflict first

# 8. Edit without hand-editing JSON (every write leaves a snapshot)
python3 -m agent_passport add memory "User prefers conclusions first" --confidence verified --file passport.json
python3 -m agent_passport done t1 --next "Run the full test suite" --file passport.json
python3 -m agent_passport log passport.json
python3 -m agent_passport restore latest passport.json

# 9. CI / pre-commit health check + machine-readable output
python3 -m agent_passport doctor passport.json
python3 -m agent_passport --json validate passport.json

# 10. Profiles and MCP server
python3 -m agent_passport profile create work --lang zh-CN
python3 -m agent_passport profile use work
python3 -m agent_passport validate            # uses the active profile
python3 -m agent_passport mcp passport.json   # stdio MCP: get/validate/export/quiz/grade/quota
```

Grading defaults to requiring at least 50% of expected keywords (`--strict` =
75%); quizzes carry a `quiz_id` so stale answers are rejected
(`--ignore-quiz-id` overrides). `verify --judge-cmd "..."` delegates semantic
judging to any command that reads JSON on stdin and prints a JSON verdict.
`export` supports `--redact`, `--exclude` and `--max-chars`, and targets
`claude`, `codex`, `deepseek`, `doubao`, `generic`, `cursor`, `windsurf`,
`gemini` with sensible default filenames (`CLAUDE.md`, `AGENTS.md`,
`GEMINI.md`, `.cursorrules`, `.windsurfrules`). Existing outputs are never
overwritten without `--force`.

## What's inside a passport

- **Memory with confidence** — `verified` / `unconfirmed` / `guess`, each with
  source and date. Guesses stay labelled as guesses in every export and are
  never quizzed as facts.
- **Trigger-style rules** — `scene -> action` plus the evidence required to
  prove compliance. ("Before claiming done: show test output.")
- **Red lines** — never cross, no exceptions.
- **Tasks** — status plus the concrete next step, so work resumes mid-flight.
- **Rejected ideas** — the tombstones that stop a new agent reviving dead ends.
- **Quota status** — remaining percent, reset time, cost tier and strengths
  per agent, used by `passport quota` to route tasks to free budget first.

Full format: [docs/SPEC.md](docs/SPEC.md) ·
JSON Schema: [schema/passport.schema.json](schema/passport.schema.json) ·
Examples: [examples/example.passport.json](examples/example.passport.json)
(English, fictional user), [examples/example.passport.zh-CN.json](examples/example.passport.zh-CN.json)
(中文，虚构用户) and its [rendered prompt pack](examples/example.passport.md).

## Privacy: no secrets, ever

A passport is shared between agents, so it must never carry credentials.
`validate`, `export`, `import`, `merge`, `add` and `doctor` all run a privacy
scanner that blocks API keys (OpenAI/Anthropic style, Google, AWS), AWS
secret access keys, GitHub tokens (including fine-grained PATs), Slack tokens,
JWTs, bearer tokens, private keys (including PGP blocks), English and Chinese
password/secret assignments, e-mail addresses, Chinese and international phone
numbers, national ID numbers, card numbers (Luhn-validated) and verification
codes. Custom rules: `--privacy-rules FILE` (JSON list of `{kind, pattern}` or
`kind<TAB>regex` lines) or `AGENT_PASSPORT_PRIVACY_RULES`. Findings are masked
in the report, repeated matches are reported once, and the command exits
non-zero and writes nothing.

Markdown imports are read as UTF-8 (with or without BOM), GB18030 or Big5, so
files saved by Chinese Windows editors work out of the box.

Your real passport is personal data — `.gitignore` already excludes
`*.passport.json` (except the fictional example). Keep it out of public repos.

## Importing existing markdown

`passport import` understands YAML front matter (`name`, `language`, `tone`,
`report_length`, `address_as`), headings and inline prefixes in all supported
languages (`## 红线`, `红线：...`, `## Tasks`, `任务：...，下一步：...`,
`## Memory`, `## 否决`, `## Quota` + `- doubao: 70% free 2027-01-01`, …),
unordered/ordered/Chinese-numbered lists, nested sub-bullets, multi-line
continuations, checkbox tasks (`- [ ]`, `- [x]`), and `scene: action` rule
splitting. Fenced code blocks and handoff checklists are ignored, and no
template text is injected when a document has no red lines.

## Tests

```bash
python3 -m unittest discover -s tests -v
# Ran 132 tests ... OK

node tools/e2e/run.mjs          # 78 real-browser checks (42 full flow + 36 GUI additions)
```

Unit tests cover stricter grading + quiz_id binding, merge/diff validation and
conflict strategies, overwrite protection, the expanded privacy scanner (Luhn,
Chinese assignments, custom rules), schema↔validate conformance, simpl/trad
and diacritic/Korean/Japanese matching, import front matter/lists/code fences,
quota expiry, redacted and size-limited exports, write commands with
snapshots/restore, doctor, profiles, JSON output, external judge hook, the
stdio MCP server, 15-language catalog completeness and templates, the GUI
service layer (every edit kind, snapshot preview, profile rename, settings,
file listing) and its HTTP API, plus the original end-to-end flows.

The E2E suite is dependency-free: it drives headless Edge/Chrome over the
Chrome DevTools Protocol against a fresh data directory, taking screenshots
(`--shots DIR` keeps them) and asserting the real UI flow from onboarding to
export, quiz, quota, merge, history, profiles and import drag-and-drop.

## Contributing

New export targets, import sources, privacy patterns and translations are the
easiest ways in — see [CONTRIBUTING.md](CONTRIBUTING.md). Stdlib only, tests
required, fictional examples only; new UI/CLI languages live in
`agent_passport/gui/locales/<code>.json` and `agent_passport/locales/<code>.json`.

## License

MIT — see [LICENSE](LICENSE).
