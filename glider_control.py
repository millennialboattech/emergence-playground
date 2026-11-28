# 玩：§七 ① 滑翔机的正向对照
# 不动 emergence-playground 任何文件；只 import 它的模块。
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tracker_v3 as T

GLIDER = [(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)]
BLOCK = [(0, 0), (0, 1), (1, 0), (1, 1)]


def make(w, h, cells):
    g = [[0] * w for _ in range(h)]
    for y, x in cells:
        g[y % h][x % w] = 1
    return g


def run(label, cells, w, h, steps):
    g = make(w, h, cells)
    frames = [g]
    for _ in range(steps):
        g = T.step(g)
        frames.append(g)

    per, traj, blocks = T.track_entities(frames, max_drift=1, max_size=8)

    tot = {}
    for pf in per:
        for k, v in pf["outcomes"].items():
            tot[k] = tot.get(k, 0) + v

    print("--- %s ---" % label)
    print("  每帧块数(取样): %s" % [per[i]["n"] for i in range(0, len(per), max(1, steps // 8))])
    print("  结局累计: %s" % tot)
    print("  实体总数: %d" % len(traj))
    eid, tr = max(traj.items(), key=lambda kv: len(kv[1]))
    dy, dx = T.torus_delta(tr[0][1], tr[-1][1], h, w)
    print("  最长实体: id=%s 寿命=%d 帧  首末位移=(%d,%d)  末帧活细胞=%d"
          % (eid, len(tr), dy, dx, sum(sum(r) for r in frames[-1])))
    return per, traj


print("=" * 70)
print("对照 A：静止方块（形状不变）—— 基准，tracker 应当认得出来")
print("=" * 70)
run("方块 2x2 @ 40x40, 40 步", BLOCK, 40, 40, 40)

print()
print("=" * 70)
print("对照 B：滑翔机（每 4 帧换相位，形状每帧都不同）—— 真正的测试")
print("=" * 70)
run("滑翔机 @ 40x40, 40 步", GLIDER, 40, 40, 40)

print()
print("=" * 70)
print("对照 C：同一只滑翔机，只看前 4 帧的形状序列")
print("=" * 70)
g = make(40, 40, GLIDER)
kinds = []
for f in range(5):
    keys = [k for (k, pos, cells) in T.find_blocks(g, max_size=8)]
    kinds.append(keys)
    g = T.step(g)
for f, keys in enumerate(kinds):
    print("  帧 %d：块数=%d  形状键=%s" % (f, len(keys), ["n=%d" % len(k) for k in keys]))
print("  ⇒ 相邻帧的形状键是否相同：%s" % [kinds[i] == kinds[i + 1] for i in range(4)])
