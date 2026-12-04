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

    # ---------- 被解释变量口径诊断（功能 5）----------
    # 财务比率常因分母过小而出现极端值。直接缩尾可能抹掉真实效应：
    # 若效应集中在右尾，缩尾会把右尾压平 → 假阴性（实测 p 从 0.078 变 0.606）。
    # 诊断模块会把下列口径全部跑一遍，让结论对口径的敏感度一目了然。
    DV_UPPER_BOUND = 1.0        # 超过该值视为异常（管理费用率 >100% 不成立）；None = 不剔除
    DV_WINSOR      = (0.01, 0.99)
    DV_WINSOR_ALT  = (0.05, 0.95)
    DV_RANK_PCT    = True       # 是否生成分位秩口径（对极端值免疫，但量级不可直接解释）

    # ---------- 异质性检验（功能 6）----------
    # 每个维度声明：名称、分组变量、高低组标签、分组方式
    #   binary            : 0/1 变量，1 为高组
    #   firm_mean_median  : 连续变量，按企业全期均值的中位数二分
    #                       （时不变，避免分组本身被政策影响 → 内生分组）
    #   startswith        : 字符串前缀判断（如行业代码 C 开头 = 制造业）
    HETERO_DIMS = [
        {"name": "产权性质", "col": "SOE",      "hi": "国有企业", "lo": "非国有企业",
         "type": "binary"},
        {"name": "企业规模", "col": "Size",     "hi": "大规模",   "lo": "小规模",
         "type": "firm_mean_median"},
        {"name": "行业属性", "col": "Industry", "hi": "制造业",   "lo": "非制造业",
         "type": "startswith", "token": "C"},
    ]
    HETERO_MIN_FIRM = 30        # 每组最少企业数，低于此值报警
    FOREST_COLORS  = ["#1f4e79", "#a03030", "#2e6b47", "#6a4c93", "#8a6d3b"]

    # ---------- 三线表导出（功能 7）----------
    PAGE_WIDTH_CM  = 15.8       # 版心宽度 = A4(21cm) − 左右边距各 2.6cm，超出会溢出页面
    TABLE_FONT_PT  = 9.5        # 三线表正文字号（中文期刊常用小五）

    # ---------- 检验配置 ----------
    PRETEST_ALPHA = 0.05   # 政策前系数联合检验（Wald/F）的显著性水平

    # ---------- 出图配置 ----------
    FONT_CN         = "SimSun"          # 中文：宋体（五号 = 10.5pt）
    FONT_EN         = "Times New Roman" # 数字/英文：Times New Roman
    FONT_SIZE       = 10.5
    DPI             = 300               # 输出分辨率
    FIGSIZE         = (7.0, 4.8)        # 默认图幅（英寸）


CFG = Config()


def resolve_year_col(df, year_col=None):
    """
    年份列自动识别：优先用传入值，其次"年份"，再其次 "year"。

    本工具包同时支持中文列名（年份）与英文列名（year）的面板数据，
    各功能模块统一走这个函数，避免换数据时到处报 KeyError。
    """
    if year_col and year_col in df.columns:
        return year_col
    for c in ("年份", "year", "Year", "YEAR"):
        if c in df.columns:
            return c
    raise KeyError("找不到年份列（已尝试：年份 / year / Year / YEAR），"
                   "请显式传入 year_col 参数")
