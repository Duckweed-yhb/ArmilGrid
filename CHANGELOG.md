# 更新日志

英文版见 [CHANGELOG.en.md](CHANGELOG.en.md)。

本文件记录本项目所有值得注意的变更。

格式遵循 [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)，版本号遵循 [语义化版本](https://semver.org/spec/v2.0.0.html)。

## [0.16.0] - 2026-12-16

换掉了整套观感：暖米色 + 棕色 + 全站衬线的书卷气，改成冷灰底 + 近黑字 + 一条靛蓝的中性工具风。结构没动。

### 变更

- **配色换向**：底色 `#f7f4ed` → `#fbfbfc`（冷灰），文字 `#201c18` → `#17171b`，强调色 `#7a5638`（棕）→ `#3f4cd8`（靛蓝）。棕色退到只做“危险”（`#c8382c`），不再兼任主色
- **全站去衬线**：之前正文、按钮、弹窗标题、markdown 标题全是宋体 / Georgia。现在统一系统无衬线，标题靠字重和 `-.01em` 字距立住，不再靠字体本身
- **提问变成气泡，回答变成正文**：原来一问一答都是长文本流，用户很难扫到自己的问题在哪。现在问题是一个白底描边的小气泡（宽度随内容），下面是回答正文，两侧层次一眼分得开
- **右栏改成白面板**：右栏原来和左栏同底色，中间只有一条线；现在右栏是 `--card` 白 + 左侧 1px 边框，像一个工具面板
- **按钮统一成近黑**：发送、保存、停止都从棕色填充改成近黑底白字（停止仍是红），按下 `scale(.96)` 保留
- **折叠箭头改成 CSS 三角**：原来用字符 `▾`，11px 下在某些字体里被渲染成一个点。现在用边框画三角，旋转照旧
- **补了品牌标识**：标题左边一个 2×2 小方块，呼应 “Grid”

### 修复

- **「还没有产物」被渲染成一个胶囊**：空态文案建的是 `span`，被 `#tabs span` 的 pill 样式投篮。改成 `div`
- 删掉三个不再被引用的 token（`--accent-dark`、`--shadow-card`、以及一处重复注释）

## [0.15.0] - 2026-12-16

右栏加了一块「目标」：能折叠，能看出岗位要什么、我被评到哪、现在该补哪一项、离哪一层最近。

### 新增

- **目标面板（右侧栏顶部）**：`GET /api/goal?session=` 返回 `data/target.json` 的岗位要求，配上 `out/profile.json` 里这一轮被评出的水平。每条一行：编号、名称、5 格进度条、`mine/need`。深色是已有，浅色是还差的，右边留白是岗位没要求那么高
- **两层数字不许互相冒充**：`need` 是岗位要求的分值，`mine` 只来自 `profile.json`。没有 `profile.json` 就只报要求、分数位置留空，`assessed: false`——不拿 0 假装「评估过了，你是零分」
- **按回路分层聚合**：`target.json` 新增 `stage` 字段（项目 / 笔试），面板里项目一组、笔试一组，各自给出还差多少。当前阶段是「缺口最大那条」所在的层，`focus` 那条加粗并标「现在」
- 会话里的 `target.json` 是建会话时的快照，旧会话没有 `stage`，按 id 从仓库根那份补——不动会话自己的 `need`

### 测试

新增 3 条（无 profile 时留空、有 profile 时算缺口与焦点、无会话时报错而不是返回零分），共 58 条。

## [0.14.2] - 2026-12-16

界面按 `07-界面与UI设计` 里 `better-ui` / `better-typography` 的判据重做了一遍。改的是观感，不是功能。

### 变更

- **一套 token 顶替散落的色值**：底色、卡片、两级正文色、两级分隔线、按压缩放统一到变量；圆角分三档（12 / 9 / 6），嵌套元素按「外圆 = 内圆 + 内边距」取，不再所有东西都 3px
- **卡片用阴影做边，分隔线仍用边框**：回答卡、保存的正文卡、设置弹窗换成三层透明阴影（1px 环 + 抬升 + 环境影），页面里的分割线不动——那是结构，不是深度
- **交互有了反馈**：按钮按下 `scale(.96)`、hover 变深，全部 150ms `cubic-bezier(.2,0,0,1)`，且只声明会发生变化的属性；顶部按钮改成 pill，hover 有淡底，不再靠下划线（下划线出现时会带动文字跳动）
- **输入框焦点改成环**：原来是 `outline: none` 加边框变色，键盘用户看不出焦点在哪。现在边框 + 3px 淡棕环，并给全局补了 `:focus-visible`
- **行宽收住**：回答卡最宽 660px。960px 宽的一行中文要 70 多个字，读起来丢行
- **右栏 440px，表格按容器宽重排**：窄栏里 5 列表格原来被硬裁，现在按 100% 宽分配、表头不换行、第一列给最小宽
- 空状态改成主句 + 一句引导，不再是一行灰字贴左上
- 滚动条改成细圆角、半透明；`prefers-reduced-motion` 下动效压到 1ms

## [0.14.1] - 2026-12-16

### 修复

- **模型写的 markdown 现在排出来，不再把源文摊给人看**。原来界面一律 `textContent`，回答里的 `**R2**`、`## 候选项目`、`| 项 | 要求 |` 全是字面符号；`save` 工具的参数还整串 `JSON.stringify`，把 `\n` 当两个字印出来，一篇三千字的报告变成一坨。现在：回答、产物预览（`.md`）、工具参数里的长文本各走一遍渲染——标题、列表、有序列表、表格、代码块、引用、行内码、粗体、分割线
- 工具参数分成两截：短字段（`target`、`path`）仍是一行 JSON，长文本（`content`）单独排成一张卡片，超过 240px 高度折起来，点「展开全部」看全
- 「打算」那句小灰字也渲染——不渲染的话 `**` 会露在正文里，看着像渲染坏了
- 右栏从 380px 加到 400px，产物里的宽表格可以横向滚动，不再被硬切

渲染器是自己写的一百来行（`web/index.html` 里的 `md()`），不引 CDN：这个页面要能离线打开，加个外部依赖等于要求联网。渲染前先转义 `& < > "`，模型输出里的尖括号不会变成标签。

## [0.14.0] - 2026-12-16

### 新增

- **同一会话能接着聊**：`server.start_run` 从 `runs/<会话>/trace.json` 取回上一轮的 messages 交给 `loop.run`，只把第一条 system 换成新生成的（里面写着这次收件箱有哪几个文件，可能变了）。之前界面上像连续对话，模型每轮都从零开始。实测两轮：第一轮算出缺口 15，第二轮只问「那先补哪一项」，它没重读简历，直接按上一轮缺口给了三个候选项目
- **界面里的设置**：`GET /api/config` 回当前配置（key 只回前六位后四位），`POST /api/config` 写进 `.env` 并立刻更新 `os.environ`，不用重启。`config.save_env()` 保留注释与其他键，空值表示"这项不改"，防止误清空 key
- **停止**：`POST /api/stop` 置位该轮的 `threading.Event`，`loop.run(should_stop=...)` 在每步开头检查，停下前照常 `trace.save`，跑过的步骤都留着。发出去的那次 HTTP 请求停不了，最多多等一次模型调用
- 历史列表显示会话标题——取 messages 里第一条 user 的话，不再只能看时间戳
- 点历史里的会话等于切过去，`localStorage` 跟着换，可以直接接着聊；老格式单文件只能看
- `?panel=setup` 直接打开设置

### 变更

- **回放从"按 steps 平铺"改成"按 messages 分轮"**：steps 把所有轮次压成一条时间线，多轮回放会变成"问一句、答两段"。现在按 user / assistant / tool 还原，每轮独立成段，工具调用带上当时传的参数
- assistant 一边说话一边调工具时，那句话按"打算"渲染成小字，不再占一个大回答框——否则最终回答会跑到工具调用前面
- 刷新回来停在最后一轮的问题上，不滚到最顶也不滚到最底
- README 补"接着聊""设置和停止"两节

## [0.13.0] - 2026-12-16

### 新增

- **Word 简历可选支持**：装 `pip install python-docx` 之后 `read_file` 能直接读 `.docx`。判断在 `workspace.has_docx()`，没装时 `.docx` 不进 `files()`
- **Word 表格拍平成 `a | b | c`**：简历大量用表格排版（项目/时间/职责三列），只读段落等于只看一半。连续空行压成一个，免得一页纸里读出一堆空行

### 变更

- PDF / Word 的「装没装」判断抽成 `_installed(module)`，两个 `has_*` 不再各写一遍
- `workspace.readable_suffixes()` 动态拼后缀，`.pdf` / `.docx` 由依赖决定是否出现
- `read_docs` 对 Word 显示 `Word`，与 `PDF` 同样不数行（数行要先解析）

### 修复

- **PDF 上限从「前 30 页」改为「按文字量停」**：`PDF_MAX_CHARS = 80000`，200 页只作绝对保险。页数是坏代理——扫描页 0 字、文字页上万字，而简历通常一两页，30 页这个数字对简历毫无约束、对长文档又切得没道理。提示语改为「只提取了前 N 页（文字量到上限）」

## [0.12.0] - 2026-12-16

### 新增

- **PDF 简历可选支持**：装 `pip install pypdf` 之后 `read_file` 能直接读 PDF 文字（前 30 页）。判断集中在 `workspace.has_pdf()`——没装时 `.pdf` 不进 `files()`，读它只会回一句「这台机器没装 pypdf，装了就能读」，不列出来也不猜内容
- 扫描件（没有文字层）明确回「读不了，要 OCR」，不用空字符串糊弄过去

### 变更

- `read_docs` 对 PDF 显示 `PDF` 而不是行数（数行要先解析，列目录不该这么贵）
- `read_file` 的文本分页逻辑抽成 `_paginate`，文本和 PDF 共用一套 offset/limit

### 修复

- **工具参数传错会炸掉整轮**：模型给无参的 `gap()` 塞了个 `action`，`fn(**args)` 直接 `TypeError`，整个循环挂掉、界面白屏。现在 `TypeError` 变成一条「不接受这些参数，给的是 xxx」的 tool 消息回给模型，其他异常也一并兜住——模型传错参数是它该被纠正的一条消息，不是进程该崩的理由
- **差距结论只写在回答里、没有落盘**：右侧产物是空的，用户翻聊天记录才看得到。system 补一条「给了差距就 save(target="report")」

## [0.11.0] - 2026-12-16

### 变更

- **数据边界重做**：从「读环境变量 `ARMIL_DOCS` 指的目录」改为「一次会话一个工作区」（`armilgrid/workspace.py`）。`runs/<时间戳>/` 下四个东西：`inbox`（用户上传）、`out`（产物）、`data`（标尺副本）、`trace.json`。之前那套只能自己用——换个人打开是空目录，然后模型开始猜 `/home`
- `read_docs` / `read_file` 的路径改为**相对 inbox**，`path` 不再必填。模型的参数里从此不出现盘符
- 工作区用 `ContextVar` 挂载，界面并发跑多个会话不会串
- 岗位标尺直接写进 system（六项 id、名字、need 分值），不再给路径。早先给路径，模型就去 `read_file` 一个它读不到的文件，然后在回答里写「标尺我拿不到」

### 新增

- `Workspace.safe()`：`../..`、`/etc/passwd`、`C:/Windows` 一律返回 `None`；上传名带目录会被削成纯文件名
- 界面右栏「材料」区：点上传或直接拖进去，列文件名与大小；「新会话」开一个干净的；会话 id 存 `localStorage`，刷新接回
- `POST /api/session` 建会话、`POST /api/upload` 收文件、`GET /api/session` 查材料
- 空 inbox 时 system 明确要求直接问用户要材料，不许对着空目录调读工具（`test_empty_inbox_makes_agent_ask` 盯着）
- `tests/test_workspace.py`：6 条边界测试

### 修复

- README 里一处代码块被写成了制表符，渲染坏掉

## [0.10.0] - 2026-12-16

### 新增

- **本地界面**（`armilgrid/server.py` + `armilgrid/web/index.html`）：标准库 `http.server` 加一个原生 JS 单文件，不装框架、不打包。左栏是每步工具调用，右栏是产物。`start.bat` 双击启动
- **上下文预算**（`armilgrid/budget.py`）：单条结果截断、超预算时从最旧一条开始折叠、`system` 与首条用户消息永不折叠。实测一轮里 `3261 → 2195`
- **会话恢复**：一次运行落一个 JSON，同时存 `steps`（过程）与 `messages`（上下文）。`--resume runs/x.json "接着问"` 接上聊，界面「历史」可回放任意一轮
- **回放评测**（`evals/cases/` + `armilgrid/evals.py`）：五个固定任务集，把模型回复录死，不需要 key 与网络。`python -m armilgrid eval`，`--twice` 比对两次产物字节
- **自检**（`armilgrid/check.py`）：`python -m armilgrid check`，离线项打勾，真模型项固定打印「待验」
- `loop.run` 支持注入 `model` 与 `messages`；`tools.set_root` 让评测用独立沙盒

### 变更

- `Trace.save` 的格式从数组改为 `{steps, messages}`；`trace.load` 兼容老格式
- `server.start_run` 增加 `out_dir` 参数，测试不再往仓库根写 trace
- CI 增加 `eval` 与 `check` 两步
- 测试从 29 条起算，改用真实 `Config` 而不是 `Mock`，避免引入配置项就要改测试

## [0.8.0] - 2026-11-19

### 变更

- 仓库更名为 **ArmilGrid（浑仪格）**，原名 `career-os-agent`；skill 标识 `career-os` 同步改为 `armilgrid`
- 指令前缀 `/CareerOS` 统一改为 `/armil`（如 `/armil init`、`/armil generate course`）
- 中英文档、徽章、示例中的旧名一并替换；历史条目保留原样
## [未发布]

### 变更

- 新增 `docs/ROADMAP.md` / `ROADMAP.en.md`：调研同类项目（career-ops、Resume-Matcher、Reactive Resume、JSON Resume、JobSpy）后给出的后续方向、优先级与退出条件；README 增一节指针
- 删除 `preview/`：技术栈看板 HTML 与截图一并移出，仓库只剩 skill 文档、示例与简历工具
- README 去掉「设计预览」小节与看板截图：README 只讲能做什么，看板 HTML 仍留在 `preview/` 自行打开
- 新增独立模块「简历生成」与指令 `/CareerOS build resume`：从档案、项目、课程验收起草，一岗一版，输出结构化 JSON
- 新增 `tools/resume-builder/index.html`：离线单文件简历编辑器，中英双版共享一份数据、A4 实时预览、本地自动保存、JSON 导入导出、打印成 PDF、9 项 ATS 自查
- `references/methodology.md` 增「简历生成口径」；`docs/agent/DESIGN.md` 的工具条目扩为「简历生成与评估」
- 仓库去掉装饰图：横幅、社交预览图、移动端截图与看板体检报告一并删除，只留一张整页截图（README 顶部横幅同步去掉）
- 融合碎片文档：`templates/README.md` 的模板规则并入 `CONTRIBUTING.md` 的「新增领域模板」一节，不再单独成文
- 主文档补齐英文版：新增 `docs/agent/DESIGN.en.md`、`references/methodology.en.md`，CI 的中英配对检查同步覆盖这两对
- 清理 `preview/_shots` 的 6 张派生切片，只保留桌面 / 移动整页截图
- 仓库由 `career-os-skill` 更名为 `career-os-agent`（旧地址自动重定向）：skill 层留在根目录，Agent 规划文档收进 `docs/agent/`，技术栈看板预览放进 `preview/`
- 新增 `docs/agent/DESIGN.md`：能力清单、架构设计、Python 先修合并为一份设计方案
- `README.md` / `README.en.md` 重写为双层门面：上层写 skill 怎么装怎么用，下层写 Agent 要做什么
- 移除 `SKILL.zh-CN.md`（内容已并入中文主文档 `SKILL.md`）
- 文档语言改为**中文优先**：`SKILL.md` 改为中文主文档，原英文版转存为 `SKILL.en.md`，原 `SKILL.zh-CN.md` 移除（助手仍只加载 `SKILL.md`，无需改安装方式）
- `FAQ` / `CONTRIBUTING` / `CODE_OF_CONDUCT` / `CHANGELOG` 改为中文，英文版分别保留为 `*.en.md`
- `templates/` 说明与领域模板、`.github/ISSUE_TEMPLATE/` 模板改为中文
- 校验脚本与单元测试改为检查 `SKILL.md` / `SKILL.en.md` 与中英配对文档

## [0.7.1] - 2026-09-26

### 新增

- 交互指南：心态支持 —— 把"现在开始是不是来不及了""为什么没早点学"这类情绪当真实信号处理：先接住，再重新框定（"你不会再有比今天更年轻的一天"），用"重来一遍结局会不会变"判断是否该放下，把焦虑转成当前最小的下一步，且绝不虚假吹捧
- 第五阶段：抗问穿清单 —— 每个项目都必须扛得住五个深挖问题（为什么用这套技术、极端情况怎么处理、个人贡献边界、重做会改哪里、哪个数字证明有效）；要求真实且可展开，绝不教用户编造经历
- 模拟笔试：每题标注模式（核心代码 / ACM），按时间预算分流的备考策略（模块化题单 vs LeetCode Hot 100、CodeTop 等高频题集，标注为社区常用资源），以及三遍间隔重复刷题法
- 模拟面试：每答一题的反馈里增加"表达提示"（节奏、先结论后细节、被追问时的流畅度）
- 第三阶段：四维技术栈选型框架（岗位存量、可迁移性、竞争与学习成本、社区与生命周期），标注为基于通用经验的推断
- 第四阶段：明确的"行动 → 感知 → 反思 → 调整"学习闭环
- 公司情报：确立设计原则"投递前先查公司，把信息差补上"

### 变更

- `references/methodology.md`：补充技术栈选型维度、笔试备考策略、抗问穿标准、心态支持口径

## [0.7.0] - 2026-09-19

### 新增

- 新能力：公司情报 —— 从公开来源查证目标公司的面试流程、笔试风格与薪资，并定下硬规则：没有公开数据就留空，绝不推断
- 新能力：招聘全流程模拟 —— 走完整招聘流水线（投简历 → 初筛 → 笔试 → 面试 → 结果），由 Skill 扮演招聘方，阶段之间设硬门禁
- 新指令：`/CareerOS company`、`/CareerOS simulate`（含自然语言触发词）
- `SKILL.md` / `SKILL.zh-CN.md`：新增公司情报与招聘全流程模拟两节，并补指令表行
- `references/methodology.md`：补充公司情报数据纪律与流水线评分规则

## [0.6.0] - 2026-09-18

### 新增

- `SKILL.md` / `SKILL.zh-CN.md`：新增"证据、默认值与局限"一节 —— 推荐一律标注为基于通用经验（不是官方岗位数据），区分事实与推断，不承诺 offer，并对信息稀少的领域做明确处理
- 默认档案规则：用户拒绝提供背景时，改用显式标注的默认档（零基础、每周 8 小时、先探索后定方向），而不是默默假设
- 新增 `references/methodology.md`：能力雷达、水平锚点、差距评分、难度校准、课程粒度、简历评估维度、模拟面试反馈与局限的计算口径

### 变更

- README 默认改为简体中文；英文版移到新的 `README.en.md`；删除 `README.zh-CN.md`（两份 README 互相链接）
- README：用更平实的语言重写简介（去掉模板腔），修正安装步骤为克隆整个仓库（templates 与 examples 会被 Skill 引用），并在核心模块列表里补上简历评估与模拟笔试面试
- `CONTRIBUTING.md`：语言规范引用更新为 `README.md` / `README.en.md`

## [0.5.0] - 2026-09-17

### 新增

- 新能力：模拟笔试与面试 —— 限时笔试（默认 5 题，作答后按评分标准批改）与一次一题的面试演练（技术 / 行为 / 系统设计 / HR 轮），每题给反馈，结束时汇总并把强项与缺口写回职业档案
- 新指令：`/CareerOS mock interview`、`/CareerOS mock test`（含自然语言触发词）
- `SKILL.md` / `SKILL.zh-CN.md`：新增模拟笔试与面试一节，并补指令表行

## [0.4.0] - 2026-09-17

### 新增

- 新能力：简历评估 —— 六个维度打分（可扫读性、成果优先于职责、岗位匹配、项目与技术表述、差异化、细节打磨），输出总分 + 按优先级排列的问题 + 改写示例，并把发现回写到职业档案与差距分析
- 新指令：`/CareerOS review resume`（含自然语言触发词）
- `SKILL.md` / `SKILL.zh-CN.md`：新增简历评估一节，并补指令表行

## [0.3.0] - 2026-09-08

### 新增

- 零基础课程示例（[`examples/course-zero/`](examples/course-zero/00-course-overview.md)）：总览 + 前两节课，展示课程如何适配完全零基础的用户
- 学习排期生成：按每周可投入时间生成逐周课程计划，写进课程总览

### 变更

- `SKILL.md` / `SKILL.zh-CN.md`：六轴能力雷达标准化（语言与框架、数据与存储、工程实践、架构与设计、领域知识、软技能）
- `SKILL.md` / `SKILL.zh-CN.md`：初 / 中 / 高三档水平锚点
- `SKILL.md` / `SKILL.zh-CN.md`：成长路径规划 —— 每个目标岗位给一条三项目串行路径（Foundation → Capability → Showcase）
- `SKILL.md` / `SKILL.zh-CN.md`：第四阶段增加课程排期步骤（0.3.0 版）
- CI：版本一致性校验（SKILL ↔ README 徽章 ↔ CHANGELOG）

## [0.2.0] - 2026-09-08

### 新增

- YAML front matter（name、description、version）
- 第四阶段 课程生成器 —— 边做边学的 Markdown 课程
- 指令参考、卡点救援协议、领域模板库三节
- 难度档位校准与里程碑反馈闭环
- 通过 `career-profile.md` 与课程进度实现状态持久化
- 领域模板库（[`templates/`](templates/README.md)）
- 课程示例（[`examples/course/`](examples/course/00-course-overview.md)）
- FAQ（[`FAQ.md`](FAQ.md)）
- CI 工作流：校验 front matter、链接与更新日志
- 行为准则、issue 模板、仓库横幅与社会预览图
- 贡献指南（[`CONTRIBUTING.md`](CONTRIBUTING.md)）
- 中英双语 README，含横幅、徽章、安装说明与新指令

## [0.1.0] - 2026-09-08

### 新增

- 项目初始骨架：仓库、README 说明、MIT LICENSE
