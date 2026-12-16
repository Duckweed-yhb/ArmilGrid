"""四个工具各自的行为，以及串起来能不能出一个完整的差距表。"""

import json
import tempfile
import unittest
from pathlib import Path

from armilgrid import tools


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
                skills = [{"id": f"R{i}", "level": 4, "evidence": "x"} for i in range(1, 7)]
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


if __name__ == "__main__":
    unittest.main()
