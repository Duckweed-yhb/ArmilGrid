"""工作区的边界。这是「面向别人」和「面向我自己」的分界线，测死它。

模型能读到的只有 inbox 里的东西。它不是靠自觉，是靠 safe() 返回 None。
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from armilgrid import tools, workspace
from armilgrid.loop import new_messages
from armilgrid.workspace import Workspace, has_docx, has_pdf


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
                self.assertIn("不在这个工作区里", tools.read_file("../x.md"))
                self.assertIn("不在用户上传的目录里", tools.read_docs("../.."))
            finally:
                tools.reset(token)

    def test_write_file_can_make_subdirs_and_overwrite(self):
        """草稿区要能建子目录、能改上一版——这两件事缺一个，多文件任务就做不下去。"""
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace(td)
            ws.ensure()
            token = tools.use(ws)
            try:
                out = tools.write_file("samples/a.html", "<h1>v1</h1>")
                self.assertIn("work/samples/a.html", out)
                self.assertTrue((ws.work / "samples" / "a.html").is_file())

                tools.write_file("samples/a.html", "<h1>v2</h1>")
                self.assertEqual(
                    (ws.work / "samples" / "a.html").read_text(encoding="utf-8"), "<h1>v2</h1>"
                )

                # 写进去的要能读回来，否则"改上一版"是空的
                self.assertIn("v2", tools.read_file("samples/a.html"))
                # 交付物不走这里，所以 out 里应该什么都没有
                self.assertEqual(list(ws.out.glob("*")), [])
            finally:
                tools.reset(token)

    def test_write_file_refuses_to_escape_or_write_into_out(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace(td)
            ws.ensure()
            token = tools.use(ws)
            try:
                for bad in ("../evil.md", "C:/Windows/evil.md", "/etc/evil.md", "notes"):
                    self.assertIn("写不了", tools.write_file(bad, "x"), bad)
                self.assertFalse((ws.root / "evil.md").exists())
            finally:
                tools.reset(token)

    def test_ls_shows_all_three_areas(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace(td)
            ws.ensure()
            (ws.inbox / "简历.md").write_text("# 简历", encoding="utf-8")
            (ws.work / "notes").mkdir(parents=True, exist_ok=True)
            (ws.work / "notes" / "plan.md").write_text("x", encoding="utf-8")
            (ws.out / "profile.json").write_text("{}", encoding="utf-8")
            token = tools.use(ws)
            try:
                text = tools.ls()
                self.assertIn("上传", text)
                self.assertIn("简历.md", text)
                self.assertIn("草稿", text)
                self.assertIn("notes/plan.md", text)
                self.assertIn("产物", text)
                self.assertIn("profile.json", text)
            finally:
                tools.reset(token)

    def test_set_target_writes_scale_and_guards_shape(self):
        """标尺是打分的前提。形状不对就别写盘，否则后面每一分都挂在错的 id 上。"""
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace(td)
            ws.ensure()
            token = tools.use(ws)
            try:
                # 空标尺：先别打分，先把岗位问出来
                self.assertIn("还没有岗位标尺", tools.save(
                    "profile", '{"skills":[{"id":"R1","level":2,"evidence":"x"}]}'))

                bad = [
                    ("", '[{"id":"R1","name":"a","need":3}]'),
                    ("岗", "[]"),
                    ("岗", '[{"id":"A1","name":"a","need":3},{"id":"R2","name":"b","need":3}]'),
                    ("岗", '[{"id":"R1","name":"a","need":9},{"id":"R2","name":"b","need":3}]'),
                    ("岗", '[{"id":"R1","name":"a","need":3},{"id":"R1","name":"b","need":3}]'),
                    ("岗", '[{"id":"R1","need":3},{"id":"R2","name":"b","need":3}]'),
                    ("岗", '[{"id":"R1","name":"a","need":3,"stage":"应用层底座"},'
                           '{"id":"R2","name":"b","need":3}]'),
                ]
                for role, req in bad:
                    self.assertIn("没通过", tools.set_target(role, req), f"{role} {req}")
                self.assertIn("合法 JSON", tools.set_target("岗", "不是 json"))

                out = tools.set_target(
                    "数据分析实习生",
                    '[{"id":"R1","name":"SQL","need":4,"stage":"项目","why":"JD"},'
                    '{"id":"R2","name":"统计","need":3}]',
                    source="一份 JD",
                )
                self.assertIn("数据分析实习生", out)
                data = json.loads((ws.data / "target.json").read_text(encoding="utf-8"))
                self.assertEqual([r["id"] for r in data["requirements"]], ["R1", "R2"])
                self.assertEqual(data["requirements"][0]["need"], 4)
                self.assertEqual(data["requirements"][1]["stage"], "")

                # 标尺定下来，profile 就能按它落盘
                self.assertIn("已写入", tools.save(
                    "profile", '{"skills":[{"id":"R1","level":2,"evidence":"「课设里独立写完了查询模块」"},'
                    '{"id":"R2","level":1,"evidence":"「跟着实验课做过一次假设检验」"}]}'))
                # 换成不含 R2 的标尺，要提醒旧分数对不上
                self.assertIn("不在新标尺里", tools.set_target(
                    "后端实习生", '[{"id":"R1","name":"SQL","need":4},{"id":"R3","name":"Go","need":5}]'))
            finally:
                tools.reset(token)

    def test_set_target_takes_jd(self):
        """给了 JD 就落结构化摘要。缺职责或要求的不收：
        只剩一个岗位名的 JD，等于让模型照行业共识编标尺。"""
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace(td)
            ws.ensure()
            token = tools.use(ws)
            try:
                req = ('[{"id":"R1","name":"Python","need":4,"stage":"项目","why":"JD 第 4 条"},'
                       '{"id":"R2","name":"Agent 框架","need":4,"stage":"项目"}]')
                self.assertIn("合法 JSON", tools.set_target("岗", req, posting="不是 json"))
                self.assertIn("duties", tools.set_target(
                    "岗", req, posting='{"title":"Agent 开发实习生"}'))
                self.assertIn("title", tools.set_target(
                    "岗", req, posting='{"duties":["参与建模"],"requirements":["本科在读"]}'))
                data = json.loads((ws.data / "target.json").read_text(encoding="utf-8"))
                self.assertFalse(data.get("posting"), "没通过校验就不能写盘")

                jd = {
                    "title": "Agent开发实习生",
                    "company": "抖音研发中台",
                    "city": "深圳",
                    "kind": "日常实习",
                    "job_id": "A63006",
                    "duties": ["1、深度参与大模型在质量保障方向的落地"],
                    "requirements": ["1、本科及以上学历在读"],
                }
                out = tools.set_target(
                    "Agent 应用开发实习生", req, posting=json.dumps(jd, ensure_ascii=False))
                self.assertIn("JD 已存", out)
                data = json.loads((ws.data / "target.json").read_text(encoding="utf-8"))
                self.assertEqual(data["posting"]["company"], "抖音研发中台")
                self.assertEqual(data["posting"]["requirements"], ["1、本科及以上学历在读"])
                self.assertEqual(data["source"], "JD：Agent开发实习生 @ 抖音研发中台")

                # 换岗位时旧 JD 跟着走：不写 posting 就不该留着上一个岗的原文
                tools.set_target(
                    "后端实习生", '[{"id":"R1","name":"SQL","need":4},{"id":"R3","name":"Go","need":5}]')
                data = json.loads((ws.data / "target.json").read_text(encoding="utf-8"))
                self.assertNotIn("posting", data)
            finally:
                tools.reset(token)

    def test_rm_only_touches_work(self):
        """能删自己的草稿，不能删用户的原件和交付物。"""
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace(td)
            ws.ensure()
            (ws.inbox / "简历.md").write_text("# 简历", encoding="utf-8")
            (ws.out / "report.md").write_text("# 报告", encoding="utf-8")
            token = tools.use(ws)
            try:
                tools.write_file("a.md", "x")
                tools.write_file("dir/b.md", "y")

                self.assertIn("已删除", tools.rm("a.md"))
                self.assertFalse((ws.work / "a.md").exists())

                self.assertIn("还有 1 个文件", tools.rm("dir"))
                self.assertTrue((ws.work / "dir" / "b.md").exists())

                for bad in ("../inbox/简历.md", "C:/Windows/win.ini", "/etc/passwd"):
                    self.assertIn("删不了", tools.rm(bad))
                self.assertTrue((ws.inbox / "简历.md").exists())
                self.assertTrue((ws.out / "report.md").exists())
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
                msg = tools.save("report", body)
                # 回给模型的是相对路径，绝对路径会把用户名带进对话里
                self.assertEqual(msg.split("（")[0], "已写入 out/career-profile.md")
            finally:
                tools.reset(token)
            self.assertTrue((ws.out / "career-profile.md").exists())


class ShortNameTest(unittest.TestCase):
    """会话名只露一行，长名字等于没名字。"""

    def test_short_text_is_kept_as_is(self):
        self.assertEqual(workspace.short_name("  春招  "), "春招")
        self.assertEqual(workspace.short_name(""), "")

    def test_first_clause_wins_over_hard_cut(self):
        self.assertEqual(
            workspace.short_name("这是我简历，看看我离 Agent 应用开发实习还差什么"),
            "这是我简历",
        )
        self.assertEqual(workspace.short_name("我想投 Agent 实习，看看差什么"), "我想投 Agent 实习")

    def test_no_clause_falls_back_to_cut_with_ellipsis(self):
        name = workspace.short_name("一份没有标点的很长的问题描述看看会被截成什么样")
        self.assertEqual(len(name), workspace.NAME_MAX + 1)
        self.assertTrue(name.endswith("…"))

    def test_leading_punctuation_does_not_yield_an_empty_name(self):
        name = workspace.short_name("，，，后面才是正经问题的一段长描述文字")
        self.assertTrue(name)
        self.assertTrue(name.endswith("…"))


class SessionKindTest(unittest.TestCase):
    """对话和任务是两种东西。差别不在数据，在开场白和该不该催产物。"""

    def test_create_records_kind_and_goal(self):
        with tempfile.TemporaryDirectory() as td:
            chat = Workspace.create(td, kind="chat")
            self.assertEqual(chat.meta()["kind"], "chat")
            self.assertEqual(chat.meta()["title"], "")
            self.assertIn('"kind": "chat"', (chat.root / "meta.json").read_text(encoding="utf-8"))

            task = Workspace.create(td, kind="task", title="2027 春 Agent 实习", goal="拿到 offer")
            m = task.meta()
            self.assertEqual(m["kind"], "task")
            self.assertEqual(m["title"], "2027 春 Agent 实习")
            self.assertEqual(m["goal"], "拿到 offer")
            self.assertEqual(task.as_dict()["title"], "2027 春 Agent 实习")

    def test_old_session_without_meta_is_a_task_named_by_first_question(self):
        """加 meta.json 之前的会话没有这个文件，不能因此变成空名字。"""
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace(td)
            ws.ensure()
            (ws.root / "trace.json").write_text(
                json.dumps(
                    {"steps": [], "messages": [
                        {"role": "system", "content": "x"},
                        {"role": "user", "content": "看看我差什么"},
                    ]},
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            m = ws.meta()
            self.assertEqual(m["kind"], "task")
            self.assertEqual(m["title"], "看看我差什么")

    def test_chat_system_does_not_push_the_job_scale(self):
        """对话里挂岗位标尺是干扰：问"Python 怎么学"，系统却在催他定岗位。"""
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            (base / "data").mkdir()
            (base / "data" / "target.json").write_text(
                '{"role": "", "requirements": []}', encoding="utf-8"
            )
            old = (tools.BASE, tools.DATA, tools.OUT)
            tools.set_root(td)
            try:
                chat = Workspace(base / "c")
                chat.ensure()
                chat.save_meta(kind="chat", title="随便问问")
                chat_sys = new_messages("Python 怎么学", chat)[0]["content"]
                self.assertIn("这一次是对话", chat_sys)
                # 标尺块的真正标志：空标尺时它会催"先问他投什么岗位"
                self.assertNotIn("先问他投什么岗位", chat_sys)

                task = Workspace(base / "t")
                task.ensure()
                task.save_meta(kind="task", title="春招", goal="拿 offer")
                task_sys = new_messages("开始吧", task)[0]["content"]
                self.assertIn("拿 offer", task_sys)
                self.assertIn("还没有岗位标尺", task_sys)
            finally:
                tools.BASE, tools.DATA, tools.OUT = old


class LibraryTest(unittest.TestCase):
    """题库和公司库是产品自带的数据，坏了整把工具就没用。这里守住形状。"""

    def setUp(self):
        self.data = Path(__file__).resolve().parent.parent / "data"

    def test_question_bank_is_usable(self):
        qs = json.loads((self.data / "questions.json").read_text(encoding="utf-8"))["questions"]
        self.assertGreaterEqual(len(qs), 30)
        ids = [q["id"] for q in qs]
        self.assertEqual(len(ids), len(set(ids)), "id 重复")
        for q in qs:
            self.assertRegex(q["id"], r"^Q\d{3}$")
            self.assertIn(q["type"], ("coding", "concept"))
            self.assertIn(q["level"], (1, 2, 3, 4, 5))
            self.assertTrue(q["topic"] and q["question"])
            # 带答案是对手的底线：题库里空着答案，模型就会现编
            self.assertTrue(q.get("answer"), f"{q['id']} 没有参考答案")

    def test_company_bank_is_usable(self):
        cs = json.loads((self.data / "companies.json").read_text(encoding="utf-8"))["companies"]
        self.assertGreaterEqual(len(cs), 10)
        for c in cs:
            self.assertTrue(c["name"])
            self.assertTrue(c["city"])
            self.assertTrue(c.get("notes"), f"{c['name']} 没有备注")
            # 流程字段刻意留空（每家的流程随年份和部门变），但类型别写错
            self.assertIsInstance(c.get("process", ""), str)

    def test_roles_library_shape(self):
        """方向预设是从离线 JD 统计派生的，出处、口径、样本量都得跟着走。"""
        d = json.loads((self.data / "roles.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(d["roles"]), 10)
        self.assertIn("bytedance.com", d["source"]["campus"]["url"])
        self.assertIn("职位要求", d["source"]["coverage_rule"])
        self.assertTrue(d["rules"]["need_bands"])
        for r in d["roles"]:
            self.assertTrue(r["id"] and r["name"])
            self.assertGreater(r["campus_n"], 0)
            self.assertEqual(r["low_sample"], r["campus_n"] < d["rules"]["low_sample_below"])
            self.assertTrue(2 <= len(r["requirements"]) <= 6, r["id"])
            for i, q in enumerate(r["requirements"], start=1):
                self.assertEqual(q["id"], f"R{i}")
                self.assertIn(q["need"], (1, 2, 3, 4, 5))
                self.assertIn(q["stage"], ("项目", "笔试", "面试"))
                self.assertTrue(q["why"], f"{r['id']} {q['id']} 没写依据")
            for s in r["samples"]:
                self.assertTrue(s["url"].startswith("https://jobs.bytedance.com/"))

    def test_levels_library_shape(self):
        """六档齐全、判据与反例都在，缺一条模型就会自己发挥。"""
        d = json.loads((self.data / "levels.json").read_text(encoding="utf-8"))
        self.assertEqual([x["level"] for x in d["levels"]], [0, 1, 2, 3, 4, 5])
        for x in d["levels"]:
            for k in ("name", "criterion", "evidence", "not_enough"):
                self.assertTrue(x.get(k), f"{x['level']} 缺 {k}")
        self.assertTrue(d["rules"])
        self.assertIn("不是官方标准", d["note"])

    def test_applications_start_empty(self):
        """预填投递记录会让转化率失真，必须空着开箱。"""
        d = json.loads((self.data / "applications.json").read_text(encoding="utf-8"))
        self.assertEqual(d["items"], [])
        self.assertIn("status", d["note"])

    def test_quiz_and_company_run_on_real_library(self):
        old = tools.BASE
        tools.set_root(str(Path(__file__).resolve().parent.parent))
        try:
            drawn = tools.quiz(topic="Agent", count=3)
            self.assertIn("题库共", drawn)
            self.assertIn("[Q013]", drawn)
            self.assertIn("参考答案", tools.quiz(action="reveal", qid="Q013"))

            names = tools.company()
            self.assertIn("字节跳动", names)
            one = tools.company("月之暗面")
            self.assertIn("未记录", one)

            # 空投递记录要给出怎么加，不是报错。投递记录是全局一份，
            # 这里显式给临时路径，不然会读到开发机上真实的那份
            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / "applications.json"
                p.write_text(json.dumps({"items": []}), encoding="utf-8")
                self.assertIn("还没有投递记录", tools.funnel(path=str(p)))
                self.assertIn("apply(", tools.funnel(path=str(p)))
        finally:
            tools.BASE = old

    def test_session_does_not_copy_the_application_log(self):
        """投递记录不随会话复制：换一个会话再看，还是同一份事实。"""
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace(Path(td) / "s")
            ws.ensure()
            names = {p.name for p in ws.data.glob("*.json")}
            self.assertIn("questions.json", names)
            self.assertIn("companies.json", names)
            self.assertNotIn("applications.json", names)
            self.assertNotIn("roles.json", names, "方向预设是只读参考库，不该每会话抄一份")
            self.assertNotIn("levels.json", names, "评分档位同理，全局一份")


class PdfTest(unittest.TestCase):
    def test_without_pypdf_it_says_so_and_hides_the_file(self):
        """没装 pypdf 就当 PDF 不存在：不列出来，读的时候直说装什么。"""
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace(td)
            ws.ensure()
            ws.write_inbox("简历.pdf", b"%PDF-1.4 fake")
            token = tools.use(ws)
            try:
                with mock.patch.dict(sys.modules, {"pypdf": None}):
                    msg = tools.read_file("简历.pdf")
                    self.assertIn("pip install pypdf", msg)
                    self.assertNotIn("简历.pdf", [p.name for p in ws.files()])
            finally:
                tools.reset(token)

    @unittest.skipUnless(has_pdf(), "这台机器没装 pypdf")
    def test_broken_pdf_does_not_crash(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace(td)
            ws.ensure()
            ws.write_inbox("坏的.pdf", b"%PDF-1.4 not really a pdf")
            token = tools.use(ws)
            try:
                msg = tools.read_file("坏的.pdf")
            finally:
                tools.reset(token)
            self.assertTrue(
                "解析失败" in msg or "提不出来" in msg,
                f"坏 PDF 要给出可懂的错误，现在是：{msg}",
            )


class DocxTest(unittest.TestCase):
    def test_without_docx_it_says_so_and_hides_the_file(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace(td)
            ws.ensure()
            ws.write_inbox("简历.docx", b"PK fake")
            token = tools.use(ws)
            try:
                with mock.patch.dict(sys.modules, {"docx": None}):
                    msg = tools.read_file("简历.docx")
                    self.assertIn("pip install python-docx", msg)
                    self.assertNotIn("简历.docx", [p.name for p in ws.files()])
            finally:
                tools.reset(token)

    @unittest.skipUnless(has_docx(), "这台机器没装 python-docx")
    def test_reads_paragraphs_and_tables(self):
        """简历常用表格排版，只读段落等于只看到一半。"""
        import docx

        with tempfile.TemporaryDirectory() as td:
            ws = Workspace(td)
            ws.ensure()
            d = docx.Document()
            d.add_heading("简历", 1)
            d.add_paragraph("学历：本科，电气工程，大三")
            table = d.add_table(rows=2, cols=2)
            table.cell(0, 0).text = "项目"
            table.cell(0, 1).text = "抓取脚本，做过清洗去重"
            table.cell(1, 0).text = "算法"
            table.cell(1, 1).text = "Hot 100 做了 14 题"
            d.save(str(ws.inbox / "简历.docx"))

            token = tools.use(ws)
            try:
                msg = tools.read_file("简历.docx")
            finally:
                tools.reset(token)

            self.assertIn("学历：本科", msg)
            self.assertIn("抓取脚本", msg)
            self.assertIn(" | ", msg, "表格要拍平成一行，不然模型看不到")


if __name__ == "__main__":
    unittest.main()
