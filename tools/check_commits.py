"""检查提交信息是否合规。

规范是 Conventional Commits 的一个子集，写在 CONTRIBUTING.md「提交信息」一节。
这里只管最近若干条——历史不追溯。旧提交是口语写的，改它们要改写历史，
而历史已经打了 release tag，代价远大于收益。

    python tools/check_commits.py          # 最近 10 条
    python tools/check_commits.py --n 1    # 只看最新一条，CI 用这个
    python tools/check_commits.py --all    # 全看，偶尔盘一次
"""

import re
import subprocess
import sys

TYPES = (
    "feat",
    "fix",
    "docs",
    "style",
    "refactor",
    "perf",
    "test",
    "build",
    "ci",
    "chore",
    "revert",
)

# type(scope)!: subject。scope 可省；! 表示破坏性变更。
HEADER = re.compile(r"^(?P<type>[a-z]+)(?:\((?P<scope>[a-z0-9/_-]+)\))?!?: \S.*$")
MAX_SUBJECT = 72


def commits(n: int | None) -> list[str]:
    cmd = ["git", "log", "--no-merges", "--format=%s", "-z"]
    if n:
        cmd.append(f"-{n}")
    out = subprocess.run(cmd, capture_output=True, check=False)
    if out.returncode != 0:
        print("读不到 git log：" + out.stderr.decode("utf-8", "replace").strip())
        return []
    text = out.stdout.decode("utf-8", "replace")
    return [c.strip() for c in text.split("\0") if c.strip()]


def problems(header: str) -> list[str]:
    got = []
    m = HEADER.match(header)
    if not m:
        return ["不是 <type>(<scope>): <说明> 的形状"]
    if m.group("type") not in TYPES:
        got.append(f"type「{m.group('type')}」不在 {'、'.join(TYPES)} 里")
    subject = header.split(": ", 1)[1] if ": " in header else ""
    if len(subject) > MAX_SUBJECT:
        got.append(f"说明有 {len(subject)} 字，超过 {MAX_SUBJECT}")
    if subject.endswith("。"):
        got.append("说明末尾不加句号")
    if subject[:1].isascii() and subject[:1].islower():
        got.append("说明是英文时首字母大写")
    return got


def main(argv: list[str]) -> int:
    n: int | None = 10
    if "--all" in argv:
        n = None
    elif "--n" in argv:
        i = argv.index("--n")
        try:
            n = max(1, int(argv[i + 1]))
        except (IndexError, ValueError):
            print("--n 后面要跟一个数字")
            return 2

    items = commits(n)
    if not items:
        print("没有可检查的提交")
        return 0

    bad = [(h, problems(h)) for h in items]
    bad = [(h, p) for h, p in bad if p]
    if bad:
        print(f"最近 {len(items)} 条里有 {len(bad)} 条不合规：\n")
        for h, ps in bad:
            print(f"  {h}")
            for p in ps:
                print(f"    - {p}")
        print("\n规范见 CONTRIBUTING.md「提交信息」。")
        return 1
    print(f"最近 {len(items)} 条提交信息都合规")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
