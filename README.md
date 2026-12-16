# ArmilGrid

> 装在 Windows 上的职业教练：定下岗位标尺，算出技能差距，用一个项目把差距补上。

中文 ｜ [English](README.en.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-0.27.0-blue.svg)](CHANGELOG.md)
[![Last Commit](https://img.shields.io/github/last-commit/Duckweed-yhb/ArmilGrid)](https://github.com/Duckweed-yhb/ArmilGrid)

---

## 这是什么

给它一个目标岗位和一份简历，它按岗位要求逐条打分，指出差在哪，再给一个能补这条缺口、也拿得出手的项目。项目拆成 Markdown 课程，跟着做就是学。

五步：锁岗位、打分、找缺口、出项目、练面试。

仓库里装了两层东西：

| 层 | 是什么 | 在哪 |
|---|---|---|
| Skill | 一份指令，九个模块。贴进任何 AI 助手，它按同一套流程带你走 | `skill/` |
| Agent | 把九个模块做成十五把工具，加一个自己决定下一步调什么的循环，套上界面 | `armilgrid/` |

十五把工具写在 13 个模块里，约 3000 行 Python；界面是一个 HTML 文件，没有构建步骤；测试 99 条。运行时只有 `pywebview` 一个第三方包，打包成 exe 后连 Python 都不用装。

<img src="docs/screenshots/01-task.png" alt="任务视图：左边是工具调用过程，右边是目标面板、文件和产物" width="900">

左边是它调工具的过程，右边是这一趟的目标、文件和产物。简历由用户自己上传，它只读得到工作区里的东西。

## 怎么搭的

```text
单页界面（原生 JS，无构建）
   │  HTTP + 轮询，只走本机
本地服务 server.py（http.server：起一轮、上传、停止、历史）
   │
循环 loop.py ── 问模型 ──▶ 任何 OpenAI 兼容接口
   │              ▲
   │              └─ 工具结果塞回 messages，再问一遍
   └─ tools.py 十五把工具 ──▶ 会话工作区 inbox / work / out
```

一次请求走五件事：读配置、拼上下文（超预算就从旧到新折叠）、问模型、执行它要的工具、把结果写回上下文。循环不知道下一步该干什么，那是模型的判断；循环只保证每一步有上限、有记录、出错能回灌。

- **服务在本地**：没有账号，也没有多端，窗口关掉服务就停。
- **一轮一个 trace**：`runs/<时间>/trace.json` 里同时存 `steps`（人看的过程）和 `messages`（模型看的上下文）。只存过程能复盘不能续聊，只存上下文看得见字看不出为什么。
- **工作区分三块**：`inbox` 只读，是你给的事实；`work` 是它的草稿；`out` 只有 `save` 能写。中间稿不混进产物，界面那栏才不会一半是半成品。

### 目录

```
armilgrid/
  __main__.py   命令行入口：跑一轮 / --resume 续聊 / serve / eval / check
  loop.py       while 循环：问模型 → 执行工具 → 结果塞回去 → 再问
  budget.py     上下文预算：单条截断 + 从旧到新折叠 + 头和尾不动
  tools.py      十五把工具的函数 + schema
  workspace.py  一次会话一个工作区：inbox / work / out / data，以及越界判定
  server.py     本地服务：会话、上传、起一轮、设置、停止、历史
  llm.py        一次 HTTP，不重试，不吞错误
  trace.py      一次运行落一个 JSON：过程 + 上下文
  check.py      自检：离线项打勾，真模型项按 runs/ 里的实据判断
  evals.py      回放跑 case，比对工具序列、产物、确定性
  config.py     环境变量
  paths.py      东西放在哪：装了 exe 会换到能写的地方，开发时还是仓库根
  desktop.py    桌面窗口：找一个空端口，起服务，把窗口指过去
  web/
    index.html  界面，原生 JS，无构建
start.bat       双击启动：起服务 + 开浏览器
ArmilGrid.spec  PyInstaller 打包配置，产物在 dist/ArmilGrid/
evals/cases/    七个固定任务集，每个带录好的模型回复与断言
data/                默认标尺与库，每次开新会话复制一份进去
  target.json        目标岗位的能力标尺（六项，每项 0-5 分）
  questions.json     题库：52 道，带参考答案
  companies.json     公司库：20 家，面经与流程留空
  applications.json  投递记录的模板；真记录在安装目录（开发时是仓库根）
  interviews.json    模拟面试的场次；同样在安装目录，首场跑完才生成
runs/                会话。每次一个目录：
  <时间戳>/meta.json   这是对话还是任务、叫什么、要达成什么
  <时间戳>/inbox/      用户上传的材料
  <时间戳>/work/       它的草稿区：中间稿、样本、多文件方案
  <时间戳>/out/        这次会话的产物
  <时间戳>/data/       这次会话的标尺副本
  <时间戳>/trace.json  全过程 + 上下文
skill/               配方：九大模块的指令与配套材料
  SKILL.md
  references/        评分口径与数据纪律
  templates/         项目与课程的起点骨架
  examples/          完整对话示例
docs/agent/          设计方案（§2.6 技术栈定稿）、验收标准（§2.9）、路线图
tests/               99 条测试，含端到端流程、边界与服务端事件收集
```

验收标准在 `docs/agent/DESIGN.md` §2.9，五条，缺一条不算做完。技术栈每一行都记了否掉了谁、为什么，见 §2.6。

## 装起来用

**[下载最新版](https://github.com/Duckweed-yhb/ArmilGrid/releases/latest)** 的 `ArmilGrid-0.27.0-win64.zip`，解压到任意位置，双击 `ArmilGrid.exe`。不用装 Python，不用开终端。

第一次打开会在 exe 旁边生成 `.env` 和 `runs\`。点右上「设置」填接口地址、API Key、模型名，保存就生效。默认指向 OpenCode Go 的网关，换成任何兼容 OpenAI 的接口都能用。

| | 接口地址 | 网关会话头 | 模型名 |
|---|---|---|---|
| OpenCode Go | `https://opencode.ai/inference/go/v1` | `x-opencode-session` | 订阅里给的那个，如 `deepseek-v4.1-flash` |
| DeepSeek 官方 | `https://api.deepseek.com/v1` | 留空 | `deepseek-chat` |
| 本地 Ollama | `http://127.0.0.1:11434/v1` | 留空 | `qwen2.5:14b` 这类本地标签 |

走 OpenCode Go 时这两个字段缺一个就 400：会话头少了自己补，模型名填错网关会报模型不存在。

**上下文预算**按模型窗口填。64k 窗口填 64000，128k 填 128000。填小了，跑到半路早期步骤会被折叠（原文留在 trace 里，模型看不见），表现是它忘了前面说过什么；填得比窗口大不报错，上游自己截断，等于白填。默认 65536。

装在 `Program Files` 这种没写权限的地方也能跑：写不进去就自动改用 `%APPDATA%\ArmilGrid`。

### 自己打包

```powershell
.\.venv\Scripts\pip install pywebview pyinstaller
.\.venv\Scripts\pyinstaller ArmilGrid.spec
```

产物在 `dist\ArmilGrid\`，整个文件夹拷到没装 Python 的机器上也能开。只想看源码就双击 `start.bat`，浏览器会打开 `http://127.0.0.1:8770`。

### 从源码跑

```powershell
python -m venv .venv
copy .env.example .env
# 打开 .env，填 LLM_API_KEY（任何 OpenAI 兼容接口都行）
```

然后双击 `start.bat`，或者：

```powershell
.\.venv\Scripts\python.exe -m armilgrid "看看我的职业档案里都有什么"
```

没有第三方依赖：HTTP 用 `urllib`，配置用 `os.environ`，界面用 `http.server`，核心功能 `pip install` 是空的。

只有两样可选：PDF 简历（`pip install pypdf`）和 Word 简历（`pip install python-docx`）。装了就能直接读文字，不装整个项目照样跑，对应格式会明确回一句「这台机器没装 pypdf / python-docx，读不了」，不瞎猜内容。Word 会把表格拍平成 `a | b | c`，很多简历用表格排版，只读段落等于只看一半。扫描件（没有文字层的 PDF）和整页图片的 docx 读不了，那要 OCR，不在这个项目范围内。

## 界面

左栏是它干活的过程：每把工具、传了什么参数、返回什么，按时间排下来。右栏是这一趟的产出。

最上面是会话名，任务用你起的名字，对话显示「对话」，后面跟着文件数和产物数。任务在下面多一块**目标**：岗位要哪几项能力、各要几分、你现在几分、下一步该补哪条，可以折叠。展开后按项目、笔试分组，各写着还差多少。

**文件**是你给的：简历、笔记、JD 拖进对话区，或者点输入框左边的回形针。它只读得到这里，传错点行尾的 × 拿走。

**产物**是它写出来的：`career-profile.md`、`profile.json`、`radar.md`，点开切换。

主题有六套：纸白、墨、夜蓝、苔、陶、石墨。选完记在浏览器里，下次进来还是这套；`?theme=ink` 可以临时看一套，不覆盖已选的。

字体四套：黑体、宋体、楷体、仿宋，在主题面板底部那排里换，同样记着；`?font=kai` 临时看一套。默认宋体——正文和你读的报告都是它，等宽只留给工具参数、JSON 和代码块。

没有 Electron、React、npm。一个标准库的 `http.server` 加一个 HTML 文件。

克隆源码之后，命令行也能用：

```powershell
.\.venv\Scripts\python.exe -m armilgrid app          # 开桌面窗口
.\.venv\Scripts\python.exe -m armilgrid serve        # 起服务，浏览器打开
.\.venv\Scripts\python.exe -m armilgrid "看看我差什么"  # 跑一轮，只输出文字
```

页面地址带上 `?session=xxx` 能回到那个会话，id 存在浏览器里，刷新不丢。

### 两种会话

左上「＋ 新建」里是两条路：

| | 对话 | 工作任务 |
|---|---|---|
| 有什么 | 一个输入框 | 名字、一句话目标、岗位标尺、产物列表 |
| 它怎么答 | 问什么答什么，说完就算完 | 每推进一步都往产物里落一份 |
| 右栏 | 文件与产物 | 目标面板 + 文件 + 产物 + 草稿 |

<img src="docs/screenshots/04-new.png" alt="左上「＋ 新建」下拉：对话与工作任务，各一句说明" width="900">

任务要填名字（必填）和一句话目标（可填）。名字是它在列表里的身份，目标是它判断做没做完的依据，之后都能改。

弹窗第三栏是**岗位 JD**，可以整段粘进来。粘了的，它先落成 `inbox/JD.md`，再逐条抄原文定标尺；右栏目标下面会多一行「公司 · 城市 · 类型」，告诉你这份标尺是从哪份岗位描述来的。只写个岗位名、没有原文的，它不会替你把要求编出来，会问你要。

<img src="docs/screenshots/05-jd.png" alt="新建任务：粘一份 JD，标尺照原文来；右栏能看出这份标尺的出处" width="900">

标尺只放能靠练补上的能力。JD 里的学历、每周出勤天数、实习月数这类硬门槛不占名额，写进差距报告的「硬条件」。

<img src="docs/screenshots/02-chat.png" alt="对话：问一句答一句，右栏只有文件和产物" width="900">

对话不挂标尺。问「Python 先补哪块」，它直接答。任务里问同一句，它先按你的岗位打分，再据此挑。

同一个任务可以一直往下做，第二轮带着上一轮的完整上下文：问过什么、调过哪些工具、拿到什么结果。实测第一轮读完简历算出缺口 15，第二轮只问「那先补哪一项」，它没有重读简历，直接按 15 给项目。

刷新页面回到这次会话，之前的内容按轮次摆好，停在最后一句上。点「会话」翻旧的，每条标着对话还是任务。

<img src="docs/screenshots/03-sessions.png" alt="会话列表：每条标着对话还是任务，带标题、目标与步数" width="900">

模型写 Markdown，界面排出来：标题、列表、表格、代码块照常显示，不用对着 `#` 和 `|` 读。工具参数里的长正文单独成卡片，超过一屏折起来。渲染器写在页面里，不引外部库，因为这个页面要能离线打开。

### 设置和停止

右上「设置」改接口、key、模型、会话头、步数、预算，写进 `.env`，保存立刻生效，不用重启。key 只回显前六位和后四位，要改才填。

跑着的时候「发送」变「停止」。按下去，这一轮在下一步开始前停，跑过的步骤和上下文都留着，接着说能接上。已经发出去的 HTTP 请求停不了，最多少等一次模型调用的时间。

### 历史与回放

右上「历史」列出 `runs/` 下每一次运行，点一条重看：第几步、调了什么、返回什么。

一次运行存一个 JSON，里面两样东西：`steps` 给人看，是过程；`messages` 给模型看，是完整上下文。只存过程能复盘不能续聊，只存上下文看得见字看不出为什么，两样都存，回放只要一个路径。

命令行接着聊：

```powershell
.\.venv\Scripts\python.exe -m armilgrid --resume runs\20261216-121218\trace.json "接着算我的差距"
```

## 十五把工具

| 工具 | 参数 | 干什么 |
|---|---|---|
| `set_target` | `role, requirements, source?, posting?` | 定岗位标尺：2 到 6 项能力，每项 1 到 5 分。装完是空的，所以这是它第一步要做的事。给了 JD 就把岗位摘要一起存下来，右栏能看出标尺是照着哪份岗位描述定的 |
| `read_docs` | `path?`（相对路径，可省） | 列出上传目录里所有文件；给了 path 就只看那一个 |
| `read_file` | `path, offset, limit` | 分页读文件，PDF 和 Word 读出文字，自己的草稿也能读回来 |
| `ls` | `path?` | 三块区域一起看：你给的、它的草稿、成品 |
| `write_file` | `path, content` | 往草稿区写，自动建父目录。改稿就是覆盖 |
| `rm` | `path` | 删草稿或空的草稿目录，你传的文件和成品动不了 |
| `gap` | 无 | 拿档案对着标尺逐项打分 |
| `radar` | 无 | 六维能力条形图，落 `radar.md` |
| `quiz` | `action, topic, count, qid` | 题库抽题、揭晓答案 |
| `resume` | `action, path?, role?, review?` | 简历体检：四项各 25 分，每条评语要挂原文，落 `resume-review.md` |
| `mock` | `action, topic, count, qid, answer, report, score?` | 模拟面试：出题、记作答、收场出报告，落 `interview-<时间>.md` |
| `company` | `name` | 查公司库里的招聘方向 |
| `apply` | `company, role, status?, date?, note?` | 记一条投递。同公司同岗位再记是更新，不是新增 |
| `funnel` | 无 | 投递记录的各级数量与占比 |
| `save` | `target, content` | 六种落盘：profile / report / projects / course / resume / portfolio |

工作区分三块：`inbox/` 是你给的，只读，也是唯一的事实来源；`work/` 是它的草稿区，随便建目录随便改；`out/` 只有 `save` 能写，界面上「产物」那栏就是它。中间稿留在 `work`，成品才进 `out`，不然产物列表里一半是半成品。

```powershell
python -m armilgrid "看看我差什么"
```

```
[step 1] read_docs({})
[step 2] read_file({'path': '简历.docx'})
[step 3] save({'target': 'profile', 'content': '{"skills": [...], "radar": {...}}'})
[step 4] gap({})
[step 5] save({'target': 'report', 'content': '# 现状 · 目标 · 差距...'})
[trace] runs\20261216-124313\trace.json

差距里最大的是 R2（Agent 循环与工具调用），我 0 分，要求 4 分……
```

`[step N]` 那几行是模型自己决定调什么、传什么参数。它可能先读简历，也可能先读 JD，读错了换个文件再来，不是写死的流水线。

### 简历、题库、面试

求职这条线上有四件事，工具分开做，因为它们的失败方式不一样：

| 你想干什么 | 用哪个 | 它会拦什么 |
|---|---|---|
| 岗位要的能力我缺哪条 | `gap` | 标尺空着就不打分，不让你在空白标尺上算差距 |
| 简历本身写得行不行 | `resume` | 每条评语要挂一句原文，原文在简历里找不到就拒收 |
| 背题、对答案 | `quiz` | 题库空着就直说，不拿模板充数 |
| 练「说出来」 | `mock` | 题没答完不许收场，报告写得比题还短也不收 |

简历体检四项各 25 分：项目证据、岗位对齐、结构、表达。每项交三段东西，原文引用、问题在哪、改好的句子。总分由工具加，模型自己报的总分不算数。

模拟面试一次一道题，答完立刻记你的原话。收场时落两处：本场报告进 `out/interview-<时间>.md`，一行摘要进安装目录的 `interviews.json`，跟投递记录并排。换个会话问「我练了几场、均分多少」，答案是同一份。

### 三处不让它自由发挥

1. **参数少**：`gap` 和 `save` 不留路径参数，路径写死在 `tools.py`。模型没有填错的余地。工具看着越灵活，模型越容易用错；宁可多一把工具，也别给一把工具加五个参数。
2. **先验后写**：落盘前先校验。简历引文不在原文里就拒收，总分由工具相加，题没答完不许收场，标尺空着不打分。宁可不写，也不写一份错的进去。
3. **缺数据就说缺**：公司流程一栏全空，题库空着就说空。空着你会去查，编的你不会，这是两者最大的区别。

代价是它看起来没那么全能：问某家公司的面试流程，它答「未记录」。

### 加一把工具

在 `armilgrid/tools.py` 里写一个函数，加一段 schema，注册进 `REGISTRY`。循环本身不用改。

## 自带的库

`data/` 里三份 JSON，装完就有内容：

| 文件 | 里面是什么 | 现在 |
|---|---|---|
| `questions.json` | 面试与笔试题，每题带参考答案 | 52 道：Python 12、Agent 14、LLM 10、算法 8、计算机基础 8 |
| `companies.json` | 做 LLM / Agent 的公司，按城市和岗位方向分类 | 20 家，只写公开的产品线，不写面经和流程 |
| `applications.json` | 投递记录的模板 | 空，真记录不在这里 |

题都是通用题，不是哪家的原题。公司库里的 `process` 字段一律留空：每家的流程随年份和部门变，公开信息里没有稳定版本，编一个像样的比空着更害人。查的时候它会说：

```
流程：未记录（投递前以官网校招页为准）
```

投递记录不放在会话里。标尺是「这个岗位要什么」，一个会话一份说得通，同时投两个方向，两套标尺互不干扰；投递记录是「我已经投了哪些」，换个会话看还是同一份事实。所以它落在安装目录下的 `applications.json`（开发时是仓库根），跨会话共用。空着的时候 `funnel` 会让你用 `apply` 记，不用自己去编 JSON：

```
已记录：字节跳动｜Agent 应用开发实习生｜applied（2026-12-16）
共 1 条：applied 1
```

同一家公司同一个岗位再记一次是更新，不是新增。投递是同一件事的进展，重复记会把转化率算成两倍。

## 评测

改一句 prompt、动一下工具参数，不跑一遍不知道坏没坏。跑真模型要花钱、要等，还分不清这次失败是代码坏了还是模型抽风。

`evals/cases/` 里七个 case，模型该回什么已经录死，剩下的全链路（循环、参数解析、工具、预算、落盘）每次秒级跑一遍，零成本。

```powershell
.\.venv\Scripts\python.exe -m armilgrid eval
```

```
[通过] 01-read-gap.json  读档案 → 打分 → 算差距
        工具：read_docs → save → gap
...
7 / 7 通过
```

加 `--twice` 会把同一 case 跑两遍并比对产物字节。结论稳定不是因为模型稳定，是因为结论来自工具，换个措辞也不会飘。

假模型不假装智能，它只回放录好的话。这里测的是工程，不是模型水平。

## 真跑过的样子

2026-12-16，`deepseek-v4.1-flash` 经 OpenCode Go，会话 `20261216-121218`，inbox 里只有一份 11 行的简历：

```text
[1] read_docs({})            1 个文件
[2] read_file("简历.md")      11 行
[3] save(profile)            六项 + 雷达，一次过
[4] gap({})                  缺口 15
[5] save(report)             差距报告
```

五步收敛，全程没出现过一个绝对路径。同一句话在空 inbox 里问，它一步工具都没调，直接要材料。

换成表格排版的 Word 简历（`简历.docx`，36 KB），会话 `20261216-124313`：

```text
[1] read_docs({})            1 个文件（Word）
[2] read_file("简历.docx")    段落 + 表格拍平成 a | b | c
[3] save(profile)
[4] gap({})
[5] save(report)
[6] radar({})
```

它把表格里「抓取脚本 600 行 Python」读成 R1 的依据，把「课设 85 分」读成 R6 的依据，表格没读丢，报告才站得住。

再往前两版烧过两次：一次六步全在猜盘符，一次十二步存了三遍错格式。修的都是同一件事，把模型必然要问的事提前写进 system 或工具描述。

## 自检

```powershell
.\.venv\Scripts\python.exe -m armilgrid check
```

分两类，不许混：

| 类别 | 内容 | 现在 |
|---|---|---|
| 离线可验 | 工具齐不齐、数据能不能解析、回放过不过、产物目录能不能写 | 全过 |
| 要用真模型才算数 | 真跑一轮、两次结论是否一致 | 真跑一轮已过（会话 `20261216-124313`），两次一致待验 |

待验就是待验，没跑过不画勾。

## 边界

写清不做什么，比写清做了什么有用：

| 不做 | 为什么 |
|---|---|
| OCR | 扫描件、整页图片的简历读不了。挂一个识别服务，就把一个能离线跑的桌面应用变成了要联网的东西 |
| 云端账号、多端同步 | 数据只在这台机器，`runs/` 拷走就是备份。做服务端得处理登录、存储、权限，跟「装上就能用」冲突 |
| RAG / 向量检索 | 题库 52 道、公司 20 家，全量塞进上下文还有富余。检索是给几千条准备的，在这里只是多一层会出错的东西 |
| 「某公司原题」 | 52 道都是通用题。声称原题的题库，第二年就不准了 |
| 替你判断对错 | 工具能拦结构不对（引文编的、分数越界、题没答完），拦不了判断本身跑偏。报告值不值得信，还得自己看一眼 |

打包只发 Windows x64。源码在 macOS 和 Linux 上能跑浏览器版，但没验证过，不写进支持范围。

## 单独用 Skill

1. 克隆仓库或下载解压：

   ```bash
   git clone https://github.com/Duckweed-yhb/ArmilGrid.git
   ```

2. 把 `skill/` 整个目录放进助手的 skills 目录，或者把 `skill/SKILL.md` 的内容贴进对话。

3. 说一句「按 ArmilGrid 的流程，帮我看看现在该做什么」。

`skill/SKILL.md` 是中文版，`skill/SKILL.en.md` 是英文版，九个模块和命令一一对应。

## 许可

MIT

---

中文是主文档，英文版逐份对应（`*.en.md`）。两份一起改，改完由 CI 比对结构。
