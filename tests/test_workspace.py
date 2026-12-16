"""工作区的边界。这是「面向别人」和「面向我自己」的分界线，测死它。

模型能读到的只有 inbox 里的东西。它不是靠自觉，是靠 safe() 返回 None。
"""

import tempfile
import unittest

from armilgrid import tools
from armilgrid.loop import new_messages
from armilgrid.workspace import Workspace


class BoundsTest(unittest.TestCase):
    def test_safe_stays_inside_inbox(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace(td)
            ws.ensure()
            self.assertEqual(ws.safe(""), ws.inbox.resolve())
            self.assertEqual(ws.safe("a.md"), ws.inbox.resolve() / "a.md")
            self.assertIsNone(ws.safe("../escape.md"))
            self.assertIsNone(ws.safe("a/../../escape.md"))
            self.assertIsNone(ws.safe("/etc/passwd"))
            self.assertIsNone(ws.safe("C:/Windows/win.ini"))

    def test_upload_drops_directory_part(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace(td)
            ws.ensure()
            p = ws.write_inbox("..\\..\\evil.md", b"x")
            self.assertIsNotNone(p)
            self.assertEqual(p.parent, ws.inbox)
            self.assertIsNone(ws.write_inbox("", b"x"))
            self.assertIsNone(ws.write_inbox(".hidden", b"x"))

    def test_tools_refuse_outside_paths(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace(td)
            ws.ensure()
            token = tools.use(ws)
            try:
                self.assertIn("不在用户上传的目录里", tools.read_file("../x.md"))
                self.assertIn("不在用户上传的目录里", tools.read_docs("../.."))
            finally:
                tools.reset(token)

    def test_empty_inbox_makes_agent_ask(self):
        """一条空目录也要说的规矩：没有材料就问人，别对着空目录读六步。"""
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace(td)
            ws.ensure()
            system = new_messages("帮我看看差什么", ws)[0]["content"]
            self.assertIn("还什么都没给", system)
            self.assertIn("不要调 read_docs", system)

    def test_seeded_inbox_is_listed(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace(td)
            ws.ensure()
            ws.write_inbox("简历.md", b"x")
            system = new_messages("帮我看看差什么", ws)[0]["content"]
            self.assertIn("简历.md", system)
            self.assertNotIn("不要调 read_docs", system)

    def test_save_lands_in_session_out(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace(td)
            ws.ensure()
            token = tools.use(ws)
            try:
                body = "# 差距报告\n\n## 现状\n\n" + "说明" * 60 + "\n\n## 下一步\n\n先补评测。"
                tools.save("report", body)
            finally:
                tools.reset(token)
            self.assertTrue((ws.out / "career-profile.md").exists())


if __name__ == "__main__":
    unittest.main()
