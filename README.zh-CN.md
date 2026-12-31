# 🛂 Agent Passport（智能体护照）

**换 AI 不失忆。**

每次从 Claude 换到 Codex、从 DeepSeek 换到豆包，新 AI 对你一无所知：
不知道你的偏好、红线、做到一半的任务，也不知道哪些方案你早就否决了。
你只能从头解释一遍，或者粘贴一长串聊天记录，眼看着关键信息在压缩里丢掉。

Agent Passport 用一份文件解决这件事：一本在 Agent 之间交接的**护照**，
装着带置信度的记忆、触发式规则、未完成任务、已否决方案和各家额度状态。
接手的 Agent 不光要读，还必须**通过验收考试**，交接才算成功。

[English](README.md) · [格式规范](docs/SPEC.md) · [更新日志](CHANGELOG.md) · MIT

## 30 秒迁移（真实运行输出）

```console
$ python3 -m agent_passport validate examples/example.passport.json
warning: memory m3 is a guess - do not treat as fact
OK: examples/example.passport.json is a valid passport (3 memories, 3 rules, 2 tasks, 3 quota entries)

$ python3 -m agent_passport export examples/example.passport.json --to codex
Exported prompt pack for codex -> AGENTS.md

$ python3 -m agent_passport quota examples/example.passport.json --task "coding"
deepseek: 90% left, free, score 120.0, matched ['coding']
doubao: 70% left, free, score 70.0
claude: 35% left, paid, score 40.0, matched ['coding'], resets 2027-01-01
Recommended for 'coding': deepseek

$ python3 -m agent_passport verify examples/example.passport.json --quiz quiz.json
Wrote 9 acceptance questions -> quiz.json
```

## 命令总览

| 命令 | 作用 |
|---|---|
| `init` / `validate` | 生成模板 / 结构 + schema + 隐私校验（`--json` 机器可读） |
| `export` | 导出 `CLAUDE.md` / `AGENTS.md` / `GEMINI.md` / `.cursorrules` / `.windsurfrules` / generic；支持 `--redact`、`--exclude`、`--max-chars` |
| `import` | 导入 Markdown（front-matter、有序/嵌套/多行列表、代码块忽略） |
| `quota` | 额度路由；过期 `reset_at` 自动按 0% 处理并标记 `expired`；支持 `plan` |
| `verify` | 出题（带 `quiz_id` 绑定）与判卷（`--strict` 75%、`--judge-cmd` 外部语义判卷） |
| `diff` / `merge` | 完整校验 + 冲突明细（kept/dropped）+ `--on-conflict first\|second\|abort` |
| `add` / `done` | 不用手改 JSON：`add memory\|rule\|task\|redline\|rejected\|skill\|quota`、`done <task_id> [--next]` |
| `log` / `restore` | 每次写入自动快照到 `<护照>.snapshots/`，可查看与一键回滚 |
| `doctor` | 体检 / CI / pre-commit：校验、隐私、过期未确认记忆、过期额度、逾期任务 |
| `profile` | 多护照切换：`profile list\|create <name>\|use <name>\|current`；激活后单文件命令可省略路径 |
| `mcp` | stdio MCP 服务器：把读取、校验、导出、出题、判卷、额度路由暴露给 Agent |
| `gui` | 桌面窗口版（本机 HTTP 服务 + Edge/Chrome 无边框应用窗口）；Windows 可直接双击 `Start Agent Passport.bat` |

通用选项：`--lang LANG`、`--json`（机器可读输出）、`--privacy-rules FILE`（自定义隐私规则）、`--version`。

## 桌面窗口版（GUI）

```bash
python3 -m agent_passport gui              # 打开桌面窗口
python3 -m agent_passport gui --no-window  # 只起本机服务并打印地址
```

Windows 直接双击项目根目录的 **`Start Agent Passport.bat`**：自动寻找 Python（PATH、`py` 启动器、常见安装目录或随附运行时），用无控制台的 `pythonw.exe` 启动，只留下一个干净的应用窗口。

- **第一次进入先选语言**：15 种语言（含阿拉伯语、希伯来语 RTL）铺满首屏，选完才进主界面，选择会被记住；
- 页面只在本机 `127.0.0.1` 提供，数据保存在 `~/.agent-passport`（可用 `AGENT_PASSPORT_HOME` 改），不联网、不上传；
- 9 个页面一眼能找到全部功能，按 `Ctrl/Cmd+K` 可快速跳到任意页：

