"""命令行入口。

  python -m armilgrid "你的问题"          跑一轮，出结果
  python -m armilgrid --resume runs/x.json "接着问"   接着上次那轮聊
  python -m armilgrid serve [端口]        起界面，浏览器打开
  python -m armilgrid eval [--twice]      跑固定任务集
  python -m armilgrid check               自检：这个项目现在算什么状态
"""

import sys

from .config import Config, load_env
from .loop import run
from .trace import load

USAGE = """用法：
  python -m armilgrid "你的问题"                跑一轮
  python -m armilgrid --resume runs/x.json "接着问"  接着上次聊
  python -m armilgrid serve [端口]              起界面（默认 8770）
  python -m armilgrid eval [--twice]            跑固定任务集
  python -m armilgrid check                     自检"""


def main() -> int:
    load_env(".env")
    args = sys.argv[1:]

    if not args:
        print(USAGE)
        return 1

    cmd = args[0]

    if cmd in ("-h", "--help", "help"):
        print(USAGE)
        return 0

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
        print(f"接上 {len(messages)} 条消息，共 {len(steps)} 步记录。")
        answer = run(question, cfg, messages=messages)
    else:
        answer = run(" ".join(args), cfg)

    print()
    print(answer)
    return 0


if __name__ == "__main__":
    sys.exit(main())
