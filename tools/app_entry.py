"""打包入口。

PyInstaller 要一个真文件当起点，不能直接指到某个模块里的函数，
所以这里只做一件事：把桌面窗口的 main 调起来。
"""

import sys

from armilgrid.desktop import main

if __name__ == "__main__":
    sys.exit(main())
