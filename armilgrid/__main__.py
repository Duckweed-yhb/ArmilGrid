"""命令行入口。

  python -m armilgrid "你的问题"   跑一轮，出结果
  python -m armilgrid serve        起界面，浏览器打开
"""

import sys

from .config import Config, load_env
from .loop import run


def main() -> int:
    load_env(".env")

    if len(sys.argv) < 2:
        print('用法：python -m armilgrid "你的问题"')
        print("     python -m armilgrid serve [端口]")
        return 1

    if sys.argv[1] == "serve":
        from .server import serve

        port = int(sys.argv[2]) if len(sys.argv) > 2 else 8770
        serve(port)
        return 0

    cfg = Config()
    if not cfg.ready():
        print("没找到 LLM_API_KEY。")
        print("复制 .env.example 为 .env，把 key 填进去。")
        return 1

    answer = run(" ".join(sys.argv[1:]), cfg)
    print()
    print(answer)
    return 0


if __name__ == "__main__":
    sys.exit(main())
