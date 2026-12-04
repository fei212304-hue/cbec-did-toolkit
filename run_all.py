# -*- coding: utf-8 -*-
"""
run_all.py —— 一键跑通工具包主流程
=====================================================================
按顺序执行：
    1. 数据合并（财务 × 政策）        → output/tables/merge_report.txt
    2. DID 变量构建（城市名单 → 面板）
    3. 时间趋势折线图（样例数据）
    4. 事件研究 + 平行趋势检验
    5. 被解释变量口径诊断（功能5）     → 敏感性矩阵 + 诊断报告
    6. 异质性检验（功能6）             → 分组回归 + 组间差异
    7. 三线表 + 森林图（功能7）        → docx + png/pdf

用法：
    python run_all.py

所有可变参数集中在 src/config.py。换数据/换变量只改那个文件。
步骤 5–7 若找不到最终分析数据，会自动退回 examples/demo_hetero_data.csv，
保证 clone 下来即可跑通。
"""
import os
import sys
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))
from config import CFG
from data_merge import load_and_merge
from policy_did import load_list_and_build
from trend_plot import yearly_summary, plot_trend
from event_study import run_full
import diagnose as dg
import heterogeneity as hg
import export as ex


def step(msg):
    print("\n" + "=" * 60)
    print(msg)
    print("=" * 60)


def _load_analysis_data():
    """优先用真实合并数据；没有就用演示数据，保证流程不中断。"""
    final = os.path.join(CFG.DATA_PROCESSED, CFG.FINAL)
    if os.path.exists(final):
        return pd.read_stata(final, convert_categoricals=False), "真实数据"
    demo = os.path.join(os.path.dirname(__file__), "examples", "demo_hetero_data.csv")
    if os.path.exists(demo):
        return pd.read_csv(demo, encoding="utf-8-sig"), "演示数据"
    return None, "缺失"


