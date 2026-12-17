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

from . import config, tools
from .config import Config, load_env, save_env
from .loop import new_messages, run
from .paths import bundle_dir, env_file, home
from .trace import load
from .workspace import TEMPLATE, Workspace, find, short_name

# 页面是只读资源（打包后在解包目录里），runs 和 .env 是可写数据（可能在 %APPDATA%）
WEB_DIR = bundle_dir() / "armilgrid" / "web"
if not WEB_DIR.is_dir():  # 开发时 __file__ 就在 armilgrid/ 里
    WEB_DIR = Path(__file__).resolve().parent / "web"
RUNS_DIR = home() / "runs"
ROOT = home()
RUNS: dict[str, dict] = {}
STOPS: dict[str, threading.Event] = {}
_LOCK = threading.Lock()

MAX_UPLOAD = 8 * 1024 * 1024  # 单个文件 8MB，文本够用了


def _safe_name(name: str) -> bool:
    return bool(name) and "/" not in name and "\\" not in name and ".." not in name


def _title(messages: list[dict]) -> str:
    """拿用户问的第一句话压成短名字。没有就空着，界面显示时间。"""
    for m in messages:
        if m.get("role") == "user":
            text = " ".join(str(m.get("content") or "").split())
            if text:
                return short_name(text)
    return ""


