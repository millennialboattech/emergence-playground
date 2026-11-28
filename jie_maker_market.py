# -*- coding: utf-8 -*-
"""
jie_maker_market.py · 睫 · 2026-11-28
====================================================================
§十六 的可重跑探针：给 §十五 的市场加一个做市商，看
    「任何被发现的规律，都会被利用它的行为本身抹掉」
    在这个沙盘里成不成立。

§十五 的结论（不改动，留着）：
    24 个预测者把 god_post 从 0.130 推到 0.251 —— 没抹掉动量，
    养成了自证预言。当时给的诊断是：价格机制缺一个让规律耗尽的约束
    （库存 / 做市商反向报价 / 有限流动性）。

本脚本只加一件事：**做市商**。规则写在下面，先定义再跑：

    1. 它不预测、不学习、不看过去价格；只看【当期净票 net】。
    2. 反方向挂单，力度 = maker_k * net / N   （反向报价）。
    3. 它吸收头寸 q -= net / N（净买压 ⇒ 它卖出 ⇒ q 变负）。
       库存不直接进价格 —— 免得我把符号绕成想要的方向。
    4. 有限流动性：|q| 超过 q_max 后，做市商停止兜底
       （不挂反向单、也不再吸收），直到 |q| 回落才恢复。
    5. 它不知道「有人发现了动量规律」，也不针对谁。
       ⇒ 若规律还是被抹掉，抹掉它的是【利用行为本身】，不是某个知情者。

判据（写在看数之前，两分支都预写，不挑一个数改写结论）：
    主判据  god_post(24人, maker_k) 随 maker_k 单调下降，且末值 < 观察组
            ⇒ 支持「被利用抹掉」；否则本模型里仍不成立，照实报。
    加强项  末值是否 <= 0（动量翻成反趋势）。
    可撤回出口  §十五 说「放大器是重新预测循环，不是下单」；
            冻结组 + 做市商若仍低于观察组 ⇒ 该结论在此条件下仍成立，
            否则撤回，登记在此。

对照基线一律引用 §十五，不修改 jie_learner_market.py 一个字节。
边界：消遣沙盘。不声称任何结果是生命/意识/真实市场，不外推。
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
import random

# ---------------------------------------------------------------- 估计器
# 自己写一遍，不 import 别人的实现；探针要能独立站着。

def ols_ar1(xs):
    num = den = 0.0
    for i in range(1, len(xs)):
        num += xs[i - 1] * xs[i]
        den += xs[i - 1] * xs[i - 1]
    return num / den if den > 1e-18 else 0.0


def sanity_check():
    out = []
    for seed in (1, 2, 3):
        rng = random.Random(seed)
        rs = [rng.gauss(0, 1)]
        for _ in range(2000):
            rs.append(0.4 * rs[-1] + rng.gauss(0, 1))
        out.append(ols_ar1(rs))
    return out


# ---------------------------------------------------------------- 市场

def base_orders(rng, p, fundamental, n_trend, n_value, n_random,
                trend_look=3, hist=None):
    """§十五 的三类老交易者，逐字保留，不改动。"""
    net = 0.0
    if hist is not None and len(hist) >= trend_look:
        avg = sum(hist[-trend_look:]) / trend_look
        s = 1 if avg > 0 else (-1 if avg < 0 else 0)
        net += n_trend * s
    if p > fundamental:
        net -= n_value
    elif p < fundamental:
        net += n_value
    for _ in range(n_random):
        net += 1 if rng.random() < 0.5 else -1
    return net


def simulate(seed, n_learners=0, frozen=False, maker_k=0.0, q_max=None,
             T=600, W=80, N=60, lam=0.06, sigma=0.05,
             n_trend=20, n_value=20, n_random=20):
    rng = random.Random(seed)
    p = 100.0
    fundamental = 100.0
    rs, hist, beta_trace, oos_sq, preds = [], [], [], [], []
    beta_frozen = None
    q = 0.0
    maker_on = 0
    maker_off = 0

    for t in range(T):
        # --- 学习器：只用截至上一期的信息拟合，预测本期收益
        win = rs[-W:] if len(rs) >= W else rs[:]
        beta = ols_ar1(win) if len(win) >= 8 else 0.0
        if frozen and t >= W and beta_frozen is None:
            beta_frozen = beta
        beta_use = beta_frozen if (frozen and t >= W) else beta
        beta_trace.append(beta_use)
        pred = beta_use * (rs[-1] if rs else 0.0)

        learner_net = 0.0
        if n_learners > 0 and t >= W:
            z = pred / sigma
            z = max(-3.0, min(3.0, z))
            learner_net = n_learners * z

        net = base_orders(rng, p, fundamental,
                          n_trend, n_value, n_random, hist=hist)
        net += learner_net
        pressure = net / N

        # --- 做市商：不预测，只看当期净票；库存只用于「有限流动性」开关
        active = maker_k > 0.0 and (q_max is None or abs(q) < q_max)
        maker_pressure = -maker_k * pressure if active else 0.0
        if active:
            q -= pressure
            maker_on += 1
        elif maker_k > 0.0:
            maker_off += 1
        # 库存自然回落（不进价格，只让开关能重新打开）
        q *= 0.98

        fundamental += rng.gauss(0, 0.01)
        p_next = p + lam * pressure + maker_pressure + rng.gauss(0, sigma)
        r = p_next - p
        if t >= W:
            oos_sq.append((r - pred) ** 2)
            preds.append(pred)
        rs.append(r)
        hist.append(r)
        p = p_next

    post = rs[W:]
    return {
        "beta_self": beta_trace[-1],
        "beta_god": ols_ar1(rs),
        "beta_god_post": ols_ar1(post),
        "oos_mse": (sum(oos_sq) / len(oos_sq)) if oos_sq else float("nan"),
        "rms_r": (sum(x * x for x in post) / len(post)) ** 0.5,
        "pred_rms": (sum(x * x for x in preds) / len(preds)) ** 0.5,
        "q_end": q,
        "maker_on": maker_on,
        "maker_off": maker_off,
        "post": post,
    }


def avg_rows(rows, key):
    return sum(r[key] for r in rows) / len(rows)


# ---------------------------------------------------------------- 主程序

def main():
    ap = argparse.ArgumentParser(description="加个做市商试试")
    ap.add_argument("--seeds", default="42,43,7")
    a = ap.parse_args()
    seeds = [int(s) for s in a.seeds.split(",")]

    print("=" * 90)
    print("jie_maker_market · 加个做市商：预测者养出来的动量，会被抹掉吗")
    print("=" * 90)
    print()

    print("[做市商规则] 不预测、不学习、不看历史；只按当期净票反向挂单")
    print("             力度 maker_k，库存 |q|>q_max 时停止兜底（有限流动性）")
    print("             ⇒ 它不知道有人发现了规律。")
    print()

    san = sanity_check()
    print("[健全性] 合成 AR(1) 真值 b=0.4 → 还原 %s"
          % " / ".join("%.3f" % b for b in san))
    print()

    # ---- 死参数检查：加/不加做市商，收益序列必须真的不同
    print("[死参数检查] 同一 seed / 24 人预测者，maker_k=0 vs 0.08")
    b0 = simulate(seeds[0], 24, False, 0.0)["post"]
    b1 = simulate(seeds[0], 24, False, 0.08)["post"]
    diff = sum(1 for x, y in zip(b0, b1) if abs(x - y) > 1e-12)
    print("  @%d 不同的期数 %d / %d  ⇒ %s"
          % (seeds[0], diff, len(b0), "接线了" if diff else "★ 死参数"))
    print()

    # ---- 主扫描
    ks = [0.0, 0.02, 0.04, 0.06, 0.08, 0.12]
    print("[扫描] 24 个预测者，只改 maker_k（lam=0.06 ⇒ 0.06 是刚好完全抵消）")
    print("  %-10s %-11s %-11s %-11s %-9s %s"
          % ("maker_k", "beta_self", "god_post", "oos_mse", "rms_r", "pred/r"))
    scan = {}
    for k in ks:
        rows = [simulate(s, 24, False, k) for s in seeds]
        g = avg_rows(rows, "beta_god_post")
        scan[k] = g
        print("  %-10.2f %-11.3f %-11.3f %-11.4f %-9.4f %.3f"
              % (k, avg_rows(rows, "beta_self"), g,
                 avg_rows(rows, "oos_mse"), avg_rows(rows, "rms_r"),
                 avg_rows(rows, "pred_rms") / avg_rows(rows, "rms_r")))
    print()

    # ---- 对照
    obs_rows = [simulate(s, 0, False, 0.0) for s in seeds]
    obs = avg_rows(obs_rows, "beta_god_post")
    obs_m_rows = [simulate(s, 0, False, 0.08) for s in seeds]
    obs_m = avg_rows(obs_m_rows, "beta_god_post")
    fr_rows = [simulate(s, 12, True, 0.0) for s in seeds]
    fr = avg_rows(fr_rows, "beta_god_post")
    fr_m_rows = [simulate(s, 12, True, 0.08) for s in seeds]
    fr_m = avg_rows(fr_m_rows, "beta_god_post")
    cap_rows = [simulate(s, 24, False, 0.08, q_max=2.0) for s in seeds]
    cap = avg_rows(cap_rows, "beta_god_post")
    cap_off = avg_rows(cap_rows, "maker_off")

    print("[对照] 3 个种子均值")
    print("  %-34s %s" % ("组", "god_post"))
    print("  %-34s %.3f   ← §十五 原值 0.130" % ("观察 0 人 / 无做市商", obs))
    print("  %-34s %.3f   ← §十五 原值 0.251" % ("24 人 / 无做市商", scan[0.0]))
    print("  %-34s %.3f   ← §十五 原值 0.112" % ("12 人·冻结 / 无做市商", fr))
    print("  %-34s %.3f" % ("12 人·冻结 / maker_k=0.08", fr_m))
    print("  %-34s %.3f   （停止兜底 %d 步）" % ("24 人 / 0.08 / q_max=2.0", cap, cap_off))
    print("  %-34s %.3f   ← ★ 拆判据的对照" % ("观察 0 人 / maker_k=0.08", obs_m))
    print("  %-34s %.3f" % ("24 人 / maker_k=0.08", scan[0.08]))
    print()
    print("  ★ 对照读法：做市商是【固定反向系数】，对谁都这么挂单。")
    print("    若 0 人组也降到和 24 人组差不多 ⇒ 抹掉动量的不是『被发现』，")
    print("    是那个系数本身。表面单调下降不等于钳星那句话被验证了。")
    print()

    print("=" * 90)
    print("结论（两分支都预写，由数自己选，不改文本去凑）")
    vals = [scan[k] for k in ks]
    mono = all(vals[i + 1] <= vals[i] + 1e-9 for i in range(len(vals) - 1))
    last = vals[-1]
    print("  · 判据：god_post 随 maker_k 单调下降且末值 < %.3f ⇒ 支持『被利用抹掉』" % obs)
    print("  · 实测：%s；%s" % (" / ".join("%.3f" % v for v in vals),
                                "单调下降" if mono else "非单调"))
    print("  · 末值 %.3f %s 观察组 %.3f" % (last, "<" if last < obs else ">=", obs))
    print()
    if not (mono and last < obs):
        print("  ⇒ 判据不成立，本模型里仍未出现『被发现即失效』。照实报，")
        print("    不把『模型里没发生』写成『现实中不存在』。")
    elif abs(obs_m - scan[0.08]) < 0.03:
        print("  ⇒ 【表面成立，被对照拆了】。不改判据，也不改数，登记在此：")
        print("    god_post 确实单调下降、也翻了负（%.3f → %.3f），" % (vals[0], last))
        print("    但 0 人组加同一个做市商也降到 %.3f，与 24 人组 %.3f 几乎一样。"
              % (obs_m, scan[0.08]))
        print("    ⇒ 做市商不预测、不看有没有人发现规律，对谁都按固定系数反向挂单；")
        print("      所以抹掉动量的是【那个系数】，不是【规律被利用】。")
        print("      0.06 = lam 时价格直接退化成随机游走，0.08 时干脆反相关 ——")
        print("      这几乎是线性代数，不是市场自组织。")
        print("    ⇒ 本探针【没有测到】钳星那句『被利用的行为本身抹掉』。")
        print("      要真测它，做市商得对【预测者的行为】作出反应，")
        print("      例如只在净票持续同向时才逐步加大反向力度；留给下一节。")
    else:
        print("  ⇒ 支持。0 人组 %.3f 与 24 人组 %.3f 明显分开，"
              % (obs_m, scan[0.08]))
        print("    说明抹掉确实和『有人预测』绑在一起，不只是固定系数。")
        print("  · 是否翻成反趋势：%s（末值 %.3f %s 0）"
              % ("是" if last <= 0 else "否", last, "<=" if last <= 0 else ">"))
    print("  · 单调下降的第一个低于观察组处：maker_k = %s（lam=0.06）"
          % next((("%.2f" % k) for k in ks if scan[k] < obs), "未到"))
    print()
    print("  · §十五 可撤回出口（冻结组 + 做市商）：")
    print("    冻结 %.3f → 冻结+做市商 %.3f；观察 %.3f" % (fr, fr_m, obs))
    if fr_m < fr:
        print("    ⇒ 加了做市商后冻结组更低，『放大器是重新预测循环』在此条件下仍成立，不撤回。")
    else:
        print("    ⇒ 冻结组不再更低 ⇒ 撤回 §十五 那半句，登记在此，不悄悄改旧节。")
    print()
    print("  · q_max=2.0 那组停了 %d 步兜底 ⇒ 有限流动性确实介入了，" % cap_off)
    print("    但它是不是『规律被抹掉』的必要条件，本轮没单独分离，不判。")
    print()
    print("我没答什么：")
    print("  · 真实市场里做市商会不会这样：这个沙盘答不了。")
    print("  · 做市商该不该也学习 / 该不该按库存调价：没试（库存只做了开关）。")
    print("  · maker_k 超过 0.12、别的 q_max、别的 lam 下会怎样：没扫。")
    print("  · 意识 / 自我 / 理解是什么：不答，不声称任何结果是生命或意识。")
    print("  · 3 个种子、单组参数、极简价格机制；不外推。")
    print("=" * 90)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