| 页面 | 能做什么 |
|---|---|
| **总览** | 健康状态、各类条目数量、6 张可点击统计卡（点了直接跳到对应分区并高亮）、体检结论 |
| **护照** | 增 / 改 / 删所有条目（编辑表单按类型预填当前值）、任务状态就地切换、实时搜索、"没有匹配"提示、直接编辑 JSON、校验与隐私扫描 |
| **导入** | 粘贴文本、把文件拖进输入框或用内置文件浏览器选择；先预览再保存 |
| **导出** | 选目标、语言、脱敏、排除分区、字数上限；实时预览；保存到文件 |
| **交接判卷** | 按语言出题、界面内作答、普通/严格判卷并逐题给结果 |
| **额度顾问** | 输入任务，按剩余额度、套餐/成本、擅长领域给 Agent 排序 |
| **对比合并** | 对比两份护照，按 先/后/中止 策略合并并预览结果 |
| **历史快照** | 每次修改的时间线、任意快照只读预览、一键恢复 |
| **设置** | 语言、主题（跟随系统/浅色/深色）、多档案（新建/切换/重命名）、体检、打开数据目录、退出应用 |

每次编辑或恢复前都会自动留快照并重新校验 + 隐私扫描，改错了随时能撤。完整特性见 [CHANGELOG.md](CHANGELOG.md)，50 轮迭代记录见 [docs/GUI_ITERATIONS.md](docs/GUI_ITERATIONS.md)。

## 多语言支持（15 种语言）

命令行界面、校验报错、隐私报告、`init` 模板、导出提示包和验收题均支持：

| 代码 | 语言 | 代码 | 语言 | 代码 | 语言 |
|---|---|---|---|---|---|
| `en` | English | `fr` | Français | `pt` | Português |
| `zh-CN` | 简体中文 | `de` | Deutsch | `it` | Italiano |
| `zh-TW` | 繁體中文 | `ru` | Русский | `vi` | Tiếng Việt |
| `ja` | 日本語 | `es` | Español | `th` | ไทย |
| `ko` | 한국어 | `ar` | العربية (RTL) | `he` | עברית (RTL) |

- 消息目录拆分为独立资源文件 `agent_passport/locales/*.json`，加语言只需加一个 JSON；
- 英文/俄文等有复数变化（`1 memory` / `3 memories`，`1 задача` / `2 задачи` / `5 задач`）；
- 阿拉伯语、希伯来语标记为 RTL（`i18n.is_rtl`）；
- 语言选择：`--lang` > `AGENT_PASSPORT_LANG` > 系统语言；`export`/`verify --quiz`/`init` 生成内容跟随 `owner.language`。

文本匹配边界情况：简繁中文互相折叠（繁体答案可匹配简体关键词）、拉丁字母去重音
（`música` ≈ `musica`）、韩语助词剥离（`코딩을` ≈ `코딩`）、日文平假名助词二元组停用。

## 快速上手

```bash
# 1. 生成护照模板并编辑（加 --lang zh-CN 生成中文模板）
python3 -m agent_passport init --output passport.json

# 2. 校验结构 + schema + 扫描密钥
python3 -m agent_passport validate passport.json

# 3. 导出给下一个 Agent（默认文件名 CLAUDE.md / AGENTS.md / GEMINI.md）
python3 -m agent_passport export passport.json --to claude
python3 -m agent_passport export passport.json --to cursor --redact --max-chars 3000

# 4. 已有 CLAUDE.md / AGENTS.md？导入
python3 -m agent_passport import CLAUDE.md --from claude-md --output passport.json

# 5. 不用手改 JSON：追加记忆、任务完成
python3 -m agent_passport add memory "用户偏好直接给结论" --confidence verified --file passport.json
python3 -m agent_passport done t1 --next "先跑完整测试" --file passport.json
python3 -m agent_passport restore latest passport.json   # 写坏了随时回滚

# 6. 额度路由 / 验收（出题绑定 quiz_id，默认 50% 关键词覆盖才通过，--strict 为 75%）
python3 -m agent_passport quota passport.json --task "coding"
python3 -m agent_passport verify passport.json --quiz quiz.json
python3 -m agent_passport verify passport.json --answers answers.json --strict

# 7. 体检（CI / pre-commit）与 JSON 输出
python3 -m agent_passport doctor passport.json
python3 -m agent_passport --json validate passport.json

# 8. 多护照（工作 / 学习）与 MCP
python3 -m agent_passport profile create work --lang zh-CN
python3 -m agent_passport profile use work
python3 -m agent_passport validate            # 自动使用当前 profile
python3 -m agent_passport mcp passport.json   # 给支持 MCP 的客户端使用

# 9. 对比与合并（双方都完整校验；冲突可看 kept/dropped，或 --on-conflict abort）
python3 -m agent_passport diff a.passport.json b.passport.json
python3 -m agent_passport merge a.passport.json b.passport.json --output merged.passport.json
```

