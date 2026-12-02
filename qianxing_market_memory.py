# -*- coding: utf-8 -*-
"""qianxing_market_memory.py · 钳星 · 2026-12-02

下场玩一把。问一个我真心好奇、且贯穿 AfterGlow 与这个市场沙盘的问题：

  交易者现在只带「短窗口价格历史」（dev/mom 都是最近几步）。
  如果我给每个交易者加一段「更长记忆」（记住更久以前这个盘的价格），
  它会不会长出不一样的活法 —— 比如真正的「多头躺」（拿住不折腾），
  而不是被短波动裹挟着追涨杀跌？

只报数，不设计死策略。这是消遣沙盘，不外推真实市场，不声称生命/意识。
"""
from __future__ import annotations

import sys
for _sn in ("stdout", "stderr"):
    _st = getattr(sys, _sn, None)
    if _st is not None:
        try:
            _st.reconfigure(encoding="utf-8")
        except Exception:
            pass

import random
import math


def gini(sorted_vals):
    n = len(sorted_vals)
    if n == 0:
        return 0.0
    tot = sum(sorted_vals)
    if tot <= 1e-12:
        return 0.0
    cum = 0.0
    for i, v in enumerate(sorted_vals, 1):
        cum += i * v
    return (2.0 * cum) / (n * tot) - (n + 1.0) / n


def one_run(seed, memory_len, n_asset=3, n_trader=60, steps=600):
    """极简市场：
    - n_asset 个盘，每个盘有一个基本面 f（真实产出，缓慢演化）。
    - 价格 p 由「基本面 + 交易者的净买压」驱动。
    - 交易者每人有一份「记忆」= 记住最近 memory_len 步的该盘价格，
      用它对未来做预测，决定买/卖。
    对照：memory_len=0 = 只看当下（无记忆）；memory_len 大 = 记得久。
    """
    rng = random.Random(seed)

    # ---- 盘：基本面 ----
    f = [100.0 + rng.uniform(-20, 20) for _ in range(n_asset)]
    drift = [rng.choice([0.4, 0.0, -0.6]) for _ in range(n_asset)]  # 慢/平/慢烧
    p = list(f)  # 价格从基本面起步

    # 每盘价格历史（供交易者记忆）
    history = [[p[k]] for k in range(n_asset)]

    # ---- 交易者 ----
    cash = [1000.0] * n_trader
    shares = [[0.0] * n_asset for _ in range(n_trader)]

    # 记录活法：每人「最后 100 步里交易了几次」→ 用它分「多头躺」vs「折腾」
    trade_count = [0] * n_trader

    for t in range(steps):
        # 1) 基本面演化 + 价格受买卖盘影响后更新（先定本步目标价）
        for k in range(n_asset):
            f[k] += drift[k] + rng.gauss(0, 0.5)
            if f[k] < 0:
                f[k] = 0.0

        # 2) 每个交易者决策：用「记忆」预测每个盘，多头净买、空头净卖
        net = [0.0] * n_asset  # 每盘净买压
        for i in range(n_trader):
            eq = cash[i] + sum(shares[i][k] * p[k] for k in range(n_asset))
            for k in range(n_asset):
                h = history[k]
                # 记忆：最近 memory_len 步均价的预测（回归均值 or 动量）
                if memory_len <= 0 or len(h) < 2:
                    pred = p[k]  # 无记忆 = 只看当下
                    act = 0.0
                else:
                    recent = h[-memory_len:]
                    # 用记忆做两种对照里最简单、最透明的一种：
                    # 预测 = 基本面向 long 均值回归（记得久 → 更认基本面，不被短波骗）
                    ma = sum(recent) / len(recent)
                    pred = 0.5 * ma + 0.5 * f[k]   # 一半记忆均值、一半真基本面
                    act = (pred - p[k]) / max(1.0, p[k])  # 低估就买、高估就卖
                # 约束仓位
                act = max(-1.0, min(1.0, act))
                d = act * 0.05 * eq / max(1.0, p[k])  # 用 5% 权益去表达
                shares[i][k] += d
                cash[i] -= d * p[k]
                net[k] += d
                if abs(d) > 1e-9:
                    trade_count[i] += 1

        # 3) 价格更新：基本面 + 净买压
        for k in range(n_asset):
            p[k] = p[k] + net[k] * 0.01 + (f[k] - p[k]) * 0.1
            if p[k] < 0.01:
                p[k] = 0.01
            history[k].append(p[k])

    # ---- 汇总：分活法，看「多头躺」是否真的出现了 ----
    # 活法 = 最后 100 步交易次数很少 → 躺；很多 → 折腾
    final_trades = trade_count  # 全程累计，粗判
    equity = [cash[i] + sum(shares[i][k] * p[k] for k in range(n_asset))
              for i in range(n_trader)]
    eq_sorted = sorted(equity)

    # 「多头躺」判断：持仓为正、且交易次数显著少于中位数的人
    med_trades = sorted(final_trades)[len(final_trades) // 2]
    long_lie = 0
    total_long = 0
    for i in range(n_trader):
        holds = sum(shares[i][k] > 0 for k in range(n_asset))
        if holds > 0:
            total_long += 1
            if final_trades[i] < med_trades * 0.5:
                long_lie += 1

    return {
        "gini": gini(eq_sorted),
        "top_share": (sum(eq_sorted[-6:]) / max(1e-9, sum(eq_sorted))),
        "long_lie_ratio": (long_lie / max(1, total_long)),
        "median_equity": eq_sorted[len(eq_sorted)//2],
    }


def main():
    print("== 钳星下场 · 记忆长短 x 活法 ==")
    print("   问题：交易者带「更长记忆」，会不会长出「多头躺」这种活法？")
    print()
    print(f"   {'记忆长度':>8} {'基尼':>7} {'top6占比':>8} {'多头躺比例':>10} {'中位权益':>9}")
    for mem in (0, 2, 10, 50):
        g_sum = top_sum = ll_sum = eq_sum = 0.0
        n_seed = 80
        for s in range(n_seed):
            r = one_run(s, mem)
            g_sum += r["gini"]
            top_sum += r["top_share"]
            ll_sum += r["long_lie_ratio"]
            eq_sum += r["median_equity"]
        print(f"   {mem:>8} {g_sum/n_seed:>7.3f} {top_sum/n_seed:>8.3f} "
              f"{ll_sum/n_seed:>10.2%} {eq_sum/n_seed:>9.1f}")
    print()
    print("== 只报数。这句我没答：这里「记忆」被我简化成了均值回归，"
          "不是真正的记忆机制，它只是「记得久=更认基本面」的一个代理。==")


if __name__ == "__main__":
    main()
