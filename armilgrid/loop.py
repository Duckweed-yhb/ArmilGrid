"""一个循环：问模型 → 执行工具 → 把结果塞回去 → 再问，直到它不再调工具。"""

import json

from . import budget as budget_mod
from . import llm
from .config import Config
from .tools import BASE as PROJECT_ROOT
from .tools import REGISTRY, SCHEMAS
from .trace import Trace

SYSTEM = """你是 ArmilGrid，一个职业成长分析器。回答中文。

你有八把工具，按用户要的东西选路子：
- 摸清现状、算差什么：read_docs / read_file 读档案 → 按 R1-R6 打分（每分要有依据）
  → save(profile) → gap
- 能力雷达：profile 里带 radar 六维（0-10）→ radar
- 要项目：按缺口最大的一项给 2-3 个候选，每个写清定位、技术栈、业务逻辑、
  边界、阶段、验收 → save(projects)
- 要课程：把选中的项目拆成 Markdown 大纲，每课带验收标准 → save(course)
- 要简历：只从已有素材取事实，每条要点后面能挂住一个链接或数字 → save(resume)
- 要作品集：汇总 out/ 下已有的项目与报告 → save(portfolio)
- 练题：quiz 抽题，答完用 quiz(reveal) 对答案，判分由你按答案给
- 查公司：company 查库；查不到就说"库里没有"，不要编流程和面经
- 看投递：funnel

硬性要求：
- 只能通过工具读真实数据，不许凭印象编造用户的情况。
- save(profile) 的 skills 必须用 data/target.json 的 id（R1-R6），每项 level 是 0-5 的整数；
  用 current / target / score 这类别名会被拒收，然后你会白烧一步去改。
- 数据不在就直说缺什么：题库空、公司库空、没有投递记录时，等用户补，不要拿模板充当结果。
- 同一个工具、同样的参数，不要重复调用。gap 返回过了就直接用，别重存一次再算一遍。
- 报告里不写鼓励的话，只写事实和下一步动作。
- 前面步骤的结果被折叠了，就重新调用工具去取，不许凭记忆补细节。"""


def new_messages(question: str, docs_root: str = "") -> list[dict]:
    system = SYSTEM
    if docs_root:
        system += (
            f"\n\n用户档案的根目录是：{docs_root}\n"
            "读档案一律用这个绝对路径。不要猜 '/'、'/home'、'/Users'、'./docs' 这类路径，"
            "猜一次就是浪费一步。"
        )
    system += (
        f"\n\n能力标尺在 {PROJECT_ROOT / 'data' / 'target.json'}，要对照 R1-R6 的分数要求就读它，"
        "别去猜它可能在哪个子目录里。"
    )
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
) -> str:
    """跑一轮。

    四个可选注入，都是为了让"跑一轮"这件事能被测试和回放包围：
    `messages` 接着上一轮聊，`model` 换掉模型（评测用假模型），
    `on_event` 把每一步推给界面，`out_dir` 把 trace 写到别处。
    """
    cfg = cfg or Config()
    chat = model or llm.chat
    trace = Trace(out_dir)
    if messages:
        msgs = [*messages, {"role": "user", "content": question}] if question else list(messages)
    else:
        msgs = new_messages(question or "（接着上一轮）", cfg.docs_root)

    def emit(kind: str, **payload) -> None:
        if on_event:
            on_event(kind, payload)

    for step in range(1, cfg.max_steps + 1):
        # 进模型之前先量一次：这一轮要花多少，超了就折，折了多少要留痕
        msgs, stat = budget_mod.fit(msgs, cfg.budget)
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
                result = fn(**args) if fn else f"没有这个工具：{name}"

            print(f"[step {step}] {name}({args})")
            msgs.append({"role": "tool", "tool_call_id": call["id"], "content": str(result)})
            trace.add(step, "tool", f"{name}({args})", str(result)[:800])
            emit("tool", step=step, name=name, args=args, result=str(result))

    path = trace.save(msgs)
    print(f"[trace] {path}")
    text = "达到最大步数还没收敛，看 trace 里卡在哪一步。"
    emit("final", text=text, trace=str(path))
    return text
