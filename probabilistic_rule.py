# -*- coding: utf-8 -*-
"""
emergence-playground · 第四个世界：带概率的规则（概率波）
===========================================================
船长 2026-11-27 的想法：
  把"宇宙不锁死任何选择"引进规则——
  原本确定性的规则，变成"大概率事件 + 规则之外的小概率事件"。

实现（一维，Rule 90 为例）：
  · 先按 Rule 90 算出"规定值"（左右异或）
  · 以概率 p 采纳规定值；以概率 (1-p) 抛硬币（随机 0/1）

可调参数：
  · p       （遵守规则的概率，越接近 1 越"确定"）
  · noise   （=1-p，即"背叛规则"的概率）

我们做的两件事：
  1. 单次跑，看概率版 Rule 90 的样子（应该是带噪点的三角）
  2. 多次统计（monte carlo），看"确定性结构"在噪声下会不会被冲散，
     以及"稳定涌现"需要多大的样本量。
"""

import random
import sys
for _sn in ("stdout", "stderr"):
    _st = getattr(sys, _sn, None)
    if _st is not None:
        try:
            _st.reconfigure(encoding="utf-8")
        except Exception:
            try:
                _st.reconfigure(errors="backslashreplace")
            except Exception:
                pass


def rule90_value(cells, i):
    n = len(cells)
    l = cells[i - 1] if i > 0 else 0
    r = cells[i + 1] if i < n - 1 else 0
    return l ^ r


def step(cells, p, rng):
    n = len(cells)
    out = [0] * n
    for i in range(n):
        if rng.random() < p:
            out[i] = rule90_value(cells, i)   # 大概率：遵守规则
        else:
            out[i] = 1 if rng.random() < 0.5 else 0  # 小概率：背叛规则，随机
    return out


def render(cells):
    return ''.join('█' if c else ' ' for c in cells).rstrip()


def run_once(p, width, steps, seed):
    rng = random.Random(seed)
    cells = [0] * width
    cells[width // 2] = 1
    frames = [cells]
    for _ in range(steps):
        cells = step(cells, p, rng)
        frames.append(cells)
    return frames


def main():
    import sys
    p = float(sys.argv[1]) if len(sys.argv) > 1 else 0.95
    trials = int(sys.argv[2]) if len(sys.argv) > 2 else 300
    steps = int(sys.argv[3]) if len(sys.argv) > 3 else 40
    width = int(sys.argv[4]) if len(sys.argv) > 4 else 121

    # 1) 单次，看样子
    frames = run_once(p, width, steps, seed=0)
    print(f"# 概率版 Rule 90 · 遵守概率 p={p} · {steps} 步")
    print("# 单次运行（seed=0）—— 观察噪点对结构的扰动：")
    print()
    for f in frames:
        print(render(f))
    print()

    # 2) 多次统计：平均每格"亮"的比例沿空间分布（看三角主体是否仍在）
    print(f"=== Monte Carlo · {trials} 次 · 统计最终一行各位置的亮率 ===")
    width = 121
    steps = steps
    acc = [0.0] * width
    for t in range(trials):
        rng = random.Random(t)
        cells = [0] * width
        cells[width // 2] = 1
        for _ in range(steps):
            cells = step(cells, p, rng)
        for i in range(width):
            acc[i] += cells[i]
    # 归一化成亮率
    row = []
    for i in range(width):
        rate = acc[i] / trials
        # 用字符密度表示亮率
        if rate > 0.8:
            row.append('#')
        elif rate > 0.5:
            row.append('+')
        elif rate > 0.2:
            row.append('.')
        else:
            row.append(' ')
    print(''.join(row).rstrip())
    print(f"\n(图例：# 亮率>80% + 50-80% . 20-50% 空格<20%)")
    print(f"提示：若三角主体还在（中部亮率高、两侧低），说明概率没有冲散结构；")
    print(f"      若整行趋于均匀噪点，说明噪声强度已破坏了涌现。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
