"""命令行入口：python -m armilgrid "你的问题" """

import sys

from .config import Config, load_env
from .loop import run


def main() -> int:
    load_env(".env")
    cfg = Config()

    if len(sys.argv) < 2:
        print('用法：python -m armilgrid "你的问题"')
        print('例如：python -m armilgrid "看看我的职业档案里都有什么"')
        return 1

    if not cfg.ready():
        print("没找到 LLM_API_KEY。")
        print("复制 .env.example 为 .env，把 key 填进去。")
        return 1

    question = " ".join(sys.argv[1:])
    answer = run(question, cfg)
    print()
    print(answer)
    return 0


if __name__ == "__main__":
    sys.exit(main())
