# ArmilGrid

> 会调用 16 个工具的求职规划 Agent（Windows 桌面，数据留在本机）：以岗位 JD 为标尺，自主调用工具评估能力与简历、计算差距、生成补差项目与课程，并提供题库、模拟面试与投递记录。

中文 ｜ [English](README.en.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-0.32.1-blue.svg)](CHANGELOG.md)
[![Release](https://img.shields.io/github/v/release/Duckweed-yhb/ArmilGrid)](https://github.com/Duckweed-yhb/ArmilGrid/releases/latest)
[![Last Commit](https://img.shields.io/github/last-commit/Duckweed-yhb/ArmilGrid)](https://github.com/Duckweed-yhb/ArmilGrid)

## 目录

- [项目简介](#项目简介) · [功能特性](#功能特性) · [系统架构](#系统架构) · [技术栈与取舍](#技术栈与取舍)
- [快速开始](#快速开始) · [使用说明](#使用说明) · [工具与数据](#工具与数据) · [测试与评测](#测试与评测)
- [已知限制](#已知限制) · [常见问题](#常见问题) · [单独使用 Skill](#单独使用-skill) · [开发约定](#开发约定)

---

## 项目简介

ArmilGrid 是面向准备技术岗实习与校招学生的**求职规划 Agent**。输入一份岗位描述和一份简历，模型自主决定调用 16 个工具中的哪一个：把 JD 原文落盘、定岗位标尺、逐项打分、计算差距，再给出能补上差距、可写进简历的项目，并拆成 Markdown 课程。它不是让模型自由生成一段建议——每一步工具调用、依据与产物都受约束、可核验、可回放。应用运行在 Windows 桌面，数据全部保存在本机；模型走 OpenAI 兼容 `/chat/completions`，接口可配置（目前真模型只实测过 OpenCode Go 的 `deepseek-v4.1-flash`）。

主流程五步：岗位标尺 → 能力打分 → 计算差距 → 生成项目与课程 → 题库与模拟面试。

**当前状态（v0.32.1）**：140 条单元测试、8/8 回放全部通过；真模型同输入两连跑六项档位全同；Windows x64 免装 Python 发布包见 [Releases](https://github.com/Duckweed-yhb/ArmilGrid/releases/latest)。

仓库分两层，可独立使用：

| 层 | 内容 | 位置 |
|---|---|---|
| Skill | 九个模块的方法论指令，可放进任意支持技能目录的 AI 助手 | `skill/` |
| Agent | 把九个模块实现为 16 个工具，加自主决定调用顺序的循环与桌面界面 | `armilgrid/` |

工程规模：13 个功能模块、约 4,000 行 Python；单文件 HTML 界面约 2,900 行，无构建步骤；运行时第三方依赖只有 `pywebview`。

<img src="docs/screenshots/01-task.png" alt="任务视图：左侧工具调用时间线，右侧目标面板、文件与产物" width="900">

任务视图：左侧是工具调用时间线，右侧是目标面板、上传文件与产物。简历由用户上传，应用只能读取工作区内的文件。

界面视觉规范（tokens、组件、Do/Don't、编码 Agent Prompt Guide）见根目录 [DESIGN.md](DESIGN.md)；Agent 架构与评分设计见 [docs/agent/DESIGN.md](docs/agent/DESIGN.md)。

## 功能特性

### 岗位标尺与能力评估

- **JD 原文落盘**：新建任务时粘贴的 JD 先写入 `inbox/JD.md`，标尺每项带 `why` 指向原文；硬门槛（学历、出勤、实习时长）单列进差距报告。
- **方向预设**：没有 JD 时可先选一个技术方向，按离线 JD 统计起草参考标尺并标「参考」，与照原文确定的标尺区分。
- **六档评分与引号门禁**：标尺 2–6 项、每项 1–5 分；0–5 六档判据、算数证据与反例都在 `data/levels.json`。`save(profile)` 要求依据 ≥12 字，1 档以上必须用「」引一句材料原话，引不出按 0 档拒收。
- **雷达由档位算**：六维由标尺各项档位按归维词表聚合（同维平均 ×2 到 0–10），不采纳模型自报雷达；没有要求项落进的维度显示「未覆盖」，不补 0。
- **方向行情**：12 个技术方向的技能提及率与经历信号，来自字节跳动招聘官网离线 JD 快照（校招 1,714 份、社招 10,705 份）；只报 JD 提及率，不外推招聘人数、录取概率或薪资。

### 简历评估

- 支持 Markdown / TXT / PDF（`pypdf`）/ DOCX（`python-docx`）；Word 表格拍平成 `a | b | c` 后读取，缺依赖时明确报错，扫描件不做 OCR。
- 四项评分（项目证据、岗位对齐、结构、表达）各 25 分，总分由工具累加，不采纳模型自报总分。
- 每条评语必须附简历原文引用，原文中匹配不到即拒收；产物落 `out/resume-review.md`，每项含原文、问题、改写句。

### 项目与课程

- 按差距生成 `projects.md` 与分课 `course.md`，另有 `resume.md`、`portfolio.md` 两类产物。
- 六类产物（`profile`、`report`、`projects`、`course`、`resume`、`portfolio`）按固定文件名和最小校验落盘，可自行修改、归档。

### 题库与模拟面试

- 内置 52 道通用题（Python 12 / Agent 14 / LLM 10 / 算法 8 / 计算机基础 8），带参考答案。
- 模拟面试一次一题、逐题记录作答原话，未答完不允许收场；报告落 `out/interview-<时间>.md`，摘要进安装目录 `interviews.json`，跨会话统计场次与均分。

### 投递与公司信息

- 公司库 20 家，只记公开产品线；`process` 字段一律留空，查询返回「未记录」，不编造面经。
- 投递记录跨会话保存在安装目录 `applications.json`，同公司同岗位为更新；`funnel` 输出各状态数量与占比。

### 会话与工作区

- 两种会话：对话（问答）与工作任务（带名字、目标、标尺与产物）。
- 一次会话一个工作区：`inbox` 只读、`work` 草稿、`out` 产物、`data` 标尺副本，越界路径一律拒绝。
- 每轮写 `runs/<时间戳>/trace.json`（`steps` 过程 + `messages` 上下文），支持回放与续聊。

## 系统架构

![架构图](docs/architecture.svg)

### 运行链路

1. 桌面窗口（pywebview）或浏览器访问本机 `http.server`，界面经 15 个路由与本地服务通信，500 ms 轮询，不用 SSE / WebSocket。
2. 服务端为一次请求创建会话工作区并启动一轮 Agent 循环。
3. `loop.py` 每步：组装上下文（超预算时从旧到新折叠）→ 调模型 → 执行模型要求的工具 → 结果回灌；默认最多 12 步，可配 1–60。
4. 工具的读写限定在本次会话目录内，外部请求只有一个 OpenAI 兼容接口；过程与上下文写入 `trace.json`。

下一步调用哪个工具由模型决定。循环只负责三件事：步数上限、每步留痕、错误回灌而不是丢弃。

### 目录结构

```text
armilgrid/             Agent 核心：loop.py / tools.py / workspace.py / server.py / budget.py / check.py 等 13 个模块
  web/index.html       单文件界面（原生 HTML/CSS/JS，无构建）
data/                 标尺、题库、公司库、方向预设与六档定义
skill/                方法论指令与模板（SKILL.md、references/、templates/、examples/）
evals/cases/          8 个固定回放用例
tests/                140 条单元测试
docs/                 agent/DESIGN.md（架构与验收）、ROADMAP、architecture.svg、screenshots/
DESIGN.md             界面视觉设计系统（给编码 Agent）
ArmilGrid.spec        PyInstaller 打包配置，产物在 dist/ArmilGrid/
runs/                 本地会话产物（gitignore）：每次运行一个目录，含 inbox/work/out/data/trace.json
```

验收标准见 `docs/agent/DESIGN.md` §2.9，共五条；完整工具参数、数据生成细节与更多截图见该设计和仓库文件。

## 技术栈与取舍

| 组件 | 选择 | 说明 |
|---|---|---|
| 语言 / 服务 | Python 3.13 + `http.server` | 以标准库为主；15 个路由，不引入 Web 框架 |
| 模型调用 | `urllib.request` | OpenAI 兼容 `/chat/completions`，不重试、不吞错误 |
| 桌面窗口 | pywebview | 唯一运行时第三方依赖；PyInstaller 打成免装 Python 的 exe |
| 界面 | 原生 HTML / CSS / JS | 单文件、无构建、内置 Markdown 渲染器 |
| 并发 / 配置 | threading + contextvars、手写 `.env` | 每轮运行绑定独立工作区；不引入 python-dotenv |
| 测试 | unittest + ruff | 140 条测试、8 个回放用例 |
| 可选解析 | pypdf / python-docx | 缺失时明确报错，不猜测内容 |

### 选型说明

- **不引入 Agent 框架**：循环只做「问模型、执行工具、结果回灌」三件事，框架的抽象层会掩盖步数、预算与错误处理的实际行为。
- **不用 SSE / WebSocket**：单机单用户，500 ms 轮询实现与调试成本更低，刷新恢复无需额外协议。
- **不做 RAG / 向量检索**：52 题、20 家公司、12 个方向预设按需取一份进上下文仍有余量，检索层只增加出错面。
- **不用 Electron / React、不引 python-dotenv**：界面要离线打开且无构建；配置项不到十个，手写读写足够。

每条取舍的完整记录见 `docs/agent/DESIGN.md` §2.6。

### 为什么不直接用通用聊天窗口

| 环节 | 通用聊天窗口 | ArmilGrid |
|---|---|---|
| 岗位要求来源 | 由模型转述，没有原文可核对 | JD 原文落 `inbox/JD.md`，标尺每项 `why` 指向原文；无原文时按离线统计起草并标「参考」 |
| 结论可校验性 | 引文与分数无法核对 | 评语引文逐字匹配原文，匹配不到拒收；总分工具累加；标尺为空不打分；题目未答完不许收场 |
| 产物去向 | 停留在对话里 | 六类产物按固定文件名校验后落盘，工作区隔离，可修改、可归档、可回放 |

这些是代码里的校验，不是提示词里的约定；代价是能力面更窄：库里没有的数据一律回「未记录」。

## 快速开始

### 环境要求

| 场景 | 要求 |
|---|---|
| 使用发行版 | Windows x64，无需安装 Python |
| 从源码运行 | Python 3.13（开发与打包验证版本），`pip install pywebview` |
| 浏览器模式 | 双击 `start.bat`，仅用标准库 |
| 可选依赖 | `pypdf`（PDF 简历）、`python-docx`（Word 简历） |
| 模型 | OpenAI 兼容接口地址、API Key、模型名（真模型仅实测 OpenCode Go / `deepseek-v4.1-flash`） |

### 下载运行

从 [Releases](https://github.com/Duckweed-yhb/ArmilGrid/releases/latest) 下载 `ArmilGrid-0.32.1-win64.zip`，解压任意位置后双击 `ArmilGrid.exe`。首次启动在 exe 同级生成 `.env` 与 `runs\`；不可写位置（如 `Program Files`）自动回退到 `%APPDATA%\ArmilGrid`。

### 模型配置

界面右上角「设置」填写接口地址、API Key、模型名，保存后立即生效；默认指向 DeepSeek 官方接口。

| 服务 | 接口地址 | 网关会话头 | 模型名 |
|---|---|---|---|
| DeepSeek 官方（默认） | `https://api.deepseek.com/v1` | 留空 | `deepseek-chat` |
| OpenCode Go | `https://opencode.ai/inference/go/v1` | `x-opencode-session` | 订阅提供的模型 ID，如 `deepseek-v4.1-flash` |
| 本地 Ollama | `http://127.0.0.1:11434/v1` | 留空 | 本地标签，如 `qwen2.5:14b` |

运行参数：`MAX_STEPS` 1–60、默认 12；`MAX_TOKENS` 4000–2000000、默认 65536，建议按模型上下文窗口填写。

### 从源码运行

```powershell
python -m venv .venv
.\.venv\Scripts\pip install pywebview
copy .env.example .env
# 编辑 .env，填入 LLM_API_KEY
.\start.bat
```

浏览器打开 `http://127.0.0.1:8770`，或直接命令行跑一轮：

```powershell
.\.venv\Scripts\python.exe -m armilgrid "看看我的职业档案里都有什么"
```

核心功能无第三方依赖（HTTP 用 `urllib`、配置用 `os.environ`、服务用 `http.server`）；PDF/Word 解析为可选依赖，未安装时明确返回缺哪个包。

### 打包

```powershell
.\.venv\Scripts\pip install pywebview pyinstaller
.\.venv\Scripts\pyinstaller ArmilGrid.spec
```

产物在 `dist\ArmilGrid\`，整个文件夹可拷贝到未安装 Python 的 Windows 机器使用。

## 使用说明

### 两种会话

| | 对话 | 工作任务 |
|---|---|---|
| 输入 | 一个输入框 | 名字、一句话目标、技术方向或岗位 JD |
| 行为 | 问什么答什么 | 每步推进都往产物落一份 |
| 右栏 | 文件与产物 | 目标面板、文件、产物、草稿 |

工作任务的名字必填、上限 20 字，目标可选；技术方向与岗位 JD 二选一（粘贴 JD 后方向下拉禁用，原文比统计准）。没有 JD 时按方向预设起草并标来源、快照日期与样本量；只填岗位名会被要求补原文或方向，不代编。

### 界面

- 左侧为运行过程（工具、参数、返回按时间排列），右侧为产物与可折叠的目标面板；正文阅读列居中，行宽 760px，收起侧栏后 880px（`Ctrl+\` 或 `?panel=off`）。
- 六套主题（纸白、墨、夜蓝、苔、陶、石墨）与四套字体（黑体、宋体、楷体、仿宋，默认宋体 16px / 1.75）；主题与字体记在浏览器，可用 `?theme=ink` / `?font=kai` 临时预览。
- 界面材质为浅色磨砂玻璃，不支持 `backdrop-filter` 时退回不透明面；Markdown 渲染内置，不引外部库，可离线打开。

### 历史与回放

右上角「会话」列出 `runs/` 下的每次运行，点击重看每步工具、参数与返回；`?session=xxx` 可直接定位会话。`trace.json` 同时保存过程与完整上下文，可续聊。设置写入 `.env` 即时生效，Key 仅回显前后几位；运行中「停止」在下一步开始前结束并保留已完成步骤。

### 命令行

```powershell
.\.venv\Scripts\python.exe -m armilgrid app        # 打开桌面窗口
.\.venv\Scripts\python.exe -m armilgrid serve      # 起本地服务
.\.venv\Scripts\python.exe -m armilgrid "看看我差什么"
.\.venv\Scripts\python.exe -m armilgrid --resume runs\20261216-121218\trace.json "接着算我的差距"
```

`[step N]` 的工具与参数由模型决定，可能先读简历也可能先读 JD，读错可换文件重试，不是写死的流水线。

## 工具与数据

### 工具分类

- **读材料**：`read_docs`、`read_file`、`ls`、`write_file`、`rm`（只能动草稿区）。
- **标尺与评分**：`set_target`（标尺/预设）、`jobs`（方向行情）、`gap`、`radar`、`save`（六类产物）。
- **求职训练与记录**：`quiz`（题库）、`resume`（简历评估）、`mock`（模拟面试）、`company`、`apply`、`funnel`。

新增工具只需在 `armilgrid/tools.py` 写函数、补 schema 并注册进 `REGISTRY`，循环本身不用改。完整参数与返回见 `tools.py` 与 `docs/agent/DESIGN.md`。

### 落盘与校验

- 工作区职责固定：`inbox/` 只读、是唯一事实来源；`work/` 可自由写草稿；`out/` 只有 `save` 能写。
- `profile`：合法 JSON、分值 0–5 整数、id 在标尺内、依据 ≥12 字、1 档以上必须引「」原句；`radar` 按档位重算。
- `report` / `projects` / `course` / `resume` / `portfolio`：固定文件名，并校验最小长度与至少两级标题。
- 简历评估四项分数由工具累加、评语引文必须在原文出现；模拟面试未答完不许收场；标尺为空不打分；缺数据直说。

### 内置数据

| 文件 | 内容 |
|---|---|
| `data/questions.json` | 52 道通用题，带参考答案 |
| `data/companies.json` | 20 家公司公开产品线；`process` 字段一律留空 |
| `data/roles.json` | 12 个技术方向技能统计与参考标尺（77 KB，派生数据） |
| `data/levels.json` | 0–5 六档判据、算数证据、反例与定档规矩 |
| `data/applications.json` | 投递记录模板；真实记录在安装目录 |

### 评分档位与方向口径

- **六档**：0 无证据 / 1 跟着做过 / 2 独立做完 / 3 讲清取舍 / 4 扛过复杂 / 5 定过标准。每档的「算数的证据形态 / 不算数的反例」都在 `data/levels.json`；「只罗列技术栈名词」停在 2，「自封精通」拿不出可核对的东西不给 5。
- **三条最容易踩的规矩**：依据只能是本次会话材料原话或用户明说的原话（后者须标明自述）；两档之间拿不准取低档并写清缺哪条；只给整数，0 与未评不同。
- **雷达不另打分**：按归维词表把每项要求归到六维之一，同维档位平均 ×2 到 0–10；没有要求项落进的维度显示「未覆盖」，不画 0 分。模型自填的 `radar` 被剔除并按档位重算。
- **方向数据**：字节跳动招聘官网 JD 快照（校招快照 2026-08-04，1,714 份；社招快照 2026-07-11/13，去重 10,705 份），`tools/build_roles.py` 按确定性规则派生：语言合并、提及率分档、stage 映射、最多 6 条、校招不足 30 份标 `low_sample`。
- **边界**：只反映字节样本的 JD 提及率，不外推全行业、招聘人数、录取概率或薪资；社招看的是 3–5 年后能力演进，不是应届门槛。代表 JD 链接随数据提供，原始语料不入库。

## 测试与评测

### 回放评测

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\ruff check armilgrid tools tests
.\.venv\Scripts\python.exe -m armilgrid eval          # 8/8 回放；加 --twice 逐字节比对
```

140 条单测覆盖端到端流程、工作区边界、服务端事件、评分门禁等；8 个回放用例把模型回复录死，每次秒级验证「循环、参数解析、工具、预算、落盘」全链路，零成本。回放测的是工程链路，不是模型水平。

### 自检

```powershell
.\.venv\Scripts\python.exe -m armilgrid check
```

离线项（工具齐全、数据可解析、回放、产物目录可写）与真模型项（真跑一轮、最近两轮档位一致，容差 1 档）分开判定。只有最近两轮档位都来自真实模型且在同一套标尺下才可能通过，未跑过或没有有效配置时显示待验。

### 实测记录

- **2026-12-16**：`deepseek-v4.1-flash`（OpenCode Go）在 11 行 Markdown 简历上 5 步收敛；表格版 Word 简历（36 KB）6 步收敛，表格内容被正确读为评分依据。
- **2026-12-18**：v0.32 收紧规则后，同一份 `简历.md`、同一问题两连跑（会话 `20261218-153453` / `20261218-153523`）：六项档位全同（R1=2、R2=0、R3=0、R4=1、R5=0、R6=0），六维雷达一致，缺口合计均为 19；`check` 的真模型项 2/2 通过，输出「每项档位全同」。此前 12-17 收紧前两连跑曾在「团队协作」出现 0 vs 1 档差，引号门禁落地后未再出现。

## 已知限制

- **六档是项目自定判据**：没有与真实面试结果校准；它固定同一份材料的打分口径，不代表分数等于面试通过率，工具能拦结构问题但拦不住判断本身跑偏，报告仍需人工过目。
- **两次一致的口径是「每项档位差 ≤ 1」**：不是报告逐字相同，文字仍会变；12-18 这次实际两连跑档位全同。
- **模型接口**：按 OpenAI 兼容协议可配置，但真模型目前只实测过 OpenCode Go / `deepseek-v4.1-flash`，其余接口未逐一验证。
- **平台**：发行版只打包 Windows x64；源码在 macOS / Linux 上可跑浏览器版但未经验证。可迁移性只验到「全新解压 + 隔离用户目录启动」，真实另一台机器未实测。
- **不做的范围**：扫描件/图片简历 OCR、云端账号与多端同步、RAG/向量检索、公司原题、实时岗位抓取、非研发方向。

## 常见问题

- **保存设置后调用报 400**：OpenCode Go 要同时填会话头 `x-opencode-session` 和订阅提供的模型 ID；其他接口会话头留空。
- **它忘了前面说过的内容**：上下文预算小于模型窗口时会折叠早期步骤；按模型窗口调大 `MAX_TOKENS`，原文仍在 `trace.json` 中。
- **PDF / Word 简历读不出来**：确认装了 `pypdf` / `python-docx`；扫描件或整页图片没有文字层，不在支持范围。
- **装在 Program Files 写不了文件**：应用自动改用 `%APPDATA%\ArmilGrid`，`.env` 与 `runs\` 都在那里。
- **点了停止没有立刻停**：已发出的 HTTP 请求无法中断，本轮在下一步开始前结束，已跑步骤与上下文保留。
- **某项给了 0 分 / 换会话投递记录还在吗**：0 表示本次材料没有该证据，不等于不会；投递记录与模拟面试场次存在安装目录，跨会话共用。

## 单独使用 Skill

把 `skill/` 整个目录放进助手的技能目录，或把 `skill/SKILL.md` 内容贴进对话，然后说「按 ArmilGrid 的流程，帮我看看现在该做什么」。`skill/SKILL.md` 为中文版，`skill/SKILL.en.md` 为英文版，九个模块与命令一一对应。

## 开发约定

- **文档双语**：中文为主文档，每份配 `.en.md`，二三级标题结构由 `tools/check_docs.py` 校验。
- **提交信息**：`<type>(<scope>): <说明>`，英文祈使句、首字母大写、不超过 72 字符、结尾不加句号，由 `tools/check_commits.py` 校验。
- **提交前验证**：unittest、ruff、`check_docs.py` 三项全过再提交。
- **文档地图**：界面视觉规范见 [DESIGN.md](DESIGN.md)；Agent 架构与验收见 [docs/agent/DESIGN.md](docs/agent/DESIGN.md) §2.9；变更见 [CHANGELOG.md](CHANGELOG.md)。

## 许可证

MIT
