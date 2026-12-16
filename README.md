# ArmilGrid

> 一套为你的职业成长而设计的操作系统。Skill 是配方，Agent 是能自己开火做饭的厨师。

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-0.10.0-blue.svg)](CHANGELOG.md)
[![Last Commit](https://img.shields.io/github/last-commit/Duckweed-yhb/ArmilGrid)](https://github.com/Duckweed-yhb/ArmilGrid)

---

## 这是什么

ArmilGrid 给的是路线，不是课程清单：锁定目标岗位 → 对照岗位要求找出技能差距 → 用一个真实项目把差距补上 → 项目拆成 Markdown 课程，边做边学 → 攒成能写进简历的作品。

这个仓库装了两层东西：

| 层 | 是什么 | 在哪 | 状态 |
|---|---|---|---|
| **Skill 层** | 一份指令，九个模块，挂到 AI 助手里就能用 | `skill/` | 已可用（v0.8.0） |
| **Agent 层** | 把模块沉淀成工具集，加一个能自己决定调什么的循环 | `armilgrid/` | 八把工具 + 界面 + 回放评测 |

## 界面：双击就能用

双击 `start.bat`，浏览器自动打开 `http://127.0.0.1:8770`。

左边是它干活的过程——每一把工具、传了什么参数、吐出什么，一条条排在时间线上；
右边是产物，`career-profile.md`、`profile.json`、`radar.md` 点开就换。

没有 Electron，没有 React，没有 npm。一个 Python 标准库的 HTTP 服务，加一个 HTML 文件。

想用命令行也行：

```powershell
.\.venv\Scripts\python.exe -m armilgrid serve        # 起界面
.\.venv\Scripts\python.exe -m armilgrid "看看我差什么"  # 跑一轮看文字
```

页面地址带上 `?run_id=xxx` 能接着看那一轮，刷新不丢。

### 历史与回放

右上角「历史」列出 `runs/` 下每一次跑过的记录，点一条就能重看：第几步、调了什么、返回了什么。

一次运行存成一个 JSON，里面两样东西：

- `steps`——给人看的，过程；
- `messages`——给模型看的，完整上下文。

只存过程，能复盘不能续聊；只存上下文，看得见字但看不出为什么。两样都存，回放时只要一个路径。

命令行里接着上次聊：

```powershell
.\.venv\Scripts\python.exe -m armilgrid --resume runs\20261216-114126.json "接着算我的差距"
```

### 上下文预算

模型窗口有限，工具返回无限。`armilgrid/budget.py` 三条规矩，按顺序：

1. 单条结果超过 3800 字，留头留尾，中间写省略了多少；
2. 总量还超 24000 token，从**最旧的**工具结果开始折叠成一行占位符；
3. `system` 和第一条用户消息永不折叠——那是「我是谁」和「要干什么」。

折叠不是丢弃：原文一直在 `runs/` 的 trace 里。界面上触发了会显示一行灰字，比如：

```
[2] 上下文预算 · 截断 1 条长结果 · 3261 → 2195
```

`MAX_TOKENS` 环境变量可以改预算。

## Agent 层：有哪些能力

八把工具，一个循环。

| 工具 | 参数 | 干什么 |
|---|---|---|
| `read_docs` | `path` | 扫目录，列出 md 和行数 |
| `read_file` | `path, offset, limit` | 读文件内容，分页 |
| `gap` | 无 | 拿自评和目标岗位要求对齐，算差多少 |
| `radar` | 无 | 六维能力条形图，落 `radar.md` |
| `quiz` | `action, topic, count, qid` | 题库抽题、揭晓答案 |
| `company` | `name` | 查公司库里的招聘流程 |
| `funnel` | 无 | 投递记录的各级数量与占比 |
| `save` | `target, content` | 六种落盘：profile / report / projects / course / resume / portfolio |

```powershell
python -m armilgrid "看看我差什么"
```

```
[step 1] read_docs({'path': 'E:\\future\\yhb\\02-职业与发展'})
[step 2] read_file({'path': '...\\学习回路.md', 'limit': 150})
[step 3] save({'target': 'profile', 'content': '{"skills": [...], "radar": {...}}'})
[step 4] gap({})
[step 5] radar({})
[step 6] save({'target': 'report', 'content': '# 职业档案...'})
[trace] runs\20261215-214033.json

差距里最大的是 R2（Agent 循环与工具调用），我 0 分，要求 4 分……
```

`[step N]` 那几行是模型自己决定调什么、传什么参数。不是写死的流水线——它可能先读 `学习回路.md`，也可能先读 `当前状态.md`，还可能读错了再换一个。这是它和脚本的区别，也是面试会问的地方。

### 数据不在的时候它会怎么说

这三个库现在是空的：`data/questions.json`、`data/companies.json`、`data/applications.json`。

空的时候工具**不编**，直接回一句缺什么：

```
data/companies.json 是空的。没有公司数据时不要编流程和面经，
先让用户提供公司名和招聘流程，再写进库。
```

这是刻意做的。一个 agent 最坏的行为不是答不出，是拿模板充数，让你以为它有内容。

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

## 真跑过的样子

2026-12-16，deepseek-v4.1-flash 经 OpenCode Go：

`	ext
[1] read_docs(E:\future\yhb\02-职业与发展)   186 个 md
[1] read_file(data\target.json)              六项，44 行
[2] 上下文预算  3929 → 2863
[2] read_file(README.md) / 就业\README.md / 学习进度与近期任务.md
[3] 上下文预算  17497 → 9784
[3] read_file(学习回路.md) / 个人工具箱\README.md / 面试准备\README.md
[4] read_file(公司与招聘\README.md) / OSPP\README.md
[5] 上下文预算  20430 → 19106
[5] save(profile)                            六项 + 雷达，一次过
[6] gap({})                                  缺口合计 12
[7] save(report)                             2696 字
`

六步收敛。这一轮之前烧过两次：第一次六步全在猜目录，第二次十二步存了三遍错格式。
修的都是同一件事——把模型必然要问的事，提前写进 system 或工具描述。

## 自检：这个项目现在算什么状态

```powershell
.\.venv\Scripts\python.exe -m armilgrid check
```

分两类，不许混：

| 类别 | 内容 | 现在 |
|---|---|---|
| 离线可验 | 工具齐不齐、数据能不能解析、回放过不过、产物目录能不能写 | 全过 |
| 要用真模型才算数 | 真跑一轮、两次结论是否一致 | 待验（没填 key） |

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

没有第三方依赖：HTTP 用 `urllib`，配置用 `os.environ`，界面用 `http.server`。`pip install` 现在是空的。

### 目录

```
armilgrid/
  __main__.py   命令行入口：跑一轮 / --resume 续聊 / serve / eval / check
  loop.py       while 循环：问模型 → 执行工具 → 结果塞回去 → 再问
  budget.py     上下文预算：单条截断 + 从旧到新折叠 + 头和尾不动
  tools.py      八把工具的函数 + schema
  server.py     本地服务：/api/run 起一轮，/api/state 轮询，/api/runs 列历史
  llm.py        一次 HTTP，不重试，不吞错误
  trace.py      一次运行落一个 JSON：过程 + 上下文
  check.py      自检：离线项打勾，真模型项写「待验」
  evals.py      回放跑 case，比对工具序列、产物、确定性
  config.py     环境变量
  web/
    index.html  界面，原生 JS，无构建
start.bat       双击启动：起服务 + 开浏览器
evals/cases/    五个固定任务集，每个带录好的模型回复与断言
data/
  target.json        目标岗位的能力标尺（六项，每项 0-5 分）
  questions.json     题库（现在空，等你提供）
  companies.json     公司库（现在空，等你提供）
  applications.json  投递记录（现在空，投一次记一条）
out/                 产物：profile.json / career-profile.md / radar.md / projects.md ...
runs/                每次运行的记录（过程 + 上下文），界面「历史」读这里
skill/               配方：九大模块的指令与配套材料
  SKILL.md
  references/        评分口径与数据纪律
  templates/         项目与课程的起点骨架
  examples/          完整对话示例
docs/agent/          设计方案（§2.6 技术栈定稿）、验收标准（§2.9）、路线图
tests/               29 条测试，含端到端流程与服务端事件收集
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

> 英文档（`*.en.md`）停留在 0.8.0，落后于中文版。以中文版为准；同步是待办，不是已完成。
