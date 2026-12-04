# -*- coding: utf-8 -*-
"""
event_study.py —— 功能 4：事件研究回归 + 平行趋势检验图
=====================================================================
做两件事：
    1. 事件研究回归：Y = Σ β_k · 1[相对政策年份=k] + 控制变量 + 企业FE + 年份FE
       标准误聚类到企业层面，得到每期政策效应 β_k 及 95% 置信区间。
    2. 按参考图格式画平行趋势图：四边框、实心圆点+误差棒、x=0 虚线、y=0 实线。

核心函数：
    event_study_regression(df, dep_var, ctrl, cfg) -> (系数DataFrame, 回归结果, 样本量)
    plot_parallel_trend(points, title, source, out_prefix, cfg) -> 保存 png/pdf
    run_full(df, ...)  -> 一步到位：回归 + 画图 + 存系数表

【论文写作提示】
    政策前各期 β_k 若不显著异于 0（置信区间跨过水平线）→ 平行趋势未被否定。
    更严谨的做法是报告政策前系数**联合检验**（pre_trend_test 的 Wald χ² 检验）：
    p ≥ 0.05 才可说"不能拒绝平行趋势"，不能只靠肉眼看置信区间。
    政策后 β_k 若显著（置信区间整体在水平线上方）→ 政策有正向效应。
"""
import os
import warnings
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
import statsmodels.api as sm
from linearmodels.panel import PanelOLS
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

try:                       # 标准包导入：import src.event_study
    from .config import CFG
except ImportError:        # 扁平导入
    from config import CFG


def _event_dummies(df, rel, cfg):
    """生成事件时间虚拟变量，返回 (虚拟变量列名列表, 相对年份列表)。"""
    cols = []
    rels = list(range(cfg.EVENT_MIN, cfg.EVENT_MAX + 1))
    for k in rels:
        if k == cfg.EVENT_BASE:
            continue
        name = ("D_m%d" % abs(k)) if k < 0 else ("D_p%d" % k)
        df[name] = ((rel == k) & rel.notna()).astype(float)
        cols.append((k, name))
    return cols, rels


def event_study_regression(df, dep_var=None, ctrl=None, cfg=CFG,
                           year_col="年份", policy_year_col=None):
    """
    事件研究回归。

    参数
    ----
    df             : 分析用面板，含 个体代码/年份/被解释变量/政策年份/控制变量
    dep_var        : 被解释变量名（默认 cfg.DEFAULT_DEP_VAR）
    ctrl           : 控制变量列表（默认 cfg.DEFAULT_CTRL）
    year_col       : 年份列名
    policy_year_col: 政策年份列名（默认 cfg.KEY_POLICY_YR 或"设立年份"）

    返回
    ----
    (points, res, n)
        points : DataFrame[rel, coef, lo, hi]，基准期系数为 0
        res    : linearmodels 回归结果对象
        n      : 回归样本量
    """
    dep_var = dep_var or cfg.DEFAULT_DEP_VAR
    ctrl = list(ctrl) if ctrl is not None else list(cfg.DEFAULT_CTRL)
    py_col = policy_year_col or ("设立年份" if "设立年份" in df.columns else cfg.KEY_POLICY_YR)

    d = df.copy()
    d = d.rename(columns={year_col: "year"}) if year_col != "year" else d
    d[py_col] = pd.to_numeric(d[py_col], errors="coerce")
    d["year"] = pd.to_numeric(d["year"], errors="coerce")
    rel = d["year"] - d[py_col]

    dcols, rels = _event_dummies(d, rel, cfg)
    ctrl = [c for c in ctrl if c in d.columns and c != dep_var]
    need = [cfg.UNIT_VAR, "year", dep_var, py_col] + [c for _, c in dcols] + ctrl
    dd = d[need].dropna(subset=[dep_var] + ctrl).copy()
    dd = dd.set_index([cfg.UNIT_VAR, "year"])

    X = sm.add_constant(dd[[c for _, c in dcols] + ctrl], has_constant="add")
    res = PanelOLS(dd[dep_var], X, entity_effects=True, time_effects=True,
                   drop_absorbed=True).fit(cov_type="clustered", cluster_entity=True)

    ci = res.conf_int()
    rows = []
    for k in rels:
        if k == cfg.EVENT_BASE:
            rows.append((k, 0.0, 0.0, 0.0))
            continue
        c = ("D_m%d" % abs(k)) if k < 0 else ("D_p%d" % k)
        rows.append((k, float(res.params[c]), float(ci.loc[c, "lower"]), float(ci.loc[c, "upper"])))
    points = pd.DataFrame(rows, columns=["rel", "coef", "lo", "hi"])
    return points, res, int(res.nobs)


