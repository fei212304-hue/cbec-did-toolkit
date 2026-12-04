# -*- coding: utf-8 -*-
"""
heterogeneity.py —— 功能 6：异质性检验（分组子样本回归 + 组间差异检验）
=====================================================================
【这个模块解决什么问题】
"政策对 A 类企业有效、对 B 类企业无效"——这句话要成立，必须做两件事：

    1. 分组子样本回归：分别在 A、B 两组内估计 DID。
    2. **组间系数差异检验**：检验 β_A = β_B 是否被拒绝。

只做第 1 步、看到"一组显著一组不显著"就宣称存在异质性，是论文里最常见的
统计错误之一：组间差异可能完全不显著，只是分组后样本变小导致检验力下降。

本模块用**交互项模型 + Wald 检验**做第 2 步：

    Y = β₁·(DID×G) + β₂·(DID×(1−G)) + γX + 企业FE + 年份FE
    H₀: β₁ = β₂

两组系数在全样本中联合估计，检验力比分子样本强，标准误也更可靠。

【两个容易踩的坑，模块已内置防护】
坑 1｜分组变量被政策反噬
    用当年的企业规模分组，而规模本身受政策影响 → 分组内生于处理变量。
    解法：连续变量一律用**企业全期均值**分组（时不变），见 make_group()。

坑 2｜分组后不可识别
    如"直辖市 vs 其他"：京津沪渝全在首批名单，组内没有任何从未处理企业，
    且处理时点唯一 → 处理虚拟变量被年份固定效应完全吸收，系数无意义。
    解法：check_identifiable() 会在回归前拦下来并给出原因。

核心函数：
    make_group(df, dim, ...)                  -> 生成 0/1 分组列
    check_identifiable(df, ...)               -> 可识别性诊断
    subsample_regression(df, ...)             -> 单组子样本回归
    interaction_wald(df, ...)                 -> 交互项模型 + Wald 检验
    run_full(df, dims, ...)                   -> 一步到位：全部维度 + 出表
"""
import os
import warnings
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
import statsmodels.api as sm
from linearmodels.panel import PanelOLS

try:
    from .config import CFG, resolve_year_col
except ImportError:
    from config import CFG, resolve_year_col


def stars(p):
    return "***" if p < .01 else "**" if p < .05 else "*" if p < .1 else ""


# =====================================================================
# 1. 构建分组变量
# =====================================================================
def make_group(df, dim, cfg=CFG, unit_col=None):
    """
    按维度声明生成 0/1 分组列（1 = 高组）。

    参数
    ----
    dim : dict，形如
          {"name": "产权性质", "col": "SOE", "hi": "国有企业", "lo": "非国有企业",
           "type": "binary"}
          type ∈ {"binary", "firm_mean_median", "startswith"}

    返回
    ----
    (gcol, df_new)  gcol 为新增列名，df_new 为带该列的副本
    """
    col = dim["col"]
    if col not in df.columns:
        raise KeyError("数据里没有分组变量 %r（维度：%s）" % (col, dim.get("name", "")))
    unit_col = unit_col or cfg.UNIT_VAR
    gcol = "__G_" + col + "__"
    d = df.copy()
    t = dim.get("type", "binary")

    if t == "binary":
        d[gcol] = (pd.to_numeric(d[col], errors="coerce") > 0.5).astype(float)
        d.loc[pd.to_numeric(d[col], errors="coerce").isna(), gcol] = np.nan

    elif t == "firm_mean_median":
        # 用企业全期均值定组：时不变，避免分组被政策影响
        v = pd.to_numeric(d[col], errors="coerce")
        firm_mean = v.groupby(d[unit_col]).transform("mean")
        cut = firm_mean.groupby(d[unit_col]).first().median()
        d[gcol] = (firm_mean > cut).astype(float)
        d.loc[firm_mean.isna(), gcol] = np.nan

    elif t == "startswith":
        token = dim.get("token", "")
        d[gcol] = d[col].astype(str).str.startswith(token).astype(float)

    else:
        raise ValueError("未知分组方式：%r（支持 binary / firm_mean_median / startswith）" % t)

    return gcol, d


