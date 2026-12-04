# -*- coding: utf-8 -*-
"""
policy_did.py —— 功能 2：从"城市获批年份"构建 DID 政策虚拟变量
=====================================================================
给定"城市 × 年份"面板和每个城市的获批年份，生成三个标准 DID 变量：
    Treat = 1  该城市在名单里（实验组）
    Post  = 1  当前年份 ≥ 该城市获批年份
    DID   = Treat × Post

也支持直接从整理版 xlsx 名单生成"城市×年×DID"面板（联网核实的八批名单）。

核心函数：
    build_did_from_city_year(panel, policy_year_col, cfg) -> DataFrame
    build_did_panel_from_list(list_df, years, cfg)        -> DataFrame
"""
import pandas as pd
import numpy as np

try:                       # 标准包导入：import src.policy_did
    from .config import CFG
except ImportError:        # 扁平导入
    from config import CFG


def build_did_from_city_year(panel, policy_year_col=None, cfg=CFG):
    """
    输入"城市×年份"面板（每行有该城市的获批年份），加三列 DID 变量。

    参数
    ----
    panel           : DataFrame，至少含 年份 和 获批年份列
    policy_year_col : 获批年份列名（默认取 cfg.KEY_POLICY_YR）
    """
    d = panel.copy()
    py_col = policy_year_col or cfg.KEY_POLICY_YR
    year_col = "年份" if "年份" in d.columns else cfg.KEY_YEAR_POL

    d[py_col] = pd.to_numeric(d[py_col], errors="coerce")
    d[year_col] = pd.to_numeric(d[year_col], errors="coerce")

    treat = d[py_col].notna().astype("int8")
    post = ((d[year_col] >= d[py_col]) & d[py_col].notna()).astype("int8")
    d[cfg.VAR_TREAT] = treat
    d[cfg.VAR_POST] = post
    d[cfg.VAR_DID] = (treat * post).astype("int8")
    return d


def build_did_panel_from_list(list_df, years, year_col=None,
                              city_col="城市", prov_col="所属省份",
                              year_approved_col="设立年份", cfg=CFG):
    """
    ⚠️ 注意：这里只有名单上的获批城市，生成的面板**全部 Treat=1，没有控制组**，
    只能用于展示政策城市自身的时间形态，**不能用于 DID 回归**。
    要做 DID 请用 build_did_panel_from_policy()（含未获批的对照城市）。

    参数
    ----
    list_df           : 整理版名单，每行一个城市，含 所属省份/城市/设立年份
    years             : 要展开的年份列表，如 range(2000, 2026)
    year_approved_col : 名单里"获批年份"的列名
    """
    import itertools
    cities = list_df[[prov_col, city_col, year_approved_col]].dropna(
        subset=[city_col, year_approved_col]).copy()
    cities[year_approved_col] = cities[year_approved_col].astype(int)

    rows = []
    for _, r in cities.iterrows():
        for y in years:
            rows.append((r[prov_col], r[city_col], y, r[year_approved_col]))
    panel = pd.DataFrame(rows, columns=[prov_col, city_col, "年份", cfg.KEY_POLICY_YR])
    return build_did_from_city_year(panel, cfg.KEY_POLICY_YR, cfg)


def build_did_panel_from_policy(policy_df, cfg=CFG):
    """
    从**政策原始面板**（含未获批城市）构建可用于 DID 回归的城市-年份面板。

    政策表覆盖 315 个地级市：182 个获批城市（Treat=1）+ 133 个从未获批的
    对照城市（Treat=0）。这是 DID 所需的实验组/控制组结构。

    参数
    ----
    policy_df : DataFrame，含 年份/所属省份/城市/城市代码/设定政策年份
                （也兼容列名"政策年份"或"设立年份"）

    返回
    ----
    DataFrame[年份, 所属省份, 城市, 城市代码, 政策年份, Treat_CBEC, Post_CBEC, DID_CBEC]
    """
    import os
    d = policy_df.copy()
    for c in list(getattr(cfg, "WATERMARK_COLS", [])):   # 防御性去水印
        if c in d.columns:
            d = d.drop(columns=[c])

    py_col = cfg.KEY_POLICY_YR
    if py_col not in d.columns:
        for cand in ("政策年份", "设立年份"):
            if cand in d.columns:
                d = d.rename(columns={cand: py_col})
                break
        else:
            raise KeyError("政策表里找不到获批年份列（%s / 政策年份 / 设立年份）" % py_col)

    d = build_did_from_city_year(d, py_col, cfg)
    d = d.rename(columns={py_col: "政策年份"})
    keep = ["年份", "所属省份", "城市", "城市代码", "政策年份",
            cfg.VAR_TREAT, cfg.VAR_POST, cfg.VAR_DID]
    keep = [c for c in keep if c in d.columns]
    return d[keep].sort_values(["所属省份", "城市", "年份"]).reset_index(drop=True)


def load_list_and_build(list_path=None, years=range(2000, 2026), cfg=CFG,
                        source="policy"):
    """
    便捷入口：构建 DID 面板。

    source="policy"（默认）：从政策原始表读取 315 城 → **含控制组，可用于 DID 回归**。
    source="list"          ：从 182 城名单展开 → 全部 Treat=1，仅供展示，勿用于回归。
    """
    import os
    if source == "policy":
        pol_path = os.path.join(cfg.DATA_RAW, cfg.POLICY_RAW)
        pol = pd.read_stata(pol_path, convert_categoricals=False)
        return build_did_panel_from_policy(pol, cfg)
    if source != "list":
        raise ValueError("source 只能是 'policy' 或 'list'，收到：%r" % source)
    list_path = list_path or os.path.join(cfg.DATA_RAW, cfg.POLICY_LIST)
    lst = pd.read_excel(list_path)
    return build_did_panel_from_list(lst, years, cfg=cfg)


if __name__ == "__main__":
    panel = load_list_and_build()
    print("生成城市-年份 DID 面板:", panel.shape)
    print("实验组城市:", panel.loc[panel[CFG.VAR_TREAT] == 1, "城市"].nunique())
    print("控制组城市:", panel.loc[panel[CFG.VAR_TREAT] == 0, "城市"].nunique())
    print(panel[[CFG.VAR_TREAT, CFG.VAR_POST, CFG.VAR_DID]].sum())
