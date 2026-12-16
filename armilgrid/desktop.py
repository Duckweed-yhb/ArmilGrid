"""桌面窗口。双击 exe 看到的就是这个。

不装 Electron、不开浏览器、不露地址栏：起一个只绑 127.0.0.1 的本地服务，
把窗口指过去。关窗时服务跟着停，端口不留着，下次打开还是干净的。

为什么要这一步：同一个页面在浏览器里打开，地址栏、书签栏、标签页都在，
人一眼就知道这是"网页"。装成一个窗口之后，它才是这个项目自己的样子。
"""

import socket
import threading

from .paths import bundle_dir, env_file


def first_run() -> None:
    """头一次打开：旁边没有 .env，就把模板抄一份过去。

    不抄的话，界面一进来就弹"还差一个 API Key"，地址还得自己填。
    抄一份之后，用户只需要在设置里粘 key，别的一行不用碰。
    """
    target = env_file()
    if target.exists():
        return
    sample = bundle_dir() / ".env.example"
    if not sample.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(sample.read_text(encoding="utf-8"), encoding="utf-8")


def free_port(start: int = 8770, tries: int = 40) -> int:
    """从 8770 往上找一个能用的端口。

    被占就往后挪，而不是弹一个 Errno 10048 让用户去猜——
    「再开一个」是这个软件最正常的用法，不该报错。
    """
    for port in range(start, start + tries):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    with socket.socket() as probe:  # 40 个都被占，交给系统挑一个空的
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def main() -> int:
    try:
        import webview
    except ImportError:
        print("没装 pywebview。装一下：.venv\\Scripts\\pip install pywebview")
        print("或者先用浏览器版：python -m armilgrid serve")
        return 1

    from .server import make_server

    first_run()
    httpd = make_server(free_port())
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    webview.create_window(
        "ArmilGrid",
        f"http://127.0.0.1:{port}",
        width=1360,
        height=900,
        min_size=(1000, 660),
    )
    webview.start()

    httpd.shutdown()
    httpd.server_close()
    return 0
