# -*- coding: utf-8 -*-
"""
回归测试：确保别人改代码后能马上发现是否跑坏。
运行：python -m unittest discover -s tests -v
"""
import os
import sys
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


class TestImports(unittest.TestCase):
    """P0-1 回归：两种导入方式都必须可用。"""

    def test_package_import(self):
        from src.config import CFG
        from src.data_merge import load_and_merge
        from src.policy_did import load_list_and_build
        from src.event_study import run_full, pre_trend_test
        from src.trend_plot import yearly_summary, plot_trend
        self.assertTrue(hasattr(CFG, "DEFAULT_DEP_VAR"))

    def test_flat_import(self):
        code = (
            "import sys; sys.path.insert(0, r'%s'); "
            "from config import CFG; from data_merge import load_and_merge; "
            "from policy_did import load_list_and_build; "
            "from event_study import run_full; from trend_plot import plot_trend; "
            "print('OK')"
        ) % os.path.join(ROOT, "src")
        r = subprocess.run([sys.executable, "-c", code],
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("OK", r.stdout)


class TestDataHygiene(unittest.TestCase):
    """P1-4 回归：公开数据不得带供应商水印列。"""

    def test_no_watermark_columns(self):
        import pandas as pd
        from src.config import CFG
        for rel in [os.path.join("data", "raw", CFG.FIN_RAW),
                    os.path.join("data", "processed", CFG.MERGED),
                    os.path.join("data", "processed", CFG.FINAL)]:
            path = os.path.join(ROOT, rel)
            if not os.path.exists(path):
                continue
            df = pd.read_stata(path, convert_categoricals=False)
            hit = [c for c in getattr(CFG, "WATERMARK_COLS", []) if c in df.columns]
            self.assertEqual(hit, [], "%s 仍含水印列：%s" % (rel, hit))


class TestMerge(unittest.TestCase):
    def test_merge_match_rate(self):
        from src.data_merge import load_and_merge
        _, rep = load_and_merge()
        self.assertEqual(rep["财务行数"], 59241)
        self.assertAlmostEqual(rep["匹配率"], 90.54, places=1)


class TestDIDPanel(unittest.TestCase):
    """P0-2 回归：默认面板必须含控制组。"""

    def test_default_panel_has_control_group(self):
        from src.policy_did import load_list_and_build
        from src.config import CFG
        p = load_list_and_build()
        n_treat = int((p[CFG.VAR_TREAT] == 1).sum())
        n_ctrl = int((p[CFG.VAR_TREAT] == 0).sum())
        self.assertGreater(n_treat, 0)
        self.assertGreater(n_ctrl, 0, "DID 面板不能只有实验组")
        self.assertEqual(n_treat + n_ctrl, len(p))

    def test_list_source_is_treated_only(self):
        """source='list' 明确是退化模式，仅供展示，不能用于回归。"""
        from src.policy_did import load_list_and_build
        from src.config import CFG
        p = load_list_and_build(source="list")
        self.assertEqual(int((p[CFG.VAR_TREAT] == 0).sum()), 0)


class TestEventStudy(unittest.TestCase):
    """P2-6 回归：联合检验必须给出合法 p 值。"""

    def test_pretest_returns_valid_pvalue(self):
        import pandas as pd
        from src.config import CFG
        from src.event_study import event_study_regression, pre_trend_test
        path = os.path.join(ROOT, "data", "processed", CFG.FINAL)
        if not os.path.exists(path):
            self.skipTest("缺少最终分析数据，跳过")
        df = pd.read_stata(path, convert_categoricals=False)
        _, res, n = event_study_regression(df)
        self.assertGreater(n, 0)
        pt = pre_trend_test(res)
        self.assertGreater(pt["n_pre"], 0)
        self.assertTrue(0.0 <= pt["p"] <= 1.0)
        self.assertIn("chi2", pt)


if __name__ == "__main__":
    unittest.main(verbosity=2)
