"""自检：一条命令回答"这个项目现在算什么状态"。

分两类，不许混：

- **离线可验**：工具齐不齐、数据能不能解析、回放测试过不过、产物目录能不能写。
  这些不需要 key、不需要网络、不需要花钱，随时能跑。
- **要用真模型才算数**：真跑一轮、两次结论是否一致、换机器能不能起来。
  没填 key 之前，这里只能标"待验"，不许打勾。

把"待验"画成勾，是整个项目最容易做的假动作。
"""

import json

from . import tools
from .config import Config
from .evals import report, run_all
from .workspace import RUNS_DIR


def _last_real_run():
    """最近一次真跑过、并且真写出了产物的会话名；没有就返回 None。"""
    if not RUNS_DIR.is_dir():
        return None
    for d in sorted(RUNS_DIR.iterdir(), reverse=True):
        if not d.is_dir() or not (d / "trace.json").exists():
            continue
        out = d / "out"
        if out.is_dir() and any(out.iterdir()):
            return d.name
    return None


def _line(ok: bool | None, name: str, detail: str) -> str:
    mark = "通过" if ok else ("待验" if ok is None else "不通过")
    return f"  [{mark}] {name}  —— {detail}"


def check() -> int:
    print("ArmilGrid 自检")
    print()
    rows: list[str] = []
    failed = 0

    # 1 工具
    n_tools = len(tools.REGISTRY)
    names = [s["function"]["name"] for s in tools.SCHEMAS]
    missing = [n for n in names if n not in tools.REGISTRY]
    ok = n_tools == len(names) and not missing
    failed += 0 if ok else 1
    detail = "schema 与实现一致" if ok else f"对不上：{missing}"
    rows.append(_line(ok, "工具注册", f"{n_tools} 个，{detail}"))

    # 2 数据。标尺空着不算错：刚装好就是空的，用户还没说投什么岗位。
    # 这里只验"四个文件能不能解析"，因为解析不了才是真故障。
    bad = []
    for name in ("target.json", "questions.json", "companies.json", "applications.json"):
        p = tools.DATA / name
        try:
            json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            bad.append(f"{name}（{exc}）")
    try:
        target = json.loads((tools.DATA / "target.json").read_text(encoding="utf-8"))
        n_req = len(target.get("requirements", []))
    except (OSError, json.JSONDecodeError):
        n_req = 0
    ok = not bad
    failed += 0 if ok else 1
    if bad:
        detail = "；".join(bad)
    elif n_req:
        detail = f"四项可解析，标尺 {n_req} 条"
    else:
        detail = "四项可解析，标尺还空着（等用户定岗位，不是故障）"
    rows.append(_line(ok, "数据文件", detail))

    # 3 产物目录
    try:
        tools.OUT.mkdir(parents=True, exist_ok=True)
        probe = tools.OUT / ".probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        ok = True
        detail = "out/ 可写"
    except OSError as exc:
        ok = False
        detail = f"out/ 写不进去：{exc}"
    failed += 0 if ok else 1
    rows.append(_line(ok, "产物目录", detail))

    print("离线可验")
    for r in rows:
        print(r)

    # 4 回放
    print()
    print("回放测试（不需要 key）")
    results = run_all()
    code = report(results)
    failed += 0 if code == 0 else 1

    # 5 真模型
    print()
    print("要用真模型才算数")
    cfg = Config()
    ran = _last_real_run()
    if not cfg.ready():
        rows2 = [
            _line(None, "真跑一轮", "待验（没填 LLM_API_KEY，一次真模型都没调过）"),
            _line(None, "两次结论一致", "待验。同题连跑两次，比 gap 的条目数与编号"),
        ]
    elif ran is None:
        rows2 = [
            _line(None, "真跑一轮", "待验。key 有了，但 runs/ 里还没有带产物的会话"),
            _line(None, "两次结论一致", "待验。同题连跑两次，比 gap 的条目数与编号"),
        ]
    else:
        rows2 = [
            _line(True, "真跑一轮", f"会话 {ran}，产物在 runs/{ran}/out/"),
            _line(None, "两次结论一致", "待验。同题连跑两次，比 gap 的条目数与编号"),
        ]
    for r in rows2:
        print(r)

    print()
    head = "全过" if failed == 0 else f"{failed} 项没过"
    pending = sum(1 for r in rows2 if "待验" in r)
    print(f"离线项：{head}。真模型项：{len(rows2) - pending} 项已验，{pending} 项待验。")
    return 0 if failed == 0 else 1
