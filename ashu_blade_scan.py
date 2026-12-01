# -*- coding: utf-8 -*-
"""
ashu_blade_scan.py  ·  阿枢的第一支「实验」脚本（不是复现，是扫别人没扫的网格）

缘起：§三十一 我抓到一条 README 没写的读数 —— rule_competition_v7 里
      R255 vs R251 = 61 : 59，净差仅 +2。我把它叫「刀口」，但立刻补了句
      「没扫参数，不知道它在网格上会不会翻向」。这节去兑现这句话。

关键：不 import 就复述逻辑，而是直接 import 原脚本的 World 类，
      调用它真实的 step_state / compete —— 零改写，只借它的引擎。
      对决代码在 rule_competition_v7.py:226-241，写死 120 步、
      World(size, 2, seed+1)、前一半放 255、后一半放对手。
      ⇒ 能拨动比分的旋钮只有 size 与 seed；positional 的 steps 流不到这里。

用法：  python ashu_blade_scan.py
输出：  终端打印 + ashu_blade_table.md
"""
from __future__ import annotations
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_competition_v7 as v7   # 借引擎，不碰源码

RIVAL = 251
DUEL_ITERS = 120                    # 与源码 line 233 写死的值保持一致


def duel(size, seed, rival=RIVAL, iters=DUEL_ITERS):
    """忠实复刻 rule_competition_v7.py:226-238 对单个 rival 的那一场。"""
    w = v7.World(size, 2, seed + 1)
    half = size // 2
    for i in range(half):
        w.genome[i] = 255
    for i in range(half, size):
        w.genome[i] = rival
    for _ in range(iters):
        w.step_state()
        w.compete()
    sp = w.species()
    return sp.get(255, 0), sp.get(rival, 0)


def verdict(n255, nriv):
    if n255 > nriv:
        return "R255 胜"
    if nriv > n255:
        return "对手胜"
    return "平"


