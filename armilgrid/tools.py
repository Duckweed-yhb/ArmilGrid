"""工具集。每个工具 = 一个纯函数 + 一段 schema，不做类包装。

设计约束：
- 参数越少越好，路径尽量不给模型填的余地，减少调用错误率。
- 只做确定性的事（读、算、写、查）。理解与判断交给循环里的模型。
- 数据不在就明说缺什么，不拿模板充当结果。
"""

import json
import os
import re
import threading
from contextvars import ContextVar
from datetime import date as _date
from datetime import datetime
from pathlib import Path

from .paths import applications_file, interviews_file
from .workspace import (
    DOCX_SUFFIX,
    PDF_SUFFIX,
    TEMPLATE,
    Workspace,
    has_docx,
    has_pdf,
    readable_suffixes,
)

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
OUT = BASE / "out"

MAX_FILES = 300
MAX_CHARS = 6000
MAX_READ_LINES = 400
# 一条依据至少这么长。定 12 是为了挡掉「x」「熟悉」「课设」这类占位，
# 又不至于逼模型把整段简历抄进 evidence。
EVIDENCE_MIN = 12

# 当前会话的工作区。用 ContextVar 不用模块变量，是因为界面下
# ThreadingHTTPServer 会同时跑几个会话，模块变量一定会串。
# 没有挂工作区时回落到项目根，CLI 和评测照旧。
_WS: ContextVar = ContextVar("armil_ws", default=None)


def use(ws) -> object:
    """把工作区挂到当前线程，返回的 token 用完要 reset。"""
    return _WS.set(ws)


def reset(token) -> None:
    _WS.reset(token)


def current():
    return _WS.get()


def set_root(path) -> None:
    """把 data/ 和 out/ 换到别处。评测要一个干净沙盒，跑完连根拔掉。"""
    global BASE, DATA, OUT
    BASE = Path(path)
    DATA = BASE / "data"
    OUT = BASE / "out"


def _out() -> Path:
    ws = _WS.get()
    return ws.out if ws is not None else OUT


def _work() -> Path:
    ws = _WS.get()
    return ws.work if ws is not None else (BASE / "work")


def _is_draft(p: Path) -> bool:
    """这个文件是不是它自己写在 work 里的。"""
    ws = _WS.get()
    if ws is None:
        return False
    try:
        return p.resolve().is_relative_to(ws.work.resolve())
    except (OSError, ValueError):
        return False


def _data() -> Path:
    ws = _WS.get()
    return ws.data if ws is not None else DATA



RADAR_AXES = ["语言与框架", "数据与存储", "工程实践", "架构与设计", "领域知识", "软技能"]

# 依据里这算「引了一句原文」：中文引号里至少四个字。
# 挡的是「熟悉」「课程项目」这种自己总结的话，不是挡用户口述——口述也能引。
_QUOTE = re.compile(r"「[^」]{4,}」")


def has_quote(text: str) -> bool:
    return bool(_QUOTE.search(text or ""))


def _axis_rules() -> list[dict]:
    """levels.json 里的归维词表。读不到就返回空，雷达退化成不出分。"""
    data = _load(TEMPLATE / "levels.json", {})
    return list(((data.get("axes") or {}).get("list")) or [])


def axis_of(name: str) -> str:
    """一条要求归哪个维度：按词表顺序取第一个命中的。"""
    low = (name or "").lower()
    for axis in _axis_rules():
        for word in axis.get("match") or []:
            if str(word).lower() in low:
                return str(axis.get("name"))
    return ""


def radar_from(skills: list, rows: list) -> dict:
    """雷达分从档位算，不让模型另打一次。

    分档和雷达是同一个判断的两种画法：先按标尺逐项定档，再把同维的档位
    平均乘 2 换成 0-10。这样两轮跑下来，只要档位一样，雷达一定一样；
    某一维没有要求项落进去就留空，不补 0。
    """
    levels = {}
    for s in skills or []:
        if isinstance(s, dict):
            levels[str(s.get("id"))] = s.get("level")
    buckets: dict[str, list[int]] = {}
    lost: list[str] = []
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        axis = axis_of(str(r.get("name") or ""))
        lv = levels.get(str(r.get("id")))
        if not axis:
            lost.append(str(r.get("id")))
            continue
        if isinstance(lv, int):
            buckets.setdefault(axis, []).append(lv)
    out: dict[str, int | None] = {}
    for axis in RADAR_AXES:
        vals = buckets.get(axis)
        out[axis] = None if not vals else max(0, min(10, int(sum(vals) / len(vals) * 2 + 0.5)))
    if lost:
        out["_没归维的"] = lost  # 落盘时剔掉，只在校验信息里提示
    return out


# target -> (类型, 最小字符数, 落盘文件名)
SAVE_RULES = {
    "profile": ("json", 0, "profile.json"),
    "report": ("md", 80, "career-profile.md"),
    "projects": ("md", 150, "projects.md"),
    "course": ("md", 150, "course.md"),
    "resume": ("md", 150, "resume.md"),
    "portfolio": ("md", 80, "portfolio.md"),
}


def _path_hint() -> str:
    """路径不对时，把"该怎么给"直接塞回去，别让它一步一步猜。"""
    ws = _WS.get()
    if ws is not None:
        return (
            "\n读文件用相对路径，相对于用户上传的目录。"
            "read_docs() 不带参数列出全部，read_file(\"简历.md\") 读其中一个。"
            "不要写盘符，也不要写绝对路径。"
        )
    root = os.environ.get("ARMIL_DOCS", "").strip()
    if root:
        return f"\n档案根目录是 {root}，用这个绝对路径重试，不要猜别的。"
    return "\n相对路径不可靠，给绝对路径。"


def _load(path: Path, default: dict) -> dict:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return default


# ---------- 读 ----------


def read_docs(path: str = "") -> str:
    """列出用户给的文本文件，带行数。没有副作用，可以反复调。"""
    ws = _WS.get()
    if ws is not None:
        root = ws.safe(path)
        if root is None:
            return (
                f"「{path}」不在用户上传的目录里。只能读用户给的东西，"
                '用相对路径：read_docs() 列全部，read_file("文件名") 读一个。'
            )
    else:
        root = Path(path) if path else BASE

    if not root.exists():
        return f"路径不存在：{root}" + _path_hint()
    if not root.is_dir():
        return f"{root} 是文件不是目录，用 read_file 读它"

    kinds = readable_suffixes()
    files = [p for p in sorted(root.rglob("*")) if p.is_file() and p.suffix.lower() in kinds]
    files = files[:MAX_FILES]
    if not files:
        kinds = ["md", "txt", "json", "csv", "yaml"]
        if has_pdf():
            kinds.append("pdf")
        if has_docx():
            kinds.append("docx")
        return (
            f"{root} 下没有能读的文件。支持 " + "、".join(kinds) + "。"
            "别的格式直说读不了，不要凭文件名猜内容。"
        )

    lines = [f"{root} 下共 {len(files)} 个文件"]
    for f in files:
        mark = {PDF_SUFFIX: "PDF", DOCX_SUFFIX: "Word"}.get(f.suffix.lower())
        if mark:
            lines.append(f"{mark:>5}  {f.relative_to(root)}")
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        lines.append(f"{len(text.splitlines()):>5}  {f.relative_to(root)}")

    return "\n".join(lines)[:MAX_CHARS]


def _paginate(name: str, lines: list[str], offset: int, limit: int, note: str = "") -> str:
    limit = max(1, min(int(limit), MAX_READ_LINES))
    offset = max(0, int(offset))
    chunk = lines[offset : offset + limit]
    if not chunk:
        return f"offset={offset} 超出范围，全文只有 {len(lines)} 行"

    head = f"{name} 第 {offset + 1}-{offset + len(chunk)} 行 / 共 {len(lines)} 行"
    if note:
        head += f"（{note}）"
    return head + "\n" + "\n".join(chunk)


PDF_MAX_PAGES = 200
PDF_MAX_CHARS = 80000


def _pdf_missing(name: str) -> str:
    return (
        f"{name} 是 PDF，这台机器没装 pypdf，读不了。"
        "装一次就能读：pip install pypdf。"
        "不装也能用整个项目，只是 PDF 读不了——"
        "让用户转成 md 或 txt，或者把内容直接贴进来。"
    )


def _docx_missing(name: str) -> str:
    return (
        f"{name} 是 Word，这台机器没装 python-docx，读不了。"
        "装一次就能读：pip install python-docx。"
        "或者让用户另存为 md / pdf / txt。"
    )


