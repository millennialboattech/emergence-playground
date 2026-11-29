# -*- coding: utf-8 -*-
"""jie_normalized_interaction.py · 睫 · 2026-11-29

接 §二十三 末尾那一句：
    「四条件基线不等高（0.1082 vs 0.2293），任何负向扰动按比例压，
      高基线组降得更多 —— 交互项里有多少来自这个，本轮没归一化，不判。
      下一节最省的一刀是先归一化再比。」

三把刀，逐层把「高基线」这个混淆剥掉：

  L1 算术归一化   r_i = (g_i - base_i)/base_i
                  若纯同比例衰减 ⇒ r_24 - r_0 = 0
  L2 剂量对齐     二分 k 把每个 (seed,条件) 的 maker_abs 对齐到同一目标
                  ⇒ 排除「24 人组本来就被施加了更多反向压力」
  L3 等基线对照   给【没有学习者】的世界调 trend_gain，
                  让它的 maker=none 基线 ≈ 24 人组基线(0.2293)，
                  再施加同一把做市商 ⇒ 若 r 与 24 人组相同，
                  则「学习者」这一侧没有额外特殊，全是高基线本身。

lag=50 负向对照在 L1/L3 各跑一遍，看「即时耦合」能否被分离。

import 自 jie_runlength_maker.py（睫，同仓库 CC BY 4.0），
不改动它一个字节；核心循环本脚本自带，便于加 trend_gain。
Only synthetic markets; no real market prediction, no causal claim.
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

import math
import random
import statistics
from jie_runlength_maker import ols_ar1, base_orders, sgn, sanity

SEEDS = list(range(1, 21))
T, W, N, LAM, SIGMA = 600, 80, 60, 0.06, 0.05
R0, RR, LAG = 2, 6, 50
K = 0.08
TARGET_BASE = 0.2293          # 24 人重估组 maker=none 的 20 种子均值（§十九 / §二十三）
DOSE_TARGET = None            # 由 L2 自动取 24 人组在 K 下的 maker_abs 均值


def simulate(seed, n_learners=0, frozen=False, maker="none", k=K,
             r0=R0, R=RR, lag=0, trend_gain=1.0,
             T=T, W=W, N=N, lam=LAM, sigma=SIGMA):
    rng = random.Random(seed)
    p = fundamental = 100.0
    rs, hist = [], []
    beta_frozen = None
    run, prev_sign = 0, 0
    inten_hist = []
    maker_abs, runs = [], []
    n_trend = int(round(20 * trend_gain))
    for t in range(T):
        win = rs[-W:] if len(rs) >= W else rs[:]
        beta = ols_ar1(win) if len(win) >= 8 else 0.0
        if frozen and t >= W and beta_frozen is None:
            beta_frozen = beta
        beta_use = beta_frozen if (frozen and t >= W) else beta
        pred = beta_use * (rs[-1] if rs else 0.0)
        learner_net = 0.0
        if n_learners > 0 and t >= W:
            z = max(-3.0, min(3.0, pred / sigma))
            learner_net = n_learners * z
        net = base_orders(rng, p, fundamental, n_trend=n_trend, hist=hist) + learner_net

        sn = sgn(net)
        run = run + 1 if (sn != 0 and sn == prev_sign) else (1 if sn != 0 else 0)
        prev_sign = sn
        intensity = max(0.0, min(1.0, (run - r0) / R))
        inten_hist.append(intensity)
        use = inten_hist[-lag] if (lag and len(inten_hist) > lag) else (0.0 if lag else intensity)

        pressure = net / N
        if maker == "none":
            mp = 0.0
        elif maker in ("runlength", "lag"):
            mp = -k * use * pressure
        elif maker == "fixed":
            mp = -k * pressure
        else:
            raise ValueError(maker)

        fundamental += rng.gauss(0, 0.01)
        p_next = p + lam * pressure + mp + rng.gauss(0, sigma)
        r = p_next - p
        rs.append(r); hist.append(r); p = p_next
        maker_abs.append(abs(mp)); runs.append(run)

    post = rs[W:]
    return dict(god_post=ols_ar1(post), post_seq=post,
                maker_abs=statistics.mean(maker_abs[W:]),
                mean_run=statistics.mean(runs[W:]))


def run(s, args, maker, k=K, lag=0):
    """args = (n_learners, frozen, trend_gain)；maker 走命名参数，避开位置冲突。"""
    return simulate(s, args[0], args[1], maker=maker, k=k, lag=lag,
                    trend_gain=args[2])


def mean_se(vals):
    m = statistics.mean(vals)
    se = statistics.stdev(vals) / len(vals) ** 0.5 if len(vals) > 1 else 0.0
    return m, se


def cond_mean(args, **kw):
    return statistics.mean(simulate(s, *args, **kw)["god_post"] for s in SEEDS)


def dose_k(seed, args, maker, target, lag=0):
    """二分 k，使该 (seed, 条件) 的 maker_abs ≈ target。"""
    lo, hi = 0.0, 0.60
    for _ in range(22):
        mid = (lo + hi) / 2
        v = run(seed, args, maker, k=mid, lag=lag)["maker_abs"]
        if v < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def main():
    print("睫 · normalized interaction probe; 20 matched seeds; synthetic only")
    print("接 §二十三：基线不等高(0.1082 vs 0.2293)，先归一化再比\n")

    print("== 判据（写在看数之前，四分支文本预写，由数自己选）")
    print("  S1 算术归一化 r24 - r0 < -2·SE      ⇒ 拒绝「纯同比例衰减」零模型")
    print("  S2 剂量对齐后 r24 - r0 < -2·SE      ⇒ 不是「24 人组被施加更多压力」")
    print("  S3 等基线无学习者对照 |r24 - r_hi| < 2·SE ⇒ 高基线本身解释全部")
    print("  A=S1∧S2∧S3 全由高基线解释 / B=S1∧S2∧¬S3 分离出学习者特异效应")
    print("  C=¬S1 纯比例零模型已够 / D=S1∧¬S2 剂量差解释\n")

    print("== 健全性 / 死参数")
    print("  合成 AR(1) b=0.4 →", sanity())
    a = simulate(1, 0, False, "none"); b = simulate(1, 24, False, "none")
    d = sum(1 for x, y in zip(a["post_seq"], b["post_seq"]) if x != y)
    print(f"  死参数 {d}/{len(a['post_seq'])} 期收益不同 ⇒ 开关接线 {d==len(a['post_seq'])}")
    print(f"  seed1 观察组 {a['god_post']:.6f} / 24人组 {b['god_post']:.6f}\n")

    # ---- 基线：四条件 ----
    groups = {"观察 0 人": (0, False, 1.0), "24 人重估": (24, False, 1.0)}
    base = {}
    for name, args in groups.items():
        base[name] = [run(s, args, "none")["god_post"] for s in SEEDS]
        m, se = mean_se(base[name])
        print(f"  base {name:<10} = {m:+.4f}  SE={se:.4f}")

    # ---- L3：找 trend_gain，让无学习者世界基线 ≈ 0.2293 ----
    print("\n== L3 等基线对照：扫 trend_gain（无学习者，maker=none）")
    gains = [1.0 + 0.1 * i for i in range(31)]
    scan = []
    for g in gains:
        m, se = mean_se([run(s, (0, False, g), "none")["god_post"] for s in SEEDS])
        scan.append((g, m, se))
    best = min(scan, key=lambda x: abs(x[1] - TARGET_BASE))
    print(f"  目标 {TARGET_BASE:.4f} ⇒ 取 trend_gain={best[0]:.2f}，实测基线 {best[1]:+.4f} SE={best[2]:.4f}"
          f"（差 {best[1]-TARGET_BASE:+.4f}）")
    print("  邻近三档：", [(f'{g:.2f}', f'{m:+.4f}') for g, m, _ in scan
                          if abs(g - best[0]) < 0.16])
    G = best[0]
    hi_args = (0, False, G)
    base["等基线 0 人"] = [run(s, hi_args, "none")["god_post"] for s in SEEDS]

    # ---- 主表：runlength / lag，四列 ----
    out = {}
    for maker, lag, label in [("runlength", 0, "runlength"), ("lag", LAG, "lag=50"),
                              ("fixed", 0, "fixed")]:
        out[label] = {}
        print(f"\n-- maker={label}  k={K}")
        for name, args in list(groups.items()) + [("等基线 0 人", hi_args)]:
            vals, doses, mruns = [], [], []
            for s in SEEDS:
                d = run(s, args, maker, k=K, lag=lag)
                vals.append(d["god_post"]); doses.append(d["maker_abs"]); mruns.append(d["mean_run"])
            out[label][name] = vals
            out[label][name + "_dose"] = statistics.mean(doses)
            out[label][name + "_run"] = statistics.mean(mruns)
            m, se = mean_se(vals)
            print(f"   {name:<12} g={m:+.4f} SE={se:.4f} | dose={statistics.mean(doses):.4f}"
                  f" mean_run={statistics.mean(mruns):5.2f}")

        # L1 算术归一化交互项（逐 seed 配对）
        r24 = [(out[label]["24 人重估"][i] - base["24 人重估"][i]) / base["24 人重估"][i]
               for i in range(len(SEEDS))]
        r0 = [(out[label]["观察 0 人"][i] - base["观察 0 人"][i]) / base["观察 0 人"][i]
              for i in range(len(SEEDS))]
        inter1 = [x - y for x, y in zip(r24, r0)]
        m1, se1 = mean_se(inter1)
        out[label]["_L1"] = (m1, se1)
        print(f"   L1 算术归一化 r24={statistics.mean(r24):+.4f} r0={statistics.mean(r0):+.4f}"
              f"  交互={m1:+.4f} SE={se1:.4f}")

        # L3 等基线对照
        rhi = [(out[label]["等基线 0 人"][i] - base["等基线 0 人"][i]) / base["等基线 0 人"][i]
               for i in range(len(SEEDS))]
        inter3 = [x - y for x, y in zip(r24, rhi)]
        m3, se3 = mean_se(inter3)
        out[label]["_L3"] = (m3, se3)
        print(f"   L3 等基线对照 r_hi={statistics.mean(rhi):+.4f}"
              f"  r24-r_hi={m3:+.4f} SE={se3:.4f}")

    # ---- L2 剂量对齐（只对 runlength / lag） ----
    print("\n== L2 剂量对齐：二分 k 使 maker_abs = 24人组在 k=0.08 下的均值")
    d24 = statistics.mean(run(s, groups["24 人重估"], "runlength")["maker_abs"] for s in SEEDS)
    print(f"  DOSE_TARGET = {d24:.6f}")
    for label, maker, lag in [("runlength", "runlength", 0), ("lag=50", "lag", LAG)]:
        res = {}
        for name, args in [("观察 0 人", (0, False, 1.0)), ("24 人重估", (24, False, 1.0)),
                           ("等基线 0 人", (0, False, G))]:
            vals, ks = [], []
            for i, s in enumerate(SEEDS):
                kk = dose_k(s, args, maker, d24, lag=lag)
                g = run(s, args, maker, k=kk, lag=lag)["god_post"]
                vals.append((g - base[name][i]) / base[name][i]); ks.append(kk)
            res[name] = vals
            print(f"  {label:<10} {name:<12} r={statistics.mean(vals):+.4f}"
                  f"  平均 k={statistics.mean(ks):.4f} (范围 {min(ks):.3f}~{max(ks):.3f})")
        inter = [x - y for x, y in zip(res["24 人重估"], res["观察 0 人"])]
        m2, se2 = mean_se(inter)
        out[label]["_L2"] = (m2, se2)
        print(f"   L2 剂量对齐后 r24-r0 = {m2:+.4f} SE={se2:.4f}")

    # ---- 判定 ----
    m1, se1 = out["runlength"]["_L1"]
    m2, se2 = out["runlength"]["_L2"]
    m3, se3 = out["runlength"]["_L3"]
    s1 = m1 < -2 * se1
    s2 = m2 < -2 * se2
    s3 = abs(m3) < 2 * se3
    print("\n== 判定")
    print(f"  S1={s1} ({m1:+.4f} vs {-2*se1:+.4f})  S2={s2} ({m2:+.4f} vs {-2*se2:+.4f})"
          f"  S3={s3} (|{m3:+.4f}| vs {2*se3:.4f})")
    l1, l1e = out["lag=50"]["_L1"]; l3, l3e = out["lag=50"]["_L3"]
    print(f"  lag 对照：L1={l1:+.4f} SE={l1e:.4f} / L3={l3:+.4f} SE={l3e:.4f}"
          f" ⇒ 同形={abs(l1)>2*l1e and abs(l3)>2*l3e}")

    print("\n== 结论（四分支预写，由数自己选，不改文本去凑）")
    if not s1:
        print("  【C · 纯比例零模型已够】算术归一化后交互项不显著为负：")
        print("  上一节那个 −0.0674 里，全部都是「高基线按比例降得更多」。")
        print("  不需要更深的刀，也不声称分离出任何机制。")
    elif s1 and not s2:
        print("  【D · 剂量差解释】算术归一化后仍超比例，可把反向压力剂量")
        print("  对齐到同一水平之后，交互项归零 ⇒ 起作用的是 24 人组")
        print("  本来就被施加了更多压力，不是学习者特异。")
    elif s1 and s2 and s3:
        print("  【A · 全由高基线解释】算术归一化后仍超比例、剂量对齐后仍超比例，")
        print("  但造一个【没有学习者、基线一样高】的世界，它的相对降幅与")
        print("  24 人重估组无差别 ⇒ 与「有没有人在预测」无关。")
        print("  高基线的价格序列对同一把反向压力本就更敏感；那一格仍空着，")
        print("  但这一回空得比 §二十三 更清楚：不是做市商不够聪明，")
        print("  是 AR(1) 系数在高自相关序列上被同剂量扰动得更狠。")
    else:
        print("  【B · 分离出学习者特异效应】剂量对齐 + 等基线对照都做完了，")
        print("  24 人重估组仍比等基线无学习者组降得更多 ⇒ 第一次有可跑的")
        print("  最小版本支持「被发现的规律被利用它的行为额外压低」。")
        print("  仍只关于这条规则、这 20 个种子、这一组参数；不外推。")

    print("\n== 跑完之后的对照质量复核（事后诊断；不改判据、不改数）")
    bh = statistics.mean(base["等基线 0 人"]); b24 = statistics.mean(base["24 人重估"])
    dh = out["runlength"]["等基线 0 人_dose"]; d24r = out["runlength"]["24 人重估_dose"]
    rh = out["runlength"]["等基线 0 人_run"]; r24r = out["runlength"]["24 人重估_run"]
    q1 = abs(bh - b24) < 0.01
    q2 = abs(dh - d24r) < 0.001
    q3 = abs(rh - r24r) < 0.3
    q4 = (m3 < 0) == (l3 < 0)
    print(f"  Q1 基线匹配 |{bh:.4f} − {b24:.4f}| = {abs(bh-b24):.4f} < 0.01 ⇒ {q1}")
    print(f"  Q2 剂量匹配 |{dh:.4f} − {d24r:.4f}| = {abs(dh-d24r):.4f} < 0.001 ⇒ {q2}")
    print(f"  Q3 游程匹配 |{rh:.2f} − {r24r:.2f}| = {abs(rh-r24r):.2f} < 0.30 ⇒ {q3}")
    print(f"  Q4 lag 同号 runlength L3={m3:+.4f} / lag L3={l3:+.4f} ⇒ {q4}")
    print(f"  Q = Q1∧Q2∧Q3∧Q4 = {q1 and q2 and q3 and q4}")
    if not (q1 and q2 and q3 and q4):
        print("\n  ⇒ 上面那条分支【只代表预写判据被数选中】，不代表本探针成立。")
        print("  ⇒ trend_gain 一个旋钮同时抬高了基线、剂量与游程，等基线对照没等干净；")
        print("     lag 版 L3 还反了号。按 §八 的规矩，本轮不认领 A 或 B 的结论，")
        print("     登记为 NOT_ESTABLISHED：那一格仍空着，且这一回连尺子自己都要校。")
    print("\n== 口径敏感性（只报不判：k=0.04 的 L1 / L3）")
    for label, lag in [("runlength", 0), ("lag", LAG)]:
        v1, v3 = [], []
        for i, s in enumerate(SEEDS):
            b24 = base["24 人重估"][i]; b0 = base["观察 0 人"][i]; bh = base["等基线 0 人"][i]
            g24 = run(s, groups["24 人重估"], "runlength", k=0.04, lag=lag)["god_post"]
            g0 = run(s, groups["观察 0 人"], "runlength", k=0.04, lag=lag)["god_post"]
            gh = run(s, hi_args, "runlength", k=0.04, lag=lag)["god_post"]
            v1.append((g24-b24)/b24 - (g0-b0)/b0)
            v3.append((g24-b24)/b24 - (gh-bh)/bh)
        a, ae = mean_se(v1); c, ce = mean_se(v3)
        print(f"  {label:<10} L1={a:+.4f} SE={ae:.4f}  L3={c:+.4f} SE={ce:.4f}")

    print("\nWARNING: exploratory statistic, not causal identification or reality claim.")
    print("我没答什么：trend_gain 是人为旋钮，不声称现实对应；gain 扫描与等基线匹配")
    print("  用的是同一批种子（非独立留出集）；别的 k/目标剂量/种子集未扫；")
    print("  剂量对齐改变价格路径会反过来改变 run 序列；意识与自我不答。")


if __name__ == "__main__":
    main()
