"""新增的五把工具：雷达、投递漏斗、公司库、题库、六种落盘目标。"""

import json
import tempfile
import unittest
from pathlib import Path

from armilgrid import tools

# 仓库里的 data/target.json 是空白骨架——新装的软件不预设岗位。
# 要测"对齐标尺"的用例，自己带一份固定的六项进来。
SIX = {
    "role": "测试岗",
    "requirements": [
        {"id": f"R{i}", "name": f"能力{i}", "need": 4} for i in range(1, 7)
    ],
}


def _with_scale(td: str):
    """把 data/out 换到 td，并放一份六项标尺。返回原来的根，用完要还。"""
    old = (tools.BASE, tools.DATA, tools.OUT)
    (Path(td) / "data").mkdir(parents=True, exist_ok=True)
    (Path(td) / "data" / "target.json").write_text(
        json.dumps(SIX, ensure_ascii=False), encoding="utf-8"
    )
    tools.set_root(td)
    return old


class RadarTest(unittest.TestCase):
    def test_missing_profile(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertIn("profile.json", tools.radar(out_dir=td))

    def test_missing_axes_tells_which(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "profile.json"
            p.write_text(json.dumps({"skills": [], "radar": {"语言与框架": 3}}), encoding="utf-8")
            msg = tools.radar(out_dir=td)
            self.assertIn("数据与存储", msg)

    def test_full_axes_writes_file(self):
        with tempfile.TemporaryDirectory() as td:
            radar_data = {axis: i for i, axis in enumerate(tools.RADAR_AXES)}
            p = Path(td) / "profile.json"
            p.write_text(
                json.dumps({"skills": [], "radar": radar_data}, ensure_ascii=False),
                encoding="utf-8",
            )
            out = tools.radar(out_dir=td)
            self.assertIn("能力雷达", out)
            self.assertTrue((Path(td) / "radar.md").exists())


class FunnelTest(unittest.TestCase):
    def test_empty(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "applications.json"
            p.write_text(json.dumps({"items": []}), encoding="utf-8")
            self.assertIn("还没有投递记录", tools.funnel(path=str(p)))

    def test_counts_and_rates(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "applications.json"
            items = [
                {"company": "A", "status": "applied"},
                {"company": "B", "status": "written"},
                {"company": "C", "status": "interview"},
                {"company": "D", "status": "rejected"},
            ]
            p.write_text(json.dumps({"items": items}), encoding="utf-8")
            out = tools.funnel(path=str(p))
            self.assertIn("投递 4 条", out)
            self.assertIn("interview", out)
            self.assertIn("25%", out)


class CompanyTest(unittest.TestCase):
    def test_empty_library_refuses_to_invent(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "companies.json"
            p.write_text(json.dumps({"companies": []}), encoding="utf-8")
            msg = tools.company("腾讯", path=str(p))
            self.assertIn("空的", msg)
            self.assertIn("不要编", msg)

    def test_lookup_hit_and_miss(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "companies.json"
            data = {"companies": [{"name": "腾讯", "city": "深圳", "process": "笔试+3面"}]}
            p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

            self.assertIn("笔试+3面", tools.company("腾讯", path=str(p)))
            miss = tools.company("阿里", path=str(p))
            self.assertIn("没有", miss)
            self.assertIn("腾讯", miss)


class QuizTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.path = Path(self.td.name) / "questions.json"
        data = {
            "questions": [
                {"id": "Q001", "topic": "算法", "level": 2, "question": "两数之和", "answer": "哈希表"},
                {"id": "Q002", "topic": "算法", "level": 3, "question": "反转链表", "answer": ""},
                {"id": "Q003", "topic": "Python", "level": 1, "question": "可变与不可变", "answer": "list 可变"},
            ]
        }
        self.path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def tearDown(self):
        self.td.cleanup()

    def test_empty_library(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "questions.json"
            p.write_text(json.dumps({"questions": []}), encoding="utf-8")
            msg = tools.quiz(path=str(p))
            self.assertIn("还没有题", msg)

    def test_draw_filters_by_topic_and_hides_answer(self):
        out = tools.quiz(topic="算法", count=2, path=str(self.path))
        self.assertIn("Q001", out)
        self.assertIn("Q002", out)
        self.assertNotIn("Q003", out)
        self.assertNotIn("哈希表", out, "抽题不能带答案")

    def test_reveal(self):
        self.assertIn("哈希表", tools.quiz("reveal", qid="Q001", path=str(self.path)))
        self.assertIn("没有标准答案", tools.quiz("reveal", qid="Q002", path=str(self.path)))

    def test_unknown_topic(self):
        self.assertIn("没有 topic", tools.quiz(topic="量子", path=str(self.path)))


class SaveTargetsTest(unittest.TestCase):
    def test_all_md_targets_need_structure(self):
        with tempfile.TemporaryDirectory() as td:
            for target in ("report", "projects", "course", "resume", "portfolio"):
                msg = tools.save(target, "太短", out_dir=td)
                self.assertIn("太短", msg, target)

    def test_each_target_writes_own_file(self):
        with tempfile.TemporaryDirectory() as td:
            body = "# 标题\n\n## 一节\n" + "内容" * 80
            for target, filename in [
                ("report", "career-profile.md"),
                ("projects", "projects.md"),
                ("course", "course.md"),
                ("resume", "resume.md"),
                ("portfolio", "portfolio.md"),
            ]:
                msg = tools.save(target, body, out_dir=td)
                self.assertIn("已写入", msg)
                self.assertTrue((Path(td) / filename).exists())

    def test_profile_requires_skills_array(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertIn("skills", tools.save("profile", '{"radar": {}}', out_dir=td))
            empty = tools.save("profile", '{"skills": []}', out_dir=td)
            self.assertIn("非空", empty, "空的 skills 也算不合格")

    def test_profile_ids_must_match_target(self):
        with tempfile.TemporaryDirectory() as td:
            old = _with_scale(td)
            try:
                bad = tools.save(
                    "profile",
                    '{"skills":[{"id":"S1","level":2,"evidence":"x"}]}',
                    out_dir=td,
                )
                self.assertIn("对不上", bad)
                self.assertIn("R1", bad, "拒收时要把该用的 id 列全")
            finally:
                tools.BASE, tools.DATA, tools.OUT = old

    def test_profile_level_must_be_int(self):
        with tempfile.TemporaryDirectory() as td:
            old = _with_scale(td)
            try:
                six = "、".join(f"R{i}" for i in range(1, 7))
                skills = ",".join(
                    f'{{"id":"R{i}","level":2,"evidence":"x"}}' for i in range(1, 7)
                )
                ok = tools.save("profile", f'{{"skills":[{skills}]}}', out_dir=td)
                self.assertIn("已写入", ok, f"六个 id 齐了就该过（{six}）")

                alias = skills.replace('"level"', '"current"')
                bad = tools.save("profile", f'{{"skills":[{alias}]}}', out_dir=td)
                self.assertIn("level", bad)
                self.assertIn("别名", bad)
            finally:
                tools.BASE, tools.DATA, tools.OUT = old


if __name__ == "__main__":
    unittest.main()
