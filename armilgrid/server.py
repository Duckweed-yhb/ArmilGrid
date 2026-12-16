"""一个本地服务：浏览器打开就有界面，不装框架、不打包。

选轮询不选 SSE/WebSocket：一轮对话才七八步，500ms 拉一次的状态接口
比长连接少一半代码，也不会有代理缓冲的坑。

一次会话一个工作区（runs/<时间戳>/）：
inbox 收用户上传的东西，out 放产物，data 放标尺。agent 只能在这个目录里走，
所以换台电脑、换个人用，都是同一套行为。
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
from .workspace import Workspace, find

WEB_DIR = Path(__file__).resolve().parent / "web"
RUNS_DIR = Path(__file__).resolve().parent.parent / "runs"
RUNS: dict[str, dict] = {}
_LOCK = threading.Lock()

MAX_UPLOAD = 8 * 1024 * 1024  # 单个文件 8MB，文本够用了


def _safe_name(name: str) -> bool:
    return bool(name) and "/" not in name and "\\" not in name and ".." not in name


def list_runs() -> list[dict]:
    """跑过的每一次，新的在前。会话目录和老的单文件 trace 都认。"""
    if not RUNS_DIR.exists():
        return []
    out = []
    for d in sorted([p for p in RUNS_DIR.iterdir() if p.is_dir()], reverse=True):
        t = d / "trace.json"
        if not t.exists():
            continue
        try:
            steps, messages = load(t)
        except (OSError, ValueError):
            continue
        ws = Workspace(d)
        out.append(
            {
                "name": d.name,
                "steps": len(steps),
                "messages": len(messages),
                "inbox": len(ws.files()),
            }
        )
    for p in sorted(RUNS_DIR.glob("*.json"), reverse=True):
        try:
            steps, messages = load(p)
        except (OSError, ValueError):
            continue
        out.append({"name": p.name, "steps": len(steps), "messages": len(messages), "inbox": 0})
    return out


def start_run(question: str, cfg: Config, ws: Workspace | None = None) -> str:
    rid = uuid.uuid4().hex[:8]
    state: dict = {
        "question": question,
        "session": ws.id() if ws else "",
        "events": [],
        "done": False,
        "error": None,
    }
    with _LOCK:
        RUNS[rid] = state

    def on_event(kind: str, payload: dict) -> None:
        state["events"].append({"type": kind, **payload})

    def work() -> None:
        try:
            run(question, cfg, on_event=on_event, ws=ws)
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

    def _body(self) -> bytes:
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_UPLOAD:
            return b""
        return self.rfile.read(length) if length else b""

    # ---------- 读 ----------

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

        if u.path == "/api/session":
            sid = (qs.get("session") or [""])[0]
            ws = find(RUNS_DIR, sid)
            if ws is None:
                self._json({"session": "", "inbox": [], "out": []})
                return
            self._json(ws.as_dict())
            return

        if u.path == "/api/files":
            sid = (qs.get("session") or [""])[0]
            ws = find(RUNS_DIR, sid)
            self._json(ws.as_dict() if ws else {"session": "", "inbox": [], "out": []})
            return

        if u.path == "/api/runs":
            self._json({"runs": list_runs()})
            return

        if u.path == "/api/trace":
            name = (qs.get("name") or [""])[0]
            if not name or "/" in name or "\\" in name or ".." in name:
                self._json({"error": "只允许 runs/ 下的名字"}, 400)
                return
            path = RUNS_DIR / name
            if path.is_dir():
                path = path / "trace.json"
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
            sid = (qs.get("session") or [""])[0]
            if not _safe_name(name):
                self._json({"error": "只允许产物目录下的文件名"}, 400)
                return
            ws = find(RUNS_DIR, sid)
            if ws is None:
                self._json({"error": "没有这个会话"}, 404)
                return
            path = ws.out / name
            if not path.exists():
                self._json({"error": f"没有 {name}"}, 404)
                return
            self._json({"name": name, "content": path.read_text(encoding="utf-8")})
            return

        self._json({"error": "没有这个路径"}, 404)

    # ---------- 写 ----------

    def do_POST(self) -> None:
        u = urlparse(self.path)
        qs = parse_qs(u.query)

        if u.path == "/api/session":
            ws = Workspace.create(RUNS_DIR)
            self._json(ws.as_dict())
            return

        if u.path == "/api/upload":
            sid = (qs.get("session") or [""])[0]
            name = (qs.get("name") or [""])[0]
            ws = find(RUNS_DIR, sid)
            if ws is None:
                self._json({"error": "没有这个会话，先建一个"}, 404)
                return
            data = self._body()
            if not data:
                self._json({"error": "文件是空的，或者超过了 8MB"}, 400)
                return
            saved = ws.write_inbox(name, data)
            if saved is None:
                self._json({"error": f"文件名不行：{name!r}"}, 400)
                return
            self._json({"saved": saved.name, **ws.as_dict()})
            return

        if u.path != "/api/run":
            self._json({"error": "没有这个路径"}, 404)
            return

        try:
            body = json.loads(self._body() or b"{}")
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

        # 没带会话就现开一个，让「打开就用」不需要先点「新建」
        ws = find(RUNS_DIR, (body.get("session") or "").strip()) or Workspace.create(RUNS_DIR)
        self._json({"run_id": start_run(question, cfg, ws), "session": ws.id()})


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
