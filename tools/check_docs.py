"""检查中英文档是否同构：有 X.en.md 就必须有 X.md，且二三级标题结构对得上。

只比结构不比文字——译文本来就不逐字对应，但章节该一一对应。
CI 跑它，防止一边改了、另一边忘了。
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_PARTS = {".venv", ".git", "runs", "out", "__pycache__", "node_modules"}


def shape(path):
    levels = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## ") or line.startswith("### "):
            levels.append(line.split(" ", 1)[0])
    return levels


def main():
    problems = []
    pairs = 0
    for en in sorted(ROOT.rglob("*.en.md")):
        if any(part in SKIP_PARTS for part in en.relative_to(ROOT).parts):
            continue
        zh = en.with_name(en.name.replace(".en.md", ".md"))
        if not zh.exists():
            problems.append(f"{en.relative_to(ROOT)}: 缺中文对应文件 {zh.name}")
            continue
        pairs += 1
        a, b = shape(zh), shape(en)
        if a == b:
            continue
        detail = []
        for i in range(max(len(a), len(b))):
            left = a[i] if i < len(a) else "—"
            right = b[i] if i < len(b) else "—"
            if left != right:
                detail.append(f"  第 {i + 1} 节：中文 {left} / 英文 {right}")
        problems.append(
            f"{en.relative_to(ROOT)}: 结构不一致（中文 {len(a)} 节，英文 {len(b)} 节）\n"
            + "\n".join(detail[:8])
        )

    if problems:
        print("\n".join(problems))
        print(f"\n{len(problems)} 对文档结构不一致")
        return 1
    print(f"{pairs} 对中英文档结构一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
