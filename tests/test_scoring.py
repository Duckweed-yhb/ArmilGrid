"""打分要能复现：同一份材料连跑两次，档位和雷达都得落在同一处。

这组用例守的是 0.32 定的三条规矩：

1. 1 档以上必须引一句原话（挡「熟悉 Python」这类自评，也挡"依据写着没证据、
   却给了 1 档"）
2. 雷达由档位聚合，模型自己填的 radar 一律不认
3. 「两次一致」用容差 1 档真比，而不是永远挂着待验

真模型的稳定性得真跑才算，这里验的是规则本身写得对不对。
"""

import json
import tempfile
import unittest
from pathlib import Path

from armilgrid import check, tools
from armilgrid.workspace import Workspace

# 六项覆盖六个维度，用来验雷达怎么聚合
RULER = [
    {"id": "R1", "name": "Python 工程能力", "need": 4},
    {"id": "R2", "name": "SQL 与索引", "need": 4},
    {"id": "R3", "name": "测试与 CI", "need": 3},
    {"id": "R4", "name": "微服务架构", "need": 4},
    {"id": "R5", "name": "大模型应用", "need": 3},
    {"id": "R6", "name": "团队协作", "need": 3},
]


def _ruler(ws, rows=None) -> None:
    (ws.data / "target.json").write_text(
        json.dumps({"role": "Agent 应用开发实习生", "requirements": rows or RULER},
                   ensure_ascii=False),
        encoding="utf-8",
    )


def _skills(level: int, quote: bool = True) -> str:
    """六项同档的依据。quote=False 用来演示"没引原句"。"""
    ev = "材料写「独立做完课设的查询模块」" if quote else "课设里独立做完了这个模块"
    return json.dumps(
        {"skills": [{"id": f"R{i}", "level": level, "evidence": ev} for i in range(1, 7)]},
        ensure_ascii=False,
    )


class QuoteTest(unittest.TestCase):
    def test_quote_counts_only_four_chars_or_more(self):
        self.assertFalse(tools.has_quote("熟悉"))
        self.assertFalse(tools.has_quote("写了「熟悉」"), "两个字不算引了原句")
        self.assertTrue(tools.has_quote("材料写「独立写完课程设计」"))
        self.assertTrue(tools.has_quote("「熟悉 Python，写过三个脚本」"))

    def test_level_one_up_without_quote_is_refused(self):
        """依据说没有证据却给 1 档，就是两轮跑不一致的源头。"""
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace.create(Path(td) / "runs", kind="task")
            token = tools.use(ws)
            try:
                _ruler(ws)
                msg = tools.save("profile", _skills(1, quote=False))
                self.assertIn("没有一句材料原话", msg)
                self.assertIn("「」", msg)
                self.assertIn("0 档", msg, "拒收时要说清退路是降到 0 档")
                self.assertFalse((ws.out / "profile.json").exists())

                self.assertIn("已写入", tools.save("profile", _skills(1)))
            finally:
                tools.reset(token)

    def test_level_zero_needs_no_quote(self):
        """0 档本来就说"材料里没有"，没有原句可引，不能拦。"""
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace.create(Path(td) / "runs", kind="task")
            token = tools.use(ws)
            try:
                _ruler(ws)
                self.assertIn("已写入", tools.save("profile", _skills(0, quote=False)))
            finally:
                tools.reset(token)


