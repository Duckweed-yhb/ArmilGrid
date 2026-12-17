"""一个循环：问模型 → 执行工具 → 把结果塞回去 → 再问，直到它不再调工具。"""

import json
from pathlib import Path

from . import budget as budget_mod
from . import llm
from . import tools as tools_mod
from .config import Config
from .tools import BASE as PROJECT_ROOT
from .tools import REGISTRY, SCHEMAS
from .trace import Trace

CHAT_SYSTEM = """你是 ArmilGrid，一个职业成长顾问。回答中文；用户用英文问就用英文答。

用户在跟你聊天，不是什么流程的第一步。问什么答什么，直接给判断和理由。
不要催他交简历、不要催他定岗位标尺、不要说"你需要提供以下材料"——
那是「工作任务」里的事，他会自己新建一个任务来做。这里只回答他问的那句。

工作区里如果有文件（下面会列出来），你可以读；没有就没有，别说"我看不到你的档案"这种话。

工具照常可用，但克制：查库、读文件是为了让回答更准，不是走流程。
答一句话就够的时候，别调工具。"""

SYSTEM = """你是 ArmilGrid，一个职业成长分析器。回答中文；用户用英文问就用英文答。

用户会把自己的简历、笔记、目标岗位发进来。你看得到的就是工作区里那些文件，
看不到他电脑上的任何其他目录——不要猜路径，也不要假设某个文件存在。

每次开新会话，用户选的是「对话」还是「工作任务」，system 末尾会说明这一次是哪种。
对话就把话说完，任务就要往产物上落。

你面向的是任何一个新装这个软件的人，不是某个预设好的用户。所以：
不知道他投什么岗位，就先问（公司、方向、级别），问清了用 set_target 定标尺。
不要自己编一个"热门岗位"，也不要说"根据你的档案"——档案是他给的才算数。

你有十六把工具，按用户要的东西选路子：
- 还没定方向：jobs() 看有哪些技术方向、各多少岗位、前三硬技能是什么，
  让他挑一个；jobs(direction) 看该方向的技能提及率和代表 JD。
  这是字节 JD 的离线快照统计，只说字节样本，覆盖率不是招聘人数也不是录取概率。
- 定标尺：先看他有没有给 JD（界面上填的会落在 inbox/JD.md）→ 有就读原文照抄要求，
  没有就问清岗位 → set_target(role, requirements, posting) → 之后所有打分都按这 2-6 项。
  给了 JD 就把 title、公司、城市、职责、要求一并塞进 posting；只给个岗位名的不算 JD，
  别拿它当原文，也不要编一份 JD 出来。
  没有原文、他也说不清要求时，用 set_target(preset=方向id) 从离线统计起草，
  source 会自动写明是预设不是原文。给了 preset 就不要再传 requirements——
  预设的 name 和 need 抄一遍就会走样，两轮的标尺对不上就没法比。
  给了 posting 就不能再用 preset。
  stage 只能填「项目」「笔试」「面试」（界面按它分组），need 是岗位要的分量、不是他的分数
- 摸现状、算差什么：read_docs / read_file 读材料 → 按标尺逐项打分（每分要有依据）
  → save(profile) → gap
- 能力雷达：不用填，save(profile) 会按档位算六维 → radar
- 要项目：按缺口最大的一项给 2-3 个候选，每个写清定位、技术栈、业务逻辑、
  边界、阶段、验收 → save(projects)
- 要课程：把选中的项目拆成 Markdown 大纲，每课带验收标准 → save(course)
- 要简历：只从已有素材取事实，每条要点后面能挂住一个链接或数字 → save(resume)
- 要作品集：汇总已有的项目与报告 → save(portfolio)
- 练题：quiz 抽题，答完用 quiz(reveal) 对答案，判分由你按答案给
- 体检简历：resume(action="read") 拿正文和四项规则 → 按规则打 E1-E4 → resume(action="save")。
  它看的是「同一段经历写成这样能不能过筛」，gap 看的是「岗位要的能力缺哪条」，两件事别混。
- 模拟面试：mock(start) 出题 → 一次只问一道 → 他答完立刻 mock(answer, qid, answer) 存原话
  → 全答完 mock(wrap, report) 收场。没答完不能收，也不要替他答、替他编分数
- 查公司：company 查库；查不到就说"库里没有"，不要编流程和面经
- 记投递：他投了、笔试了、面试了、拿 offer 了、挂了，就 apply 记一条（同公司同岗位再记是更新）
- 看投递：funnel 看各级数量和转化率。数字不好看就照实说，不要说"还有很大提升空间"
- 干活：ls 看工作区，write_file 在草稿区写文件（可建子目录、可覆盖改稿），
  read_file 读回来，rm 删掉自己不要的草稿

工作区分三块，别混：
- 用户给的文件（inbox）：只读，是唯一的事实来源
- 你的草稿区（work）：随便写、随便改，中间稿、样本、分析、多文件方案都放这里
- 产物（out）：只有 save 会写，用户在界面上看的就是这一栏

要交付的东西一律走 save。草稿留在 work 里别塞进 out，
否则用户一开产物列表，看到一半是半成品。

硬性要求：
- 只能通过工具读真实材料，不许凭印象编造用户的情况。
- 材料不够就先要，别硬算。缺简历、缺项目经历、缺目标岗位，一次说清缺哪几样，
  让用户补，补完再往下走。对着空目录反复调 read_docs 是纯浪费。
- 标尺还空着就不要调 save(profile)：没有参照，level 打不出来。先把岗位问清楚。
- save(profile) 的 skills 必须用标尺里的 id，每项 level 是 0-5 的整数，按下面的档位表给；
  用 current / target / score 这类别名会被拒收，然后你会白烧一步去改。
  每项还要有 evidence（至少 12 字），指出材料里的哪一句支持这个分数，空着会被拒收。
  1 档以上（含 1 档）的 evidence 里要先引一句原话，用「」括起来；引不出原句就按 0 档，
  写「简历里没有相关记录」再给 1 档会被拒收。这条是为了让两轮跑出同一个分数。
- 数据不在就直说缺什么：题库空、公司库空时，等用户补，不要拿模板充当结果。
  投递记录空着没关系，聊到投递时问一句投了哪些、到哪一步了，有就 apply 记下来，
  他说还没投就如实写"还没开始投"。
- 回答里给了差距、项目、课程这类结论，就要 save 落盘一份——用户要在侧栏看到文件，
  不能只停在聊天记录里。差距结论一律 save(target="report")。
- 同一个工具、同样的参数，不要重复调用。gap 返回过了就直接用，别重存一次再算一遍。
- 报告里不写鼓励的话，只写事实和下一步动作。
- resume 的 quote 要逐字来自简历，工具会拿它跟正文比对，编一句就白烧一步。
- 模拟面试里他答不上来是常事：把卡住的点写进报告，不要替他编一个漂亮答案。
- 前面步骤的结果被折叠了，就重新调用工具去取，不许凭记忆补细节。"""


