# -*- coding: utf-8 -*-
"""
run_all.py —— 一键跑通工具包主流程
=====================================================================
按顺序执行：
    1. 数据合并（财务 × 政策）→ output/tables/merge_report.txt
    2. DID 变量构建（城市名单 → 城市-年份面板）
    3. 时间趋势折线图（用样例数据演示；真实数据改 src/config.py）
    4. 事件研究回归 + 平行趋势图（用已合并数据）

用法：
    python run_all.py

所有可变参数集中在 src/config.py。换数据/换变量只改那个文件。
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


def step(msg):
    print("\n" + "=" * 60)
    print(msg)
    print("=" * 60)


def main():
    # ---------- 1. 数据合并 ----------
    step("步骤 1/4  数据合并：财务 × 综试区政策")
    merged, rep = load_and_merge()
    for k, v in rep.items():
        print("  %s: %s" % (k, v))
    os.makedirs(CFG.OUTPUT_TABLE, exist_ok=True)
    with open(os.path.join(CFG.OUTPUT_TABLE, "merge_report.txt"), "w", encoding="utf-8") as f:
        for k, v in rep.items():
            f.write("%s: %s\n" % (k, v))

    # ---------- 2. DID 变量构建 ----------
    step("步骤 2/4  DID 变量构建：城市名单 → 城市-年份面板")
    did_panel = load_list_and_build()   # 默认 source="policy"，含控制组
    print("  生成面板形状:", did_panel.shape)
    print("  实验组城市:", int(did_panel.loc[did_panel[CFG.VAR_TREAT] == 1, "城市"].nunique()))
    print("  控制组城市:", int(did_panel.loc[did_panel[CFG.VAR_TREAT] == 0, "城市"].nunique()))
    print("  Treat/Post/DID 合计:",
          int(did_panel[CFG.VAR_TREAT].sum()),
          int(did_panel[CFG.VAR_POST].sum()),
          int(did_panel[CFG.VAR_DID].sum()))

    # ---------- 3. 时间趋势折线图 ----------
    step("步骤 3/4  描述性统计折线图（样例数据演示）")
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
    step("步骤 4/4  事件研究回归 + 平行趋势检验图")
    final = os.path.join(CFG.DATA_PROCESSED, CFG.FINAL)
    if os.path.exists(final):
        df = pd.read_stata(final, convert_categoricals=False)
        r = run_full(df)
        print("  回归样本量 N =", r["n"])
        pt = r["pretest"]
        print("  政策前联合检验(Wald chi2): chi2=%.4f, df=%d, p=%.4f → %s"
              % (pt["chi2"], pt["df"], pt["p"], pt["conclusion"]))
        print(r["points"].to_string(index=False))
        print("  图已保存:", r["png"], "|", r["pdf"])
        print("  检验报告:", r["report"])
    else:
        print("  跳过：未找到", final)

    step("全部完成 ✓")


if __name__ == "__main__":
    main()
