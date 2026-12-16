"""一个本地服务：浏览器打开就有界面，不装框架、不打包。

选轮询不选 SSE/WebSocket：一轮对话才七八步，500ms 拉一次的状态接口
比长连接少一半代码，也不会有代理缓冲的坑。
"""

import json
import threading
import traceback
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .config import Config, load_env
from .loop import run
from .trace import load

WEB_DIR = Path(__file__).resolve().parent / "web"
RUNS_DIR = Path(__file__).resolve().parent.parent / "runs"
RUNS: dict[str, dict] = {}
_LOCK = threading.Lock()


def _safe_name(name: str) -> bool:
    return bool(name) and "/" not in name and "\\" not in name and ".." not in name


def list_runs() -> list[dict]:
    """runs/ 下每一次跑过的记录，新的在前。"""
    if not RUNS_DIR.exists():
        return []
    out = []
    for p in sorted(RUNS_DIR.glob("*.json"), reverse=True):
        try:
            steps, messages = load(p)
        except (OSError, ValueError):
            continue
        out.append({"name": p.name, "steps": len(steps), "messages": len(messages)})
    return out


def start_run(question: str, cfg: Config, out_dir: str = "runs") -> str:
    rid = uuid.uuid4().hex[:8]
    state: dict = {"question": question, "events": [], "done": False, "error": None}
    with _LOCK:
        RUNS[rid] = state

    def on_event(kind: str, payload: dict) -> None:
        state["events"].append({"type": kind, **payload})

    def work() -> None:
        try:
            run(question, cfg, out_dir=out_dir, on_event=on_event)
        except Exception as exc:  # 界面上要看到真实报错，不是白屏
            state["error"] = f"{type(exc).__name__}: {exc}"
            state["traceback"] = traceback.format_exc()
            state["events"].append({"type": "error", "text": state["error"]})
        finally:
            state["done"] = True

    threading.Thread(target=work, daemon=True).start()
    return rid


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args) -> None:  # 静音，控制台只看有用的
        pass

    def _send(self, code: int, body: str, ctype: str) -> None:
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")

    def do_GET(self) -> None:
        u = urlparse(self.path)
        qs = parse_qs(u.query)

        if u.path in ("/", "/index.html"):
            html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
            self._send(200, html, "text/html; charset=utf-8")
            return

        if u.path == "/api/state":
            rid = (qs.get("run_id") or [""])[0]
            state = RUNS.get(rid)
            if not state:
                self._json({"error": "没有这个 run"}, 404)
                return
            self._json(state)
            return

        if u.path == "/api/files":
            out = Path(__file__).resolve().parent.parent / "out"
            names = sorted(p.name for p in out.glob("*") if p.is_file()) if out.exists() else []
            self._json({"files": names})
            return

        if u.path == "/api/runs":
            self._json({"runs": list_runs()})
            return

        if u.path == "/api/trace":
            name = (qs.get("name") or [""])[0]
            if not _safe_name(name):
                self._json({"error": "只允许 runs/ 下的文件名"}, 400)
                return
            path = RUNS_DIR / name
            if not path.exists():
                self._json({"error": f"没有 {name}"}, 404)
                return
            try:
                steps, messages = load(path)
            except ValueError as exc:
                self._json({"error": f"读不了：{exc}"}, 500)
                return
            self._json({"name": name, "steps": steps, "messages": messages})
            return

        if u.path == "/api/file":
            name = (qs.get("name") or [""])[0]
            if not _safe_name(name):
                self._json({"error": "只允许 out/ 下的文件名"}, 400)
                return
            path = Path(__file__).resolve().parent.parent / "out" / name
            if not path.exists():
                self._json({"error": f"没有 {name}"}, 404)
                return
            self._json({"name": name, "content": path.read_text(encoding="utf-8")})
            return

        self._json({"error": "没有这个路径"}, 404)

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/run":
            self._json({"error": "没有这个路径"}, 404)
            return

        length = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._json({"error": "请求体不是 JSON"}, 400)
            return

        question = (body.get("question") or "").strip()
        if not question:
            self._json({"error": "问题不能为空"}, 400)
            return

        cfg = Config()
        if not cfg.ready():
            self._json({"error": "没有配置 LLM_API_KEY，先把 .env 填好"}, 400)
            return

        self._json({"run_id": start_run(question, cfg)})


def serve(port: int = 8770) -> None:
    load_env(".env")
    cfg = Config()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"ArmilGrid 界面：http://127.0.0.1:{port}")
    if not cfg.ready():
        print("提醒：还没配 LLM_API_KEY，界面上点发送会报错。")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