def pre_trend_test(res, cfg=CFG):
    """
    对政策前各期系数做**联合显著性检验**（Wald χ² 检验，大样本下等价 F 检验）。

    H0：所有政策前系数同时为 0（即平行趋势成立）。
    p ≥ alpha  → 不能拒绝 H0，可写"平行趋势假设未被否定"。
    p < alpha  → 拒绝 H0，平行趋势存疑，需换设定/加 covariates。

    注意：linearmodels 没有 f_test，其 wald_test 返回的是 χ²(q) 统计量，
    论文里应写"Wald χ² 检验"，不要误标成 F 值。

    参数
    ----
    res : event_study_regression 返回的 linearmodels 回归结果

    返回
    ----
    dict：n_pre（检验期数）、chi2、df、p、alpha、conclusion
    """
    names = list(res.params.index)
    # 基准期是 -1（不进回归），政策前是 D_m2、D_m3 ...
    pre_cols = [c for c in names
                if c.startswith("D_m") and c[3:].isdigit()
                and int(c[3:]) > abs(cfg.EVENT_BASE)]
    if not pre_cols:
        return {"n_pre": 0, "chi2": float("nan"), "df": 0, "p": float("nan"),
                "alpha": cfg.PRETEST_ALPHA, "conclusion": "无政策前期，无法检验"}
    R = np.zeros((len(pre_cols), len(names)))
    for i, c in enumerate(pre_cols):
        R[i, names.index(c)] = 1.0
    wt = res.wald_test(R)                  # 返回 chi2(q)，不是 F
    stat = float(np.asarray(wt.stat).ravel()[0])
    pval = float(np.asarray(wt.pval).ravel()[0])
    ok = (pval >= cfg.PRETEST_ALPHA)
    return {
        "n_pre": len(pre_cols),
        "chi2": stat,
        "df": len(pre_cols),
        "p": pval,
        "alpha": cfg.PRETEST_ALPHA,
        "conclusion": ("不能拒绝“政策前系数联合为0”，平行趋势假设未被否定"
                       if ok else "拒绝“政策前系数联合为0”，平行趋势假设存疑"),
    }


def plot_parallel_trend(points, title, source, out_prefix, cfg=CFG,
                        xlabel="政策前后", ylabel="政策效应"):
    """按参考图格式画平行趋势图，保存 PNG(300dpi) 与 PDF(矢量)。返回路径。"""
    os.makedirs(cfg.OUTPUT_FIG, exist_ok=True)
    plt.rcParams["font.family"] = [cfg.FONT_EN, cfg.FONT_CN]
    plt.rcParams["font.size"] = cfg.FONT_SIZE
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["xtick.direction"] = "in"
    plt.rcParams["ytick.direction"] = "in"

    fig, ax = plt.subplots(figsize=cfg.FIGSIZE)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")
    ax.axhline(0, color="black", linewidth=0.8, linestyle="-", zorder=1)
    ax.axvline(0, color="black", linewidth=0.8, linestyle="--", zorder=1)

    x = points["rel"].values
    y = points["coef"].values
    err = np.vstack([y - points["lo"].values, points["hi"].values - y])
    ax.errorbar(x, y, yerr=err, fmt="o", color="#404040", ecolor="#404040",
                elinewidth=0.8, capsize=2.8, capthick=0.8, markersize=5,
                markerfacecolor="#404040", markeredgecolor="#404040", zorder=3)

    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_xticks(range(cfg.EVENT_MIN, cfg.EVENT_MAX + 1))
    ax.set_xlim(cfg.EVENT_MIN - 0.6, cfg.EVENT_MAX + 0.6)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=6))
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(True)
        s.set_color("black")
        s.set_linewidth(0.8)

    fig.subplots_adjust(bottom=0.30, top=0.96, left=0.14, right=0.97)
    fig.text(0.5, 0.185, title, ha="center", va="top", fontsize=cfg.FONT_SIZE)
    fig.text(0.05, 0.115, source, ha="left", va="top", fontsize=9)

    out_png = os.path.join(cfg.OUTPUT_FIG, out_prefix + ".png")
    out_pdf = os.path.join(cfg.OUTPUT_FIG, out_prefix + ".pdf")
    fig.savefig(out_png, dpi=cfg.DPI, bbox_inches="tight", facecolor="white")
    fig.savefig(out_pdf, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out_png, out_pdf


def run_full(df, dep_var=None, ctrl=None, title=None, source=None,
             out_prefix=None, cfg=CFG, **kw):
    """一步到位：回归 → 画图 → 存系数表。"""
    dep_var = dep_var or cfg.DEFAULT_DEP_VAR
    out_prefix = out_prefix or ("平行趋势_" + dep_var)
    title = title or ("图 2 " + dep_var + " 平行趋势检验")
    source = source or ("说明：圆点为政策效应系数，竖线为95%置信区间；"
                        "竖虚线为政策时点，水平线为零效应线。")

    points, res, n = event_study_regression(df, dep_var, ctrl, cfg, **kw)
    pretest = pre_trend_test(res, cfg)
    os.makedirs(cfg.OUTPUT_TABLE, exist_ok=True)
    points.to_csv(os.path.join(cfg.OUTPUT_TABLE, out_prefix + "_系数表.csv"),
                  index=False, encoding="utf-8-sig")

    # 平行趋势联合检验报告：论文里应引用这里的 F 值与 p 值
    rep_path = os.path.join(cfg.OUTPUT_TABLE, out_prefix + "_平行趋势检验.txt")
    with open(rep_path, "w", encoding="utf-8") as f:
        f.write("政策前系数联合检验（H0: 政策前各期系数同时为 0）\n")
        f.write("=" * 55 + "\n")
        f.write("检验类型 : Wald chi2 联合检验（大样本下等价 F 检验）\n")
        f.write("检验期数 : %d（自由度 df=%d）\n" % (pretest["n_pre"], pretest["df"]))
        f.write("chi2 值  : %.4f\n" % pretest["chi2"])
        f.write("p 值     : %.4f\n" % pretest["p"])
        f.write("显著性水平: %.2f\n" % pretest["alpha"])
        f.write("结论     : %s\n" % pretest["conclusion"])
        f.write("\n回归样本量 N = %d；被解释变量 = %s\n" % (n, dep_var))

    png, pdf = plot_parallel_trend(points, title, source, out_prefix, cfg)
    return {"points": points, "n": n, "pretest": pretest,
            "png": png, "pdf": pdf, "res": res, "report": rep_path}


if __name__ == "__main__":
    import os
    d = pd.read_stata(os.path.join(CFG.DATA_PROCESSED, CFG.FINAL),
                      convert_categoricals=False)
    r = run_full(d)
    print("样本量:", r["n"])
    print(r["points"].to_string(index=False))
