"""简历体检与模拟面试：拦住编造的引文，也拦住"没答完就出报告"。"""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock as umock

from armilgrid import tools

RESUME = """# 张一鸣

电话 138-0000-0000 · 哈尔滨工业大学（深圳）电气工程 2024 级

## 项目
- 校园失物招领平台：负责后端接口开发，使用 Flask 和 MySQL
- 抓取脚本：用 Python 抓取教务通知，600 行，每天跑一次

## 技能
Python、Flask、MySQL、Git
"""

QUESTIONS = {
    "questions": [
        {"id": "Q001", "topic": "Agent", "level": 2, "question": "Agent 循环怎么防止死循环？"},
        {"id": "Q002", "topic": "Agent", "level": 2, "question": "工具调用失败怎么处理？"},
        {"id": "Q003", "topic": "Python", "level": 1, "question": "可变默认参数有什么坑？"},
    ]
}


class Base(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        (self.root / "data").mkdir()
        (self.root / "data" / "questions.json").write_text(
            json.dumps(QUESTIONS, ensure_ascii=False), encoding="utf-8"
        )
        self._saved = (tools.BASE, tools.DATA, tools.OUT)
        tools.set_root(self.root)
        self.resume = self.root / "简历.md"
        self.resume.write_text(RESUME, encoding="utf-8")

    def tearDown(self):
        tools.set_root(self._saved[0])
        tools.BASE, tools.DATA, tools.OUT = self._saved
        self._td.cleanup()

    def review(self, **over):
        rows = [
            {
                "id": "E1",
                "score": 14,
                "quote": "负责后端接口开发，使用 Flask 和 MySQL",
                "issue": "只有职责，没有结果",
                "rewrite": "用 Flask 写 9 个接口，日活 300 人",
            },
            {
                "id": "E2",
                "score": 12,
                "quote": "Python、Flask、MySQL、Git",
                "issue": "没有和目标岗位的 JD 对上",
                "rewrite": "Python（Flask 接口）、MySQL（索引与慢查询）、Git",
            },
            {
                "id": "E3",
                "score": 18,
                "quote": "校园失物招领平台",
                "issue": "项目没写时间，顺序也乱",
                "rewrite": "2026.03-2026.05 校园失物招领平台（Flask + MySQL）",
            },
            {
                "id": "E4",
                "score": 16,
                "quote": "用 Python 抓取教务通知，600 行",
                "issue": "行数不是结果",
                "rewrite": "用 Python 抓 3 个学院的通知页，每天 08:00 跑，失败重试 3 次",
            },
        ]
        for row in rows:
            for k, v in over.items():
                if row["id"] == k.split("_")[0]:
                    row[k.split("_", 1)[1]] = v
        return json.dumps({"items": rows, "summary": "先把项目换成动词 + 数字。"}, ensure_ascii=False)


class ResumeTest(Base):
    def test_read_gives_body_and_rule(self):
        out = tools.resume(path=str(self.resume))
        self.assertIn("校园失物招领平台", out)
        self.assertIn("E1", out)
        self.assertIn("逐字抄", out)

    def test_save_sums_scores_itself(self):
        payload = json.loads(self.review())
        payload["total"] = 999  # 模型自报的总分不作数
        msg = tools.resume(
            action="save",
            path=str(self.resume),
            review=json.dumps(payload, ensure_ascii=False),
        )
        self.assertIn("60/100", msg)  # 14+12+18+16

        out = self.root / "out"
        self.assertTrue((out / "resume-review.md").exists())
        data = json.loads((out / "resume-review.json").read_text(encoding="utf-8"))
        self.assertEqual(data["total"], 60)
        self.assertEqual([x["id"] for x in data["items"]], ["E1", "E2", "E3", "E4"])

    def test_rejects_invented_quote(self):
        review = self.review(E2_quote="主导过百万并发的网关重构")
        msg = tools.resume(action="save", path=str(self.resume), review=review)
        self.assertIn("找不到", msg)
        self.assertFalse((self.root / "out" / "resume-review.md").exists())

    def test_rejects_missing_row(self):
        payload = json.loads(self.review())
        payload["items"] = [x for x in payload["items"] if x["id"] != "E3"]
        msg = tools.resume(
            action="save",
            path=str(self.resume),
            review=json.dumps(payload, ensure_ascii=False),
        )
        self.assertIn("E3", msg)
        self.assertIn("四项", msg)

    def test_rejects_out_of_range_score(self):
        msg = tools.resume(
            action="save", path=str(self.resume), review=self.review(E1_score=31)
        )
        self.assertIn("0-25", msg)


class MockTest(Base):
    def setUp(self):
        super().setUp()
        self._patch = umock.patch.object(
            tools, "interviews_file", lambda: self.root / "interviews.json"
        )
        self._patch.start()

    def tearDown(self):
        self._patch.stop()
        super().tearDown()

    def test_start_lists_questions(self):
        out = tools.mock(action="start", topic="Agent", count=2)
        self.assertIn("开场：2 题", out)
        self.assertIn("Q001", out)
        self.assertIn("Q002", out)

    def test_cannot_wrap_before_answering(self):
        tools.mock(action="start", count=1)
        msg = tools.mock(action="wrap", report="## 逐题\n\n还行。\n\n## 下一步\n\n多练。" * 8)
        self.assertIn("没答", msg)

    def test_short_answer_refused(self):
        tools.mock(action="start", count=1)
        msg = tools.mock(action="answer", qid="Q001", answer="不会")
        self.assertIn("评不出东西", msg)

    def test_full_run_writes_report_and_ledger(self):
        tools.mock(action="start", topic="Agent", count=1)
        tools.mock(
            action="answer",
            qid="Q001",
            answer="给循环加步数上限，每步比对工具名和参数，连续两次一样就停，另外设总时长超时就退出。",
        )
        report = (
            "## 逐题\n\nQ001 说到了步数上限和重复调用两条，少了「状态机卡在同一状态」这种情况，"
            "也没提怎么把失败输出给用户。\n\n## 下一步\n\n把这三条按顺序背熟，下一场换 Q002。\n"
        )
        msg = tools.mock(action="wrap", report=report, score=70)
        self.assertIn("第 1 场", msg)

        files = list((self.root / "out").glob("interview-*.md"))
        self.assertEqual(len(files), 1)
        text = files[0].read_text(encoding="utf-8")
        self.assertIn("自评 70/100", text)
        self.assertIn("## 逐题", text)

        ledger = json.loads((self.root / "interviews.json").read_text(encoding="utf-8"))
        self.assertEqual(len(ledger["interviews"]), 1)
        self.assertEqual(ledger["interviews"][0]["score"], 70)

    def test_start_blocked_while_open(self):
        tools.mock(action="start", topic="Agent", count=1)
        again = tools.mock(action="start", topic="Python", count=1)
        self.assertIn("上一场还没收", again)


if __name__ == "__main__":
    unittest.main()
