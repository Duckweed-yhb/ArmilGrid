"""工具集。每个工具 = 一个纯函数 + 一段 schema，不做类包装。

设计约束：
- 参数越少越好，路径尽量不给模型填的余地，减少调用错误率。
- 只做确定性的事（读、算、写）。需要理解与判断的活交给循环里的模型。
"""

import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
OUT = BASE / "out"

MAX_FILES = 300
MAX_CHARS = 6000
MAX_READ_LINES = 400


def read_docs(path: str) -> str:
    """列出目录下所有 Markdown，带行数。没有副作用，可以反复调。"""
    root = Path(path)
    if not root.exists():
        return f"路径不存在：{root}"
    if not root.is_dir():
        return f"不是目录：{root}"

    files = sorted(root.rglob("*.md"))[:MAX_FILES]
    if not files:
        return f"{root} 下没有 Markdown"

    lines = [f"{root} 下共 {len(files)} 个 md"]
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        lines.append(f"{len(text.splitlines()):>5}  {f.relative_to(root)}")

    return "\n".join(lines)[:MAX_CHARS]


def read_file(path: str, offset: int = 0, limit: int = 200) -> str:
    """读一个文件的正文，分页。大文件不要一次读完。"""
    p = Path(path)
    if not p.exists():
        return f"文件不存在：{p}"
    if p.is_dir():
        return f"这是目录不是文件：{p}，先用 read_docs 看里面有什么"

    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    if not lines:
        return f"{p.name} 是空文件"

    limit = max(1, min(int(limit), MAX_READ_LINES))
    offset = max(0, int(offset))
    chunk = lines[offset : offset + limit]
    if not chunk:
        return f"offset={offset} 超出范围，全文只有 {len(lines)} 行"

    head = f"{p.name} 第 {offset + 1}-{offset + len(chunk)} 行 / 共 {len(lines)} 行"
    return head + "\n" + "\n".join(chunk)


def gap(profile_path: str = "", target_path: str = "") -> str:
    """拿 out/profile.json 和 data/target.json 对齐，算每一项差多少。"""
    pp = Path(profile_path) if profile_path else OUT / "profile.json"
    tp = Path(target_path) if target_path else DATA / "target.json"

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
        me = "未评" if level is None else f"{level}"
        mark = "OK" if diff <= 0 else f"差{diff}"
        body.append(f"{rid}  {name}  我 {me} / 要 {need}  {mark}  {why}")

    return head + "\n" + "\n".join(body)


def save(target: str, content: str, out_dir: str = "") -> str:
    """落盘。profile 存 JSON，report 存 Markdown。只认这两个目标。"""
    root = Path(out_dir) if out_dir else OUT
    root.mkdir(parents=True, exist_ok=True)

    if target == "profile":
        try:
            json.loads(content)
        except json.JSONDecodeError as exc:
            return f"profile 必须是合法 JSON，当前不是：{exc}"
        path = root / "profile.json"
    elif target == "report":
        if len(content.strip()) < 20:
            return "report 太短了，至少写清现状、目标、差距三段"
        path = root / "career-profile.md"
    else:
        return 'target 只能是 "profile" 或 "report"'

    path.write_text(content, encoding="utf-8")
    return f"已写入 {path}（{len(content)} 字符）"


SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "read_docs",
            "description": "列出某个目录下所有 Markdown 文件及其行数。用来了解目录里有哪些档案。",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "目录的绝对路径"}
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "读一个 Markdown 文件的正文，默认前 200 行。文件长就分段读。",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "文件绝对路径"},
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
            "name": "gap",
            "description": "把已存下的能力自评和目标岗位要求对齐，算出每一项差多少。无参数。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "save",
            "description": (
                "落盘。target=profile 存能力自评 JSON（结构："
                '{"skills":[{"id":"R1","level":0-5,"evidence":"依据"}]}，'
                "id 对应 gap 输出的 R1-R6）；"
                "target=report 存最终报告的 Markdown。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "target": {"type": "string", "enum": ["profile", "report"]},
                    "content": {"type": "string", "description": "要写入的完整内容"},
                },
                "required": ["target", "content"],
            },
        },
    },
]

REGISTRY = {
    "read_docs": read_docs,
    "read_file": read_file,
    "gap": gap,
    "save": save,
}
