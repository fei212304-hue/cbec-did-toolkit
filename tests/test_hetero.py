# -*- coding: utf-8 -*-
"""
新增功能 5/6/7 的回归测试：口径诊断 / 异质性检验 / 三线表导出。
运行：python -m unittest discover -s tests -v
全部基于 examples/demo_hetero_data.csv（合成数据，无需原始 dta）。
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

DEMO = os.path.join(ROOT, "examples", "demo_hetero_data.csv")
IMPORT_ERROR = None
try:
    import pandas as pd
    from config import CFG
    import diagnose as dg
    import heterogeneity as hg
    import export as ex
except Exception as e:                      # 依赖缺失时整体跳过，不误报失败
    IMPORT_ERROR = e


def load_demo():
    if IMPORT_ERROR is not None:
        raise unittest.SkipTest("依赖缺失：%s" % IMPORT_ERROR)
    if not os.path.exists(DEMO):
        raise unittest.SkipTest("缺少演示数据 %s" % DEMO)
    return pd.read_csv(DEMO, encoding="utf-8-sig")


class TestDiagnose(unittest.TestCase):
    """功能5：口径诊断"""

    def test_build_variants_covers_key_methods(self):
        df = load_demo()
        v = dg.build_variants(df["AgC1_1"])
        for k in ["raw", "winsor_1_99", "winsor_5_95", "drop_outlier", "log", "rank_pct"]:
            self.assertIn(k, v, "缺少口径 %s" % k)
        self.assertEqual(len(v["raw"]), len(df))

    def test_drop_outlier_removes_extremes(self):
        df = load_demo()
        v = dg.build_variants(df["AgC1_1"], upper=1.0)
        n_bad = int((df["AgC1_1"] > 1.0).sum())
        self.assertGreater(n_bad, 0, "演示数据应包含极端值，否则测不出问题")
        self.assertEqual(int(v["drop_outlier"].notna().sum()), len(df) - n_bad)
        self.assertLessEqual(float(v["drop_outlier"].max()), 1.0)

    def test_dv_stats_detects_skew(self):
        df = load_demo()
        st = dg.dv_stats(df["AgC1_1"], upper=1.0)
        self.assertGreater(st["n"], 0)
        self.assertGreater(st["n_gt_upper"], 0)
        self.assertGreater(st["max"], st["p99"])

    def test_sensitivity_table_runs(self):
        df = load_demo()
        tab = dg.sensitivity_table(df, "AgC1_1")
        self.assertGreaterEqual(len(tab), 5)
        self.assertIn("coef", tab.columns)
        ok = tab.dropna(subset=["coef"])
        self.assertGreater(len(ok), 0, "至少要有一个口径能估出系数")

    def test_attach_clean_dv(self):
        df = load_demo()
        d2, col = dg.attach_clean_dv(df, "AgC1_1", "drop_then_win")
        self.assertIn(col, d2.columns)
        self.assertEqual(len(d2), len(df))
        self.assertLess(d2[col].max(), df["AgC1_1"].max())


class TestHeterogeneity(unittest.TestCase):
    """功能6：异质性检验"""

    def test_make_group_binary(self):
        df = load_demo()
        dim = {"name": "产权", "col": "SOE", "hi": "国有", "lo": "非国有", "type": "binary"}
        gcol, d = hg.make_group(df, dim)
        self.assertEqual(set(d[gcol].dropna().unique()), {0.0, 1.0})

    def test_firm_mean_group_is_time_invariant(self):
        """关键：用全期均值分组，同一企业各年必须同组（防止政策反噬分组）。"""
        df = load_demo()
        dim = {"name": "规模", "col": "Size", "hi": "大", "lo": "小", "type": "firm_mean_median"}
        gcol, d = hg.make_group(df, dim)
        nun = d.groupby("stkcd")[gcol].nunique()
        self.assertEqual(int(nun.max()), 1, "同一企业被分到了不同组，说明分组不满足时不变")

    def test_make_group_startswith(self):
        df = load_demo()
        dim = {"name": "行业", "col": "Industry", "hi": "制造", "lo": "非制造",
               "type": "startswith", "token": "C"}
        gcol, d = hg.make_group(df, dim)
        self.assertEqual(float(d.loc[d["Industry"].astype(str).str.startswith("C"), gcol].mean()), 1.0)

    def test_check_identifiable_blocks_single_cohort(self):
        """踩坑回归：组内无从未处理企业 + 处理时点唯一 → 必须判为不可识别。"""
        df = load_demo()
        cities = df.loc[(df["Treat_CBEC"] == 1) & (df["设立年份"] == 2015), "城市"].unique()
        if len(cities) == 0:
            self.skipTest("演示数据里没有 2015 批次城市")
        d = df.copy()
        d["__G__"] = d["城市"].isin(cities).astype(float)
        chk = hg.check_identifiable(d, "__G__", 1)
        self.assertFalse(chk["ok"])
        self.assertEqual(chk["n_ctrl"], 0)
        self.assertIn("不可识别", chk["reason"])

    def test_check_identifiable_allows_staggered(self):
        """交错处理（无从未处理企业但处理时点不唯一）仍可识别。"""
        df = load_demo()
        treat_cities = df.loc[df["Treat_CBEC"] == 1, "城市"].unique()
        d = df.copy()
        d["__G__"] = d["城市"].isin(treat_cities).astype(float)
        chk = hg.check_identifiable(d, "__G__", 1)
        self.assertTrue(chk["ok"], "交错 DID 下不应误判为不可识别")

    def test_subsample_and_interaction(self):
        df = load_demo()
        d2, y = dg.attach_clean_dv(df, "AgC1_1", "drop_then_win")
        dim = {"name": "产权", "col": "SOE", "hi": "国有", "lo": "非国有", "type": "binary"}
        gcol, d3 = hg.make_group(d2, dim)

        r = hg.subsample_regression(d3, gcol, 1, y)
        self.assertTrue(r["ok"], r.get("msg"))
        self.assertGreater(r["nobs"], 0)

        w = hg.interaction_wald(d3, gcol, y)
        self.assertTrue(w["ok"], w.get("msg"))
        self.assertTrue(0.0 <= w["p"] <= 1.0)
        self.assertAlmostEqual(w["diff"], w["coef_hi"] - w["coef_lo"], places=10)

    def test_run_full_produces_tables(self):
        df = load_demo()
        d2, y = dg.attach_clean_dv(df, "AgC1_1", "drop_then_win")
        r = hg.run_full(d2, dep_var=y, out_prefix="_test_异质性", verbose=False)
        self.assertGreaterEqual(len(r["diff"]), 2)
        for col in ["维度", "高组系数", "低组系数", "F值", "p值"]:
            self.assertIn(col, r["diff"].columns)
        self.assertGreaterEqual(len(r["detail"]), 4)


class TestExport(unittest.TestCase):
    """功能7：三线表与森林图"""

    def test_table_width_fits_page(self):
        """踩坑回归：列宽合计必须压进版心，否则表格跑到纸外。"""
        w = ex._fit_widths([10, 10, 10], 3)
        self.assertLessEqual(sum(w), CFG.PAGE_WIDTH_CM + 1e-6)

    def test_three_line_table_created(self):
        doc = ex.new_doc()
        tbl = ex.add_three_line_table(doc, [["变量", "系数"], ["DID", "0.01"]],
                                      widths=[8, 8])
        self.assertEqual(len(tbl.rows), 2)
        self.assertLessEqual(sum(c.width.cm for c in tbl.rows[0].cells if c.width),
                             CFG.PAGE_WIDTH_CM + 0.1)

    def test_forest_plot_and_docx(self):
        df = load_demo()
        d2, y = dg.attach_clean_dv(df, "AgC1_1", "drop_then_win")
        r = hg.run_full(d2, dep_var=y, out_prefix="_test_异质性", verbose=False)
        png, pdf = ex.forest_plot(r["detail"], out_prefix="_test_森林图")
        self.assertTrue(os.path.exists(png))
        self.assertGreater(os.path.getsize(png), 5000)

        b = dg.baseline_fit(d2, y, CFG.DEFAULT_CTRL)
        out = os.path.join(CFG.OUTPUT_TABLE, "_test_结果.docx")
        ex.build_heterogeneity_docx({"基准": b}, r["detail"], r["diff"], out)
        self.assertTrue(os.path.exists(out))
        self.assertGreater(os.path.getsize(out), 5000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
