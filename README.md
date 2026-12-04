# cbec-did-toolkit

跨境电商综试区政策（DID）对上市公司影响的一站式实证分析工具包。

把「政策冲击 → 企业行为」的 DID 研究流程做成**可复用模块**：数据合并 → 政策虚拟变量构建 → 论文格式图表 → 平行趋势检验。换数据、换被解释变量只需改一个配置文件，不用动功能源码。同时提供 Python 与 Stata 两套实现。

---

## 功能一览

| 模块 | 功能 | Python | Stata |
|------|------|--------|-------|
| 1 | 上市公司财务 × 综试区政策数据合并（省份+城市+年份，m:1） | `src/data_merge.py` | `do/合并上市公司与跨境电商政策.do` |
| 2 | 由城市获批年份构建 Treat / Post / DID 虚拟变量 | `src/policy_did.py` | `do/构建跨境电商政策虚拟变量.do` |
| 3 | 描述性统计折线图（论文格式，3 种版式） | `src/trend_plot.py` | — |
| 4 | 事件研究回归 + 平行趋势检验图 | `src/event_study.py` | `do/平行趋势检验_事件研究.do` |

所有可变参数集中在 **`src/config.py`**：数据路径、合并键、变量名、被解释变量、控制变量、事件窗口、字体与分辨率。

---

## 目录结构

```
cbec-did-toolkit/
├── README.md                 本文件
├── requirements.txt          Python 依赖
├── run_all.py                一键跑通四步主流程
├── src/                      Python 功能模块（参数化）
│   ├── config.py             配置中心：改这里换数据/换变量
│   ├── data_merge.py         功能1：数据合并
│   ├── policy_did.py         功能2：DID 变量构建
│   ├── trend_plot.py         功能3：时间趋势折线图
│   └── event_study.py        功能4：事件研究 + 平行趋势图
├── do/                       Stata 对应实现（带中文注释）
├── data/
│   ├── raw/                  原始数据
│   │   ├── listed_firm_financial_raw.dta        上市公司财务（剔除金融/ST/PT，已缩尾）
│   │   ├── cbec_city_policy_raw.dta             综试区城市-年份政策面板
│   │   ├── cbec_approved_cities_cleaned.xlsx    整理版八批城市名单（182 城）
│   │   └── cbec_approved_cities_list.docx       综试区名单原文
│   └── processed/            处理后数据
│       ├── firm_financial_merged_policy.dta     财务合并政策
│       ├── policy_did_city_year.dta             城市-年份 DID 面板
│       └── firm_financial_with_did.dta          最终分析数据（含 DID）
├── examples/
│   └── demo_trend_data.csv   折线图演示数据
└── output/
    ├── figures/              结果图（PNG 300dpi + PDF 矢量）
    └── tables/               汇总表与系数表
```

---

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 一键跑通全流程

```bash
python run_all.py
```

会依次执行四步，结果输出到 `output/`。

### 3. 单独使用某个功能

```python
import sys; sys.path.insert(0, "src")
from config import CFG
from data_merge import load_and_merge
from event_study import run_full
import pandas as pd

# 功能1：合并
merged, report = load_and_merge()
print(report)  # 匹配率 90.54%

# 功能4：事件研究（用最终数据）
df = pd.read_stata("data/processed/firm_financial_with_did.dta", convert_categoricals=False)
r = run_full(df, dep_var="AgC1_1")
print(r["points"])
```

### 4. 换成你自己的数据

只改 `src/config.py`：

- `DEFAULT_DEP_VAR`：被解释变量名
- `DEFAULT_CTRL`：控制变量列表
- `FIN_RAW` / `POLICY_RAW`：原始数据文件名
- `EVENT_MIN` / `EVENT_MAX` / `EVENT_BASE`：事件研究窗口与基准期

Stata 用户改对应 `do/*.do` 文件开头的 `local dep`、`local data` 等宏即可。

---

## 实证设定说明

- **合并键**：财务表无「城市代码」字段，只能按 `省份 + 城市 + 年份` 字符串匹配（m:1，多对一）。实测匹配 53,636 / 59,241 行，匹配率 **90.54%**；未匹配的 5,605 行主要是注册地在县级市或境外的公司，政策表只覆盖 315 个地级市，`_merge_policy==1` 可筛出。
- **DID 变量**：`Treat`=城市在综试区名单；`Post`=年份≥获批年份；`DID`=Treat×Post。名单联网核实为**八批（截至 2025-04，无第九批）**，共 182 城；2025 年撤销的海口、三亚、阿拉山口按首次获批年份保留并已注明。
- **事件研究**：`rel = 年份 − 获批年份`，窗口 −8 ~ +5，基准期 −1；双向固定效应（企业 + 年份），标准误聚类到企业层面。默认样本 N=55,430。

### 关键发现（默认设定下）

政策前各期系数均不显著异于 0（置信区间跨过零线），平行趋势假设成立；政策当期系数 +0.169、第 2 期 +0.145 显著为正，表明政策实施后指标明显提升。

---

## 数据说明与限制

- 本仓库**包含原始数据与处理后数据**（约 70MB），方便直接复现。
- 财务数据为 A 股上市公司面板，已剔除金融行业、ST/PT 样本并对连续变量缩尾，覆盖 2001—2024 年、5,271 家公司。
- ⚠️ **数据中不含「出口规模」或「高管数字化背景」的真实字段**。参考图示例中的「出口规模」在复现时使用 `AgC1_1`（第一类代理成本-管理费用率）作为形态最接近的代理变量。拿到真实变量后，改 `src/config.py` 的 `DEFAULT_DEP_VAR` 一行即可重出同款图与回归结果。
- 出图严格遵循论文格式：中文五号宋体、数字/英文 Times New Roman、300dpi PNG + 矢量 PDF；折线图支持删上/右边框，平行趋势图按参考图保留四边框。

---

## 论文格式说明

`src/trend_plot.py` 的 `style` 参数提供三种版式：

- `split`：上下两个单轴子图，彻底无右边框（最严格合规）
- `merged`：一张双轴图，删右边框线但保留右轴刻度
- `ref`：参考图风格，同图 + 大标记 + 形状区分

图题在图正下方居中、带编号；图题下方可加数据来源行。平行趋势图按参考图使用四边框、实心圆点 + 带帽误差棒、x=0 垂直虚线、y=0 水平实线。

---

## 适用环境

- Python 3.9+（已在 3.13 验证）
- Stata 14+（中文变量名支持）；Stata 端需额外安装 `reghdfe`、`coefplot`（`ssc install reghdfe`、`ssc install coefplot`）

## License

仅供学习与研究使用。数据来源见各数据表字段说明；请勿用于商业用途。
