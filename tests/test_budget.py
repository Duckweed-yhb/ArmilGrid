"""上下文预算：该截的截、该折的折、不该动的别动。"""

import unittest

from armilgrid import budget


def msg(role: str, content: str) -> dict:
    return {"role": role, "content": content}


class TrimTest(unittest.TestCase):
    def test_short_text_untouched(self):
        self.assertEqual(budget.trim("很短", 100), "很短")

    def test_long_text_keeps_head_and_tail(self):
        text = "头" * 5000 + "尾" * 10
        out = budget.trim(text, 1000)
        self.assertLess(len(out), 1200)
        self.assertTrue(out.startswith("头"))
        self.assertIn("省略", out)
        self.assertTrue(out.endswith("尾"))


class FitTest(unittest.TestCase):
    def test_system_message_never_folded(self):
        long_system = "你是助手。" * 3000
        msgs = [msg("system", long_system), msg("user", "问一句")]
        for i in range(20):
            msgs += [msg("assistant", None), msg("tool", f"结果{i}" + "填充" * 2000)]
        out, stat = budget.fit(msgs, budget=3000)
        self.assertEqual(out[0]["content"], long_system, "system 被折了，模型就不知道自己在干什么")
        self.assertEqual(out[1]["content"], "问一句")
        self.assertGreater(stat["folded"], 0)

    def test_folds_oldest_first(self):
        msgs = [msg("system", "系统"), msg("user", "问题")]
        for i in range(6):
            msgs.append(msg("tool", f"第{i}条" + "字" * 1000))
        out, stat = budget.fit(msgs, budget=2000, per_result=100000)
        self.assertGreater(stat["folded"], 0)
        self.assertEqual(out[2]["content"], budget.PLACEHOLDER, "最旧的一条先折")
        self.assertNotEqual(out[-1]["content"], budget.PLACEHOLDER, "最新的不该先折")

    def test_input_not_mutated(self):
        msgs = [msg("system", "系统"), msg("user", "问题"), msg("tool", "长" * 9000)]
        before = msgs[2]["content"]
        budget.fit(msgs, budget=1000)
        self.assertEqual(msgs[2]["content"], before, "fit 不该改调用方传进来的列表")


if __name__ == "__main__":
    unittest.main()