# =====================================================================
# 2. 可识别性诊断（本模块最重要的防护）
# =====================================================================
def check_identifiable(df, gcol, g, cfg=CFG, unit_col=None,
                       treat_col=None, policy_year_col=None):
    """
    检查某个分组能否被识别为 DID 子样本。

    判据
    ----
    ① 组内无处理组企业          → 无处理变异，不可估计
    ② 组内无从未处理企业，且处理时点唯一
                                → 处理变量与年份固定效应完全共线，系数被吸收
    ③ 组内企业数少于 HETERO_MIN_FIRM → 样本过小，标注警告（仍可估计）

    返回 dict：ok / warn / reason / n_treat / n_ctrl / n_firm / n_policy_years
    """
    unit_col = unit_col or cfg.UNIT_VAR
    treat_col = treat_col or cfg.VAR_TREAT
    py_col = policy_year_col or ("设立年份" if "设立年份" in df.columns else cfg.KEY_POLICY_YR)

    sub = df[df[gcol] == g].copy()
    n_firm = int(sub[unit_col].nunique())
    if n_firm == 0:
        return {"ok": False, "warn": False, "reason": "该组无观测",
                "n_treat": 0, "n_ctrl": 0, "n_firm": 0, "n_policy_years": 0}

    n_treat = int(sub.loc[sub[treat_col] == 1, unit_col].nunique())
    n_ctrl = int(sub.loc[sub[treat_col] == 0, unit_col].nunique())
    n_py = 0
    if py_col in sub.columns:
        n_py = int(sub.loc[sub[treat_col] == 1, py_col].dropna().nunique())

    if n_treat == 0:
        return {"ok": False, "warn": False,
                "reason": "组内没有处理组企业，无法估计处理效应",
                "n_treat": n_treat, "n_ctrl": n_ctrl, "n_firm": n_firm,
                "n_policy_years": n_py}

    if n_ctrl == 0 and n_py <= 1:
        return {"ok": False, "warn": False,
                "reason": ("组内无从未处理企业，且处理时点唯一 → 处理变量与年份固定效应"
                           "完全共线，系数不可识别（典型例子：直辖市维度）"),
                "n_treat": n_treat, "n_ctrl": n_ctrl, "n_firm": n_firm,
                "n_policy_years": n_py}

    warn = n_firm < cfg.HETERO_MIN_FIRM
    return {"ok": True, "warn": warn,
            "reason": ("组内企业仅 %d 家，低于阈值 %d，估计不稳定"
                       % (n_firm, cfg.HETERO_MIN_FIRM)) if warn else "",
            "n_treat": n_treat, "n_ctrl": n_ctrl, "n_firm": n_firm,
            "n_policy_years": n_py}


# =====================================================================
# 3. 子样本回归
# =====================================================================
def subsample_regression(df, gcol, g, dep_var=None, ctrl=None, cfg=CFG,
                         unit_col=None, year_col=None, did_col=None):
    """
    在指定分组内跑双向固定效应 DID，返回与 diagnose.baseline_fit 同构的 dict。
    """
    ctrl = list(ctrl) if ctrl is not None else list(cfg.DEFAULT_CTRL)
    unit_col = unit_col or cfg.UNIT_VAR
    did_col = did_col or cfg.VAR_DID
    year_col = resolve_year_col(df, year_col)
    ctrl = [c for c in ctrl if c in df.columns and c != dep_var]

    sub = df[df[gcol] == g].copy()
    need = [unit_col, year_col, (dep_var or cfg.DEFAULT_DEP_VAR), did_col] + ctrl
    d = sub[need].dropna().copy()
    if len(d) < 50 or d[unit_col].nunique() < 10:
        return {"ok": False, "msg": "子样本过小", "nobs": len(d), "nfirm": int(d[unit_col].nunique())}

    d = d.rename(columns={year_col: "year"}) if year_col != "year" else d
    d["year"] = pd.to_numeric(d["year"], errors="coerce")
    d = d.dropna(subset=["year"]).set_index([unit_col, "year"])
    y = dep_var or cfg.DEFAULT_DEP_VAR

    X = sm.add_constant(d[[did_col] + ctrl], has_constant="add")
    try:
        res = PanelOLS(d[y], X, entity_effects=True, time_effects=True,
                       drop_absorbed=True).fit(cov_type="clustered", cluster_entity=True)
    except Exception as e:
        return {"ok": False, "msg": str(e)[:80], "nobs": int(len(d)),
                "nfirm": int(d.index.get_level_values(0).nunique())}

    b, se, p = float(res.params[did_col]), float(res.std_errors[did_col]), float(res.pvalues[did_col])
    return {"ok": True, "msg": "", "coef": b, "se": se, "p": p,
            "t": b / se if se else float("nan"), "stars": stars(p),
            "lo": b - 1.96 * se, "hi": b + 1.96 * se,
            "nobs": int(res.nobs),
            "nfirm": int(d.index.get_level_values(0).nunique()),
            "r2": float(res.rsquared), "res": res}


