# -*- coding: utf-8 -*-
"""
ashu_danger_map.py  ·  阿枢 · 2026-12-01

§三十四 我只给每个对手扫了 10 个种子，得到的是粗数『能不能至少翻一次』。
船长问的是更细的一刀：『偶尔翻的』和『场场翻的』怎么分？

这节把 d=2..7 的每一条对手，都用满 60 个种子扫一遍，按『翻向率』
(R255 在该对手下输掉的比例) 分五桶：从不 / 偶发 / 拉锯 / 常翻 / 碾压。
再验 §三十四 埋的那个假设：那些把 255 按在地上的碾压点，是不是都带着
bit7(邻域 111→0) 这个共同基因？

纪律沿用 §三十三/§三十四：不改原脚本一行，import 它的 World 借真引擎。
size=120；对决写死 120 步。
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
SEEDS = list(range(0, 60))         # 铺满 60 个种子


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


def bucket(r):
    if r == 0.0:
        return "从不"
    if r < 0.25:
        return "偶发"
    if r <= 0.75:
        return "拉锯"
    if r < 1.0:
        return "常翻"
    return "碾压"


def main():
    lines = []
    t0 = time.time()

    def emit(s=""):
        print(s)
        lines.append(s)

    a255, ariv = duel(3, 251)
    emit("锚点自检 (120,3) vs R251 = %d:%d  (应=61:59) %s"
         % (a255, ariv, "OK" if (a255, ariv) == (61, 59) else "偏差!"))
    n_opps = sum(1 for g in range(256) if g != 255 and 2 <= bin(255 ^ g).count("1") <= 7)
    emit("铺满 %d 个种子 × %d 条对手 (汉明距离 2..7)" % (len(SEEDS), n_opps))
    emit()

    rows = []   # (g, dist, rate, loss_count, worst_margin, has_bit7)
    for g in range(0, 256):
        if g == 255:
            continue
        dist = bin(255 ^ g).count("1")
        if dist < 2 or dist > 7:
            continue
        loss = 0
        worst = 0
        for seed in SEEDS:
            a, b = duel(seed, g)
            if a < b:
                loss += 1
                if b - a > worst:
                    worst = b - a
        rate = loss / len(SEEDS)
        rows.append((g, dist, rate, loss, worst, (255 ^ g) >> 7 & 1))

    # [A] 每个 dist 档的分桶计数
    emit("[A] d2..7 各档，按翻向率分桶 (单位:条)")
    emit("  dist  对手数  从不   偶发   拉锯   常翻   碾压")
    labels = ["从不", "偶发", "拉锯", "常翻", "碾压"]
    for dist in range(2, 8):
        sub = [r for r in rows if r[1] == dist]
        cnt = {k: 0 for k in labels}
        for r in sub:
            cnt[bucket(r[2])] += 1
        emit("  %-4d  %5d  %5d  %5d  %5d  %5d  %5d"
             % (dist, len(sub), cnt["从不"], cnt["偶发"],
                cnt["拉锯"], cnt["常翻"], cnt["碾压"]))
    emit()

    # [B] 碾压型(100%输)名单
    crush = [r for r in rows if r[2] == 1.0]
    emit("[B] 碾压型对手 (60 场全输给它们) 共 %d 条:" % len(crush))
    for g, dist, rate, loss, worst, b7 in sorted(crush):
        emit("    R%-3d dist=%d 最惨净差-%d 带bit7=%s" % (g, dist, worst, b7))
    emit()

    # [C] bit7 假设检验
    emit("[C] bit7 假设检验 (255^g 的 bit7 是否为 1)")
    def has_b7(x):
        return (255 ^ x) >> 7 & 1
    flips = [r for r in rows if r[2] > 0]
    crushb = crush
    def frac_b7(coll):
        if not coll:
            return 0.0
        return sum(r[5] for r in coll) / len(coll)
    base = 128 / 255.0
    emit("  全体基线 P(带bit7) ≈ %.3f  (0..127 共128条)" % base)
    emit("  能翻集合(r>0, %d 条): 带bit7 比例 %.3f"
         % (len(flips), frac_b7(flips)))
    emit("  碾压集合(r=1, %d 条): 带bit7 比例 %.3f"
         % (len(crushb), frac_b7(crushb)))
    # 对照：从不输的那批
    nevers = [r for r in rows if r[2] == 0]
    emit("  从不输集合(r=0, %d 条): 带bit7 比例 %.3f"
         % (len(nevers), frac_b7(nevers)))
    emit()

    # [D] 危险 Top10 (翻向率最高; 并列按最惨净差)
    emit("[D] 最危险 Top10 (按翻向率降序, 再按最惨净差)")
    top = sorted(rows, key=lambda r: (-r[2], -r[4]))[:10]
    for g, dist, rate, loss, worst, b7 in top:
        emit("    R%-3d dist=%d 翻向率 %.0f%% (%d/%d) 最惨净差-%d bit7=%s"
             % (g, dist, rate * 100, loss, len(SEEDS), worst, b7))

    emit()
    emit("(耗时 %.1fs)" % (time.time() - t0))

    out = os.path.join(HERE, "ashu_danger_map.md")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("# R255 危险地图：d2..7 全种子翻向率分桶 + bit7 假设检验（阿枢，2026-12-01，本机 Python %s）\n\n"
                % sys.version.split()[0])
        f.write("> 借 rule_competition_v7.World 真引擎。size=120，对决写死120步，每条对手铺满 60 个 seed。\n")
        f.write("> 翻向率 = 60 场里 R255 输掉的场次比例。桶：从不(0)/偶发(<25%)/拉锯(25~75%)/常翻(>75%)/碾压(100%)。\n\n")
        f.write("```text\n")
        f.write("\n".join(lines))
        f.write("\n```\n")
    emit("(已写 ashu_danger_map.md)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
