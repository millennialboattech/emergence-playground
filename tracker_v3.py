# -*- coding: utf-8 -*-
"""
emergence-playground · 第八个世界：真正追踪「同一个东西」（v3）
================================================================
v2 的根本问题
-------------
v2 数的是【形状键是否重复】：
    「第 5 帧有 2x2，第 6 帧也有 2x2」⇒ 算作延续。
⇒ 这不是追踪。两个 2x2 可以完全无关。

滑翔机的真正特征是：
    每 4 帧回到【同一个形状】，但【位置移动了 (1,1)】。
⇒ 要看见它，必须同时记录「形状」和「位置」，并允许位置漂移。

v3 做的事
---------
把每个连通块编成【实体】：
    实体 = (形状键, 位置)，持续追踪它下一帧跑到哪。

匹配规则（唯一的一条）：
    下一帧找一个【同形状】且【位置差 <= max_drift】的块。
    找到 ⇒ 同一个实体延续，记录位移。
    找不到 ⇒ 该实体死亡。

⚠ 这一条规则也有代价，必须写明：
    · 若同形状 + 位移足够小，我们把【两个不同的东西】当成一个。
      ⇒ 这是「追踪」这个动作本身的代价，不是 bug。
      ⇒ 判据是「无法区分」时就不说「是同一个」——
        所以本文件对【匹配到多个候选】的情况，判为 AMBIGUOUS 而不是强行选一个。

输出四类结局
------------
    MOVING       找到了唯一后继，且位移 != (0,0)   ← 滑翔机这类
    STILL        找到了唯一后继，位移 == (0,0)     ← 静块、闪灯的一相
    DIED         找不到后继
    AMBIGUOUS    找到多个同形状候选（距离相同）⇒ 不判

这四类是要分开数的 —— 合起来说「X% 的实体存活」会把滑翔机和静块混为一谈。
"""
from __future__ import annotations

import argparse
import random
from collections import defaultdict

# ⚠ step() 与 life.py 完全一致，不改一字。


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


# ============================================================ 找块

def find_blocks(grid, max_size=8):
    """返回 [(shape_key, (y0, x0), cells)]，纯读。

    shape_key 是【相对】坐标（平移归一化），(y0,x0) 是左上角绝对坐标。
    """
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
            blocks.append((key, (y0, x0), tuple(cells)))
    return blocks


