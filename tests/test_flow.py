"""整条链能不能通：假模型按真实顺序调四个工具，最后要落出 career-profile.md。"""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from armilgrid import loop, tools
from armilgrid.config import Config


def _tool_call(name: str, args: dict, cid: str = "c1") -> dict:
    return {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": cid,
                "type": "function",
                "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)},
            }
        ],
    }


class FlowTest(unittest.TestCase):
    def test_full_chain_produces_report(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            docs = root / "docs"
            docs.mkdir()
            doc = docs / "现状.md"
            doc.write_text("# 现状\n会写 Python 脚本，没做过服务，没做过 agent。", encoding="utf-8")
            out = root / "out"
            data = root / "data"
            data.mkdir()
            (data / "target.json").write_text(
                json.dumps(
                    {
                        "role": "Agent 应用开发实习生",
                        "requirements": [
                            {"id": f"R{i}", "name": f"能力{i}", "need": 4}
                            for i in range(1, 7)
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            profile = {
                "skills": [
                    {
                        "id": f"R{i}",
                        "level": 2 if i == 1 else 0,
                        "evidence": "现状.md 里写「课设做过这块」" if i == 1 else "现状.md 通篇没提到这块",
                    }
                    for i in range(1, 7)
                ]
            }
            report = (
                "# 职业档案\n\n## 现状\n会写 Python 脚本，没做过服务和 agent，"
                "没做过评测。\n\n## 目标\nAgent 应用开发实习，2027 春投。\n\n"
                "## 差距\nR2 缺 4 分，最急；R4 缺 3 分，次之。\n"
            )

            replies = [
                _tool_call("read_docs", {"path": str(docs)}, "c1"),
                _tool_call("read_file", {"path": str(doc)}, "c2"),
                _tool_call("save", {"target": "profile", "content": json.dumps(profile)}, "c3"),
                _tool_call("gap", {}, "c4"),
                _tool_call("save", {"target": "report", "content": report}, "c5"),
                {"role": "assistant", "content": "做完了，报告在 out/career-profile.md。"},
            ]
            seq = iter(replies)
            gap_output = []

            def fake_chat(messages, tools=None, cfg=None):
                reply = next(seq)
                if reply.get("tool_calls") and reply["tool_calls"][0]["function"]["name"] == "gap":
                    gap_output.append(messages[-1])
                return reply

            cfg = Config()
            cfg.api_key = "test"
            cfg.max_steps = 10
            with (
                mock.patch.object(tools, "OUT", out),
                mock.patch.object(tools, "DATA", data),
                mock.patch.object(loop.llm, "chat", fake_chat),
            ):
                answer = loop.run("看看我差什么", cfg=cfg, out_dir=str(root / "runs"))

            self.assertIn("做完了", answer)
            self.assertTrue((out / "profile.json").exists(), "自评要落盘")
            self.assertTrue((out / "career-profile.md").exists(), "报告要落盘")
            self.assertIn("R2 缺 4 分", (out / "career-profile.md").read_text(encoding="utf-8"))

            traces = list((root / "runs").glob("*.json"))
            self.assertEqual(len(traces), 1)
            data = json.loads(traces[0].read_text(encoding="utf-8"))
            called = [s["content"].split("(")[0] for s in data["steps"] if s["role"] == "tool"]
            self.assertEqual(called, ["read_docs", "read_file", "save", "gap", "save"])


if __name__ == "__main__":
    unittest.main()
