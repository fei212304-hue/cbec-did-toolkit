# -*- coding: utf-8 -*-
"""
diagnose.py —— 功能 5：被解释变量口径诊断
=====================================================================
【为什么需要这个模块】
财务比率（管理费用率、资产周转率、其他应收款占比等）常因分母过小而出现极端值。
常见做法是 1%/99% 缩尾，但在 DID 里这可能是**灾难性**的：

    若政策的真实效应集中在右尾（少数高值企业被推得更高），
    缩尾会把右尾压平，效应被抹掉 → 得到"政策无效应"的假阴性。

本模块的真实案例（跨境电商综试区 × 管理费用率）：

    口径                coef        p
    原始值              0.0986     0.078
    1%/99% 缩尾         0.0459     0.055
    剔除 >1 后缩尾      0.0018     0.606   ← 缩尾把效应抹没了
    剔除 >1（不缩尾）   0.0042     0.089
    分位秩              0.0129     0.029

同一份数据、同一个模型，结论从"显著"到"完全不显著"来回跳。
所以**先诊断口径，再谈结果**，否则后面所有异质性分析都建在流沙上。

核心函数：
    dv_stats(s, upper)                 -> 描述统计 + 异常值规模
    build_variants(s, cfg, upper)      -> 生成多种口径的 Y
    sensitivity_table(df, ...)         -> 每种口径跑一遍基准回归，输出对比表
    run_full(df, ...)                  -> 一步到位：诊断 + 出表 + 出报告

【怎么读结果】
    - 各口径系数**同号且量级接近** → 结论稳健，选最好解释的口径做正文。
    - 某口径系数骤降/翻转       → 该口径不适合做主表，须在稳健性里交代。
    - 全部不显著但分位秩显著     → 效应存在于分布位置而非绝对水平，
                                    正文应说明这是"相对排名"效应。
"""
import os
import warnings
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
import statsmodels.api as sm
from linearmodels.panel import PanelOLS

try:                       # 标准包导入：import src.diagnose
    from .config import CFG, resolve_year_col
except ImportError:        # 扁平导入
    from config import CFG, resolve_year_col


# =====================================================================
# 1. 描述统计
# =====================================================================
def dv_stats(s, upper=None):
    """
    被解释变量的分布画像，重点看极端值有多严重。

    返回 dict：
        n / missing / mean / median / std / p1 / p5 / p25 / p50 / p75 / p95 / p99 / max
        mean_over_median : 均值 / 中位数，>2 说明右偏严重
        n_gt_upper       : 超过上界阈值的行数（upper=None 时为 0）
        pct_gt_upper     : 占比（%）
        max_ratio        : 最大值 / p99，>5 说明尾部有离群点
    """
    x = pd.to_numeric(s, errors="coerce")
    q = x.quantile([.01, .05, .25, .5, .75, .95, .99])
    med = float(q.loc[.5]) if pd.notna(q.loc[.5]) else float("nan")
    p99 = float(q.loc[.99]) if pd.notna(q.loc[.99]) else float("nan")
    n_gt = int((x > upper).sum()) if upper is not None else 0
    return {
        "n": int(x.notna().sum()),
        "missing": int(x.isna().sum()),
        "mean": float(x.mean()),
        "median": med,
        "std": float(x.std()),
        "p1": float(q.loc[.01]), "p5": float(q.loc[.05]),
        "p25": float(q.loc[.25]), "p50": med,
        "p75": float(q.loc[.75]), "p95": float(q.loc[.95]),
        "p99": p99,
        "max": float(x.max()),
        "mean_over_median": (float(x.mean()) / med) if med not in (0, np.nan) and pd.notna(med) else float("nan"),
        "n_gt_upper": n_gt,
        "pct_gt_upper": (n_gt / len(x) * 100) if len(x) else 0.0,
        "max_ratio": (float(x.max()) / p99) if p99 not in (0, np.nan) and pd.notna(p99) else float("nan"),
    }


