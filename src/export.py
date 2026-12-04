# -*- coding: utf-8 -*-
"""
export.py —— 功能 7：三线表 docx 导出 + 异质性森林图
=====================================================================
【为什么单独做一层】
回归跑完只是数字，论文要的是能直接贴的三线表。手工在 Word 里画三段线、
调列宽、对齐小数点，一张表能耗掉半小时，而且改一次结果就要重画一遍。

本模块把这件事自动化，并解决三个实操坑：

坑 1｜表格溢出页面
    列宽合计超过版心（A4 − 左右边距 = 15.8cm）就会跑到纸外。
    本模块会把 widths 自动等比压缩到 cfg.PAGE_WIDTH_CM 以内。

坑 2｜列宽设置不生效
    python-docx 里只设 cell.width 常被 Word 忽略，必须同时设
    tblLayout=fixed + tblW(dxa)，否则 Word 会重新自动布局。

坑 3｜森林图的图例遮住标注
    图例放右下角时正好压住最右侧的系数标注。本模块默认不画图例——
    y 轴标签已含维度信息，颜色仅作辅助区分。

核心函数：
    add_three_line_table(doc, data, widths)   底层：把二维列表渲染成三线表
    build_heterogeneity_docx(...)             高层：一步生成完整结果文档
    forest_plot(tab, ...)                     异质性森林图（PNG 300dpi + PDF）
"""
import os
import warnings
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

try:
    from .config import CFG
except ImportError:
    from config import CFG


# =====================================================================
# 1. 底层：字体与三线表
# =====================================================================
def set_run_font(run, size=None, bold=False, cn_font="宋体", en_font="Times New Roman"):
    """中文走 cn_font，数字/英文走 en_font（中文期刊常见要求）。"""
    run.font.size = Pt(size or CFG.TABLE_FONT_PT)
    run.bold = bold
    run.font.name = en_font
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:eastAsia"), cn_font)


def _cell_border(cell, edges):
    tcPr = cell._tc.get_or_add_tcPr()
    b = tcPr.find(qn("w:tcBorders"))
    if b is None:
        b = OxmlElement("w:tcBorders")
        tcPr.append(b)
    for edge, sz in edges.items():
        el = OxmlElement("w:" + edge)
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(sz))     # 单位：1/8 磅
        el.set(qn("w:color"), "000000")
        b.append(el)


def _fit_widths(widths, ncol, cfg=CFG):
    """把列宽等比压进版心，避免表格跑出页面。"""
    if not widths:
        return [cfg.PAGE_WIDTH_CM / ncol] * ncol
    widths = list(widths)
    if len(widths) != ncol:
        return [cfg.PAGE_WIDTH_CM / ncol] * ncol
    total = sum(widths)
    limit = cfg.PAGE_WIDTH_CM
    if total > limit:
        widths = [w * limit / total for w in widths]
    return widths


def add_three_line_table(doc, data, widths=None, cfg=CFG, font_pt=None,
                         header_rows=1, align_first_left=True):
    """
    把二维列表 data 渲染成中文期刊三线表（顶线 1.5pt / 栏目线 0.75pt / 底线 1.5pt）。

    参数
    ----
    data       : list[list]，第 0 行作表头
    widths     : 各列宽度（cm），超版心会等比压缩；None = 均分
    header_rows: 表头行数（默认 1）
    """
    nrow, ncol = len(data), len(data[0])
    widths = _fit_widths(widths, ncol, cfg)
    font_pt = font_pt or cfg.TABLE_FONT_PT

    tbl = doc.add_table(rows=nrow, cols=ncol)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

    for i, row in enumerate(data):
        for j, v in enumerate(row):
            cell = tbl.cell(i, j)
            cell.text = ""
            p = cell.paragraphs[0]
            left = (j == 0 and i >= header_rows and align_first_left)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if left else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run("" if v is None else str(v))
            set_run_font(r, font_pt, bold=(i < header_rows))
            cell.width = Cm(widths[j])

    # 三段线
    for j in range(ncol):
        _cell_border(tbl.cell(0, j), {"top": 12})
        _cell_border(tbl.cell(header_rows - 1, j), {"bottom": 6})
        _cell_border(tbl.cell(nrow - 1, j), {"bottom": 12})

    # 固定布局，否则 Word 会无视上面的列宽重新排版
    tblPr = tbl._tbl.tblPr
    w = OxmlElement("w:tblW")
    w.set(qn("w:type"), "dxa")
    w.set(qn("w:w"), str(int(sum(widths) * 567)))
    tblPr.append(w)
    lay = OxmlElement("w:tblLayout")
    lay.set(qn("w:type"), "fixed")
    tblPr.append(lay)
    return tbl