# =====================================================================
# 4. 组间差异检验
# =====================================================================
def interaction_wald(df, gcol, dep_var=None, ctrl=None, cfg=CFG,
                     unit_col=None, year_col=None, did_col=None):
    """
    交互项模型估计两组的 DID 系数，并用 Wald 检验 H0: β_hi = β_lo。

    模型
    ----
        Y = β₁·(DID×G) + β₂·(DID×(1−G)) + γX + 企业FE + 年份FE

    返回 dict：coef_hi / coef_lo / diff / F / p / nobs / conclusion
    """
    ctrl = list(ctrl) if ctrl is not None else list(cfg.DEFAULT_CTRL)
    unit_col = unit_col or cfg.UNIT_VAR
    did_col = did_col or cfg.VAR_DID
    y = dep_var or cfg.DEFAULT_DEP_VAR
    year_col = resolve_year_col(df, year_col)
    ctrl = [c for c in ctrl if c in df.columns and c != y]

    need = [unit_col, year_col, y, did_col, gcol] + ctrl
    d = df[need].dropna().copy()
    d["__DID_H__"] = d[did_col] * d[gcol]
    d["__DID_L__"] = d[did_col] * (1 - d[gcol])
    d = d.rename(columns={year_col: "year"}) if year_col != "year" else d
    d["year"] = pd.to_numeric(d["year"], errors="coerce")
    d = d.dropna(subset=["year"]).set_index([unit_col, "year"])

    X = sm.add_constant(d[["__DID_H__", "__DID_L__"] + ctrl], has_constant="add")
    try:
        res = PanelOLS(d[y], X, entity_effects=True, time_effects=True,
                       drop_absorbed=True).fit(cov_type="clustered", cluster_entity=True)
        wt = res.wald_test(formula="__DID_H__ = __DID_L__")
    except Exception as e:
        return {"ok": False, "msg": str(e)[:100], "nobs": int(len(d))}

    bh = float(res.params["__DID_H__"])
    bl = float(res.params["__DID_L__"])
    stat = float(np.asarray(wt.stat).ravel()[0])
    pval = float(np.asarray(wt.pval).ravel()[0])
    return {"ok": True, "msg": "", "coef_hi": bh, "coef_lo": bl, "diff": bh - bl,
            "F": stat, "p": pval, "nobs": int(res.nobs),
            "stars_hi": stars(float(res.pvalues["__DID_H__"])),
            "stars_lo": stars(float(res.pvalues["__DID_L__"])),
            "conclusion": ("两组系数存在显著差异"
                           if pval < .10 else "两组系数差异不显著，不能宣称存在异质性")}


