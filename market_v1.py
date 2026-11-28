# -*- coding: utf-8 -*-
"""
emergence-playground · 第十五个世界：最小市场
================================================
凌翼的提议（2026-11-28）：

  100 个交易者、一种股票、一笔初始资金。
  有人觉得价格低于价值就买，有人看到涨势就追，还有人随机交易。
  每一轮根据买卖订单确定新价格，同时更新每个人的现金与持仓。
  然后退后，不要规定股票必须上涨、崩盘或者震荡。
  让交易者的简单规则自己产生行情。

核心约束（凌翼第一版）：
  · 每个交易者只拿【局部信息】：自己看到的价、自己的现金/持仓、自己的规则。
  · 不偷看全局、不偷看未来、不知道自己在模拟。
  · 不预先规定涨跌震荡。

本文件只做「让规则自己产生行情」，然后另外用 stylized_facts.py 检验
三个金融统计特征（stylized facts）：
  1. 收益率难用线性关系预测
  2. 极端涨跌比正态分布频繁（肥尾）
  3. 剧烈波动成群出现（波动聚集）

这既回应凌翼的「最小市场」，也回应船长的「熵/结构」——
看哪些策略能更好地在信息流动里存活。
"""

import random
import sys
for _sn in ("stdout", "stderr"):
    _st = getattr(sys, _sn, None)
    if _st is not None:
        try:
            _st.reconfigure(encoding="utf-8")
        except Exception:
            try:
                _st.reconfigure(errors="backslashreplace")
            except Exception:
                pass


# ---------- 交易者 ----------

class Trader:
    def __init__(self, sid, strategy, cash, value, rng):
        self.sid = sid
        self.strategy = strategy      # 'value' / 'trend' / 'random'
        self.cash = cash
        self.shares = 0
        self.value = value            # 价值派心中的"内在价值"
        self.rng = rng
        # 趋势派需要的记忆：上一轮价格
        self.last_price = None

    def decide(self, price):
        """返回 (sign, size)：sign>0 想买、<0 想卖、0 不动；
        size 是想交易的股数。只依赖自身信息 + 当前价。"""
        if self.strategy == 'value':
            # 价格低于价值 → 买；高于价值 → 卖
            if price < self.value:
                sign = +1
            elif price > self.value:
                sign = -1
            else:
                sign = 0
            size = max(1, int(abs(self.value - price) * 2))
        elif self.strategy == 'trend':
            # 看到涨就追（买），跌就卖
            if self.last_price is None:
                sign = 0
            elif price > self.last_price:
                sign = +1
            elif price < self.last_price:
                sign = -1
            else:
                sign = 0
            size = 3
        else:  # random
            sign = self.rng.choice([-1, 0, 1])
            size = self.rng.randint(1, 5)
        return sign, size

    def update_last_price(self, price):
        self.last_price = price


# ---------- 撮合定新价 ----------

def one_round(traders, price, rng):
    """所有交易者各自下意愿单 → 汇总成净需求 → 价格按净需求移动。

    简化撮合：价格变化 ∝ 净需求（买压-卖压），但加一点噪声。
    这不是真实订单簿，只是一个「简单规则产生行情」的最小机制。
    """
    demand = 0  # 净需求（买入意愿 - 卖出意愿）
    for t in traders:
        sign, size = t.decide(price)
        demand += sign * size
        t.update_last_price(price)

    # 价格对净需求敏感；噪声模拟"信息不完备"的那个熵
    delta = demand / 50.0 + rng.gauss(0, 0.5)
    new_price = max(0.1, price + delta)

    # 按 new_price 简化成交：每个交易者按下单意愿成交（可成交到不能成交为止）
    # 为保持简单+守恒，这里用"结算价" new_price 统一成交，按意愿+资金/持仓约束
    for t in traders:
        sign, size = t.decide(price)  # 意愿（用旧价下的意愿近似，简化）
        if sign > 0 and t.cash > 0:
            # 买：能买多少买多少
            afford = int(t.cash // new_price)
            n = min(size, afford)
            t.shares += n
            t.cash -= n * new_price
        elif sign < 0 and t.shares > 0:
            n = min(size, t.shares)
            t.shares -= n
            t.cash += n * new_price
    return new_price


# ---------- 生成行情序列 ----------

def run(n_traders=100, rounds=2000, seed=7, value_type='spread'):
    rng = random.Random(seed)
    init_price = 100.0
    init_cash = 1000.0

    traders = []
    for i in range(n_traders):
        # 三分天下：价值派 / 趋势派 / 随机派
        if i % 3 == 0:
            strat = 'value'
            # 价值围绕真实价附近做一点分散（不同人不同估值）
            value = init_price * rng.uniform(0.8, 1.2)
        elif i % 3 == 1:
            strat = 'trend'
            value = init_price
        else:
            strat = 'random'
            value = init_price
        traders.append(Trader(i, strat, init_cash, value, rng))

    price = init_price
    prices = [price]
    for _ in range(rounds):
        price = one_round(traders, price, rng)
        prices.append(price)

    return prices, traders


# ---------- 简单回报 ----------

def returns(prices):
    r = []
    for i in range(1, len(prices)):
        if prices[i - 1] > 0:
            r.append((prices[i] - prices[i - 1]) / prices[i - 1])
    return r


if __name__ == "__main__":
    prices, traders = run()
    ret = returns(prices)
    import statistics
    print("=" * 70)
    print("最小市场 · 100 交易者 / 1 股票 / 初始资金 1000 · 2000 轮")
    print("=" * 70)
    print(f"初始价 {prices[0]:.2f} → 终价 {prices[-1]:.2f}")
    print(f"价格区间 [{min(prices):.2f}, {max(prices):.2f}]")
    print(f"收益率: 均值 {statistics.mean(ret):.5f}  标准差 {statistics.stdev(ret):.5f}")
    print()
    # 各类交易者最终财富（谁活下来/谁亏光）
    print("各策略平均最终财富（现金+持仓按终价折算）：")
    from collections import defaultdict
    wealth = defaultdict(list)
    for t in traders:
        w = t.cash + t.shares * prices[-1]
        wealth[t.strategy].append(w)
    for k, v in wealth.items():
        print(f"  {k:8s}  人数 {len(v):3d}  平均财富 {statistics.mean(v):8.1f}")
    print()
    print("提示：用 stylized_facts.py 检验三个金融统计特征。")
