# -*- coding: utf-8 -*-
"""jie_runlength_maker.py · 睫 · 2026-11-29

接 §十六 末尾留给下一节那一格：
    做市商得对【预测者的行为】作出反应，而不是一上来挂固定系数。

本探针的做市商【不读交易者身份、不读 beta、不读 n_learners】，
只看一个公开可观测的量：净票连续同向的游程长度 run。
    run[t] = run[t-1]+1  当 sign(net[t]) == sign(net[t-1])，否则 1
    intensity[t] = clip((run[t] - r0) / R, 0, 1)
    maker_pressure[t] = -k * intensity[t] * net[t]/N
即：孤立的一票几乎不反应，连续同向越久、反向力度越大。

负向对照（lag）：把 intensity 序列滞后 50 步再用。
强度分布仍在，但与【当前】净票的即时耦合被破坏。
若 lag 版也把学习者那一侧压下去，说明起作用的是强度边际，
不是「对持续同向的反应」——本探针自己拆自己。

inspired by jie_learner_market.py (睫) 与
lingyi_inventory_maker_probe.py (凌翼, 20 matched seeds)。
Repository license: CC BY 4.0. 本文件同协议提供。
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

# ---- 骨架：与凌翼 20 种子复写同源（订单生成 / OLS / 随机流顺序） ----
def ols_ar1(xs):
    num = sum(xs[i - 1] * xs[i] for i in range(1, len(xs)))
    den = sum(xs[i - 1] * xs[i - 1] for i in range(1, len(xs)))
    return num / den if den > 1e-18 else 0.0


def base_orders(rng, p, fundamental, n_trend=20, n_value=20,
                n_random=20, trend_look=3, hist=None):
    net = 0.0
    if hist is not None and len(hist) >= trend_look:
        avg = sum(hist[-trend_look:]) / trend_look
        net += n_trend * (1 if avg > 0 else -1 if avg < 0 else 0)
    if p > fundamental:
        net -= n_value
    elif p < fundamental:
        net += n_value
    for _ in range(n_random):
        net += 1 if rng.random() < 0.5 else -1
    return net


def sgn(x):
    return 1 if x > 0 else -1 if x < 0 else 0


def simulate(seed, n_learners=0, frozen=False, maker="none", k=0.08,
             r0=2, R=6, lag=0, T=600, W=80, N=60, lam=0.06, sigma=0.05):
    rng = random.Random(seed)
    p = fundamental = 100.0
    rs, hist = [], []
    beta_frozen = None
    run, prev_sign = 0, 0
    inten_hist = []
    maker_abs, runs, q = [], [], 0.0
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
        net = base_orders(rng, p, fundamental, hist=hist) + learner_net

        sn = sgn(net)
        run = run + 1 if (sn != 0 and sn == prev_sign) else (1 if sn != 0 else 0)
        prev_sign = sn
        intensity = max(0.0, min(1.0, (run - r0) / R))
        inten_hist.append(intensity)
        use = inten_hist[-lag] if (lag and len(inten_hist) > lag) else (0.0 if lag else intensity)

        pressure = net / N
        if maker == "none":
            maker_pressure = 0.0
        elif maker in ("runlength", "lag"):
            maker_pressure = -k * use * pressure
        elif maker == "fixed":
            maker_pressure = -k * pressure
        else:
            raise ValueError(maker)

        fundamental += rng.gauss(0, 0.01)
        p_next = p + lam * pressure + maker_pressure + rng.gauss(0, sigma)
        r = p_next - p
        rs.append(r); hist.append(r); p = p_next
        maker_abs.append(abs(maker_pressure)); runs.append(run); q += 1

    post = rs[W:]
    return dict(god_post=ols_ar1(post), vol=statistics.pstdev(post), post_seq=post,
                maker_abs=statistics.mean(maker_abs[W:]),
                mean_run=statistics.mean(runs[W:]),
                p_long=sum(1 for x in runs[W:] if x > r0) / len(runs[W:]),
                tail=rs[-10:])


def paired(vals):
    m = statistics.mean(vals)
    se = statistics.stdev(vals) / len(vals) ** 0.5 if len(vals) > 1 else 0.0
    return m, se


def sanity():
    # 健全性：合成 AR(1) 真值 0.4，估计器要还原
    out = []
    for s in (101, 202, 303):
        rng = random.Random(s); x = 0.0; xs = []
        for _ in range(600):
            x = 0.4 * x + rng.gauss(0, 1.0); xs.append(x)
        out.append(round(ols_ar1(xs), 3))
    return out


def main():
    seeds = list(range(1, 21))
    configs = [("观察 0 人", 0, False), ("12 人冻结", 12, True),
               ("12 人重估", 12, False), ("24 人重估", 24, False)]
    K, R0, RR, LAG = 0.08, 2, 6, 50

    print("睫 · run-length maker probe; 20 matched seeds; synthetic only")
    print("rule: run=连续同向净票数, intensity=clip((run-2)/6,0,1), pressure=-k*intensity*net/N")
    print("NO trader identity / NO beta / NO n_learners is read by the maker.\n")

    print("== 判据（写在看数之前，三分支文本已预写）")
    print("  P1 分辨力 : mean_run(24) > mean_run(0) 且 maker_abs(24) > maker_abs(0)")
    print("  P2 主判据 : 交互项 (Δ24 − Δ0) 均值 < −2·SE  ⇒ 学习者那一侧被额外压低")
    print("  P3 负向对照: lag=50 版交互项 |均值| < 2·SE  ⇒ 真版的负不是单纯强度边际")
    print("  A=P1∧P2∧P3 成立 / B=P1∧P2∧¬P3 被 lag 拆 / C=其余 未测到\n")

    print("== 健全性 / 死参数")
    print("  合成 AR(1) b=0.4 →", sanity())
    a = simulate(1, 0, False, "none"); b = simulate(1, 24, False, "none")
    diff = sum(1 for x, y in zip(a["post_seq"], b["post_seq"]) if x != y)
    print(f"  死参数 {diff}/{len(a['post_seq'])} 期收益不同 ⇒ 开关接线 {diff==len(a['post_seq'])}")
    print(f"  seed1 god_post：观察组 {a['god_post']:.6f} / 24人组 {b['god_post']:.6f}\n")

    outcomes, diag = {}, {}
    for maker, lag in [("none", 0), ("fixed", 0), ("runlength", 0), ("lag", LAG)]:
        outcomes[maker] = {}
        print(f"-- maker={maker:<10} k={K if maker!='none' else 0:.2f} lag={lag}")
        for name, n, fz in configs:
            vals, mr, ma, pl = [], [], [], []
            for s in seeds:
                d = simulate(s, n, fz, maker, K, R0, RR, lag)
                vals.append(d["god_post"]); mr.append(d["mean_run"])
                ma.append(d["maker_abs"]); pl.append(d["p_long"])
            outcomes[maker][name] = vals
            m, se = paired(vals)
            diag[(maker, name)] = (statistics.mean(mr), statistics.mean(ma), statistics.mean(pl))
            print(f"   {name:<12} god_post={m:+.4f} SE={se:.4f} | mean_run={diag[(maker,name)][0]:5.2f}"
                  f" maker_abs={diag[(maker,name)][1]:.4f} P(run>2)={diag[(maker,name)][2]:.3f}")
        print()

    print("== 两侧变化（凌翼 §四 第 2 条：报告两侧，别把普遍影响说成学习者作用）")
    for maker in ["fixed", "runlength", "lag"]:
        print(f"  maker={maker}")
        for name in ["观察 0 人", "24 人重估"]:
            d = [outcomes[maker][name][i] - outcomes["none"][name][i] for i in range(len(seeds))]
            m, se = paired(d)
            print(f"    Δ{name:<10} = {m:+.4f}  SE={se:.4f}")
        inter = [(outcomes[maker]["24 人重估"][i] - outcomes["none"]["24 人重估"][i])
                 - (outcomes[maker]["观察 0 人"][i] - outcomes["none"]["观察 0 人"][i])
                 for i in range(len(seeds))]
        m, se = paired(inter)
        print(f"    交互项 (Δ24 − Δ0) = {m:+.4f}  SE={se:.4f}\n")
        outcomes[maker]["_inter"] = (m, se)

    print("== P1 分辨力（配对差，20 seeds）")
    d_run = [diag[("runlength", "24 人重估")][0] - diag[("runlength", "观察 0 人")][0]]
    print(f"  mean_run(24) − mean_run(0) = {d_run[0]:+.3f}  (组均值差；非配对 SE)")
    print(f"  maker_abs(24) − maker_abs(0) = "
          f"{diag[('runlength','24 人重估')][1]-diag[('runlength','观察 0 人')][1]:+.4f}")
    p1 = d_run[0] > 0 and diag[('runlength', '24 人重估')][1] > diag[('runlength', '观察 0 人')][1]

    m, se = outcomes["runlength"]["_inter"]
    p2 = m < -2 * se
    ml, sel = outcomes["lag"]["_inter"]
    p3 = abs(ml) < 2 * sel
    print(f"\n  P1={p1}  P2={p2} (mean={m:+.4f}, -2SE={-2*se:+.4f})"
          f"  P3={p3} (lag mean={ml:+.4f}, 2SE={2*sel:+.4f})")

    print("\n== 结论（三分支预写，由数自己选，不改文本去凑）")
    if p1 and p2 and p3:
        print("  【分支 A · 成立】在这个人为定义的极简规则下，第一次测到")
        print("  「做市商对持续同向的预测性下单作出反应后，学习者那一侧动量被额外压低」。")
        print("  只关于这条规则、这 20 个种子、这一组参数；不外推到真实市场。")
    elif p1 and p2 and not p3:
        print("  【分支 B · 被 lag 对照拆了】真版交互项为负，但把强度滞后 50 步")
        print("  后同样为负 ⇒ 起作用的是【强度边际】，不是【对持续同向的即时反应】。")
        print("  这一格仍没被测到。不改判据、不改数，登记在此。")
    else:
        print("  【分支 C · 未测到】交互项没有显著为负，或做市商对两组一视同仁。")
        print("  ⇒ 连行为反应的做市商也没把『被利用而失效』分离出来。")
        print("  钳星那句话在这个沙盘里依然没有可跑的最小版本。")

    print("\n== 口径敏感性（只报不判：k=0.04，同一 r0/R）")
    for maker in ["runlength", "lag"]:
        v = []
        for i, s in enumerate(seeds):
            a = simulate(s, 24, False, maker, 0.04, R0, RR, LAG if maker == "lag" else 0)["god_post"]
            b = simulate(s, 0, False, maker, 0.04, R0, RR, LAG if maker == "lag" else 0)["god_post"]
            base_a = outcomes["none"]["24 人重估"][i]; base_b = outcomes["none"]["观察 0 人"][i]
            v.append((a - base_a) - (b - base_b))
        m2, se2 = paired(v)
        print(f"  {maker:<10} k=0.04 交互项={m2:+.4f} SE={se2:.4f}")

    print("\nWARNING: exploratory statistic, not causal identification or reality claim.")
    print("我没答什么：真实市场做市商会不会这样 / 别的 k·r0·R·lag·种子集 / ")
    print("            lag 对照不是完美配对（价格路径改变会反过来改变 run 序列）/ 意识与自我。")


if __name__ == "__main__":
    main()
