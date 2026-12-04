*===============================================================================
* 文件名：构建跨境电商政策虚拟变量.do
* 作用：从【网上核实的综试区试点名单】出发，自己生成政策虚拟变量
*       Treat / Post / DID，再合并到上市公司财务数据上。
*
* 三个核心虚拟变量的定义（DID 双重差分的标配）：
*   Treat_CBEC = 1  如果该城市在名单里（实验组）；0 = 从未获批（控制组）
*   Post_CBEC  = 1  如果 年份 >= 该城市的获批年份；否则 0
*   DID_CBEC   = Treat_CBEC × Post_CBEC  （政策真正"生效"的窗口）
*
* 名单来源（已核对，截至 2025 年第八批，无第九批）：
*   第一批  2015-03-07  国函〔2015〕44号   杭州 1 个
*   第二批  2016-01-15  国函〔2016〕17号   12 个（1月6日国常会先决定）
*   第三批  2018-07-24  国函〔2018〕93号   22 个
*   第四批  2019-12-15  国函〔2019〕137号  24 个
*   第五批  2020-04-27  国函〔2020〕47号   46 个
*   第六批  2022-01-22  国函〔2022〕8号    27 个
*   第七批  2022-11-14  国函〔2022〕126号  33 个
*   第八批  2025-04-22  国函〔2025〕40号   15 个 + 海南全岛
*   第八批同时撤销海口市、三亚市、阿拉山口市的单独资格：
*     本 do 文件沿用"首次获批年份"（海口 2018 / 三亚 2020 / 阿拉山口 2022），
*     因为它们仍被海南全岛、博尔塔拉州覆盖，且样本期到 2024 年，影响有限。
*   本 do 文件用的整理版名单：D:\人工智能\跨境电商综试区名单_整理版.xlsx
*===============================================================================

clear all
set more off
local base "D:\人工智能"
local list "`base'\跨境电商综试区名单_整理版.xlsx"
local fin  "`base'\上市公司 控制变量_剔除金融剔除ST或PT已缩尾 (1).dta"
local out  "`base'\上市公司_财务+跨境电商政策DID.dta"

*--- 第 1 步：导入网上核实的名单 -----------------------------------------------
import excel "`list'", sheet("综试区名单") firstrow clear

*    检查：182 个获批城市，批次分布 1/12/22/24/46/27/33/17
describe
tab 批次
count

*    名单只留匹配需要的列，另存临时文件
keep 所属省份 城市 城市代码 设立年份 批次
tempfile citylist
save `citylist', replace

*--- 第 2 步：造一个"城市 × 年份"骨架 ------------------------------------------
*    从财务数据里抽出公司出现过的 (所属省份, 城市, 年份)，去重后就是骨架
use "`fin'", clear
keep 省份 所属城市 year
rename 省份     所属省份    // 名单里叫"所属省份"，统一键名
rename 所属城市 城市
rename year     年份
duplicates drop

*--- 第 3 步：把名单里的"设立年份"贴到城市上 -----------------------------------
*    一个城市对应多行年份 → m:1 合并（很多城市-年份 → 名单里一行城市）
merge m:1 所属省份 城市 using `citylist', gen(_m_list) keepusing(设立年份 批次 城市代码)

*    _m_list==3 表示这个城市在综试区名单里（实验组）
gen byte Treat_CBEC = (_m_list == 3)
label var Treat_CBEC "跨境电商综试区试点城市=1"

*    Post：年份达到获批年份才等于 1；从没获批的城市 Post 恒为 0
gen byte Post_CBEC = 0
replace  Post_CBEC = 1 if 设立年份 != . & 年份 >= 设立年份
label var Post_CBEC "年份≥获批年份=1"

*    DID：政策真正生效的窗口（实验组 × 政策后）
gen byte DID_CBEC = Treat_CBEC * Post_CBEC
label var DID_CBEC "DID=Treat×Post"

*    核对：全国应约 182 个试点城市，DID=1 的城市-年份约 1008 条
tab Treat_CBEC
tab DID_CBEC

tempfile cbec_dummy
save `cbec_dummy', replace

*--- 第 4 步：把虚拟变量并回【企业-年份】财务数据 -------------------------------
use "`fin'", clear
rename 省份     所属省份
rename 所属城市 城市
rename year     年份

merge m:1 所属省份 城市 年份 using `cbec_dummy', ///
    gen(_m_did) keepusing(设立年份 批次 Treat_CBEC Post_CBEC DID_CBEC)

*    _m_did==3：成功匹配；==1：财务表独有（县级市/境外注册地，政策变量为缺失）
tab _m_did

*    对没匹配上的企业，明确设为 0（从未获批），避免缺失值进回归
foreach v in Treat_CBEC Post_CBEC DID_CBEC {
    replace `v' = 0 if _m_did == 1
}

label var DID_CBEC  "跨境电商综试区政策 DID（网上名单构建）"
label var Treat_CBEC "试点城市（Treat）"
label var Post_CBEC  "政策后（Post）"
label var 设立年份   "所在城市获批综试区年份"

save "`out'", replace

*--- 第 5 步（附）：画一张"高管数字化背景"时间趋势折线图 -----------------------
*    注意：真实高管数字化背景变量不在本机数据里。下面用教学演示数据里的
*          "人智协同"作演示代理；真实变量到位后把变量名换掉即可。
preserve
import delimited "D:\大数据统计\04_第4章_数据集的构建与统计检验\教学数据\数据合并进阶演示数据\企业年份面板_合并_v2.csv", ///
    encoding(GBK) clear
keep year 人智协同
drop if missing(人智协同)
collapse (mean) 人智协同, by(year)
twoway (connected 人智协同 year, lcolor(navy) mcolor(navy) lwidth(medthick)), ///
    title("高管数字化背景的时间趋势（演示代理：人智协同）") ///
    xtitle("年份") ytitle("年度均值") ///
    graphregion(color(white)) bgcolor(white) scheme(s2color)
graph export "`base'\高管数字化背景_时间趋势_stata演示.png", replace width(1600)
restore

*===============================================================================
* 合并完成后的数据结构：一个"企业-年份"观测，既带 Size/Lev/ROA 等财务控制变量，
* 又带 Treat_CBEC / Post_CBEC / DID_CBEC 三个政策虚拟变量，
* 可直接用于双向固定效应回归：
*   reg y DID_CBEC $controls i.年份 i.stkcd, vce(cluster stkcd)
*===============================================================================
