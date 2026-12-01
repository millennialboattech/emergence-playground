# -*- coding: utf-8 -*-
"""
ashu_clone_sweep.py  ·  阿枢 · 2026-12-01

接 §三十三 末尾欠的一句话：
  「近克隆从不输」我只验了 R251 一个样本。这节把它扫全——
  差 1 bit 的近克隆有 8 条(255 翻掉某一位)，是不是**每一条**都从不输？
  还是只有 251 是乖的？
再加一道谱：沿汉明距离 1..8 bit 铺满所有对手，回答两个更硬的问题——
  ① 离 255 **最近**、却能反赢它的对手，差几个 bit？
  ② 「能不能翻」到底跟距离有没有关系（§三十三 已证『距离不足以定号』，
     这里问的是：距离能不能界定『从不输』这个性质）。

纪律沿用 §三十三：不改原脚本一行，import 它的 World 借真 step_state/compete。
"""
from __future__ import annotations
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_competition_v7 as v7   # 借引擎

SIZE = 120
ITERS = 120                         # 与源码写死的对决步数一致
SEEDS_A = range(0, 41)             # 近克隆全扫
SEEDS_B = range(0, 10)             # 距离谱(为控时)


def duel(size, seed, rival):
    w = v7.World(size, 2, seed + 1)
    half = size // 2
    for i in range(half):
        w.genome[i] = 255
    for i in range(half, size):
        w.genome[i] = rival
    for _ in range(ITERS):
        w.step_state()
        w.compete()
    sp = w.species()
    return sp.get(255, 0), sp.get(rival, 0)


def tally(rival, seeds):
    w = t = l = 0
    worst = (0, 0, 0)   # 255 输得最惨那场的 (seed, n255, nriv)
    for seed in seeds:
        a, b = duel(SIZE, seed, rival)
        if a > b:
            w += 1
        elif a < b:
            l += 1
            if b - a > worst[2] - worst[1]:
                worst = (seed, a, b)
        else:
            t += 1
    return w, t, l, worst


def main():
    lines = []

    def emit(s=""):
        print(s)
        lines.append(s)

    a255, ariv = duel(SIZE, 3, 251)
    emit("锚点自检 (120,3) R255 vs R251 = %d:%d  (应=61:59) %s"
         % (a255, ariv, "OK" if (a255, ariv) == (61, 59) else "偏差!"))
    emit()

    # [A] 差 1 bit 的近克隆全扫
    emit("[A] 与 255 只差 1 bit 的 8 条近克隆 (size=120, seed 0..40)")
    emit("  对手   差的邻域bit  R255净胜  平  输  ->  从不输?")
    clones = [255 ^ (1 << k) for k in range(8)]
    clone_zero_loss = 0
    for g in sorted(clones, reverse=True):
        k = (255 ^ g).bit_length() - 1
        w, t, l, worst = tally(g, SEEDS_A)
        flag = "是" if l == 0 else "否(输%d场)" % l
        if l == 0:
            clone_zero_loss += 1
        emit("  R%-4d  bit%d(邻域%s)   %3d    %3d  %3d   -> %s"
             % (g, k, format(k, "03b"), w, t, l, flag))
    emit("  ==> 8 条近克隆里，%d 条『从不输』" % clone_zero_loss)
    emit()

    # [B] 汉明距离谱：每个距离档，有多少对手至少一次能反赢 255
    emit("[B] 汉明距离谱 (每个对手 seed 0..9，看它能否至少一次反赢 255)")
    emit("  距离(bit)  对手数  能翻向的  多数seed赢255的")
    by_dist = {}
    for g in range(0, 256):
        if g == 255:
            continue
        d = bin(255 ^ g).count("1")
        by_dist.setdefault(d, []).append(g)
    min_any_flip = None
    min_majority = None
    for d in sorted(by_dist):
        opps = by_dist[d]
        any_flip = 0
        majority = 0
        for g in opps:
            w, t, l, worst = tally(g, SEEDS_B)
            if l >= 1:
                any_flip += 1
                if min_any_flip is None:
                    min_any_flip = (d, g, worst)
            if l > len(list(SEEDS_B)) / 2:
                majority += 1
                if min_majority is None:
                    min_majority = (d, g)
        emit("  %-9d  %5d   %6d      %6d"
             % (d, len(opps), any_flip, majority))
    emit()
    emit("[C] 两个边界")
    if min_any_flip:
        d, g, worst = min_any_flip
        emit("  离 255 最近、且至少一次反赢它的对手：R%d (差 %d bit)，"
             "最惨一场 seed=%d 比分 %d:%d"
             % (g, d, worst[0], worst[1], worst[2]))
    else:
        emit("  没有任何对手能反赢 255（哪怕一次）。")
    if min_majority:
        emit("  离 255 最近、且在多数 seed 上赢它的对手：R%d (差 %d bit)"
             % (min_majority[1], min_majority[0]))
    else:
        emit("  没有对手能在多数 seed 上赢 255。")

    out = os.path.join(HERE, "ashu_clone_table.md")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("# 近克隆全扫 + 汉明距离谱（阿枢，2026-12-01，本机 Python %s）\n\n"
                % sys.version.split()[0])
        f.write("> 借 rule_competition_v7.World 真引擎。size=120；对决写死120步。\n\n")
        f.write("```text\n")
        f.write("\n".join(lines))
        f.write("\n```\n")
    emit()
    emit("(已写 ashu_clone_table.md)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