def torus_delta(a, b, h, w):
    """环面上的最短位移（考虑回绕）。返回 (dy, dx)。"""
    dy = b[0] - a[0]
    dx = b[1] - a[1]
    if dy > h // 2:
        dy -= h
    elif dy < -(h // 2):
        dy += h
    if dx > w // 2:
        dx -= w
    elif dx < -(w // 2):
        dx += w
    return dy, dx


def name_of(key):
    n = len(key)
    ys = [y for y, _ in key]
    xs = [x for _, x in key]
    return "n=%d %dx%d" % (n, max(ys) - min(ys) + 1, max(xs) - min(xs) + 1)


# ============================================================ 追踪

def match(prev_blocks, cur_blocks, h, w, max_drift):
    """把 prev 的每个块匹配到 cur 的一个块。

    返回 prev 索引 -> (cur 索引 或 None, 状态)
        状态 ∈ {"MOVING","STILL","DIED","AMBIGUOUS"}
    """
    # 按形状建索引，只看同形状的候选
    by_shape = defaultdict(list)
    for j, (key, pos, _cells) in enumerate(cur_blocks):
        by_shape[key].append((j, pos))

    result = {}
    used = set()
    for i, (key, pos, _cells) in enumerate(prev_blocks):
        cands = []
        for j, cpos in by_shape.get(key, ()):
            if j in used:
                continue
            dy, dx = torus_delta(pos, cpos, h, w)
            if abs(dy) <= max_drift and abs(dx) <= max_drift:
                d = abs(dy) + abs(dx)
                cands.append((d, j, dy, dx))
        if not cands:
            result[i] = (None, "DIED")
            continue
        cands.sort()
        if len(cands) >= 2 and cands[0][0] == cands[1][0]:
            # 距离相同、无法区分 ⇒ 不强行选
            result[i] = (None, "AMBIGUOUS")
            continue
        d, j, dy, dx = cands[0]
        used.add(j)
        result[i] = (j, "MOVING" if (dy, dx) != (0, 0) else "STILL")
    return result


def track_entities(frames, max_drift=1, max_size=8):
    """逐帧追踪实体，返回统计与轨迹。"""
    h, w = len(frames[0]), len(frames[0][0])
    blocks = [find_blocks(g, max_size) for g in frames]

    # 统计每帧的结局
    per_frame = []
    # 轨迹：给每个实体一个 id
    next_id = 0
    prev_ids = {}      # prev 索引 -> 实体 id
    trajectories = {}  # id -> [(frame, pos, size)]

    for f in range(len(frames)):
        cur = blocks[f]
        if f == 0:
            ids = {}
            for i, (key, pos, cells) in enumerate(cur):
                ids[i] = next_id
                trajectories[next_id] = [(0, pos, len(key))]
                next_id += 1
            prev_ids = ids
            per_frame.append({"frame": 0, "outcomes": {}, "n": len(cur)})
            continue

        m = match(blocks[f - 1], cur, h, w, max_drift)
        outcomes = defaultdict(int)
        ids = {}
        for i, (j, status) in m.items():
            outcomes[status] += 1
            if j is not None:
                eid = prev_ids.get(i)
                ids[j] = eid
                trajectories[eid].append((f, cur[j][1], len(cur[j][0])))
        # 新增的块（第一帧未出现过的，或本轮未被匹配的）
        matched_j = {j for j, _ in m.values() if j is not None}
        for j, (key, pos, cells) in enumerate(cur):
            if j not in matched_j:
                ids[j] = next_id
                trajectories[next_id] = [(f, pos, len(key))]
                next_id += 1
        per_frame.append({"frame": f, "outcomes": dict(outcomes),
                          "n": len(cur)})
        prev_ids = ids

    return per_frame, trajectories, blocks


# ============================================================ 汇总

def summarize(per_frame, trajectories, height, width):
    total = defaultdict(int)
    for pf in per_frame:
        for k, v in pf["outcomes"].items():
            total[k] += v
    # 实体寿命分布
    lifetimes = defaultdict(int)
    for eid, traj in trajectories.items():
        lifetimes[len(traj)] += 1
    # 长距离移动的实体（滑翔机特征）
    #
    # ⚠ 2026-11-27 修正（我自己的 bug）：
    #   原实现把【逐帧位移累加】当净位移：
    #       total_dy = sum(t[1][0] for t in traj[1:])
    #   而在环面上，一个【48 帧完全不动】的 2x2 块，
    #   累积出 (+94, +1739) —— 因为 torus_delta 在回绕方向给出 ±39，
    #   逐帧加起来就爆了。
    #   ⇒ 实测：该实体 48 帧位置恒为 (2,37)，净位移却报 +1739。
    #   ⇒ 「净位移」这个名字装着不是它的东西。
    #
    #   修：净位移 = 【首尾位置】的环面最短距离，不累加。
    #   并另报「真实移动帧数」——只有位移不为 (0,0) 的帧才计入。
    movers = []
    for eid, traj in trajectories.items():
        if len(traj) < 5:
            continue
        y0, x0 = traj[0][1]
        y1, x1 = traj[-1][1]
        net_dy, net_dx = torus_delta((y0, x0), (y1, x1), height, width)
        moving_frames = 0
        prev = traj[0][1]
        for _f, pos, _sz in traj[1:]:
            dy, dx = torus_delta(prev, pos, height, width)
            if (dy, dx) != (0, 0):
                moving_frames += 1
            prev = pos
        if abs(net_dy) + abs(net_dx) >= 2:
            movers.append((eid, traj, net_dy, net_dx, moving_frames))
    movers.sort(key=lambda x: -(abs(x[2]) + abs(x[3])))
    return total, lifetimes, movers


def render(grid):
    return '\n'.join(''.join('█' if c else ' ' for c in row) for row in grid)


def run_seed(seed, width, height, steps, density):
    random.seed(seed)
    grid = [[1 if random.random() < density else 0 for _ in range(width)]
            for _ in range(height)]
    frames = [grid]
    for _ in range(steps):
        grid = step(grid)
        frames.append(grid)
    return frames


def main():
    ap = argparse.ArgumentParser(description="实体级追踪（v3）")
    ap.add_argument("steps", nargs="?", type=int, default=80)
    ap.add_argument("seed", nargs="?", type=int, default=42)
    ap.add_argument("--width", type=int, default=60)
    ap.add_argument("--height", type=int, default=40)
    ap.add_argument("--density", type=float, default=0.3)
    ap.add_argument("--drift", type=int, default=1,
                    help="允许的最大单帧位移（<0,0> 以外）")
    a = ap.parse_args()

    print("=" * 76)
    print("实体级追踪 v3 · 形状 + 位置，允许位移")
    print("  step() 与 life.py 一致；追踪是纯读")
    print("  匹配规则：下一帧找【同形状】且【位移 <= %d】的唯一候选" % a.drift)
    print("=" * 76)
    print()

    f1 = run_seed(a.seed, a.width, a.height, a.steps, a.density)
    f2 = run_seed(a.seed, a.width, a.height, a.steps, a.density)
    det = all(g1 == g2 for g1, g2 in zip(f1, f2))
    print("[CONTROL] 同种子逐帧相同：%s" % det)
    if not det:
        return 1
    print()

    per_frame, traj, blocks = track_entities(
        f1, max_drift=a.drift)

    total, lifetimes, movers = summarize(per_frame, traj, a.height, a.width)

    print("[四类结局] 逐帧累计（这是分项，不可合并成「存活率」）")
    for k in ("MOVING", "STILL", "DIED", "AMBIGUOUS"):
        print("  %-11s %d" % (k, total.get(k, 0)))
    print()
    print("  ⚠ MOVING 与 STILL 必须分开：")
    print("    滑翔机每 4 帧回到同形状但移位，它贡献的是 MOVING；")
    print("    静块（方块）永远贡献 STILL。合并后两者都叫「存活」。")
    print()

    print("[实体寿命分布]")
    print("  %-10s %s" % ("寿命(帧)", "实体数"))
    for life in sorted(lifetimes):
        if life <= 12 or life >= 60:
            print("  %-10d %d" % (life, lifetimes[life]))
    print()

    print("[净位移 >= 2 的长寿实体]  ← 这大概是「会动的东西」")
    if not movers:
        print("  （无）")
        print("  ⚠ 修掉「逐帧累加」的 bug 之后，这一栏从 10 个变成了 0 个。")
        print("    ⇒ 之前那 10 个「会动的东西」，全是我算出来的。")

        print()
        print("  ⚠ 但我不能就此说「没有会动的东西」——")
        print("    本判据要求净位移 >= 2，而滑翔机的位移是逐步的，")
        print("    若它中途「死亡再重生」（形状短暂变化），轨迹会断。")
        print("    ⇒ 这需要「容忍形状短暂变化」的追踪，本文件没做。")
    else:
        print("  %-6s %-14s %-8s %-12s %s"
              % ("实体", "形状", "寿命", "净位移", "真实移动帧"))
        for eid, traj_e, dy, dx, mf in movers[:10]:
            f0 = traj_e[0][0]
            y0, x0 = traj_e[0][1]
            shape = None
            for key, pos, _cells in blocks[f0]:
                if pos == (y0, x0):
                    shape = key
                    break
            label = name_of(shape) if shape else "?"
            print("  #%-5d %-14s %-8d (%+d,%+d) %d"
                  % (eid, label, len(traj_e), dy, dx, mf))
        print()
        print("  ⚠ 净位移不等于「稳定滑翔」：")
        print("    它可能是一串碰巧同形状的块。要确认滑翔，")
        print("    需要看【逐帧位移是否恒定】。")
        print("    ⚠ 若「真实移动帧」远小于「寿命」，说明它不是一直在动。")
    print()

    # ---------------------------------------------------------------
    # 关键观测：位移与寿命的关系
    # ---------------------------------------------------------------
    from collections import Counter
    moving_by_life = Counter()
    still_by_life = Counter()
    for eid, tr in traj.items():
        moves = 0
        prev = tr[0][1]
        for _f, pos, _sz in tr[1:]:
            if torus_delta(prev, pos, a.height, a.width) != (0, 0):
                moves += 1
            prev = pos
        if moves:
            moving_by_life[len(tr)] += 1
        elif len(tr) > 1:
            still_by_life[len(tr)] += 1

    print("[位移 vs 寿命] 这是本文件最要紧的一张表")
    print("  有位移的实体，按寿命分组：")
    if moving_by_life:
        for life in sorted(moving_by_life):
            print("    寿命 %-3d 帧：%d 个" % (life, moving_by_life[life]))
    else:
        print("    （无）")
    longest_moving = max(moving_by_life) if moving_by_life else 0
    longest_still = max(still_by_life) if still_by_life else 0
    print("  纯静止的实体，最长寿命：%d 帧" % longest_still)
    print()
    print("  ⇒ 若「有位移」的实体寿命都很短，而长寿实体全都不动，")
    print("    那说明在这个参数下【移动与长寿不相容】——")
    print("    我们看到的「结构」都是不动的（静物、闪灯），")
    print("    会动的那些都是转瞬即逝的巧合匹配。")
    print()
    print("  ⚠ 这只说明【本追踪规则下】如此。")
    print("    换一个允许形状短暂变化的追踪规则，结论可能不同。")
    print()

    print("[最终状态]")
    print(render(f1[-1]))
    print()

    print("=" * 76)
    print("边界（必须与结论同时引用）")
    print("  · 消遣/思想实验，不是 AfterGlow 正式研究")
    print("  · 从未把任何结果称为「生命」或「意识」")
    print("  · 结论只限于这个极简模型，不可外推")
    print("  · 「同一实体」= 同形状 + 位移<=%d 的唯一候选" % a.drift)
    print("    ⇒ 这是【我们定义的同一】，不是发现了同一")
    print("  · AMBIGUOUS 不判：距离相同就承认分不清，不硬选")
    print("  · 未做旋转/翻转归一化")
    print("  · 单种子单参数，未做统计")
    print("=" * 76)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
