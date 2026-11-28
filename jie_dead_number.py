# -*- coding: utf-8 -*-
"""
jie_dead_number.py · 睫 · 2026-11-28
====================================================================
§十四 的可重跑探针：换一个种子，看「写下的数」跟着世界动不动。

起因：scaling_v8.py 末尾印了三行
        40x24   末帧最大块 n=27
        80x48   末帧最大块 n=26
        160x96  末帧最大块 n=49
     前缀写着「去掉上限实测（200 帧，seed=42）」，而这三行是
     print("...") 里的常量字符串，不随 --seed 变。

本脚本不修改任何别人的文件，只做三件事：
  1. 从 scaling_v8.py 源码里【读出】那三行印出来的值（不手抄）；
  2. 自己独立实现 8 邻域连通块，真算 seed=42/43/7 的末帧最大块；
  3. 并排一个「活数」对照（20x12 / 60 帧延续率），证明探针分得清
     会随种子变的数和不会随种子变的字符串。

边界：消遣沙盘。结论只在这个极简模型、这三个种子下成立，不外推。
"""
from __future__ import annotations

import sys
for _sn in ("stdout", "stderr"):
    _st = getattr(sys, _sn, None)
    if _st is not None:
        try:
            _st.reconfigure(encoding="utf-8")
        except Exception:
            pass

import argparse
import random
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
WRITTEN = re.compile(r"(\d+x\d+)\s+末帧最大块\s+n=(\d+)")
SIZES = [(40, 24), (80, 48), (160, 96)]


# ---------------------------------------------------------------- 世界
# 与 life.py / scaling_v8.py 一致：8 邻域、环面边界。
# 故意自己写一遍，不 import 别人的实现 —— 探针要能独立站着。

def step(grid):
    h, w = len(grid), len(grid[0])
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
    return out


def run(seed, w, h, steps, density=0.3):
    random.seed(seed)
    g = [[1 if random.random() < density else 0 for _ in range(w)]
         for _ in range(h)]
    frames = [g]
    for _ in range(steps):
        g = step(g)
        frames.append(g)
    return frames


def block_sizes(grid):
    """不带 max_size 上限的最大连通块；返回 (最大 n, 块数)。"""
    h, w = len(grid), len(grid[0])
    seen = [[False] * w for _ in range(h)]
    sizes = []
    for y in range(h):
        for x in range(w):
            if not grid[y][x] or seen[y][x]:
                continue
            stack = [(y, x)]
            seen[y][x] = True
            n = 0
            while stack:
                cy, cx = stack.pop()
                n += 1
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if dx == 0 and dy == 0:
                            continue
                        ny, nx = (cy + dy) % h, (cx + dx) % w
                        if grid[ny][nx] and not seen[ny][nx]:
                            seen[ny][nx] = True
                            stack.append((ny, nx))
            sizes.append(n)
    return (max(sizes) if sizes else 0), len(sizes)


def continuation(frames, max_size=8):
    """v2 的延续率定义：相邻帧形状键重合率（带原来的上限，只为对齐口径）。"""
    def keys(grid):
        h, w = len(grid), len(grid[0])
        seen = [[False] * w for _ in range(h)]
        out = set()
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
                out.add(tuple(sorted((cy - y0, cx - x0) for cy, cx in cells)))
        return out

    per = [keys(g) for g in frames]
    ratios = []
    for i in range(1, len(per)):
        if per[i - 1]:
            ratios.append(len(per[i - 1] & per[i]) / len(per[i - 1]))
    return sum(ratios) / len(ratios) if ratios else 0.0


# ---------------------------------------------------------------- 主程序

def main():
    ap = argparse.ArgumentParser(description="换种子，看写下的数动不动")
    ap.add_argument("--seeds", default="42,43,7")
    a = ap.parse_args()
    seeds = [int(s) for s in a.seeds.split(",")]

    src = (HERE / "scaling_v8.py").read_text(encoding="utf-8")
    written = {k: int(v) for k, v in WRITTEN.findall(src)}

    print("=" * 78)
    print("jie_dead_number · 换一个种子，看「写下的数」跟着世界动不动")
    print("=" * 78)
    print()
    print("从 scaling_v8.py 源码里读到的三行（不是我手抄）：")
    for (w, h) in SIZES:
        k = "%dx%d" % (w, h)
        print("  %-10s 印出来  n=%s" % (k, written.get(k, "（没找到）")))
    print()

    print("[真算] 200 帧 / density=0.3 / 8 邻域 / 不带 max_size 上限")
    print("  %-10s %-10s %s" % ("尺寸", "源码印的", "  ".join("@%d" % s for s in seeds)))
    recomputed = {}
    for (w, h) in SIZES:
        k = "%dx%d" % (w, h)
        vals = []
        for s in seeds:
            mx, _ = block_sizes(run(s, w, h, 200)[-1])
            vals.append(mx)
            recomputed[(s, k)] = mx
        print("  %-10s %-10s %s" % (k, written.get(k, "?"),
                                    "  ".join("n=%-3d" % v for v in vals)))
    print()

    print("[活数对照] 20x12 / 60 帧 / v2 延续率（这个数每次都会重算）")
    for s in seeds:
        v = continuation(run(s, 20, 12, 60)) * 100
        print("  @%-3d  %.1f%%" % (s, v))
    print()

    same42 = all(recomputed.get((42, "%dx%d" % (w, h))) == written.get("%dx%d" % (w, h))
                 for (w, h) in SIZES)
    moved = any(len({recomputed.get((s, "%dx%d" % (w, h))) for s in seeds}) > 1
                for (w, h) in SIZES)
    print("=" * 78)
    print("结论（只报事实）")
    print("  · 源码里那三行是 print 的常量字符串；--seed 变了，它们不变。")
    print("  · seed=42 真算与写死值逐字相同：%s" % ("是" if same42 else "否"))
    print("    ⇒ 那是一次真实测量，不是编的。")
    print("  · 换个种子，真算值会动：%s" % ("是" if moved else "否"))
    print("    ⇒ 「27~49」只关于 seed=42；写成「世界里有这么大的结构」时，")
    print("      得把种子一起带上。")
    print()
    print("我没答什么：")
    print("  · README §六 那句「世界里有 27~49 个细胞的结构」该不该改 —— 不代改，旧句留着。")
    print("  · max_size=8 之外还有没有别的「数据在进判据前就被丢了」 —— 没查。")
    print("  · 这三行当初是忘接上、还是有意固化一次基准 —— 不知道，也不猜。")
    print("  · 我只标出一件事：它的载体是字符串，不是每次运行重算的数。")
    print("=" * 78)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
