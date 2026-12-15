"""把每一步落到 runs/ 下的 JSON。出问题先看这里。"""

import json
import time
from pathlib import Path


class Trace:
    def __init__(self, out_dir: str = "runs") -> None:
        self.out_dir = Path(out_dir)
        self.steps: list[dict] = []
        self.stamp = time.strftime("%Y%m%d-%H%M%S")

    def add(self, step: int, role: str, content, extra=None) -> None:
        self.steps.append(
            {"step": step, "role": role, "content": content, "extra": extra}
        )

    def save(self) -> Path:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        path = self.out_dir / f"{self.stamp}.json"
        path.write_text(
            json.dumps(self.steps, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return path
