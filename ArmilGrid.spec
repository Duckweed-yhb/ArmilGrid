# -*- mode: python ; coding: utf-8 -*-
"""打包成 Windows 桌面应用。

    .venv\\Scripts\\pyinstaller ArmilGrid.spec

产物在 dist/ArmilGrid/，双击 ArmilGrid.exe 就开一个窗口，没有地址栏。

为什么不是单文件 exe：pywebview 在 Windows 上通过 pythonnet 加载 .NET，
单文件每次启动都要把运行时解到临时目录，冷启动几十秒。多一个文件夹，
换来"双击就开"，这笔账划算。

`armilgrid/web` 和 `data` 必须显式带上：打包后代码在 PYZ 里，
但这两样是运行时才去读的文件，没人会自动帮你收。
"""

from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

# 所有路径都从 spec 所在目录推导：PyInstaller 默认只把入口脚本所在的 tools\
# 加进搜索路径，不写 pathex 的话 armilgrid 包不会进 PYZ，exe 启动即崩。
ROOT = Path(SPECPATH)

datas = [
    (str(ROOT / "armilgrid" / "web"), "armilgrid/web"),
    (str(ROOT / "data"), "data"),
    (str(ROOT / ".env.example"), "."),
]

hiddenimports = collect_submodules("webview") + [
    "clr_loader",
    "pythonnet",
    "webview.platforms.edgechromium",
    "webview.platforms.winforms",
]

a = Analysis(
    [str(ROOT / "tools" / "app_entry.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "numpy", "pandas", "matplotlib"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ArmilGrid",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="ArmilGrid",
)
