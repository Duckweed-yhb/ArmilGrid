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


def save_env(updates: dict[str, str], path: str = ".env") -> None:
    """把键写进 .env：已有的替换，没有的追加，注释和别的键原样留着。

    界面上改配置走这里。写完同时更新 os.environ，免得要重启才生效。
    """
    p = Path(path)
    lines = p.read_text(encoding="utf-8").splitlines() if p.exists() else []
    keep: list[str] = []
    seen: set[str] = set()
    for raw in lines:
        s = raw.strip()
        if not s or s.startswith("#") or "=" not in s:
            keep.append(raw)
            continue
        key = s.partition("=")[0].strip()
        if key in updates:
            keep.append(f"{key}={updates[key]}")
            seen.add(key)
        else:
            keep.append(raw)
    for key, value in updates.items():
        if key not in seen:
            keep.append(f"{key}={value}")
    p.write_text("\n".join(keep) + "\n", encoding="utf-8")
    for key, value in updates.items():
        os.environ[key] = value


class Config:
    def __init__(self) -> None:
        self.base_url = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com/v1")
        self.api_key = os.environ.get("LLM_API_KEY", "")
        self.model = os.environ.get("LLM_MODEL", "deepseek-chat")
        self.max_steps = int(os.environ.get("MAX_STEPS", "8"))
        self.budget = int(os.environ.get("MAX_TOKENS", "24000"))
        # 有些网关要求一个会话标识头（OpenCode Go 的 x-opencode-session），没有就 400。
        # 大多数接口不需要，所以默认空着，不主动发。
        self.session_header = os.environ.get("LLM_SESSION_HEADER", "").strip()
        self.session_id = os.environ.get("LLM_SESSION_ID", "armilgrid").strip() or "armilgrid"
        # 用户档案在哪。不给的话，模型会去猜 '/'、'/home'、'/Users'，
        # 实测一轮能烧掉六步全在猜路径，一句正经话没写。
        self.docs_root = os.environ.get("ARMIL_DOCS", "").strip()

    def ready(self) -> bool:
        return bool(self.api_key)

