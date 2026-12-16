"""把一次运行完整落到 runs/ 下的一个 JSON：过程 + 上下文。

为什么两样都存：

`steps` 是给人看的——第几步、调了什么、返回了什么。
`messages` 是给模型看的——这一轮的完整对话，恢复时原样喂回去。
只存过程，能复盘不能续聊；只存上下文，看得见字但看不出为什么。

一个文件装两样，回放时只需要一个路径。
"""

import json
import time
from pathlib import Path


class Trace:
    def __init__(self, out_dir: str = "runs", name: str = "") -> None:
        self.out_dir = Path(out_dir)
        # 会话模式下叫 trace.json，就在会话目录里；一次性跑还是时间戳。
        self.stamp = name or time.strftime("%Y%m%d-%H%M%S")
        self.steps: list[dict] = []

    def add(self, step: int, role: str, content, extra=None) -> None:
        self.steps.append({"step": step, "role": role, "content": content, "extra": extra})

    def save(self, messages: list[dict] | None = None) -> Path:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        path = self.out_dir / f"{self.stamp}.json"
        payload: dict = {"steps": self.steps}
        if messages is not None:
            payload["messages"] = messages
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return path


def load(path: str | Path) -> tuple[list[dict], list[dict]]:
    """读回一次运行：返回 (steps, messages)。老格式（纯数组）也能读。"""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data, []
    return data.get("steps", []), data.get("messages", [])