def add_para(doc, text, size=10.5, bold=False, align="left",
             space_after=4, cn="宋体", en="Times New Roman"):
    p = doc.add_paragraph()
    p.alignment = {"left": WD_ALIGN_PARAGRAPH.LEFT,
                   "center": WD_ALIGN_PARAGRAPH.CENTER,
                   "just": WD_ALIGN_PARAGRAPH.JUSTIFY}[align]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    r = p.add_run(text)
    set_run_font(r, size, bold, cn, en)
    return p


def add_caption(doc, text, cfg=CFG):
    """表题（表上方，居中，小五加粗）。"""
    return add_para(doc, text, size=10, bold=True, align="center", space_after=4)


def add_note(doc, text, cfg=CFG):
    """表注（表下方，居中或左对齐，六号）。"""
    return add_para(doc, text, size=8.5, align="just", space_after=10)


def new_doc(margins_cm=2.6):
    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Cm(margins_cm)
    return doc


# =====================================================================
# 2. 高层：把回归结果直接排成论文表格
# =====================================================================
def _fmt(x, nd=4):
    return "—" if pd.isna(x) else ("%.*f" % (nd, x))


def base_table_rows(base_dict):
    """
    base_dict : {"(1) 无控制": {coef,se,p,stars,nobs,r2,...}, "(2) ...": {...}}
    返回三线表二维列表。
    """
    cols = list(base_dict.keys())
    head = ["变量"] + cols
    did = ["DID"] + ["%s%s" % (_fmt(v.get("coef")), v.get("stars", "")) for v in base_dict.values()]
    se = [""] + ["(%s)" % _fmt(v.get("se")) for v in base_dict.values()]
    nobs = ["观测值"] + ["%s" % (f"{int(v['nobs']):,}" if v.get("nobs") else "—")
                        for v in base_dict.values()]
    r2 = ["组内 R²"] + [_fmt(v.get("r2")) for v in base_dict.values()]
    return [head, did, se, nobs, r2]


def hetero_table_rows(detail):
    """
    detail : heterogeneity.run_full 返回的 detail DataFrame
    返回 (表头列表, 数据行列表)，按"维度"纵向排列，每维度两行（高组/低组）。
    """
    head = ["维度", "分组", "DID 系数", "标准误", "p 值", "样本量", "企业数"]
    rows = []
    for _, r in detail.iterrows():
        rows.append([r["维度"], r["分组"],
                     "%s%s" % (_fmt(r["系数"]), r.get("显著性", "")),
                     "(%s)" % _fmt(r["标准误"]), _fmt(r["p值"], 4),
                     f"{int(r['样本量']):,}" if r.get("样本量") else "—",
                     int(r["企业数"]) if r.get("企业数") else "—"])
    return [head] + rows


def diff_table_rows(diff):
    head = ["维度", "高组系数", "低组系数", "系数差异", "F 统计量", "p 值", "结论"]
    rows = []
    for _, r in diff.iterrows():
        rows.append([r["维度"], _fmt(r["高组系数"]), _fmt(r["低组系数"]),
                     _fmt(r["系数差异"]),
                     _fmt(r["F值"], 3) if pd.notna(r["F值"]) else "—",
                     _fmt(r["p值"], 4) if pd.notna(r["p值"]) else "—",
                     "显著" if (pd.notna(r["p值"]) and r["p值"] < .10) else
                     ("不显著" if pd.notna(r["p值"]) else "—")])
    return [head] + rows


