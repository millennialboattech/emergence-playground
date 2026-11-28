# -*- coding: utf-8 -*-
"""
emergence-playground · 第六个世界：观察者效应（观测促进坍缩）
================================================================
船长 2026-11-27 的想法：
  把"存在就是坍缩的效果、我们是彼此的观测者"写进规则——
  看"可能性变成存在"是否让结构更容易、更稳定地出现。

最小模型（一维，Rule 90 为例）：
  · 每个格子有一个"确定性强度" w_i（初始低 → 偏随机/叠加）
  · 更新时，格子以概率 p(w_i) 遵守规则，否则随机翻转
  · w_i 的演化：格子被"观测"（邻居们活跃、或自身周围形成结构）越多，
      w_i 越高 → 越确定 → 越可能维持结构 → 又吸引更多观测
     （形成"存在促进确定性、确定性促进存在"的正反馈）

关键对照：
  · OFF：w_i 恒为某个常数（无观测效应，纯概率）
  · ON ：w_i 随"被观测程度"演化（有观测效应）

我们要测：同样起步于随机种子，ON 的世界（有观测）是否比 OFF 的世界，
          长出了更稳定、更持久、更可辨识的结构。
"""

import random


def rule90(cells, i):
    n = len(cells)
    l = cells[i - 1] if i > 0 else 0
    r = cells[i + 1] if i < n - 1 else 0
    return l ^ r


def step_off(cells, p_const, rng):
    """无观测：每个格子用固定概率 p_const 遵守规则。"""
    n = len(cells)
    out = [0] * n
    for i in range(n):
        if rng.random() < p_const:
            out[i] = rule90(cells, i)
        else:
            out[i] = 1 if rng.random() < 0.5 else 0
    return out


def step_on(cells, w, p_min, gain, rng):
    """有观测：确定性 w_i 随"被观测程度"演化。

    w_i 的更新：一个格子"被观测的程度"，用它的【左右邻居+自己】
    里活跃格的数量来近似 —— 活跃邻居越多，说明它处在"结构"里，
    被"观测"得越多，于是 w_i 升高。
    """
    n = len(cells)
    out = [0] * n
    w2 = [0.0] * n
    for i in range(n):
        # 观测强度 = 周围活跃数（含自己），人眼式"它在结构里就有更多存在"
        l = cells[i - 1] if i > 0 else 0
        c = cells[i]
        r = cells[i + 1] if i < n - 1 else 0
        observed = l + c + r  # 0..3
        # w 升高：越被观测越确定
        w2[i] = w[i] + gain * observed
        w2[i] = min(1.0, w2[i])
        # 遵守概率 = p_min + (1-p_min)*w2[i]  （w 越高越遵守）
        p_obey = p_min + (1.0 - p_min) * w2[i]
        if rng.random() < p_obey:
            out[i] = rule90(cells, i)
        else:
            out[i] = 1 if rng.random() < 0.5 else 0
    return out, w2


def render(cells):
    return ''.join('█' if c else ' ' for c in cells).rstrip()


def main():
    import sys
    p_min = float(sys.argv[1]) if len(sys.argv) > 1 else 0.5
    gain = float(sys.argv[2]) if len(sys.argv) > 2 else 0.08
    steps = int(sys.argv[3]) if len(sys.argv) > 3 else 30
    width = int(sys.argv[4]) if len(sys.argv) > 4 else 121

    # 对照 OFF：固定概率 = p_min + (1-p_min)*0.5 = 中间值，公平起见取 0.75
    p_const = p_min + (1.0 - p_min) * 0.5

    # 同一种子起步
    seed = 3
    rng_off = random.Random(seed)
    rng_on = random.Random(seed)

    init = [0] * width
    init[width // 2] = 1

    # OFF
    cells_off = list(init)
    frames_off = [cells_off]
    for _ in range(steps):
        cells_off = step_off(cells_off, p_const, rng_off)
        frames_off.append(cells_off)

    # ON
    cells_on = list(init)
    w = [0.0] * width
    frames_on = [cells_on]
    for _ in range(steps):
        cells_on, w = step_on(cells_on, w, p_min, gain, rng_on)
        frames_on.append(cells_on)

    print(f"# 观察者效应对照 · p_min={p_min} gain={gain} · {steps} 步")
    print()
    print("=== OFF（无观测，纯概率 p=%.2f）===" % p_const)
    for f in frames_off:
        print("  " + render(f))
    print()
    print("=== ON（有观测：被观测越多越确定）===")
    for f in frames_on:
        print("  " + render(f))

    # 量化：最后一行，ON 是否比 OFF 有更"集中"的结构（亮格更聚、而非均匀散）
    def structure_score(cells):
        ones = [i for i, c in enumerate(cells) if c]
        if not ones:
            return 0.0
        # 用"亮格之间平均距离"衡量聚集度：越小越聚集
        gaps = [ones[i + 1] - ones[i] for i in range(len(ones) - 1)]
        if not gaps:
            return 0.0
        import statistics
        return statistics.mean(gaps)

    so = structure_score(cells_off)
    sn = structure_score(cells_on)
    print()
    print("=== 最终一行 亮格平均间距（越小=越聚集=越有结构）===")
    print(f"  OFF(无观测): {so:.2f}")
    print(f"  ON (有观测): {sn:.2f}")
    if sn < so:
        print("  → 有观测的世界，结构更聚集（更稳定/更成块）")
    elif sn > so:
        print("  → 有观测的世界，反而更分散（观测没帮着聚结构）")
    else:
        print("  → 两者相当")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