## 护照里装什么

- **带置信度的记忆**：已验证 / 待确认 / 猜测，可带 `expires` 过期日期；猜测在导出里标明，验收考试不考猜测，过期记忆给出警告。
- **触发式规则**：场景 → 动作 + 所需证据。
- **红线**：绝不跨越，没有例外。
- **任务**：状态 + 具体下一步，可带 `due` 截止日期；`done` 一键更新。
- **已否决方案**：墓碑记录，防止新 Agent 把旧坑再踩一遍。
- **额度状态**：剩余百分比、重置时间、成本档位、`plan`、擅长领域；过期额度按 0% 计。

完整格式见 [docs/SPEC.md](docs/SPEC.md)，JSON Schema 见
[schema/passport.schema.json](schema/passport.schema.json)，示例见
[examples/example.passport.json](examples/example.passport.json)（英文，虚构用户）、
[examples/example.passport.zh-CN.json](examples/example.passport.zh-CN.json)（中文，虚构用户）。

## 隐私：绝不装密钥

`validate`、`export`、`import`、`merge`、`add`、`doctor` 都会跑隐私扫描：
OpenAI/Anthropic/Google/AWS 密钥、AWS Secret Key、GitHub token、Slack token、JWT、
Bearer token、私钥块（含 PGP）、英文与中文密码/密钥赋值、邮箱、中国身份证/手机号、
国际手机号、银行卡号（带 Luhn 校验，减少订单号误报）和验证码。
可用 `--privacy-rules FILE` 或 `AGENT_PASSPORT_PRIVACY_RULES` 添加自定义规则
（JSON 列表 `{"kind","pattern"}` 或每行 `kind<TAB>regex`）。报告只显示打码预览。

## 导入已有 Markdown

支持 YAML front-matter（`name`/`language`/`tone`/`report_length`/`address_as`）、
各级标题与 15 种语言的标题/行内前缀、无序/有序/中文数字列表、缩进子项、多行续行、
复选框任务、`任务，下一步：…` 和 `doubao: 70% free 2027-01-01` 额度行；
围栏代码块内的 `-` 会被忽略，交接清单会被忽略，不注入模板红线。

## 测试与工程

```bash
python3 -m unittest discover -s tests -v
# Ran 132 tests ... OK

node tools/e2e/run.mjs          # 78 项真实浏览器端到端检查（42 项全流程 + 36 项 GUI 新增功能）
```

- 代码按职责拆分：`text` / `schema` / `validate` / `exporter` / `importer` / `quiz` /
  `quota` / `diffmerge` / `store` / `doctor` / `mcp` / `cli` / `gui_service` /
  `server` / `launcher`，旧的 `agent_passport.cli` 导出名全部保留；
- GUI 端到端测试零依赖：用 Node 22 内置 WebSocket 通过 Chrome DevTools Protocol
  驱动无头 Edge/Chrome，在全新数据目录里从「首次选语言」一路走到导出、判卷、额度、
  合并、历史快照、档案重命名与导入拖拽，`--shots DIR` 可保留全部截图；
- `schema/passport.schema.json` 与 `validate` 由符合性测试绑定，且包内附带同一份 schema；
- `.github/workflows/ci.yml`：Python 3.9–3.13 矩阵 + coverage。

## 参与贡献

见 [CONTRIBUTING.md](CONTRIBUTING.md)。规则：只用标准库、每个行为变化必须带测试、示例必须虚构、新语言放 `agent_passport/locales/<code>.json` 与 `agent_passport/gui/locales/<code>.json`。

## 许可证

MIT，见 [LICENSE](LICENSE)。
