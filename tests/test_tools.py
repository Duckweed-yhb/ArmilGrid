"""四个工具各自的行为，以及串起来能不能出一个完整的差距表。"""

import json
import tempfile
import unittest
from pathlib import Path

from armilgrid import tools
from armilgrid.workspace import Workspace


class ReadTest(unittest.TestCase):
    def test_read_file_pages(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "a.md"
            f.write_text("\n".join(f"第{i}行" for i in range(1, 11)), encoding="utf-8")

            full = tools.read_file(str(f))
            self.assertIn("第 1-10 行 / 共 10 行", full)
            self.assertIn("第10行", full)

            part = tools.read_file(str(f), offset=5, limit=3)
            self.assertIn("第 6-8 行 / 共 10 行", part)
            self.assertIn("第6行", part)
            self.assertNotIn("第1行", part)

    def test_read_file_on_directory_hints(self):
        with tempfile.TemporaryDirectory() as td:
            msg = tools.read_file(td)
            self.assertIn("目录", msg)
            self.assertIn("read_docs", msg)

    def test_read_docs_counts(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "x.md").write_text("a\nb\n", encoding="utf-8")
            (root / "sub").mkdir()
            (root / "sub" / "y.md").write_text("c\n", encoding="utf-8")

            out = tools.read_docs(td)
            self.assertIn("共 2 个文件", out)


class GapTest(unittest.TestCase):
    def _write(self, root: Path) -> tuple[str, str]:
        target = root / "target.json"
        target.write_text(
            json.dumps(
                {
                    "role": "测试岗",
                    "requirements": [
                        {"id": "R1", "name": "Python", "need": 4},
                        {"id": "R2", "name": "Agent", "need": 3},
                    ],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        profile = root / "profile.json"
        profile.write_text(
            json.dumps(
                {"skills": [{"id": "R1", "level": 2, "evidence": "写过脚本"}]},
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        return str(profile), str(target)

    def test_gap_ranks_and_handles_missing(self):
        with tempfile.TemporaryDirectory() as td:
            pp, tp = self._write(Path(td))
            out = tools.gap(profile_path=pp, target_path=tp)

            self.assertIn("缺口合计 5", out)
            self.assertIn("R1", out)
            self.assertIn("差2", out)
            self.assertIn("未评", out)

    def test_gap_without_profile_tells_what_to_do(self):
        with tempfile.TemporaryDirectory() as td:
            msg = tools.gap(profile_path=str(Path(td) / "nope.json"))
            self.assertIn("profile", msg)


class SaveTest(unittest.TestCase):
    def test_save_profile_rejects_bad_json(self):
        with tempfile.TemporaryDirectory() as td:
            msg = tools.save("profile", "{不是json", out_dir=td)
            self.assertIn("合法 JSON", msg)
            self.assertFalse((Path(td) / "profile.json").exists())

    def test_save_profile_then_gap_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            # 仓库里的标尺是空白骨架，这里自己放一份六项的（新装的软件没有预设岗位）
            old = (tools.BASE, tools.DATA, tools.OUT)
            (Path(td) / "data").mkdir(parents=True, exist_ok=True)
            (Path(td) / "data" / "target.json").write_text(
                json.dumps(
                    {
                        "role": "测试岗",
                        "requirements": [
                            {"id": f"R{i}", "name": f"能力{i}", "need": 4}
                            for i in range(1, 7)
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            tools.set_root(td)
            try:
                skills = [
                    {"id": f"R{i}", "level": 4, "evidence": "实习里带过「这个模块，有线上数据」"}
                    for i in range(1, 7)
                ]
                content = json.dumps({"skills": skills}, ensure_ascii=False)

                msg = tools.save("profile", content, out_dir=td)
                self.assertIn("已写入", msg)

                out = tools.gap(profile_path=str(Path(td) / "profile.json"))
                self.assertIn("缺口合计 0", out)
                self.assertIn("OK", out)
            finally:
                tools.BASE, tools.DATA, tools.OUT = old

    def test_save_profile_refuses_when_scale_is_blank(self):
        """没定岗位就打分，162 分全是无根的。宁可拒收，让它先去问。"""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "data").mkdir()
            (root / "data" / "target.json").write_text('{"role": "", "requirements": []}', encoding="utf-8")
            old = (tools.BASE, tools.DATA, tools.OUT)
            tools.set_root(td)
            try:
                msg = tools.save(
                    "profile", '{"skills":[{"id":"R1","level":2,"evidence":"x"}]}', out_dir=td
                )
                self.assertIn("还没有岗位标尺", msg)
                self.assertIn("set_target", msg)
                self.assertFalse((root / "profile.json").exists())
            finally:
                tools.BASE, tools.DATA, tools.OUT = old

    def test_save_report_requires_substance(self):
        with tempfile.TemporaryDirectory() as td:
            msg = tools.save("report", "太短", out_dir=td)
            self.assertIn("太短", msg)

    def test_save_unknown_target(self):
        with tempfile.TemporaryDirectory() as td:
            msg = tools.save("whatever", "x" * 50, out_dir=td)
            self.assertIn("只能是", msg)


class JobsTest(unittest.TestCase):
    """方向行情来自离线 JD 统计：口径要跟着数字一起给，查不到就不许编。"""

    def test_overview_lists_directions_and_limits(self):
        out = tools.jobs()
        self.assertIn("校招", out)
        self.assertIn("ai-application", out)
        self.assertIn("提及率", out)
        self.assertIn("不是招聘人数", out)

    def test_detail_gives_counts_preset_and_links(self):
        out = tools.jobs("ai-application")
        self.assertIn("Agent", out)
        self.assertIn("/109", out)
        self.assertIn("set_target(preset=", out)
        self.assertIn("https://jobs.bytedance.com/", out)
        # 中文名也要能查
        self.assertEqual(tools.jobs("后端"), tools.jobs("backend"))

    def test_unknown_direction_refuses_instead_of_making_one_up(self):
        out = tools.jobs("量子算命")
        self.assertIn("没有匹配", out)
        self.assertIn("不要自己编", out)

    def test_preset_drafts_target_and_marks_it_as_reference(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace.create(Path(td) / "runs", kind="task")
            token = tools.use(ws)
            try:
                msg = tools.set_target(role="", preset="backend")
                self.assertIn("已定岗位", msg)
                data = json.loads((ws.data / "target.json").read_text(encoding="utf-8"))
                self.assertEqual(data["preset"], "backend")
                self.assertIn("非 JD 原文", data["source"])
                self.assertTrue(2 <= len(data["requirements"]) <= 6)
                self.assertTrue(all(1 <= r["need"] <= 5 for r in data["requirements"]))
                self.assertTrue(all(r["stage"] in ("项目", "笔试", "面试") for r in data["requirements"]))
            finally:
                tools.reset(token)

    def test_preset_is_refused_when_jd_is_given(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace.create(Path(td) / "runs", kind="task")
            token = tools.use(ws)
            try:
                before = (ws.data / "target.json").read_text(encoding="utf-8")
                msg = tools.set_target(role="后端实习", preset="backend", posting='{"title":"x"}')
                self.assertIn("给了 JD 原文就不要用预设", msg)
                self.assertEqual((ws.data / "target.json").read_text(encoding="utf-8"), before)
            finally:
                tools.reset(token)

    def test_empty_ruler_tells_both_ways_out(self):
        msg = tools.set_target(role="后端实习")
        self.assertIn("requirements", msg)
        self.assertIn("preset", msg)


class LevelsTest(unittest.TestCase):
    """0-5 得有锚点。没有锚点，同一份材料换一轮就能差一分，报告里的数字没有意义。"""

    def test_prompt_block_carries_every_band(self):
        block = tools.levels_block()
        for lv in range(6):
            self.assertIn(f"- {lv} ", block)
        self.assertIn("拿不准取低", block)
        self.assertIn("0 是材料里没证据", block)

    def test_names_are_looked_up_not_hardcoded(self):
        self.assertEqual(tools.level_name(0), "无证据")
        self.assertEqual(tools.level_name(5), "定过标准")
        self.assertEqual(tools.level_name(9), "")

    def test_short_evidence_is_refused_with_the_band_named(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace.create(Path(td) / "runs", kind="task")
            token = tools.use(ws)
            try:
                tools.set_target(role="", preset="backend")
                ids = [r["id"] for r in json.loads(
                    (ws.data / "target.json").read_text(encoding="utf-8"))["requirements"]]
                thin = json.dumps(
                    {"skills": [{"id": i, "level": 3, "evidence": "熟悉"} for i in ids]},
                    ensure_ascii=False,
                )
                msg = tools.save("profile", thin)
                self.assertIn("evidence 太短", msg)
                self.assertIn("讲清取舍", msg, "拒收时要说清这一档是什么，让它知道该降到哪")
                self.assertFalse((ws.out / "profile.json").exists())

                full = json.dumps(
                    {
                        "skills": [
                            {"id": i, "level": 3, "evidence": "简历里写「方案对比与压测数字」"}
                            for i in ids
                        ]
                    },
                    ensure_ascii=False,
                )
                self.assertIn("已写入", tools.save("profile", full))
            finally:
                tools.reset(token)

    def test_gap_prints_the_band_next_to_the_number(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "target.json").write_text(
                json.dumps({"role": "岗", "requirements": [{"id": "R1", "name": "Go", "need": 4}]},
                           ensure_ascii=False),
                encoding="utf-8",
            )
            (root / "profile.json").write_text(
                json.dumps({"skills": [{"id": "R1", "level": 2, "evidence": "课设里独立写完"}]},
                           ensure_ascii=False),
                encoding="utf-8",
            )
            out = tools.gap(
                profile_path=str(root / "profile.json"), target_path=str(root / "target.json")
            )
            self.assertIn("我 2 独立做完 / 要 4", out)


if __name__ == "__main__":
    unittest.main()
