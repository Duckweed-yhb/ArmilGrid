"""一个循环：问模型 → 执行工具 → 把结果塞回去 → 再问，直到它不再调工具。"""

import json

from . import llm
from .config import Config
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
- 数据不在就直说缺什么：题库空、公司库空、没有投递记录时，等用户补，不要拿模板充当结果。
- 同一个工具、同样的参数，不要重复调用。
- 报告里不写鼓励的话，只写事实和下一步动作。"""


def run(
    question: str,
    cfg: Config | None = None,
    out_dir: str = "runs",
    on_event=None,
) -> str:
    cfg = cfg or Config()
    trace = Trace(out_dir)
    messages: list[dict] = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": question},
    ]

    def emit(kind: str, **payload) -> None:
        if on_event:
            on_event(kind, payload)

    for step in range(1, cfg.max_steps + 1):
        message = llm.chat(messages, tools=SCHEMAS, cfg=cfg)
        messages.append(message)

        calls = message.get("tool_calls") or []
        trace.add(step, "assistant", message.get("content"), [c["function"]["name"] for c in calls])

        if not calls:
            path = trace.save()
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
            messages.append(
                {"role": "tool", "tool_call_id": call["id"], "content": str(result)}
            )
            trace.add(step, "tool", f"{name}({args})", str(result)[:800])
            emit("tool", step=step, name=name, args=args, result=str(result))

    path = trace.save()
    print(f"[trace] {path}")
    text = "达到最大步数还没收敛，看 trace 里卡在哪一步。"
    emit("final", text=text, trace=str(path))
    return text