# =====================================================================
# 2. 生成多种口径
# =====================================================================
def build_variants(s, cfg=CFG, upper=None):
    """
    为一个被解释变量生成多种处理口径，返回 {口径名: Series}（索引与原数据对齐）。

    口径清单
    --------
    raw            原始值
    drop_outlier   剔除 > upper 的观测（upper=None 时跳过）
    winsor_1_99    1%/99% 缩尾
    winsor_5_95    5%/95% 缩尾
    drop_then_win  先剔除再 1%/99% 缩尾（最干净）
    log            双对数式 ln(1+x)，缓解右偏
    rank_pct       分位秩（0–1），对极端值完全免疫
    """
    upper = cfg.DV_UPPER_BOUND if upper is None else upper
    x = pd.to_numeric(s, errors="coerce")
    out = {"raw": x}

    if upper is not None:
        dropped = x.where(x <= upper)
        out["drop_outlier"] = dropped
    else:
        dropped = x

    lo, hi = cfg.DV_WINSOR
    out["winsor_1_99"] = x.clip(x.quantile(lo), x.quantile(hi))

    lo2, hi2 = cfg.DV_WINSOR_ALT
    out["winsor_5_95"] = x.clip(x.quantile(lo2), x.quantile(hi2))

    if upper is not None:
        d = dropped
        out["drop_then_win"] = d.clip(d.quantile(lo), d.quantile(hi))

    if (x.dropna() >= 0).all():
        out["log"] = np.log1p(x)

    if cfg.DV_RANK_PCT:
        out["rank_pct"] = x.rank(pct=True)

    return out


# =====================================================================
# 3. 单一口径的基准回归
# =====================================================================
def baseline_fit(df, y, ctrl=None, cfg=CFG, unit_col=None, year_col=None,
                 did_col=None):
    """
    双向固定效应基准回归（企业 FE + 年份 FE，企业层面聚类）。

    返回 dict：coef / se / t / p / stars / nobs / nfirm / r2 / ok / msg
    """
    ctrl = list(ctrl) if ctrl is not None else list(cfg.DEFAULT_CTRL)
    unit_col = unit_col or cfg.UNIT_VAR
    did_col = did_col or cfg.VAR_DID
    year_col = resolve_year_col(df, year_col)
    ctrl = [c for c in ctrl if c in df.columns and c != y]

    need = [unit_col, year_col, y, did_col] + ctrl
    d = df[need].dropna(subset=[y, did_col] + ctrl).copy()
    if len(d) < 50 or d[unit_col].nunique() < 10:
        return {"ok": False, "msg": "样本不足", "nobs": len(d)}

    d = d.rename(columns={year_col: "year"}) if year_col != "year" else d
    d["year"] = pd.to_numeric(d["year"], errors="coerce")
    d = d.dropna(subset=["year"]).set_index([unit_col, "year"])

    X = sm.add_constant(d[[did_col] + ctrl], has_constant="add")
    try:
        res = PanelOLS(d[y], X, entity_effects=True, time_effects=True,
                       drop_absorbed=True).fit(cov_type="clustered", cluster_entity=True)
    except Exception as e:                       # 完全共线 / 奇异矩阵等
        return {"ok": False, "msg": str(e)[:80], "nobs": int(len(d))}

    b = float(res.params[did_col])
    se = float(res.std_errors[did_col])
    p = float(res.pvalues[did_col])
    return {
        "ok": True, "msg": "", "coef": b, "se": se, "p": p,
        "t": b / se if se else float("nan"),
        "stars": stars(p),
        "nobs": int(res.nobs),
        "nfirm": int(d.index.get_level_values(0).nunique()),
        "r2": float(res.rsquared),
        "res": res,
    }


def stars(p):
    return "***" if p < .01 else "**" if p < .05 else "*" if p < .1 else ""


