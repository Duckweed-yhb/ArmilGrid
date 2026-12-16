"""配置。全部走环境变量，不引入配置库。"""

import os
from pathlib import Path

# 数字项的范围。界面上填错了不该把程序弄成跑不动，
# 也不该让一个手滑的 240000000 把上游一次打回 400。
STEPS_MIN, STEPS_MAX = 1, 60
BUDGET_MIN, BUDGET_MAX = 4000, 2_000_000

# 默认预算按 64k 窗口算。早先写的 24000 是照着小窗口的模型定的，
# 放到长上下文模型上会过早折叠历史，看起来像"它忘了前面说过什么"。
DEFAULT_BUDGET = 65536
DEFAULT_STEPS = 12


def _bound(raw: str | None, default: int, low: int, high: int) -> int:
    """读一个整数并夹到范围内。读不出来就用默认值，不抛。"""
    try:
        value = int(str(raw).strip())
    except (TypeError, ValueError):
        return default
    return max(low, min(high, value))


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
        self.max_steps = _bound(os.environ.get("MAX_STEPS"), DEFAULT_STEPS, STEPS_MIN, STEPS_MAX)
        self.budget = _bound(os.environ.get("MAX_TOKENS"), DEFAULT_BUDGET, BUDGET_MIN, BUDGET_MAX)
        # 有些网关要求一个会话标识头（OpenCode Go 的 x-opencode-session），没有就 400。
        # 大多数接口不需要，所以默认空着，不主动发。
        self.session_header = os.environ.get("LLM_SESSION_HEADER", "").strip()
        self.session_id = os.environ.get("LLM_SESSION_ID", "armilgrid").strip() or "armilgrid"

    def ready(self) -> bool:
        return bool(self.api_key)

