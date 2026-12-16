"""上下文预算。模型的窗口是有限的，工具返回是无限的。

三条规矩，按顺序执行：

1. **单条先截断**。一条工具结果超过 `PER_RESULT` 字，留头留尾、中间写省略了多少。
2. **总量还超，从最旧的开始折叠**。把早期工具结果替换成一行占位符。
3. **system 和第一条用户消息永不折叠**。那是"我是谁"和"要干什么"，
   动了它们，模型就不知道自己是谁在回答什么。

折叠不是丢弃。原文一直在 `runs/` 的 trace 里，折叠只改变模型看到的东西。
真出了问题，人去看 trace，不是去问模型"你还记得吗"。

字数换 token 用的是粗估：中日韩字符算 1，其余 3 字符算 1。
比真实分词偏保守，宁可早点折叠，不要上游报 400。
"""

KEEP_HEAD = 2
PLACEHOLDER = "〔此步结果已折叠，原文在 trace 里。需要细节请重新调用工具，别凭记忆回答。〕"


def estimate(text: str) -> int:
    """粗估 token 数。中文字符按 1，其他按 3 字符 1 个。"""
    if not text:
        return 0
    wide = sum(1 for ch in text if ord(ch) > 0x2E7F)
    narrow = len(text) - wide
    return wide + narrow // 3 + 1


def trim(text: str, limit: int = 3800) -> str:
    """单条截断：留头 3/4、留尾 1/8，中间写明省略多少。"""
    if len(text) <= limit:
        return text
    head = limit * 3 // 4
    tail = limit // 8
    cut = len(text) - head - tail
    return f"{text[:head]}\n…（中间省略 {cut} 字，原文在 trace 里）…\n{text[-tail:]}"


def fit(messages: list[dict], budget: int = 24000, per_result: int = 3800) -> tuple:
    """把消息压进预算。返回 (新消息列表, 统计)。不改动传入的列表。"""
    out = [dict(m) for m in messages]
    before = sum(estimate(m.get("content") or "") for m in out)

    trimmed = 0
    for m in out:
        if m.get("role") != "tool":
            continue
        content = m.get("content") or ""
        shorter = trim(content, per_result)
        if shorter != content:
            m["content"] = shorter
            trimmed += 1

    folded = 0
    total = sum(estimate(m.get("content") or "") for m in out)
    for m in out[KEEP_HEAD:]:  # system 和第一条 user 不参与
        if total <= budget:
            break
        if m.get("role") != "tool" or m.get("content") == PLACEHOLDER:
            continue
        total -= estimate(m.get("content") or "")
        m["content"] = PLACEHOLDER
        total += estimate(PLACEHOLDER)
        folded += 1

    after = sum(estimate(m.get("content") or "") for m in out)
    return out, {
        "tokens_before": before,
        "tokens_after": after,
        "trimmed": trimmed,
        "folded": folded,
    }