def _read_pdf(p: Path, offset: int, limit: int) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        return _pdf_missing(p.name)

    try:
        reader = PdfReader(str(p))
        total = len(reader.pages)
        pages = reader.pages[:PDF_MAX_PAGES]
    except Exception as exc:  # pypdf 的异常类型不止一种，一律当解析失败
        return f"{p.name} 解析失败（{type(exc).__name__}）：{exc}。可能加密了或文件坏了。"

    # 按文字量停，不按页数停：一页扫描图 0 字，一页文字几万字，
    # 页数是代理指标，不是真约束。简历一两页，永远读得完。
    chunks, used, read_pages = [], 0, 0
    for i, pg in enumerate(pages, start=1):
        try:
            text = pg.extract_text() or ""
        except Exception:
            text = ""
        chunks.append(text)
        used += len(text)
        read_pages = i
        if used >= PDF_MAX_CHARS:
            break

    text = "\n".join(chunks)
    if not text.strip():
        return (
            f"{p.name} 有 {total} 页，但一个字都提不出来——大概率是扫描件，没有文字层。"
            "这要 OCR 才行，这里读不了。直接跟用户说读不了，不要猜内容。"
        )

    note = f"PDF，共 {total} 页"
    if read_pages < total:
        note += f"，只提取了前 {read_pages} 页（文字量到上限）"
    return _paginate(p.name, text.splitlines(), offset, limit, note)


def _read_docx(p: Path, offset: int, limit: int) -> str:
    try:
        import docx
    except ImportError:
        return _docx_missing(p.name)

    try:
        document = docx.Document(str(p))
    except Exception as exc:
        return f"{p.name} 解析失败（{type(exc).__name__}）：{exc}。文件可能坏了或被加密。"

    lines = [para.text for para in document.paragraphs]

    # 很多简历用表格排版，不读表格等于只看到一半。
    for table in document.tables:
        for row in table.rows:
            cells = [c.text.strip().replace("\n", " ") for c in row.cells]
            if any(cells):
                lines.append(" | ".join(cells))

    # 连续空行留一个，别拿空行占上下文
    clean: list[str] = []
    for line in lines:
        if line.strip() or (clean and clean[-1].strip()):
            clean.append(line)

    if not any(x.strip() for x in clean):
        return (
            f"{p.name} 一个字都提不出来——可能是整页图片或文本框排版。"
            "这读不了，让用户换格式或在聊天里直接说内容。"
        )

    return _paginate(p.name, clean, offset, limit, note="Word")


def read_file(path: str, offset: int = 0, limit: int = 200) -> str:
    """读一个文件的正文，分页。大文件不要一次读完。

    先找用户上传的，找不到再找它自己写在 work 里的——
    「写一段、读回来看看、再改」是最基本的闭环，读不回来就断了。
    """
    ws = _WS.get()
    if ws is not None:
        p = ws.safe(path)
        if p is None or not p.exists():
            p = ws.draft(path)
        if p is None:
            return f"「{path}」不在这个工作区里。" + _path_hint()
    else:
        p = Path(path)

    if not p.exists():
        return f"文件不存在：{p}" + _path_hint()

    if p.is_dir():
        return f"这是目录不是文件：{p}，先用 read_docs 看里面有什么"

    # 自己写的草稿不挑格式：它刚写了一份 .html，读不回来就没法改。
    # PDF / Word 只可能是用户传的，那才需要按格式挑工具。
    own = _is_draft(p)
    if not own:
        if p.suffix.lower() == PDF_SUFFIX:
            if not has_pdf():
                return _pdf_missing(p.name)
            return _read_pdf(p, offset, limit)

        if p.suffix.lower() == DOCX_SUFFIX:
            if not has_docx():
                return _docx_missing(p.name)
            return _read_docx(p, offset, limit)

        if p.suffix.lower() not in readable_suffixes():
            return (
                f"{p.name} 是 {p.suffix or '无后缀'}，读不了。"
                "只支持 md、txt、json、csv、yaml，让用户换格式或把内容贴进来。"
            )

    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    if not lines:
        return f"{p.name} 是空文件"

    return _paginate(p.name, lines, offset, limit)


# ---------- 写 ----------

MAX_WRITE = 120_000  # 一次别写太长，长了模型自己会漏内容


def _kb(size: int) -> str:
    return f"{size / 1024:.1f} KB" if size >= 1024 else f"{size} B"


def _tree(root: Path, label: str, shown: str) -> str:
    """列一个目录，给出相对路径。只看两层，再多不列了。"""
    items = [p for p in sorted(root.rglob("*")) if p.is_file()]
    if not items:
        return f"{label}：{shown or '.'} 是空目录"
    rows = [f"{p.relative_to(root).as_posix()}  {_kb(p.stat().st_size)}" for p in items[:60]]
    more = f"\n……还有 {len(items) - 60} 个没列" if len(items) > 60 else ""
    return f"{label}：{shown or '.'}，{len(items)} 个文件\n" + "\n".join(rows) + more


def ls(path: str = "") -> str:
    """看工作区里有什么。不带参数给三段总览，给了路径就列那个目录。"""
    ws = _WS.get()
    if ws is None:
        return read_docs(path)

    places = (("上传", ws.inbox), ("草稿", ws.work), ("产物", ws.out))

    if path.strip():
        for label, base in places:
            target = ws.safe_in(base, path)
            if target is not None and target.exists():
                if target.is_file():
                    return f"{label}：{path}，{_kb(target.stat().st_size)}，用 read_file 读它"
                return _tree(target, label, path)
        return f"工作区里没有「{path}」。不带参数看全部。"

    blocks = []
    for label, base in places:
        items = [p for p in sorted(base.rglob("*")) if p.is_file()] if base.exists() else []
        if not items:
            blocks.append(f"{label}：空")
            continue
        rows = [
            f"  {p.relative_to(base).as_posix()}  {_kb(p.stat().st_size)}" for p in items[:40]
        ]
        head = f"{label}：{len(items)} 个"
        if len(items) > 40:
            head += "（只列前 40 个）"
        blocks.append(head + "\n" + "\n".join(rows))
    return "\n\n".join(blocks)


def write_file(path: str, content: str) -> str:
    """在 work 里写文件，父目录自动建，同名就覆盖。

    这是它自己动手的那半边：建子目录、写中间稿、改上一版。
    交付物不要走这里，走 save，那边会落到 out 并做格式校验。
    """
    if not (path or "").strip():
        return 'path 不能为空。写 "notes/plan.md" 这样的相对路径，目录会自动建。'
    if len(content) > MAX_WRITE:
        return (
            f"一次写 {len(content)} 字符太长了（上限 {MAX_WRITE}）。"
            "拆成几个文件，或先写骨架再逐节补。"
        )

    ws = _WS.get() or Workspace(BASE)
    target = ws.write_draft(path, content)
    if target is None:
        return (
            f'写不了「{path}」。要用 work 里的相对路径，带后缀，例如 "samples/a.html"；'
            "不要写盘符、绝对路径，也不要用 ../ 往外跑。"
        )
    rel = target.relative_to(ws.work).as_posix()
    return f"已写入 work/{rel}（{len(content)} 字符）。要交给用户的东西用 save 放 out。"


# ---------- 算 ----------

