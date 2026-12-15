"""工具集。每个工具 = 一个纯函数 + 一段 schema，不做类包装。"""

from pathlib import Path

MAX_FILES = 300
MAX_CHARS = 6000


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

    out = "\n".join(lines)
    return out[:MAX_CHARS]


SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "read_docs",
            "description": "列出某个目录下所有 Markdown 文件及其行数。用来了解目录里有哪些档案。",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "目录的绝对路径，例如 E:\\future\\yhb\\02-职业与发展",
                    }
                },
                "required": ["path"],
            },
        },
    },
]

REGISTRY = {"read_docs": read_docs}
