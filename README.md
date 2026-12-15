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

## Agent 层：现在能跑什么

一个循环，一个工具。

```powershell
python -m armilgrid "看看我的职业档案里都有什么"
```

```
[step 1] read_docs({'path': 'E:\\future\\yhb\\02-职业与发展'})
[trace] runs\20261215-214033.json

E:\future\yhb\02-职业与发展 下共 186 个 md，真正算职业档案的是其中三十来份……
```

`[step 1]` 那行是模型自己决定去调哪个工具、传什么参数。不是写死的 if-else——这是它和脚本的区别，也是面试会问的地方。

### 为什么只有一个工具

工具先于循环。一个工具跑不通，加十个也没用。

三个工具的顺序：读档案（已实现）→ 算差距 → 出学习项。第三个要等前两个的输出格式定下来才写得动。

加工具的方式：在 `armilgrid/tools.py` 里写一个函数，加一段 schema，注册进 `REGISTRY`。循环本身不用改。

### 跑起来

```powershell
python -m venv .venv
copy .env.example .env
# 打开 .env，填 LLM_API_KEY（任何 OpenAI 兼容接口都行）
.\.venv\Scripts\python.exe -m armilgrid "看看我的职业档案里都有什么"
```

没有第三方依赖：HTTP 用 `urllib`，配置用 `os.environ`。`pip install` 现在是空的。

### 目录

```
armilgrid/
  __main__.py   命令行入口
  loop.py       while 循环：问模型 → 执行工具 → 结果塞回去 → 再问
  tools.py      工具函数 + schema
  llm.py        一次 HTTP，不重试，不吞错误
  trace.py      每一步落盘到 runs/
  config.py     环境变量
skill/          配方：九大模块的指令与配套材料
  SKILL.md
  references/   评分口径与数据纪律
  templates/    项目与课程的起点骨架
  examples/     完整对话示例
docs/agent/     设计方案（§2.6 技术栈定稿）、验收标准（§2.9）、路线图
tests/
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
