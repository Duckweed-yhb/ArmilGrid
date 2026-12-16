# ArmilGrid

> 本地运行的 Windows 桌面 AI 求职辅助应用：以岗位 JD 为标尺评估能力与简历，输出差距报告、补差项目与课程，并提供题库、模拟面试与投递记录。

中文 ｜ [English](README.en.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-0.29.2-blue.svg)](CHANGELOG.md)
[![Last Commit](https://img.shields.io/github/last-commit/Duckweed-yhb/ArmilGrid)](https://github.com/Duckweed-yhb/ArmilGrid)

---

## 项目简介

ArmilGrid 面向准备技术岗实习与校招的学生。输入一份岗位描述和一份简历，应用按岗位要求逐项打分，指出差距，并给出一个能补上差距、可写进简历的项目，项目再拆成 Markdown 课程。数据全部保存在本机，模型接口可替换。

主流程分五步：确定岗位标尺 → 能力打分 → 计算差距 → 生成项目与课程 → 题库与模拟面试。

仓库包含两层，可独立使用：

| 层 | 内容 | 位置 |
|---|---|---|
| Skill | 一份方法论指令，九个模块，可放进任意支持技能目录的 AI 助手 | `skill/` |
| Agent | 把九个模块实现为 15 个工具，加一个自主决定调用顺序的循环与桌面界面 | `armilgrid/` |

工程规模：13 个功能模块、约 3200 行 Python；界面为单文件 HTML（约 2300 行），无构建步骤；单元测试 99 条，回放用例 7 个。运行时第三方依赖只有 `pywebview`，打包后的 exe 不需要安装 Python。

<img src="docs/screenshots/01-task.png" alt="任务视图：左侧工具调用时间线，右侧目标面板、文件与产物" width="900">

任务视图。左侧是工具调用时间线，右侧是本次会话的目标、上传文件与产物。简历由用户上传，应用只能读取工作区内的文件。

## 功能特性

### 岗位标尺与能力评估

- **JD 原文落盘**：新建任务时粘贴的岗位描述先写入 `inbox/JD.md`，标尺的每一项要求都带 `why` 字段指向原文。
- **标尺约束**：2 到 6 项能力，每项 1 到 5 分，id 形如 `R1`，`stage` 只能取「项目」「笔试」「面试」或留空，界面按这一栏分组。
- **硬门槛分离**：学历、每周出勤天数、实习时长不占标尺名额，写入差距报告的「硬条件」。
- **差距计算**：`gap` 按标尺逐项比对档案分值，标尺为空时拒绝计算。
- **能力雷达**：六个固定维度（语言与框架、数据与存储、工程实践、架构与设计、领域知识、软技能），输出 `radar.md`。

### 简历评估

- **多格式读取**：Markdown 与 TXT 直接读；PDF 需要 `pypdf`，DOCX 需要 `python-docx`，Word 表格拍平为 `a | b | c` 后一并读取。
- **四项评分**：项目证据、岗位对齐、结构、表达，各 25 分，总分由工具累加，不采纳模型自报的总分。
- **引文校验**：每条评语必须附简历原文引用，引用在原文中匹配不到即拒收，不落盘。
- **产物**：`out/resume-review.md`，每项包含原文、问题、改写句三段。

### 项目与课程

- 按差距生成项目方案 `projects.md` 与分课课程 `course.md`，均为 Markdown，落盘后可自行修改。
- 另有简历稿 `resume.md` 与作品集 `portfolio.md` 两类产物。

### 题库与模拟面试

- 内置 52 道通用题，含参考答案，按 Python、Agent、LLM、算法、计算机基础分类。
- 模拟面试一次一题，逐题记录作答原话，未答完不允许收场。
- 收场写两处：本场报告进 `out/interview-<时间>.md`，一行摘要进安装目录的 `interviews.json`，跨会话可统计场次与均分。

### 投递与公司信息

- 公司库 20 家，按城市与岗位方向分类，只记录公开产品线；`process` 字段一律留空，查询时返回「未记录」。
- 投递记录跨会话共用，落在安装目录的 `applications.json`，同公司同岗位重复记录为更新。
- `funnel` 输出各状态的数量与占比。

### 会话与工作区

- 两种会话：对话（问答）与工作任务（带名字、目标、标尺与产物列表）。
- 一次会话一个工作区：`inbox` 只读、`work` 草稿、`out` 产物、`data` 标尺副本，越界路径一律拒绝。
- 每轮运行落一份 `trace.json`，同时保存 `steps`（过程）与 `messages`（上下文），支持回放与续聊。

## 系统架构

![架构图](docs/architecture.svg)

### 运行链路

1. 桌面窗口（pywebview）加载单页界面，界面通过 HTTP 访问本机 `http.server`，13 个路由，500 ms 轮询，不使用 SSE 或 WebSocket。
2. 服务端为一次请求创建会话工作区，启动一轮循环。
3. `loop.py` 每步依次完成：读配置、组装上下文（超预算时从旧到新折叠）、调用模型、执行模型要求的工具、把结果写回上下文；默认最多 12 步，可配 1 到 60。
4. 工具读写限定在本次会话目录内，外部请求只有一个 OpenAI 兼容接口。
5. 过程与上下文写入 `runs/<时间戳>/trace.json`。

下一步调用哪个工具由模型决定。循环只负责三件事：步数上限、每步留痕、错误回灌而不是丢弃。

### 目录结构

```
armilgrid/
  __main__.py   命令行入口：跑一轮 / --resume 续聊 / serve / eval / check
  loop.py       主循环：问模型 → 执行工具 → 结果回灌 → 再问
  budget.py     上下文预算：单条截断 + 从旧到新折叠 + 首尾保留
  tools.py      15 个工具的函数、schema 与注册表
  workspace.py  会话工作区：inbox / work / out / data 与越界判定
  server.py     本地服务：会话、上传、运行、设置、停止、历史
  llm.py        一次 HTTP 调用，不重试，不吞错误
  trace.py      一次运行一个 JSON：过程 + 上下文
  check.py      自检：离线项与真模型项分开判定
  evals.py      回放用例：比对工具序列、产物与确定性
  config.py     环境变量与 .env 读写
  paths.py      路径解析：打包后落在可写目录，开发时为仓库根
  desktop.py    桌面窗口：选空闲端口、起服务、指向窗口
  web/
    index.html  界面，原生 JS，无构建
start.bat       双击启动：起服务并打开浏览器
ArmilGrid.spec  PyInstaller 打包配置，产物在 dist/ArmilGrid/
evals/cases/    7 个固定任务，各带录好的模型回复与断言
data/                默认标尺与库，每次新会话复制一份
  target.json        岗位能力标尺（六项，每项 0-5 分）
  questions.json     题库：52 道，带参考答案
  companies.json     公司库：20 家，面经与流程留空
  applications.json  投递记录模板；真实记录在安装目录
  interviews.json    模拟面试场次；同样在安装目录，首场结束后生成
runs/                会话目录，每次一个：
  <时间戳>/meta.json   会话类型、名称与目标
  <时间戳>/inbox/      用户上传的材料
  <时间戳>/work/       草稿区：中间稿、样本、多文件方案
  <时间戳>/out/        本次会话的产物
  <时间戳>/data/       本次会话的标尺副本
  <时间戳>/trace.json  过程 + 上下文
skill/               方法论：九个模块的指令与配套材料
  SKILL.md
  references/        评分口径与数据纪律
  templates/         项目与课程的起点骨架
  examples/          完整对话示例
docs/agent/          设计方案（§2.6 技术栈定稿）、验收标准（§2.9）与路线图
tests/               99 条测试：端到端流程、边界与服务端事件收集
```

验收标准见 `docs/agent/DESIGN.md` §2.9，共五条。

## 技术栈

| 组件 | 选择 | 说明 |
|---|---|---|
| 语言 | Python 3.13 | 以标准库为主 |
| HTTP 服务 | `http.server` | 13 个路由，不引入 Web 框架 |
| 模型调用 | `urllib.request` | OpenAI 兼容 `/chat/completions`，不重试、不吞错误 |
| 桌面窗口 | pywebview | 唯一的运行时第三方依赖 |
| 界面 | 原生 HTML / CSS / JS | 单文件，无构建，Markdown 渲染器内置 |
| 配置 | 手写 `.env` 读写 | 不引入 python-dotenv |
| 并发 | threading + contextvars | 每轮运行绑定一个工作区上下文 |
| 打包 | PyInstaller | 产物在 `dist/ArmilGrid/` |
| 测试 | unittest + ruff | 99 条测试，7 个回放用例 |
| 可选解析 | pypdf / python-docx | 缺失时明确报错，不猜测内容 |

### 选型说明

- **不引入 Agent 框架**：本项目的循环只做「问模型、执行工具、结果回灌」三件事，百行以内可以覆盖；框架的抽象层会掩盖步数、预算与错误处理的实际行为。
- **不用 SSE 或 WebSocket**：单机单用户，500 ms 轮询的实现与调试成本更低，刷新恢复不需要额外协议。
- **不做 RAG 与向量检索**：题库 52 条、公司 20 家，全量进上下文仍有余量，检索层在这个规模下只增加出错面。
- **不用 Electron 或 React**：界面要能离线打开、无构建步骤，单文件 HTML 已满足需求，打包体积与启动时间也更可控。
- **不引入 python-dotenv**：配置项不到十个，手写读写四十行以内。

每条取舍的完整记录见 `docs/agent/DESIGN.md` §2.6，逐行写明否掉了哪个方案、原因是什么。

### 为什么不直接用通用聊天窗口

同样的材料贴进通用聊天窗口也能得到建议。差别不在模型，而在三处约束：

| 环节 | 通用聊天窗口 | ArmilGrid |
|---|---|---|
| 岗位要求的来源 | 由模型转述，没有原文可核对 | JD 原文落 `inbox/JD.md`，标尺每项带 `why` 指向原文；只给岗位名时会索要原文，不自行编造要求 |
| 结论的可校验性 | 引文与分数无法核对 | 简历评语的引文逐字匹配原文，匹配不到拒收；总分由工具累加；标尺为空不打分；题目未答完不许收场 |
| 产物的去向 | 停留在对话里，复制出来后自行归档 | 六类产物按固定文件名校验后落盘，会话工作区隔离，可修改、可归档、可回放 |

这三处都是代码里的校验，不是提示词里的约定。代价是能力面更窄：库里没有的数据一律回「未记录」。

## 快速开始

### 环境要求

| 场景 | 要求 |
|---|---|
| 使用发行版 | Windows x64，无需安装 Python |
| 从源码运行 | Python 3.13（开发与打包验证版本），`pip install pywebview` |
| 浏览器模式 | 同上，双击 `start.bat`，仅用标准库 |
| 可选依赖 | `pypdf`（PDF 简历）、`python-docx`（Word 简历） |
| 模型 | 任意 OpenAI 兼容接口的地址、API Key 与模型名 |

### 下载运行

从 [Releases](https://github.com/Duckweed-yhb/ArmilGrid/releases/latest) 下载 `ArmilGrid-0.29.2-win64.zip`，解压到任意位置，双击 `ArmilGrid.exe`。

首次启动会在 exe 同级目录生成 `.env` 与 `runs\`。安装在 `Program Files` 等无写权限的位置时，自动改用 `%APPDATA%\ArmilGrid`。

### 模型配置

在界面右上角「设置」中填写接口地址、API Key、模型名，保存后立即生效，无需重启。默认配置指向 DeepSeek 官方接口，可替换为任意 OpenAI 兼容接口。

| 服务 | 接口地址 | 网关会话头 | 模型名 |
|---|---|---|---|
| DeepSeek 官方（默认） | `https://api.deepseek.com/v1` | 留空 | `deepseek-chat` |
| OpenCode Go | `https://opencode.ai/inference/go/v1` | `x-opencode-session` | 订阅提供的模型 ID，如 `deepseek-v4.1-flash` |
| 本地 Ollama | `http://127.0.0.1:11434/v1` | 留空 | 本地标签，如 `qwen2.5:14b` |

两项运行参数：

- **步数上限**（`MAX_STEPS`）：1 到 60，默认 12。
- **上下文预算**（`MAX_TOKENS`）：4000 到 2000000，默认 65536，按模型上下文窗口填写，64k 窗口填 64000，128k 填 128000。小于窗口会导致早期步骤提前折叠，表现为「忘了前面说过什么」；大于窗口不会报错，由上游截断。

### 从源码运行

```powershell
python -m venv .venv
.\.venv\Scripts\pip install pywebview
copy .env.example .env
# 编辑 .env，填入 LLM_API_KEY
```

随后双击 `start.bat`，浏览器打开 `http://127.0.0.1:8770`；或直接命令行跑一轮：

```powershell
.\.venv\Scripts\python.exe -m armilgrid "看看我的职业档案里都有什么"
```

核心功能没有第三方依赖：HTTP 用 `urllib`，配置用 `os.environ`，服务用 `http.server`。PDF 与 Word 解析是可选装的两项，未安装时对应格式会明确返回「本机未安装 pypdf / python-docx，无法读取」，不猜测内容。扫描件（无文字层的 PDF）与整页图片的 DOCX 需要 OCR，不在支持范围内。

### 打包

```powershell
.\.venv\Scripts\pip install pywebview pyinstaller
.\.venv\Scripts\pyinstaller ArmilGrid.spec
```

产物在 `dist\ArmilGrid\`，整个文件夹可拷贝到未安装 Python 的机器上运行。

## 使用说明

首次打开没有会话，正文区给出起手说明与两个入口：新建任务、直接提问。侧栏此时为空，上传文件与生成产物后在此列出。

### 两种会话

左上角「＋ 新建」提供两种会话：

| | 对话 | 工作任务 |
|---|---|---|
| 输入 | 一个输入框 | 名字、一句话目标、岗位 JD |
| 行为 | 问什么答什么 | 每步推进都往产物落一份 |
| 右栏 | 文件与产物 | 目标面板、文件、产物、草稿 |

<img src="docs/screenshots/04-new.png" alt="新建下拉：对话与工作任务" width="900">

任务的名字必填，上限 20 字，一句话目标可选。名字用于会话列表标识，目标用于判断任务是否完成，两者之后都可修改。名字只在列表和侧栏标题里露一行，越短越好；没起名就用第一句提问自动命名，按标点取第一小句、上限 12 字，取不到小句才硬截并加省略号。

第三栏是岗位 JD，可整段粘贴。粘贴后应用先写入 `inbox/JD.md`，再逐条对照原文确定标尺；右栏目标下方会显示「公司 · 城市 · 类型」，标明这份标尺的来源。只填岗位名、没有原文时，应用会索要原文，不代为编造要求。

<img src="docs/screenshots/05-jd.png" alt="新建任务：粘贴 JD 后标尺照原文确定，右栏显示来源" width="900">

<img src="docs/screenshots/02-chat.png" alt="对话视图：右栏只有文件与产物" width="900">

对话不挂标尺，问「Python 先补哪块」直接作答；同一句在任务里会先按岗位打分，再据此选择。任务内可连续追问，第二轮携带上一轮的完整上下文。实测第一轮读简历算出缺口 15，第二轮只问「那先补哪一项」，未重读简历，直接按 15 给项目。

### 界面

左栏是运行过程：每个工具、传入参数、返回结果按时间排列。右栏是本次会话的产出，顶部为会话名与文件、产物计数，任务另有可折叠的目标面板，展开后按项目、笔试分组显示剩余差距。正文阅读列居中，行宽 760px，输入栏与它对齐。

- **文件**：上传的简历、笔记、JD，拖入对话区或点输入框左侧回形针，行尾 × 移除。
- **产物**：应用写出的 `career-profile.md`、`profile.json`、`radar.md` 等，点击切换。
- **侧栏**：顶栏「收起侧栏」或 `Ctrl+\` 收起右栏，正文占满窗口，行宽放到 880px；开合记在浏览器，`?panel=off` 临时预览。
- **材质**：壁纸给颜色，顶栏与侧栏是半透明玻璃，正文托成一张浮起的厚材质卡；弹窗、会话抽屉与下拉菜单走背景模糊。环境不支持 `backdrop-filter` 时退回不透明面。
- **主题**：六套（纸白、墨、夜蓝、苔、陶、石墨），选择记在浏览器；`?theme=ink` 临时预览，不覆盖已选。
- **字体**：四套（黑体、宋体、楷体、仿宋），在主题面板底部切换，默认宋体；`?font=kai` 临时预览。正文 16px、行距 1.75，衬线字体下的强调改用黑体，避免浏览器合成粗体发糊。等宽字体只用于工具参数、JSON 与代码块。

<img src="docs/screenshots/06-wide.png" alt="收起侧栏：正文占满窗口，阅读列居中放宽" width="900">

模型输出 Markdown，界面内置渲染器排版标题、列表、表格与代码块，不引外部库，以保证页面可离线打开。工具参数中的长正文单独成卡片，超过一屏折叠。

### 历史与回放

右上角「会话」列出 `runs/` 下的每次运行，点击可重看每一步的工具、参数与返回。一次运行一个 JSON，`steps` 记录过程，`messages` 记录完整上下文，两者同时保存，因此既能复盘也能续聊。

<img src="docs/screenshots/03-sessions.png" alt="会话列表：区分对话与任务，带标题、目标与步数" width="900">

页面地址带 `?session=xxx` 可回到指定会话，id 存在浏览器，刷新不丢。右上角「设置」修改接口、Key、模型、会话头、步数与预算，写入 `.env` 即时生效，Key 只回显前六位与后四位。运行中「发送」变为「停止」，按下后本轮在下一步开始前结束，已跑的步骤与上下文保留。

### 命令行

```powershell
.\.venv\Scripts\python.exe -m armilgrid app          # 打开桌面窗口
.\.venv\Scripts\python.exe -m armilgrid serve        # 起服务，用浏览器访问
.\.venv\Scripts\python.exe -m armilgrid "看看我差什么"  # 跑一轮，只输出文字
.\.venv\Scripts\python.exe -m armilgrid --resume runs\20261216-121218\trace.json "接着算我的差距"
```

一轮运行的输出形如：

```
[step 1] read_docs({})
[step 2] read_file({'path': '简历.docx'})
[step 3] save({'target': 'profile', 'content': '{"skills": [...], "radar": {...}}'})
[step 4] gap({})
[step 5] save({'target': 'report', 'content': '# 现状 · 目标 · 差距...'})
[trace] runs\20261216-124313\trace.json
```

`[step N]` 的工具与参数由模型决定，可能先读简历也可能先读 JD，读错会换文件重试，不是写死的流水线。

## 工具清单

| 工具 | 参数 | 作用 |
|---|---|---|
| `set_target` | `role, requirements, source?, posting?` | 确定岗位标尺：2 到 6 项能力，每项 1 到 5 分；给了 JD 就一并存摘要，标明标尺来源 |
| `read_docs` | `path?` | 列出上传目录的文件；给了 path 只看其中一个 |
| `read_file` | `path, offset?, limit?` | 分页读文件，PDF 与 Word 读出文字，草稿也可读回 |
| `ls` | `path?` | 同时查看上传、草稿、产物三个区域 |
| `write_file` | `path, content` | 写入草稿区，自动创建父目录，改稿即覆盖 |
| `rm` | `path` | 删除草稿或空草稿目录，上传文件与产物不可删 |
| `gap` | 无 | 按标尺逐项比对档案分值 |
| `radar` | 无 | 六维能力条形图，落 `radar.md` |
| `quiz` | `action?, topic?, count?, qid?` | 题库抽题与揭晓答案 |
| `resume` | `action, path?, role?, review?` | 简历评估：四项各 25 分，评语挂原文，落 `resume-review.md` |
| `mock` | `action, topic?, count?, qid?, answer?, report?, score?` | 模拟面试：出题、记作答、收场出报告，落 `interview-<时间>.md` |
| `company` | `name?` | 查询公司库中的招聘方向 |
| `apply` | `company, role, status?, date?, note?` | 记录投递，同公司同岗位为更新 |
| `funnel` | 无 | 投递记录各级数量与占比 |
| `save` | `target, content, out_dir?` | 六类产物落盘 |

### 落盘与校验规则

`save` 的六个目标各自对应固定文件名与最小校验，路径写死在 `tools.py`，不作为参数开放：

| target | 文件 | 校验 |
|---|---|---|
| `profile` | `profile.json` | 合法 JSON，分值为 0-5 整数，id 必须在标尺内，雷达六维齐全 |
| `report` | `career-profile.md` | 不少于 80 字符，至少两级标题 |
| `projects` | `projects.md` | 不少于 150 字符，至少两级标题 |
| `course` | `course.md` | 不少于 150 字符，至少两级标题 |
| `resume` | `resume.md` | 不少于 150 字符，至少两级标题 |
| `portfolio` | `portfolio.md` | 不少于 80 字符，至少两级标题 |

三条通用约束：

1. **参数从简**：`gap` 与 `save` 不开放路径参数，减少模型填错的机会；宁可多一个工具，也不给一个工具加五个参数。
2. **先校验后落盘**：简历引文不在原文中即拒收，总分由工具累加，题目未答完不许收场，标尺为空不打分。
3. **缺数据即声明缺失**：公司流程字段全空，题库为空时直说，不用模板填充。

工作区的三个区域职责固定：`inbox/` 只读，是唯一事实来源；`work/` 是草稿区，可自由建目录与改稿；`out/` 只有 `save` 能写，对应界面的产物栏。中间稿留在 `work`，避免产物列表混入半成品。

### 扩展工具

在 `armilgrid/tools.py` 中新增一个函数、补一段 schema、注册进 `REGISTRY` 即可，循环本身不需要改动。

## 内置数据

`data/` 下三份 JSON，安装后即有内容：

| 文件 | 内容 | 现状 |
|---|---|---|
| `questions.json` | 面试与笔试题，每题带参考答案 | 52 道：Python 12、Agent 14、LLM 10、算法 8、计算机基础 8 |
| `companies.json` | 做 LLM / Agent 的公司，按城市与岗位方向分类 | 20 家，只写公开产品线，不写面经与流程 |
| `applications.json` | 投递记录模板 | 空，真实记录不在此处 |

题目均为通用题。公司库的 `process` 字段一律留空：招聘流程随年份与部门变化，公开信息中没有稳定版本，查询时返回：

```
流程：未记录（投递前以官网校招页为准）
```

投递记录不放在会话里。标尺是「这个岗位要什么」，一个会话一份，同时投两个方向互不干扰；投递记录是「已经投了哪些」，跨会话是同一份事实，因此落在安装目录的 `applications.json`（从源码运行时为仓库根）。记录为空时 `funnel` 会提示用 `apply` 记录：

```
已记录：字节跳动｜Agent 应用开发实习生｜applied（2026-12-16）
共 1 条：applied 1
```

## 测试与评测

单元测试 99 条，覆盖端到端流程、工作区边界与服务端事件收集：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\ruff check armilgrid tools tests
```

### 回放评测

改一句提示词或动一个工具参数，不跑一遍无法确认是否破坏行为；跑真模型则有成本、有等待，也分不清失败来自代码还是模型波动。

`evals/cases/` 下 7 个用例把模型回复录死，其余全链路（循环、参数解析、工具、预算、落盘）每次秒级跑完，零成本：

```powershell
.\.venv\Scripts\python.exe -m armilgrid eval
```

```
[通过] 01-read-gap.json  读档案 → 打分 → 算差距
        工具：read_docs → save → gap
...
7 / 7 通过
```

加 `--twice` 会把同一用例跑两遍并逐字节比对产物。这里测的是工程链路，不是模型水平：假模型只回放录好的回复。

### 自检

```powershell
.\.venv\Scripts\python.exe -m armilgrid check
```

两类判定分开，不混用：

| 类别 | 内容 | 现状 |
|---|---|---|
| 离线可验 | 工具齐全、数据可解析、回放通过、产物目录可写 | 全部通过 |
| 需真模型 | 真跑一轮、两次结论一致 | 真跑一轮已通过（会话 `20261216-124313`），两次一致待验 |

未跑过的项目标记为待验，不计入通过。

## 实测记录

2026-12-16，`deepseek-v4.1-flash` 经 OpenCode Go，会话 `20261216-121218`，inbox 内一份 11 行简历：

```text
[1] read_docs({})            1 个文件
[2] read_file("简历.md")      11 行
[3] save(profile)            六项 + 雷达，一次通过
[4] gap({})                  缺口 15
[5] save(report)             差距报告
```

五步收敛，全程未出现绝对路径。同一句话在空 inbox 中提问，未调用任何工具，直接索要材料。

换成表格排版的 Word 简历（`简历.docx`，36 KB），会话 `20261216-124313`：

```text
[1] read_docs({})            1 个文件（Word）
[2] read_file("简历.docx")    段落 + 表格拍平为 a | b | c
[3] save(profile)
[4] gap({})
[5] save(report)
[6] radar({})
```

表格中的「抓取脚本 600 行 Python」成为 R1 的评分依据，「课设 85 分」成为 R6 的依据，表格内容未丢失。

此前两个版本各出现过一次失败：一次六步都在猜盘符，一次十二步内三次落盘格式错误。两次的修法相同，把模型必须知道的信息前置到 system 提示或工具描述中。

## 已知限制

| 不做 | 原因 |
|---|---|
| OCR | 扫描件与整页图片的简历读不了。接入识别服务会把可离线运行的桌面应用变成必须联网的应用 |
| 云端账号与多端同步 | 数据只在本机，拷走 `runs/` 即为备份。服务端要处理登录、存储与权限，与「装上就能用」冲突 |
| RAG 与向量检索 | 52 道题、20 家公司全量进上下文仍有余量，检索层在此规模下只增加出错面 |
| 「某公司原题」 | 52 道均为通用题，声称原题的题库次年即失准 |
| 判断结论对错 | 工具能拦结构问题（引文编造、分数越界、题目未答完），拦不住判断本身跑偏，报告仍需人工过目 |

发行版只打包 Windows x64。源码在 macOS 与 Linux 上可运行浏览器版，但未经验证，不列入支持范围。

## 常见问题

**保存设置后调用报 400。** 走 OpenCode Go 时，网关会话头与模型名缺一不可：会话头填 `x-opencode-session`，模型名必须是订阅提供的 ID。其他接口把会话头留空。

**它忘了前面说过的内容。** 上下文预算小于模型窗口，早期步骤被折叠。原文仍在 `trace.json` 里，但模型看不到。按模型窗口调大 `MAX_TOKENS`。

**PDF 或 Word 简历读不出来。** 先确认装了 `pypdf` 或 `python-docx`。若文件是扫描件或整页图片，没有文字层，需要 OCR，本应用不支持。

**装在 `Program Files` 后无法写文件。** 应用检测到目录不可写时会自动改用 `%APPDATA%\ArmilGrid`，`.env` 与 `runs\` 都在那里。

**点了停止没有立刻停。** 已发出的 HTTP 请求无法中断，本轮在下一步开始前结束，最多多等一次模型调用的时间。已跑步骤与上下文保留，可继续追问。

**换个会话，投递记录还在吗。** 在。投递记录与模拟面试场次存在安装目录，跨会话共用；岗位标尺是会话级的，每个会话一份。

**查不到某公司的面试流程。** 公司库的 `process` 字段一律留空，返回「未记录」，投递前以官网校招页为准。

## 单独使用 Skill

1. 克隆仓库或下载解压：

   ```bash
   git clone https://github.com/Duckweed-yhb/ArmilGrid.git
   ```

2. 把 `skill/` 整个目录放进助手的技能目录，或将 `skill/SKILL.md` 的内容贴进对话。

3. 说明「按 ArmilGrid 的流程，帮我看看现在该做什么」。

`skill/SKILL.md` 为中文版，`skill/SKILL.en.md` 为英文版，九个模块与命令一一对应。

## 开发约定

- **文档双语**：中文为主文档，每份配 `.en.md`，二三级标题结构必须一致，由 `tools/check_docs.py` 校验。
- **提交信息**：`<type>(<scope>): <说明>`，英文祈使句、首字母大写、不超过 72 字符、结尾不加句号，由 `tools/check_commits.py` 校验。
- **提交前验证**：unittest、ruff、`check_docs.py` 三项全过再提交。
- **验收与路线**：验收标准见 `docs/agent/DESIGN.md` §2.9，技术栈定稿见 §2.6，变更记录见 `CHANGELOG.md`。

## 许可证

MIT