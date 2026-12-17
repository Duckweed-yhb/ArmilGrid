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


# 同一份材料两轮跑下来，每项差一档以内算一致。
# 差一档是模型在相邻两档之间摆，档位本来就切不出更细；差两档就是判断本身不稳。
TOLERANCE = 1


def _recent_profiles(limit: int = 2) -> list[tuple[str, dict]]:
    if not RUNS_DIR.is_dir():
        return []
    found: list[tuple[str, dict]] = []
    for d in sorted(RUNS_DIR.iterdir(), reverse=True):
        p = d / "out" / "profile.json"
        if not p.is_file():
            continue
        try:
            found.append((d.name, json.loads(p.read_text(encoding="utf-8"))))
        except (OSError, json.JSONDecodeError):
            continue
        if len(found) >= limit:
            break
    return found


def twice_check() -> tuple[bool | None, str]:
    """比最近两轮的档位。返回 (结论, 说明)。

    结论 None 表示没法比：不到两轮，或者两轮的标尺项根本不是同一套。
    """
    profs = _recent_profiles(2)
    if len(profs) < 2:
        return None, "待验。同一份材料连跑两次，比每项档位（容差 1 档）"
    (na, a), (nb, b) = profs
    ra = {str(s.get("id")): s.get("level") for s in a.get("skills") or [] if isinstance(s, dict)}
    rb = {str(s.get("id")): s.get("level") for s in b.get("skills") or [] if isinstance(s, dict)}
    if not ra or not rb or set(ra) != set(rb):
        return (
            None,
            f"没法比：{nb} 与 {na} 的标尺项不一样"
            f"（{len(rb)} 项 vs {len(ra)} 项），先同一套标尺再跑一轮",
        )
    diff: list[str] = []
    worst = 0
    for rid in sorted(ra):
        d = abs(int(ra[rid]) - int(rb[rid]))
        worst = max(worst, d)
        if d:
            diff.append(f"{rid} {rb[rid]}→{ra[rid]}")
    span = f"{nb} / {na}"
    if worst <= TOLERANCE:
        body = "每项档位全同" if not diff else "、".join(diff) + f"，最大差 {worst} 档"
        return True, f"{span}：{body}（容差 {TOLERANCE} 档）"
    return False, f"{span}：" + "、".join(diff) + f"，最大差 {worst} 档，超出容差 {TOLERANCE} 档"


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
    twice, twice_detail = twice_check()
    if not cfg.ready():
        rows2 = [
            _line(None, "真跑一轮", "待验（没填 LLM_API_KEY，一次真模型都没调过）"),
            _line(None, "两次结论一致", "待验。同一份材料连跑两次，比每项档位"),
        ]
    elif ran is None:
        rows2 = [
            _line(None, "真跑一轮", "待验。key 有了，但 runs/ 里还没有带产物的会话"),
            _line(None, "两次结论一致", "待验。同一份材料连跑两次，比每项档位"),
        ]
    else:
        rows2 = [
            _line(True, "真跑一轮", f"会话 {ran}，产物在 runs/{ran}/out/"),
            _line(twice, "两次结论一致", twice_detail),
        ]
    for r in rows2:
        print(r)

    print()
    head = "全过" if failed == 0 else f"{failed} 项没过"
    pending = sum(1 for r in rows2 if "待验" in r)
    print(f"离线项：{head}。真模型项：{len(rows2) - pending} 项已验，{pending} 项待验。")
    if twice is False:
        print(
            "两次不一致：先把档位规则收紧，别把容差往上调"
            "——容差调到 2 档，这份档案就没有可比的分数了。"
        )
    return 0 if failed == 0 else 1
