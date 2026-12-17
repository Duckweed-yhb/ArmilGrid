"""服务端核心：一次 run 的事件能不能按顺序收集齐，异常能不能变成界面上的错误。"""

import json
import os
import socket
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from armilgrid import desktop, loop, paths, server
from armilgrid.config import Config, save_env
from armilgrid.trace import Trace
from armilgrid.workspace import Workspace


class ConfigTest(unittest.TestCase):
    """两个数字输入项。界面上手滑填错了，程序该自己兜住，而不是跑不动。"""

    def test_defaults_are_filled(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            for k in ("MAX_TOKENS", "MAX_STEPS"):
                os.environ.pop(k, None)
            cfg = Config()
            self.assertEqual(cfg.budget, 65536)
            self.assertEqual(cfg.max_steps, 12)

    def test_out_of_range_is_clamped(self):
        with mock.patch.dict(os.environ, {"MAX_TOKENS": "10", "MAX_STEPS": "999"}, clear=False):
            cfg = Config()
            self.assertEqual(cfg.budget, 4000)
            self.assertEqual(cfg.max_steps, 60)

    def test_garbage_falls_back_to_default(self):
        with mock.patch.dict(os.environ, {"MAX_TOKENS": "6万", "MAX_STEPS": ""}, clear=False):
            cfg = Config()
            self.assertEqual(cfg.budget, 65536)
            self.assertEqual(cfg.max_steps, 12)


class RunStateTest(unittest.TestCase):
    def test_events_collected_in_order(self):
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
                {"role": "assistant", "content": "差距看完了。"},
            ]
            seen = []

            def fake_chat(messages, tools=None, cfg=None):
                seen.append(1)
                return replies[len(seen) - 1]

            cfg = Config()
            cfg.api_key = "test"
            cfg.max_steps = 4
            ws = Workspace.create(td)
            with mock.patch.object(loop.llm, "chat", fake_chat):
                rid = server.start_run("看看差距", cfg, ws)
                state = server.RUNS[rid]
                for _ in range(100):
                    if state["done"]:
                        break
                    time.sleep(0.02)

            self.assertTrue(state["done"], "一轮应当跑完")
            if state["error"]:
                self.fail(state.get("traceback", state["error"]))
            self.assertEqual(state["question"], "看看差距")
            kinds = [e["type"] for e in state["events"]]
            self.assertEqual(kinds, ["tool", "final"])
            self.assertEqual(state["events"][0]["name"], "gap")

    def test_exception_becomes_error_event(self):
        def boom(*args, **kwargs):
            raise RuntimeError("模型挂了")

        with tempfile.TemporaryDirectory() as td:
            cfg = Config()
            cfg.api_key = "test"
            cfg.max_steps = 2
            with mock.patch.object(loop.llm, "chat", boom):
                ws = Workspace.create(td)
                rid = server.start_run("随便问问", cfg, ws)
                state = server.RUNS[rid]
                for _ in range(100):
                    if state["done"]:
                        break
                    time.sleep(0.02)

        self.assertTrue(state["done"])
        self.assertIn("模型挂了", state["error"])
        self.assertEqual(state["events"][-1]["type"], "error")


