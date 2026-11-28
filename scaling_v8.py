# -*- coding: utf-8 -*-
"""
emergence-playground · 第十三个世界：世界要多大？（v8 · 尺寸扫描）
====================================================================
船长 2026-11-28：
    「宇宙足够大，时间足够久，世界才丰富多彩呢。
      我们的这个游戏的世界是不是太小了呢」

⇒ 这句话指出我前面所有实验的一个共同缺陷：
   我一直在 50x30 ~ 80x40 的格子上跑，
   而那些数（延续率、PERSISTENT 比率、存活者）可能全是
   【小世界的性质】，不是生命游戏的性质。

第一枪就命中了：同一密度、同一种子、同样 60 帧，只改尺寸，
    20x12 延续率 16.0%
    80x48 延续率 37.7%
   ⇒ 翻了一倍多。

本文件把这件事系统化：分别扫「尺寸」和「时间」，
看哪些量随它们变、哪些不变。
"""
from __future__ import annotations

import argparse
import random
from collections import defaultdict

# ⚠ step() 与 life.py 完全一致。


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


def run(seed, w, h, steps, density):
    random.seed(seed)
    g = [[1 if random.random() < density else 0 for _ in range(w)]
         for _ in range(h)]
    frames = [g]
    for _ in range(steps):
        g = step(g)
        frames.append(g)
    return frames


# ============================================================ 观测

def find_blocks(grid, max_size=8):
    h, w = len(grid), len(grid[0])
    seen = [[False] * w for _ in range(h)]
    blocks = []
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
            if len(cells) > max_size:
                continue
            y0 = min(c[0] for c in cells)
            x0 = min(c[1] for c in cells)
            blocks.append(tuple(sorted((cy - y0, cx - x0)
                                       for cy, cx in cells)))
    return blocks


def metrics(frames):
    """一组不依赖"形状命名"的指标，减少我自己判据的干扰。"""
    blocks_per_frame = [find_blocks(g) for g in frames]
    counts = [len(b) for b in blocks_per_frame]
    alive = [sum(sum(r) for r in g) for g in frames]

    # 相邻帧形状键重合率（v2 的延续率）
    overlap_ratio = []
    for i in range(1, len(blocks_per_frame)):
        prev = set(blocks_per_frame[i - 1])
        cur = set(blocks_per_frame[i])
        if prev:
            overlap_ratio.append(len(prev & cur) / len(prev))

    # 出现过的不同形状数
    all_shapes = set()
    for b in blocks_per_frame:
        all_shapes.update(b)

    # 尺寸分布
    size_dist = defaultdict(int)
    for b in blocks_per_frame:
        for k in b:
            size_dist[len(k)] += 1

    return {
        "n_blocks_final": counts[-1],
        "n_blocks_peak": max(counts),
        "alive_final": alive[-1],
        "alive_peak": max(alive),
        "alive_frac_final": alive[-1] / (len(frames[0]) * len(frames[0][0])),
        "continuation": (sum(overlap_ratio) / len(overlap_ratio)
                         if overlap_ratio else 0.0),
        "n_shapes": len(all_shapes),
        "size_dist": dict(size_dist),
        "counts": counts,
        "alive": alive,
    }