# =====================================================================
# 3. 森林图
# =====================================================================
def forest_plot(tab, out_prefix=None, cfg=CFG, title=None, xlabel="DID 估计系数（95% 置信区间）",
                dim_col="维度", group_col="分组", coef_col="系数",
                lo_col="CI下限", hi_col="CI上限", star_col="显著性"):
    """
    异质性森林图：每个分组一个点 + 95% CI，按维度配色，右侧标注系数与显著性。

    tab 需要含：维度 / 分组 / 系数 / CI下限 / CI上限 / 显著性
    没有 CI 列时用 se 自行计算。返回 (png, pdf) 路径。
    """
    os.makedirs(cfg.OUTPUT_FIG, exist_ok=True)
    t = tab.copy()
    if lo_col not in t.columns or hi_col not in t.columns:
        t[lo_col] = t[coef_col] - 1.96 * t["标准误"]
        t[hi_col] = t[coef_col] + 1.96 * t["标准误"]
    t = t.dropna(subset=[coef_col])

    plt.rcParams["font.family"] = [cfg.FONT_CN]
    plt.rcParams["font.size"] = cfg.FONT_SIZE
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["xtick.direction"] = "in"
    plt.rcParams["ytick.direction"] = "in"

    dims = list(dict.fromkeys(t[dim_col].tolist()))
    colors = {d: cfg.FOREST_COLORS[i % len(cfg.FOREST_COLORS)] for i, d in enumerate(dims)}

    fig, ax = plt.subplots(figsize=(7.6, max(3.2, 0.62 * len(t) + 1.6)))
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")
    ax.axvline(0, color="black", lw=0.8, ls="--", zorder=1)

    ypos = np.arange(len(t))[::-1]
    span = float(max(t[hi_col].max() - t[lo_col].min(), 1e-9))
    for yy, (_, r) in zip(ypos, t.iterrows()):
        c = colors.get(r[dim_col], "#404040")
        ax.errorbar(r[coef_col], yy,
                    xerr=[[r[coef_col] - r[lo_col]], [r[hi_col] - r[coef_col]]],
                    fmt="o", color=c, ecolor=c, elinewidth=1.1, capsize=3,
                    capthick=1.0, markersize=6.5, zorder=3)
        s = r.get(star_col, "")
        s = s if isinstance(s, str) else ""
        ax.text(r[hi_col] + span * 0.035, yy, "%+.4f%s" % (r[coef_col], s),
                va="center", ha="left", fontsize=9, color=c)

    ax.set_yticks(ypos)
    ax.set_yticklabels(["%s：%s" % (r[dim_col], r[group_col]) for _, r in t.iterrows()],
                       fontsize=10)
    ax.set_xlabel(xlabel)
    pad = span * 0.28
    ax.set_xlim(float(t[lo_col].min()) - span * 0.06,
                float(t[hi_col].max()) + pad)
    ax.grid(False, axis="y")
    for sp in ax.spines.values():
        sp.set_visible(True)
        sp.set_color("black")
        sp.set_linewidth(0.8)

    fig.subplots_adjust(bottom=0.17, top=0.96, left=0.31, right=0.98)
    if title:
        fig.text(0.5, 0.05, title, ha="center", va="top", fontsize=cfg.FONT_SIZE)

    out_prefix = out_prefix or "异质性森林图"
    png = os.path.join(cfg.OUTPUT_FIG, out_prefix + ".png")
    pdf = os.path.join(cfg.OUTPUT_FIG, out_prefix + ".pdf")
    fig.savefig(png, dpi=cfg.DPI, bbox_inches="tight", facecolor="white")
    fig.savefig(pdf, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return png, pdf


# =====================================================================
# 4. 一步生成完整结果文档
# =====================================================================
def build_heterogeneity_docx(base, detail, diff, out_path,
                            dep_label="被解释变量", title=None,
                            figures=None, cfg=CFG, notes=None):
    """
    把基准回归、异质性分组、组间差异排成一份可直接贴进论文的 docx。

    参数
    ----
    base    : dict，形如 {"(1) 无控制": {...}, "(2) 基准": {...}}
    detail  : heterogeneity.run_full 的 detail
    diff    : heterogeneity.run_full 的 diff
    figures : list[(路径, 图题)]，可选
    notes   : dict，可自定义 {"base": ..., "hetero": ..., "diff": ...}
    """
    doc = new_doc()
    if title:
        add_para(doc, title, size=15, bold=True, align="center", space_after=12)

    notes = notes or {}

    # 表 1 基准
    add_para(doc, "一、基准回归", size=12, bold=True, space_after=6)
    add_caption(doc, "表 1  基准回归结果")
    add_three_line_table(doc, base_table_rows(base),
                         widths=[3.9, 3.95, 3.95, 3.95], cfg=cfg)
    add_note(doc, notes.get("base", (
        "注：被解释变量为%s；括号内为企业层面聚类稳健标准误；"
        "***、**、* 分别表示在 1%%、5%%、10%% 水平上显著；"
        "所有回归均控制个体固定效应与年份固定效应。" % dep_label)))

    # 表 2 异质性
    add_para(doc, "二、异质性检验", size=12, bold=True, space_after=6)
    add_caption(doc, "表 2  分组回归结果")
    add_three_line_table(doc, hetero_table_rows(detail),
                         widths=[2.6, 2.6, 2.6, 2.4, 2.2, 2.2, 1.8], cfg=cfg)
    add_note(doc, notes.get("hetero", (
        "注：各组内单独估计 DID，均控制个体与年份固定效应，标准误聚类到企业层面。")))

    # 表 3 组间差异
    add_caption(doc, "表 3  组间系数差异检验")
    add_three_line_table(doc, diff_table_rows(diff),
                         widths=[2.8, 2.3, 2.3, 2.3, 2.2, 2.0, 2.0], cfg=cfg)
    add_note(doc, notes.get("diff", (
        "注：采用交互项模型（DID×分组虚拟变量）估计两组系数，"
        "Wald 检验原假设为两组系数相等。p<0.10 表示两组差异显著。")))

    # 插图
    if figures:
        add_para(doc, "三、图形结果", size=12, bold=True, space_after=6)
        for path, cap in figures:
            if os.path.exists(path):
                doc.add_picture(path, width=Cm(cfg.PAGE_WIDTH_CM - 1.2))
                doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
                add_para(doc, cap, size=9, align="center", space_after=10)

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    doc.save(out_path)
    return out_path
