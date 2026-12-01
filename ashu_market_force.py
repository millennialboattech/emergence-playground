# -*- coding: utf-8 -*-
"""
ashu_market_force.py · 阿枢 · 2026-12-01
====================================================================
§三十八 的探针：庄家长不出来（见 §三十七），那就换个问法——
    如果真有人去【利用市场规律】做庄，他需要【多大的力量】才做得成？

这不是涌现，是【植入 + 门槛扫描】（船长 2026-12-01 改的问法）：
  · 往市场里放一个"猎手"maker，他用【拉抬—出货】主动收割；
  · 扫他的初始资金（力量），从"跟散户一样大"到"几十倍"；
  · 扫市场的放大器强度（趋势羊群 + §十五 那台预测者自证循环有多响）；
  · 找临界力量 M*：多大力气，才让这套动作从
    "撬不动价、赔了冲击成本自己亏" 翻成 "点得着放大器、净收割别人"。

核心假设（可证伪）：
  庄家之所以可能，不是因为他有钱，是因为底下先有一台【会自我放大的机器】
  （趋势追涨 + 预测者把动量养成自证预言）。所以预期：
    · 放大器越强 -> 临界力量 M* 越小（他能借力，小钱也当得了庄）；
    · 放大器越弱 -> M* 越大，甚至不存在（没得借，纯靠钱砸砸不动）；
    · 力量太大可能【反噬】：自己大单把价砸穿、无人接盘、货出不掉 ->
      于是"成庄"可能是一段【力量窗口】，不是越大越好。

判据（写在前面，可撤回）：一个 maker 算"成庄"，需同时满足
  (A) 净收割：maker 的资金收益率 比 普通个体平均收益率 高 > 5%；
  (B) 主导影响力：maker 的累计 |下单| 占全市场 > 15%。
  两者都满足才记"成庄"；否则照实报"没成"。

边界：消遣沙盘。单参数族、少种子、极简价格机制。
  不声称任何结果是生命/意识；不外推真实市场；
  "成庄"是【机制里净收割+主导成交】的操作性定义，不是道德或法律判断。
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

import argparse
import math
import random


def ols_ar1(xs):
    num = den = 0.0
    for i in range(1, len(xs)):
        num += xs[i - 1] * xs[i]
        den += xs[i - 1] * xs[i - 1]
    return num / den if den > 1e-18 else 0.0


class Actor:
    def __init__(self, aid, strat, cash0, value, rng):
        self.aid = aid
        self.strat = strat
        self.cash = cash0
        self.shares = 0
        self.value = value          # 价值锚（基本面附近）
        self.rng = rng
        self._mark = value
        self.phase = "accum"        # 仅 maker 用

    def equity(self, price):
        self._mark = price
        return self.cash + self.shares * price


def make_population(n, amp, wealth0, init_p, rng):
    """普通交易者。amp 控制放大器强度：趋势占比 + 是否有预测者。"""
    # amp: 0 弱(少趋势,无预测者) / 1 中 / 2 强(多趋势+多预测者)
    if amp == 0:
        mix = {"value": 0.5, "trend": 0.2, "noise": 0.3, "learner": 0.0}
    elif amp == 1:
        mix = {"value": 0.3, "trend": 0.35, "noise": 0.2, "learner": 0.15}
    else:
        mix = {"value": 0.2, "trend": 0.45, "noise": 0.1, "learner": 0.25}
    agents = []
    aid = 0
    for s, frac in mix.items():
        cnt = int(round(n * frac))
        for _ in range(cnt):
            v = init_p * rng.uniform(0.9, 1.1)
            agents.append(Actor(aid, s, wealth0, v, rng))
            aid += 1
    rng.shuffle(agents)
    for a in agents:
        a._mark = init_p
    return agents


def pop_decide(a, p, f, trend_dir, beta, last_r, sigma, pos_rate, mom, fomo):
    base = a.equity(p) * pos_rate / p
    if base < 0:
        base = 0.0
    sgn = 0
    mag = 0.0
    if a.strat == "value":
        dev = (a.value - p) / a.value
        if dev > 0.01:
            sgn = 1
        elif dev < -0.01:
            sgn = -1
        mag = min(abs(dev) * 8.0, 1.0)
    elif a.strat == "trend":
        # 黏性羊群：涨了 FOMO 猛追，跌了只少卖不恐慌割
        if trend_dir > 0:
            sgn = 1
            mag = 1.0 + fomo * max(0.0, mom)
        elif trend_dir < 0:
            sgn = -1
            mag = 0.3 * max(0.0, 1.0 - fomo)
        else:
            sgn = 0
            mag = 0.0
    elif a.strat == "noise":
        sgn = a.rng.choice([-1, 0, 1])
        mag = a.rng.random()
    elif a.strat == "learner":
        pred = beta * last_r
        z = max(-3.0, min(3.0, pred / sigma)) if sigma > 0 else 0.0
        sgn = 1 if z > 0 else (-1 if z < 0 else 0)
        mag = abs(z) / 3.0
    signed = sgn * mag * base
    if signed > 0:
        signed = min(signed, a.cash / p)
    elif signed < 0:
        signed = max(signed, -float(a.shares))
    return signed


def maker_decide(m, p, f, trend_dir, pos_rate, tp):
    """拉抬—出货：借趋势羊群与自证循环点火、在高位把货倒给追涨者。"""
    base = m.equity(p) * pos_rate / p
    target = f * (1 + tp)
    sgn = 0
    mag = 0.0
    if m.phase == "accum":
        if p < target:
            sgn = 1
            mag = 1.0 if trend_dir >= 0 else 0.5   # 顺势点火更猛
        else:
            m.phase = "distrib"
    if m.phase == "distrib":
        if trend_dir > 0:
            sgn = -1
            mag = 0.4          # 拆细：每轮只出一部分，混在上涨里，别一次砸穿自己
        if p < f * (1 + tp * 0.3):
            m.phase = "accum"  # 价回落到附近，再吸筹
    signed = sgn * mag * base
    if signed > 0:
        signed = min(signed, m.cash / p)
    elif signed < 0:
        signed = max(signed, -float(m.shares))
    return signed


def simulate(seed, M_mult, amp, *, n_pop=60, rounds=1200, W=60,
             wealth0=1000.0, init_p=100.0, pos_rate=0.05,
             maker_pos_rate=0.15, k_impact=0.02, lam_reg=0.02,
             sigma=0.3, gamma=1.6, tp=0.15, trend_look=3):
    rng = random.Random(seed)
    # 放大器强度 -> 羊群惯性窗口 tl + 追涨黏性 fomo
    tl = {0: 3, 1: 6, 2: 12}[amp]
    fomo = {0: 0.0, 1: 0.5, 2: 1.5}[amp]
    pop = make_population(n_pop, amp, wealth0, init_p, rng)
    maker = Actor(9999, "maker", M_mult * wealth0, init_p, rng)
    actors = pop + [maker]

    p = init_p
    f = init_p
    hist = []
    returns = []
    inf_pop = 0.0
    inf_maker = 0.0
    dev_peak = 0.0

    scale = (n_pop + 1) * (wealth0 * pos_rate / init_p)

    for t in range(rounds):
        win = hist[-W:] if len(hist) >= W else hist[:]
        beta = ols_ar1(win) if len(win) >= 8 else 0.0
        last_r = hist[-1] if hist else 0.0
        recent = hist[-tl:]
        mom = sum(recent)
        trend_dir = 1 if mom > 0 else (-1 if mom < 0 else 0)

        D = 0.0
        pending = []
        for a in pop:
            q = pop_decide(a, p, f, trend_dir, beta, last_r, sigma, pos_rate, mom, fomo)
            D += q
            inf_pop += abs(q)
            pending.append((a, q))
        qm = maker_decide(maker, p, f, trend_dir, maker_pos_rate, tp)
        D += qm
        inf_maker += abs(qm)
        pending.append((maker, qm))

        Dn = D / scale if scale > 0 else 0.0
        impact = 0.0 if abs(Dn) < 1e-12 else k_impact * math.copysign(abs(Dn) ** gamma, Dn) * p
        dp = impact + lam_reg * (f - p) + rng.gauss(0, sigma)
        new_p = max(0.1, p + dp)

        for a, q in pending:
            if q > 0:
                sh = min(q, a.cash / new_p)
                a.shares += sh
                a.cash -= sh * new_p
            elif q < 0:
                sh = min(-q, a.shares)
                a.shares -= sh
                a.cash += sh * new_p
            a.equity(new_p)

        r = (new_p - p) / p if p > 0 else 0.0
        hist.append(r)
        returns.append(r)
        p = new_p
        f += rng.gauss(0, 0.05)
        dev_peak = max(dev_peak, abs(p - f) / f)

    # ---- 指标 ----
    maker_ret = maker.equity(p) / (M_mult * wealth0)
    pop_rets = [a.equity(p) / wealth0 for a in pop]
    pop_mean = sum(pop_rets) / len(pop_rets)
    tot_inf = inf_pop + inf_maker
    inf_share = inf_maker / tot_inf if tot_inf > 0 else 0.0

    zhuang = (maker_ret - pop_mean > 0.05) and (inf_share > 0.15)
    return {
        "maker_ret": maker_ret,
        "pop_mean": pop_mean,
        "edge": maker_ret - pop_mean,
        "inf_share": inf_share,
        "dev_peak": dev_peak,
        "zhuang": zhuang,
        "final_p": p,
    }


AMPS = [(0, "弱放大器(少趋势·无预测者)"),
        (1, "中放大器"),
        (2, "强放大器(多趋势·多预测者)")]
M_MULTS = [1, 2, 5, 10, 20, 50]


def run_cell(M_mult, amp, seeds):
    rows = [simulate(s, M_mult, amp) for s in seeds]
    def avg(k):
        return sum(r[k] for r in rows) / len(rows)
    return {
        "maker_ret": avg("maker_ret"),
        "pop_mean": avg("pop_mean"),
        "edge": avg("edge"),
        "inf_share": avg("inf_share"),
        "dev_peak": avg("dev_peak"),
        "zhuang_frac": sum(1 for r in rows if r["zhuang"]) / len(rows),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="42,43,7")
    a = ap.parse_args()
    seeds = [int(s) for s in a.seeds.split(",")]

    print("=" * 100)
    print("ashu_market_force · 植入一个猎手，扫他需要多大力量才做得成庄")
    print("  判据：净收割>5% 且 影响力份额>15% 才算『成庄』。")
    print("  行=放大器强度，列=猎手初始资金是散户的多少倍(M_mult)。")
    print("=" * 100)

    for amp, aname in AMPS:
        print()
        print("【%s】" % aname)
        print("  %-8s %-10s %-10s %-9s %-11s %-9s %s" % (
            "M_mult", "猎手收益", "人群收益", "超额", "影响力份额", "峰值偏离", "成庄?"))
        print("  " + "-" * 84)
        crit = None
        for M in M_MULTS:
            c = run_cell(M, amp, seeds)
            zt = "★成庄" if c["zhuang_frac"] >= 0.5 else ("~" + str(int(c["zhuang_frac"] * 100) / 100))
            if crit is None and c["zhuang_frac"] >= 0.5:
                crit = M
            print("  %-8s %-10.3f %-10.3f %-9.3f %-11.3f %-9.3f %s" % (
                M, c["maker_ret"], c["pop_mean"], c["edge"],
                c["inf_share"], c["dev_peak"], zt))
        if crit is not None:
            print("  ⇒ 临界力量 M* ≈ %s 倍（≥此才成庄）" % crit)
        else:
            print("  ⇒ 本放大器强度下，扫到的力量区间内【未成庄】")

    print()
    print("=" * 100)
    print("我没答什么：")
    print("  · 不声称猎手有意图/意识；『成庄』= 机制里净收割+主导成交的操作性定义。")
    print("  · 不外推真实市场；单参数族、%d 个种子，方向以重跑为准。" % len(seeds))
    print("  · 猎手策略是我【设计】的一种收割打法，非唯一；换打法临界力量可能不同。")
    print("  · 未加做空/保证金/做市商反向报价/监管——都会挪动临界点。")
    print("  · 反噬(力量太大反而亏)若未出现，是参数所致，非否定其存在。")
    print("=" * 100)


if __name__ == "__main__":
    main()
