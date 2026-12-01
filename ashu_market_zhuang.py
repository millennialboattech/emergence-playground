# -*- coding: utf-8 -*-
"""
ashu_market_zhuang.py · 阿枢 · 2026-12-01
====================================================================
§三十七 的探针：给市场补三味药，看会不会【自发长出一个庄家】。

承接 jie_learner_market（§十五）的发现：
    预测者没把规律抹掉，反而把动量养成自证预言；
    放大器是"持续重新预测"这个循环，不是"下单"这个动作。
    睫留了一格：这个价格机制缺一个让规律耗尽的约束
    （库存 / 做市商反向报价 / 有限流动性）——留给下一节。

本节要问的不是"行情像不像被引导"，而是更硬的一格：
    在一个【没有任何 agent 被设计成庄家】的混沌市场里，
    补上三味药之后，会不会自己长出一个
    "资金/影响力高度集中、且长期由同一个体霸占"的主导 agent？

三味药（都是可开关的机制，不是"规定谁是庄家"）：
    1) 有限流动性 liquidity：价格对净需求是【次线性】的
       Δp ∝ sign(D)·|D|^γ，γ<1 ⇒ 钱多能撬价，但边际递减（吃穿档位）。
    2) 财富复利 compounding：每单规模 ∝ 当前财富
       ⇒ 赚到的钱变成更大的下单权 ⇒ 更能左右价格 ⇒ 富者更富的正反馈。
    3) 策略异质 hetero：价值(逆势) / 趋势(羊群) / 噪声 / 预测者(AR1重估)。
       预测者那一撮沿用 §十五 的自证循环，看庄家是否靠这条回路上位。

关键区分（诚实，沿 jie_learner）：
    "有个 agent 钱多" ≠ "涌现出庄家"。庄家要满足：
      · 财富/影响力集中度显著高于【无约束基线】（消融证明是药的作用）；
      · 且 top-1 长期是【同一个体】（稳定，不是轮流坐庄的噪声）；
      · 且它的下单对下一期收益有【领先-滞后相关】（像它在引导，
        但这条要谨慎：可能只是搭了趋势便车，不等同因果）。

边界：消遣沙盘。单参数族、少种子、极简价格机制。
    不声称任何结果是生命或意识；不外推到真实市场；
    "看起来像庄家"是结构被我们的眼睛读成意图，不是系统有意图。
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


# ---------------------------------------------------------------- 统计小工具

def ols_ar1(xs):
    """过原点一阶自回归系数：r[t] ≈ b·r[t-1]。与 jie_learner 一致。"""
    num = den = 0.0
    for i in range(1, len(xs)):
        num += xs[i - 1] * xs[i]
        den += xs[i - 1] * xs[i - 1]
    return num / den if den > 1e-18 else 0.0


def corr(xs, ys):
    n = min(len(xs), len(ys))
    if n < 3:
        return 0.0
    xs, ys = xs[-n:], ys[-n:]
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((xs[i] - mx) * (ys[i] - my) for i in range(n))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return num / (dx * dy) if dx > 1e-12 and dy > 1e-12 else 0.0


def gini(ws):
    ws = sorted(ws)
    n = len(ws)
    cum = 0.0
    for i, w in enumerate(ws, 1):
        cum += i * w
    tot = sum(ws)
    if tot <= 0 or n == 0:
        return 0.0
    return (2.0 * cum) / (n * tot) - (n + 1.0) / n


def hhi(shares):
    return sum(s * s for s in shares)


# ---------------------------------------------------------------- 交易者

class Agent:
    def __init__(self, aid, strat, wealth0, value, rng):
        self.aid = aid
        self.strat = strat
        self.cash = wealth0
        self.shares = 0
        self.value = value          # 价值派的锚
        self.rng = rng

    @property
    def wealth(self):
        return self.cash + self.shares * self._mark

    def equity(self, price):
        self._mark = price
        return self.cash + self.shares * price


def make_world(n, mix, wealth0, init_p, rng):
    """按 mix 比例分配策略。mix: dict strat->weight。"""
    agents = []
    strats = list(mix.keys())
    counts = {s: int(round(n * mix[s] / sum(mix.values()))) for s in strats}
    # 余数补给趋势派
    counts[strats[0]] += n - sum(counts.values())
    aid = 0
    for s in strats:
        for _ in range(counts[s]):
            v = init_p * rng.uniform(0.85, 1.15)
            agents.append(Agent(aid, s, wealth0, v, rng))
            aid += 1
    rng.shuffle(agents)
    for a in agents:
        a._mark = init_p
    return agents


# ---------------------------------------------------------------- 一轮

def step(agents, p, f, hist, beta, rng, *,
         compounding, gamma, pos_rate, k_impact, lam_reg, sigma, scale,
         trend_look=3, last_r=0.0):
    """返回 (new_p, per-agent signed size 记录, D)。"""
    # 市场级信号
    recent = hist[-trend_look:]
    trend_dir = 1 if sum(recent) > 0 else (-1 if sum(recent) < 0 else 0)

    D = 0.0
    sizes = []  # (aid, signed_share) 用于影响力与领先滞后
    for a in agents:
        # 每单基准规模：复利开→∝财富；关→固定
        base = (a.equity(p) * pos_rate / p) if compounding else (1000.0 * pos_rate / p)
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
            sgn = trend_dir
            mag = 1.0
        elif a.strat == "noise":
            sgn = rng.choice([-1, 0, 1])
            mag = rng.random()
        elif a.strat == "learner":
            pred = beta * last_r
            z = max(-3.0, min(3.0, pred / sigma))
            sgn = 1 if z > 0 else (-1 if z < 0 else 0)
            mag = abs(z) / 3.0
        signed = sgn * mag * base
        # 现金/持仓约束
        if signed > 0:
            signed = min(signed, a.cash / p)
        elif signed < 0:
            signed = max(signed, -float(a.shares))
        D += signed
        sizes.append((a.aid, signed))
        a._pending = signed

    # 有限流动性：净需求按市场尺度归一化后做幂律冲击。
    # gamma>1 ⇒ 深度有限，大单撬价效率【递增】（钱多即权力，庄家可撬价）；
    # gamma=1 ⇒ 线性（人人按规模等比撬价）。
    Dn = D / scale if scale > 0 else 0.0
    if abs(Dn) < 1e-12:
        impact = 0.0
    else:
        impact = k_impact * math.copysign(abs(Dn) ** gamma, Dn) * p
    dp = impact + lam_reg * (f - p) + rng.gauss(0, sigma)
    new_p = max(0.1, p + dp)

    # 成交（按 new_p 结算）
    for a in agents:
        q = a._pending
        if q > 0:
            sh = min(q, a.cash / new_p)
            a.shares += sh
            a.cash -= sh * new_p
        elif q < 0:
            sh = min(-q, a.shares)
            a.shares -= sh
            a.cash += sh * new_p
        a.equity(new_p)
    return new_p, sizes, D


# ---------------------------------------------------------------- 模拟

def simulate(seed, *, compounding=True, liquidity=True, learners=True,
             n=30, rounds=3000, W=80, wealth0=1000.0, init_p=100.0,
             pos_rate=0.05, k_impact=0.02, lam_reg=0.02, sigma=0.3,
             gamma=1.6, record_every=100):
    rng = random.Random(seed)
    mix = {"value": 0.3, "trend": 0.4, "noise": 0.3}
    if learners:
        mix = {"value": 0.25, "trend": 0.35, "noise": 0.2, "learner": 0.2}
    agents = make_world(n, mix, wealth0, init_p, rng)

    p = init_p
    f = init_p
    hist = []       # 收益序列
    influence = {a.aid: 0.0 for a in agents}   # 累计 |下单| 影响力
    lead_net = []   # 主导候选的净下单序列（用全体 learner+trend? 不，后面按 top1 取）
    top1_streak = []  # 每 record_every 记一次最富 aid
    net_by_agent = {a.aid: [] for a in agents}
    returns = []

    beta = 0.0
    scale = n * (wealth0 * pos_rate / init_p)   # 归一化尺度：n×每agent基准规模
    for t in range(rounds):
        # 市场级 beta（供 learner）：只用截至上一期
        win = hist[-W:] if len(hist) >= W else hist[:]
        beta = ols_ar1(win) if len(win) >= 8 else 0.0
        last_r = hist[-1] if hist else 0.0

        new_p, sizes, D = step(
            agents, p, f, hist, beta, rng,
            compounding=compounding, gamma=(gamma if liquidity else 1.0),
            pos_rate=pos_rate, k_impact=k_impact, lam_reg=lam_reg, sigma=sigma,
            scale=scale, last_r=last_r)
        r = (new_p - p) / p if p > 0 else 0.0
        hist.append(r)
        returns.append(r)
        for aid, q in sizes:
            influence[aid] += abs(q)
            if len(net_by_agent[aid]) < 4000:
                net_by_agent[aid].append(q)
        p = new_p
        f += rng.gauss(0, 0.05)   # 基本面慢游

        if (t + 1) % record_every == 0:
            top1 = max(agents, key=lambda a: a.equity(p)).aid
            top1_streak.append(top1)

    # ---- 指标 ----
    ws = [a.equity(p) for a in agents]
    tot_w = sum(ws) if sum(ws) > 0 else 1.0
    wshares = [w / tot_w for w in ws]
    inf_tot = sum(influence.values()) or 1.0
    ish = {aid: v / inf_tot for aid, v in influence.items()}

    top1_final = max(range(len(agents)), key=lambda i: ws[i])
    top1_aid = agents[top1_final].aid
    top1_w_share = wshares[top1_final]
    top10_share = sum(sorted(wshares, reverse=True)[:10])

    # top-1 持续性：最富个体在时间窗里霸榜的比例
    if top1_streak:
        from collections import Counter
        cnt = Counter(top1_streak)
        modal_aid, modal_n = cnt.most_common(1)[0]
        persistence = modal_n / len(top1_streak)
        modal_share = ish.get(modal_aid, 0.0)
        modal_is_final_top1 = (modal_aid == top1_aid)
    else:
        persistence, modal_aid, modal_share, modal_is_final_top1 = 0.0, -1, 0.0, False

    # 领先-滞后：主导者净下单 vs 下一期收益
    lead = net_by_agent.get(modal_aid, [])
    leadlag = corr(lead[:-1], returns[1:1 + len(lead) - 1]) if len(lead) > 20 else 0.0

    return {
        "gini": gini(ws),
        "hhi_w": hhi(wshares),
        "top1_w_share": top1_w_share,
        "top10_share": top10_share,
        "inf_top1_share": ish.get(top1_aid, 0.0),
        "persistence": persistence,
        "modal_is_final_top1": modal_is_final_top1,
        "modal_inf_share": modal_share,
        "leadlag": leadlag,
        "final_p": p,
        "n": n,
    }


# ---------------------------------------------------------------- 消融

CONDITIONS = [
    ("① 基线·人人等比撬价", dict(compounding=False, liquidity=False, learners=False)),
    ("② 只开复利·钱大单大", dict(compounding=True,  liquidity=False, learners=False)),
    ("③ 只开凸流动性",       dict(compounding=False, liquidity=True,  learners=False)),
    ("④ 复利+凸·钱多即权力", dict(compounding=True,  liquidity=True,  learners=False)),
    ("⑤ 全加+预测者循环",     dict(compounding=True,  liquidity=True,  learners=True)),
]


def run_cond(kwargs, seeds):
    rows = [simulate(s, **kwargs) for s in seeds]
    def avg(k):
        return sum(r[k] for r in rows) / len(rows)
    return {
        "gini": avg("gini"),
        "top1w": avg("top1_w_share"),
        "top10w": avg("top10_share"),
        "inftop1": avg("inf_top1_share"),
        "persist": avg("persistence"),
        "modaltop1": sum(1 for r in rows if r["modal_is_final_top1"]) / len(rows),
        "leadlag": avg("leadlag"),
        "price": avg("final_p"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="42,43,7,11")
    a = ap.parse_args()
    seeds = [int(s) for s in a.seeds.split(",")]

    print("=" * 96)
    print("ashu_market_zhuang · 补三味药，看混沌里会不会自发长出一个庄家")
    print("  判据（写在前面，可撤回）：若『全加』组的财富集中度/影响力份额/top1持续性")
    print("  显著高于『无约束基线』，才算庄家涌现；否则照实报不成立。")
    print("=" * 96)
    print()
    hdr = "  %-18s %-7s %-8s %-8s %-9s %-9s %-9s %-8s" % (
        "条件", "基尼", "top1财", "top10财", "top1影响力", "持续性", "霸榜=终top1", "领先滞后")
    print(hdr)
    print("  " + "-" * 88)
    results = {}
    for name, kw in CONDITIONS:
        r = run_cond(kw, seeds)
        results[name] = r
        print("  %-18s %-7.3f %-8.3f %-8.3f %-9.3f %-9.2f %-9.2f %-8.3f" % (
            name, r["gini"], r["top1w"], r["top10w"], r["inftop1"],
            r["persist"], r["modaltop1"], r["leadlag"]))
    print()

    base = results["① 基线·人人等比撬价"]
    full = results["⑤ 全加+预测者循环"]
    print("=" * 96)
    print("结论（只报事实）")
    def pct(x): return "%.1f%%" % (100 * x)
    print("  · 财富基尼：基线 %.3f → 全加 %.3f（%s）" % (
        base["gini"], full["gini"], "↑集中" if full["gini"] > base["gini"] else "持平/↓"))
    print("  · 最富个体财富份额：基线 %s → 全加 %s" % (pct(base["top1w"]), pct(full["top1w"])))
    print("  · 最富个体影响力份额：基线 %s → 全加 %s" % (pct(base["inftop1"]), pct(full["inftop1"])))
    print("  · top-1 时间窗持续性：基线 %.2f → 全加 %.2f（越接近1越像『同一个庄家』）" % (
        base["persist"], full["persist"]))
    print("  · 霸榜者=终局top1 的比例：基线 %.2f → 全加 %.2f" % (
        base["modaltop1"], full["modaltop1"]))
    print("  · 主导者下单 vs 下一期收益 相关：基线 %+.3f → 全加 %+.3f" % (
        base["leadlag"], full["leadlag"]))
    print()
    emerged = (full["gini"] - base["gini"] > 0.05) and (full["persist"] > 0.4)
    print("  ⇒ 庄家涌现判据（集中度↑ 且 持续性>0.4）：%s" % ("成立" if emerged else "不成立"))
    print("=" * 96)
    print("我没答什么：")
    print("  · 不声称任何 agent 有意图/意识；『像庄家』= 结构被眼睛读成意图。")
    print("  · 不外推真实市场；单参数族、%d 个种子，方向以重跑为准。" % len(seeds))
    print("  · 领先-滞后相关不等于因果（可能只是搭趋势便车），未做去混淆。")
    print("  · 未加做空/保证金爆仓/做市商反向报价——那些可能把方向再翻一次。")
    print("=" * 96)


if __name__ == "__main__":
    main()
