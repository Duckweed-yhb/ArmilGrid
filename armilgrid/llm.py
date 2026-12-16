"""LLM 客户端。只发一次 HTTP，不做重试包装，错误原样抛出。"""

import json
import urllib.error
import urllib.request

from .config import Config


class LLMError(RuntimeError):
    pass


def chat(messages: list[dict], tools: list[dict] | None, cfg: Config) -> dict:
    payload: dict = {
        "model": cfg.model,
        "messages": messages,
        "temperature": 0,
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {cfg.api_key}",
        # 不少网关前面挂 Cloudflare，默认的 Python-urllib UA 会被 1010 拦掉
        "User-Agent": "ArmilGrid/0.10 (+https://github.com/Duckweed-yhb/ArmilGrid)",
    }
    if cfg.session_header:
        headers[cfg.session_header] = cfg.session_id

    req = urllib.request.Request(
        url=cfg.base_url.rstrip("/") + "/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        raise LLMError(f"HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise LLMError(f"连不上 {cfg.base_url}: {exc.reason}") from exc

    try:
        return body["choices"][0]["message"]
    except (KeyError, IndexError) as exc:
        raise LLMError(f"返回格式不对: {body}") from exc