# =====================================================================
# 4b. 按诊断建议生成干净的被解释变量
# =====================================================================
def attach_clean_dv(df, dep_var=None, variant="drop_then_win", cfg=CFG,
                    new_col=None, upper=None):
    """
    把指定口径的 Y 写成新列，供后续异质性回归直接使用。

    典型用法（先诊断、再挑口径、最后做异质性）：

        tab = sensitivity_table(df, "AgC1_1")
        df2, ycol = attach_clean_dv(df, "AgC1_1", "drop_then_win")
        run_full(df2, dep_var=ycol)

    返回 (df_new, 新列名)。variant 取值见 build_variants()。
    """
    dep = dep_var or cfg.DEFAULT_DEP_VAR
    upper = cfg.DV_UPPER_BOUND if upper is None else upper
    variants = build_variants(df[dep], cfg, upper)
    if variant not in variants:
        raise KeyError("未知口径 %r，可选：%s" % (variant, ", ".join(variants)))
    new_col = new_col or ("%s__%s" % (dep, variant))
    d = df.copy()
    d[new_col] = variants[variant]
    return d, new_col


# =====================================================================
# 4. 敏感性矩阵
# =====================================================================
def sensitivity_table(df, dep_var=None, ctrl=None, cfg=CFG, upper=None,
                      unit_col=None, year_col=None, did_col=None):
    """
    对同一被解释变量的多种口径分别跑基准回归，返回对比 DataFrame。

    列：variant / coef / se / t / p / stars / nobs / nfirm / r2 / verdict
        verdict ∈ {显著, 边缘显著, 不显著}
    """
    dep = dep_var or cfg.DEFAULT_DEP_VAR
    if dep not in df.columns:
        raise KeyError("数据里没有列 %r，请检查 dep_var 或 config.DEFAULT_DEP_VAR" % dep)

    variants = build_variants(df[dep], cfg, upper)
    rows = []
    for name, s in variants.items():
        d = df.copy()
        d["__y_diag__"] = s
        r = baseline_fit(d, "__y_diag__", ctrl, cfg, unit_col, year_col, did_col)
        if not r["ok"]:
            rows.append({"variant": name, "coef": np.nan, "se": np.nan, "t": np.nan,
                         "p": np.nan, "stars": "", "nobs": r.get("nobs", 0),
                         "nfirm": np.nan, "r2": np.nan, "verdict": "回归失败"})
            continue
        v = "显著" if r["p"] < .05 else "边缘显著" if r["p"] < .10 else "不显著"
        rows.append({"variant": name, "coef": r["coef"], "se": r["se"], "t": r["t"],
                     "p": r["p"], "stars": r["stars"], "nobs": r["nobs"],
                     "nfirm": r["nfirm"], "r2": r["r2"], "verdict": v})
    return pd.DataFrame(rows)


