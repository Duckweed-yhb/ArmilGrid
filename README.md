# ArmilGrid

> 一套为你的职业成长而设计的操作系统。Skill 是配方，Agent 是能自己开火做饭的厨师。

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-0.9.0-blue.svg)](CHANGELOG.md)
[![Last Commit](https://img.shields.io/github/last-commit/Duckweed-yhb/ArmilGrid)](https://github.com/Duckweed-yhb/ArmilGrid)

---

## 这是什么

ArmilGrid 给的是路线，不是课程清单：锁定目标岗位 → 对照岗位要求找出技能差距 → 用一个真实项目把差距补上 → 项目拆成 Markdown 课程，边做边学 → 攒成能写进简历的作品。

这个仓库装了两层东西：

| 层 | 是什么 | 在哪 | 状态 |
|---|---|---|---|
| **Skill 层** | 一份指令，九个模块，挂到 AI 助手里就能用 | `skill/` | 已可用（v0.8.0） |
| **Agent 层** | 把模块沉淀成工具集，加一个能自己决定调什么的循环 | `armilgrid/` | 跑通第一环 |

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
  __main__.py   命令行入口：跑一轮 / serve 起界面
  loop.py       while 循环：问模型 → 执行工具 → 结果塞回去 → 再问
  tools.py      八把工具的函数 + schema
  server.py     本地服务：/api/run 起一轮，/api/state 轮询进度
  llm.py        一次 HTTP，不重试，不吞错误
  trace.py      每一步落盘到 runs/
  config.py     环境变量
  web/
    index.html  界面，原生 JS，无构建
start.bat       双击启动：起服务 + 开浏览器
data/
  target.json        目标岗位的能力标尺（六项，每项 0-5 分）
  questions.json     题库（现在空，等你提供）
  companies.json     公司库（现在空，等你提供）
  applications.json  投递记录（现在空，投一次记一条）
out/                 产物：profile.json / career-profile.md / radar.md / projects.md ...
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
