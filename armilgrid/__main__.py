"""命令行入口。

  python -m armilgrid app               开桌面窗口（双击 exe 就是这条路）
  python -m armilgrid "你的问题"          跑一轮，出结果
  python -m armilgrid --docs D:\\档案 "看我的简历"   先把一个目录的材料拷进工作区再问
  python -m armilgrid --resume runs/x/trace.json "接着问"   接着上次那轮聊
  python -m armilgrid serve [端口]        起界面，浏览器打开
  python -m armilgrid eval [--twice]      跑固定任务集
  python -m armilgrid check               自检：这个项目现在算什么状态
"""

import sys
from pathlib import Path

from .config import Config, load_env
from .loop import run
from .paths import env_file
from .trace import load
from .workspace import RUNS_DIR, Workspace, seed_from

USAGE = """用法：
  python -m armilgrid app                      开桌面窗口
  python -m armilgrid "你的问题"                跑一轮
  python -m armilgrid --docs <目录> "你的问题"    先拷一批本地材料进来再跑
  python -m armilgrid --resume <trace.json> "接着问"  接着上次聊
  python -m armilgrid serve [端口]              起界面（默认 8770）
  python -m armilgrid eval [--twice]            跑固定任务集
  python -m armilgrid check                     自检"""


def _take_docs(args: list[str]) -> tuple[str, list[str], bool]:
    """把 --docs <目录> 从参数里摘出来，剩下的当问题。

    以前这里是环境变量 ARMIL_DOCS：装完软件自动去某个固定目录拷材料。
    那是开发者自己的路径，换个人装就是一条不通的路。改成显式参数：
    不写就不拷，写了才拷，问题就是这次想干什么。
    """
    if "--docs" not in args:
        return "", args, True
    i = args.index("--docs")
    if i + 1 >= len(args):
        print("--docs 后面要跟一个目录。")
        return "", args[:i], False
    docs = args[i + 1]
    rest = args[:i] + args[i + 2 :]
    if not Path(docs).is_dir():
        print(f"--docs 给的目录不存在：{docs}")
        return "", rest, False
    return docs, rest, True


def main() -> int:
    load_env(str(env_file()))
    args = sys.argv[1:]

    if not args:
        print(USAGE)
        return 1

    cmd = args[0]

    if cmd in ("-h", "--help", "help"):
        print(USAGE)
        return 0

    if cmd == "app":
        from .desktop import main as desktop

        return desktop()

    if cmd == "serve":
        from .server import serve

        serve(int(args[1]) if len(args) > 1 else 8770)
        return 0

    if cmd == "eval":
        from .evals import report, run_all

        return report(run_all(twice="--twice" in args))

    if cmd == "check":
        from .check import check

        return check()

    cfg = Config()
    if not cfg.ready():
        print("没找到 LLM_API_KEY。")
        print("复制 .env.example 为 .env，把 key 填进去。")
        return 1

    if cmd == "--resume":
        if len(args) < 2:
            print("要接哪一次？给个 runs/ 下的路径。")
            return 1
        steps, messages = load(args[1])
        if not messages:
            print(f"{args[1]} 里没有对话上下文，起不了。老的 trace 只存过程，不存上下文。")
            return 1
        question = " ".join(args[2:]) or "接着上次继续"
        parent = Path(args[1]).resolve().parent
        ws = Workspace(parent) if (parent / "inbox").is_dir() else None
        print(f"接上 {len(messages)} 条消息，共 {len(steps)} 步记录。")
        if ws:
            print(f"[会话] {ws.root}")
        answer = run(question, cfg, messages=messages, ws=ws)
    else:
        docs, rest, ok = _take_docs(args)
        if not ok:
            return 1
        if not rest:
            print("要给个问题，比如：python -m armilgrid --docs D:\\档案 \"看我的简历差什么\"")
            return 1
        ws = Workspace.create(RUNS_DIR)
        if docs:
            n = seed_from(ws, docs)
            print(f"[材料] 从 {docs} 拷了 {n} 个文本文件进来")
        print(f"[会话] {ws.root}")
        print("      下次接着聊：python -m armilgrid --resume "
              f"{ws.root / 'trace.json'} \"接着问\"")
        answer = run(" ".join(rest), cfg, ws=ws)

    print()
    print(answer)
    return 0


if __name__ == "__main__":
    sys.exit(main())