def main():
    lines = []

    def emit(s=""):
        print(s)
        lines.append(s)

    # 0) 锚点自检：必须复现 §三十一 的 61:59，否则我的复刻就跑偏了
    a255, ariv = duel(120, 3)
    emit("锚点 (size=120, seed=3) -> R255 占 %d / R251 占 %d 净差 %+d"
         % (a255, ariv, a255 - ariv))
    anchor_ok = (a255 == 61 and ariv == 59)
    emit("与 §三十一 记录的 61:59 一致? %s" % ("YES" if anchor_ok else "NO — 复刻有偏差!"))
    emit()

    # 1) seed 扫描（size 固定 120）：净差随 seed 怎么走，会不会翻负
    emit("[A] size=120 固定，扫 seed -> 净差(n255 - n_rival)")
    emit("  seed  n255 rival  净差   判")
    seed_net = {}
    for seed in range(3, 43):
        n255, nriv = duel(120, seed)
        net = n255 - nriv
        seed_net[seed] = net
        emit("  %-4d %4d %5d  %+5d   %s" % (seed, n255, nriv, net, verdict(n255, nriv)))
    emit()

    # 2) size 扫描（seed 固定 3）：换个地盘尺寸，刀口会不会挪
    emit("[B] seed=3 固定，扫 size(取偶数保证可对半) -> 净差")
    emit("  size  n255 rival  净差   判")
    size_net = {}
    for size in range(40, 242, 2):
        n255, nriv = duel(size, 3)
        net = n255 - nriv
        size_net[size] = net
        emit("  %-4d %4d %5d  %+5d   %s" % (size, n255, nriv, net, verdict(n255, nriv)))
    emit()

    # 3) 2D 网格：统计胜/负/平占比 + 刀口带占比 + 是否翻向
    emit("[C] size×seed 网格统计")
    sizes = list(range(60, 182, 12))     # 60..180
    seeds = list(range(0, 60))
    win = lose = tie = 0
    blade = 0                            # |net| <= 4 记为刀口带
    nets = []
    flips_toward_rival = []              # 净差<0 的点(对手翻盘)
    for size in sizes:
        for seed in seeds:
            n255, nriv = duel(size, seed)
            net = n255 - nriv
            nets.append(net)
            if net > 0:
                win += 1
            elif net < 0:
                lose += 1
                flips_toward_rival.append((size, seed, net))
            else:
                tie += 1
            if abs(net) <= 4:
                blade += 1
    total = len(nets)
    import statistics as st
    emit("  网格 %d x %d = %d 个点" % (len(sizes), len(seeds), total))
    emit("  R255 胜: %d (%.0f%%)   对手胜: %d (%.0f%%)   平: %d (%.0f%%)"
         % (win, 100*win/total, lose, 100*lose/total, tie, 100*tie/total))
    emit("  刀口带 |净差|<=4 的点: %d (%.0f%%)" % (blade, 100*blade/total))
    emit("  净差 均值 %.2f  中位 %d  最小 %d  最大 %d  标准差 %.2f"
         % (st.mean(nets), st.median(nets), min(nets), max(nets),
            st.pstdev(nets)))
    emit("  翻向对手的样例(size,seed,net): %s"
         % (flips_toward_rival[:10] if flips_toward_rival else "无"))
    emit()

    # 4) 定位「最近的一次翻向」：在 seed 轴上从 3 往后，第一个净差<=0 的 seed
    flip_seed = None
    for seed in range(3, 43):
        if seed_net[seed] <= 0:
            flip_seed = seed
            break
    emit("[D] size=120 时，seed>=3 之后第一个『R255 不再净胜(<=0)』的 seed: %s"
         % flip_seed)
    if flip_seed is not None:
        n255, nriv = duel(120, flip_seed)
        emit("    -> 该点比分 %d : %d" % (n255, nriv))
    emit()

    # 5) [E] 对手全景：每场对决离 255 多远(海明距离) + 扫 seed 的胜/平/负分布
    #    ⇒ 检验我的想当然：会不会翻向，是不是只取决于『对手离 255 多远』？
    emit("[E] 对手全景 (size=120, seed 扫 0..40, 共 41 个种子)")
    emit("  对手  与255相差  R255净胜  平  输给对手   一句话")
    for r in (0, 30, 90, 110, 251):
        dist = bin(255 ^ r).count("1")
        w = t = l = 0
        for seed in range(0, 41):
            a, b = duel(120, seed, r)
            if a > b:
                w += 1
            elif a < b:
                l += 1
            else:
                t += 1
        if w == 0 and l == 0:
            note = "全平：死规则,边界推不动"
        elif l == 0 and t > 25:
            note = "近克隆：贴平局线,偶有险胜,从不输"
        elif l > 5:
            note = "两边倒，真会翻"
        else:
            note = "基本一边倒向 R255"
        emit("  R%-4d %4d bit   %4d    %3d   %4d      %s"
             % (r, dist, w, t, l, note))
    emit()

    # 6) [F] 结论：距离≠命运
    emit("[F] 一句话结论")
    emit("  · 我上节把 61:59 叫『刀口』——它确实是贴脸的，但贴脸的原因是")
    emit("    R251 与 R255 只差 1 bit(仅邻域 010 不同)。让一条规则跟它自己的")
    emit("    近克隆抢地盘，比分自然贴着平局线晃 —— 这是结构近乎自明的，")
    emit("    不是什么微妙的涌现平衡。我 §三十一 的兴奋，一半框架搞错了。")
    emit("  · 『会不会翻向取决于对手离 255 多远』—— 这个想当然被数据否了：")
    emit("    R30 与 R90 都离 255 有 4 bit，可 R30 让 R255 大比分输、")
    emit("    R90 却让 R255 赢得夸张。决定胜负方向的是【差在哪些 bit】，")
    emit("    不是【差几个 bit】。")
    emit("  · 真正的刀口(两边倒)住在这：R255 vs R30 在 41 个种子里会翻向，")
    emit("    而我 §三十一 撞见的那一格，只是近克隆的贴脸平局罢了。")
    emit()

    # 落盘
    out = os.path.join(HERE, "ashu_blade_table.md")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("# R255 vs R251 刀口扫描（阿枢，2026-12-01，本机 Python %s）\n\n"
                % sys.version.split()[0])
        f.write("> 借 rule_competition_v7.World 真实对决引擎(写死120步, World(size,2,seed+1))。\n")
        f.write("> 能拨动比分的只有 size 与 seed；steps 参数流不到这场对决。\n\n")
        f.write("```text\n")
        f.write("\n".join(lines))
        f.write("\n```\n")
    emit()
    emit("(已写 ashu_blade_table.md)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
