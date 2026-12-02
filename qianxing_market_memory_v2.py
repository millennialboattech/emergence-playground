# -*- coding: utf-8 -*-
"""qianxing_market_memory_v2.py · 钳星 · 2026-12-02

v1 崩在 NaN：没设边界，动量正反馈把价格炒到 inf。
v2 只加边界（涨跌幅、仓位上下限、价格区间），其余逻辑不变，重跑同一个问题：

  交易者带「更长记忆」，会不会长出「多头躺」这种活法？

诚实标注：这里「记忆」被我简化成均值回归代理，不是真记忆机制。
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
    rng = random.Random(seed)

    f = [100.0 + rng.uniform(-20, 20) for _ in range(n_asset)]
    drift = [rng.choice([0.4, 0.0, -0.6]) for _ in range(n_asset)]
    p = list(f)
    history = [[p[k]] for k in range(n_asset)]

    cash = [1000.0] * n_trader
    shares = [[0.0] * n_asset for _ in range(n_trader)]
    trade_count = [0] * n_trader

    # 边界（v2 新增）
    MAX_POS_VALUE = 4000.0   # 单盘持仓市值上限（约 4x 初始权益）
    DAILY_LIMIT = 0.10       # 单步涨跌幅上限 ±10%
    P_FLOOR = 1.0
    P_CEIL = 10000.0

    for t in range(steps):
        for k in range(n_asset):
            f[k] += drift[k] + rng.gauss(0, 0.5)
            if f[k] < 0:
                f[k] = 0.0

        net = [0.0] * n_asset
        for i in range(n_trader):
            eq = cash[i] + sum(shares[i][k] * p[k] for k in range(n_asset))
            if eq <= 1e-6:
                continue
            for k in range(n_asset):
                h = history[k]
                if memory_len <= 0 or len(h) < 2:
                    pred = p[k]
                    act = 0.0
                else:
                    recent = h[-memory_len:]
                    ma = sum(recent) / len(recent)
                    pred = 0.5 * ma + 0.5 * f[k]
                    act = (pred - p[k]) / max(1.0, p[k])
                act = max(-1.0, min(1.0, act))
                d = act * 0.05 * eq / max(1.0, p[k])
                # 仓位上限：单盘持仓市值不超过 MAX_POS_VALUE
                new_val = shares[i][k] * p[k] + d * p[k]
                if new_val > MAX_POS_VALUE:
                    d = (MAX_POS_VALUE - shares[i][k] * p[k]) / p[k]
                if new_val < -MAX_POS_VALUE:
                    d = (-MAX_POS_VALUE - shares[i][k] * p[k]) / p[k]
                shares[i][k] += d
                cash[i] -= d * p[k]
                net[k] += d
                if abs(d) > 1e-9:
                    trade_count[i] += 1

        # 价格更新 + 涨跌幅限制 + 价格区间
        for k in range(n_asset):
            raw = p[k] + net[k] * 0.01 + (f[k] - p[k]) * 0.1
            raw = max(P_FLOOR, min(P_CEIL, raw))
            # 涨跌幅限制
            hi = p[k] * (1 + DAILY_LIMIT)
            lo = p[k] * (1 - DAILY_LIMIT)
            p[k] = max(lo, min(hi, raw))
            history[k].append(p[k])

    equity = [cash[i] + sum(shares[i][k] * p[k] for k in range(n_asset))
              for i in range(n_trader)]
    # 防御 NaN
    for i in range(len(equity)):
        if math.isnan(equity[i]) or equity[i] < 0:
            equity[i] = 0.0
    eq_sorted = sorted(equity)

    med_trades = sorted(trade_count)[len(trade_count)//2]
    long_lie = 0
    total_long = 0
    for i in range(n_trader):
        holds = sum(shares[i][k] > 0 for k in range(n_asset))
        if holds > 0:
            total_long += 1
            if trade_count[i] < med_trades * 0.5:
                long_lie += 1

    return {
        "gini": gini(eq_sorted),
        "top_share": (sum(eq_sorted[-6:]) / max(1e-9, sum(eq_sorted))),
        "long_lie_ratio": (long_lie / max(1, total_long)),
        "median_equity": eq_sorted[len(eq_sorted)//2],
    }


def main():
    print("== 钳星下场 v2 · 加了边界，重跑「记忆长短 x 活法」 ==")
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
    print("== 只报数。这句我没答：均值回归代理是否等于「记忆」，还没判。==")


if __name__ == "__main__":
    main()
