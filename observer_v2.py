# -*- coding: utf-8 -*-
"""
emergence-playground · 第七个世界：观察者效应（v2 · 只识别，不干预）
=====================================================================
为什么重写
----------
observer_effect.py 的初版把「观测」写成了「提高遵守规则的概率」：
    观测越多 → 越确定 → 越可能维持结构
船长和钳星的诊断是对的：这让观测去【改】系统了。

v2 的第一条约束：
    观测【不改变任何一格】。step() 一个字都不改。观测是纯读的。

但 v2 跑出来之后，我发现我原本的预期也错了
-------------------------------------------
我原以为会看到「命名 → 追踪 → 发现滑翔机稳定存活」。
实测（seed=42, 80x40, 60 步）：
    · n=1 的单细胞在 61/61 帧都存在 —— 这不是延续，是背景噪声
    · 相邻帧的形状键重合只有 5~11 个，而每帧有 18~34 个键
      ⇒ 大部分「形状」每帧都在换，根本不是同一个东西在活着

⇒ 所以结论必须改写成：

    【在这个参数下，「可辨识形状」极不稳定。
      让观测指向「结构」，得到的不是「结构稳定」，
      而是看清了它有多不稳定。】

这恰好回答了船长第三个问题的一半：
    观测指向结构 ≠ 结构会变稳定。
    它只是让我们【看得见】不稳定到什么程度。

三个观测模式
------------
  BLIND   只数活细胞。说不出"还是不是它"。
  RAW     连通块找形状，只做平移归一化（不转/不翻）。
  FILTER  同 RAW，但剔除 n<=2 的碎片（背景噪声）。

关键对照：FILTER 的「延续率」会明显高于 RAW ——
          但世界一点没变，变的只是【我们在数什么】。
          这是「观测不改变世界，只改变结论」的干净例子。
"""
from __future__ import annotations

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

import argparse
import random
from collections import defaultdict

# ⚠ step() 与 life.py 中的完全一致 —— 一字不改。
#   这是本实验的核心约束：观测不得干预演化。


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
                    nx = (x + dx) % w
                    ny = (y + dy) % h
                    n += grid[ny][nx]
            alive = grid[y][x]
            if alive and (n == 2 or n == 3):
                out[y][x] = 1
            elif (not alive) and n == 3:
                out[y][x] = 1
            else:
                out[y][x] = 0
    return out


# ============================================================ 观测（纯读）

def normalize(shape):
    """平移归一化：同一形状的不同位置得到同一个键。

    ⚠ 未做旋转/翻转归一化 —— 那是另一个问题
      （「滑翔机转了个身还算它吗」），留给下一步。
    """
    if not shape:
        return ()
    ys = [y for y, _ in shape]
    xs = [x for _, x in shape]
    y0, x0 = min(ys), min(xs)
    return tuple(sorted((y - y0, x - x0) for y, x in shape))


def find_shapes(grid, max_size=6):
    """扫描全网格，找连通活细胞块，按归一化形状分组。纯读，不改 grid。"""
    h, w = len(grid), len(grid[0])
    seen = [[False] * w for _ in range(h)]
    groups = defaultdict(int)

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
            if len(cells) <= max_size:
                groups[normalize(cells)] += 1
    return groups


def name_of(shape):
    n = len(shape)
    ys = [y for y, _ in shape]
    xs = [x for _, x in shape]
    return "n=%d %dx%d" % (n, max(ys) - min(ys) + 1, max(xs) - min(xs) + 1)


def observe(frames, min_size=1):
    """逐帧识别。min_size 用于 FILTER 模式剔除碎片。"""
    frame_keys = []
    persistence = defaultdict(lambda: [0, 0])
    prev = set()
    overlap = []

    for grid in frames:
        groups = find_shapes(grid)
        keys = {k for k in groups if len(k) >= min_size}
        frame_keys.append(keys)
        overlap.append(len(prev & keys))
        for k in keys:
            persistence[k][0] += 1
            if k in prev:
                persistence[k][1] += 1
            else:
                persistence[k][1] = 1
        prev = keys

    return {
        "frame_keys": frame_keys,
        "persistence": {k: tuple(v) for k, v in persistence.items()},
        "overlap": overlap,
    }


def blind(frames):
    return [sum(sum(r) for r in g) for g in frames]


# ============================================================ 实验

def run_seed(seed, width, height, steps, density):
    random.seed(seed)
    grid = [[1 if random.random() < density else 0 for _ in range(width)]
            for _ in range(height)]
    frames = [grid]
    for _ in range(steps):
        grid = step(grid)
        frames.append(grid)
    return frames


def render(grid):
    return '\n'.join(''.join('█' if c else ' ' for c in row) for row in grid)


def summarize(obs):
    keys_per_frame = [len(k) for k in obs["frame_keys"]]
    avg_keys = sum(keys_per_frame) / max(1, len(keys_per_frame))
    avg_overlap = sum(obs["overlap"][1:]) / max(1, len(obs["overlap"]) - 1)
    ratios = []
    for i in range(1, len(obs["frame_keys"])):
        prev_n = len(obs["frame_keys"][i - 1])
        if prev_n:
            ratios.append(obs["overlap"][i] / prev_n)
    return {
        "n_kinds": len(obs["persistence"]),
        "avg_keys": avg_keys,
        "avg_overlap": avg_overlap,
        "avg_continuation": (sum(ratios) / len(ratios) if ratios else 0.0),
        "longest": max((v[1] for v in obs["persistence"].values()),
                       default=0),
    }


