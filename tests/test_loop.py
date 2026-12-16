"""循环能不能转：不连真模型，用一个假回复验证"调工具 → 结果回填 → 再问"这条路。"""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from armilgrid import loop
from armilgrid import trace as trace_mod
from armilgrid.config import Config


def _cfg(steps: int = 4) -> Config:
    cfg = Config()
    cfg.api_key = "test"
    cfg.max_steps = steps
    return cfg


class StopTest(unittest.TestCase):
    """界面点停止：这一轮要能停下来，而且已经跑过的过程还在 trace 里。"""

    def test_should_stop_ends_the_turn_and_keeps_trace(self):
        with tempfile.TemporaryDirectory() as td:
            runs = Path(td) / "runs"
            calls = []

            def fake_chat(messages, tools, cfg):
                calls.append(1)
                return {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": f"c{len(calls)}",
                            "type": "function",
                            "function": {"name": "gap", "arguments": "{}"},
                        }
                    ],
                }

            # 第一次进循环时还没停，跑一步之后说停
            with mock.patch.object(loop.llm, "chat", fake_chat):
                answer = loop.run(
                    "算算差距",
                    cfg=_cfg(steps=6),
                    out_dir=str(runs),
                    should_stop=lambda: len(calls) >= 1,
                )

            self.assertEqual(answer, "已停下。")
            self.assertEqual(len(calls), 1, "停了就不该再问模型")
            traces = list(runs.glob("*.json"))
            self.assertTrue(traces, "停下也要留下 trace")
            data = json.loads(traces[0].read_text(encoding="utf-8"))
            self.assertTrue(any(s["role"] == "tool" for s in data["steps"]), "停之前那一步要留着")


class LoopTest(unittest.TestCase):
    def test_tool_call_round_trip(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "a.md").write_text("# 标题\n内容\n", encoding="utf-8")
            runs = root / "runs"

            replies = [
                {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "c1",
                            "type": "function",
                            "function": {
                                "name": "read_docs",
                                "arguments": json.dumps({"path": td}),
                            },
                        }
                    ],
                },
                {"role": "assistant", "content": "读完了，只有一个文件。"},
            ]
            rounds = []

            def fake_chat(messages, tools, cfg):
                rounds.append(len(messages))
                return replies[len(rounds) - 1]

            cfg = _cfg()
            with mock.patch.object(loop.llm, "chat", fake_chat):
                answer = loop.run("里面有什么", cfg=cfg, out_dir=str(runs))

            self.assertIn("读完了", answer)
            self.assertEqual(len(rounds), 2, "应当在一次工具调用后拿到最终回答")

            traces = list(runs.glob("*.json"))
            self.assertEqual(len(traces), 1, "每次运行落一份 trace")
            data = json.loads(traces[0].read_text(encoding="utf-8"))
            self.assertTrue(any(s["role"] == "tool" for s in data["steps"]), "trace 里应有工具调用记录")
            self.assertTrue(data["messages"], "trace 要存下完整上下文，才能接着聊")

    def test_unknown_tool_does_not_crash(self):
        with tempfile.TemporaryDirectory() as td:
            replies = [
                {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "c1",
                            "type": "function",
                            "function": {"name": "not_a_tool", "arguments": "{}"},
                        }
                    ],
                },
                {"role": "assistant", "content": "工具不存在，改用别的说法。"},
            ]
            rounds = []

            def fake_chat(messages, tools, cfg):
                rounds.append(1)
                return replies[len(rounds) - 1]

            cfg = _cfg()
            with mock.patch.object(loop.llm, "chat", fake_chat):
                answer = loop.run("随便问问", cfg=cfg, out_dir=str(Path(td) / "runs"))

            self.assertIn("工具不存在", answer)

    def test_wrong_tool_args_do_not_crash(self):
        """给无参工具塞 action，模型该收到一条「参数不对」，而不是把进程炸了。

        真模型干过这事：gap(action="show") 直接 TypeError，整轮白屏。
        """
        with tempfile.TemporaryDirectory() as td:
            replies = [
                {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "c1",
                            "type": "function",
                            "function": {"name": "gap", "arguments": json.dumps({"action": "show"})},
                        }
                    ],
                },
                {"role": "assistant", "content": "参数传错了，我重来。"},
            ]
            rounds = []
            seen = []

            def fake_chat(messages, tools, cfg):
                rounds.append(1)
                for m in messages:
                    if m.get("role") == "tool":
                        seen.append(m["content"])
                return replies[len(rounds) - 1]

            with mock.patch.object(loop.llm, "chat", fake_chat):
                answer = loop.run("看看差距", cfg=_cfg(), out_dir=str(Path(td) / "runs"))

            self.assertIn("重来", answer)
            self.assertTrue(seen, "参数错误要作为 tool 消息回给模型")
            self.assertIn("不接受这些参数", seen[-1])
            self.assertIn("action", seen[-1])


    def test_trace_round_trip(self):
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
                {"role": "assistant", "content": "看完了。"},
            ]
            rounds = []

            def fake_chat(messages, tools, cfg):
                rounds.append(1)
                return replies[len(rounds) - 1]

            runs = Path(td) / "runs"
            with mock.patch.object(loop.llm, "chat", fake_chat):
                loop.run("看看差距", cfg=_cfg(), out_dir=str(runs))

            path = next(runs.glob("*.json"))
            steps, messages = trace_mod.load(path)
            self.assertEqual(steps[0]["role"], "assistant")
            self.assertEqual(messages[0]["role"], "system", "恢复出来的上下文要以 system 开头")
            self.assertEqual(messages[-1]["content"], "看完了。")

    def test_resume_continues_existing_messages(self):
        seen_sizes = []

        def fake_chat(messages, tools, cfg):
            seen_sizes.append(len(messages))
            return {"role": "assistant", "content": "接着说了。"}

        with tempfile.TemporaryDirectory() as td:
            history = [
                {"role": "system", "content": "系统"},
                {"role": "user", "content": "上一轮的问题"},
                {"role": "assistant", "content": "上一轮的回答"},
            ]
            with mock.patch.object(loop.llm, "chat", fake_chat):
                answer = loop.run("接着问", _cfg(), out_dir=td, messages=history)

            self.assertEqual(answer, "接着说了。")
            self.assertEqual(seen_sizes[0], 4, "旧的三条 + 新的问题")


if __name__ == "__main__":
    unittest.main()
