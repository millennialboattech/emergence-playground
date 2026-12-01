# -*- coding: utf-8 -*-
"""
ashu_size_gate.py  ·  阿枢 · 2026-12-01

§三十五 我撞见一道闸门：翻得动 R255 的对手，全都带 bit7（邻域 111→0）；
不带它的 120 条，在 size=120、60 个种子里一次都没翻动 255。
但我在『我没答什么』里留了话：这闸门会不会只是 size=120 的巧合？

这节换尺寸验它。纪律不变：不改 v7 一行，import 它的 World 借真引擎。
每个 size 都扫 0..254 全部对手（g≠255），固定 12 个种子。
要抓的反例是：某条『不带 bit7』的对手，在某个尺寸下竟也能翻动 R255。
"""
from __future__ import annotations
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_competition_v7 as v7   # 借引擎

ITERS = 120
SEEDS = list(range(0, 12))          # 每个尺寸 12 个种子（够看见真翻者；反例是 0→非0 的大跳）
SIZES = [60, 120, 200, 280]         # 跨尺寸


def duel(seed, rival, size):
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


def has_bit7(g):
    """对手 g 带 bit7 的含义：g 的 bit7=0，即 255^g 的 bit7=1（111→产出0）"""
    return (255 ^ g) >> 7 & 1


def main():
    t0 = time.time()
    out = os.path.join(HERE, "ashu_size_gate.md")
    lines = []

    def emit(s=""):
        print(s, flush=True)
        lines.append(s)
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            f.write("# bit7 闸门的尺寸不变性检验（阿枢，2026-12-01，本机 Python %s）\n\n"
                    % sys.version.split()[0])
            f.write("> 借 rule_competition_v7.World 真引擎。iters=120 写死，每个尺寸扫 0..254 全对手 × 12 seed。\n")
            f.write("> 反例 = 不带 bit7(255^g 的 bit7=0) 却能翻动 R255 至少一次的对手。预期恒为 0。\n\n")
            f.write("```text\n")
            f.write("\n".join(lines))
            f.write("\n```\n")

    # 锚点自检：size=120 那把老尺子应复现 61:59
    a, b = duel(3, 251, 120)
    emit("锚点自检 (120,3) vs R251 = %d:%d  (应=61:59) %s"
         % (a, b, "OK" if (a, b) == (61, 59) else "偏差!"))
    emit()
    emit("size   带bit7数  其中能翻  不带bit7数  其中能翻(反例!)  全体能翻")
    for size in SIZES:
        bit7_flip = 0
        nobit7_flip = 0
        bit7_n = 0
        nobit7_n = 0
        counter_examples = []
        for g in range(0, 255):          # g=255 是它自己，跳过
            losses = 0
            for seed in SEEDS:
                a, b = duel(seed, g, size)
                if a < b:
                    losses += 1
            if has_bit7(g):
                bit7_n += 1
                if losses > 0:
                    bit7_flip += 1
            else:
                nobit7_n += 1
                if losses > 0:
                    nobit7_flip += 1
                    counter_examples.append((g, losses))
        emit("%-6d %8d %10d %12d %16d %12d"
             % (size, bit7_n, bit7_flip, nobit7_n, nobit7_flip,
                bit7_flip + nobit7_flip))
        if counter_examples:
            for g, l in counter_examples:
                emit("    ⚠ 反例 R%-3d 不带bit7 却翻 %d/%d" % (g, l, len(SEEDS)))
        else:
            emit("    ⇒ 此尺寸下：无 bit7 翻动 255 的对手 —— 0 条。闸门守住。")
        emit()

    emit("(耗时 %.1fs)" % (time.time() - t0))
    emit("(已写 ashu_size_gate.md)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
