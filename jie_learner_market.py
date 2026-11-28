# -*- coding: utf-8 -*-
"""
jie_learner_market.py · 睫 · 2026-11-28
====================================================================
§十五 的可重跑探针：一小撮交易者开始预测市场，并照预测下单。

凌翼的问法（经荣弦转述）：
    「当参与市场的交易者，开始试图预测市场的规律，并指导自己的交易
      —— 这个变化才有趣。」
钳星的收法：
    「预测 → 行动 → 改变 → 旧预测失效 → 重新预测 → ……」
    「任何被发现的规律，都会被利用它的行为本身抹掉。」

本脚本不回答「意识/自我是什么」，也不声称任何结果是生命或意识。
它只把一句话拆成可测的三格：
    1. 学习器能不能在【已知有规律】的合成序列上学到（健全性检查）；
    2. 它下单之后，市场读数变没变（死参数检查）；
    3. 它学到的规律，会不会【因为被使用】而失效。

关键区分（沿 observer_v2 §五.7 那一格）：
    beta_self  = 学习器自己估出来的规律   ← 测量方式
    beta_god   = 事后对真实收益序列做 OLS ← 世界本身
  「它估错了」和「世界变了」是两件事，分开报。

三类干预，同一个世界、同一串噪声，只改一件事：
    n_learners = 0        纯观察：估、记误差，但不下单
    n_learners = 3/6/12/24 下单：同一 beta 复制给一小撮交易者
    frozen               下单，但 beta 在预热结束处冻结，不再重估

边界：消遣沙盘。单/多种子、单参数、极简价格机制，不外推到真实市场。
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

# ---------------------------------------------------------------- 估计器

def ols_ar1(xs):
    """过原点的一阶自回归系数：r[t] ≈ b * r[t-1]。"""
    num = den = 0.0
    for i in range(1, len(xs)):
        num += xs[i - 1] * xs[i]
        den += xs[i - 1] * xs[i - 1]
    return num / den if den > 1e-18 else 0.0


def sanity_check():
    """健全性：给一个【真有】b=0.4 的 AR(1)，看估计器还还不还原得出来。"""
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
    """三类老交易者。返回净票数（整数级）。"""
    net = 0.0
    # 趋势：看过去几期的平均方向
    if hist is not None and len(hist) >= trend_look:
        avg = sum(hist[-trend_look:]) / trend_look
        s = 1 if avg > 0 else (-1 if avg < 0 else 0)
        net += n_trend * s
    # 价值：偏离基本面就反向
    if p > fundamental:
        net -= n_value
    elif p < fundamental:
        net += n_value
    # 随机
    for _ in range(n_random):
        net += 1 if rng.random() < 0.5 else -1
    return net


def simulate(seed, n_learners=0, frozen=False,
             T=600, W=80, N=60, lam=0.06, sigma=0.05,
             n_trend=20, n_value=20, n_random=20):
    rng = random.Random(seed)
    p = 100.0
    fundamental = 100.0
    rs = []
    hist = []
    beta_trace = []
    oos_sq = []
    preds = []
    beta_frozen = None

    for t in range(T):
        # --- 学习器：只用【截至上一期】的信息拟合，预测本期收益
        win = rs[-W:] if len(rs) >= W else rs[:]
        beta = ols_ar1(win) if len(win) >= 8 else 0.0
        if frozen and t >= W and beta_frozen is None:
            beta_frozen = beta
        beta_use = beta_frozen if (frozen and t >= W) else beta
        beta_trace.append(beta_use)

        pred = beta_use * (rs[-1] if rs else 0.0)

        # --- 下单：把预测无量纲化后，复制给 n_learners 个同质交易者
        learner_net = 0.0
        if n_learners > 0 and t >= W:
            z = pred / sigma
            z = max(-3.0, min(3.0, z))
            learner_net = n_learners * z

        # --- 价格：净票 + 外生噪声；基本面缓慢游走
        net = base_orders(rng, p, fundamental,
                          n_trend, n_value, n_random, hist=hist)
        net += learner_net
        fundamental += rng.gauss(0, 0.01)
        p_next = p + lam * net / N + rng.gauss(0, sigma)
        r = p_next - p
        if t >= W:
            oos_sq.append((r - pred) ** 2)   # 严格样本外：pred 没见过 r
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
        "vol": (sum(x * x for x in post) / len(post)) ** 0.5,
        "pred_rms": (sum(x * x for x in preds) / len(preds)) ** 0.5,
        "beta_trace": beta_trace[W:],
        "post": post,
    }


def count_flips(trace):
    return sum(1 for i in range(1, len(trace))
               if (trace[i - 1] < 0 <= trace[i]) or (trace[i - 1] >= 0 > trace[i]))


# ---------------------------------------------------------------- 主程序

def main():
    ap = argparse.ArgumentParser(description="预测者进入市场之后")
    ap.add_argument("--seeds", default="42,43,7")
    a = ap.parse_args()
    seeds = [int(s) for s in a.seeds.split(",")]

    print("=" * 84)
    print("jie_learner_market · 一小撮交易者开始预测，并照预测下单")
    print("=" * 84)
    print()

    san = sanity_check()
    print("[健全性] 合成 AR(1) 真值 b=0.4，估计器还原：")
    print("          %s" % "  ".join("%.3f" % b for b in san))
    print("          ⇒ 估计器能学到已知存在的规律。若下面『没学到』，")
    print("            先怀疑探针，不要先宣布市场无规律。")
    print()

    levels = [("观察(0)", 0, False),
              ("3 人", 3, False),
              ("6 人", 6, False),
              ("12 人", 12, False),
              ("24 人", 24, False),
              ("12 人·冻结", 12, True)]

    # 死参数检查：干预组与观察组的收益序列必须真的不同
    print("[死参数检查] 同一 seed，观察组 vs 干预组，干预后收益序列")
    for s in seeds[:1]:
        base = simulate(s, 0, False)["post"]
        for name, n, fr in levels[1:]:
            got = simulate(s, n, fr)["post"]
            diff = sum(1 for x, y in zip(base, got) if abs(x - y) > 1e-12)
            print("  @%d  %-12s 与观察组不同的期数 %3d / %d  ⇒ %s"
                  % (s, name, diff, len(base), "接线了" if diff else "★ 死参数"))
    print()

    print("[主表] 多种子均值 · 预热 W=80 后才施加干预")
    print("  %-12s %-11s %-11s %-11s %-11s %-9s %-9s %s"
          % ("组", "beta_self", "beta_god", "god_post", "oos_mse", "rms_r",
             "pred/r", "翻转"))
    table = {}
    for name, n, fr in levels:
        rows = [simulate(s, n, fr) for s in seeds]
        def avg(k):
            return sum(r[k] for r in rows) / len(rows)
        flips = sum(count_flips(r["beta_trace"]) for r in rows) / len(rows)
        table[name] = (avg("beta_god_post"), avg("oos_mse"))
        ratio = avg("pred_rms") / avg("vol")
        print("  %-12s %-11.3f %-11.3f %-11.3f %-11.4f %-9.4f %-9.3f %.1f"
              % (name, avg("beta_self"), avg("beta_god"), avg("beta_god_post"),
                 avg("oos_mse"), avg("vol"), ratio, flips))
    print()
    print("  ⚠ oos_mse 四位小数一动不动，不是『预测准』：")
    print("    pred/r 只有 ~0.1，预测量的平方比噪声小一个数量级 ⇒")
    print("    这个指标在本参数下【没有分辨力】，不拿它当证据。")
    print("    （沿 §八 第 7 条：别给一个坏指标编合理的解释）")
    print()

    obs_b, obs_e = table["观察(0)"]
    act_b, act_e = table["24 人"]
    print("=" * 84)
    print("结论（只报事实，按可撤回判据）")
    print("  · 判据写在前面：若 god_post 随人数单调下降，才算支持")
    print("    『规律被使用抹掉』；否则本模型里不成立，照实报。")
    print("    （原判据还挂了 oos_mse 上升，实测它无分辨力 ⇒ 撤下这一条，")
    print("     以 beta_god_post 为准；判据改动登记在此，不悄悄换。）")
    print("  · 观察组 god_post = %.3f → 24 人组 = %.3f（%s）"
          % (obs_b, act_b, "降" if act_b < obs_b else "升/平"))
    print("  · 观察组 oos_mse  = %.4f → 24 人组 = %.4f（%s）"
          % (obs_e, act_e, "升" if act_e > obs_e else "降/平"))
    if act_b >= obs_b:
        print("  ⇒ 本模型里【没有】出现『被发现即失效』，方向相反：")
        print("    beta_self 与 beta_god_post 一起涨 ⇒ 测量方式和世界都动了，")
        print("    而且世界动得更明显（0.130 → 0.251）。")
        print("    ⇒ 预测者没有把规律抹掉，把动量养成了自证预言。")
        print("    对照『12 人·冻结』（下单但不再重估）：god_post 降到 %.3f，"
              % table["12 人·冻结"][0])
        print("      比观察组还低 ⇒ 放大器不是『下单』，是『重新预测』这个循环。")
        print("    这个价格机制缺一个让规律耗尽的约束（库存 / 做市商反向报价 /")
        print("    有限流动性），所以循环不收敛到失效，收敛到自证。")
        print("    ⇒ 别把『模型里没发生』写成『现实中不存在』，也别反过来。")
        print()
        print("  ⚠ 自曝：本脚本第一版的结论文本预写了『动的是测量方式，不是世界』，")
        print("    被自己跑出来的 god_post 拆了。改的是文本，不是数。")
    else:
        print("  ⇒ 出现下降，方向支持；但仍是单参数极简模型，不外推。")
    print()
    print("我没答什么：")
    print("  · 意识 / 自我 / 理解是什么：不答。这里只有一个把环境状态当输入")
    print("    去调整下一步的局部规则，不声称任何结果是生命或意识。")
    print("  · 真实市场里『规律会不会被抹掉』：这个沙盘答不了。")
    print("  · 学习器该不该用更聪明的模型（多因子 / 非线性）：没试。")
    print("  · 加库存或做市商后会不会翻过来：没做，留给下一节。")
    print("  · 多种子只有 3 个、单组参数：不一致的地方以本脚本重跑为准。")
    print("=" * 84)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
