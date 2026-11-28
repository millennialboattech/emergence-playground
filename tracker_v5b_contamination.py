"""tracker_v5b_contamination.py —— 把噪声放到已知结构旁边，看链会不会被污染（Mion，2026-11-28）

上一版（v5_groundtruth）的问题：
    世界太稀疏，污染链恒为 0。所以「K=8 的 54 是不是假的」它答不了。

本版设计：
    网格加宽到 140x80。
    · 左半（x < 80）：放 v5 那 13 个已知结构，位置不变，真值照旧。
    · 右半（x >= 85）：铺随机噪声，密度 0.30。
    ⇒ 两边隔 5 格以上，40 步内不互相影响（滑翔机最多走 10 格对角线，
      且都在左半活动）。

    于是同样的真值表仍然可用，而世界里多了大量「无主」的块。
    若 K 变大时追踪器把无主的块接进有主的链，就记为污染。

量：
    · 有主链是否仍然纯（一条链只指向一个对象）
    · 有主链的条数是否仍然等于真实周期
    · 有多少条链「跨了有主与无主」⇒ 污染链

边界：
    · 只测噪声密度 0.30 一档；
    · 40 步；噪声右半可能与自身演化出大块，不影响有主侧；
    · 沙盘，不外推。
"""

from __future__ import annotations

import random
from collections import defaultdict

import tracker_v3 as T
import tracker_v4_period as T4

W, H = 200, 80
NOISE_X0 = 110
STEPS = 40
DENSITY = 0.30

BLOCK = [(0, 0), (0, 1), (1, 0), (1, 1)]
BLINKER = [(0, 0), (0, 1), (0, 2)]
GLIDER = [(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)]

PLACEMENTS = [
    ("blk1", BLOCK,   (4, 4),   1),
    ("blk2", BLOCK,   (4, 40),  1),
    ("blk3", BLOCK,   (4, 74),  1),
    ("blk4", BLOCK,   (44, 4),  1),
    ("blk5", BLOCK,   (74, 40), 1),
    ("blk6", BLOCK,   (74, 74), 1),
    ("osc1", BLINKER, (20, 20), 2),
    ("osc2", BLINKER, (20, 60), 2),
    ("osc3", BLINKER, (60, 22), 2),
    ("gl1",  GLIDER,  (10, 30), 4),
    ("gl2",  GLIDER,  (40, 50), 4),
    ("gl3",  GLIDER,  (26, 4),  4),
    ("gl4",  GLIDER,  (58, 58), 4),
]


def blank():
    return [[0] * W for _ in range(H)]


def put(grid, cells, at):
    y0, x0 = at
    for dy, dx in cells:
        grid[(y0 + dy) % H][(x0 + dx) % W] = 1


def frames_from(grid, steps):
    fs = [grid]
    g = grid
    for _ in range(steps):
        g = T.step(g)
        fs.append(g)
    return fs


def isolated_truth(cells, at, steps):
    g = blank()
    put(g, cells, at)
    fs = frames_from(g, steps)
    return [{pos: key for (key, pos, _c) in T.find_blocks(f, max_size=10 ** 9)}
            for f in fs]


def main():
    print("=" * 76)
    print("tracker_v5b · 噪声在旁边时，链会不会被污染（Mion 2026-11-28）")
    print("  左半 x<%d 放 13 个已知结构；中段 x=%d..149 铺噪声 密度 %.2f"
          % (80, NOISE_X0, DENSITY))
    print("=" * 76)

    truth = [dict() for _ in range(STEPS + 1)]
    for name, cells, at, period in PLACEMENTS:
        for f, mapping in enumerate(isolated_truth(cells, at, STEPS)):
            for pos, key in mapping.items():
                truth[f][pos] = (name, key, period)

    g = blank()
    rnd = random.Random(7)
    for y in range(H):
        for x in range(NOISE_X0, 150):
            if rnd.random() < DENSITY:
                g[y][x] = 1
    for name, cells, at, period in PLACEMENTS:
        put(g, cells, at)
    fs = frames_from(g, STEPS)

    # 健全性：有主侧的位置必须仍然全部在真值表里
    miss = 0
    owned = 0
    for f, frame in enumerate(fs):
        for (key, pos, _c) in T.find_blocks(frame, max_size=10 ** 9):
            if pos in truth[f]:
                owned += 1
            elif pos[1] < 80:
                miss += 1
    print()
    print("[健全性] 左半(有主侧)出现但查不到主人的块：%d 次   （应为 0）" % miss)
    print("         真值位置命中：%d 次" % owned)

    print()
    print("[评价] K   有主纯链  污染链  链数=真实周期?   漏掉的对象")
    for K in (1, 2, 4, 8):
        ents, _st = T4.track_periodic(fs, K=K, max_size=10 ** 9)
        owner_chains = defaultdict(set)
        pure = 0
        contaminated = 0
        for e in ents:
            owners = set()
            has_unknown = False
            for (f, pos, _n) in e["traj"]:
                hit = truth[f].get(pos)
                if hit:
                    owners.add(hit[0])
                else:
                    has_unknown = True
            if not owners:
                continue
            if len(owners) == 1 and not has_unknown:
                pure += 1
                owner_chains[next(iter(owners))].add(e["id"])
            else:
                contaminated += 1
                if len(owners) == 1:
                    owner_chains[next(iter(owners))].add(e["id"])

        all_names = [p[0] for p in PLACEMENTS]
        missed = [n for n in all_names if not owner_chains.get(n)]
        okcount = sum(1 for n, _c, _a, p in PLACEMENTS
                      if len(owner_chains.get(n, ())) == p)
        print("        %2d  %7d  %6d   %d / %d         %s"
              % (K, pure, contaminated, okcount, len(PLACEMENTS),
                 (",".join(missed) if missed else "无")))

    print()
    print("说明：污染链 = 一条链既指向某个已知对象、又指向无主位置（噪声）。")
    print("边界：噪声密度 0.30 一档 / 40 步 / 左右分区隔离。沙盘，不外推。")


if __name__ == "__main__":
    main()
