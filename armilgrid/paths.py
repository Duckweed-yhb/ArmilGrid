"""东西放在哪。

在仓库里跑的时候，什么都在仓库根：`runs/`、`.env`、`data/`。
打成 exe 之后仓库没了，得换个地方——但换到哪不能由打包工具猜，
否则装到 `Program Files` 之后第一轮就会因为写不了 `runs/` 而挂。

规则只有一条：**能写的地方优先**，其次才是好看。

- 打包后：先试 exe 同级目录（便携，放桌面、U 盘、D 盘都能用）；
  不可写（装在 Program Files）就退到 `%APPDATA%\\ArmilGrid`
- 开发时：仓库根，行为和以前一模一样
"""

import os
import sys
from pathlib import Path


def frozen() -> bool:
    """是不是被打包过。PyInstaller 会设 sys.frozen。"""
    return bool(getattr(sys, "frozen", False))


def _writable(directory: Path) -> bool:
    """真去写一个文件再删掉。只查 os.access 在 Windows 上会骗人。"""
    try:
        directory.mkdir(parents=True, exist_ok=True)
        probe = directory / ".armil_write_probe"
        probe.write_text("", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


def bundle_dir() -> Path:
    """只读资源在哪：`web/index.html`、`data/` 里那几份标尺模板。

    单文件 exe 运行时这些被解到临时目录（sys._MEIPASS），
    所以不能拿 `__file__` 往上找仓库根——那里已经不是仓库了。
    """
    if frozen():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


def home() -> Path:
    """可写的数据目录：`runs/` 和 `.env` 都在这下面。"""
    if not frozen():
        return Path(__file__).resolve().parent.parent
    beside = Path(sys.executable).resolve().parent
    if _writable(beside / "runs"):
        return beside
    roaming = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    fallback = roaming / "ArmilGrid"
    _writable(fallback / "runs")
    return fallback


def env_file() -> Path:
    return home() / ".env"


def applications_file() -> Path:
    """投递记录。全局一份，不随会话走。

    标尺是"这个岗位要什么"，一个会话一份说得通：同时投两个方向，两套标尺互不干扰。
    投递记录不一样——它记的是"我已经投了哪些"，换一个会话再看，还是同一份事实。
    放会话里，用户问一句"我现在转化率多少"，答案取决于他打开了哪个会话，
    那是错的。所以它落在可写目录的根上，谁也复制不走。
    """
    return home() / "applications.json"


def interviews_file() -> Path:
    """模拟面试的场次记录，跟投递记录一样全局一份。

    一场面试的正文写在会话的 out/ 里，这里只存一行摘要：
    哪天、什么方向、几道题、自评多少。攒够几场才能看出"是没准备还是没发挥"。
    """
    return home() / "interviews.json"
