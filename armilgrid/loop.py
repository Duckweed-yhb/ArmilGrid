"""一个循环：问模型 → 执行工具 → 把结果塞回去 → 再问，直到它不再调工具。"""

import json

from . import llm
from .config import Config
from .tools import REGISTRY, SCHEMAS
from .trace import Trace

SYSTEM = """你是 ArmilGrid，一个职业档案分析器。

规则：
- 只能通过工具读取真实文件，不要凭印象编造用户的情况。
- 需要知道某个目录里有什么时，调 read_docs，一次给一个目录。
- 同一个工具、同样的参数，不要重复调用。
- 拿到信息后直接给结论，先讲结论，再讲依据。
- 信息不够就说不够，不要补全成看起来完整的样子。"""


def run(question: str, cfg: Config | None = None, out_dir: str = "runs") -> str:
    cfg = cfg or Config()
    trace = Trace(out_dir)
    messages: list[dict] = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": question},
    ]

    for step in range(1, cfg.max_steps + 1):
        message = llm.chat(messages, tools=SCHEMAS, cfg=cfg)
        messages.append(message)

        calls = message.get("tool_calls") or []
        trace.add(step, "assistant", message.get("content"), [c["function"]["name"] for c in calls])

        if not calls:
            path = trace.save()
            print(f"[trace] {path}")
            return message.get("content") or ""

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

    path = trace.save()
    print(f"[trace] {path}")
    return "达到最大步数还没收敛，看 trace 里卡在哪一步。"
