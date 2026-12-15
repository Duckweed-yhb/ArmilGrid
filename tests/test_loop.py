"""循环能不能转：不连真模型，用一个假回复验证"调工具 → 结果回填 → 再问"这条路。"""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from armilgrid import loop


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

            cfg = mock.Mock(max_steps=4)
            with mock.patch.object(loop.llm, "chat", fake_chat):
                answer = loop.run("里面有什么", cfg=cfg, out_dir=str(runs))

            self.assertIn("读完了", answer)
            self.assertEqual(len(rounds), 2, "应当在一次工具调用后拿到最终回答")

            traces = list(runs.glob("*.json"))
            self.assertEqual(len(traces), 1, "每次运行落一份 trace")
            steps = json.loads(traces[0].read_text(encoding="utf-8"))
            self.assertTrue(any(s["role"] == "tool" for s in steps), "trace 里应有工具调用记录")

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

            cfg = mock.Mock(max_steps=4)
            with mock.patch.object(loop.llm, "chat", fake_chat):
                answer = loop.run("随便问问", cfg=cfg, out_dir=str(Path(td) / "runs"))

            self.assertIn("工具不存在", answer)


if __name__ == "__main__":
    unittest.main()
