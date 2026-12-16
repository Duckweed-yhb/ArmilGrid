"""固定任务集。五个 case，一个假模型，不需要 key 也不需要网络。

为什么必须有这个：

改一句 prompt、动一下工具参数，如果不跑一遍就不知道坏没坏。
跑真模型要花钱、要等、还不确定这次失败是代码坏了还是模型抽风。
把"模型会怎么回"录死，剩下的全链路——循环、参数解析、工具、预算、
落盘、报错——每次都能用秒级的时间和零成本验一遍。

假模型不是"假装智能"，它只是把模型的话录下来。这里测的是工程，
不是模型水平。真模型的稳定性另说，见 `--twice`。
"""

import contextlib
import io
import json
import shutil
import tempfile
from pathlib import Path

from . import tools
from .config import Config
from .loop import run

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "evals" / "cases"
FIXTURES = ROOT / "evals" / "fixtures"


def _recorder(replies: list[dict], seen: list[int]):
    def chat(messages, tools=None, cfg=None):
        if seen[0] >= len(replies):
            return {"role": "assistant", "content": "（录制已用完：这个 case 的步数不够）"}
        seen[0] += 1
        return replies[seen[0] - 1]

    return chat


def _prepare(case: dict, work: Path) -> Path:
    """搭一个沙盒：真 data/ 拷进去，fixtures 和 case 的 setup 盖在上面。

    data/target.json 在仓库里是空白骨架——新用户得自己定岗位。
    回放用例要的是固定的六项标尺，所以 fixtures 里放了一份，在这里覆盖。
    产品默认和测试输入就此分开：改默认值不会悄悄改变验收基线。
    """
    root = work / "root"
    (root / "data").mkdir(parents=True)
    (root / "out").mkdir()
    for f in (ROOT / "data").glob("*.json"):
        shutil.copy(f, root / "data" / f.name)
    if FIXTURES.is_dir():
        for f in FIXTURES.glob("*.json"):
            shutil.copy(f, root / "data" / f.name)
    for rel, text in case.get("setup", {}).items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return root


def run_case(path: Path, twice: bool = False) -> dict:
    work = Path(tempfile.mkdtemp(prefix="armil-eval-"))
    root = work / "root"
    # case 里用 {root} 指代沙盒，这里换成真路径（正斜杠，免得 JSON 转义再折腾一遍）
    text = path.read_text(encoding="utf-8").replace("{root}", str(root).replace("\\", "/"))
    case = json.loads(text)
    expect = case.get("expect", {})
    old = (tools.BASE, tools.DATA, tools.OUT)
    ledger = tools.interviews_file

    try:
        _prepare(case, work)
        tools.set_root(root)
        # 面试账本不挂在 data/ 下，这里也挪进沙盒，免得回放把真实记录写脏
        tools.interviews_file = lambda: root / "interviews.json"

        def once() -> tuple[str, list[dict]]:
            seen = [0]
            events: list[dict] = []
            cfg = Config()
            cfg.api_key = "eval"
            cfg.max_steps = int(case.get("max_steps", 8))
            cfg.budget = int(case.get("budget", cfg.budget))
            with contextlib.redirect_stdout(io.StringIO()):
                answer = run(
                    case["question"],
                    cfg,
                    out_dir=str(work / "runs"),
                    on_event=lambda k, p: events.append({"type": k, **p}),
                    model=_recorder(case["replies"], seen),
                )
            return answer, events

        answer, events = once()
        problems: list[str] = []

        used = [e["name"] for e in events if e["type"] == "tool"]
        if "tools" in expect and used != expect["tools"]:
            problems.append(f"工具序列不对：期望 {expect['tools']}，实际 {used}")

        for name in expect.get("files", []):
            p = root / "out" / name
            if not p.exists():
                problems.append(f"产物没落盘：out/{name}")
            elif not p.read_text(encoding="utf-8").strip():
                problems.append(f"产物是空的：out/{name}")

        for word in expect.get("answer_contains", []):
            if word not in answer:
                problems.append(f"回答里没有「{word}」")

        if expect.get("budget") and not any(e["type"] == "budget" for e in events):
            problems.append("期望触发上下文预算，但一次都没触发")

        if expect.get("error") and not any(e["type"] == "error" for e in events):
            problems.append("期望报错，但没报")

        if twice:
            names = expect.get("files", [])
            snap = {n: (root / "out" / n).read_text(encoding="utf-8") for n in names}
            answer2, events2 = once()
            used2 = [e["name"] for e in events2 if e["type"] == "tool"]
            if used2 != used:
                problems.append(f"两次工具序列不一致：{used} vs {used2}")
            for n, before in snap.items():
                after = (root / "out" / n).read_text(encoding="utf-8")
                if before != after:
                    problems.append(f"两次产物不一致：out/{n}")

        return {
            "case": case.get("name", path.stem),
            "file": path.name,
            "ok": not problems,
            "problems": problems,
            "tools": used,
            "answer": answer,
        }
    finally:
        tools.BASE, tools.DATA, tools.OUT = old
        tools.interviews_file = ledger
        shutil.rmtree(work, ignore_errors=True)


def run_all(twice: bool = False) -> list[dict]:
    return [run_case(p, twice=twice) for p in sorted(CASES.glob("*.json"))]


def report(results: list[dict]) -> int:
    for r in results:
        mark = "通过" if r["ok"] else "失败"
        print(f"[{mark}] {r['file']}  {r['case']}")
        print(f"        工具：{' → '.join(r['tools']) or '（没调工具）'}")
        for p in r["problems"]:
            print(f"        - {p}")
    bad = [r for r in results if not r["ok"]]
    print()
    print(f"{len(results) - len(bad)} / {len(results)} 通过")
    return 0 if not bad else 1
