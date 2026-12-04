# -*- coding: utf-8 -*-
"""
data_merge.py —— 功能 1：上市公司财务数据 × 综试区政策数据 合并
=====================================================================
把"公司×年份"的财务面板，和"城市×年份"的政策面板按
省份 + 城市 + 年份 做 m:1（多对一）合并，把城市级政策变量贴到企业上。

核心函数：
    merge_firm_policy(fin_df, policy_df, cfg) -> (合并后DataFrame, 报告dict)

设计要点：
    - 财务表无"城市代码"，只能用 省份+城市+年份 字符串匹配（不能用代码）。
    - 两侧键名不同（省份/所属城市/year vs 所属省份/城市/年份），内部自动统一。
    - 返回 _merge 标记，未匹配样本（县级市/境外）可筛出。
"""
import pandas as pd

try:                       # 标准包导入：import src.data_merge
    from .config import CFG
except ImportError:        # 扁平导入：sys.path.insert(0,"src") 后 from data_merge import ...
    from config import CFG


def strip_watermark(df, cfg=CFG):
    """剔除数据供应商打的水印列（_public 版本不应带这些列）。"""
    cols = [c for c in cfg.WATERMARK_COLS if c in df.columns]
    return df.drop(columns=cols) if cols else df


def _normalize_keys(df, prov, city, year, cfg=CFG):
    """把某张表的三个键统一改名为 省份/城市/年份，并返回副本。"""
    d = df.copy()
    rename = {}
    if prov != "省份":
        rename[prov] = "省份"
    if city != "城市":
        rename[city] = "城市"
    if year != "年份":
        rename[year] = "年份"
    if rename:
        d = d.rename(columns=rename)
    return d


def merge_firm_policy(fin_df, policy_df, cfg=CFG, keep_cols=None):
    """
    合并财务面板与政策面板。

    参数
    ----
    fin_df    : 上市公司财务面板（公司×年份），含 省份/所属城市/year
    policy_df : 综试区政策面板（城市×年份），含 所属省份/城市/年份/设定政策年份
    cfg       : 配置对象，见 config.py
    keep_cols : 只保留政策表的这些列（None = 全保留）

    返回
    ----
    (merged_df, report)
        merged_df : 合并后的 DataFrame，含 _merge_policy 列
                    （1=仅财务表, 2=仅政策表, 3=匹配成功）
        report    : dict，含匹配率等诊断信息
    """
    fin = strip_watermark(fin_df, cfg)
    pol = strip_watermark(policy_df, cfg)
    fin = _normalize_keys(fin, cfg.KEY_PROV_FIN, cfg.KEY_CITY_FIN, cfg.KEY_YEAR_FIN, cfg)
    pol = _normalize_keys(pol, cfg.KEY_PROV_POL, cfg.KEY_CITY_POL, cfg.KEY_YEAR_POL, cfg)

    keys = ["省份", "城市", "年份"]

    # 政策表键必须唯一，否则 m:1 会炸（一对多）
    dup = int(pol.duplicated(subset=keys).sum())
    if dup > 0:
        pol = pol.drop_duplicates(subset=keys, keep="first")

    if keep_cols is not None:
        cols = [c for c in keep_cols if c in pol.columns]
        pol = pol[list(set(keys) | set(cols))]

    # 数值类型统一，避免 str/int 键对不上
    for c in [cfg.KEY_YEAR_FIN, cfg.KEY_YEAR_POL]:
        if c in fin.columns:
            fin[c] = pd.to_numeric(fin[c], errors="coerce")
        if c in pol.columns:
            pol[c] = pd.to_numeric(pol[c], errors="coerce")
    fin["年份"] = pd.to_numeric(fin["年份"], errors="coerce")
    pol["年份"] = pd.to_numeric(pol["年份"], errors="coerce")

    merged = fin.merge(pol, on=keys, how="left", indicator="_merge_policy")
    merged["_merge_policy"] = merged["_merge_policy"].map(
        {"left_only": 1, "right_only": 2, "both": 3}
    ).astype("int8")

    matched = int((merged["_merge_policy"] == 3).sum())
    report = {
        "财务行数": len(fin),
        "政策行数": len(pol),
        "政策表重复键已删": dup,
        "匹配成功": matched,
        "未匹配": len(merged) - matched,
        "匹配率": round(matched / len(merged) * 100, 2) if len(merged) else 0.0,
    }
    return merged, report


def load_and_merge(fin_path=None, policy_path=None, cfg=CFG):
    """便捷入口：从文件路径读取并合并。"""
    import os
    fin_path = fin_path or os.path.join(cfg.DATA_RAW, cfg.FIN_RAW)
    policy_path = policy_path or os.path.join(cfg.DATA_RAW, cfg.POLICY_RAW)
    fin = pd.read_stata(fin_path, convert_categoricals=False)
    pol = pd.read_stata(policy_path, convert_categoricals=False)
    return merge_firm_policy(fin, pol, cfg)


if __name__ == "__main__":
    merged, rep = load_and_merge()
    for k, v in rep.items():
        print("%s: %s" % (k, v))