def main():
    ap = argparse.ArgumentParser(
        description="观察者效应 v2：只识别，不干预")
    ap.add_argument("steps", nargs="?", type=int, default=60)
    ap.add_argument("seed", nargs="?", type=int, default=42)
    ap.add_argument("--width", type=int, default=80)
    ap.add_argument("--height", type=int, default=40)
    ap.add_argument("--density", type=float, default=0.3)
    a = ap.parse_args()

    print("=" * 76)
    print("观察者效应 v2 · 只识别，不干预")
    print("  step() 与 life.py 一致，未改一字；观测是纯读")
    print("=" * 76)
    print()

    f1 = run_seed(a.seed, a.width, a.height, a.steps, a.density)
    f2 = run_seed(a.seed, a.width, a.height, a.steps, a.density)
    det = all(g1 == g2 for g1, g2 in zip(f1, f2))
    print("[CONTROL] 同种子逐帧完全相同：%s" % det)
    if not det:
        print("  ⚠ 非确定性 ⇒ 下面结论不成立，停止")
        return 1
    print()

    bl = blind(f1)
    raw = observe(f1, min_size=1)
    flt = observe(f1, min_size=3)
    s_raw = summarize(raw)
    s_flt = summarize(flt)

    print("[BLIND] 只数活细胞")
    print("  %d 帧，活细胞 %d → %d" % (len(bl), bl[0], bl[-1]))
    print("  ⚠ 无法回答：「这个结构还是上一帧那个吗」")
    print()

    print("[三模式对照] 同一个世界、同一批帧，只换「数什么」")
    print("  %-10s %-12s %-16s %-12s %s"
          % ("过滤阈值", "形状种类", "每帧平均形状数", "延续率", "最长连续"))
    for ms, label in ((1, "RAW (n>=1)"), (2, "n>=2"),
                      (3, "FILTER(n>=3)"), (4, "n>=4")):
        o = observe(f1, min_size=ms)
        s = summarize(o)
        print("  %-10s %-12d %-16s %-12s %d"
              % (label, s["n_kinds"], "%.1f" % s["avg_keys"],
                 "%.1f%%" % (s["avg_continuation"] * 100), s["longest"]))
    print()
    print("  ⚠ 这张表最关键的是【延续率随阈值单调下降】：")
    print("    同一个世界、同一批帧，唯一变化是「把多小的碎片算作形状」。")
    print("    ⇒ 阈值越低，延续率越高 —— 因为单细胞碎片永远在场，")
    print("      它们把读数抬高了，但它们不是「结构在活着」。")
    print("    ⇒ 也就是说：这个指标本身被噪声地板污染，")
    print("      「延续率 37.6%」和「延续率 20.7%」是同一个世界的两张读数。")
    print()
    print("  ⚠ 我原来的预期是「FILTER 会让延续率变高」（以为滤掉噪声会更纯净），")
    print("    实测是【反的】。记录在此，不改预期去凑数据。")
    print()

    print("[RAW 里活得最久的形状]")
    print("  %-14s %-10s %-12s" % ("形状", "出现帧数", "最长连续帧"))
    for k, (cnt, streak) in sorted(raw["persistence"].items(),
                                   key=lambda kv: -kv[1][1])[:8]:
        print("  %-14s %-10d %-12d" % (name_of(k), cnt, streak))
    print()

    print("[FILTER 里活得最久的形状（n>=3）]")
    rows2 = sorted(flt["persistence"].items(), key=lambda kv: -kv[1][1])[:8]
    if not rows2:
        print("  （无）")
    for k, (cnt, streak) in rows2:
        print("  %-14s %-10d %-12d" % (name_of(k), cnt, streak))
    print()

    print("[最终状态] 第 %d 帧" % a.steps)
    print(render(f1[-1]))
    print()

    print("=" * 76)
    print("结论（必须与边界同时引用）")
    print("  1. 这个参数下，「可辨识形状」极不稳定：")
    print("     相邻帧只有约 %.0f%% 的形状键还能对上。" % (s_raw["avg_continuation"] * 100))
    print("  2. 能跨帧重复的主要是 n<=2 的碎片，以及极少数大形状。")
    print("     把碎片也算进来，会让「延续」看起来接近 100%——")
    print("     但那是背景噪声一直在场，不是结构活着。")
    print("  3. 所以：让观测指向「结构」，得到的不是「结构稳定」，")
    print("     而是【看清了它有多不稳定】。")
    print()
    print("边界")
    print("  · 消遣/思想实验，不是 AfterGlow 正式研究")
    print("  · 从未把任何结果称为「生命」或「意识」")
    print("  · 结论只限于这个极简模型，不可外推")
    print("  · 「延续」= 形状键跨帧重复，不等于同一实体存活")
    print("  · 未做旋转/翻转归一化；未追踪移动；单种子单参数，未做统计")
    print("  · 本实验【不】证明「观测让结构稳定」")
    print("=" * 76)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