class AxisTest(unittest.TestCase):
    def test_table_matches_the_six_axes(self):
        """levels.json 的归维表和代码里的六维不能各说各话。"""
        names = [a.get("name") for a in tools._axis_rules()]
        self.assertEqual(names, tools.RADAR_AXES)
        for axis in tools._axis_rules():
            self.assertTrue(axis.get("match"), f"{axis.get('name')} 没有匹配词，等于永远落不进去")

    def test_first_hit_in_table_order_wins(self):
        self.assertEqual(tools.axis_of("Python 工程能力"), "语言与框架")
        self.assertEqual(tools.axis_of("SQL 与索引"), "数据与存储")
        self.assertEqual(tools.axis_of("测试与 CI"), "工程实践")
        self.assertEqual(tools.axis_of("微服务架构"), "架构与设计")
        self.assertEqual(tools.axis_of("大模型 / LLM"), "领域知识", "空格不影响归维")
        self.assertEqual(tools.axis_of("团队协作"), "软技能")

    def test_unmatched_requirement_is_reported_not_spread(self):
        """归不了维的要单独报出来，不能摊到某一维上凑数。"""
        rows = [{"id": "R1", "name": "项目管理", "need": 3}]
        skills = [{"id": "R1", "level": 4}]
        out = tools.radar_from(skills, rows)
        self.assertEqual(out["_没归维的"], ["R1"])
        self.assertTrue(all(out[a] is None for a in tools.RADAR_AXES))


class RadarFromTest(unittest.TestCase):
    def test_same_axis_averages_then_doubles(self):
        rows = [
            {"id": "R1", "name": "Python", "need": 4},
            {"id": "R2", "name": "Go", "need": 2},
        ]
        skills = [{"id": "R1", "level": 4}, {"id": "R2", "level": 2}]
        out = tools.radar_from(skills, rows)
        self.assertEqual(out["语言与框架"], 6, "4 与 2 平均 3，×2 得 6")
        self.assertIsNone(out["数据与存储"])

    def test_rounding_is_nearest_and_capped_at_ten(self):
        rows = [
            {"id": "R1", "name": "Python", "need": 4},
            {"id": "R2", "name": "Go", "need": 4},
            {"id": "R3", "name": "Java", "need": 3},
        ]
        skills = [{"id": "R1", "level": 5}, {"id": "R2", "level": 5}, {"id": "R3", "level": 4}]
        out = tools.radar_from(skills, rows)
        self.assertEqual(out["语言与框架"], 9, "平均 4.67，×2 得 9.33，四舍五入到 9")
        top = tools.radar_from([{"id": "R1", "level": 5}, {"id": "R2", "level": 5}], rows[:2])
        self.assertEqual(top["语言与框架"], 10, "满档封顶 10，不出现 11")
        least = tools.radar_from([{"id": "R1", "level": 0}, {"id": "R2", "level": 1}], rows[:2])
        self.assertEqual(least["语言与框架"], 1, "0 与 1 平均 0.5，×2 得 1")

    def test_unrated_requirement_does_not_drag_the_axis_down(self):
        rows = [
            {"id": "R1", "name": "Python", "need": 4},
            {"id": "R2", "name": "Go", "need": 4},
        ]
        out = tools.radar_from([{"id": "R1", "level": 4}], rows)
        self.assertEqual(out["语言与框架"], 8, "没给档位的那项不参与平均")


