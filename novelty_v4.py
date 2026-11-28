# -*- coding: utf-8 -*-
"""
emergence-playground · 第九个世界：新结构能不能被生出来？（v4）
==================================================================
船长与钳星的目标（2026-11-27）
------------------------------
    「我们想看看有没有新的结构在那种极小的可能性下出现了，就像进化一样。
      没有那些变异，单细胞永远是单细胞。
      我们希望出现除了滑翔机之外的结构，新的结构。」

⇒ 这句话指出了前三个实验的根本问题：
    v2 数「形状键是否重复」，v3 数「同形状是否连着」——
    两者都是【拿已有的形状当尺子】。
    ⇒ 而「新结构」按定义不在那把尺子上。
    ⇒ 所以它们永远发现不了新东西，只能确认旧东西还在不在。

v4 要换一个问法
---------------
不问：「这个形状是不是滑翔机？」
改问：「这个形状，我以前见过吗？」

    见过 = 曾经出现在【任何一帧】的形状签名里。
    没见过 ⇒ 记为 NEW。

    ⚠ 这是唯一需要定义的判据，而且它极其弱：
      "没出现过"不代表"重要"，只代表"没出现过"。
      ⇒ 本文件不声称新形状 = 新结构 = 有意义的涌现。
        它只提供一个【廉价的、可复算的】新异计数。

为什么要引入"变异"（对应船长说的进化）
----------------------------------------
纯生命游戏是确定的：给定初始状态，后面全定死。
⇒ 它不会"探索"，只能从噪声里碰运气。

v4 加一个可关闭的变异源：
    MUTATION_RATE = 每帧每个格子被强制翻转的概率（极小，如 0.001）

三个世界并列跑（同一初始种子）：
    W0 纯生命游戏          mutation=0
    W1 极小变异            mutation=1e-3
    W2 稍大变异            mutation=1e-2

⇒ 关键对照不是"谁的形状多"，而是：
    新形状出现的【来源】是什么？
      · 变异自己造出来的（一个格子翻过来，局部形状变了）
      · 还是变异让原本会死的东西活下来，从而有机会重组

    ⚠ 这两者完全不同，而只看"新形状数"分不出来。
    ⇒ 所以本文件额外记录：每个 NEW 形状第一次出现时，
       该帧是否发生过变异（以及离最近一次变异多少帧）。
       这只是粗代理，不是因果证明。

边界（必须与结论同时引用）
--------------------------
  · 消遣/思想实验，不是 AfterGlow 正式研究
  · 从未把任何结果称为「生命」或「意识」
  · "新形状" ≠ "新结构" ≠ "有意义的涌现"
  · 形状签名只做平移归一化，不做旋转/翻转
    ⇒ 滑翔机旋转 90° 会被算成"新形状"，而它其实是同一个
    ⇒ 这个方向上的"新"是被高估的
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
    """以 rate 的概率逐格翻转。

    ⚠ 这是 v4 唯一新增的世界规则，且【可关闭】（rate=0 时完全等价于 life.py）。
    ⚠ 它改的是世界，不是观测 —— 与 observer_effect.py 初版的错不同。
    """
    if rate <= 0:
        return grid, 0
    h, w = len(grid), len(grid[0])
    out = [row[:] for row in grid]
    n_flip = 0
    for y in range(h):
        for x in range(w):
            if rng.random() < rate:
                out[y][x] ^= 1
                n_flip += 1
    return out, n_flip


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


# ============================================================ 一个世界

def run_world(seed, width, height, steps, density, mutation_rate):
    """跑一个世界。返回统计与事件记录。"""
    random.seed(seed)
    rng = random.Random(seed * 977 + 13)

    grid = [[1 if random.random() < density else 0 for _ in range(width)]
            for _ in range(height)]

    seen_shapes = set()
    first_seen = {}          # shape -> 首次出现帧
    new_events = []          # (frame, shape, flips_this_frame, frames_since_flip)
    flips_total = 0
    last_flip_frame = -1
    frames = [grid]

    # 第 0 帧建立形状库
    for k in find_blocks(grid):
        seen_shapes.add(k)
        first_seen[k] = 0

    for f in range(1, steps + 1):
        grid = step(grid)
        grid, nflip = mutate(grid, mutation_rate, rng)
        flips_total += nflip
        if nflip:
            last_flip_frame = f
        frames.append(grid)

        for k in find_blocks(grid):
            if k not in seen_shapes:
                seen_shapes.add(k)
                first_seen[k] = f
                since = (f - last_flip_frame) if last_flip_frame >= 0 else -1
                new_events.append({
                    "frame": f,
                    "shape": k,
                    "flips_this_frame": nflip,
                    "since_flip": since,
                    "at_flip_frame": (nflip > 0),
                })

    return {
        "frames": frames,
        "seen_shapes": seen_shapes,
        "first_seen": first_seen,
        "new_events": new_events,
        "flips_total": flips_total,
        "mutation_rate": mutation_rate,
    }


# ============================================================ 汇总

def render(grid):
    return '\n'.join(''.join('█' if c else ' ' for c in row) for row in grid)


def main():
    ap = argparse.ArgumentParser(description="新结构能否被生出来（v4）")
    ap.add_argument("steps", nargs="?", type=int, default=120)
    ap.add_argument("seed", nargs="?", type=int, default=42)
    ap.add_argument("--width", type=int, default=50)
    ap.add_argument("--height", type=int, default=30)
    ap.add_argument("--density", type=float, default=0.3)
    a = ap.parse_args()

    print("=" * 78)
    print("新结构能不能被生出来？ v4")
    print("  问法换了：不问「这是不是滑翔机」，问「这个形状以前见过吗」")
    print("  step() 与 life.py 一致；变异是唯一新增的世界规则，可关闭")
    print("=" * 78)
    print()

    configs = [
        ("W0 纯生命游戏", 0.0),
        ("W1 极小变异", 1e-3),
        ("W2 稍大变异", 1e-2),
    ]

    results = {}
    for label, rate in configs:
        r = run_world(a.seed, a.width, a.height, a.steps, a.density, rate)
        results[label] = r

    # ---- 主表
    print("[总览] 同一初始种子，只改变异率")
    print("  %-14s %-10s %-12s %-12s %s"
          % ("世界", "翻转总次数", "见过形状数", "新形状事件", "最后一帧形状数"))
    for label, rate in configs:
        r = results[label]
        n_last = len(find_blocks(r["frames"][-1]))
        print("  %-14s %-10d %-12d %-12d %d"
              % (label, r["flips_total"], len(r["seen_shapes"]),
                 len(r["new_events"]), n_last))
    print()

    # ---- 关键：新形状从哪来
    print("[关键] 新形状第一次出现时，与变异的关系")
    print("  %-14s %-14s %-16s %-14s %s"
          % ("世界", "NEW 总数", "出现在变异帧", "变异后 1-2 帧", "变异后 >5 帧"))
    for label, rate in configs:
        r = results[label]
        ev = r["new_events"]
        if not ev:
            print("  %-14s %-14d %-16s %-14s %s"
                  % (label, 0, "—", "—", "—"))
            continue
        at_flip = sum(1 for e in ev if e["at_flip_frame"])
        soon = sum(1 for e in ev
                   if not e["at_flip_frame"] and 0 <= e["since_flip"] <= 2)
        late = sum(1 for e in ev
                   if not e["at_flip_frame"] and e["since_flip"] > 5)
        print("  %-14s %-14d %-16d %-14d %d"
              % (label, len(ev), at_flip, soon, late))
    print()
    print("  ⚠ 这张表只能做【粗代理】，不能做因果证明：")
    print("    「出现在变异帧」不等于「变异造成了它」——")
    print("    变异帧的格子本来就多，任何新形状都更容易出现在那里。")
    print("    ⇒ 要证因果，得做「同一帧、去掉变异、看该形状是否仍出现」的配对实验。")
    print("      本文件没做。")
    print()

    # ---- 无变异世界到底会不会停
    r0 = results["W0 纯生命游戏"]
    print("[W0 纯生命游戏：新形状何时停止出现]")
    if r0["new_events"]:
        last_new = max(e["frame"] for e in r0["new_events"])
        print("  最后一次出现新形状：第 %d 帧（共跑 %d 帧）"
              % (last_new, a.steps))
        print("  按出现阶段分布：")
        buckets = defaultdict(int)
        for e in r0["new_events"]:
            buckets[e["frame"] // 20 * 20] += 1
        for b in sorted(buckets):
            print("    第 %3d-%3d 帧：%d 个新形状"
                  % (b, b + 19, buckets[b]))
    else:
        print("  （全程没有新形状）")
    print()
    print("  ⇒ 若曲线很快掉到 0 并保持，说明纯生命游戏是【封闭】的：")
    print("    它从一个形状库里挑，挑完就没有了。")
    print("    ⇒ 这正是船长说的「没有变异，单细胞永远是单细胞」。")
    print()

    # ---- 变异世界的新形状能存活多久
    print("[新形状的寿命] 第一次出现后，还活了多少帧")
    for label, rate in configs[1:]:
        r = results[label]
        ev = r["new_events"]
        if not ev:
            continue
        lifetimes = []
        for e in ev:
            k = e["shape"]
            last = e["frame"]
            for f in range(e["frame"], len(r["frames"])):
                if k in find_blocks(r["frames"][f]):
                    last = f
            lifetimes.append(last - e["frame"] + 1)
        if lifetimes:
            avg = sum(lifetimes) / len(lifetimes)
            mx = max(lifetimes)
            alive2 = sum(1 for x in lifetimes if x >= 2)
            print("  %-14s 共 %d 个新形状；平均寿命 %.1f 帧；最长 %d 帧；"
                  "活过 2 帧的 %d 个"
                  % (label, len(lifetimes), avg, mx, alive2))
    print()
    print("  ⚠ 若平均寿命接近 1 帧，说明变异造出来的「新形状」是【一闪而过】的：")
    print("    它们不是新结构，是噪声的瞬间形状。")
    print("    ⇒ 这恰好是「变异存在」与「进化发生」的差别：")
    print("      变异一直在产生新形状，但绝大多数立刻消失。")
    print()

    # ---- 样本：几个新形状长什么样
    print("[样本] W1 里寿命最长的几个新形状（用字符画出来）")
    r1 = results["W1 极小变异"]
    if r1["new_events"]:
        scored = []
        for e in r1["new_events"][:400]:
            k = e["shape"]
            last = e["frame"]
            for f in range(e["frame"], len(r1["frames"])):
                if k in find_blocks(r1["frames"][f]):
                    last = f
            scored.append((last - e["frame"] + 1, k, e["frame"]))
        scored.sort(reverse=True)
        for life, k, fr in scored[:3]:
            ys = [y for y, _ in k]
            xs = [x for _, x in k]
            gh = max(ys) + 1
            gw = max(xs) + 1
            canvas = [[' '] * gw for _ in range(gh)]
            for y, x in k:
                canvas[y][x] = '█'
            print("  帧 %d 首次出现，存活 %d 帧：%s" % (fr, life, name_of(k)))
            for row in canvas:
                print("    " + ''.join(row))
            print()
    print()

    print("=" * 78)
    print("边界（必须与结论同时引用）")
    print("  · 消遣/思想实验，不是 AfterGlow 正式研究")
    print("  · 从未把任何结果称为「生命」或「意识」")
    print("  · 「新形状」≠「新结构」≠「有意义的涌现」")
    print("    它只是「这个签名以前没出现过」")
    print("  · 形状签名只做平移归一化：旋转/翻转会被算成新形状")
    print("    ⇒ 这个方向上的「新」被高估")
    print("  · 变异率是我选的，不是自然界的")
    print("  · 「出现在变异帧」不是因果证据（见上）")
    print("  · 单次运行，未做统计")
    print("=" * 78)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