# =====================================================================
# 5. 一步到位
# =====================================================================
def run_full(df, dims=None, dep_var=None, ctrl=None, cfg=CFG,
             unit_col=None, year_col=None, did_col=None,
             out_prefix=None, verbose=True):
    """
    跑完所有维度的异质性检验。

    返回 dict：
        detail : DataFrame，每个分组一行（系数、se、p、样本量、可识别性）
        diff   : DataFrame，每个维度一行（组间差异 F / p / 结论）
        skipped: list，被判定为不可识别的分组及原因
    """
    dims = dims if dims is not None else cfg.HETERO_DIMS
    y = dep_var or cfg.DEFAULT_DEP_VAR
    year_col = resolve_year_col(df, year_col)
    out_prefix = out_prefix or ("异质性_" + y)

    detail_rows, diff_rows, skipped = [], [], []
    work = df

    for dim in dims:
        try:
            gcol, work = make_group(work, dim, cfg, unit_col)
        except KeyError as e:
            skipped.append({"维度": dim.get("name", dim.get("col")), "原因": str(e)})
            continue

        if verbose:
            print("\n【%s】" % dim.get("name", dim["col"]))

        for g, label in ((1, dim.get("hi", "高组")), (0, dim.get("lo", "低组"))):
            chk = check_identifiable(
                work, gcol, g, cfg, unit_col, None,
                "设立年份" if "设立年份" in work.columns else None)
            if not chk["ok"]:
                skipped.append({"维度": dim.get("name"), "分组": label, "原因": chk["reason"]})
                if verbose:
                    print("  %-10s 跳过：%s" % (label, chk["reason"]))
                detail_rows.append({"维度": dim.get("name"), "分组": label,
                                    "系数": np.nan, "标准误": np.nan, "p值": np.nan,
                                    "显著性": "", "样本量": 0, "企业数": chk["n_firm"],
                                    "从未处理企业": chk["n_ctrl"], "状态": "不可识别"})
                continue

            r = subsample_regression(work, gcol, g, y, ctrl, cfg, unit_col, year_col, did_col)
            if not r["ok"]:
                skipped.append({"维度": dim.get("name"), "分组": label, "原因": r["msg"]})
                detail_rows.append({"维度": dim.get("name"), "分组": label,
                                    "系数": np.nan, "标准误": np.nan, "p值": np.nan,
                                    "显著性": "", "样本量": r.get("nobs", 0),
                                    "企业数": r.get("nfirm", 0),
                                    "从未处理企业": chk["n_ctrl"], "状态": "回归失败"})
                if verbose:
                    print("  %-10s 回归失败：%s" % (label, r["msg"]))
                continue

            status = "警告：" + chk["reason"] if chk["warn"] else "OK"
            detail_rows.append({"维度": dim.get("name"), "分组": label,
                                "系数": r["coef"], "标准误": r["se"], "p值": r["p"],
                                "显著性": r["stars"], "样本量": r["nobs"],
                                "企业数": r["nfirm"], "从未处理企业": chk["n_ctrl"],
                                "状态": status})
            if verbose:
                print("  %-10s DID=%+.5f%s  se=%.5f  p=%.4f  N=%d  企业=%d  [%s]"
                      % (label, r["coef"], r["stars"], r["se"], r["p"],
                         r["nobs"], r["nfirm"], status))

        w = interaction_wald(work, gcol, y, ctrl, cfg, unit_col, year_col, did_col)
        if not w["ok"]:
            diff_rows.append({"维度": dim.get("name"), "高组系数": np.nan,
                              "低组系数": np.nan, "系数差异": np.nan,
                              "F值": np.nan, "p值": np.nan, "结论": "检验失败：" + w["msg"]})
            if verbose:
                print("  >> 组间差异检验失败：%s" % w["msg"])
        else:
            diff_rows.append({"维度": dim.get("name"), "高组系数": w["coef_hi"],
                              "低组系数": w["coef_lo"], "系数差异": w["diff"],
                              "F值": w["F"], "p值": w["p"], "结论": w["conclusion"]})
            if verbose:
                print("  >> 组间差异 %s(%.5f) vs %s(%.5f)：F=%.3f, p=%.4f → %s"
                      % (dim.get("hi"), w["coef_hi"], dim.get("lo"), w["coef_lo"],
                         w["F"], w["p"], w["conclusion"]))

    detail = pd.DataFrame(detail_rows)
    diff = pd.DataFrame(diff_rows)

    os.makedirs(cfg.OUTPUT_TABLE, exist_ok=True)
    detail.to_csv(os.path.join(cfg.OUTPUT_TABLE, out_prefix + "_分组回归.csv"),
                  index=False, encoding="utf-8-sig")
    diff.to_csv(os.path.join(cfg.OUTPUT_TABLE, out_prefix + "_组间差异.csv"),
                index=False, encoding="utf-8-sig")

    return {"detail": detail, "diff": diff, "skipped": skipped, "data": work}


if __name__ == "__main__":
    d = pd.read_stata(os.path.join(CFG.DATA_PROCESSED, CFG.FINAL),
                      convert_categoricals=False)
    r = run_full(d)
    print("\n" + "=" * 60)
    print(r["diff"].to_string(index=False))
    if r["skipped"]:
        print("\n跳过的分组：")
        for s in r["skipped"]:
            print("  ", s)
