# -*- coding: utf-8 -*-
"""
config.py —— 全局配置中心
=====================================================================
整个工具包的所有"可变部分"都集中在这里。换一份数据、换一个被解释变量、
换一个输出目录，只需要改本文件，不用动任何一个功能模块的源码。

用法：
    from config import CFG
    print(CFG.DATA_RAW)          # 原始数据目录
    print(CFG.DEFAULT_DEP_VAR)   # 默认被解释变量
"""
import os

# 仓库根目录（本文件在 src/ 下，往上退一级就是根）
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Config:
    # ---------- 路径 ----------
    DATA_RAW      = os.path.join(ROOT, "data", "raw")
    DATA_PROCESSED= os.path.join(ROOT, "data", "processed")
    OUTPUT_FIG    = os.path.join(ROOT, "output", "figures")
    OUTPUT_TABLE  = os.path.join(ROOT, "output", "tables")

    # ---------- 文件名 ----------
    FIN_RAW       = "listed_firm_financial_raw.dta"       # 上市公司财务（原始）
    POLICY_RAW    = "cbec_city_policy_raw.dta"            # 综试区城市政策（原始）
    POLICY_LIST   = "cbec_approved_cities_cleaned.xlsx"   # 整理版城市名单
    MERGED        = "firm_financial_merged_policy.dta"    # 合并后（财务+政策）
    POLICY_DID    = "policy_did_city_year.dta"            # 城市-年份 DID 面板
    FINAL         = "firm_financial_with_did.dta"         # 最终分析数据

    # ---------- 合并键（财务表 ←→ 政策表） ----------
    # 注意：财务表用"省份/所属城市/year"，政策表用"所属省份/城市/年份"，
    #       功能函数内部会自动 rename 统一，这里只需声明两侧的真实列名。
    KEY_PROV_FIN  = "省份"
    KEY_CITY_FIN  = "所属城市"
    KEY_YEAR_FIN  = "year"
    KEY_PROV_POL  = "所属省份"
    KEY_CITY_POL  = "城市"
    KEY_YEAR_POL  = "年份"
    KEY_POLICY_YR = "设定政策年份"     # 政策表中该城市的获批年份

    # ---------- DID 变量名 ----------
    VAR_TREAT     = "Treat_CBEC"
    VAR_POST      = "Post_CBEC"
    VAR_DID       = "DID_CBEC"

    # ---------- 实证配置 ----------
    DEFAULT_DEP_VAR = "AgC1_1"   # 默认被解释变量：第一类代理成本-管理费用率
                                  # 说明：数据中无"出口规模"真实字段，此处用形态最接近的代理变量。
                                  # 拿到出口数据后改这一行即可。
    DEFAULT_CTRL    = ["Lev", "ROA", "Growth", "TobinQ", "ListAge",
                       "Cashflow", "Top1", "Indep", "FirmAge", "Board"]
    UNIT_VAR        = "stkcd"    # 聚类与个体固定效应的单位（企业代码）
    EVENT_MIN       = -8         # 事件研究窗口起点
    EVENT_MAX       = 5          # 事件研究窗口终点
    EVENT_BASE      = -1         # 基准期（系数归一化为 0）

    # ---------- 数据卫生 ----------
    # 数据供应商在财务表里打了水印列，公开版本一律剔除；
    # 读入任何来源的 dta 时也会自动 drop 掉同名列，防止回灌。
    WATERMARK_COLS = ["知行数据分析", "淘宝知行数据分析"]

    # ---------- 检验配置 ----------
    PRETEST_ALPHA = 0.05   # 政策前系数联合检验（Wald/F）的显著性水平

    # ---------- 出图配置 ----------
    FONT_CN         = "SimSun"          # 中文：宋体（五号 = 10.5pt）
    FONT_EN         = "Times New Roman" # 数字/英文：Times New Roman
    FONT_SIZE       = 10.5
    DPI             = 300               # 输出分辨率
    FIGSIZE         = (7.0, 4.8)        # 默认图幅（英寸）


CFG = Config()