def diagnose_verdict(tab, cfg=CFG):
    """
    根据敏感性矩阵给出一句人话结论：这股效应到底稳不稳。

    规则（按优先级）：
        1. 系数符号翻转                  → 高度敏感，不可直接下结论
        2. 最干净口径不显著且系数萎缩过半 → 尾部效应：结论只存在于分布尾部，
                                            主表不能用原始值
        3. 显著口径 ≥ 半数且同号         → 稳健
        4. 仅个别口径显著                → 偏弱
        5. 全部不显著                    → 不成立
    """
    ok = tab.dropna(subset=["coef"])
    if ok.empty:
        return {"level": "无法判断", "text": "所有口径均未能估计出系数。"}

    sig = int((ok["p"] < .10).sum())
    pos = int((ok["coef"] > 0).sum())
    sign_flip = 0 < pos < len(ok)

    def _get(name):
        s = ok[ok["variant"] == name]
        return s.iloc[0] if len(s) else None

    base = _get("raw")
    clean = _get("drop_then_win")
    if clean is None and "drop_outlier" in set(ok["variant"]):
        clean = _get("drop_outlier")

    ratio = float("nan")
    if base is not None and clean is not None and abs(float(base["coef"])) > 0:
        ratio = abs(float(clean["coef"])) / abs(float(base["coef"]))
    shrunk = (ratio == ratio) and ratio < 0.5           # 排除 nan
    clean_sig = bool(clean is not None and float(clean["p"]) < .10)

    if sign_flip:
        level = "高度敏感"
        text = ("不同口径下系数符号翻转，效应方向不稳定，不能直接下结论。"
                "先查被解释变量构造或极端值来源，再谈显著性。")
    elif shrunk and not clean_sig:
        level = "尾部效应"
        text = ("最干净的口径（剔除异常值%s）下不显著（p=%.3f），系数仅为原始值的 %.0f%%；"
                "而原始值/尾部口径显著。说明效应只存在于分布尾部，"
                "主表不应直接使用原始值，须改用分位秩或分位数回归，并在文中说明这是「分布位置」效应而非「绝对水平」效应。"
                % ("并缩尾" if clean is not None and clean["variant"] == "drop_then_win" else "",
                   float(clean["p"]) if clean is not None else float("nan"),
                   ratio * 100 if ratio == ratio else float("nan")))
    elif sig >= max(2, len(ok) // 2):
        level = "稳健"
        text = "%d/%d 个口径在 10%% 水平显著且同号，结论相对稳健。" % (sig, len(ok))
        if shrunk:
            text += "但缩尾后系数萎缩超过一半，效应仍偏向分布尾部，建议同时报告分位秩口径。"
    elif sig >= 1:
        level = "偏弱"
        text = ("仅 %d/%d 个口径显著，效应偏弱，建议报告多个口径并说明取舍理由。"
                % (sig, len(ok)))
    else:
        level = "不成立"
        text = "所有口径均不显著，该被解释变量与政策无稳健关系。"

    return {"level": level, "text": text, "ratio_clean_over_raw": ratio}


# =====================================================================
# 5. 一步到位
# =====================================================================
def run_full(df, dep_var=None, ctrl=None, cfg=CFG, upper=None,
             out_prefix=None, unit_col=None, year_col=None, did_col=None):
    """诊断 → 写 CSV / 写报告 → 返回结果 dict。"""
    dep = dep_var or cfg.DEFAULT_DEP_VAR
    out_prefix = out_prefix or ("口径诊断_" + dep)
    upper = cfg.DV_UPPER_BOUND if upper is None else upper
    os.makedirs(cfg.OUTPUT_TABLE, exist_ok=True)

    st = dv_stats(df[dep], upper)
    tab = sensitivity_table(df, dep, ctrl, cfg, upper, unit_col, year_col, did_col)
    verdict = diagnose_verdict(tab, cfg)

    csv_path = os.path.join(cfg.OUTPUT_TABLE, out_prefix + "_敏感性矩阵.csv")
    tab.to_csv(csv_path, index=False, encoding="utf-8-sig")

    rep_path = os.path.join(cfg.OUTPUT_TABLE, out_prefix + "_诊断报告.txt")
    with open(rep_path, "w", encoding="utf-8") as f:
        f.write("被解释变量口径诊断：%s\n" % dep)
        f.write("=" * 62 + "\n\n")
        f.write("【分布画像】\n")
        f.write("  有效观测 %d，缺失 %d\n" % (st["n"], st["missing"]))
        f.write("  均值 %.4f  中位数 %.4f  均值/中位数 = %.2f\n"
                % (st["mean"], st["median"], st["mean_over_median"]))
        f.write("  分位：p1=%.4f p5=%.4f p25=%.4f p50=%.4f p75=%.4f p95=%.4f p99=%.4f\n"
                % (st["p1"], st["p5"], st["p25"], st["p50"], st["p75"], st["p95"], st["p99"]))
        f.write("  最大值 %.4f，最大值/p99 = %.2f\n" % (st["max"], st["max_ratio"]))
        f.write("  超过上界 %.2f 的观测：%d 行（%.2f%%）\n\n"
                % (upper if upper is not None else float("nan"),
                   st["n_gt_upper"], st["pct_gt_upper"]))
        f.write("【敏感性矩阵】\n")
        f.write(tab.round(4).to_string(index=False) + "\n\n")
        f.write("【结论】%s\n" % verdict["level"])
        f.write(verdict["text"] + "\n")

    return {"stats": st, "table": tab, "verdict": verdict,
            "csv": csv_path, "report": rep_path}


if __name__ == "__main__":
    d = pd.read_stata(os.path.join(CFG.DATA_PROCESSED, CFG.FINAL),
                      convert_categoricals=False)
    r = run_full(d)
    print(r["table"].to_string(index=False))
    print("\n结论:", r["verdict"]["level"], "-", r["verdict"]["text"])
