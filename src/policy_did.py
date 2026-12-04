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
    从"城市名单"生成完整的"省份×城市×年份" DID 面板。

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


def load_list_and_build(list_path=None, years=range(2000, 2026), cfg=CFG):
    """便捷入口：从整理版 xlsx 名单构建 DID 面板。"""
    import os
    list_path = list_path or os.path.join(cfg.DATA_RAW, cfg.POLICY_LIST)
    lst = pd.read_excel(list_path)
    return build_did_panel_from_list(lst, years, cfg=cfg)


if __name__ == "__main__":
    panel = load_list_and_build()
    print("生成城市-年份 DID 面板:", panel.shape)
    print(panel[[CFG.VAR_TREAT, CFG.VAR_POST, CFG.VAR_DID]].sum())
