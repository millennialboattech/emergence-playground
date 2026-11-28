# -*- coding: utf-8 -*-
"""
emergence-playground · 第十六个世界：最小市场 v2（可调策略 + 涨跌放大器）
================================================================================
在 market_v1 基础上，回应船长 2026-11-28 的两点：
  1. 让交易者总数、三类策略比例可调（如趋势 80% / 价值 20%）；
  2. 加入几个"涨跌放大器"，看能不能长出 v1 里缺失的
     【肥尾】和【波动聚集】两个金融特征。

本版新增（都是可开关的机制，不是"规定行情"）：
  · trend_herd  趋势派的"羊群"，不看单点价格，看"近期整体方向"
  · stop_loss   交易者本金跌破阈值就割肉离场（制造恐慌）
  · leverage    少数交易者带杠杆，急跌被强平（制造级联）

依然遵守凌翼第一版约束：不规定涨跌震荡，让规则自己长。
"""

import random
import sys
for _sn in ("stdout", "stderr"):
    _st = getattr(sys, _sn, None)
    if _st is not None:
        try:
            _st.reconfigure(encoding="utf-8")
        except Exception:
            pass


class Trader:
    def __init__(self, sid, strategy, cash, value, rng, leverage=1.0):
        self.sid = sid
        self.strategy = strategy
        self.cash = cash
        self.shares = 0
        self.value = value
        self.rng = rng
        self.leverage = leverage
        self.init_cash = cash
        self.alive = True
        self.last_price = None
        self.recent_returns = []   # 用于羊群判断

    def decide(self, price, herd):
        """sign/size 由策略决定。herd=True 时趋势派用羊群信号，
        False 时退化成看上一格价格涨跌（回到 v1 行为）。"""
        if not self.alive:
            return 0, 0
        if self.strategy == 'value':
            if price < self.value:
                sign = +1
            elif price > self.value:
                sign = -1
            else:
                sign = 0
            size = max(1, int(abs(self.value - price) * 2))
        elif self.strategy == 'trend':
            if herd:
                # 羊群：看近期整体方向（追涨杀跌）
                if herd > 0.02:
                    sign = +1
                elif herd < -0.02:
                    sign = -1
                else:
                    sign = 0
            else:
                # 无羊群：只看上一格价格的简单趋势
                if self.last_price is not None:
                    if price > self.last_price:
                        sign = +1
                    elif price < self.last_price:
                        sign = -1
                    else:
                        sign = 0
                else:
                    sign = 0
            size = 5 if sign != 0 else 0
        else:
            sign = self.rng.choice([-1, 0, 1])
            size = self.rng.randint(1, 5)
        return sign, size

    def update_state(self, price):
        if self.last_price is not None:
            if self.last_price > 0:
                r = (price - self.last_price) / self.last_price
                self.recent_returns.append(r)
            if len(self.recent_returns) > 10:
                self.recent_returns.pop(0)
        self.last_price = price

    def check_stop_loss(self, price, threshold=0.5):
        # 本金折算：现金 + 持仓*现价（含杠杆视为负债）
        equity = self.cash
        if self.leverage > 1.0 and self.shares > 0:
            # 简单杠杆记账：持仓市值 * (1-leverage 放大) 亏损放大
            pnl = (price - self.value) * self.shares * self.leverage
            equity += self.init_cash + pnl
        else:
            equity += self.shares * price
        if equity < self.init_cash * threshold:
            self.alive = False
            # 割肉：清仓还钱
            self.cash += self.shares * price
            self.shares = 0


def herd_signal(traders, price, prev_price):
    """最近整体方向：用过去若干交易者的平均买卖意愿近似。
    简化：用趋势派的近期 returns 平均。"""
    sig = 0.0
    n = 0
    for t in traders:
        if t.recent_returns:
            sig += t.recent_returns[-1]
            n += 1
    return sig / n if n else 0.0


def one_round(traders, price, prev_price, rng, herd_enabled, stop_enabled):
    sig = herd_signal(traders, price, prev_price) if herd_enabled else 0.0
    demand = 0
    for t in traders:
        s, sz = t.decide(price, sig)
        demand += s * sz
    delta = demand / 50.0 + rng.gauss(0, 0.5)
    new_price = max(0.1, price + delta)

    for t in traders:
        s, sz = t.decide(price, sig)
        if s > 0 and t.cash > 0:
            afford = int(t.cash // new_price)
            n = min(sz, afford)
            t.shares += n
            t.cash -= n * new_price
        elif s < 0 and t.shares > 0:
            n = min(sz, t.shares)
            t.shares -= n
            t.cash += n * new_price
        t.update_state(new_price)
        if stop_enabled:
            t.check_stop_loss(new_price)
    return new_price


def run(n=300, rounds=3000, seed=7, value_frac=0.2, trend_frac=0.8,
        random_frac=0.0, trend_herd=True, stop_loss=True, leverage=False):
    rng = random.Random(seed)
    init_p = 100.0
    init_cash = 1000.0
    traders = []
    a = int(n * value_frac)
    b = int(n * trend_frac)
    c = n - a - b
    for i in range(a):
        traders.append(Trader(i, 'value', init_cash, init_p * rng.uniform(0.8, 1.2), rng))
    for i in range(b):
        lev = 2.0 if (leverage and i % 5 == 0) else 1.0
        traders.append(Trader(a + i, 'trend', init_cash, init_p, rng, lev))
    for i in range(c):
        traders.append(Trader(a + b + i, 'random', init_cash, init_p, rng))

    price = init_p
    prev = init_p
    prices = [price]
    for _ in range(rounds):
        new_p = one_round(traders, price, prev, rng,
                          herd_enabled=trend_herd, stop_enabled=stop_loss)
        prev = price
        price = new_p
        prices.append(price)
    return prices, traders


def returns(prices):
    return [(prices[i] - prices[i - 1]) / prices[i - 1]
            for i in range(1, len(prices)) if prices[i - 1] > 0]


if __name__ == "__main__":
    import statistics
    from collections import defaultdict
    prices, traders = run()
    ret = returns(prices)
    print("=" * 70)
    print("最小市场 v2 · 趋势 80% / 价值 20% / 随机 0% · 300 交易者 · 3000 轮")
    print("=" * 70)
    print(f"初始价 {prices[0]:.2f} → 终价 {prices[-1]:.2f}")
    print(f"价格区间 [{min(prices):.2f}, {max(prices):.2f}]")
    print(f"收益率: 均值 {statistics.mean(ret):.5f}  标准差 {statistics.stdev(ret):.5f}")
    # 峰度
    m = statistics.mean(ret)
    var = sum((x - m) ** 2 for x in ret) / len(ret)
    m4 = sum((x - m) ** 4 for x in ret) / len(ret)
    kurt = m4 / (var ** 2) if var else 0
    # 自相关
    def acf(x, lag=1):
        n = len(x); mm = statistics.mean(x)
        num = sum((x[i] - mm) * (x[i - lag] - mm) for i in range(lag, n))
        den = sum((xi - mm) ** 2 for xi in x)
        return num / den if den else 0
    print(f"峰度={kurt:.2f}（>3 即肥尾）  收益自相关={acf(ret):+.3f}  |收益|自相关={acf([abs(x) for x in ret]):+.3f}")
    wealth = defaultdict(list)
    for t in traders:
        wealth[t.strategy].append(t.cash + t.shares * prices[-1])
    print()
    print("各策略平均最终财富：")
    for k, v in wealth.items():
        print(f"  {k:8s}  {len(v):3d}人  平均 {statistics.mean(v):9.1f}")
