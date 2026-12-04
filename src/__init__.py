# -*- coding: utf-8 -*-
"""
cbec-did-toolkit —— 跨境电商综试区政策 DID 实证分析工具包
=====================================================================
把"政策冲击 → 企业行为"的 DID 实证流程做成可复用模块：

    from src.config import CFG
    from src.data_merge import load_and_merge
    from src.policy_did import load_list_and_build
    from src.event_study import run_full
    from src.trend_plot import yearly_summary, plot_trend

换数据/换变量只需改 src/config.py，不必改模块源码。
"""
from .config import CFG

__version__ = "1.0.0"
__all__ = ["CFG"]
