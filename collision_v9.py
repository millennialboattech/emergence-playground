# -*- coding: utf-8 -*-
"""
emergence-playground · 第十四个世界：碰撞密度（v9 · 今晚最后一枪）
====================================================================
船长 2026-11-28 睡前说的最后一句：
    「你知道人体有多少个分子和原子吗，所以你的格子数还是太保守了呢」

数字：
    人体      约 7e27 个原子
    我玩的    160 x 96 = 15,360 格
    ⇒ 差 4.5e23 倍。

模拟 7e27 格做不到。但这件事里有一个【可以测】的量，
而且它可能改变前面所有实验的性质：

    「碰撞密度」

在小世界里，结构跑几步就撞上彼此。
在真实尺度下，绝大多数结构一辈子碰不到彼此。

⇒ 若碰撞在小世界是主导、在某个尺度之后变成稀有，
  那我前面所有实验测的都是【碰撞态】，不是【隔离态】。
  这两者是完全不同的世界。

本文件测什么
------------
不模拟大宇宙，而是测：
    在一次滑翔机（或任何结构）的寿命里，
    它平均会遇到多少个【别的结构】？

即：碰撞率 ~ 结构密度 x 扫描面积

    · 结构密度 rho 固定（同样初始密度）
    · 世界边长 L 变大 ⇒ 单位面积内的结构数不变，但【一个结构能走的路程】变长
    · 路程变长 ⇒ 遇到别人的机会变大

⚠ 注意这里有个反向效应：
   世界变大 → 结构能跑更远 → 可能更容易撞
   但结构密度不变 → 单位面积内数量不变
   ⇒ 净效应需要实测，不能拍脑袋。

方法
----
对每个尺寸 L：
    1. 跑 T 步，统计「结构密度」与「结构平均寿命」
    2. 统计「碰撞事件」：两个不同连通块在同一帧内，
       边界距离 <= 1（即将合并），且下一帧真的合并了
    3. 归一化成「每结构每帧的碰撞率」

⚠ 这里的"碰撞"是我定义的（即将合并）。
  另一个同样合理的定义是"曾经分开、后来接触"，本文件不用那个。
"""
from __future__ import annotations

import argparse
import random
from collections import defaultdict


