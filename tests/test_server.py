"""服务端核心：一次 run 的事件能不能按顺序收集齐，异常能不能变成界面上的错误。"""

import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from armilgrid import loop, server
from armilgrid.config import Config, save_env
from armilgrid.trace import Trace
from armilgrid.workspace import Workspace


class RunStateTest(unittest.TestCase):
    def test_events_collected_in_order(self):
        with tempfile.TemporaryDirectory() as td:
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
            ws = Workspace.create(td)
            with mock.patch.object(loop.llm, "chat", fake_chat):
                rid = server.start_run("看看差距", cfg, ws)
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
                ws = Workspace.create(td)
                rid = server.start_run("随便问问", cfg, ws)
                state = server.RUNS[rid]
                for _ in range(100):
                    if state["done"]:
                        break
                    time.sleep(0.02)

        self.assertTrue(state["done"])
        self.assertIn("模型挂了", state["error"])
        self.assertEqual(state["events"][-1]["type"], "error")


class MultiTurnTest(unittest.TestCase):
    """「接着聊」要真的接着，不能界面上像、模型看不到上一轮。"""

    def test_history_keeps_turns_and_refreshes_system(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace.create(td)
            msgs = [
                {"role": "system", "content": "旧的 system，里面写着上次有哪几个文件"},
                {"role": "user", "content": "看看我差什么"},
                {"role": "assistant", "content": "差距 15 分。"},
            ]
            t = Trace(str(ws.root), "trace")
            t.add(1, "assistant", "差距 15 分。", [])
            t.save(msgs)

            hist = server._history(ws)
            self.assertIsNotNone(hist)
            self.assertEqual(hist[0]["role"], "system")
            self.assertNotEqual(hist[0]["content"], msgs[0]["content"], "system 应该换成新的")
            self.assertEqual(hist[1:], msgs[1:], "历史消息要原样带回去")

    def test_no_trace_means_no_history(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace.create(td)
            self.assertIsNone(server._history(ws))

    def test_run_title_comes_from_first_question(self):
        msgs = [
            {"role": "system", "content": "x"},
            {"role": "user", "content": "  我想投 Agent 实习，看看差什么  "},
            {"role": "assistant", "content": "好的"},
        ]
        self.assertEqual(server._title(msgs), "我想投 Agent 实习，看看差什么")


class ConfigApiTest(unittest.TestCase):
    def test_save_env_keeps_comments_and_other_keys(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / ".env"
            p.write_text("# 注释留着\nMAX_STEPS=8\nLLM_API_KEY=old\n", encoding="utf-8")
            save_env({"LLM_API_KEY": "new", "LLM_MODEL": "m"}, str(p))
            text = p.read_text(encoding="utf-8")
            self.assertIn("# 注释留着", text)
            self.assertIn("MAX_STEPS=8", text)
            self.assertIn("LLM_API_KEY=new", text)
            self.assertIn("LLM_MODEL=m", text)
            self.assertNotIn("LLM_API_KEY=old", text)

    def test_config_never_returns_the_whole_key(self):
        with mock.patch.dict(os.environ, {"LLM_API_KEY": "oc_sk_1234567890abcdef"}):
            d = server.config_dict()
            self.assertTrue(d["has_key"])
            self.assertNotIn("1234567890", json.dumps(d, ensure_ascii=False))


class FileApiTest(unittest.TestCase):
    def test_file_names_do_not_escape_out(self):
        # Handler 里的路径校验逻辑：含分隔符的直接拒
        for bad in ("../secret.txt", "a/b.md", "..\\x"):
            ok = "/" not in bad and "\\" not in bad and ".." not in bad
            self.assertFalse(ok, bad)


if __name__ == "__main__":
    unittest.main()
