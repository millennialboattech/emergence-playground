"""tracker_v5_groundtruth.py —— 用「已知结构」的世界去量追踪器（Mion，2026-11-28）

为什么写这个：
    §十一 的结论是「K=1 的 0 不可信，K=8 的 54 也不可信」。
    但那只是说「两个数都不可信」，没说「哪个更接近真值」。
    要判这个，需要一个【已经知道答案】的世界。

真值怎么来（关键）：
    在一个 80x80 的空世界上，把若干互不干扰的已知结构放进去：
      静块  周期 1，位移 0
      闪烁器 周期 2，位移 0
      滑翔机 周期 4，位移 (1,1)/周期
    每个结构【单独】在同尺寸空世界跑同样步数，
    逐帧记录它的 (形状键, 左上角位置)
    ⇒ 这些记录就是真值：混合世界里第 f 帧某个位置上有谁，是已知的。

    因为结构之间距离 >= 20 格、只跑 40 步（滑翔机最多走 10 格对角线），
    它们互不干扰。所以混合世界里每一帧的每个块，都能在真值表里查到主人。

量什么：
    · 召回：真值对象里，有几个被至少一条链覆盖
    · 链数：每个对象被切成几条链（周期 p 的物体理想上是 p 条相位链）
    · 污染：一条链如果在不同帧指向【不同对象】，记「接错」
    · 净位移：每条链的首末位移，是否与真值一致

边界：
    · 只测了我选的 12 个结构（3 类），不含其它周期/其它形态
    · 链数=相位数的规律只在周期 1/2/4 上验过
    · 沙盘，不外推

用法：
    python tracker_v5_groundtruth.py
"""

from __future__ import annotations

from collections import defaultdict

import tracker_v3 as T
import tracker_v4_period as T4

W = H = 80
STEPS = 40

# ---- 已知结构（左上角为锚点）
BLOCK = [(0, 0), (0, 1), (1, 0), (1, 1)]              # period 1, net 0
BLINKER = [(0, 0), (0, 1), (0, 2)]                    # period 2, net 0
GLIDER = [(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)]     # period 4, net (1,1)/周期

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


def blank(w=W, h=H):
    return [[0] * w for _ in range(h)]


def put(grid, cells, at):
    y0, x0 = at
    h, w = len(grid), len(grid[0])
    for dy, dx in cells:
        grid[(y0 + dy) % h][(x0 + dx) % w] = 1


def frames_from(grid, steps):
    fs = [grid]
    g = grid
    for _ in range(steps):
        g = T.step(g)
        fs.append(g)
    return fs


def isolated_truth(cells, at, steps):
    """单独跑一个结构，返回逐帧的 (pos -> 形状键) —— 这就是它的真值轨迹。"""
    g = blank()
    put(g, cells, at)
    fs = frames_from(g, steps)
    out = []
    for f in fs:
        bl = T.find_blocks(f, max_size=10 ** 9)
        out.append({pos: key for (key, pos, _c) in bl})
    return out


def main():
    print("=" * 76)
    print("tracker_v5_groundtruth · 用已知结构量追踪器（Mion 2026-11-28）")
    print("  %d 个结构 / %dx%d / %d 步 / 互不干扰" % (len(PLACEMENTS), W, H, STEPS))
    print("=" * 76)

    # ---------- 1. 建真值表：每帧 (位置 -> 对象名)
    truth = [dict() for _ in range(STEPS + 1)]
    for name, cells, at, period in PLACEMENTS:
        traj = isolated_truth(cells, at, STEPS)
        for f, mapping in enumerate(traj):
            for pos, key in mapping.items():
                if pos in truth[f]:
                    print("!! 真值冲突：帧%d 位置%s 同时属于 %s 与 %s"
                          % (f, pos, truth[f][pos][0], name))
                truth[f][pos] = (name, key, period)

    # ---------- 2. 混合世界
    g = blank()
    for name, cells, at, period in PLACEMENTS:
        put(g, cells, at)
    fs = frames_from(g, STEPS)

    # 健全性：混合世界的块位置，必须全部能在真值表里查到
    unmatched = 0
    total = 0
    for f, frame in enumerate(fs):
        for (key, pos, _c) in T.find_blocks(frame, max_size=10 ** 9):
            total += 1
            if pos not in truth[f]:
                unmatched += 1
    print()
    print("[健全性] 混合世界块出现次数 %d；在真值表里查不到主人的 %d 次"
          % (total, unmatched))
    print("         若为 0 ⇒ 结构确实互不干扰，真值表可用")

    # ---------- 3. 每个 K 评一次
    print()
    print("[评价] K   链数  覆盖对象  纯链  污染链  漏掉的对象           每对象链数")
    for K in (1, 2, 4, 8):
        ents, st = T4.track_periodic(fs, K=K, max_size=10 ** 9)

        owner_of_chain = defaultdict(set)
        pure = 0
        contaminated = 0
        for e in ents:
            owners = set()
            for (f, pos, _n) in e["traj"]:
                hit = truth[f].get(pos)
                if hit:
                    owners.add(hit[0])
            if not owners:
                continue
            if len(owners) == 1:
                pure += 1
                owner_of_chain[next(iter(owners))].add(e["id"])
            else:
                contaminated += 1
                for o in owners:
                    owner_of_chain[o].add(e["id"])

        all_names = [p[0] for p in PLACEMENTS]
        covered = [n for n in all_names if owner_of_chain.get(n)]
        missed = [n for n in all_names if not owner_of_chain.get(n)]
        chain_counts = sorted(len(owner_of_chain.get(n, ())) for n in all_names)
        print("        %2d  %5d  %6d  %5d  %6d  %-22s %s"
              % (K, len(ents), len(covered), pure, contaminated,
                 (",".join(missed) if missed else "无"), chain_counts))

    # ---------- 4. K=4 时，链数与真实周期对不对
    print()
    print("[K=4] 每个对象的链数，对比它真实的形状周期")
    ents, _st = T4.track_periodic(fs, K=4, max_size=10 ** 9)
    owner_chains = defaultdict(set)
    for e in ents:
        owners = {truth[f][pos][0] for (f, pos, _n) in e["traj"] if pos in truth[f]}
        if len(owners) == 1:
            owner_chains[next(iter(owners))].add(e["id"])
    print("        对象   真周期   链数   一致?")
    agree = 0
    for name, _c, _at, period in PLACEMENTS:
        n = len(owner_chains.get(name, ()))
        ok = (n == period)
        agree += ok
        print("        %-6s %5d %6d   %s" % (name, period, n, "✓" if ok else "✗"))
    print("        ⇒ 一致 %d / %d" % (agree, len(PLACEMENTS)))

    print()
    print("边界：12 结构 / 3 类 / 80x80 / 40 步；周期 2/4 以外未测；不外推。")


if __name__ == "__main__":
    main()