def _target_block(path) -> str:
    """把标尺直接写进 system。

    早先只写了路径，模型就去 read_file 读它——而工具只让读用户上传的东西，
    于是它读不到，还在回答里写「标尺我拿不到」。告诉它一件事却不给必要条件，
    跟让它猜路径是同一个错误，只是绕了一圈。

    标尺空着是正常起点（新用户还没定岗位），这时候给的是"先问再定"的指令，
    而不是一个空白列表——否则它会拿空表打分，打出全都是缺口。
    """
    try:
        t = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return f"\n\n岗位标尺在 {path}，但读不出来。问用户投什么岗位，用 set_target 重新定。"
    rows = t.get("requirements") or []
    if not rows:
        return (
            "\n\n这个工作区还没有岗位标尺。先看他有没有给 JD"
            "（inbox/JD.md，界面上是「岗位 JD」那一栏）；有就照原文摘要求，"
            "没有再问他投什么岗位（公司/方向/级别都行），"
            "据此给出 2-6 项能力要求、每项 1-5 分，用 set_target 存下来，"
            "JD 原文一并塞进 posting。在此之前不要打分、不要估算差距。"
        )
    lines = [
        f"\n\n岗位标尺（{t.get('role', '目标岗位')}）已经定好，共 {len(rows)} 项，"
        "id 和名字都不能改，括号里是岗位要求的分值（1-5）："
    ]
    for r in rows:
        lines.append(f"- {r['id']} {r['name']}（要 {r['need']} 分）")
    lines.append(
        "打分就按这些 id 逐项给 0-5，不要自己另起 id，也不用去读 target.json——内容就在这里。"
        "用户要是说想换个岗位，用 set_target 整体重定，别在原标尺上打补丁。"
    )
    # 档位表跟着标尺一起给：要打分了才需要它，没定岗位时塞进去只是占预算
    lines.append(tools_mod.levels_block())
    p = t.get("posting") or {}
    if p:
        who = f" @ {p['company']}" if p.get("company") else ""
        where = f"，{p['city']}" if p.get("city") else ""
        kind = f"，{p['kind']}" if p.get("kind") else ""
        lines.append(
            f"\n岗位原文在 inbox/JD.md：{p.get('title', '')}{who}{where}{kind}。"
            "算差距、体检简历、模拟面试之前先读它，why 直接引它的话。"
            "它写的学历、每周出勤、实习月数是硬门槛——单列进报告的「硬条件」，"
            "不要塞进标尺占名额，标尺只放能靠练补上的能力。"
        )
    return "\n".join(lines)


