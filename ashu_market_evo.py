# -*- coding: utf-8 -*-
"""
ashu_market_evo.py · 阿枢 · 2026-12-01
====================================================================
§三十九 的探针：换轴——让交易者【会学、会变、会进化】，再看庄家。

船长 2026-12-01 两句定调：
  (1) 做庄不是"拉直一根、到顶、一次倒货"的笨贼；真实是【钓鱼】——
      拉高过程反复折腾（晃得像真趋势）、还没到顶就借趋势偷偷出货
      （货藏在上涨里出）、跌时反弹一下诱多（鱼饵一抖，鱼又咬钩）。
  (2) 交易者太傻，必须让他们【会进化】——这才是真正的换轴。

本版做法（守住"不设计死一个庄家"的红线）：
  不再单独塞一个 maker。把"钓鱼庄家 fishing"和"学乖免疫 dodger"
  连同 value/trend/noise，一起放进【会进化的策略池】，
  用复制子动力学（谁最近赚钱，谁被复制、占比涨）+ 变异，让策略分布
  自己演化。庄家若出现，是【进化选择】赢出来的生态位，不是塞进去的。

看三件事（可证伪，方向以跑出来为准，不预设一定涌现）：
  · 庄家涌现？  fishing 终态占比 > 初始占比，且多种子一致。
  · 吃光韭菜后饿死？ fishing 先涨、把 trend 吃崩，随后自己回落（先峰后落）。
  · 进化出免疫？ dodger 占比随时间上升，把 fishing 压回去。
  · 红皇后？    占比长期震荡、谁都不稳——捕食者与猎物共同进化、原地奔跑。

边界：消遣沙盘。单参数族、少种子、极简价格机制。
  不声称任何结果是生命/意识；不外推真实市场；
  "庄家/收割"是【机制里净赚+主导成交】的操作性定义，非道德或法律判断。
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
from collections import defaultdict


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
        self.value = value
        self.rng = rng
        self._mark = value
        self.phase = "accum"
        self.target = value
        self.init_w = cash0
        self.eq_prev = cash0

    def equity(self, price):
        self._mark = price
        return self.cash + self.shares * price


STRATS = ["value", "trend", "noise", "fishing", "dodger"]
INIT_MIX = {"value": 0.25, "trend": 0.40, "noise": 0.15, "fishing": 0.10, "dodger": 0.10}

# 参数
POS = 0.05
POS_F = 0.12
FOMO = 0.8
TP = 0.15
K_IMPACT = 0.02
LAM_REG = 0.02
SIGMA = 0.3
GAMMA = 1.6
ETA = 8.0
MUT = 0.03


def make_population(n, wealth0, init_p, rng):
    agents = []
    aid = 0
    for s, frac in INIT_MIX.items():
        for _ in range(int(round(n * frac))):
            v = init_p * rng.uniform(0.9, 1.1)
            agents.append(Actor(aid, s, wealth0, v, rng))
            aid += 1
    while len(agents) < n:
        agents.append(Actor(aid, "noise", wealth0, init_p, rng)); aid += 1
    rng.shuffle(agents)
    for a in agents:
        a._mark = init_p
    return agents


def fishing_decide(a, p, f, trend_dir, rng):
    base = a.equity(p) * POS_F / p
    signed = 0.0
    if a.phase == "accum":
        signed = base
        if a.shares * p >= 0.6 * a.init_w:
            a.phase = "pump"
            a.target = f * (1 + TP)
    elif a.phase == "pump":
        net_buy = base * 0.8
        stealth = a.shares * 0.05          # 还没到顶，偷偷把货出在上涨里
        signed = net_buy - stealth
        if p >= a.target:
            a.phase = "dump"
    else:  # dump
        if trend_dir < 0 and rng.random() < 0.25:
            signed = base * 0.5           # 跌中反弹诱多，鱼饵一抖
        else:
            signed = -a.shares * 0.12
        if a.shares * p < 5:
            a.phase = "accum"
    return signed


def decide(a, p, f, trend_dir, beta, last_r, mom, rng):
    if a.strat == "fishing":
        signed = fishing_decide(a, p, f, trend_dir, rng)
    else:
        base = a.equity(p) * POS / p
        if base < 0:
            base = 0.0
        sgn, mag = 0, 0.0
        if a.strat == "value":
            dev = (a.value - p) / a.value
            if dev > 0.01: sgn = 1
            elif dev < -0.01: sgn = -1
            mag = min(abs(dev) * 8.0, 1.0)
        elif a.strat == "trend":
            if trend_dir > 0: sgn = 1; mag = 1.0 + FOMO * max(0.0, mom)
            elif trend_dir < 0: sgn = -1; mag = 0.3 * max(0.0, 1.0 - FOMO)
        elif a.strat == "noise":
            sgn = rng.choice([-1, 0, 1]); mag = rng.random()
        elif a.strat == "dodger":
            # 学乖的：绝不追涨，只在便宜时买、明显贵时卖，中间不动
            if p < a.value * 0.98: sgn = 1; mag = 1.0
            elif p > a.value * 1.05: sgn = -1; mag = 1.0
        signed = sgn * mag * base
    if signed > 0:
        signed = min(signed, a.cash / p)
    elif signed < 0:
        signed = max(signed, -float(a.shares))
    return signed


def evolve(agents, p, rng):
    """复制子动力学：按各策略最近收益重分配占比 + 变异。"""
    ret_by = defaultdict(list)
    for a in agents:
        eq = a.equity(p)
        if a.eq_prev > 1e-9:
            ret_by[a.strat].append(eq / a.eq_prev - 1.0)
        a.eq_prev = eq
    mean_ret = {s: (sum(v) / len(v) if v else 0.0) for s, v in ret_by.items()}
    cur = defaultdict(int)
    for a in agents:
        cur[a.strat] += 1
    n = len(agents)
    # 新权重 ∝ 旧占比 × exp(eta·收益)
    weights = {}
    for s in STRATS:
        share = cur[s] / n
        weights[s] = max(share, 1.0 / n) * math.exp(ETA * mean_ret.get(s, 0.0))
    tot = sum(weights.values())
    probs = {s: weights[s] / tot for s in STRATS}
    # 按新占比重贴策略（带钱改行，重置做庄状态）
    pool = []
    for s in STRATS:
        pool += [s] * int(round(probs[s] * n))
    while len(pool) < n:
        pool.append(rng.choice(STRATS))
    pool = pool[:n]
    rng.shuffle(pool)
    for a, s in zip(agents, pool):
        a.strat = s
        a.phase = "accum"
        a.target = a.value
        a.init_w = a.equity(p)
    # 变异：小概率随机换
    for a in agents:
        if rng.random() < MUT:
            a.strat = rng.choice(STRATS)
            a.phase = "accum"
            a.init_w = a.equity(p)
    return mean_ret


def simulate(seed, n=60, rounds=3000, G=50, W=60, wealth0=1000.0, init_p=100.0,
             trend_look=8):
    rng = random.Random(seed)
    agents = make_population(n, wealth0, init_p, rng)
    p = init_p
    f = init_p
    hist = []
    scale = n * (wealth0 * POS / init_p)
    traj = []          # 每进化步的占比快照
    last_mean_ret = {} # 最近一个进化周期各策略平均收益
    dev_peak = 0.0

    for t in range(rounds):
        win = hist[-W:] if len(hist) >= W else hist[:]
        beta = ols_ar1(win) if len(win) >= 8 else 0.0
        last_r = hist[-1] if hist else 0.0
        recent = hist[-trend_look:]
        mom = sum(recent)
        trend_dir = 1 if mom > 0 else (-1 if mom < 0 else 0)

        D = 0.0
        pending = []
        for a in agents:
            q = decide(a, p, f, trend_dir, beta, last_r, mom, rng)
            D += q
            pending.append((a, q))

        Dn = D / scale if scale > 0 else 0.0
        impact = 0.0 if abs(Dn) < 1e-12 else K_IMPACT * math.copysign(abs(Dn) ** GAMMA, Dn) * p
        dp = impact + LAM_REG * (f - p) + rng.gauss(0, SIGMA)
        new_p = max(0.1, p + dp)
        for a, q in pending:
            if q > 0:
                sh = min(q, a.cash / new_p); a.shares += sh; a.cash -= sh * new_p
            elif q < 0:
                sh = min(-q, a.shares); a.shares -= sh; a.cash += sh * new_p
            a.equity(new_p)
        r = (new_p - p) / p if p > 0 else 0.0
        hist.append(r)
        p = new_p
        f += rng.gauss(0, 0.05)
        dev_peak = max(dev_peak, abs(p - f) / f)

        if (t + 1) % G == 0:
            mean_ret = evolve(agents, p, rng)
            last_mean_ret = mean_ret
            cnt = defaultdict(int)
            for a in agents:
                cnt[a.strat] += 1
            traj.append({s: cnt[s] / n for s in STRATS})

    # 终态
    final_ret = {s: last_mean_ret.get(s, 0.0) for s in STRATS}
    cnt = defaultdict(int)
    for a in agents:
        cnt[a.strat] += 1
    final_share = {s: cnt[s]/n for s in STRATS}
    return {"traj": traj, "final_share": final_share, "final_ret": final_ret,
            "dev_peak": dev_peak, "final_p": p}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="42,43,7,11,5")
    a = ap.parse_args()
    seeds = [int(s) for s in a.seeds.split(",")]

    print("=" * 100)
    print("ashu_market_evo · 让交易者会进化，看庄家会不会作为生态位自己长出来")
    print("  初始占比: value .25 trend .40 noise .15 fishing .10 dodger .10")
    print("  判据：fishing 终态占比 > 0.10(初始) 且多种子一致 => 庄家生态位涌现。")
    print("=" * 100)

    runs = [simulate(s) for s in seeds]

    # 平均占比轨迹（按进化步）
    max_len = max(len(r["traj"]) for r in runs)
    print("\n【策略占比随进化步的轨迹】(每步=50轮; 抽样打印)")
    print("  %-6s %-8s %-8s %-9s %-9s" % ("步", "trend", "fishing", "dodger", "value"))
    step_marks = sorted(set([0, max_len//4, max_len//2, 3*max_len//4, max_len-1]))
    for si in step_marks:
        row = defaultdict(list)
        for r in runs:
            if si < len(r["traj"]):
                for s in STRATS:
                    row[s].append(r["traj"][si][s])
        def m(s): return sum(row[s])/len(row[s]) if row[s] else 0.0
        print("  %-6d %-8.2f %-8.2f %-9.2f %-9.2f" % (si, m("trend"), m("fishing"), m("dodger"), m("value")))

    print("\n【终态 · 多种子均值】")
    print("  %-9s %-10s %-10s" % ("策略", "终态占比", "终态收益"))
    for s in STRATS:
        sh = sum(r["final_share"][s] for r in runs)/len(runs)
        rt = sum(r["final_ret"].get(s, 0.0) for r in runs)/len(runs)
        print("  %-9s %-10.3f %-10.3f" % (s, sh, rt))

    fish0 = INIT_MIX["fishing"]
    fish_f = sum(r["final_share"]["fishing"] for r in runs)/len(runs)
    fish_peak = sum(max((tr["fishing"] for tr in r["traj"]), default=0.0) for r in runs)/len(runs)
    dod_f = sum(r["final_share"]["dodger"] for r in runs)/len(runs)
    trend_f = sum(r["final_share"]["trend"] for r in runs)/len(runs)
    print("\n" + "=" * 100)
    print("结论（只报事实）")
    print("  · fishing 占比：初始 %.2f → 峰值 %.2f → 终态 %.2f" % (fish0, fish_peak, fish_f))
    print("  · trend(韭菜) 终态 %.2f（初始 %.2f）；dodger(免疫) 终态 %.2f（初始 %.2f）" % (
        trend_f, INIT_MIX["trend"], dod_f, INIT_MIX["dodger"]))
    emerged = fish_f > fish0 and all(r["final_share"]["fishing"] > fish0 for r in runs)
    print("  ⇒ 庄家生态位涌现判据（终态>初始 且 多种子一致）：%s" % ("成立" if emerged else "不成立"))
    if fish_peak > fish0 and fish_f < fish_peak:
        print("  · 但 fishing 先峰后落 → 疑似『吃光韭菜后自己饿死 / 被免疫压制』，非稳定占优。")
    print("=" * 100)
    print("我没答什么：")
    print("  · 不声称任何策略有意图/意识；『庄家』= 机制里净赚+主导成交的操作性定义。")
    print("  · 不外推真实市场；单参数族、%d 个种子，方向以重跑为准。" % len(seeds))
    print("  · 复制子选择强度 ETA、变异 MUT、fishing/dodger 规则都是我【设计】的；")
    print("    换这些设定，生态位结局可能不同。")
    print("  · 未加做空/保证金/做市商/监管；进化只发生在策略层，未进化到『规则』层。")
    print("=" * 100)


if __name__ == "__main__":
    main()