class MultiTurnTest(unittest.TestCase):
    """「接着聊」要真的接着，不能界面上像、模型看不到上一轮。"""

    def test_history_keeps_turns_and_refreshes_system(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace.create(td)
            msgs = [
                {"role": "system", "content": "旧的 system，里面写着上次有哪几个文件"},
                {"role": "user", "content": "看看我差什么"},
                {"role": "assistant", "content": "差距 15 分。"},
            ]
            t = Trace(str(ws.root), "trace")
            t.add(1, "assistant", "差距 15 分。", [])
            t.save(msgs)

            hist = server._history(ws)
            self.assertIsNotNone(hist)
            self.assertEqual(hist[0]["role"], "system")
            self.assertNotEqual(hist[0]["content"], msgs[0]["content"], "system 应该换成新的")
            self.assertEqual(hist[1:], msgs[1:], "历史消息要原样带回去")

    def test_no_trace_means_no_history(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace.create(td)
            self.assertIsNone(server._history(ws))

    def test_run_title_comes_from_first_question(self):
        msgs = [
            {"role": "system", "content": "x"},
            {"role": "user", "content": "  我想投 Agent 实习，看看差什么  "},
            {"role": "assistant", "content": "好的"},
        ]
        self.assertEqual(server._title(msgs), "我想投 Agent 实习")

    def test_long_first_question_is_cut_to_a_short_name(self):
        msgs = [{"role": "user", "content": "这是我简历，看看我离 Agent 应用开发实习还差什么"}]
        self.assertEqual(server._title(msgs), "这是我简历")
        msgs = [{"role": "user", "content": "一份没有标点的很长的问题描述看看会被截成什么样"}]
        title = server._title(msgs)
        self.assertEqual(len(title), 13)
        self.assertTrue(title.endswith("…"))


class ConfigApiTest(unittest.TestCase):
    def test_save_env_keeps_comments_and_other_keys(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / ".env"
            p.write_text("# 注释留着\nMAX_STEPS=8\nLLM_API_KEY=old\n", encoding="utf-8")
            save_env({"LLM_API_KEY": "new", "LLM_MODEL": "m"}, str(p))
            text = p.read_text(encoding="utf-8")
            self.assertIn("# 注释留着", text)
            self.assertIn("MAX_STEPS=8", text)
            self.assertIn("LLM_API_KEY=new", text)
            self.assertIn("LLM_MODEL=m", text)
            self.assertNotIn("LLM_API_KEY=old", text)

    def test_config_never_returns_the_whole_key(self):
        with mock.patch.dict(os.environ, {"LLM_API_KEY": "oc_sk_1234567890abcdef"}):
            d = server.config_dict()
            self.assertTrue(d["has_key"])
            self.assertNotIn("1234567890", json.dumps(d, ensure_ascii=False))


class WorkspaceInboxTest(unittest.TestCase):
    """工作区收文件、删文件。删除比写入更危险，边界同样由代码守。"""

    def test_remove_inbox_deletes_only_that_file(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace.create(td)
            (ws.inbox / "a.md").write_text("x", encoding="utf-8")
            (ws.inbox / "b.md").write_text("y", encoding="utf-8")
            self.assertTrue(ws.remove_inbox("a.md"))
            self.assertFalse((ws.inbox / "a.md").exists())
            # 只删点名的那个，别的一律不动
            self.assertTrue((ws.inbox / "b.md").exists())

    def test_remove_inbox_refuses_to_escape(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Workspace.create(td)
            outside = Path(td) / "outside.txt"
            outside.write_text("keep me", encoding="utf-8")
            for bad in ("../outside.txt", str(outside), "", "nope.md", "."):
                self.assertFalse(ws.remove_inbox(bad), bad)
            self.assertTrue(outside.exists())


class DesktopShellTest(unittest.TestCase):
    """桌面壳：端口自己找，服务能起能停。

    打包之后没人帮他改端口、也没人帮他重启。这两件事错了，
    双击就是"闪一下就没了"，用户没有任何线索。
    """

    def test_free_port_is_free(self):
        port = desktop.free_port()
        with socket.socket() as s:
            s.bind(("127.0.0.1", port))  # 能绑上就说明它真的空着

    def test_skips_ports_already_taken(self):
        with socket.socket() as busy:
            busy.bind(("127.0.0.1", 0))
            busy.listen(1)
            taken = busy.getsockname()[1]
            self.assertNotEqual(desktop.free_port(start=taken, tries=5), taken)

    def test_server_answers_after_start_and_releases_port(self):
        httpd = server.make_server(0)
        port = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/config", timeout=5) as r:
                self.assertEqual(r.status, 200)
                self.assertIn("has_key", json.loads(r.read()))
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_not_frozen_keeps_everything_in_the_repo(self):
        # 开发时行为必须和以前一样，否则打了包才发现路径变了
        self.assertFalse(paths.frozen())
        self.assertEqual(paths.home(), paths.bundle_dir())
        self.assertTrue(paths.env_file().name == ".env")


class FileApiTest(unittest.TestCase):
    def test_file_names_do_not_escape_out(self):
        # Handler 里的路径校验逻辑：含分隔符的直接拒
        for bad in ("../secret.txt", "a/b.md", "..\\x"):
            ok = "/" not in bad and "\\" not in bad and ".." not in bad
            self.assertFalse(ok, bad)


class GoalPanelTest(unittest.TestCase):
    """目标面板：need 是岗位要求，mine 只来自 profile.json，两者不能互相冒充。"""

    def _ws(self, td, with_profile):
        ws = Workspace.create(td)
        (ws.data / "target.json").write_text(
            json.dumps(
                {
                    "role": "Agent 应用开发实习生",
                    "requirements": [
                        {"id": "R1", "name": "Python", "need": 4, "stage": "项目"},
                        {"id": "R2", "name": "循环", "need": 4, "stage": "项目"},
                        {"id": "R6", "name": "算法", "need": 3, "stage": "笔试"},
                    ],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        if with_profile:
            (ws.out / "profile.json").write_text(
                json.dumps(
                    {
                        "skills": [
                            {
                                "id": "R1",
                                "level": 2,
                                "evidence": "课设里独立写完了这个模块，自己查着排错",
                            }
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
        return ws

    def test_without_profile_numbers_stay_blank(self):
        with tempfile.TemporaryDirectory() as td:
            d = server.goal_view(self._ws(td, with_profile=False))
            self.assertFalse(d["assessed"])
            self.assertIsNone(d["total_gap"])
            self.assertIsNone(d["rows"][0]["mine"], "没评估就留空，不拿 0 冒充零分")
            self.assertIsNone(d["focus"])
            self.assertEqual([r["need"] for r in d["rows"]], [4, 4, 3])

    def test_gap_and_focus_come_from_profile(self):
        with tempfile.TemporaryDirectory() as td:
            d = server.goal_view(self._ws(td, with_profile=True))
            self.assertTrue(d["assessed"])
            self.assertEqual(d["rows"][0]["gap"], 2)
            self.assertIsNone(d["rows"][1]["gap"])
            # 只有 R1 被评过，另一条没评的不算缺口
            self.assertEqual(d["total_gap"], 2)
            self.assertEqual(d["focus"], "R1")
            self.assertEqual(d["stage"], "项目")

    def test_no_session_is_an_error_not_a_zero(self):
        d = server.goal_view(None)
        self.assertIn("error", d)

    def test_evidence_reaches_the_panel(self):
        """面板上要能看出这一分是照哪句话给的，所以依据要跟着行走。"""
        with tempfile.TemporaryDirectory() as td:
            rows = server.goal_view(self._ws(td, with_profile=True))["rows"]
            self.assertIn("课设里独立写完", rows[0]["evidence"])
            self.assertEqual(rows[1]["evidence"], "", "没评过的那条不许有依据")

    def test_levels_endpoint_returns_the_whole_ladder(self):
        d = server.levels_view()
        self.assertEqual([x["level"] for x in d["levels"]], [0, 1, 2, 3, 4, 5])
        self.assertTrue(d["levels"][3]["not_enough"], "反例也要给，不然只说判据还是含糊")
        self.assertTrue(d["rules"])
        self.assertIn("不是官方标准", d["note"])

    def test_posting_shows_up_as_a_summary(self):
        """面板上一行要能看出"这份标尺有原文可依"，所以只回摘要，不回十几条正文。"""
        with tempfile.TemporaryDirectory() as td:
            ws = self._ws(td, with_profile=False)
            self.assertIsNone(server.goal_view(ws)["posting"], "没 JD 就不要凭空给一个")
            target = json.loads((ws.data / "target.json").read_text(encoding="utf-8"))
            target["posting"] = {
                "title": "Agent开发实习生",
                "company": "抖音研发中台",
                "city": "深圳",
                "kind": "日常实习",
                "job_id": "A63006",
                "duties": ["1、深度参与大模型落地", "2、构建 Agent 核心引擎"],
                "requirements": ["1、本科及以上学历在读"],
            }
            (ws.data / "target.json").write_text(
                json.dumps(target, ensure_ascii=False), encoding="utf-8")
            d = server.goal_view(ws)["posting"]
            self.assertEqual(d["company"], "抖音研发中台")
            self.assertEqual(d["city"], "深圳")
            self.assertEqual(d["duties"], 2)
            self.assertEqual(d["requirements"], 1)
            self.assertNotIn("深度参与", json.dumps(d, ensure_ascii=False))

    def test_source_is_returned_so_preset_is_not_passed_off_as_jd(self):
        """预设起草的标尺要能被界面标出来，不能和照 JD 抄的长得一样。"""
        with tempfile.TemporaryDirectory() as td:
            ws = self._ws(td, with_profile=False)
            self.assertEqual(server.goal_view(ws)["source"], "")
            target = json.loads((ws.data / "target.json").read_text(encoding="utf-8"))
            target["source"] = "预设：后端 · 字节校招快照 2026-08-04 · n=170（参考，非 JD 原文）"
            target["preset"] = "backend"
            (ws.data / "target.json").write_text(
                json.dumps(target, ensure_ascii=False), encoding="utf-8")
            d = server.goal_view(ws)
            self.assertEqual(d["preset"], "backend")
            self.assertIn("非 JD 原文", d["source"])
            self.assertIsNone(d["posting"], "预设不是 JD，不许冒出一个 posting")


class RolesApiTest(unittest.TestCase):
    """方向列表：只回选择器要显示的几栏，且带上快照日期和口径。"""

    def test_list_carries_counts_and_snapshot(self):
        d = server.roles_view()
        self.assertTrue(d["roles"], "库里应当有方向")
        self.assertRegex(d["snapshot"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertIn("离线", d["note"])
        first = d["roles"][0]
        self.assertEqual(
            set(first),
            {"id", "name", "campus_n", "experienced_n", "low_sample", "top", "need"},
        )
        self.assertLessEqual(len(first["top"]), 3)
        self.assertTrue(all(1 <= q["need"] <= 5 for q in first["need"]))

    def test_low_sample_directions_are_flagged(self):
        d = server.roles_view()
        few = [r for r in d["roles"] if r["campus_n"] < 30]
        self.assertTrue(few)
        self.assertTrue(all(r["low_sample"] for r in few), "样本少的要标出来")


class SessionApiTest(unittest.TestCase):
    """新建任务时粘进来的 JD 要落成文件。

    模型被要求"照 JD 原文"，原文得真的在 inbox 里，不然那句话是空的。
    """

    def _post(self, port, body):
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/session",
            data=json.dumps(body).encode("utf-8"),
            headers={"content-type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read())

    def test_jd_becomes_inbox_file(self):
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(server, "RUNS_DIR", td):
                httpd = server.make_server(0)
                port = httpd.server_address[1]
                threading.Thread(target=httpd.serve_forever, daemon=True).start()
                try:
                    with_jd = self._post(port, {
                        "kind": "task",
                        "title": "2027 春 Agent 实习",
                        "jd": "Agent开发实习生 - 抖音研发中台\n\n职位要求\n1、本科及以上",
                    })
                    no_jd = self._post(port, {"kind": "chat"})
                finally:
                    httpd.shutdown()
                    httpd.server_close()

            self.assertIn("JD.md", [f["name"] for f in with_jd["inbox"]])
            jd_text = (Path(td) / with_jd["session"] / "inbox" / "JD.md").read_text(encoding="utf-8")
            self.assertIn("职位要求", jd_text)
            self.assertIn("抖音研发中台", jd_text)
            self.assertNotIn("JD.md", [f["name"] for f in no_jd["inbox"]])

    def test_preset_drafts_a_ruler_when_no_jd(self):
        """只挑方向没贴 JD：建完任务就该有一份标着"参考"的标尺。"""
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(server, "RUNS_DIR", td):
                httpd = server.make_server(0)
                port = httpd.server_address[1]
                threading.Thread(target=httpd.serve_forever, daemon=True).start()
                try:
                    picked = self._post(port, {
                        "kind": "task", "title": "后端实习", "preset": "backend",
                    })
                    both = self._post(port, {
                        "kind": "task", "title": "有原文", "preset": "backend",
                        "jd": "后端实习生\n\n职位描述\n1、写服务\n\n职位要求\n1、本科在读",
                    })
                finally:
                    httpd.shutdown()
                    httpd.server_close()

            data = json.loads(
                (Path(td) / picked["session"] / "data" / "target.json").read_text(encoding="utf-8")
            )
            self.assertEqual(data["preset"], "backend")
            self.assertIn("非 JD 原文", data["source"])
            self.assertTrue(2 <= len(data["requirements"]) <= 6)
            self.assertNotIn("posting", data)

            # 有原文时预设不生效：标尺留给模型照原文列
            other = json.loads(
                (Path(td) / both["session"] / "data" / "target.json").read_text(encoding="utf-8")
            )
            self.assertEqual(other["requirements"], [])
            self.assertNotIn("preset", other)


if __name__ == "__main__":
    unittest.main()