def gap(profile_path: str = "", target_path: str = "") -> str:
    """拿 out/profile.json 和 data/target.json 对齐，算每一项差多少。"""
    pp = Path(profile_path) if profile_path else _out() / "profile.json"
    tp = Path(target_path) if target_path else _data() / "target.json"

    if not pp.exists():
        return f"还没有 {pp.name}，先判断能力分值并用 save(target=\"profile\") 存下来"
    if not tp.exists():
        return f"缺少目标标尺 {tp}"

    try:
        profile = json.loads(pp.read_text(encoding="utf-8"))
        target = json.loads(tp.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return f"JSON 解析失败：{exc}"

    mine = {s["id"]: s for s in profile.get("skills", []) if "id" in s}
    rows = []
    for req in target.get("requirements", []):
        rid = req["id"]
        need = req["need"]
        item = mine.get(rid)
        level = item.get("level") if item else None
        if level is None:
            rows.append((need, rid, req["name"], None, need, "没有自评，按 0 算"))
            continue
        rows.append((need - level, rid, req["name"], level, need, item.get("evidence", "")))

    rows.sort(key=lambda r: -r[0])
    total = sum(max(r[0], 0) for r in rows)
    head = f"{target.get('role', '目标岗位')}：{len(rows)} 项要求，缺口合计 {total}"

    body = []
    for diff, rid, name, level, need, why in rows:
        # 带上档位名：光一个数字，读的人不知道 2 分是什么意思
        me = "未评" if level is None else f"{level} {level_name(level)}".strip()
        mark = "OK" if diff <= 0 else f"差{diff}"
        body.append(f"{rid}  {name}  我 {me} / 要 {need}  {mark}  {why}")

    return head + "\n" + "\n".join(body)


def radar(out_dir: str = "") -> str:
    """把 profile 里的六维分值画成条形图，落一份 radar.md。"""
    root = Path(out_dir) if out_dir else _out()
    pp = root / "profile.json"
    if not pp.exists():
        return "还没有 profile.json。先 save(target=\"profile\")，雷达会跟着档位一起算出来"

    profile = _load(pp, {})
    values = profile.get("radar") or {}
    if not values:
        return (
            'profile 里没有 radar。0.32 之前的旧档案没有这一项，'
            '重新 save(target="profile") 一次，雷达会按档位自动算出来。'
        )
    missing = [a for a in RADAR_AXES if a not in values]
    if missing:
        return (
            "profile 里缺这几维："
            + "、".join(missing)
            + '。重新 save(target="profile") 一次，雷达由档位重算，不用手填。'
        )

    lines = ["# 能力雷达", "", "由标尺各项的档位聚合（同维取平均、×2），不是另打一次分。", ""]
    for axis in RADAR_AXES:
        score = values.get(axis)
        if score is None:
            lines.append(f"{axis:<6} " + "·" * 10 + " 未覆盖（标尺里没有这一维的要求）")
            continue
        score = max(0, min(10, int(score)))
        bar = "█" * score + "·" * (10 - score)
        lines.append(f"{axis:<6} {bar} {score}/10")

    text = "\n".join(lines)
    root.mkdir(parents=True, exist_ok=True)
    (root / "radar.md").write_text(text, encoding="utf-8")
    return text


STATUSES = ["applied", "written", "interview", "offer", "rejected"]

# 投递记录是全局一份，多个会话可能同时写。写的时候串行，读不用锁。
_LEDGER_LOCK = threading.Lock()


def _ledger(path: str = "") -> tuple[Path, dict]:
    """投递记录读哪里。

    优先级：显式 path（评测和测试用）→ 全局那份 → 当前会话里的旧副本。
    旧副本是 0.23 及以前留下的：那时每个会话各复制一份 data/，
    早先记的记录还躺在会话目录里，直接不认会让用户以为记录丢了。
    注意这里只决定"读哪"；写永远写回全局那份，见 _ledger_target()。
    """
    if path:
        p = Path(path)
        return p, _load(p, {"items": []})
    shared = applications_file()
    if shared.exists():
        return shared, _load(shared, {"items": []})
    local = _data() / "applications.json"
    if local.exists():
        return local, _load(local, {"items": []})
    return shared, {"items": []}


def _ledger_target(path: str = "") -> Path:
    """投递记录写哪。默认就是全局那份，绝不落回会话或仓库模板。"""
    return Path(path) if path else applications_file()


def funnel(path: str = "") -> str:
    """统计投递记录，算每一级的转化率。"""
    p, data = _ledger(path)
    items = data.get("items", [])
    if not items:
        return (
            f"{p.name} 里还没有投递记录。投了一家就说一声，用 "
            'apply(company="公司名", role="岗位名", status="applied") 记一条，再来统计。'
        )

    counts = {k: 0 for k in STATUSES}
    for it in items:
        s = it.get("status", "applied")
        counts[s] = counts.get(s, 0) + 1

    total = len(items)
    lines = [f"投递 {total} 条"]
    for k in STATUSES:
        lines.append(f"  {k:<10} {counts[k]}")
    lines.append(f"  面试占比   {counts['interview'] / total:.0%}")
    lines.append(f"  笔试通过   {counts['written'] / total:.0%}")
    return "\n".join(lines)


def apply(
    company: str = "",
    role: str = "",
    status: str = "applied",
    date: str = "",
    note: str = "",
    path: str = "",
) -> str:
    """记一条投递。同一家公司同一个岗位重复记，就更新那条的状态和日期。"""
    name = (company or "").strip()
    post = (role or "").strip()
    if not name:
        return "要给公司名，例如 apply(company=\"字节跳动\", role=\"Agent 应用开发实习生\")"
    if not post:
        return "要给岗位名。不知道投的什么岗位，先问用户，别替他想一个"

    state = (status or "applied").strip().lower()
    if state not in STATUSES:
        return f"status 只能是 {'、'.join(STATUSES)} 之一，收到的是「{status}」"

    when = (date or "").strip()
    if when:
        try:
            when = _date.fromisoformat(when).isoformat()
        except ValueError:
            return f"日期要写成 2026-12-16，收到的是「{date}」"
    else:
        when = _date.today().isoformat()

    with _LEDGER_LOCK:
        _, data = _ledger(path)
        p = _ledger_target(path)
        items = data.get("items", [])
        record = {
            "company": name,
            "role": post,
            "date": when,
            "status": state,
            "note": (note or "").strip(),
        }
        same = [
            i
            for i, it in enumerate(items)
            if it.get("company") == name and it.get("role") == post
        ]
        if same:
            items[same[0]] = record
            verb = "已更新"
        else:
            items.append(record)
            verb = "已记录"
        data["items"] = items
        data["updated"] = _date.today().isoformat()
        data.setdefault(
            "note",
            "一条记录：company / role / date / status / note；"
            "status 取 applied、written、interview、offer、rejected。",
        )
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        except OSError as exc:
            return f"{p.name} 写不进去：{exc}"

    counts = {k: 0 for k in STATUSES}
    for it in items:
        s = it.get("status", "applied")
        counts[s] = counts.get(s, 0) + 1
    tally = "  ".join(f"{k} {counts[k]}" for k in STATUSES if counts[k])
    return f"{verb}：{name}｜{post}｜{state}（{when}）\n共 {len(items)} 条：{tally}"


# ---------- 查 ----------


def company(name: str = "", path: str = "") -> str:
    """查公司库。name 为空就列出库里有哪些公司。"""
    p = Path(path) if path else _data() / "companies.json"
    data = _load(p, {"companies": []})
    items = data.get("companies", [])

    if not items:
        return (
            f"{p.name} 是空的。没有公司数据时不要编流程和面经，"
            "先让用户提供公司名和招聘流程，再写进库。"
        )

    if not name:
        names = "、".join(c.get("name", "?") for c in items)
        return f"库里 {len(items)} 家：{names}"

    hit = [c for c in items if name in c.get("name", "")]
    if not hit:
        return f"库里没有「{name}」，不要凭印象补。现有：{'、'.join(c['name'] for c in items)}"

    lines = []
    for c in hit:
        lines.append(f"{c.get('name')}｜{c.get('city', '')}")
        # process 留空是刻意的：每家的流程随年份和部门变，不编一个像样的出来
        lines.append(f"  流程：{c.get('process') or '未记录（投递前以官网校招页为准）'}")
        if c.get("roles"):
            lines.append(f"  岗位：{'、'.join(c['roles'])}")
        if c.get("notes"):
            lines.append(f"  备注：{c['notes']}")
    return "\n".join(lines)


def _roles() -> dict:
    """岗位预设是只读参考库，不跟着会话复制，也不让会话改。"""
    return _load(TEMPLATE / "roles.json", {"roles": []})


def _levels() -> list[dict]:
    """0-5 的档位锚点。和岗位预设一样是只读参考库，全局一份。"""
    return _load(TEMPLATE / "levels.json", {"levels": []}).get("levels") or []


def level_name(level: int) -> str:
    for x in _levels():
        if x.get("level") == level:
            return x.get("name", "")
    return ""


def levels_block() -> str:
    """给 system 用的档位表。

    只给判据，不给例子和反例：那两栏是给人看的，进了提示词就是每轮几千字。
    没有这张表，同一份材料换一轮能打出差一分的结果——分数不可复现，
    报告里「差 2」和「差 3」就没有区别。
    """
    rows = _levels()
    if not rows:
        return ""
    lines = ["", "", "打分档位（本项目自定，不是职级；level 说的是材料能证明到哪一步）："]
    for x in rows:
        lines.append(f"- {x['level']} {x['name']}：{x['criterion']}")
    lines.append(
        "两档之间拿不准取低的那档，并在 evidence 里写清缺哪一条。"
        "依据只有两种：本次会话文件里的原话，或用户明说的原话（标明是他自述）；"
        "你的印象和行业平均都不算。0 是材料里没证据，不是他不会，报告里别写成「不具备」。"
        "1 档以上（含 1 档）必须先引一句原话，用「」括起来；引不出原句就是 0 档，"
        "依据写「没有相关记录」再给个非零档会被拒收。"
        "雷达不用你填，save(profile) 会按档位自动算。"
    )
    return "\n".join(lines)


def _pick_role(roles: list[dict], key: str) -> dict | None:
    key = key.strip()
    for r in roles:
        if r.get("id") == key:
            return r
    hit = [r for r in roles if key and key in r.get("name", "")]
    return hit[0] if len(hit) == 1 else None


def jobs(direction: str = "") -> str:
    """查方向行情与预设标尺。数据是字节 JD 离线快照的统计，不是实时岗位。"""
    data = _roles()
    roles = data.get("roles") or []
    if not roles:
        return (
            "roles.json 是空的，没有方向数据。不要凭印象编一份行情，"
            "先让用户给 JD 原文，用 set_target 照原文定标尺。"
        )

    src = data.get("source") or {}
    campus = src.get("campus") or {}
    snap = str(campus.get("observed_at", ""))[:10]
    tail = (
        f"\n口径：{src.get('coverage_rule', '')}"
        "\n边界：只是字节样本，覆盖率是 JD 提及率，不是招聘人数或录取概率；"
        "社招榜看的是 3-5 年后的能力演进，不是应届门槛。"
    )

    if not direction.strip():
        lines = [
            f"离线快照 {snap}，校招 {campus.get('records', '?')} 份。"
            "方向（校招/社招岗位数，前三硬技能）："
        ]
        for r in roles:
            top = "、".join(
                f"{s['label']} {s['coverage']:.0%}" for s in (r["skills"]["hard"])[:3]
            )
            flag = "  样本较少" if r.get("low_sample") else ""
            lines.append(
                f"  {r['id']:18s} {r['name']}  {r['campus_n']}/{r['experienced_n']}{flag}｜{top}"
            )
        lines.append("\n看某个方向：jobs(direction=\"ai-application\") 或用中文名。")
        return "\n".join(lines) + tail

    r = _pick_role(roles, direction)
    if r is None:
        names = "、".join(f"{x['name']}({x['id']})" for x in roles)
        return f"没有匹配「{direction}」的方向，不要自己编一个。现有：{names}"

    flag = "（样本较少，结论只作参考）" if r.get("low_sample") else ""
    lines = [
        f"{r['name']}｜校招 {r['campus_n']} 份 / 社招 {r['experienced_n']} 份{flag}",
        r.get("summary", ""),
        "",
        "校招硬技能（提及率）：",
    ]
    for s in r["skills"]["hard"]:
        lines.append(f"  {s['label']:20s} {s['count']}/{s['total']}  {s['coverage']:.0%}")
    if r["skills"]["common"]:
        lines.append("通用能力：" + "、".join(
            f"{s['label']} {s['coverage']:.0%}" for s in r["skills"]["common"]
        ))
    if r["skills"]["experience"]:
        lines.append("经历信号：" + "、".join(
            f"{s['label']} {s['coverage']:.0%}" for s in r["skills"]["experience"]
        ))
    if r.get("senior_skills"):
        lines.append("社招前三（3-5 年后要的）：" + "、".join(
            f"{s['label']} {s['coverage']:.0%}" for s in r["senior_skills"][:3]
        ))
    lines.append("")
    lines.append(f"预设标尺（可用 set_target(preset=\"{r['id']}\") 起草，之后按用户材料改）：")
    for q in r["requirements"]:
        lines.append(f"  {q['id']} {q['name']}  need {q['need']}  {q['stage']}｜{q['why']}")
    if r.get("samples"):
        lines.append("")
        lines.append("代表 JD（原文核对走链接，快照可能已下线）：")
        for j in r["samples"][:4]:
            market = "校招" if j["market"] == "campus" else "社招"
            lines.append(f"  [{market}] {j['title']}\n        {j['url']}")
    return "\n".join(lines) + tail


def quiz(
    action: str = "draw", topic: str = "", count: int = 3, qid: str = "", path: str = ""
) -> str:
    """抽题或揭晓答案。不判分——判分交给读答案的模型。"""
    p = Path(path) if path else _data() / "questions.json"
    data = _load(p, {"questions": []})
    items = data.get("questions", [])

    if not items:
        return (
            f"{p.name} 里还没有题。不要自己生成题目充当题库，"
            "先让用户提供或确认题目后写进库。"
        )

    if action == "reveal":
        if not qid:
            return "要用 reveal 得给 qid，例如 Q001"
        hit = [q for q in items if q.get("id") == qid]
        if not hit:
            return f"没有 {qid} 这道题"
        q = hit[0]
        return f"{q['id']} 参考答案：\n{q.get('answer') or '（题库里还没有标准答案）'}"

    pool = [q for q in items if not topic or topic in q.get("topic", "")]
    if not pool:
        topics = "、".join(sorted({q.get("topic", "?") for q in items}))
        return f"没有 topic 含「{topic}」的题，现有 topic：{topics}"

    picked = pool[: max(1, min(int(count), 10))]
    lines = [f"抽 {len(picked)} 道（题库共 {len(items)} 道）"]
    for q in picked:
        lines.append(f"[{q['id']}] {q.get('topic', '')} L{q.get('level', '?')}  {q['question']}")
    lines.append("答完再调 quiz(action=\"reveal\", qid=...) 对答案。")
    return "\n".join(lines)


# ---------- 简历体检 ----------

RESUME_ROWS = [("E1", "项目证据"), ("E2", "岗位对齐"), ("E3", "结构"), ("E4", "表达")]
ROW_FULL = 25

RESUME_RULE = """四项各 25 分，合计 100：
- E1 项目证据：一段经历里有没有「做了什么 + 用什么做的 + 结果多少」。只写职责不写结果，这项上不去。
- E2 岗位对齐：和目标岗位的要求重合多少；没给岗位就按「通用研发实习」的常见要求看。
- E3 结构：六秒内能不能看到联系方式、学校专业、时间线、项目、技能。倒序、一页、别塞课程表。
- E4 表达：动词开头，一句话一件事。「负责 / 参与 / 协助」堆砌和无数据的形容词都算减分。

每一项都要给三样：
- quote：从简历里逐字抄的一段，用来指认问题出在哪。不许改写，也不许把两段拼起来
- issue：一句话说这段为什么扣分
- rewrite：直接给出改好的句子。缺数字就写 [待填]，不许编一个
总分由工具加，你不用填，也不许自己写一个总分。"""


def _squash(text: str) -> str:
    """去掉空白和 markdown 记号，用来判断一段引文是不是真在简历里。

    要求逐字照抄是为了防编造，但简历常常是 Word 表格拍平出来的，换行和竖线都不稳，
    所以比对时先磨掉这些；磨完还对不上，那就是模型自己写的句子。
    """
    drop = set(" \t\r\n\u3000*#>|-`")
    return "".join(ch for ch in text if ch not in drop)


def _resume_target(path: str = "") -> tuple[Path | None, str]:
    """要体检的那份简历。不指定就取上传目录里第一份。"""
    ws = _WS.get()
    if path:
        p = ws.safe(path) if ws is not None else Path(path)
        if p is None or not p.exists():
            return None, f"「{path}」不在上传目录里。先用 read_docs() 看有哪些文件。"
        if p.is_dir():
            return None, f"「{path}」是目录，要给到具体文件"
        return p, ""

    if ws is None:
        return None, '命令行下要指明文件：resume(path="/绝对路径/简历.md")'

    kinds = {".md", ".txt", ".pdf", ".docx"}
    files = [
        p for p in sorted(ws.inbox.rglob("*")) if p.is_file() and p.suffix.lower() in kinds
    ]
    if not files:
        return (
            None,
            "上传目录里没有简历（md / txt / pdf / docx）。让用户把简历放进来，"
            "不要凭文件名或印象编他的经历。",
        )
    files.sort(key=lambda p: (p.suffix.lower() not in {PDF_SUFFIX, DOCX_SUFFIX}, p.name))
    return files[0], ""


def _resume_text(p: Path) -> str:
    suffix = p.suffix.lower()
    if suffix == PDF_SUFFIX:
        if not has_pdf():
            return _pdf_missing(p.name)
        return _read_pdf(p, 0, MAX_READ_LINES)
    if suffix == DOCX_SUFFIX:
        if not has_docx():
            return _docx_missing(p.name)
        return _read_docx(p, 0, MAX_READ_LINES)
    return p.read_text(encoding="utf-8", errors="replace")


def _check_review(data: dict, body: str) -> tuple[str, list]:
    """体检结果的验收。quote 必须真在简历里，这条是防编造的最后一道闸。"""
    items = data.get("items")
    if not isinstance(items, list) or not items:
        return (
            'review 要是 JSON，含 items 数组，E1-E4 各一条，形如 '
            '{"items":[{"id":"E1","score":18,"quote":"原文","issue":"问题",'
            '"rewrite":"改好的句子"}]}',
            [],
        )

    flat = _squash(body)
    rows = []
    for rid, label in RESUME_ROWS:
        hit = next((x for x in items if isinstance(x, dict) and x.get("id") == rid), None)
        if hit is None:
            return f"缺 {rid}（{label}）。四项都得给分，不能只挑好的说。", []

        score = hit.get("score")
        if not isinstance(score, int) or isinstance(score, bool) or not 0 <= score <= ROW_FULL:
            return f"{rid} 的 score 要 0-25 的整数，现在是 {score!r}", []

        quote = str(hit.get("quote") or "").strip()
        if len(_squash(quote)) < 4:
            return f"{rid} 的 quote 太短或空着。要从简历里抄一段真话，不然没法指认问题。", []
        if _squash(quote) not in flat:
            return (
                f"{rid} 的 quote 在简历里找不到：「{quote[:36]}」。"
                "逐字抄，别改写也别拼两段；找不到就换一句真有的。",
                [],
            )

        issue = str(hit.get("issue") or "").strip()
        rewrite = str(hit.get("rewrite") or "").strip()
        if not issue:
            return f"{rid} 缺 issue：这段为什么扣分，一句话。", []
        if len(rewrite) < 6:
            return f"{rid} 缺 rewrite：直接给出改好的句子。", []
        rows.append((rid, label, score, quote, issue, rewrite))

    return "", rows


def resume(action: str = "read", path: str = "", role: str = "", review: str = "") -> str:
    """简历体检：读一份简历并按四项打分，或者把打好的分校验后落盘。

    和 gap 的分工：gap 问「这个岗位要的能力你缺哪条」，resume 问「同一段经历，
    写成这样能不能过筛」。前者缺能力，后者缺写法。
    """
    p, err = _resume_target(path)
    if p is None:
        return err

    body = _resume_text(p)
    if not body.strip():
        return f"{p.name} 里没读到文字。扫描件要 OCR，这个项目不做，让用户贴文字版。"

    if action == "save":
        if not review.strip():
            return 'save 要给 review：一段 JSON，含 items（E1-E4 各一条）和 summary。'
        try:
            data = json.loads(review)
        except json.JSONDecodeError as exc:
            return f"review 不是合法 JSON：{exc}"
        if not isinstance(data, dict):
            return "review 要是对象，不是数组或字符串。"

        problem, rows = _check_review(data, body)
        if problem:
            return f"体检结果没通过校验，没有写盘。\n{problem}"

        total = sum(r[2] for r in rows)
        summary = str(data.get("summary") or "").strip()
        payload = {
            "file": p.name,
            "role": role.strip(),
            "total": total,
            "items": [
                {
                    "id": r[0],
                    "name": r[1],
                    "score": r[2],
                    "quote": r[3],
                    "issue": r[4],
                    "rewrite": r[5],
                }
                for r in rows
            ],
            "summary": summary,
        }

        lines = [f"# 简历体检：{p.name}", ""]
        if role.strip():
            lines += [f"对照岗位：{role.strip()}", ""]
        lines += ["| 项 | 分数 | 一句话 |", "|---|---|---|"]
        for rid, label, score, _q, issue, _w in rows:
            lines.append(f"| {rid} {label} | {score}/25 | {issue} |")
        lines += ["", f"**总分 {total}/100**", ""]
        for rid, label, score, quote, issue, rewrite in rows:
            lines += [
                f"## {rid} {label} {score}/25",
                "",
                f"原文：{quote}",
                "",
                f"问题：{issue}",
                "",
                f"改法：{rewrite}",
                "",
            ]
        if summary:
            lines += ["## 先改这三处", "", summary, ""]
        text = "\n".join(lines)

        out = _out()
        out.mkdir(parents=True, exist_ok=True)
        (out / "resume-review.md").write_text(text, encoding="utf-8")
        (out / "resume-review.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return f"已写入 out/resume-review.md，总分 {total}/100（{p.name}）"

    head = f"{p.name}\n\n{body.strip()[:MAX_CHARS]}\n\n---\n{RESUME_RULE}"
    if role.strip():
        head += f"\n\n对照的岗位：{role.strip()}。E2 按这个岗位的要求看。"
    head += (
        '\n\n打完后调 resume(action="save", path="' + p.name + '", review=\'{"items":[...],'
        '"summary":"..."}\')。工具会核对每条 quote 是否真在这份简历里，总分也由工具加。'
    )
    return head


# ---------- 模拟面试 ----------

MOCK_LOCK = threading.Lock()


def _mock_file() -> Path:
    return _work() / "mock.json"


def _mock_out(report: str, topic: str, items: list, score) -> tuple[str, int, float]:
    """一场面试落盘，并追加一行到全局场次记录。"""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    day = _date.today().isoformat()
    name = f"interview-{stamp}.md"

    score_text = f"{score}/100" if isinstance(score, int) else "未自评"
    head = (
        f"# 模拟面试 {day}\n\n"
        f"方向：{topic or '未指定'} · {len(items)} 题 · 自评 {score_text}\n\n"
    )

    out = _out()
    out.mkdir(parents=True, exist_ok=True)
    (out / name).write_text(head + report.strip() + "\n", encoding="utf-8")

    p = interviews_file()
    with MOCK_LOCK:
        data = _load(p, {"interviews": []})
        rows = data.get("interviews")
        if not isinstance(rows, list):
            rows = []
        rows.append(
            {
                "date": day,
                "topic": topic or "",
                "count": len(items),
                "score": score if isinstance(score, int) else None,
                "file": f"out/{name}",
            }
        )
        data["interviews"] = rows
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    scored = [r["score"] for r in rows if isinstance(r.get("score"), int)]
    avg = sum(scored) / len(scored) if scored else 0.0
    return name, len(rows), avg


def mock(
    action: str = "start",
    topic: str = "",
    count: int = 3,
    qid: str = "",
    answer: str = "",
    report: str = "",
    score: int | None = None,
    path: str = "",
) -> str:
    """模拟面试：出题、记作答、收场出报告。三件事，一次只做一件。

    和 quiz 的分工：quiz 是抽题对答案，一个人对着屏幕看；mock 是问一句答一句，
    你的话要被记下来，最后必须有报告。答不出来不算失败，没作答才算。
    """
    qp = Path(path) if path else _data() / "questions.json"
    state_p = _mock_file()
    state = _load(state_p, {})
    if not isinstance(state, dict):
        state = {}

    if action == "start":
        items_open = state.get("items") or []
        if items_open:
            left = [x["id"] for x in items_open if x["id"] not in (state.get("answers") or {})]
            if left:
                return (
                    f"上一场还没收（还剩 {'、'.join(left)} 没答）。"
                    '先把它们答完再 mock(action="wrap")，或者先收场再换个方向重开。'
                )

        data = _load(qp, {"questions": []})
        items = data.get("questions", [])
        if not items:
            return (
                f"{qp.name} 里还没有题。不要自己编题充当题库，"
                "让用户提供题目，或者按他的简历项目口头提问。"
            )

        pool = items
        if topic:
            pool = [q for q in items if topic in q.get("topic", "")]
            if not pool:
                topics = "、".join(sorted({q.get("topic", "?") for q in items}))
                return f"没有 topic 含「{topic}」的题，现有 topic：{topics}"

        picked = pool[: max(1, min(int(count), 5))]
        state = {
            "topic": topic,
            "items": [{"id": q["id"], "question": q["question"]} for q in picked],
            "answers": {},
            "started": datetime.now().isoformat(timespec="seconds"),
        }
        state_p.parent.mkdir(parents=True, exist_ok=True)
        state_p.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

        lines = [f"开场：{len(picked)} 题（{topic or '题库全部'}）"]
        lines += [f"[{x['id']}] {x['question']}" for x in state["items"]]
        lines.append('一次只问一道。他答完调 mock(action="answer", qid=..., answer=...) 记下来。')
        return "\n".join(lines)

    items = state.get("items") or []
    if not items:
        return '还没有开场的面试。先 mock(action="start", topic=...)，别凭空开始问。'

    if action == "answer":
        hit = next((x for x in items if x["id"] == qid), None)
        if hit is None:
            return f"本场没有 {qid}。本场是：{'、'.join(x['id'] for x in items)}"
        text = answer.strip()
        if len(text) < 15:
            return (
                f"作答只有 {len(text)} 字，记下来也评不出东西。"
                "让他把思路说完；真不会，也写清卡在哪一步。"
            )
        answers = state.setdefault("answers", {})
        answers[qid] = {"text": text, "at": datetime.now().isoformat(timespec="seconds")}
        state_p.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        done = len(answers)
        left = [x["id"] for x in items if x["id"] not in answers]
        tail = (
            f"还剩 {'、'.join(left)}。"
            if left
            else '全答完了，可以 mock(action="wrap", report=...) 收场。'
        )
        return f"第 {done}/{len(items)} 题已记下（{len(text)} 字）。{tail}"

    if action == "wrap":
        answers = state.get("answers") or {}
        missing = [x["id"] for x in items if x["id"] not in answers]
        if missing:
            return (
                f"还有 {len(missing)} 道没答：{'、'.join(missing)}。"
                "现在收场，报告里那几题就是空的。先把题问完。"
            )
        body = report.strip()
        need = max(70, 70 * len(items))
        if len(body) < need:
            return (
                f"报告只有 {len(body)} 字，{len(items)} 题至少要 {need} 字。"
                "逐题评价加下一步，写够再交。"
            )
        if body.count("##") < 2:
            return "报告至少分两节（## 逐题、## 下一步）。一大段文字没人回头看。"
        if score is not None and (not isinstance(score, int) or not 0 <= score <= 100):
            return f"score 要 0-100 的整数或留空，现在是 {score!r}"

        name, total, avg = _mock_out(body, state.get("topic", ""), items, score)
        avg_text = f"，历次均分 {avg:.0f}" if avg else ""
        return f"已写入 out/{name}。这是第 {total} 场{avg_text}。"

    return 'action 只能是 start / answer / wrap'


# ---------- 写 ----------


def _check_profile(data: dict) -> str:
    """profile 的验收。不合格就别写盘——写下去只会让后面每一步都错。

    这里严格，是因为放过一次，模型就会连着存三遍不同格式的 profile，
    把整轮的步数烧在返工上。错误信息要把"该长什么样"说全，让它一次改对。
    """
    skills = data.get("skills")
    if not isinstance(skills, list) or not skills:
        return (
            'profile 必须含非空 skills 数组，形如 '
            '{"skills":[{"id":"R1","level":2,"evidence":"「材料原句」支撑这一档"}]}；'
            "radar 不用给，save 会按档位算"
        )

    try:
        target = json.loads((_data() / "target.json").read_text(encoding="utf-8"))
        want = [r["id"] for r in target.get("requirements", [])]
    except (OSError, json.JSONDecodeError, KeyError):
        want = []

    got = [s.get("id") for s in skills if isinstance(s, dict)]
    if not want:
        # 标尺还是空白：说明还没定岗位。这时候落 profile 没有意义，
        # 因为 level 是相对"这个岗位要什么"打的，没有标尺就没有参照。
        return (
            "还没有岗位标尺，profile 现在没有参照，不写盘。"
            "先问用户想投什么岗位（公司/方向/级别），给出 4-6 项能力要求、每项 1-5 分，"
            "用 set_target 存下来，再回头打分。"
        )
    if want:
        missing = [i for i in want if i not in got]
        extra = [i for i in got if i not in want]
        if missing or extra:
            msg = f"profile 的 id 和 data/target.json 对不上。target 要的是：{'、'.join(want)}"
            if missing:
                msg += f"\n缺：{'、'.join(missing)}"
            if extra:
                msg += f"\n多出来（会被忽略）：{'、'.join(str(e) for e in extra)}"
            return (
                msg
                + '\n每项写成 {"id":"R1","level":0-5 的整数,"evidence":"档案里的依据"}，'
                "不要用 current / target / score 这些别名。"
            )

    for s in skills:
        if not isinstance(s, dict):
            return "skills 里每一项都要是对象"
        level = s.get("level")
        if not isinstance(level, int):
            return (
                f'{s.get("id")} 缺 level。要 0-5 的整数，'
                "不是 current / target / score 这些别名。"
            )
        if not 0 <= level <= 5:
            return f'{s.get("id")} 的 level 是 {level}，超出 0-5'
        # 分数必须有依据。以前这只写在提示词里，模型给一句「熟悉 Python」
        # 也能落盘，报告里的分数就无从核对。
        ev = str(s.get("evidence") or "").strip()
        if len(ev) < EVIDENCE_MIN:
            return (
                f'{s.get("id")} 的 evidence 太短（{len(ev)} 字，至少 {EVIDENCE_MIN} 字）。'
                "写材料里的哪一句或哪一段支持这个分数，"
                "引原文或写清文件名与位置；用户自己说的要标明是他自述。"
                f"当前 level {level} 是「{level_name(level)}」，"
                "依据撑不住这一档就降一档，不要保留分数改说法。"
            )
        # 1 档以上必须能指到一句原话。这条是补 0 与 1 之间的漏：
        # 依据写「简历里没有任何团队协作证据」，却给了 1 档，两次跑还不一样。
        if level >= 1 and not has_quote(ev):
            return (
                f'{s.get("id")} 给了 {level} 档「{level_name(level)}」，'
                "但依据里没有一句材料原话。"
                "1 档以上要引一句原文，用「」括起来——材料里的句子，"
                "或者用户在这次对话里说的原话。引不出来，就说明材料没写到这一步，"
                "改成 0 档（无证据）再存。"
            )

    # radar 不再由模型填：它和档位是同一个判断，交给代码按档位聚合，
    # 见 radar_from()。这里只把模型顺手带的 radar 剔掉，不报错——报错只会
    # 让它白烧一步去改一个本来就不该它写的字段。
    if isinstance(data.get("radar"), dict):
        data.pop("radar", None)

    return ""


def save(target: str, content: str, out_dir: str = "") -> str:
    """落盘。六个目标各对应一个文件，按类型做最小校验。"""
    rule = SAVE_RULES.get(target)
    if not rule:
        return f'target 只能是 {" / ".join(SAVE_RULES)}'

    kind, min_len, filename = rule
    root = Path(out_dir) if out_dir else _out()
    lost: list = []

    if kind == "json":
        try:
            data = json.loads(content)
        except json.JSONDecodeError as exc:
            return f"{target} 必须是合法 JSON，当前不是：{exc}"
        if target == "profile":
            problem = _check_profile(data)
            if problem:
                return f"profile 没通过校验，没有写盘。\n{problem}"
            # 雷达由档位算，不由模型写。落盘一并写进去，radar 工具和界面读同一份。
            try:
                rows = json.loads(
                    (_data() / "target.json").read_text(encoding="utf-8")
                ).get("requirements") or []
            except (OSError, json.JSONDecodeError):
                rows = []
            radar = radar_from(data.get("skills") or [], rows)
            lost = radar.pop("_没归维的", [])
            data["radar"] = radar
            note = (
                "六维由标尺各项的档位聚合：同维取平均、×2 换成 0-10，不是另打一次分。"
                "显示「未覆盖」表示标尺里没有落到这一维的要求项，不等于 0 分。"
            )
            if lost:
                # 归不了维的多半是标尺名字写得太随意（「项目管理」这种）。
                # 说出来，别让它悄悄从雷达里消失。
                note += (
                    f" 这几项没归进任何一维：{'、'.join(lost)}"
                    "（名字里没有归维词，雷达里不出分）。"
                )
            data["radar_note"] = note
            content = json.dumps(data, ensure_ascii=False, indent=2)
    else:
        if len(content.strip()) < min_len:
            return f"{target} 太短了（{len(content.strip())} 字符），至少要 {min_len}"
        if content.count("#") < 2:
            return f"{target} 至少要有两级标题（## 现状、## 差距 这类），现在看不出结构"

    root.mkdir(parents=True, exist_ok=True)
    (root / filename).write_text(content, encoding="utf-8")
    # 回相对路径：绝对路径会连用户名一起露在对话里，对用户也没有用
    msg = f"已写入 out/{filename}（{len(content)} 字符）"
    if lost:
        msg += (
            f"\n{'、'.join(lost)} 没归进雷达任何一维：名字里没有归维词。"
            "想让它出现在雷达上，标尺的名字里带上「测试」「数据」「架构」这类词。"
        )
    return msg


def _check_target(role: str, rows: list) -> str:
    """标尺的验收。空标尺是产品的起点，所以这里只认"已经成形"的输入。"""
    if not role.strip():
        return "role 不能空。写清楚岗位名，比如「Agent 应用开发实习生」。"
    if not isinstance(rows, list) or not 2 <= len(rows) <= 6:
        got = len(rows) if isinstance(rows, list) else "不是数组"
        return f"requirements 要 2-6 项，现在是 {got} 项。多了记不住，少了看不出差距。"
    ids: list[str] = []
    for i, r in enumerate(rows, 1):
        if not isinstance(r, dict):
            return f"第 {i} 项不是对象"
        rid = str(r.get("id") or "").strip()
        if not rid.startswith("R") or not rid[1:].isdigit():
            return f'第 {i} 项的 id 要像 "R1"，现在是 {rid!r}'
        if rid in ids:
            return f"id 重复了：{rid}"
        ids.append(rid)
        if not str(r.get("name") or "").strip():
            return f"{rid} 缺 name（这条能力叫什么）"
        stage = r.get("stage")
        if stage not in ("", None, "项目", "笔试", "面试"):
            return (
                f'{rid} 的 stage 是 {stage!r}，只能用「项目」「笔试」「面试」或留空。'
                "界面按这一栏分组，自己起名字会散成一组一项。"
            )
        need = r.get("need")
        if not isinstance(need, int) or not 1 <= need <= 5:
            return (
                f"{rid} 的 need 要 1-5 的整数，现在是 {need!r}。"
                "这是岗位要求的分量，不是用户的分数。"
            )
    return ""


def _clean_posting(raw: str) -> tuple[dict | None, str]:
    """收 JD。返回 (结构化 JD, 错在哪)；没给就返回 (None, "")。

    岗位名、职责、要求三样缺一不收：用户拿一份 JD 进来，最起码要的就是
    这两段——只有个岗位名，标尺照样是模型按行业共识编的，等于没给。
    """
    if not raw.strip():
        return None, ""
    try:
        p = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, (
            f"posting 要是合法 JSON 对象，当前不是：{exc}\n"
            '形如 {"title":"Agent 开发实习生","company":"抖音研发中台",'
            '"city":"深圳","kind":"日常实习","job_id":"A63006",'
            '"duties":["1、深度参与……"],"requirements":["1、本科及以上……"]}'
        )
    if not isinstance(p, dict):
        return None, "posting 要是一个对象，不是数组也不是字符串。"

    out = {}
    for k in ("title", "company", "city", "kind", "job_id", "url"):
        out[k] = str(p.get(k) or "").strip()[:120]
    if not out["title"]:
        return None, "posting 缺 title。JD 第一行就是岗位名，照抄进去。"

    for k, label in (("duties", "职位描述"), ("requirements", "职位要求")):
        v = p.get(k) or []
        if isinstance(v, str):
            v = [v]
        if not isinstance(v, list):
            return None, f"posting.{k} 要是字符串数组，一条一项。"
        rows = [str(x).strip()[:400] for x in v if str(x).strip()]
        if not rows:
            return None, (
                f"posting.{k} 是空的。一份 JD 至少要有{label}，"
                f"把那段逐条抄进来（最多 12 条）；版面没分段就按意思切。"
            )
        out[k] = rows[:12]
    return out, ""


def set_target(
    role: str, requirements: str = "", source: str = "", posting: str = "", preset: str = ""
) -> str:
    """定这个会话的岗位标尺。以后打分、算差距都以它为准。

    requirements 走 JSON 字符串而不是嵌套数组：模型拼数组时少括号、
    把数字写成字符串的概率远高于拼一段 JSON 文本。posting 同理。

    preset 是从离线 JD 统计派生的参考标尺，只在没有 JD 原文时用。
    它不是原文，source 会写明出处，界面上也标成参考。
    """
    preset_role = None
    if preset.strip():
        if posting.strip():
            return (
                "给了 JD 原文就不要用预设：标尺要照原文列，预设只是没原文时的参考。"
                "去掉 preset 重试。"
            )
        if requirements.strip():
            return (
                "给了 preset 就不要再传 requirements。预设的 name 和 need 是离线统计"
                "派生的同一份东西，手抄一遍必然走样——「大模型/LLM」被写成"
                "「大模型 / LLM」，两轮跑出来的标尺名字都对不上，差距没法比。"
                "要么只给 preset，要么照 JD 原文自己列 requirements 并去掉 preset。"
            )
        preset_role = _pick_role(_roles().get("roles") or [], preset)
        if preset_role is None:
            return f"预设里没有「{preset}」。用 jobs() 看有哪些方向，或照 JD 原文自己列。"
        if not requirements.strip():
            requirements = json.dumps(
                [
                    {k: q[k] for k in ("id", "name", "need", "stage", "why")}
                    for q in preset_role["requirements"]
                ],
                ensure_ascii=False,
            )
        if not role.strip():
            role = preset_role["name"]

    if not requirements.strip():
        return (
            "标尺是空的。有 JD 原文就照原文列 requirements；"
            '没有原文可以用 preset 从离线 JD 统计起草，例如 set_target(role="", preset="后端")。'
        )

    try:
        rows = json.loads(requirements)
    except json.JSONDecodeError as exc:
        return (
            f"requirements 要是合法 JSON 数组，当前不是：{exc}\n"
            '形如 [{"id":"R1","name":"Python 工程能力","need":4,"stage":"项目","why":"JD 原文"}]\n'
            "stage 只能填耦合的回路层名，没有就留空。"
        )
    problem = _check_target(role, rows)
    if problem:
        return f"标尺没通过校验，没有写盘。\n{problem}"
    jd, problem = _clean_posting(posting)
    if problem:
        return f"JD 没通过校验，没有写盘（标尺也没有写）。\n{problem}"

    keep = ("id", "name", "need", "stage", "why")
    clean = [{k: r.get(k, "" if k in ("stage", "why") else None) for k in keep} for r in rows]
    for r in clean:
        r["id"] = str(r["id"]).strip()
        r["need"] = int(r["need"])

    data = {
        "role": role.strip(),
        "updated": _date.today().isoformat(),
        "source": source.strip(),
        "note": (
            "need 是岗位要求的分值（1-5），不是用户的分数。"
            "stage 说明这条能力靠哪一层回路练出来。"
            "posting 是 JD 的结构化摘要，原文在会话的 inbox/JD.md。"
        ),
        "requirements": clean,
    }
    if jd:
        data["posting"] = jd
        if not data["source"]:
            who = f" @ {jd['company']}" if jd["company"] else ""
            data["source"] = f"JD：{jd['title']}{who}"
    if preset_role is not None:
        data["preset"] = preset_role["id"]
        if not data["source"]:
            snap = str((_roles().get("source") or {}).get("campus", {}).get("observed_at", ""))[:10]
            data["source"] = (
                f"预设 · {preset_role['name']} · 字节校招 {snap} · "
                f"n={preset_role['campus_n']} · 非 JD 原文"
            )
    d = _data()
    d.mkdir(parents=True, exist_ok=True)
    (d / "target.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    warn = ""
    prof = _out() / "profile.json"
    if prof.exists():
        try:
            prof_data = json.loads(prof.read_text(encoding="utf-8"))
            old = [s.get("id") for s in prof_data.get("skills") or []]
        except (OSError, ValueError, TypeError):
            old = []
        gone = [str(i) for i in old if str(i) not in {r["id"] for r in clean}]
        if gone:
            warn = f"\n注意：已有的 profile.json 里 {'、'.join(gone)} 不在新标尺里，需要重新打分。"
    brief = "、".join("{0} {1} {2}".format(r["id"], r["name"], r["need"]) for r in clean)
    head = f"已定岗位「{data['role']}」，{len(clean)} 项要求：{brief}{warn}"
    if jd:
        who = f" @ {jd['company']}" if jd["company"] else ""
        place = f"（{jd['city']}）" if jd["city"] else ""
        head += (
            f"\nJD 已存：{jd['title']}{who}{place}，"
            f"职责 {len(jd['duties'])} 条、要求 {len(jd['requirements'])} 条。"
            "每条 why 要能对上 JD 原文；JD 里的学历、每周天数、实习时长是硬门槛，"
            "写进报告的「硬条件」，不要占标尺的名额。"
        )
    return head


def rm(path: str) -> str:
    """删掉自己写在草稿区的文件。用户给的材料不碰——那是他的原件。"""
    ws = _WS.get()
    if ws is None:
        return "没有工作区，删不了。"
    p = ws.draft(path)
    if p is None:
        return f"workspace/work/{path} 不在草稿区里，删不了。只能删你自己写在 work 里的文件。"
    if not p.exists():
        return f"workspace/work/{path} 不存在"
    if p.is_dir():
        try:
            left = [q for q in p.rglob("*") if q.is_file()]
            if left:
                return f"workspace/work/{path} 里还有 {len(left)} 个文件，不删非空目录"
        except OSError:
            return f"workspace/work/{path} 读不了"
        p.rmdir()
        return f"已删除目录 workspace/work/{path}"
    p.unlink()
    return f"已删除 workspace/work/{path}"


SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "read_docs",
            "description": (
                "列出用户上传的文件和行数。用户会在界面上传简历、笔记、JD 这类文本文件，"
                "能读的只有这些。path 留空列全部，给了就列那个子目录。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "相对上传目录的子路径，一般留空"}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": (
                "读一个文件的正文，默认前 200 行。只能读用户上传的文本文件"
                "（md、txt、json、csv、yaml）。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "文件名或相对路径，如 \"简历.md\""},
                    "offset": {"type": "integer", "description": "从第几行开始，默认 0"},
                    "limit": {"type": "integer", "description": "读多少行，默认 200，最多 400"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ls",
            "description": (
                "看工作区里有什么，分三段：用户给的文件、你自己写的草稿、已产出的交付物。"
                "不带参数给总览，给了 path 就列那个目录。动手前后都值得看一眼。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "相对路径，如 \"samples\"；一般留空看全部",
                    }
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": (
                "在你的草稿区写一个文件，父目录自动建，同名直接覆盖（这就是改上一版的办法）。"
                "中间产物、样本、临时分析都写这里。"
                "要交付给用户的正式产物不要用这个，用 save，那才会落到产物列表并做格式校验。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "相对路径，如 \"samples/page-01.html\"，可带子目录",
                    },
                    "content": {"type": "string", "description": "完整文件内容"},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "gap",
            "description": "把已存下的能力自评和目标岗位要求对齐，算出每一项差多少。无参数。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "radar",
            "description": (
                "画六维条形图落盘 radar.md。六维由 save(profile) 按档位算好，"
                "这里只读不算。六维名字固定："
                + "、".join(RADAR_AXES)
                + "；没有要求项落进去的维度显示「未覆盖」。"
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "funnel",
            "description": "统计投递记录的各级数量与转化率。无参数。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "apply",
            "description": (
                "记一条投递。用户说投了某家公司、进了笔试、面完了、拿到 offer 或是挂了，"
                "就调它记下来，不要让他自己去改 JSON。"
                "同一家公司同一个岗位再记一次是更新，不是新增。"
                "没投过就别替他记——投递记录是事实，不是计划。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "company": {"type": "string", "description": "公司名，如「字节跳动」"},
                    "role": {"type": "string", "description": "岗位名，如「Agent 应用开发实习生」"},
                    "status": {
                        "type": "string",
                        "enum": STATUSES,
                        "description": "现在到哪一步，默认 applied（已投）",
                    },
                    "date": {
                        "type": "string",
                        "description": "这一步发生的日期，YYYY-MM-DD，留空就是今天",
                    },
                    "note": {"type": "string", "description": "备注，如内推人、投递渠道，可留空"},
                },
                "required": ["company", "role"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "company",
            "description": "查公司库里的招聘流程。不给名字就列出库里有哪些公司。",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "公司名，可留空"}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "quiz",
            "description": "从题库抽题，或揭晓某题的参考答案。不判分。",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["draw", "reveal"]},
                    "topic": {"type": "string", "description": "按 topic 过滤，可留空"},
                    "count": {"type": "integer", "description": "抽几道，默认 3，最多 10"},
                    "qid": {"type": "string", "description": "reveal 时必填，如 Q001"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "save",
            "description": (
                "落盘。target 取值：profile（能力自评 JSON，格式必须严格） / "
                "report（现状·目标·差距）/ projects（候选项目）/ course（课程大纲）/ "
                "resume（简历草稿）/ portfolio（作品集汇总）。"
                "profile 的形状是 {\"skills\":[{\"id\":\"R1\",\"level\":2,"
                "\"evidence\":\"「材料原句」说明为什么是这一档\"}]}；"
                "id 必须和 set_target 定下的标尺一一对应，level 是 0-5 的整数，"
                "按 system 里的档位表给分，两档之间拿不准取低的。"
                f"每项都要有 evidence，至少 {EVIDENCE_MIN} 字，指出材料里的哪一句支持这个分数；"
                "1 档以上必须引一句原话，用「」括起来，引不出原句就是 0 档。"
                "radar 不用给：档位存下后，六维按标尺自动算。"
                "空着或写「熟悉」这类占位会被拒收。"
                "不合格会被拒收，不会写盘。标尺还空着就不能落 profile，先 set_target。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "target": {
                        "type": "string",
                        "enum": list(SAVE_RULES),
                    },
                    "content": {"type": "string", "description": "要写入的完整内容"},
                },
                "required": ["target", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "set_target",
            "description": (
                "定这个工作区的岗位标尺，之后打分和算差距都以它为准。"
                "不知道用户投什么就先问，别自己编一个岗位。"
                "requirements 是 JSON 数组字符串，2-6 项，每项形如 "
                '{"id":"R1","name":"能力名","need":1-5,"stage":"项目",'
                '"why":"JD 或用户原话"}。'
                "need 是岗位对这条能力的要求分量，不是用户当前的分数。"
                "id 用 R1、R2……按顺序编。"
                "stage 写这条能力主要靠哪一层练出来，只能用「项目」「笔试」「面试」这三个词"
                "（界面按它分组，每项各起一个名字会散成六组）；确实说不清的留空。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "role": {"type": "string", "description": "岗位名，如「Agent 应用开发实习生」"},
                    "requirements": {"type": "string", "description": "JSON 数组字符串"},
                    "source": {
                        "type": "string",
                        "description": "要求从哪来：几份 JD、用户原话、还是行业共识。可留空",
                    },
                    "posting": {
                        "type": "string",
                        "description": (
                            "JD 的结构化摘要，JSON 对象字符串，可留空。"
                            '形如 {"title":"岗位名","company":"公司","city":"城市",'
                            '"kind":"日常实习/校招/社招","job_id":"编号","url":"原文链接",'
                            '"duties":["职位描述逐条"],"requirements":["职位要求逐条"]}。'
                            "title、duties、requirements 三样缺一会被拒收；"
                            "给了它，用户回头能在界面上看到这份 JD 从哪来。"
                            "只剩岗位名没有原文时不要填，宁可留空。"
                        ),
                    },
                    "preset": {
                        "type": "string",
                        "description": (
                            "方向 id 或中文名，如 ai-application、后端。"
                            "没有 JD 原文、用户也说不清要求时，用它从离线 JD 统计起草标尺。"
                            "用了它就不要再传 requirements：预设自带整套 name 与 need，"
                            "抄一遍名字就走样，两轮标尺对不上。"
                            "给了 posting 就不能用它。预设是参考不是原文。"
                        ),
                    },
                },
                "required": ["role"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "resume",
            "description": (
                "简历体检：按四项各 25 分给简历打分，落 resume-review.md。"
                "不给 path 就取上传目录里第一份简历。"
                '先 action="read" 拿正文和评分规则，打完分再 action="save" 交 JSON。'
                "quote 必须逐字来自简历，工具会核对，编的会被拒收。"
                "它和 gap 不是一回事：gap 看岗位要的能力缺哪条，它看同一段经历写得行不行。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["read", "save"],
                        "description": "read 取简历和规则，save 交评分",
                    },
                    "path": {
                        "type": "string",
                        "description": "简历文件名，相对上传目录。留空取第一份",
                    },
                    "role": {"type": "string", "description": "对照的岗位名，可留空"},
                    "review": {
                        "type": "string",
                        "description": "save 时给：JSON 字符串，含 items（E1-E4）与 summary",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "mock",
            "description": (
                "模拟面试：start 出题、answer 记作答、wrap 收场落报告。"
                "一次只问一道，用户答完立刻记；不许替他作答，也不许替他编分数。"
                "题没答完不能 wrap。"
                "它和 quiz 不是一回事：quiz 抽题对答案，mock 要他真的说出来，"
                "说完才有一份报告摆进产物。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["start", "answer", "wrap"],
                        "description": "start 出题 / answer 记作答 / wrap 收场",
                    },
                    "topic": {
                        "type": "string",
                        "description": "题库方向，如 Agent、Python、算法，留空抽全部",
                    },
                    "count": {"type": "integer", "description": "本场题数 1-5，默认 3"},
                    "qid": {"type": "string", "description": "answer 时给：哪道题，如 Q007"},
                    "answer": {
                        "type": "string",
                        "description": "answer 时给：用户原话，尽量一字不改",
                    },
                    "report": {
                        "type": "string",
                        "description": "wrap 时给：Markdown 报告，至少两节（## 逐题 / ## 下一步）",
                    },
                    "score": {"type": "integer", "description": "wrap 时可选：0-100 的自评"},
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "rm",
            "description": (
                "删除你写在草稿区的文件或空目录，路径相对 workspace/work。"
                "用户上传的材料（inbox）和产物（out）删不了——那是原件和交付物。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "相对 workspace/work 的路径，如 draft.md",
                    }
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "jobs",
            "description": (
                "查技术方向的行情与预设标尺。数据是字节跳动招聘官网的离线 JD 快照统计，"
                "不是实时岗位，也不代表全行业。"
                "不给 direction 列出所有方向和校招/社招岗位数；"
                "给了就返回该方向的技能提及率、经历信号、社招前三、预设标尺和代表 JD 链接。"
                "用户还没定方向、或只说了岗位名没有 JD 时用它；"
                "拿到方向后可 set_target(preset=方向id) 起草标尺。"
                "覆盖率是 JD 提及率，不是招聘人数、录取概率或薪资，转述时不许换算成这些。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "direction": {
                        "type": "string",
                        "description": "方向 id 或中文名，如 ai-application、后端。留空看总览",
                    }
                },
            },
        },
    },
]

REGISTRY = {
    "read_docs": read_docs,
    "read_file": read_file,
    "ls": ls,
    "write_file": write_file,
    "rm": rm,
    "gap": gap,
    "radar": radar,
    "funnel": funnel,
    "apply": apply,
    "company": company,
    "jobs": jobs,
    "quiz": quiz,
    "resume": resume,
    "mock": mock,
    "set_target": set_target,
    "save": save,
}