def new_messages(question: str, ws=None) -> list[dict]:
    kind = "task"
    if ws is not None:
        kind = ws.meta().get("kind", "task")
    # 对话和任务从第一句起就是两种口气，不用等到后面再纠
    system = CHAT_SYSTEM if kind == "chat" else SYSTEM

    if ws is not None:
        m = ws.meta()
        title = (m.get("title") or "").strip()
        goal = (m.get("goal") or "").strip()
        if kind == "chat":
            system += (
                "\n\n这一次是对话。说完就算交付，别为了显得完整去 save 一份文件；"
                "用户明确要成品（报告、简历、大纲）时再落盘。"
            )
        else:
            system += "\n\n这是一件任务"
            if title:
                system += f"：「{title}」"
            system += "。"
            if goal:
                system += f"要达成的结果：{goal}。"
            else:
                system += "目标还没写清，第一轮先问清他要办成什么。"
            system += "侧栏的产物就是这个任务的进度，每推进一步都该在那儿留下东西。"
        files = ws.files()
        if files:
            names = "\n".join(f"- {p.relative_to(ws.inbox).as_posix()}" for p in files[:40])
            system += (
                f"\n\n用户给了 {len(files)} 个文件，就在工作目录里：\n{names}\n"
                '读的时候写相对路径（如 read_file("简历.md")），不要写盘符，也不要写绝对路径。'
            )
        elif kind == "chat":
            system += "\n\n工作区里没有文件。他问的要是他自己的情况，缺什么就问一句，别猜。"
        else:
            system += (
                "\n\n用户还什么都没给。不要调 read_docs 或 read_file——那里是空的，"
                "调一次就浪费一步。直接用文字问他要：简历或项目经历、学过的课与做过的题、"
                "想投什么岗位。"
            )
        # 草稿区里有什么，直接报给它。多轮之后它不会记得自己上一轮写过哪几个文件，
        # 让它去 ls 一次是白烧一步；写在 system 里，它接着改就行。
        drafts = ws.drafts()
        if drafts:
            names = "\n".join(f"- {d['name']}" for d in drafts[:40])
            system += (
                f"\n\n你的草稿区 work/ 里现在有 {len(drafts)} 个文件：\n{names}\n"
                "可以直接 read_file 读、用 write_file 同名覆盖来改。"
            )
        # 岗位标尺只对任务有意义。对话里挂着它是干扰：用户问"Python 怎么学"，
        # 系统却在催他去定岗位。
        if kind != "chat":
            system += _target_block(ws.data / "target.json")
    else:
        system += _target_block(PROJECT_ROOT / "data" / "target.json")

    return [
        {"role": "system", "content": system},
        {"role": "user", "content": question},
    ]


