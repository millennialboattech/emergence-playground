# -*- coding: utf-8 -*-
"""
消融实验：肥尾和波动聚集，分别来自哪个机制？

凌翼的方法：关掉某类交易者 / 某机制，看现象是否消失。

三个可开关机制（market_v2 里）：
  herd     趋势派羊群（追涨杀跌正反馈）
  stop     止损离场（恐慌清仓）
  leverage 杠杆爆仓（级联）

我们固定其他条件，逐一开关，看：
  峰度（肥尾） 和 |收益|自相关（波动聚集） 各自怎么变。
"""

import sys
for _sn in ("stdout", "stderr"):
    _st = getattr(sys, _sn, None)
    if _st is not None:
        try:
            _st.reconfigure(encoding="utf-8")
        except Exception:
            pass

import statistics
from market_v2 import run, returns


def acf(x, lag=1):
    n = len(x)
    mm = statistics.mean(x)
    num = sum((x[i] - mm) * (x[i - lag] - mm) for i in range(lag, n))
    den = sum((xi - mm) ** 2 for xi in x)
    return num / den if den else 0.0


def kurt(x):
    m = statistics.mean(x)
    var = sum((xi - m) ** 2 for xi in x) / len(x)
    if var == 0:
        return 0.0
    m4 = sum((xi - m) ** 4 for xi in x) / len(x)
    return m4 / (var ** 2)


def measure(herd, stop, leverage, seed=7):
    prices, _ = run(n=300, rounds=3000, seed=seed,
                    value_frac=0.2, trend_frac=0.8, random_frac=0.0,
                    trend_herd=herd, stop_loss=stop, leverage=leverage)
    r = returns(prices)
    return kurt(r), acf([abs(x) for x in r], 1), acf(r, 1)


def main():
    print("=" * 72)
    print("消融实验 · 肥尾/波动聚集 各自来自哪个机制")
    print("  （峰度>3=肥尾；|收益|自相关>0.05=波动聚集）")
    print("=" * 72)
    print()
    print(f"{'实验':<28} {'峰度':>8} {'|收益|自相关':>12} {'收益自相关':>10}")

    cases = [
        ("全关（纯简单规则）", False, False, False),
        ("只开羊群", True, False, False),
        ("只开止损", False, True, False),
        ("只开杠杆", False, False, True),
        ("全开（v2 默认）", True, True, True),
    ]
    results = {}
    for label, herd, stop, lev in cases:
        k, vak, rak = measure(herd, stop, lev)
        results[label] = (k, vak, rak)
        print(f"{label:<28} {k:>8.1f} {vak:>+12.3f} {rak:>+10.3f}")

    print()
    print("解读（只看趋势，不做统计推断）：")
    print("  · 哪个机制单独开启时，峰度明显高于「全关」→ 它贡献了肥尾")
    print("  · 哪个机制单独开启时，|收益|自相关明显为正 → 它贡献了波动聚集")
    print("  · 若「全关」也已经有肥尾/聚集，说明它们来自更底层的简单规则本身")
    print()
    print("边界：单种子、单参数，结论仅限这个极小模型，不可外推。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