def main():
    # ---------- 1. 数据合并 ----------
    step("步骤 1/7  数据合并：财务 × 综试区政策")
    merged, rep = load_and_merge()
    for k, v in rep.items():
        print("  %s: %s" % (k, v))
    os.makedirs(CFG.OUTPUT_TABLE, exist_ok=True)
    with open(os.path.join(CFG.OUTPUT_TABLE, "merge_report.txt"), "w", encoding="utf-8") as f:
        for k, v in rep.items():
            f.write("%s: %s\n" % (k, v))

    # ---------- 2. DID 变量构建 ----------
    step("步骤 2/7  DID 变量构建：城市名单 → 城市-年份面板")
    did_panel = load_list_and_build()   # 默认 source="policy"，含控制组
    print("  生成面板形状:", did_panel.shape)
    print("  实验组城市:", int(did_panel.loc[did_panel[CFG.VAR_TREAT] == 1, "城市"].nunique()))
    print("  控制组城市:", int(did_panel.loc[did_panel[CFG.VAR_TREAT] == 0, "城市"].nunique()))
    print("  Treat/Post/DID 合计:",
          int(did_panel[CFG.VAR_TREAT].sum()),
          int(did_panel[CFG.VAR_POST].sum()),
          int(did_panel[CFG.VAR_DID].sum()))

    # ---------- 3. 时间趋势折线图 ----------
    step("步骤 3/7  描述性统计折线图（样例数据演示）")
    demo = os.path.join(os.path.dirname(__file__), "examples", "demo_trend_data.csv")
    d = pd.read_csv(demo, encoding="utf-8-sig")
    mean_s, share_s = yearly_summary(d, "value", "year")
    png, pdf = plot_trend(
        mean_s, share_s,
        title="图 3-1 演示变量时间趋势",
        source="数据来源：工具包演示数据（examples/demo_trend_data.csv）。",
        out_prefix="demo_trend", style="merged", cfg=CFG)
    print("  已保存:", png, "|", pdf)

    # ---------- 4. 事件研究 + 平行趋势图 ----------
    step("步骤 4/7  事件研究回归 + 平行趋势检验图")
    final = os.path.join(CFG.DATA_PROCESSED, CFG.FINAL)
    if os.path.exists(final):
        df = pd.read_stata(final, convert_categoricals=False)
        r = run_full(df)
        print("  回归样本量 N =", r["n"])
        pt = r["pretest"]
        print("  政策前联合检验(Wald chi2): chi2=%.4f, df=%d, p=%.4f → %s"
              % (pt["chi2"], pt["df"], pt["p"], pt["conclusion"]))
        print("  图已保存:", r["png"], "|", r["pdf"])
        print("  检验报告:", r["report"])
    else:
        print("  跳过：未找到", final)

    # ---------- 5. 被解释变量口径诊断 ----------
    step("步骤 5/7  被解释变量口径诊断（功能5）")
    data, src = _load_analysis_data()
    if data is None:
        print("  跳过：既无最终数据也无演示数据")
        step("全部完成 ✓")
        return
    print("  数据来源:", src, "| 形状:", data.shape)
    diag = dg.run_full(data, dep_var=CFG.DEFAULT_DEP_VAR, out_prefix="口径诊断")
    print(diag["table"].round(4).to_string(index=False))
    print("\n  结论: %s —— %s" % (diag["verdict"]["level"], diag["verdict"]["text"]))
    print("  敏感性矩阵:", diag["csv"])
    print("  诊断报告:", diag["report"])

    # 口径选择：**不按显著性自动挑**（那是 p-hacking，会让结论不可信）。
    # 预设用最干净的口径 drop_then_win（先剔异常值再缩尾）；
    # 若它在你的数据上估不出来，才退回原始值，并打印警告。
    chosen = "drop_then_win" if "drop_then_win" in set(diag["table"]["variant"]) else "raw"
    data2, ycol = dg.attach_clean_dv(data, CFG.DEFAULT_DEP_VAR, chosen)
    print("\n  选用口径: %s → 新列 %s" % (chosen, ycol))
    print("  说明: 口径按经济含义预设，不按显著性挑选；如需更换请改本行的 chosen")
    b = dg.baseline_fit(data2, ycol, CFG.DEFAULT_CTRL)
    if b["ok"]:
        print("  基准: DID=%+.5f%s  se=%.5f  p=%.4f  N=%d"
              % (b["coef"], b["stars"], b["se"], b["p"], b["nobs"]))
        if b["p"] >= .10:
            print("  ⚠️ 该口径下基准不显著（p=%.3f）。异质性结果仅供参考，"
                  "不应作为主结论 —— 先回到方法层面检查设定，而不是继续换口径找显著。"
                  % b["p"])

    # ---------- 6. 异质性检验 ----------
    step("步骤 6/7  异质性检验（功能6）")
    het = hg.run_full(data2, dep_var=ycol, out_prefix="异质性")
    if het["skipped"]:
        print("\n  跳过的分组：")
        for s in het["skipped"]:
            print("   ", s)

    # ---------- 7. 三线表 + 森林图 ----------
    step("步骤 7/7  三线表 + 森林图（功能7）")
    b_full = dg.baseline_fit(data2, ycol, CFG.DEFAULT_CTRL)
    b_safe = dg.baseline_fit(data2, ycol, CFG.DEFAULT_CTRL[:6])
    base = {"(1) 治理类控制": b_safe, "(2) 全控制": b_full}
    f_png, f_pdf = ex.forest_plot(het["detail"], out_prefix="异质性森林图",
                                  title="图 1  异质性检验：分样本 DID 估计")
    docx = ex.build_heterogeneity_docx(
        base, het["detail"], het["diff"],
        os.path.join(CFG.OUTPUT_TABLE, "异质性检验结果.docx"),
        dep_label=CFG.DEFAULT_DEP_VAR,
        title="异质性检验结果",
        figures=[(f_png, "图 1  异质性检验：分样本 DID 估计")])
    print("  森林图:", f_png)
    print("  结果文档:", docx)

    step("全部完成 ✓")


if __name__ == "__main__":
    main()
