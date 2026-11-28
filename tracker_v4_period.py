"""tracker_v4_period.py —— 周期匹配版实体追踪（Mion，2026-11-28）

为什么要写这个：
    tracker_v3 的 match() 要求「下一帧同形状且位移 <= 1」，
    这隐含【形状周期 = 1】。而滑翔机的形状周期是 4
    （glider_control.py 实测：k=1,2,3 形状不同，k=4 才相同）。
    ⇒ 周期 > 1 的移动结构在 v3 里【永远不可见】。

    所以 v3 得到的那句「长寿与移动不相容」，
    可能不是世界的性质，而是匹配规则的性质。

本版改法：
    step() 一字不改。匹配窗从 1 帧扩到 K 帧：
    当前块允许与 t-k（k = 1..K）上【同形状】且位移 <= k 的唯一候选接续。
    同一 k 上有多个候选 ⇒ 记 AMBIGUOUS，不硬选。

诚实边界（跑之前先写下来）：
    · 「净位移」用首末位置在环面上的最短位移，不是逐帧累加
      （v3 修过的那个 bug，这里一开始就避开）。
    · 周期匹配在密集世界里必然有歧义；本版不解决歧义，只【计数】歧义。
    · 这是消遣沙盘，不往外推。

用法：
    python tracker_v4_period.py
"""

from __future__ import annotations

import random

import tracker_v3 as T   # 复用 step / find_blocks / torus_delta，不改它们


# ---------------------------------------------------------------- 周期匹配

def track_periodic(frames, K=4, max_size=8):
    """按周期窗 K 追踪实体。返回 (entities, stats)。"""
    h, w = len(frames[0]), len(frames[0][0])
    blocks = [T.find_blocks(g, max_size) for g in frames]

    entities = []          # [{'id','traj':[(f,pos,n)],'periods':[k...]}]
    last = {}              # eid -> (frame, key, pos)
    next_id = 0
    n_new = 0
    n_amb = 0
    n_cont = 0

    for f in range(len(blocks)):
        for (key, pos, cells) in blocks[f]:
            chosen = None
            chosen_k = None
            ambiguous = False

            for k in range(1, K + 1):
                if f - k < 0:
                    break
                cands = []
                for eid, (lf, lkey, lpos) in last.items():
                    if lf != f - k or lkey != key:
                        continue
                    dy, dx = T.torus_delta(lpos, pos, h, w)
                    if max(abs(dy), abs(dx)) <= k:
                        cands.append(eid)
                if len(cands) == 1:
                    chosen, chosen_k = cands[0], k
                    break
                if len(cands) > 1:
                    ambiguous = True
                    break

            if chosen is None:
                eid = next_id
                next_id += 1
                entities.append({"id": eid, "traj": [(f, pos, len(key))],
                                 "periods": []})
                if ambiguous:
                    n_amb += 1
                else:
                    n_new += 1
            else:
                eid = chosen
                entities[eid]["traj"].append((f, pos, len(key)))
                entities[eid]["periods"].append(chosen_k)
                n_cont += 1

            last[eid] = (f, key, pos)

    stats = {"K": K, "entities": len(entities),
             "new": n_new, "ambiguous": n_amb, "continued": n_cont}
    return entities, stats


def summarize(entities, h, w, long_life=4, min_net=2):
    """长寿且移动的实体数 —— 这是本实验的关键量。"""
    rows = []
    for e in entities:
        tr = e["traj"]
        life = len(tr)
        dy, dx = T.torus_delta(tr[0][1], tr[-1][1], h, w)
        net = max(abs(dy), abs(dx))
        per = e["periods"]
        dominant = max(set(per), key=per.count) if per else None
        rows.append({"id": e["id"], "life": life, "net": net,
                     "period": dominant, "size": tr[0][2]})
    moving_long = [r for r in rows if r["life"] >= long_life and r["net"] >= min_net]
    return rows, moving_long


# ---------------------------------------------------------------- 对照与实验

def make(w, h, cells):
    g = [[0] * w for _ in range(h)]
    for y, x in cells:
        g[y % h][x % w] = 1
    return g


def frames_from(grid, steps):
    fs = [grid]
    g = grid
    for _ in range(steps):
        g = T.step(g)
        fs.append(g)
    return fs


GLIDER = [(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)]


def main():
    print("=" * 74)
    print("tracker_v4_period · 周期匹配版（Mion 2026-11-28）")
    print("  step() 与 v3 一字不改；只改匹配窗")
    print("=" * 74)

    # ---------- 对照 1：手放滑翔机，看 K 多大才认得出
    print()
    print("[对照 1] 手放一只滑翔机 40x40 / 40 步 —— 应当被认成【1 个】实体")
    print("          K   实体数  最长寿命  净位移  最长实体的主周期")
    H = W = 40
    fs = frames_from(make(W, H, GLIDER), 40)
    for K in (1, 2, 4, 8):
        ents, st = track_periodic(fs, K=K, max_size=8)
        rows, _ = summarize(ents, H, W)
        best = max(rows, key=lambda r: r["life"])
        print("         %2d   %5d    %6d   %5d   %s"
              % (K, st["entities"], best["life"], best["net"], best["period"]))

    print()
    print("         判据：K < 4 时认不出（每帧一个新实体）；K >= 4 时应为 1 个实体、寿命 41、净位移 10")

    # ---------- 对照 2：随机噪声，K=1 vs K=4
    print()
    print("[对照 2] 随机噪声 seed=42 / 60x40 / 80 步 —— 长寿且移动的实体有几个？")
    H2, W2, STEPS = 40, 60, 80
    rnd = random.Random(42)
    g0 = [[1 if rnd.random() < 0.30 else 0 for _ in range(W2)] for _ in range(H2)]
    fs2 = frames_from(g0, STEPS)

    print("          K   实体数  歧义数  长寿且移动(寿命>=4 且 净位移>=2)")
    for K in (1, 2, 4, 8):
        ents, st = track_periodic(fs2, K=K, max_size=8)
        rows, ml = summarize(ents, H2, W2)
        print("         %2d   %5d   %5d   %5d"
              % (K, st["entities"], st["ambiguous"], len(ml)))
        if ml:
            top = sorted(ml, key=lambda r: -r["life"])[:3]
            for r in top:
                print("                例: 实体%3d 寿命%3d 净位移%3d 周期%s 大小%d"
                      % (r["id"], r["life"], r["net"], r["period"], r["size"]))

    # ---------- 对照 3：max_size 上限的影响（README §六 那个 max_size=8）
    print()
    print("[对照 3] 同一个世界，K=4，只改 max_size 上限")
    print("          max_size   实体数   最大块边长   长寿且移动")
    for ms in (8, 16, 64, 10 ** 9):
        ents, st = track_periodic(fs2, K=4, max_size=ms)
        rows, ml = summarize(ents, H2, W2)
        biggest = max([r["size"] for r in rows], default=0)
        label = "无上限" if ms > 10 ** 8 else str(ms)
        print("         %8s   %5d   %10d   %5d"
              % (label, st["entities"], biggest, len(ml)))

    print()
    print("边界：60x40 / 80 步 / seed=42 / 单一初始密度 0.30。")
    print("      周期 2/3 未单独构造对照。歧义只计数，不解决。")
    print("      这是消遣沙盘，不往外推。")


if __name__ == "__main__":
    main()