def list_runs() -> list[dict]:
    """所有会话，新的在前。

    刚建的会话还没有 trace，也要列出来——不然用户点了「新建对话」，
    回头在列表里找不到，会以为没建成。
    """
    if not RUNS_DIR.exists():
        return []
    out = []
    for d in sorted([p for p in RUNS_DIR.iterdir() if p.is_dir()], reverse=True):
        t = d / "trace.json"
        steps: list = []
        messages: list = []
        if t.exists():
            try:
                steps, messages = load(t)
            except (OSError, ValueError):
                pass
        ws = Workspace(d)
        m = ws.meta()
        out.append(
            {
                "name": d.name,
                "kind": m.get("kind", "task"),
                "goal": m.get("goal", ""),
                "title": m.get("title") or _title(messages),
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
        out.append(
            {
                "name": p.name,
                "kind": "task",
                "goal": "",
                "title": _title(messages),
                "steps": len(steps),
                "messages": len(messages),
                "inbox": 0,
            }
        )
    return out


def _history(ws: Workspace | None) -> list[dict] | None:
    """上一轮存下来的上下文，留着接着聊。

    只换掉 system：里头写了这次收件箱有哪几个文件，可能已经变了。
    其余消息（assistant 的 tool_calls、tool 的结果）原样带回去——
    少了它们，模型会看到一个"只有结论、没有根据"的对话。
    """
    if ws is None:
        return None
    t = ws.root / "trace.json"
    if not t.exists():
        return None
    try:
        _, messages = load(t)
    except (OSError, ValueError):
        return None
    if len(messages) < 2:
        return None
    return [new_messages("", ws)[0], *messages[1:]]


def _stage_map() -> dict[str, str]:
    """仓库根 data/target.json 里的 id → stage，用来补齐旧会话快照。"""
    path = ROOT / "data" / "target.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {
        str(r.get("id")): r["stage"]
        for r in data.get("requirements") or []
        if r.get("id") and r.get("stage")
    }


def goal_view(ws: Workspace | None) -> dict:
    """目标面板：岗位要什么（标尺）+ 我这轮被评成什么水平。

    target.json 里 need 是岗位要求的分值，不是用户的分数；用户的分只从
    out/profile.json 来，那是模型读完材料给的。没有 profile 就只报要求，
    数字位置留空——不拿 0 假装"评估过，你是零分"。
    """
    if ws is None:
        return {"error": "还没有会话"}
    path = ws.data / "target.json"
    if not path.exists():
        return {"error": "这个会话里没有 target.json"}
    try:
        target = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return {"error": f"target.json 读不了：{exc}"}

    # 会话里的 target.json 是建会话时的快照。标尺加了新字段（比如 stage）
    # 旧会话就没有，按 id 从仓库根的那份补齐，不动会话自己的 need。
    stages = _stage_map()

    mine: dict[str, dict] = {}
    prof = ws.out / "profile.json"
    if prof.exists():
        try:
            data = json.loads(prof.read_text(encoding="utf-8"))
            for s in data.get("skills") or []:
                if s.get("id") is not None:
                    mine[str(s["id"])] = s
        except (OSError, ValueError, TypeError):
            mine = {}

    rows = []
    for r in target.get("requirements") or []:
        need = int(r.get("need") or 0)
        item = mine.get(str(r.get("id"))) or {}
        lv = None if not item else int(item.get("level") or 0)
        rows.append(
            {
                "id": r.get("id"),
                "name": r.get("name"),
                "need": need,
                "stage": r.get("stage") or stages.get(str(r.get("id")), ""),
                "why": r.get("why", ""),
                "mine": lv,
                # 依据跟着分数走：界面上悬停能看到这个分是拿哪句话打的
                "evidence": str(item.get("evidence") or ""),
                "gap": None if lv is None else max(0, need - lv),
            }
        )

    scored = [r for r in rows if r["gap"] is not None]
    total = sum(r["gap"] for r in scored) if scored else None
    # 现在该补的：缺口最大的一条，同分取要求更高的
    focus = max(scored, key=lambda r: (r["gap"], r["need"]), default=None)

    # 按回路分层聚合：项目一组、笔试一组，各自还差多少
    groups = []
    for name in dict.fromkeys(r["stage"] for r in rows if r["stage"]):
        rs = [r for r in rows if r["stage"] == name]
        g = [r["gap"] for r in rs if r["gap"] is not None]
        groups.append(
            {"name": name, "gap": sum(g) if g else None, "ids": [r["id"] for r in rs]}
        )

    # JD 只回摘要那几栏：面板上一行放公司、城市、类型就够，
    # 职责和要求十几条回过去，界面也得再折一次。
    p = target.get("posting") or {}
    posting = None
    if p:
        posting = {
            "title": p.get("title", ""),
            "company": p.get("company", ""),
            "city": p.get("city", ""),
            "kind": p.get("kind", ""),
            "job_id": p.get("job_id", ""),
            "duties": len(p.get("duties") or []),
            "requirements": len(p.get("requirements") or []),
        }

    return {
        "role": target.get("role", ""),
        "note": target.get("note", ""),
        # 标尺从哪来要摆在面板上：照 JD 原文列的和用预设起草的，
        # 在界面上不能长得一样。
        "source": target.get("source", ""),
        "preset": target.get("preset", ""),
        # 空标尺是新装软件的默认状态：界面不显示空表，显示一句"还没定岗位"。
        "empty": not rows,
        "assessed": bool(scored),
        "rows": rows,
        "groups": groups,
        "total_gap": total,
        "stage": (focus["stage"] if focus and focus["gap"] else None),
        "focus": (focus["id"] if focus and focus["gap"] else None),
        "posting": posting,
    }


def levels_view() -> dict:
    """评分档位，给界面的口径面板用。只读参考库，全局一份。"""
    try:
        data = json.loads((TEMPLATE / "levels.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"levels": [], "rules": [], "note": ""}
    return {
        "note": data.get("note", ""),
        "rules": data.get("rules") or [],
        "levels": data.get("levels") or [],
    }


def roles_view() -> dict:
    """方向列表，给新建任务的下拉用。

    只回选择器要显示的几栏：名称、岗位数、前三硬技能、样本是否偏少。
    技能明细和 JD 链接留给 jobs 工具，界面不铺一屏表。
    """
    try:
        data = json.loads((TEMPLATE / "roles.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"roles": [], "snapshot": "", "note": ""}
    src = data.get("source") or {}
    campus = src.get("campus") or {}
    return {
        "snapshot": str(campus.get("observed_at", ""))[:10],
        "records": campus.get("records", 0),
        "note": "字节招聘官网的离线快照统计，只作参考；有 JD 原文以原文为准。",
        "roles": [
            {
                "id": r.get("id", ""),
                "name": r.get("name", ""),
                "campus_n": r.get("campus_n", 0),
                "experienced_n": r.get("experienced_n", 0),
                "low_sample": bool(r.get("low_sample")),
                "top": [s["label"] for s in (r.get("skills") or {}).get("hard", [])[:3]],
                "need": [
                    {"id": q["id"], "name": q["name"], "need": q["need"], "stage": q["stage"]}
                    for q in r.get("requirements", [])
                ],
            }
            for r in data.get("roles") or []
        ],
    }


def config_dict() -> dict:
    """给界面看的配置。key 只回一段提示，不整串回传。"""
    cfg = Config()
    key = cfg.api_key
    if len(key) > 12:
        hint = key[:6] + "…" + key[-4:]
    else:
        hint = "已填" if key else ""
    return {
        "base_url": cfg.base_url,
        "model": cfg.model,
        "has_key": bool(key),
        "key_hint": hint,
        "max_steps": cfg.max_steps,
        "max_tokens": cfg.budget,
        "session_header": cfg.session_header,
        "env_path": str(env_file()),
        "limits": {
            "steps": [config.STEPS_MIN, config.STEPS_MAX],
            "tokens": [config.BUDGET_MIN, config.BUDGET_MAX],
        },
    }


def start_run(
    question: str, cfg: Config, ws: Workspace | None = None, history: list[dict] | None = None
) -> str:
    rid = uuid.uuid4().hex[:8]
    stop = threading.Event()
    state: dict = {
        "question": question,
        "session": ws.id() if ws else "",
        "events": [],
        "done": False,
        "error": None,
    }
    with _LOCK:
        RUNS[rid] = state
        STOPS[rid] = stop

    def on_event(kind: str, payload: dict) -> None:
        state["events"].append({"type": kind, **payload})

    def work() -> None:
        try:
            run(
                question,
                cfg,
                on_event=on_event,
                ws=ws,
                messages=history,
                should_stop=stop.is_set,
            )
        except Exception as exc:  # 界面上要看到真实报错，不是白屏
            state["error"] = f"{type(exc).__name__}: {exc}"
            state["traceback"] = traceback.format_exc()
            state["events"].append({"type": "error", "text": state["error"]})
        finally:
            state["done"] = True
            with _LOCK:
                STOPS.pop(rid, None)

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

        if u.path == "/api/goal":
            sid = (qs.get("session") or [""])[0]
            self._json(goal_view(find(RUNS_DIR, sid)))
            return

        if u.path == "/api/roles":
            self._json(roles_view())
            return

        if u.path == "/api/levels":
            self._json(levels_view())
            return

        if u.path == "/api/config":
            self._json(config_dict())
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
            where = (qs.get("where") or ["out"])[0]
            ws = find(RUNS_DIR, sid)
            if ws is None:
                self._json({"error": "没有这个会话"}, 404)
                return
            if where == "work":
                # 草稿可以有子目录，越界由 draft() 挡
                path = ws.draft(name)
            elif _safe_name(name):
                path = ws.out / name
            else:
                self._json({"error": "只允许产物目录下的文件名"}, 400)
                return
            if path is None or not path.is_file():
                self._json({"error": f"没有 {name}"}, 404)
                return
            self._json(
                {
                    "name": name,
                    "content": path.read_text(encoding="utf-8", errors="replace"),
                }
            )
            return

        self._json({"error": "没有这个路径"}, 404)

    # ---------- 写 ----------

    def do_POST(self) -> None:
        u = urlparse(self.path)
        qs = parse_qs(u.query)

        if u.path == "/api/config":
            try:
                body = json.loads(self._body() or b"{}")
            except json.JSONDecodeError:
                self._json({"error": "请求体不是 JSON"}, 400)
                return
            allowed = {
                "base_url": "LLM_BASE_URL",
                "api_key": "LLM_API_KEY",
                "model": "LLM_MODEL",
                "max_steps": "MAX_STEPS",
                "max_tokens": "MAX_TOKENS",
                "session_header": "LLM_SESSION_HEADER",
            }
            upd: dict[str, str] = {}
            for field, env_key in allowed.items():
                value = body.get(field)
                if value is None:
                    continue
                value = str(value).strip()
                if not value:
                    continue  # 空值表示"这一项不改"，别把已有的 key 洗掉
                upd[env_key] = value
            for num, (low, high) in (
                ("MAX_STEPS", (config.STEPS_MIN, config.STEPS_MAX)),
                ("MAX_TOKENS", (config.BUDGET_MIN, config.BUDGET_MAX)),
            ):
                if num not in upd:
                    continue
                if not upd[num].isdigit():
                    self._json({"error": f"{num} 要正整数"}, 400)
                    return
                if not low <= int(upd[num]) <= high:
                    self._json({"error": f"{num} 要在 {low} 到 {high} 之间"}, 400)
                    return
            if not upd:
                self._json({"error": "没有要改的东西"}, 400)
                return
            save_env(upd, str(ROOT / ".env"))
            self._json(config_dict())
            return

        if u.path == "/api/stop":
            try:
                body = json.loads(self._body() or b"{}")
            except json.JSONDecodeError:
                self._json({"error": "请求体不是 JSON"}, 400)
                return
            ev = STOPS.get(str(body.get("run_id") or "").strip())
            if ev is None:
                self._json({"error": "这一轮已经结束了", "stopped": False}, 404)
                return
            ev.set()
            self._json({"stopped": True})
            return

        if u.path == "/api/session":
            try:
                body = json.loads(self._body() or b"{}")
            except json.JSONDecodeError:
                body = {}
            kind = body.get("kind") if body.get("kind") in ("chat", "task") else "task"
            ws = Workspace.create(
                RUNS_DIR,
                kind=kind,
                title=str(body.get("title") or "").strip()[:20],
                goal=str(body.get("goal") or "").strip()[:200],
            )
            # 粘贴进来的 JD 落成 inbox/JD.md，不进 target.json：原文动辄几千字，
            # 标尺那份每轮都要发进 system、还要回给界面，塞进去就重了。
            # 用户上传的简历和它是同类，都躺在用户给的文件那一栏。
            jd = str(body.get("jd") or "").strip()
            if jd:
                ws.write_inbox("JD.md", jd[:20000].encode("utf-8"))
            # 没贴 JD、只挑了方向：直接把预设标尺写进这个工作区。
            # 走工具而不是另写一份 JSON，校验和 source 标注只有一处实现。
            preset = str(body.get("preset") or "").strip()
            if preset and not jd:
                token = tools.use(ws)
                try:
                    tools.set_target(role="", preset=preset)
                finally:
                    tools.reset(token)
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
        # 首轮没名字：拿这句提问压成短名字，列表里才认得出是哪一个
        if not ws.meta().get("title"):
            ws.save_meta(title=short_name(question))
        hist = _history(ws)
        self._json(
            {
                "run_id": start_run(question, cfg, ws, hist),
                "session": ws.id(),
                "history": len(hist or []),
            }
        )


    def do_DELETE(self) -> None:
        u = urlparse(self.path)
        qs = parse_qs(u.query)

        if u.path == "/api/upload":
            sid = (qs.get("session") or [""])[0]
            name = (qs.get("name") or [""])[0]
            ws = find(RUNS_DIR, sid)
            if ws is None:
                self._json({"error": "没有这个会话"}, 404)
                return
            if not ws.remove_inbox(name):
                self._json({"error": f"工作区里没有这个文件：{name}"}, 404)
                return
            self._json({"removed": name, **ws.as_dict()})
            return

        self._json({"error": "没有这个路径"}, 404)


def make_server(port: int = 8770) -> ThreadingHTTPServer:
    """起一个只绑本机的服务，返回它但不开始跑。

    分开是因为桌面窗口要自己拿这个对象：窗口点关闭时得把服务一起停掉，
    不然端口会一直被占着，下次打开就起不来。
    """
    load_env(str(env_file()))
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def serve(port: int = 8770) -> None:
    httpd = make_server(port)
    cfg = Config()
    print(f"ArmilGrid 界面：http://127.0.0.1:{httpd.server_address[1]}")
    if not cfg.ready():
        print("提醒：还没配 LLM_API_KEY，界面上点发送会报错。")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
    finally:
        httpd.server_close()