class SaveRadarTest(unittest.TestCase):
    def test_model_filled_radar_is_ignored(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace.create(Path(td) / "runs", kind="task")
            token = tools.use(ws)
            try:
                _ruler(ws)
                payload = json.loads(_skills(4))
                payload["radar"] = {a: 1 for a in tools.RADAR_AXES}
                msg = tools.save("profile", json.dumps(payload, ensure_ascii=False))
                self.assertIn("已写入", msg, "顺手带的 radar 不该让整次存盘失败")

                data = json.loads((ws.out / "profile.json").read_text(encoding="utf-8"))
                self.assertEqual(data["radar"]["语言与框架"], 8, "六项都是 4 档，四八三十二")
                self.assertIn("radar_note", data)
            finally:
                tools.reset(token)

    def test_radar_md_marks_uncovered_instead_of_zero(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace.create(Path(td) / "runs", kind="task")
            token = tools.use(ws)
            try:
                _ruler(ws, rows=[{"id": "R1", "name": "Python", "need": 4}])
                tools.save("profile", json.dumps(
                    {"skills": [{"id": "R1", "level": 3,
                                 "evidence": "材料写「独立写完查询模块」"}]},
                    ensure_ascii=False))
                text = tools.radar()
                self.assertIn("未覆盖", text)
                self.assertIn("数据与存储", text)
                self.assertNotIn("0/10", text, "没评过的维度不能画成 0 分")
                self.assertIn("6/10", text, "3 档 ×2")
            finally:
                tools.reset(token)

    def test_old_profile_without_radar_says_how_to_fix(self):
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "profile.json").write_text(
                json.dumps({"skills": [{"id": "R1", "level": 2, "evidence": "旧档案"}]},
                           ensure_ascii=False),
                encoding="utf-8",
            )
            msg = tools.radar(out_dir=td)
            self.assertIn("0.32", msg)
            self.assertIn('save(target="profile")', msg)


class PresetStrictTest(unittest.TestCase):
    def test_preset_with_hand_copied_requirements_is_refused(self):
        """手抄一遍预设必然走样：「大模型/LLM」会变成「大模型 / LLM」。"""
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace.create(Path(td) / "runs", kind="task")
            token = tools.use(ws)
            try:
                before = (ws.data / "target.json").read_text(encoding="utf-8")
                msg = tools.set_target(
                    role="", preset="backend",
                    requirements='[{"id":"R1","name":"Go","need":4}]',
                )
                self.assertIn("不要再传 requirements", msg)
                self.assertEqual((ws.data / "target.json").read_text(encoding="utf-8"), before)
            finally:
                tools.reset(token)


class TwiceTest(unittest.TestCase):
    """两次一致：比每项档位，容差 1 档。"""

    def _runs(self, root: Path, sessions: list[tuple[str, dict]]) -> None:
        for name, levels in sessions:
            d = root / name / "out"
            d.mkdir(parents=True)
            (d / "profile.json").write_text(
                json.dumps(
                    {"skills": [{"id": k, "level": v} for k, v in levels.items()]},
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

    def _check(self, sessions) -> tuple[bool | None, str]:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._runs(root, sessions)
            old = check.RUNS_DIR
            check.RUNS_DIR = root
            try:
                return check.twice_check()
            finally:
                check.RUNS_DIR = old

    def test_identical_runs_pass(self):
        base = {f"R{i}": 2 for i in range(1, 7)}
        ok, detail = self._check([("20261217-210000", base), ("20261217-220000", base)])
        self.assertTrue(ok)
        self.assertIn("每项档位全同", detail)
        self.assertIn("容差 1 档", detail)

    def test_one_band_apart_is_within_tolerance(self):
        """12-17 那两跑的现场：只有 R6 在 0 与 1 之间摆。"""
        old = {f"R{i}": 2 for i in range(1, 6)} | {"R6": 0}
        new = {f"R{i}": 2 for i in range(1, 6)} | {"R6": 1}
        ok, detail = self._check([("20261217-211331", old), ("20261217-211448", new)])
        self.assertTrue(ok)
        self.assertIn("R6 0→1", detail)
        self.assertIn("最大差 1 档", detail)

    def test_two_bands_apart_fails(self):
        old = {f"R{i}": 2 for i in range(1, 7)} | {"R1": 0}
        new = {f"R{i}": 2 for i in range(1, 7)} | {"R1": 2}
        ok, detail = self._check([("20261217-210000", old), ("20261217-220000", new)])
        self.assertFalse(ok)
        self.assertIn("超出容差", detail)

    def test_a_single_run_stays_pending(self):
        ok, detail = self._check([("20261217-210000", {"R1": 2})])
        self.assertIsNone(ok)
        self.assertIn("待验", detail)

    def test_different_rulers_are_not_compared(self):
        ok, detail = self._check([
            ("20261217-210000", {"R1": 2, "R2": 2}),
            ("20261217-220000", {"R1": 2, "R3": 2}),
        ])
        self.assertIsNone(ok)
        self.assertIn("没法比", detail)
        self.assertIn("同一套标尺", detail)


if __name__ == "__main__":
    unittest.main()