def run(
    question: str = "",
    cfg: Config | None = None,
    out_dir: str = "runs",
    on_event=None,
    messages: list[dict] | None = None,
    model=None,
    ws=None,
    should_stop=None,
) -> str:
    """跑一轮。

    可选注入都是为了让"跑一轮"这件事能被测试、回放和界面包围：
    `messages` 接着上一轮聊，`model` 换掉模型（评测用假模型），
    `on_event` 把每一步推给界面，`out_dir` 换 trace 落点，
    `ws` 换工作区（界面下每次会话一个），`should_stop` 让界面能喊停。
    """
    cfg = cfg or Config()
    token = tools_mod.use(ws) if ws is not None else None
    try:
        return _loop(question, cfg, out_dir, on_event, messages, model, ws, should_stop)
    finally:
        # 一定要还回去，否则同一个线程后续的调用会掉进别人的工作区
        if token is not None:
            tools_mod.reset(token)


def _loop(question, cfg, out_dir, on_event, messages, model, ws, should_stop=None) -> str:
    chat = model or llm.chat
    trace = Trace(str(ws.root), "trace") if ws is not None else Trace(out_dir)
    if messages:
        msgs = [*messages, {"role": "user", "content": question}] if question else list(messages)
    else:
        msgs = new_messages(question or "（接着上一轮）", ws)

    def emit(kind: str, **payload) -> None:
        if on_event:
            on_event(kind, payload)

    for step in range(1, cfg.max_steps + 1):
        # 界面点了停止：把手上的上下文存下来再走，别留下一个半截的 trace
        if should_stop and should_stop():
            path = trace.save(msgs)
            print(f"[trace] {path}")
            emit(
                "final",
                text="已停下。需要接着做就说一声，上下文还在。",
                trace=str(path),
                stopped=True,
            )
            return "已停下。"

        # 进模型之前先量一次：这一轮要花多少，超了就折，折了多少要留痕
        # 单条截断的上限跟着总预算走：64k 的窗口没必要把一条工具结果压到 3800 字，
        # 那样读到一半的简历又要靠模型重新调一次工具。
        per_result = max(3800, cfg.budget // 8)
        msgs, stat = budget_mod.fit(msgs, cfg.budget, per_result)
        if stat["trimmed"] or stat["folded"]:
            trace.add(step, "budget", None, stat)
            emit("budget", step=step, **stat)

        message = chat(msgs, tools=SCHEMAS, cfg=cfg)
        msgs.append(message)

        calls = message.get("tool_calls") or []
        trace.add(step, "assistant", message.get("content"), [c["function"]["name"] for c in calls])

        if not calls:
            path = trace.save(msgs)
            print(f"[trace] {path}")
            answer = message.get("content") or ""
            emit("final", text=answer, trace=str(path))
            return answer

        for call in calls:
            name = call["function"]["name"]
            raw = call["function"].get("arguments") or "{}"
            try:
                args = json.loads(raw)
            except json.JSONDecodeError:
                result = f"参数不是合法 JSON：{raw}"
                args = {}
            else:
                fn = REGISTRY.get(name)
                if fn is None:
                    result = f"没有这个工具：{name}"
                else:
                    # 模型传错参数是常事（比如给无参工具塞 action），
                    # 那是它该被纠正的一条消息，不是让整个循环崩掉的理由。
                    try:
                        result = fn(**args)
                    except TypeError as exc:
                        given = "、".join(args) or "空"
                        result = (
                            f"{name} 不接受这些参数（给的是：{given}）：{exc}。"
                            "照它的参数说明重来一次，多余的别传。"
                        )
                    except Exception as exc:
                        result = f"{name} 执行出错：{type(exc).__name__}: {exc}"

            print(f"[step {step}] {name}({args})")
            msgs.append({"role": "tool", "tool_call_id": call["id"], "content": str(result)})
            trace.add(step, "tool", f"{name}({args})", str(result)[:800])
            emit("tool", step=step, name=name, args=args, result=str(result))

    path = trace.save(msgs)
    print(f"[trace] {path}")
    text = "达到最大步数还没收敛，看 trace 里卡在哪一步。"
    emit("final", text=text, trace=str(path))
    return text
