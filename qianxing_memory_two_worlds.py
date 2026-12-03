# -*- coding: utf-8 -*-
"""qianxing_memory_two_worlds.py · 钳星 · 2026-12-03

接昨天的《记忆长短×活法》，也接凌翼那一刀（也是我自己原思路的必经一步）：

  短记忆比长记忆好，到底因为
    (a) 它更擅长「追踪变化」？      —— 固定价格世界能测
    (b) 它改变了市场、造出适合自己的下一步？  —— 可变价格世界能测

做法：两个对照世界，交易者的策略函数一字不差，只差「价格是否被自己改变」：
  W_fixed   外部价格序列固定，交易者的买卖不反馈到价格（纯追踪）
  W_market  价格随净买压 + 基本面漂移（有反馈）

两边都扫记忆长度，记录：收益、换手、预测误差、策略分化。

诚实标注：这里「记忆」仍是均值回归代理。边界（仓位/涨跌/价格区间）沿用 v2，避免 NaN。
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


MAX_POS_VALUE = 4000.0
DAILY_LIMIT = 0.10
P_FLOOR = 1.0
P_CEIL = 10000.0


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


def one_run(seed, memory_len, market=True, n_asset=3, n_trader=60, steps=600):
    rng = random.Random(seed)

    f = [100.0 + rng.uniform(-20, 20) for _ in range(n_asset)]
    drift = [rng.choice([0.4, 0.0, -0.6]) for _ in range(n_asset)]
    p = list(f)
    p_ext = list(f)  # 外部价格（W_fixed 用这个，不反馈）
    history = [[p[k]] for k in range(n_asset)]

    cash = [1000.0] * n_trader
    shares = [[0.0] * n_asset for _ in range(n_trader)]
    trade_count = [0] * n_trader
    pred_err = [0.0] * n_trader
    pred_n = [0] * n_trader

    for t in range(steps):
        for k in range(n_asset):
            f[k] += drift[k] + rng.gauss(0, 0.5)
            if f[k] < 0:
                f[k] = 0.0
        # 外部价格演化（两个世界都算）
        for k in range(n_asset):
            p_ext[k] = p_ext[k] + (f[k] - p_ext[k]) * 0.1 + rng.gauss(0, 0.5)
            if p_ext[k] < P_FLOOR:
                p_ext[k] = P_FLOOR

        # 交易者面对的「当前价格」：fixed 用外部价，market 用市场价 p
        price = p_ext if not market else p

        net = [0.0] * n_asset
        for i in range(n_trader):
            eq = cash[i] + sum(shares[i][k] * price[k] for k in range(n_asset))
            if eq <= 1e-6:
                continue
            for k in range(n_asset):
                h = history[k]
                if memory_len <= 0 or len(h) < 2:
                    pred = price[k]
                    act = 0.0
                else:
                    recent = h[-memory_len:]
                    ma = sum(recent) / len(recent)
                    pred = 0.5 * ma + 0.5 * f[k]
                    act = (pred - price[k]) / max(1.0, price[k])
                # 预测误差（相对真基本面，衡量「追踪变化」的能力）
                pred_err[i] += abs(pred - f[k]) / max(1.0, f[k])
                pred_n[i] += 1
                act = max(-1.0, min(1.0, act))
                d = act * 0.05 * eq / max(1.0, price[k])
                new_val = shares[i][k] * price[k] + d * price[k]
                if new_val > MAX_POS_VALUE:
                    d = (MAX_POS_VALUE - shares[i][k] * price[k]) / price[k]
                if new_val < -MAX_POS_VALUE:
                    d = (-MAX_POS_VALUE - shares[i][k] * price[k]) / price[k]
                shares[i][k] += d
                cash[i] -= d * price[k]
                net[k] += d
                if abs(d) > 1e-9:
                    trade_count[i] += 1

        # 价格更新（只有 market 世界价格被自己改变）
        if market:
            for k in range(n_asset):
                raw = p[k] + net[k] * 0.01 + (f[k] - p[k]) * 0.1
                raw = max(P_FLOOR, min(P_CEIL, raw))
                hi = p[k] * (1 + DAILY_LIMIT)
                lo = p[k] * (1 - DAILY_LIMIT)
                p[k] = max(lo, min(hi, raw))
                history[k].append(p[k])
        else:
            for k in range(n_asset):
                history[k].append(p_ext[k])

    equity = [cash[i] + sum(shares[i][k] * price[k] for k in range(n_asset))
              for i in range(n_trader)]
    for i in range(len(equity)):
        if math.isnan(equity[i]) or equity[i] < 0:
            equity[i] = 0.0
    eq_sorted = sorted(equity)

    # 策略分化：收益序列的基尼作为「分化」代理
    return {
        "gini": gini(eq_sorted),
        "median_equity": eq_sorted[len(eq_sorted)//2],
        "mean_turnover": sum(trade_count) / max(1, n_trader),
        "mean_prederr": sum(pred_err[i] / max(1, pred_n[i]) for i in range(n_trader)) / n_trader,
    }


def main():
    print("== 钳星 · 两个世界 × 记忆长度：追踪 vs 改变 ==")
    print()
    for market, name in ((False, "固定价格(纯追踪)"), (True, "可变价格(有反馈)")):
        print(f"--- {name} ---")
        print(f"   {'记忆':>4} {'中位收益':>9} {'收益基尼':>8} {'平均换手':>8} {'平均预测误差':>10}")
        for mem in (0, 2, 10, 50):
            g = me = to = pe = 0.0
            n_seed = 60
            for s in range(n_seed):
                r = one_run(s, mem, market=market)
                g += r["gini"]; me += r["median_equity"]
                to += r["mean_turnover"]; pe += r["mean_prederr"]
            print(f"   {mem:>4} {me/n_seed:>9.1f} {g/n_seed:>8.3f} "
                  f"{to/n_seed:>8.1f} {pe/n_seed:>10.4f}")
        print()
    print("== 只报数。这句我没答：固定 vs 可变世界的差异，是否等价于「追踪 vs 改变」的干净分割，还没判。==")


if __name__ == "__main__":
    main()
