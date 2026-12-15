"""一个循环：问模型 → 执行工具 → 把结果塞回去 → 再问，直到它不再调工具。"""

import json

from . import llm
from .config import Config
from .tools import REGISTRY, SCHEMAS
from .trace import Trace

SYSTEM = """你是 ArmilGrid，一个职业档案分析器。回答中文。

工作方式（顺序不固定，按情况自己判断）：
1. read_docs 看目录，read_file 读真正相关的文件。别一次读十几个，先挑最像档案的。
2. 按 R1-R6 给自己打 0-5 分。每一分都要有依据：哪份文件哪一行说了什么。
3. 没有证据的能力，按 0 算，并在 evidence 里写"无证据"。不要因为听起来该会就算会。
4. save(target="profile") 存自评，然后调 gap 看差多少。
5. save(target="report") 存报告，三段：现状、目标、差距。差距按缺口从大到小排。

硬性要求：
- 只能通过工具读真实文件，不许凭印象编造用户的情况。
- 同一个工具、同样的参数，不要重复调用。
- 报告里不写鼓励的话，不写"相信你一定能行"，只写事实和下一步动作。"""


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
