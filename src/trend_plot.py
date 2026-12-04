# -*- coding: utf-8 -*-
"""
trend_plot.py —— 功能 3：描述性统计折线图（论文格式）
=====================================================================
画某个变量随年份变化的趋势，可同时画"年度均值"和">0 企业占比"两条线。
支持三种版式，严格遵循论文格式（五号宋体+TNR、图题在下、300dpi+PDF）：

    style="split"  上下两个单轴子图（最严格合规：无右边框）
    style="merged" 一张双轴图（删右边框线、保留右轴刻度）
    style="ref"    参考图风格（同图 + 大标记 + 形状区分）

核心函数：
    yearly_summary(df, value_col, year_col)      -> (均值Series, 占比Series)
    plot_trend(mean_s, share_s, title, source, out_prefix, style, cfg)
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

try:                       # 标准包导入：import src.trend_plot
    from .config import CFG
except ImportError:        # 扁平导入
    from config import CFG


def yearly_summary(df, value_col, year_col="year"):
    """按年计算：变量均值、取值>0 的企业占比(%)。"""
    d = df[[year_col, value_col]].dropna().copy()
    d[year_col] = d[year_col].astype(int)
    mean_s = d.groupby(year_col)[value_col].mean()
    share_s = (d.assign(f=(d[value_col] > 0).astype(int))
                 .groupby(year_col)["f"].mean() * 100)
    return mean_s, share_s


def _setup_font(cfg):
    plt.rcParams["font.family"] = [cfg.FONT_EN, cfg.FONT_CN]
    plt.rcParams["font.size"] = cfg.FONT_SIZE
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["xtick.direction"] = "in"
    plt.rcParams["ytick.direction"] = "in"


def plot_trend(mean_s, share_s, title, source, out_prefix,
               style="merged", cfg=CFG, mean_label="年度均值",
               share_label="企业占比>0", mean_unit="指数", share_unit="%"):
    """
    按指定版式画趋势图，保存 PNG(300dpi) 与 PDF(矢量)。返回路径。
    """
    _setup_font(cfg)
    os.makedirs(cfg.OUTPUT_FIG, exist_ok=True)
    years = sorted(mean_s.index)

    fig, ax1 = plt.subplots(figsize=cfg.FIGSIZE)
    fig.patch.set_facecolor("white")
    ax1.set_facecolor("white")

    # 左轴：均值（蓝色实线实心圆）
    l1, = ax1.plot(mean_s.index, mean_s.values, color="#1F77B4",
                   linewidth=1.0, linestyle="-", marker="o", markersize=6,
                   markerfacecolor="#1F77B4", markeredgecolor="#1F77B4",
                   label=mean_label + "（左轴）")
    ax1.set_ylabel("%s（%s）" % (mean_label, mean_unit))
    ax1.set_xlabel("时间（年）")
    ax1.grid(axis="y", linestyle="--", linewidth=0.5, color="#BFBFBF")
    ax1.set_axisbelow(True)

    if style == "split":
        # 上下两个单轴子图：用第二个 axes 画占比，彻底无右边框
        plt.close(fig)
        fig, (a1, a2) = plt.subplots(2, 1, figsize=cfg.FIGSIZE, sharex=True)
        fig.patch.set_facecolor("white")
        a1.plot(mean_s.index, mean_s.values, color="#1F77B4", linewidth=1.0,
                marker="o", markersize=5, label=mean_label)
        a1.set_ylabel("均值（%s）" % mean_unit)
        a1.grid(axis="y", linestyle="--", linewidth=0.5, color="#BFBFBF")
        a1.legend(frameon=False, loc="upper left")
        a2.plot(share_s.index, share_s.values, color="#D62728", linewidth=1.0,
                linestyle="--", marker="s", markerfacecolor="none",
                markeredgecolor="#D62728", markersize=5, label=share_label)
        a2.set_ylabel("占比（%）")
        a2.set_xlabel("时间（年）")
        a2.grid(axis="y", linestyle="--", linewidth=0.5, color="#BFBFBF")
        for ax in (a1, a2):
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
        ax1, ax2 = a1, None
    else:
        # merged / ref：一张双轴图
        ax2 = ax1.twinx()
        if style == "ref":
            l2, = ax2.plot(share_s.index, share_s.values, color="#D62728",
                           linewidth=1.0, linestyle="--", marker="^", markersize=6,
                           markerfacecolor="none", markeredgecolor="#D62728",
                           markeredgewidth=1.0, label=share_label + "（右轴）")
        else:
            l2, = ax2.plot(share_s.index, share_s.values, color="#D62728",
                           linewidth=1.0, linestyle="--", marker="s", markersize=6,
                           markerfacecolor="none", markeredgecolor="#D62728",
                           markeredgewidth=1.0, label=share_label + "（右轴）")
        ax2.set_ylabel("%s（%s）" % (share_label, share_unit))
        ax2.set_ylim(0, 100)
        for s in ax2.spines.values():
            s.set_visible(False)
        ax1.spines["top"].set_visible(False)
        ax1.spines["right"].set_visible(False)
        ax1.legend(handles=[l1, l2], frameon=False, loc="upper left")

    ax1.set_xticks(years)
    ax1.set_xlim(min(years) - 0.5, max(years) + 0.5)

    fig.subplots_adjust(bottom=0.24, top=0.93)
    fig.text(0.5, 0.145, title, ha="center", va="top", fontsize=cfg.FONT_SIZE)
    fig.text(0.06, 0.09, source, ha="left", va="top", fontsize=cfg.FONT_SIZE)

    out_png = os.path.join(cfg.OUTPUT_FIG, out_prefix + ".png")
    out_pdf = os.path.join(cfg.OUTPUT_FIG, out_prefix + ".pdf")
    fig.savefig(out_pdf, bbox_inches="tight", facecolor="white")
    fig.savefig(out_png, dpi=cfg.DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out_png, out_pdf


if __name__ == "__main__":
    # 演示：用仓库自带样例数据
    import pandas as pd
    p = os.path.join(CFG.DATA_RAW, "..", "..", "examples", "demo_trend_data.csv")
    df = pd.read_csv(p, encoding="utf-8-sig")
    m, s = yearly_summary(df, "value", "year")
    paths = plot_trend(m, s, "图 3-1 演示变量时间趋势",
                       "数据来源：工具包演示数据。", "demo_trend", style="merged")
    print("saved:", paths)