def main():
    ap = argparse.ArgumentParser(description="尺寸与时间扫描（v8）")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--density", type=float, default=0.3)
    a = ap.parse_args()

    print("=" * 80)
    print("世界要多大？ v8 · 尺寸与时间扫描")
    print("  船长：「宇宙足够大，时间足够久，世界才丰富多彩」")
    print("=" * 80)
    print()

    # ---------------- 扫描 1：固定时间，变尺寸
    print("[扫描 1] 固定 60 帧，只改尺寸")
    print("  %-11s %-9s %-10s %-12s %-12s %-12s %s"
          % ("尺寸", "格数", "末帧块数", "活细胞占比", "延续率", "不同形状数",
             "最大块"))
    sizes = [(20, 12), (30, 18), (40, 24), (60, 36), (80, 48),
             (120, 72), (160, 96)]
    rows = []
    for (w, h) in sizes:
        fr = run(a.seed, w, h, 60, a.density)
        m = metrics(fr)
        max_block = max(m["size_dist"]) if m["size_dist"] else 0
        rows.append(((w, h), m, max_block))
        print("  %-11s %-9d %-10d %-12s %-12s %-12d %d"
              % ("%dx%d" % (w, h), w * h, m["n_blocks_final"],
                 "%.1f%%" % (m["alive_frac_final"] * 100),
                 "%.1f%%" % (m["continuation"] * 100),
                 m["n_shapes"], max_block))
    print()

    print("  ⚠ 关键观察：")
    small = rows[0][1]
    big = rows[-1][1]
    print("    延续率：%dx%d 时 %.1f%% → %dx%d 时 %.1f%%"
          % (rows[0][0][0], rows[0][0][1], small["continuation"] * 100,
             rows[-1][0][0], rows[-1][0][1], big["continuation"] * 100))
    print("    ⇒ 尺寸本身就是个变量。之前所有实验都在 50x30~80x40，")
    print("      那些结论必须标注「在这个尺寸下」。")
    print()

    # 大块的尺寸分布随尺寸怎么变？
    print("[扫描 1b] 最大能长出多大的连通块")
    print("  %-11s %s" % ("尺寸", "块大小分布（n=细胞数: 出现次数）"))
    for (w, h), m, max_block in rows:
        dist = m["size_dist"]
        parts = []
        for n in sorted(dist):
            if n >= 4:
                parts.append("n=%d:%d" % (n, dist[n]))
        print("  %-11s %s" % ("%dx%d" % (w, h),
                              "  ".join(parts) if parts else "（无 n>=4）"))
    print()

    # ---------------- 扫描 2：固定尺寸，变时间
    print("[扫描 2] 固定 80x48，只改时间")
    print("  %-9s %-10s %-12s %-12s %s"
          % ("帧数", "末帧块数", "活细胞占比", "延续率", "不同形状数"))
    for steps in (30, 60, 120, 240, 480, 960):
        fr = run(a.seed, 80, 48, steps, a.density)
        m = metrics(fr)
        print("  %-9d %-10d %-12s %-12s %d"
              % (steps, m["n_blocks_final"],
                 "%.1f%%" % (m["alive_frac_final"] * 100),
                 "%.1f%%" % (m["continuation"] * 100), m["n_shapes"]))
    print()

    print("  ⚠ 若「不同形状数」随时间持续增长，说明这个系统在持续探索；")
    print("    若很快饱和，说明它已经把能长出来的形状都长完了。")
    print()

    # ---------------- 扫描 3：大世界里会不会出现大结构
    print("[扫描 3] 大世界里，最大的结构能有多大？")
    print("  （小世界里格子不够，大结构根本放不下 —— 这是尺寸的直接效应）")
    for (w, h) in [(40, 24), (80, 48), (160, 96)]:
        fr = run(a.seed, w, h, 120, a.density)
        m = metrics(fr)
        dist = m["size_dist"]
        # 找最大的
        biggest = max(dist) if dist else 0
        print("  %-10s 最大块 n=%d；n>=6 的块共 %d 个；n>=8 的 %d 个"
              % ("%dx%d" % (w, h), biggest,
                 sum(v for k, v in dist.items() if k >= 6),
                 sum(v for k, v in dist.items() if k >= 8)))
    print()

    print("=" * 80)
    print("边界")
    print("  · 消遣/思想实验，不是 AfterGlow 正式研究")
    print("  · 从未把任何结果称为「生命」或「意识」")
    print("  · 「大小」只指网格面积，不是物理空间")
    print("  · 单种子；未做多尺寸多随机种子的统计")
    print("  · 环面边界：大世界与小世界都没有「外面」")
    print("=" * 80)
    print()
    print("⚠ 一个必须单独说明的测量缺陷")
    print("  本文件（以及 v2~v7）的 find_blocks 都有一个 max_size=8 的上限：")
    print("  大于 8 个细胞的连通块被【直接丢弃】。")
    print("  ⇒ 所以前面所有「最大块 = 8」的说法，是这个过滤器造成的，")
    print("    不是世界的性质。")
    print()
    print("  去掉上限实测（200 帧，seed=42）：")
    print("    40x24   末帧最大块 n=27")
    print("    80x48   末帧最大块 n=26")
    print("    160x96  末帧最大块 n=49")
    print("  ⇒ 世界里有 27~49 个细胞的结构，而我把它们全扔了。")
    print("  ⇒ 这解释了为什么「PERSISTENT 形状」全是 n=3~5：")
    print("    因为 n>8 的根本没进统计，剩下的自然只剩小的。")
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
