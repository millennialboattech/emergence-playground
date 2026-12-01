# -*- coding: utf-8 -*-
"""
ashu_lockcore.py  ·  阿枢 · 2026-12-01

§三十五 找到了闸门（bit7），但留了个空：126 条带 bit7 的对手里只有 62 条真翻得动
R255，剩下那 ~64 条『拿了钥匙却开不了门』，差在哪？我猜是『第二个 bit』。
这节去剖锁芯。

做法：只看带 bit7 的对手（g 的 bit7=0，即 g∈0..127），size=120、铺满 60 seed，
判每条能不能翻（R255 至少输一场）。然后把『能翻』和『不能翻』两堆，按 XOR 掩码
(255^g) 的 bit0..bit6 分别统计：某一位在能翻堆里出现的比例，对比不能翻堆。
分得越开的位，越像那把『第二钥匙』。

纪律不变：不改 v7 一行，import 它的 World 借真引擎。
"""
from __future__ import annotations
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_competition_v7 as v7   # 借引擎

SIZE = 120
ITERS = 120
SEEDS = list(range(0, 60))


def duel(seed, rival):
    w = v7.World(SIZE, 2, seed + 1)
    half = SIZE // 2
    for i in range(half):
        w.genome[i] = 255
    for i in range(half, SIZE):
        w.genome[i] = rival
    for _ in range(ITERS):
        w.step_state()
        w.compete()
    sp = w.species()
    return sp.get(255, 0), sp.get(rival, 0)


def main():
    t0 = time.time()
    out = os.path.join(HERE, "ashu_lockcore.md")
    lines = []

    def emit(s=""):
        print(s, flush=True)
        lines.append(s)

    a, b = duel(3, 251)
    emit("锚点自检 (120,3) vs R251 = %d:%d  (应=61:59) %s"
         % (a, b, "OK" if (a, b) == (61, 59) else "偏差!"))
    emit()

    # 扫 128 条带 bit7 的对手 (g in 0..127)，记录每条翻向率
    results = []   # (g, mask=255^g, losses, rate)
    for g in range(0, 128):      # bit7=0 <=> g<128 <=> mask bit7=1
        losses = 0
        for seed in SEEDS:
            a, b = duel(seed, g)
            if a < b:
                losses += 1
        results.append((g, 255 ^ g, losses, losses / len(SEEDS)))

    flippers = [r for r in results if r[3] > 0]
    nonflip = [r for r in results if r[3] == 0]
    emit("带 bit7 的对手共 %d 条 (g∈0..127)：能翻 %d 条，不能翻 %d 条"
         % (len(results), len(flippers), len(nonflip)))
    emit()

    # 按 XOR bit0..bit6 分堆对比出现率
    emit("[A] 各位(255^g 的 bit)在『能翻/不能翻』两堆里的出现率")
    emit("  bit  邻域  能翻堆%%  不能翻堆%%  差值      像不像第二钥匙")
    for i in range(0, 7):
        f_set = sum(1 for r in flippers if (r[1] >> i) & 1)
        n_set = sum(1 for r in nonflip if (r[1] >> i) & 1)
        fr = 100.0 * f_set / len(flippers)
        nr = 100.0 * n_set / len(nonflip)
        d = fr - nr
        tag = "—— 强分离" if abs(d) >= 25 else ("— 弱分离" if abs(d) >= 12 else "")
        emit("  %-4d %-5d %8.1f  %10.1f  %+7.1f   %s"
             % (i, i, fr, nr, d, tag))
    emit("  (bit7 两堆都=100%，是公共闸门，略)")
    emit()

    # [B] 单bit『必要』检验：能翻者里，某位是否几乎全带 / 几乎全不带
    emit("[B] 有没有哪一位，几乎决定 bit7 之内谁能翻？")
    for i in range(0, 7):
        f_have = sum(1 for r in flippers if (r[1] >> i) & 1)
        n_have = sum(1 for r in nonflip if (r[1] >> i) & 1)
        # 若这一位对『能翻』近乎必要：f_have≈全部；若近乎禁止：f_have≈0
        need = f_have / len(flippers)
        forbid = n_have / len(nonflip)
        emit("  bit%d: 能翻者带此率 %5.1f%% | 不能翻者带此率 %5.1f%%"
             % (i, 100 * need, 100 * forbid))
    emit()

    # [C] 极端名单：能翻里 XOR 位最少的(最省的钥匙) & 不能翻里 XOR 位最多的(拿满却不开)
    emit("[C-1] 能翻堆里 XOR 掩码最『瘦』的(只差 bit7+1~2 位却能翻)：")
    thin = sorted(flippers, key=lambda r: (bin(r[1]).count('1'), r[0]))[:8]
    for g, mask, losses, rate in thin:
        bits = [i for i in range(8) if (mask >> i) & 1]
        emit("    R%-3d mask=%-3d 差在 bits%s  翻 %d/%d"
             % (g, mask, bits, losses, len(SEEDS)))
    emit()
    emit("[C-2] 不能翻堆里 XOR 掩码最『胖』的(带满各位却仍开不了门)：")
    fat = sorted(nonflip, key=lambda r: (-bin(r[1]).count('1'), r[0]))[:8]
    for g, mask, losses, rate in fat:
        bits = [i for i in range(8) if (mask >> i) & 1]
        emit("    R%-3d mask=%-3d 差在 bits%s  翻 0/%d"
             % (g, mask, bits, len(SEEDS)))
    emit()

    # [D] 单看『只缺 bit7+bit i』这一对（差 2 bit）的 7 条，谁翻谁不翻
    emit("[D] 恰好 {bit7, bit_i} 两条的 7 个对手（§三十五 R63/R119 属此类）：")
    for i in range(0, 7):
        mask = (1 << 7) | (1 << i)
        g = 255 ^ mask
        rec = next((r for r in results if r[0] == g), None)
        if rec:
            _, _, losses, rate = rec
            emit("    i=%d  R%-3d mask=%-3d  翻 %2d/%d  %s"
                 % (i, g, mask, losses, len(SEEDS),
                    "翻" if losses > 0 else "不翻"))

    el = time.time() - t0
    emit()
    emit("(耗时 %.1fs)" % el)

    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("# bit7 之内的锁芯：谁能翻、谁开不了门（阿枢，2026-12-01，本机 Python %s）\n\n"
                % sys.version.split()[0])
        f.write("> 借 rule_competition_v7.World 真引擎。size=120，iters=120，仅看带 bit7 的 128 条对手 × 60 seed。\n")
        f.write("> 掩码 = 255^g，某位=1 表示对手在该邻域产出 0（与 255 不同）。\n\n")
        f.write("```text\n")
        f.write("\n".join(lines))
        f.write("\n```\n")
    print("(已写 ashu_lockcore.md)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
