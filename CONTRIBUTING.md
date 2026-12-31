# Contributing

Thanks for helping agents stop forgetting!

## Good first contributions

- A new export target or import source for your favourite agent
  (see `TARGETS` in `agent_passport/exporter.py` and `IMPORT_SOURCES` in
  `agent_passport/cli.py`).
- Privacy scanner patterns for secret formats we miss
  (`agent_passport/privacy.py`) — include a test with a fake secret.
- Translations: add `agent_passport/locales/<code>.json` (copy `en.json`,
  translate every value keeping `{placeholders}` intact) and add the code to
  `SUPPORTED_LANGS` / `_ALIASES` in `agent_passport/i18n.py`.
  `TestI18n` enforces key parity across all languages.
- Example passports for new use cases (fictional data only, never real
  personal information).

## Rules

- Python standard library only. No pip dependencies, ever — the tool must run
  anywhere Python 3.9+ runs. (Optional external judge commands and the MCP
  client are user-supplied processes, not dependencies.)
- Every behaviour change needs a test: `python -m unittest discover -s tests`
- Never commit real passports, secrets, or personal data. Examples must be
  fictional. `*.snapshots/` and `*.passport.json` are git-ignored.
- Keep the format backward compatible within v1.x; breaking changes need a
  spec discussion first (see `docs/SPEC.md`).
- Module map: `text` (normalization/keywords), `schema` (schema validator),
  `validate`, `exporter`, `importer`, `quiz`, `quota`, `diffmerge`, `store`
  (I/O, snapshots, profiles), `doctor`, `mcp`, `i18n`, `privacy`, `cli`.

## Development

```bash
git clone <your-fork>
cd agent-passport
python -m unittest discover -s tests -v
python -m agent_passport validate examples/example.passport.json
python -m agent_passport validate examples/example.passport.zh-CN.json --lang zh-CN
```
