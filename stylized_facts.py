# -*- coding: utf-8 -*-
"""
检验最小市场是否出现三个金融统计特征（stylized facts）：
  1. 收益率难以线性预测（自相关 ≈ 0）
  2. 极端涨跌比正态分布频繁（肥尾：峰度 > 3）
  3. 剧烈波动成群出现（波动聚集：|收益| 自相关 > 0）

真实市场的典型值（供参考，不是门槛）：
  · 收益率一阶自相关 ≈ 0（几乎不可预测）
  · 峰度 >> 3（肥尾）
  · |收益| 自相关显著为正、且随滞后缓慢衰减（波动聚集）
"""

import sys
for _sn in ("stdout", "stderr"):
    _st = getattr(sys, _sn, None)
    if _st is not None:
        try:
            _st.reconfigure(encoding="utf-8")
        except Exception:
            pass

import statistics
import math
from market_v1 import run, returns


def mean(x):
    return sum(x) / len(x)


def autocorr(x, lag=1):
    n = len(x)
    if n <= lag:
        return 0.0
    m = mean(x)
    num = sum((x[i] - m) * (x[i - lag] - m) for i in range(lag, n))
    den = sum((x[i] - m) ** 2 for i in range(n))
    return num / den if den != 0 else 0.0


def kurtosis(x):
    n = len(x)
    m = mean(x)
    var = sum((xi - m) ** 2 for xi in x) / n
    if var == 0:
        return 0.0
    m4 = sum((xi - m) ** 4 for xi in x) / n
    return m4 / (var ** 2)


def main():
    prices, _ = run()
    r = returns(prices)

    fact1 = autocorr(r, 1)               # 收益率自相关
    fact2 = kurtosis(r)                  # 峰度（正态=3，肥尾>3）
    fact3 = autocorr([abs(x) for x in r], 1)  # |收益| 自相关（波动聚集）

    print("=" * 70)
    print("三个金融统计特征（stylized facts）")
    print("=" * 70)
    print()
    print(f"特征1 · 收益率一阶自相关 = {fact1:+.4f}")
    print(f"  真实市场 ≈ 0（几乎不可线性预测）")
    print(f"  判断：{'接近真实' if abs(fact1) < 0.1 else '偏离真实（可预测性过强）'}")
    print()
    print(f"特征2 · 峰度 = {fact2:.2f}  （正态=3，肥尾表现为 >>3）")
    print(f"  判断：{'出现肥尾' if fact2 > 3 else '接近正态（无肥尾）'}")
    print()
    print(f"特征3 · |收益| 一阶自相关 = {fact3:+.4f}")
    print(f"  真实市场显著为正（波动恐聚集）")
    print(f"  判断：{'出现波动聚集' if fact3 > 0.05 else '波动聚集较弱'}")
    print()
    print("=" * 70)
    print("注意")
    print("  · 这些是「是否出现」的粗检，不是严格统计检验。")
    print("  · 即使三特征都出现，也不代表模型能预测市场。")
    print("  · 下一步（凌翼）：关掉某类交易者，看哪个特征消失，")
    print("    才能反推「是哪类相互作用促成了它」。")
    print("=" * 70)


if __name__ == "__main__":
    main()
