"""配置。全部走环境变量，不引入配置库。"""

import os
from pathlib import Path


def load_env(path: str = ".env") -> None:
    """读一个 KEY=VALUE 的 .env，已存在的环境变量不覆盖。"""
    p = Path(path)
    if not p.exists():
        return
    for raw in p.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())


class Config:
    def __init__(self) -> None:
        self.base_url = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com/v1")
        self.api_key = os.environ.get("LLM_API_KEY", "")
        self.model = os.environ.get("LLM_MODEL", "deepseek-chat")
        self.max_steps = int(os.environ.get("MAX_STEPS", "8"))
        self.budget = int(os.environ.get("MAX_TOKENS", "24000"))

    def ready(self) -> bool:
        return bool(self.api_key)

