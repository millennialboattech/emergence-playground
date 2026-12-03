# -*- coding: utf-8 -*-
"""
ashu_adapt_cycle.py · 阿枢 · 2026-12-03
§五十二 行为周期探针：自适应胆量的 mean-risk 轨迹里，到底有没有
"慢周期 boom-bust 波"，还是只是逐步噪声（win/lose 交替 → exp(η·r1) 抖）？

方法：对单条长轨迹做 W 步滚动均值（低通），比较
  · 原始 mean-risk 斜率符号翻转次数
  · 滚动均值斜率符号翻转次数（W 越大越只留慢结构）
若翻转数随 W 增大迅速塌到个位数 → 是噪声不是周期；
若即便 W 很大仍稳定有若干次方向反转 → 确有慢周期。
另报 mean-risk 路径的一阶自相关（lag=1，噪声高→≈负/近0；有周期→中段正）。
纯诊断，不改仿真、不消耗 RNG、不入库。
"""
from __future__ import annotations
import io, os, importlib.util

here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    "ashu_market_adapt", os.path.join(here, "ashu_market_adapt.py"))
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


def smooth(xs, W):
    if W <= 1:
        return list(xs)
    out = []
    for i in range(len(xs)):
        a = max(0, i - W // 2)
        b = min(len(xs), i + W // 2 + 1)
        out.append(sum(xs[a:b]) / (b - a))
    return out


def sign_revs(xs):
    r = 0
    for t in range(2, len(xs)):
        d1 = xs[t - 1] - xs[t - 2]
        d2 = xs[t] - xs[t - 1]
        if d1 * d2 < 0:
            r += 1
    return r


def lag1_autocorr(xs):
    n = len(xs)
    if n < 3:
        return 0.0
    m = sum(xs) / n
    var = sum((x - m) ** 2 for x in xs)
    if var < 1e-12:
        return 0.0
    cov = sum((xs[t] - m) * (xs[t + 1] - m) for t in range(n - 1))
    return cov / var


def main():
    seeds = [42, 7, 99, 123, 8]
    K = 6
    rounds = 4000
    print("=" * 96)
    print("§五十二 行为周期探针 · mean-risk 是慢波还是噪声  (K=%d rounds=%d η=0.15)" % (K, rounds))
    print("=" * 96)
    print("  %-6s %-10s | 原始翻转 | W=50 | W=200 | W=500 | lag1自相关" % ("seed", "mode"))
    for mode in ("open", "burn_only"):
        for sd in seeds:
            w = M.OpenWorld(sd, K=K, mode=mode, copy_pool=True,
                            risk_enabled=True, adaptive_enabled=True,
                            adapt_eta=0.15)
            w.run(rounds)
            mr = [sum(rr) / len(rr) for rr in w.risk_hist]
            r0 = sign_revs(mr)
            r50 = sign_revs(smooth(mr, 50))
            r200 = sign_revs(smooth(mr, 200))
            r500 = sign_revs(smooth(mr, 500))
            ac1 = lag1_autocorr(mr)
            print("  %-6d %-10s | %8d | %5d | %5d | %5d | %+7.3f" % (
                sd, mode, r0, r50, r200, r500, ac1))
        print("  " + "-" * 70)
    print("\n判读：若翻转数随窗口增大而坍塌→胆量轨迹是逐步噪声(过度自信只对瞬时盈亏反应)，")
    print("      若仍保留若干次→确有慢 boom-bust 周期。lag1 接近 0/负=噪声，中段正=有惯性/周期。")


if __name__ == "__main__":
    main()
