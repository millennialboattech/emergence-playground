# -*- coding: utf-8 -*-
"""
emergence-playground · 第五个世界：概率波（连续概率场）
===========================================================
船长的修正（2026-11-27）：
  0.95/0.05 太二选一，不像"概率波"。
  真正像量子概率波的是【连续的概率密度】，随位置平滑变化，
  而不是"遵守/翻转"的硬门。

实现：
  · 每个格子有一个"遵守规则的概率" p(x)，它随位置 x 平滑变化（余弦波）
  · 更新时：以概率 p(x) 采纳规则值，以 1-p(x) 随机翻转
  · 于是整个空间是一张"概率地形"——有的地方几乎确定、有的地方高度随机

同时：扫描多个规则（30/90/110/184...），看哪个规则
      在"概率波地形"下仍能长出可辨识的稳定结构（即"抗噪"）。
"""

import random
import math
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


def rule_value(rule, cells, i):
    n = len(cells)
    l = cells[i - 1] if i > 0 else 0
    c = cells[i]
    r = cells[i + 1] if i < n - 1 else 0
    p = (l << 2) | (c << 1) | r
    return (rule >> p) & 1


def make_prob_wave(width, base_p, amp, wavelength):
    """返回一个概率场 p(x)：base_p + amp*cos(2πx/wavelength)。

    这样 p(x) 是连续值（不是硬门），像一个概率波。
    """
    field = []
    for x in range(width):
        p = base_p + amp * math.cos(2 * math.pi * x / wavelength)
        p = max(0.0, min(1.0, p))  # 钳到 [0,1]
        field.append(p)
    return field


def step(cells, pfield, rule, rng):
    n = len(cells)
    out = [0] * n
    for i in range(n):
        if rng.random() < pfield[i]:
            out[i] = rule_value(rule, cells, i)
        else:
            out[i] = 1 if rng.random() < 0.5 else 0
    return out


def run(rule, width, steps, base_p, amp, wavelength, seed):
    rng = random.Random(seed)
    pfield = make_prob_wave(width, base_p, amp, wavelength)
    cells = [0] * width
    cells[width // 2] = 1
    frames = [cells]
    for _ in range(steps):
        cells = step(cells, pfield, rule, rng)
        frames.append(cells)
    return frames, pfield


def render(cells):
    return ''.join('█' if c else ' ' for c in cells).rstrip()


def main():
    import sys
    base_p = float(sys.argv[1]) if len(sys.argv) > 1 else 0.9
    amp = float(sys.argv[2]) if len(sys.argv) > 2 else 0.1
    wavelength = float(sys.argv[3]) if len(sys.argv) > 3 else 20.0
    steps = int(sys.argv[4]) if len(sys.argv) > 4 else 30
    width = int(sys.argv[5]) if len(sys.argv) > 5 else 121

    # 先打印概率波地形本身
    pfield = make_prob_wave(width, base_p, amp, wavelength)
    print("# 概率波地形 p(x) —— 越亮的 1 越接近确定，越低越随机")
    wave = ''.join('#' if p > 0.9 else ('+' if p > 0.8 else ('.' if p > 0.7 else ' ')) for p in pfield)
    print(wave)
    print(f"(base_p={base_p} amp={amp} wavelength={wavelength})")
    print()

    # 扫描多个规则，各跑一次，看哪个有"结构"
    print("=== 各规则在概率波下的单次结果（[Rule N]）===")
    for rule in (30, 90, 110, 184, 150, 22):
        frames, _ = run(rule, width, steps, base_p, amp, wavelength, seed=7)
        print(f"[Rule {rule}]")
        for f in frames:
            line = render(f)
            if line.strip():
                print("  " + line)
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
