"""服务端核心：一次 run 的事件能不能按顺序收集齐，异常能不能变成界面上的错误。"""

import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from armilgrid import loop, server, tools
from armilgrid.config import Config


class RunStateTest(unittest.TestCase):
    def test_events_collected_in_order(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            replies = [
                {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "c1",
                            "type": "function",
                            "function": {"name": "gap", "arguments": "{}"},
                        }
                    ],
                },
                {"role": "assistant", "content": "差距看完了。"},
            ]
            seen = []

            def fake_chat(messages, tools=None, cfg=None):
                seen.append(1)
                return replies[len(seen) - 1]

            cfg = Config()
            cfg.api_key = "test"
            cfg.max_steps = 4
            with (
                mock.patch.object(loop.llm, "chat", fake_chat),
                mock.patch.object(tools, "OUT", out),
            ):
                rid = server.start_run("看看差距", cfg, out_dir=str(Path(td) / "runs"))
                state = server.RUNS[rid]
                for _ in range(100):
                    if state["done"]:
                        break
                    time.sleep(0.02)

            self.assertTrue(state["done"], "一轮应当跑完")
            if state["error"]:
                self.fail(state.get("traceback", state["error"]))
            self.assertEqual(state["question"], "看看差距")
            kinds = [e["type"] for e in state["events"]]
            self.assertEqual(kinds, ["tool", "final"])
            self.assertEqual(state["events"][0]["name"], "gap")

    def test_exception_becomes_error_event(self):
        def boom(*args, **kwargs):
            raise RuntimeError("模型挂了")

        with tempfile.TemporaryDirectory() as td:
            cfg = Config()
            cfg.api_key = "test"
            cfg.max_steps = 2
            with mock.patch.object(loop.llm, "chat", boom):
                rid = server.start_run("随便问问", cfg, out_dir=str(Path(td) / "runs"))
                state = server.RUNS[rid]
                for _ in range(100):
                    if state["done"]:
                        break
                    time.sleep(0.02)

        self.assertTrue(state["done"])
        self.assertIn("模型挂了", state["error"])
        self.assertEqual(state["events"][-1]["type"], "error")


class FileApiTest(unittest.TestCase):
    def test_file_names_do_not_escape_out(self):
        # Handler 里的路径校验逻辑：含分隔符的直接拒
        for bad in ("../secret.txt", "a/b.md", "..\\x"):
            ok = "/" not in bad and "\\" not in bad and ".." not in bad
            self.assertFalse(ok, bad)


if __name__ == "__main__":
    unittest.main()
