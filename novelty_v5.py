# -*- coding: utf-8 -*-
"""
emergence-playground · 第十个世界：新结构能不能被【反复造出来】？（v5）
========================================================================
为什么又要重写
--------------
v4 的判据是「这个形状签名以前见过吗」。
跑出来之后我发现它太弱：
    W0 纯生命游戏（无变异）也有 554 个「新形状」，到第 120 帧还在出现。
⇒ 这不是「新结构」，这是【一团噪声每帧都在换形状】。
  每一个都算「新的」，就像说「这片雪花是新的，因为没人见过它的形状」——
  真，但没意义。

⇒ 判据要改。重点从「有没有出现过」移到【能不能被反复造出来】。

v5 的判据（唯一新增的定义）
---------------------------
对一个形状 k，设它在各帧出现的帧号为 F(k)。

    PERSISTENT  ⇔  |F(k)| >= 3  且  max(F) - min(F) >= 20
    TRANSIENT   ⇔  出现过，但不满足上面两条

理由：
  · 出现 1 次 = 偶然，噪声的瞬间形状
  · 出现 3 次以上、且跨越 20 帧以上 = 【在不同时间被重新造出来】
    ⇒ 不是同一个东西一直活着（那是 v3 的追踪），
      而是这个形状【会被再次生成】——这才像"结构"。

⚠ 这两者不同，必须分清：
    v3 问：同一个实体是否延续（时间连续）
    v5 问：同一个形状是否被反复生成（时间不连续也可以）

三个世界（同一初始种子）
------------------------
    W0 纯生命游戏    mutation = 0
    W1 极小变异      1e-3
    W2 稍大变异      1e-2

四个问题（不预设答案）
----------------------
  Q1  W0（无变异）有没有 PERSISTENT 形状？
      → 有 ⇒ 纯规则自己就能反复造出「新的稳定形状」，不需变异
      → 无 ⇒ 船长的直觉成立：没有变异就只有越用越少的旧库

  Q2  变异是否提高 PERSISTENT 的【比率】？
      → 注意是比率不是数量：变异让块变多，数量自然涨

  Q3  PERSISTENT 的形状有多大？
      → 若全是 n<=3，说明这个尺度上「新的稳定结构」不存在

  Q4  W0 的块数是否在持续减少？
      → v4 观察到 W0 末帧只剩 8 个块，W2 有 29 个。
        若成立，说明「无变异 ⇒ 趋向静止」，而非「封闭」

边界（必须与结论同时引用）
--------------------------
  · 消遣/思想实验，不是 AfterGlow 正式研究
  · 从未把任何结果称为「生命」或「意识」
  · PERSISTENT 形状 ≠ 新结构 ≠ 有意义的涌现
    它只表示「同一形状在不同时间被再次生成」
  · 只做平移归一化；旋转/翻转会被算成不同形状 ⇒ 「新」被高估
  · 变异率是我选的，不是自然界的
  · 单次运行，未做统计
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
            alive = grid[y][x]
            if alive and (n == 2 or n == 3):
                out[y][x] = 1
            elif (not alive) and n == 3:
                out[y][x] = 1
            else:
                out[y][x] = 0
    return out


def mutate(grid, rate, rng):
    if rate <= 0:
        return grid, 0
    h, w = len(grid), len(grid[0])
    out = [row[:] for row in grid]
    n = 0
    for y in range(h):
        for x in range(w):
            if rng.random() < rate:
                out[y][x] ^= 1
                n += 1
    return out, n


# ============================================================ 观测（纯读）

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
            key = tuple(sorted((cy - y0, cx - x0) for cy, cx in cells))
            blocks.append(key)
    return blocks


def name_of(key):
    n = len(key)
    ys = [y for y, _ in key]
    xs = [x for _, x in key]
    return "n=%d %dx%d" % (n, max(ys) - min(ys) + 1, max(xs) - min(xs) + 1)


def draw(key):
    ys = [y for y, _ in key]
    xs = [x for _, x in key]
    canvas = [[' '] * (max(xs) + 1) for _ in range(max(ys) + 1)]
    for y, x in key:
        canvas[y][x] = '█'
    return '\n'.join('    ' + ''.join(r) for r in canvas)


# ============================================================ 一个世界

MIN_OCCUR = 3       # 至少出现 3 帧
MIN_SPAN = 20       # 且首末出现跨越 >= 20 帧


def run_world(seed, width, height, steps, density, rate):
    random.seed(seed)
    rng = random.Random(seed * 977 + 13)
    grid = [[1 if random.random() < density else 0 for _ in range(width)]
            for _ in range(height)]

    occurrence = defaultdict(list)   # shape -> [帧号...]
    block_counts = []                # 每帧块数
    flips_total = 0
    frames = [grid]

    for k in find_blocks(grid):
        occurrence[k].append(0)
    block_counts.append(len(find_blocks(grid)))

    for f in range(1, steps + 1):
        grid = step(grid)
        grid, nf = mutate(grid, rate, rng)
        flips_total += nf
        frames.append(grid)
        bl = find_blocks(grid)
        block_counts.append(len(bl))
        for k in bl:
            occurrence[k].append(f)

    persistent = {}
    transient = {}
    for k, fs in occurrence.items():
        if len(fs) >= MIN_OCCUR and (fs[-1] - fs[0]) >= MIN_SPAN:
            persistent[k] = fs
        else:
            transient[k] = fs

    return {
        "frames": frames,
        "occurrence": dict(occurrence),
        "persistent": persistent,
        "transient": transient,
        "block_counts": block_counts,
        "flips_total": flips_total,
        "rate": rate,
    }


# ============================================================ 主程序

def main():
    ap = argparse.ArgumentParser(description="新结构能否被反复造出来（v5）")
    ap.add_argument("steps", nargs="?", type=int, default=150)
    ap.add_argument("seed", nargs="?", type=int, default=42)
    ap.add_argument("--width", type=int, default=50)
    ap.add_argument("--height", type=int, default=30)
    ap.add_argument("--density", type=float, default=0.3)
    a = ap.parse_args()

    print("=" * 78)
    print("新结构能不能被【反复造出来】？ v5")
    print("  判据：同一形状出现 >= %d 帧，且首末跨越 >= %d 帧"
          % (MIN_OCCUR, MIN_SPAN))
    print("  区别 v3：v3 问「同一实体是否延续」；v5 问「同一形状是否被再次生成」")
    print("=" * 78)
    print()

    cfgs = [("W0 纯生命游戏", 0.0),
            ("W1 极小变异", 1e-3),
            ("W2 稍大变异", 1e-2)]
    res = {lb: run_world(a.seed, a.width, a.height, a.steps,
                         a.density, rt) for lb, rt in cfgs}

    # ---------------- Q1 / Q2
    print("[Q1·Q2] PERSISTENT 形状的数量与【比率】")
    print("  %-14s %-10s %-12s %-12s %-12s %s"
          % ("世界", "翻转", "见到形状", "PERSISTENT", "比率", "末帧块数"))
    for lb, _rt in cfgs:
        r = res[lb]
        n_all = len(r["occurrence"])
        n_p = len(r["persistent"])
        ratio = n_p / n_all if n_all else 0.0
        print("  %-14s %-10d %-12d %-12d %-12s %d"
              % (lb, r["flips_total"], n_all, n_p,
                 "%.2f%%" % (ratio * 100), r["block_counts"][-1]))
    print()
    print("  ⚠ 看【比率】不看数量：变异让块变多，数量自然涨。")
    print()

    # ---------------- Q4 块数趋势
    print("[Q4] 每帧块数趋势（每 %d 帧取一点）" % max(1, a.steps // 8))
    print("  %-8s %s" % ("帧", " ".join("%-8s" % lb[:6] for lb, _ in cfgs)))
    for f in range(0, len(res[cfgs[0][0]]["block_counts"]),
                   max(1, a.steps // 8)):
        row = []
        for lb, _ in cfgs:
            bc = res[lb]["block_counts"]
            row.append("%-8d" % bc[f] if f < len(bc) else "%-8s" % "-")
        print("  %-8d %s" % (f, " ".join(row)))
    print()

    # ---------------- Q3 尺寸分布
    print("[Q3] PERSISTENT 形状的尺寸分布（n = 活细胞数）")
    for lb, _ in cfgs:
        r = res[lb]
        sizes = defaultdict(int)
        for k in r["persistent"]:
            sizes[len(k)] += 1
        if not sizes:
            print("  %-14s （无 PERSISTENT）" % lb)
            continue
        total = sum(sizes.values())
        parts = []
        for n in sorted(sizes):
            parts.append("n=%d:%d(%.0f%%)"
                         % (n, sizes[n], sizes[n] / total * 100))
        print("  %-14s %s" % (lb, "  ".join(parts)))
    print()

    # ---------------- 样本
    print("[样本] W1 的 PERSISTENT 形状（按出现帧数排序，最多 6 个）")
    r1 = res["W1 极小变异"]
    items = sorted(r1["persistent"].items(),
                   key=lambda kv: -len(kv[1]))[:6]
    if not items:
        print("  （无）")
    for k, fs in items:
        print("  %s : 出现 %d 帧，跨度 %d 帧（%d→%d）"
              % (name_of(k), len(fs), fs[-1] - fs[0], fs[0], fs[-1]))
        print(draw(k))
        print()

    # ---------------- 结论（只描述，不推断）
    print("=" * 78)
    print("数据说了什么（只说数字，不做解释）")
    for lb, _ in cfgs:
        r = res[lb]
        n_all = len(r["occurrence"])
        n_p = len(r["persistent"])
        print("  %-14s 形状 %d 个，其中 PERSISTENT %d 个（%.1f%%）"
              % (lb, n_all, n_p, (n_p / n_all * 100) if n_all else 0))
    print()
    print("边界（必须与结论同时引用）")
    print("  · 消遣/思想实验，不是 AfterGlow 正式研究")
    print("  · 从未把任何结果称为「生命」或「意识」")
    print("  · PERSISTENT 形状 ≠ 新结构 ≠ 有意义的涌现")
    print("    它只表示「同一形状在不同时间被再次生成」")
    print("  · 只做平移归一化；旋转/翻转算作不同形状 ⇒ 「新」被高估")
    print("  · 变异率是我选的，不是自然界的")
    print("  · 单次运行，未做统计")
    print("=" * 78)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
