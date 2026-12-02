# -*- coding: utf-8 -*-
"""
ashu_market_blank.py · 阿枢 · 2026-12-02
====================================================================
§四十 的探针：最干净的一版地基——【连策略都不预设】。

船长 2026-12-01/02 的定调：
  这个游戏想试的就是「一条简单规则能不能长出复杂结构」。
  股市那条规则简单到极致——「每个人进来都想赚钱」。
  昨天那版（§三十九）我还是【先发了策略标签】（fishing/dodger/value…）
  再让它们进化。船长要的是更狠的一版：
  只撒一把【一模一样的逐利者】，从同一个空白出发，
  全凭盈亏，看「活法」会不会【自己分化】出来。

本版做法（守住「不设计死任何策略」的红线）：
  · 每个交易者 = 一台空白线性脑子 w（初始全 0，人人相同，只差探索噪声）。
  · 脑子只做一件事：把【人人都算得出】的市场特征 x 打成分 → 买/卖。
    特征里没有我钦定的「价值派/趋势派」，只有原料：
      dev  = 价格相对【自己维护的价格信念 EMA】的偏离（低买/高卖的原料）
      mom  = 近期动量（追涨/杀跌的原料）
      pos  = 自己当前仓位方向（能依赖自身持仓——「出货」的原料）
      vol  = 近期波动（避险的原料）
      bias = 常数（整体多空偏好）
  · 学习（盈亏驱动，非监督）：REINFORCE-lite——这步赚了钱，
    就把「导致这步动作的那些特征」的权重往同向推；亏了往反向推。
  · 种群进化（可选）：每 G 步，让最赚的几台的脑子被最亏的几台【抄走+手抖】。
  策略从哪来？——从各自的账本里长出来，不是我发的。

看三件事（可证伪，方向以跑出来为准）：
  · 分化？  w 从 0 长开；且 dev/mom 权重【两极散开】（有人学成抄底、有人学成追涨）。
  · 收割者？ 少数个体【稳定跑赢人群】（top 超额>0 且基尼自发抬升）。
  · 红皇后？ 各簇占比随时间震荡，谁都不稳。

边界：消遣沙盘。单参数族、少种子、极简脑子（线性、短时记忆）。
  不声称任何结果是生命/意识；不外推真实市场；
  「收割/庄家」是【机制里净赚+主导成交】的操作性定义，非道德/法律判断。
  ⚠ 诚实预警：线性瞬时脑子【没有多步记忆】，很可能学不出「拉抬—出货」
    这种时序阴谋；若如此，那本身就是结论——「分化出风格」易，
    「进化出会做局的多步策略」难，得另加记忆/状态才行。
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

# ---- 特征名（顺序即权重维度）----
FEATS = ["dev", "mom", "pos", "vol", "bias"]
NF = len(FEATS)

# ---- 参数 ----
N = 60                 # 交易者数
ROUNDS = 4000
WEALTH0 = 1000.0
INIT_P = 100.0
POS = 0.06             # 单次下单占净值的仓位比例
K_IMPACT = 0.02        # 凸冲击系数
GAMMA = 1.6            # 流动性凸度（>1：钱大撬价效率递增）
LAM_REG = 0.02         # 均值回归
SIGMA = 0.3            # 价格噪声
ALPHA = 0.12           # 学习率（配合下面的 advantage 归一化，尺度无关）
EXPLORE = 0.4          # 探索高斯噪声
EMA_A = 0.05           # 价格信念 EMA 速率
DRIFT_RHO = 0.9        # 基本面趋势持续性（>0 才让动量【可被学】）
RBASE = 0.1            # 每台脑子自估的收益基线 EMA（降 advantage 方差）
MOM_LOOK = 8           # 动量窗口
G = 50                 # 种群模仿周期
COPY_K = 3             # 每周期最赚的前几名可被抄
COPY_RATE = 0.15       # 每台被抄的概率
MUT = 0.08             # 抄写时的手抖（变异）


class Blank:
    """一台空白线性脑子。起点 w=0，全靠盈亏爬。"""
    __slots__ = ("aid", "w", "cash", "shares", "p_ref", "eq_prev", "init_w", "r_ema", "adv_scale")

    def __init__(self, aid, cash0, init_p):
        self.aid = aid
        self.w = [0.0] * NF          # 人人相同的空白起点
        self.cash = cash0
        self.shares = 0.0
        self.p_ref = init_p          # 自己的价格信念（EMA），非外部真值
        self.eq_prev = cash0
        self.init_w = cash0
        self.r_ema = 0.0             # 自估收益基线（advantage 用）
        self.adv_scale = 1e-6        # |advantage| 的 EMA（归一化用）

    def equity(self, p):
        return self.cash + self.shares * p

    def features(self, p, mom, vol):
        dev = (p - self.p_ref) / self.p_ref if self.p_ref > 1e-9 else 0.0
        pos = math.tanh(self.shares * p / (self.equity(p) + 1e-9))
        return {
            "dev": _clip(dev, -1, 1),
            "mom": _clip(mom, -1, 1),
            "pos": pos,
            "vol": _clip(vol, 0, 1),
            "bias": 1.0,
        }

    def act(self, x, rng):
        score = sum(self.w[i] * x[FEATS[i]] for i in range(NF))
        clean = _clip(score, -1.0, 1.0)
        noisy = clean + rng.gauss(0.0, EXPLORE)   # 探索：空白脑子靠噪声试路
        return _clip(noisy, -1.0, 1.0), clean


def _clip(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def simulate(seed, copy_pool=True):
    rng = random.Random(seed)
    agents = [Blank(i, WEALTH0, INIT_P) for i in range(N)]
    p = INIT_P
    f = INIT_P                       # 慢漂的基本面（内部用，不给 agent 看）
    drift = 0.0                      # 基本面趋势的惯性（AR(1)）
    hist = []
    scale = N * (WEALTH0 * POS / INIT_P)

    traj = []            # 每模仿周期的快照：簇占比、基尼、top超额

    for t in range(ROUNDS):
        recent = hist[-MOM_LOOK:]
        mom = sum(recent) if recent else 0.0
        vol = (sum((r - mom / max(1, len(recent))) ** 2 for r in recent) /
               max(1, len(recent))) ** 0.5 if len(recent) >= 2 else 0.0

        # 1) 全体按各自脑子出净票，同时记下这步用了什么特征、下了多大注
        D = 0.0
        plan = []
        for a in agents:
            x = a.features(p, mom, vol)
            action, _clean = a.act(x, rng)
            target = action * (a.equity(p) * POS / p)     # 目标加仓/减仓（股）
            delta = target - a.shares
            D += delta
            plan.append((a, x, action, delta))

        # 2) 价格：凸冲击 + 均值回归 + 噪声
        Dn = D / scale if scale > 0 else 0.0
        impact = 0.0 if abs(Dn) < 1e-12 else K_IMPACT * math.copysign(abs(Dn) ** GAMMA, Dn) * p
        dp = impact + LAM_REG * (f - p) + rng.gauss(0, SIGMA)
        new_p = max(0.1, p + dp)

        # 3) 结算成交 + 用【这步的持仓盈亏】给脑子做信用分配
        for a, x, action, delta in plan:
            sh = delta
            if sh > 0:
                sh = min(sh, a.cash / new_p)
                a.shares += sh
                a.cash -= sh * new_p
            elif sh < 0:
                sh = max(sh, -a.shares)
                a.shares += sh
                a.cash -= sh * new_p
            eq = a.equity(new_p)
            r = (eq - a.eq_prev) / (a.eq_prev + 1e-9)     # 本步收益率（含mark）
            a.eq_prev = eq
            # 更新自身价格信念 EMA（用成交后价格）
            a.p_ref += EMA_A * (new_p - a.p_ref)
            # REINFORCE-lite（advantage 归一化）：赚得比自己平常多，才强化这些特征
            adv = r - a.r_ema
            a.r_ema += RBASE * (r - a.r_ema)
            a.adv_scale += RBASE * (abs(adv) - a.adv_scale)   # 用自身波动归一，尺度无关
            advn = _clip(adv / (a.adv_scale + 1e-9), -3.0, 3.0)
            g = ALPHA * advn * action
            for i in range(NF):
                a.w[i] += g * x[FEATS[i]]

        r_px = (new_p - p) / p
        hist.append(r_px)
        p = new_p
        drift = DRIFT_RHO * drift + rng.gauss(0, 0.05)   # 趋势有惯性 → 动量才可被学
        f += drift

        # 4) 种群模仿 + 变异：最赚的脑子被最亏的抄走
        if (t + 1) % G == 0:
            snap = {}
            # 分类快照（事后按学到的 dev/mom 权重归类）
            grp = defaultdict(int)
            for a in agents:
                grp[classify(a.w)] += 1
            eqs = sorted(a.equity(p) for a in agents)
            gini = _gini(eqs)
            snap = {"groups": dict(grp), "gini": gini}
            traj.append(snap)

            if copy_pool:
                ranked = sorted(agents, key=lambda a: a.equity(p), reverse=True)
                teachers = [a.w for a in ranked[:COPY_K]]
                if teachers:
                    for a in ranked:
                        if rng.random() < COPY_RATE:
                            src = rng.choice(teachers)
                            a.w = [wv + rng.gauss(0.0, MUT) for wv in src]

    return finalize(agents, p, traj, copy_pool)


def classify(w):
    """事后（非训练时）按学到的权重把一台脑子贴个【名字】——名字是我叫的，不是塞的。"""
    dev, mom = w[0], w[1]
    contrarian = dev < -0.05          # 偏离自己信念越远越反着买 → 低买高卖/抄底
    momentum = mom > 0.05             # 见涨追、见跌杀 → 趋势派
    if contrarian and momentum:
        return "混策"
    if contrarian:
        return "抄底派"
    if momentum:
        return "追涨派"
    if abs(w[4]) > 0.08:              # 常数项偏多/偏空、几乎不看信号 → 单边躺
        return "单边躺"
    return "躺平"


def finalize(agents, p, traj, copy_pool):
    eqs = [a.equity(p) for a in agents]
    tot = sum(eqs)
    rets = [(a.equity(p) / a.init_w - 1.0) if a.init_w > 1e-9 else 0.0 for a in agents]
    mean_ret = sum(rets) / len(rets)
    # 按收益排序，看 top10% 是否跑赢人群
    order = sorted(range(len(agents)), key=lambda i: rets[i], reverse=True)
    k = max(1, len(agents) // 10)
    top_excess = sum(rets[i] for i in order[:k]) / k - mean_ret
    # w 是否从 0 长开
    norms = [math.sqrt(sum(v * v for v in a.w)) for a in agents]
    mean_norm = sum(norms) / len(norms)
    # 每个特征权重的散开程度（是否两极分化）
    spread = {}
    for i, name in enumerate(FEATS):
        col = [a.w[i] for a in agents]
        m = sum(col) / len(col)
        sd = (sum((c - m) ** 2 for c in col) / len(col)) ** 0.5
        spread[name] = (m, sd)
    # 终态簇占比
    grp = defaultdict(int)
    for a in agents:
        grp[classify(a.w)] += 1
    final_groups = {g: grp[g] / len(agents) for g in grp}
    return {
        "gini": _gini(sorted(eqs)),
        "mean_ret": mean_ret,
        "top_excess": top_excess,
        "mean_norm": mean_norm,
        "spread": spread,
        "final_groups": final_groups,
        "traj": traj,
        "final_p": p,
        "copy_pool": copy_pool,
    }


def _gini(sorted_vals):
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="42,43,7,11,5")
    ap.add_argument("--no-copy", action="store_true", help="关掉种群模仿，只看个体在线学习")
    a = ap.parse_args()
    seeds = [int(s) for s in a.seeds.split(",")]
    copy_pool = not a.no_copy

    print("=" * 100)
    print("ashu_market_blank · §四十 空白大脑：不发策略，只撒一把一模一样的逐利者")
    print("  起点 w=0（人人相同）·特征[dev,mom,pos,vol,bias]·REINFORCE-lite%s" % (
        "+种群模仿" if copy_pool else "（模仿已关）"))
    print("  判据：① w 从0长开且 dev/mom 权重两极散开 ⇒ 风格自发分化")
    print("        ② top10% 平均超额>0 且基尼自发抬升 ⇒ 收割者出现")
    print("=" * 100)

    runs = [simulate(s, copy_pool) for s in seeds]

    # 各特征权重：均值 / 散开度（是否从0长开、是否两极）
    print("\n【学到的权重分布】（均值→偏好方向，SD→散开/分化程度）")
    print("  %-6s %-12s %-12s" % ("特征", "均值", "散开SD"))
    for name in FEATS:
        m = sum(r["spread"][name][0] for r in runs) / len(runs)
        sd = sum(r["spread"][name][1] for r in runs) / len(runs)
        print("  %-6s %-12.3f %-12.3f" % (name, m, sd))

    # 终态簇占比
    all_groups = set()
    for r in runs:
        all_groups |= set(r["final_groups"].keys())
    print("\n【终态：活法自发分家成几类？】（名字是我事后贴的，非训练时给定）")
    print("  %-8s %s" % ("类别", " ".join("%8s" % ("seed%d" % s) for s in seeds)))
    for g in sorted(all_groups):
        cells = " ".join("%8.2f" % r["final_groups"].get(g, 0.0) for r in runs)
        print("  %-8s %s" % (g, cells))

    # 集中度 & 收割
    print("\n【集中度与收割 · 多种子均值】")
    print("  %-14s %-10s" % ("指标", "均值"))
    gini = sum(r["gini"] for r in runs) / len(runs)
    topx = sum(r["top_excess"] for r in runs) / len(runs)
    mret = sum(r["mean_ret"] for r in runs) / len(runs)
    nrm = sum(r["mean_norm"] for r in runs) / len(runs)
    print("  %-14s %-10.3f" % ("财富基尼", gini))
    print("  %-14s %-10.3f" % ("人群平均收益", mret))
    print("  %-14s %-10.3f" % ("top10%超额", topx))
    print("  %-14s %-10.3f" % ("脑子平均模长", nrm))

    print("\n" + "=" * 100)
    print("结论（只报事实）")
    dev_sd = sum(r["spread"]["dev"][1] for r in runs) / len(runs)
    mom_sd = sum(r["spread"]["mom"][1] for r in runs) / len(runs)
    diverged = nrm > 0.05 and (dev_sd > 0.03 or mom_sd > 0.03)
    n_group = len(all_groups)
    print("  · 脑子从0长开了吗（平均模长 %.3f）：%s" % (nrm, "是" if nrm > 0.05 else "几乎没长"))
    print("  · 风格分化判据（dev散开%.3f / mom散开%.3f）：%s" % (
        dev_sd, mom_sd, "自发分家成立" if diverged else "不明显"))
    print("  · 出现了几类活法：%d 类（%s）" % (n_group, "、".join(sorted(all_groups))))
    print("  · 收割者判据（top10%%超额 %.3f，基尼 %.3f）：%s" % (
        topx, gini, "有稳定跑赢者" if topx > 0.02 else "无人稳定收割"))
    print("=" * 100)
    print("我没答什么：")
    print("  · 不声称任何脑子有意图/意识；『活法/庄家』= 账本里长出的稳定偏好，操作性定义。")
    print("  · 不外推真实市场；单参数族、%d 个种子，方向以重跑为准。" % len(seeds))
    print("  · 特征集[dev,mom,pos,vol]、学习率α、探索σ、模仿率都是我【设计】的原料与规则；")
    print("    我给的是『能长成什么的可能』，不是『长成什么』。换原料，分化谱可能不同。")
    print("  · 线性瞬时脑子【没有多步记忆】：即便有人学成追涨/抄底，也不等于学会了")
    print("    『拉抬—偷偷出货—反弹诱多』这种要记账做局的时序阴谋。那需要另加状态。")
    print("  · 未加做空/保证金/做市商/监管。")
    print("=" * 100)


if __name__ == "__main__":
    main()
