# ArmilGrid

> 一套为你的职业成长而设计的操作系统。Skill 是配方，Agent 是能自己开火做饭的厨师。

中文 ｜ [English](README.en.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-0.24.1-blue.svg)](CHANGELOG.md)
[![Last Commit](https://img.shields.io/github/last-commit/Duckweed-yhb/ArmilGrid)](https://github.com/Duckweed-yhb/ArmilGrid)

---

## 这是什么

ArmilGrid 给的是路线，不是课程清单：锁定目标岗位 → 对照岗位要求找出技能差距 → 用一个真实项目把差距补上 → 项目拆成 Markdown 课程，边做边学 → 攒成能写进简历的作品。

这个仓库装了两层东西：

| 层 | 是什么 | 在哪 | 状态 |
|---|---|---|---|
| **Skill 层** | 一份指令，九个模块，挂到 AI 助手里就能用 | `skill/` | 可用 |
| **Agent 层** | 把模块沉淀成工具集，加一个能自己决定调什么的循环 | `armilgrid/` | 十三把工具 + 界面 + 回放评测 |

<img src="docs/screenshots/01-task.png" alt="任务视图：左边是它调工具的过程，右边是目标面板、文件和产物" width="900">

左边是它干活的过程，右边是这一趟的结果。简历是用户自己传进来的，它只读得到工作区里的东西。

## 装起来用

**[下载最新版](https://github.com/Duckweed-yhb/ArmilGrid/releases/latest)** 的 `ArmilGrid-0.24.1-win64.zip`，解压到任意位置，双击 `ArmilGrid.exe`。不用装 Python，不用开终端。

第一次打开，exe 旁边会生成 `.env` 和一个 `runs\`。点右上「设置」填接口地址、key、模型名，保存就生效。默认填的是 OpenCode Go 的网关，换成任何兼容 OpenAI 的接口都能用。

三个常见接口的填法：

| | 接口地址 | 网关会话头 | 模型名 |
|---|---|---|---|
| OpenCode Go | `https://opencode.ai/inference/go/v1` | `x-opencode-session` | 订阅里给的那个，如 `deepseek-v4.1-flash` |
| DeepSeek 官方 | `https://api.deepseek.com/v1` | 留空 | `deepseek-chat` |
| 本地 Ollama | `http://127.0.0.1:11434/v1` | 留空 | `qwen2.5:14b` 这类本地标签 |

OpenCode Go 那两个字段缺一个就 400：`x-opencode-session` 少了自己补，模型名走错网关会报模型不存在。

**上下文预算**按模型的窗口填，不是随便填个整数。64k 窗口填 64000，128k 填 128000；填小了它会在中途把早期步骤折叠掉——原文还在 trace 里，但模型看不见了，表现就是"忘了前面说过什么"。填得比窗口大不报错，上游会自己截断，等于白填。默认 65536。

装在 `Program Files` 这类没写权限的地方也能用：写不进去就自动改用 `%APPDATA%\ArmilGrid`。

不想下二进制就自己打一份：

```powershell
.\.venv\Scripts\pip install pywebview pyinstaller
.\.venv\Scripts\pyinstaller ArmilGrid.spec
```

产物在 `dist\ArmilGrid\`，整个文件夹可以拷到别的机器上。

只想看源码跑起来：双击 `start.bat`，浏览器自动打开 `http://127.0.0.1:8770`。差别只是多一个地址栏。

右栏最上面是这个会话的名字——任务写你起的名字，对话就写「对话」，后面跟着几个文件、几件产物。
任务再往下是**目标**——岗位要哪几样能力、各要几分、我被评到几分、现在该补哪一条，还能折叠起来。
展开后按回路分层排：项目一层、笔试一层，各自写着还差多少。

**文件**——简历、笔记、JD 拖进对话区就行，输入框左边的回形针也能选，它只看得到这些。传错了点行尾的 × 拿走。
**产物**——`career-profile.md`、`profile.json`、`radar.md`，点开就换。
左边是它干活的过程：每一把工具、传了什么参数、吐出什么，一条条排在时间线上。

没有 Electron，没有 React，没有 npm。一个 Python 标准库的 HTTP 服务，加一个 HTML 文件。

右上角「主题」里有六套配色：纸白、墨、夜蓝、苔、陶、石墨。前两套是浅色和深色，后面几套换的是冷暖倾向。选完记在浏览器里，下次进来还是那套；想临时看一眼，地址上加 `?theme=ink`，不会覆盖你已经选好的。

克隆源码之后，命令行也能用：

```powershell
.\.venv\Scripts\python.exe -m armilgrid app          # 开桌面窗口
.\.venv\Scripts\python.exe -m armilgrid serve        # 起服务，浏览器打开
.\.venv\Scripts\python.exe -m armilgrid "看看我差什么"  # 跑一轮看文字
```

页面地址带上 `?session=xxx` 能回到那个会话。会话 id 存在浏览器里，刷新不丢。

### 两种会话：对话，和工作任务

左上「＋ 新建」里是两条路，选错会别扭，所以分开：

| | 对话 | 工作任务 |
|---|---|---|
| 有什么 | 一个输入框 | 名字、一句话目标、岗位标尺、产物列表 |
| 它怎么答 | 问什么答什么，说完就算完 | 每推进一步都往产物里落一份 |
| 右栏 | 只有文件与产物 | 目标面板 + 文件 + 产物 + 草稿 |

<img src="docs/screenshots/04-new.png" alt="左上「＋ 新建」下拉：对话与工作任务，各自一句说明" width="900">

新建任务时填个名字（必填）和一句话目标（可填）。名字是它在列表里的身份，目标是它判断"做完了没有"的依据。两者之后都能改。

<img src="docs/screenshots/02-chat.png" alt="对话：问一句答一句，右栏只有文件和产物" width="900">

对话里不挂岗位标尺。你问"Python 该先补哪块"，它不会回你"请提供岗位和材料让我定标尺"——那是任务里的事。

同一个任务里可以一直往下做。第二轮开始它带着上一轮的完整上下文——你问过什么、它调过哪些工具、拿到什么结果。实测：第一轮读完简历算出缺口 15，第二轮只问一句「那先补哪一项」，它没有重新读简历，直接按上一轮的缺口给项目。

刷新页面回到这次会话，屏幕上先按轮次摆好之前聊过的内容，停在最后一轮的问题上，接着说就有上下文。点「会话」翻以前那些，每条前面标着是对话还是任务。

<img src="docs/screenshots/03-sessions.png" alt="会话列表：每条标着对话还是任务，带标题、目标与步数" width="900">


模型写的是 markdown，界面把它排出来——标题、列表、表格、代码块都按该有的样子显示，不用对着 `#` 和 `|` 读。工具参数里那种整篇的正文会单独排成一张卡片，长的折起来。这套渲染是页面里自己写的，不引外部库：这个页面要能离线打开。

### 设置和停止

右上「设置」改接口地址、key、模型、网关会话头、步数与预算，写进 `.env`，保存立刻生效，不用重启。key 只回显前六位和后四位，改才填。

跑着的时候「发送」变成「停止」。点了它，这一轮在下一步开始前停下——已经跑过的步骤留在 trace 里，上下文也在，接着说能接上。HTTP 请求发出去那一刻停不了，最多多等一次模型调用的时间。

### 历史与回放

右上角「历史」列出 `runs/` 下每一次跑过的记录，点一条就能重看：第几步、调了什么、返回了什么。

一次运行存成一个 JSON，里面两样东西：

- `steps`——给人看的，过程；
- `messages`——给模型看的，完整上下文。

只存过程，能复盘不能续聊；只存上下文，看得见字但看不出为什么。两样都存，回放时只要一个路径。

命令行里接着上次聊：

```powershell
.\.venv\Scripts\python.exe -m armilgrid --resume runs\20261216-121218\trace.json "接着算我的差距"
```

### 上下文预算

模型窗口有限，工具返回无限。`armilgrid/budget.py` 三条规矩，按顺序：

1. 单条结果超过上限（默认是预算的 1/8，最少 3800 字）就留头留尾，中间写省略了多少；
2. 总量还超预算，从**最旧的**工具结果开始折叠成一行占位符；
3. `system` 和第一条用户消息永不折叠——那是「我是谁」和「要干什么」。

折叠不是丢弃：原文一直在 `runs/` 的 trace 里。界面上触发了会显示一行灰字，比如：

```
[2] 上下文预算 · 截断 1 条长结果 · 3261 → 2195
```

预算默认 65536，在设置里或 `MAX_TOKENS` 环境变量里改，范围 4000 到 2000000。按模型的窗口填：填小了会在中途折叠掉早期步骤，模型看不见原文，表现就是"忘了前面说过什么"。

## Agent 层：有哪些能力

十三把工具，一个循环。

| 工具 | 参数 | 干什么 |
|---|---|---|
| `set_target` | `role, requirements, source?` | 定岗位标尺：2-6 项能力，每项 1-5 分。装完是空的，第一个任务就是它 |
| `read_docs` | `path?`（相对，可省） | 列上传目录的全部文件；给 path 就只看那一份 |
| `read_file` | `path, offset, limit` | 读文件内容，分页；PDF / Word 直接出文字；自己写的草稿也能读回来 |
| `ls` | `path?` | 看工作区三段：用户给的、自己写的草稿、已产出的交付物 |
| `write_file` | `path, content` | 在草稿区写文件，父目录自动建，同名覆盖就是改上一版 |
| `rm` | `path` | 删自己写在草稿区的文件或空目录；用户的原件和产物一律不碰 |
| `gap` | 无 | 拿自评和岗位标尺对齐，算差多少 |
| `radar` | 无 | 六维能力条形图，落 `radar.md` |
| `quiz` | `action, topic, count, qid` | 题库抽题、揭晓答案 |
| `company` | `name` | 查公司库里的招聘流程 |
| `apply` | `company, role, status?, date?, note?` | 记一条投递。同公司同岗位再记是更新，不是新增 |
| `funnel` | 无 | 投递记录的各级数量与占比 |
| `save` | `target, content` | 六种落盘：profile / report / projects / course / resume / portfolio |

工作区分三块，是刻意分开的：`inbox/` 是用户给的，只读，也是唯一的事实来源；`work/` 是它的草稿区，随便建目录随便改；`out/` 只有 `save` 能写，界面上"产物"那一栏就是它。中间稿留在 `work`，成品才进 `out`——否则用户一开产物列表，一半是半成品。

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

`[step N]` 那几行是模型自己决定调什么、传什么参数。不是写死的流水线——它可能先读简历，也可能先读 JD，还可能读错了再换一个。这是它和脚本的区别，也是面试会问的地方。

### 自带的三个库

`data/` 里三份 JSON，装完就有内容：

| 文件 | 里面是什么 | 现在 |
|---|---|---|
| `questions.json` | 面试与笔试题，每题带参考答案 | 52 道：Python 12、Agent 14、LLM 10、算法 8、计算机基础 8 |
| `companies.json` | 做 LLM / Agent 的公司，按城市和岗位方向 | 20 家，只写公开的产品线，**不写面经和流程** |
| `applications.json` | 投递记录的模板 | 空。真记录不在这里，见下 |

题都是通用题，不是哪家的原题——外面流传的"某某公司原题"大多是编的。公司库里的 `process` 字段一律留空：每家的流程随年份和部门变，公开信息里没有稳定版本，写一个像样的反而害人。查的时候它会说：

```
流程：未记录（投递前以官网校招页为准）
```

**投递记录不在会话里。** 标尺是"这个岗位要什么"，一个会话一份说得通：同时投两个方向，两套标尺互不干扰。投递记录记的是"我已经投了哪些"，换个会话再看还是同一份事实——所以它落在安装目录下的一个 `applications.json` 里（开发时是仓库根），跨会话共用。空着的时候，`funnel` 会让你用 `apply` 记，不用自己去编 JSON：

```
已记录：字节跳动｜Agent 应用开发实习生｜applied（2026-12-16）
共 1 条：applied 1
```

同一家公司同一个岗位再记一次是**更新**，不是新增——投递是同一件事的进展，重复记会把转化率算成两倍。

空库时的行为也保留着——一个 agent 最坏的表现不是答不出，是拿模板充数，让你以为它有内容。

### 为什么参数这么少

`gap` 和 `save` 故意不给路径参数，路径写死在 `tools.py` 里。模型没有填错的余地，调用成功率就上去了。

这是 Agent 工程里最反直觉的一条：**工具设计得越"灵活"，模型越容易用错。** 宁可多一个工具，也别给一个工具加五个参数。

### 加工具的方式

在 `armilgrid/tools.py` 里写一个函数，加一段 schema，注册进 `REGISTRY`。循环本身不用改。

## 评测：不用 key 也能验

改一句 prompt、动一下工具参数，不跑一遍就不知道坏没坏。跑真模型要花钱、要等，还分不清这次失败是代码坏了还是模型抽风。

`evals/cases/` 里五个 case，把「模型会怎么回」录死，剩下的全链路——循环、参数解析、工具、预算、落盘——每次秒级跑一遍，零成本。

```powershell
.\.venv\Scripts\python.exe -m armilgrid eval
```

```
[通过] 01-read-gap.json  读档案 → 打分 → 算差距
        工具：read_docs → save → gap
...
5 / 5 通过
```

加 `--twice` 会同一 case 跑两遍并比对产物字节：**结论一致不是因为模型稳定，是因为结论来自工具。** 这一条是给人看的——真模型换个措辞结论就飘，把判断放进代码里才不会飘。

假模型不是「假装智能」，它只是把模型的话录下来。这里测的是工程，不是模型水平。

## 材料从哪来

以前靠一个环境变量指目录，agent 直接读你的硬盘。那样只能自己用：换个人打开，看到的是空目录，然后它开始猜 `/home`、`/Users`。

现在一次会话一个工作区，两类会话共用这套结构，差别只在开场白和界面上露不露目标栏：

```text
runs/20261216-121218/
  meta.json    这是对话还是任务、叫什么、要达成什么
  inbox/       你上传的东西。agent 只读这里
  work/        它的草稿区，随便建随便改
  out/         它写出来的成品
  data/        岗位标尺，从 data/ 复制一份
  trace.json   这一轮的全过程
```

界面右栏把简历、笔记、JD 拖进去就行。它碰不到别的任何地方——不是靠它自觉，是 `Workspace.safe()` 对 `../..`、`/etc/passwd`、`C:/Windows` 一律返回 `None`，`read_file` 拿到 `None` 就直说「不在上传目录里」。

什么都没传的时候它不硬算，开口要三样：简历或项目经历、学过的课与做过的题、目标岗位。这条写在 system 里，也有测试盯着（`test_empty_inbox_makes_agent_ask`）。

## 真跑过的样子

2026-12-16，`deepseek-v4.1-flash` 经 OpenCode Go，会话 `20261216-121218`，inbox 里只有一份 11 行的简历：

```text
[1] read_docs({})            1 个文件
[2] read_file("简历.md")      11 行
[3] save(profile)            六项 + 雷达，一次过
[4] gap({})                  缺口 15
[5] save(report)             差距报告
```

五步收敛，全程没出现过一个绝对路径。

同一件事的另一面：inbox 空着问同一句话，它一步工具都没调，直接要材料。

换一份表格排版的 Word 简历（`简历.docx`，36 KB），会话 `20261216-124313`：

```text
[1] read_docs({})            1 个文件（Word）
[2] read_file("简历.docx")    段落 + 表格拍平成 a | b | c
[3] save(profile)
[4] gap({})
[5] save(report)
[6] radar({})
```

五步，三份产物。它把表格里那行「抓取脚本 600 行 Python」读成了 R1 的依据，把「课设 85 分」读成了 R6 的依据——表格没读丢，报告才站得住。

这一版之前烧过两次：第一次六步全在猜盘符，第二次十二步存了三遍错格式。修的都是同一件事——把模型必然要问的事，提前放进 system 或工具描述。

## 自检：这个项目现在算什么状态

```powershell
.\.venv\Scripts\python.exe -m armilgrid check
```

分两类，不许混：

| 类别 | 内容 | 现在 |
|---|---|---|
| 离线可验 | 工具齐不齐、数据能不能解析、回放过不过、产物目录能不能写 | 全过 |
| 要用真模型才算数 | 真跑一轮、两次结论是否一致 | 真跑一轮已过（会话 `20261216-124313`）；两次一致待验 |

把「待验」画成勾，是这类项目最容易做的假动作。这里空着就是空着。

### 跑起来

```powershell
python -m venv .venv
copy .env.example .env
# 打开 .env，填 LLM_API_KEY（任何 OpenAI 兼容接口都行）
```

然后双击 `start.bat`，或者：

```powershell
.\.venv\Scripts\python.exe -m armilgrid "看看我的职业档案里都有什么"
```

没有第三方依赖：HTTP 用 `urllib`，配置用 `os.environ`，界面用 `http.server`。核心功能 `pip install` 是空的。

只有两样可选：**PDF 简历**（`pip install pypdf`）和 **Word 简历**（`pip install python-docx`）。装了就能直接读里面的文字，不装也能用整个项目，对应格式会明确回一句「这台机器没装 pypdf / python-docx，读不了」，不会瞎猜内容。Word 会把表格拍平成 `a | b | c`——很多简历用表格排版，只读段落等于只看一半。扫描件（没有文字层的 PDF）和整页图片的 docx 读不了——那要 OCR，不在这个项目的范围内。

### 目录

```
armilgrid/
  __main__.py   命令行入口：跑一轮 / --resume 续聊 / serve / eval / check
  loop.py       while 循环：问模型 → 执行工具 → 结果塞回去 → 再问
  budget.py     上下文预算：单条截断 + 从旧到新折叠 + 头和尾不动
  tools.py      十三把工具的函数 + schema
  workspace.py  一次会话一个工作区：inbox / out / data，以及越界判定
  server.py     本地服务：会话、上传、起一轮、设置、停止、历史
  llm.py        一次 HTTP，不重试，不吞错误
  trace.py      一次运行落一个 JSON：过程 + 上下文
  check.py      自检：离线项打勾，真模型项按 runs/ 里的实据判断，没实据就写「待验」
  evals.py      回放跑 case，比对工具序列、产物、确定性
  config.py     环境变量
  paths.py      东西放在哪：装了 exe 会换到能写的地方，开发时还是仓库根
  desktop.py    桌面窗口：找一个空端口，起服务，把窗口指过去
  web/
    index.html  界面，原生 JS，无构建
start.bat       双击启动：起服务 + 开浏览器
ArmilGrid.spec  PyInstaller 打包配置，产物在 dist/ArmilGrid/
evals/cases/    五个固定任务集，每个带录好的模型回复与断言
data/                默认标尺与库，每次开新会话复制一份进去
  target.json        目标岗位的能力标尺（六项，每项 0-5 分）
  questions.json     题库：52 道，带参考答案
  companies.json     公司库：20 家，面经与流程留空
  applications.json  投递记录的模板；真记录在安装目录（开发时是仓库根）
runs/                会话。每次一个目录：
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
tests/               64 条测试，含端到端流程、边界与服务端事件收集
```

### 验收

`docs/agent/DESIGN.md` §2.9，五条，缺一条不算做完。技术栈每一行都记了否掉了谁、为什么——见 §2.6。

## Skill 层：装起来用

1. 克隆仓库（或下载后解压）：

   ```bash
   git clone https://github.com/Duckweed-yhb/ArmilGrid.git
   ```

2. 把 `skill/` 整个目录放进助手的 skills 目录，或者直接把 `skill/SKILL.md` 的内容贴进对话。

3. 说一句「按 ArmilGrid 的流程，帮我看看现在该做什么」。

## 两层的分工

Skill 层把方法论、模块边界和数据纪律沉淀下来；Agent 层在这套地基上长出编排能力，从「你敲一条命令、它答一次」变成「它自己知道下一步该干什么」。

## 许可

MIT

---

> 中文是主文档，英文版逐份对应（`*.en.md`）。两份一起改，改完由 CI 比对。