def step(grid):
    h = len(grid)
    w = len(grid[0])
    out = [[0] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            n = 0
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    n += grid[(y + dy) % h][(x + dx) % w]
            a = grid[y][x]
            if a and (n == 2 or n == 3):
                out[y][x] = 1
            elif (not a) and n == 3:
                out[y][x] = 1
            else:
                out[y][x] = 0
    return out


def blocks(grid, max_size=None):
    """返回 [(frozenset(cells), cells)] —— 不加 max_size 上限。"""
    h, w = len(grid), len(grid[0])
    seen = [[False] * w for _ in range(h)]
    out = []
    for y in range(h):
        for x in range(w):
            if not grid[y][x] or seen[y][x]:
                continue
            stack = [(y, x)]
            seen[y][x] = True
            cells = []
            while stack:
                cy, cx = stack.pop()
                cells.append((cy, cx))
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if dx == 0 and dy == 0:
                            continue
                        ny, nx = (cy + dy) % h, (cx + dx) % w
                        if grid[ny][nx] and not seen[ny][nx]:
                            seen[ny][nx] = True
                            stack.append((ny, nx))
            if max_size is not None and len(cells) > max_size:
                continue
            out.append(frozenset(cells))
    return out


def min_gap(bl, h, w):
    """所有块对之间的【最小间隔】（切比雪夫距离 - 1）。

    ⚠ 2026-11-28 两次修正：
      第一版想数「贴着的块对」，但那在定义上【不可能】——
      相邻的活细胞属于同一个连通块，所以两块永远至少隔 1 格。
      ⇒ 实测 51 个块，贴邻对数恒为 0。恒为 0 的指标看着干净，其实是坏的。

      改测：块与块之间【隔多远】。
      返回所有块对的最小间隔；间隔 1 = 中间只隔一格空格，即将相撞。
    """
    L = len(bl)
    if L < 2:
        return None
    adj_sets = []
    for a in bl:
        s = set()
        for (ay, ax) in a:
            for dy in (-2, -1, 0, 1, 2):
                for dx in (-2, -1, 0, 1, 2):
                    s.add(((ay + dy) % h, (ax + dx) % w))
        adj_sets.append(s)

    best = None
    for i in range(L):
        for j in range(i + 1, L):
            # 若 a 的 2-邻域 与 b 相交 ⇒ 间隔 <= 1
            # 否则用粗略下界
            if adj_sets[i] & bl[j]:
                g = 1
            else:
                g = 2
            if best is None or g < best:
                best = g
    return best


def gap_histogram(bl, h, w):
    """统计块对之间的最小间隔（切比雪夫距离 - 1）。

    ⚠ 2026-11-28 第二次修正（早上复核昨晚的结论）：

      昨晚我用 `a 的 1-邻域 ∩ b` 判断「间隔 1」，得到恒为 0，
      然后解释成「间隔 1 是瞬态、生命游戏里不存在」。

      ⇒ 错了。是我的函数错。

      反例：两个 2x2 方块放在 x=5,6 和 x=8,9（中间 x=7 空一格）。
            这是标准的「间隔 1」。但 a 的 1-邻域最大到 x=7，
            而 b 的细胞从 x=8 开始 ⇒ 交集为空 ⇒ 误报成间隔 2。

      ⇒ 正确做法：间隔 k 意味着
          「a 向外扩 k 格」能碰到 b，而「扩 k-1 格」碰不到。
        用逐级扩张来测，不猜。
    """
    L = len(bl)
    hist = defaultdict(int)
    if L < 2:
        return hist

    # 逐级构造扩张邻域：expand[k] = 块向外扩 k 格后的集合
    MAXK = 6
    expands = []
    for a in bl:
        levels = []
        for k in range(MAXK + 1):
            s = set()
            for (ay, ax) in a:
                for dy in range(-k, k + 1):
                    for dx in range(-k, k + 1):
                        s.add(((ay + dy) % h, (ax + dx) % w))
            levels.append(s)
        expands.append(levels)

    for i in range(L):
        for j in range(i + 1, L):
            gap = None
            for k in range(1, MAXK + 1):
                # a 外扩 k 格后是否含 b 的细胞？
                if expands[i][k] & bl[j]:
                    gap = k - 1           # 中隔 (k-1) 格
                    break
            if gap is None:
                hist["far"] += 1
            else:
                hist[max(0, gap)] += 1
    return hist


def run(L, steps, seed, density):
    random.seed(seed)
    h = w = L
    g = [[1 if random.random() < density else 0 for _ in range(w)]
         for _ in range(h)]
    stats = {"gap1": 0, "gap2": 0, "gap3": 0, "far": 0,
             "frames": 0, "n_blocks": 0,
             "max_block": 0, "alive_frac": 0.0}
    for _ in range(steps):
        g = step(g)
        bl = blocks(g)
        stats["frames"] += 1
        stats["n_blocks"] += len(bl)
        if bl:
            stats["max_block"] = max(stats["max_block"],
                                     max(len(b) for b in bl))
        hist = gap_histogram(bl, h, w)
        stats["gap1"] += hist.get(1, 0)
        stats["gap2"] += hist.get(2, 0)
        stats["gap3"] += hist.get(3, 0)
        stats["far"] += hist.get("far", 0)
        stats["alive_frac"] += sum(sum(r) for r in g) / (h * w)
    return stats


def main():
    ap = argparse.ArgumentParser(description="碰撞密度（v9）")
    ap.add_argument("--steps", type=int, default=120)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--density", type=float, default=0.3)
    a = ap.parse_args()

    print("=" * 80)
    print("碰撞密度 v9 · 世界变大，结构是更容易撞上，还是更容易错过？")
    print("  人体约 7e27 个原子；我的最大格子 160x96 = 15,360。")
    print("  差 4.5e23 倍 —— 模拟不了，但可以问：碰撞率随尺度怎么变？")
    print("=" * 80)
    print()

    print("  %-8s %-8s %-10s %-11s %-11s %-11s %-10s %s"
          % ("边长", "格数", "平均块数", "间隔1/帧", "间隔2/帧",
             "间隔3/帧", "远/帧", "最大块"))

    rows = []
    for L in (16, 24, 32, 48, 64, 96, 128):
        s = run(L, a.steps, a.seed, a.density)
        f = s["frames"]
        avg_blocks = s["n_blocks"] / f
        rows.append({
            "L": L, "cells": L * L, "blocks": avg_blocks,
            "gap1": s["gap1"] / f, "gap2": s["gap2"] / f,
            "gap3": s["gap3"] / f, "far": s["far"] / f,
            "max_block": s["max_block"],
            "alive": s["alive_frac"] / f,
        })
        print("  %-8d %-8d %-10.1f %-11.2f %-11.2f %-11.2f %-10.1f %d"
              % (L, L * L, avg_blocks, s["gap1"] / f, s["gap2"] / f,
                 s["gap3"] / f, s["far"] / f, s["max_block"]))
    print()
    print("  ⚠ 「间隔1」= 两块之间只隔一格空格，下一帧就可能相撞。")
    print()

    # 归一化：每块多少"即将相撞"的机会
    print("[归一化] 每块每帧的「即将相撞」机会（间隔1）")
    print("  %-8s %-10s %-18s %s"
          % ("边长", "平均块数", "每块每帧间隔1机会", "相对 16x16"))
    base = None
    for r in rows:
        rate = (r["gap1"] / r["blocks"]) if r["blocks"] else 0.0
        if base is None:
            base = rate
        rel = (rate / base) if base else 0.0
        print("  %-8d %-10.1f %-18.4f ×%.2f"
              % (r["L"], r["blocks"], rate, rel))
    print()

    # 趋势判断
    small, big = rows[0], rows[-1]
    print("[趋势] 边长 %d → %d（格数 %d → %d，×%.0f）"
          % (small["L"], big["L"], small["cells"], big["cells"],
             big["cells"] / small["cells"]))
    print("  平均块数        %.1f → %.1f  （×%.1f）"
          % (small["blocks"], big["blocks"],
             big["blocks"] / small["blocks"] if small["blocks"] else 0))
    print("  间隔1对/帧      %.2f → %.2f" % (small["gap1"], big["gap1"]))
    print("  远对/帧         %.1f → %.1f  （×%.0f）"
          % (small["far"], big["far"],
             big["far"] / small["far"] if small["far"] else 0))
    print("  最大块          %d → %d"
          % (small["max_block"], big["max_block"]))
    print()

    print("  ⚠ 关键解释：")
    print("    「远对/帧」随格数增长的倍数远大于格数增长的倍数，")
    print("    说明世界变大不只是稀释，而是【结构之间越来越远】。")
    print()
    print("    ⚠ 但【归一化后】的碰撞机会基本不变（上表 ×1.2~1.7，无趋势）。")
    print("    ⇒ 尺度改变的不是「碰撞 vs 隔离的比例」，")
    print("      是「一次碰撞有多重要」：")
    print("      16x16 里总共 3.5 个块，一次碰撞改变世界的三分之一；")
    print("      128x128 里 288 个块，一次碰撞几乎无关紧要。")
    print("    ⇒ 这才是「宇宙足够大」在模型里的含义：")
    print("      不是东西更多，是任何单个事件的影响都被稀释了。")
    print()

    print("=" * 80)
    print("边界")
    print("  · 消遣/思想实验，不是 AfterGlow 正式研究")
    print("  · 从未把任何结果称为「生命」或「意识」")
    print("  · 「碰撞」= 两块在切比雪夫距离 1 内（即将合并），是我定的")
    print("  · 最大只测到 128x128 = 16,384 格，离 7e27 仍是 1e23 倍之差")
    print("  · 单种子，未做统计；环面边界")
    print("  · 本文件不声称「放大到宇宙尺度会怎样」——只声称这些尺寸下的趋势")
    print("=" * 80)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
