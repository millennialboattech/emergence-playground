# -*- coding: utf-8 -*-
"""
emergence-playground · 第十二个世界：规则互相抢地盘（v7）
==========================================================
为什么不用评分函数
------------------
v6 用「存活细胞数」当分数，结果进化到 Rule 255（全活）。
    · Rule 255 满分 45.1
    · Rule 110（图灵完备）只有 22.0
⇒ 按那把尺子，最有计算能力的规则会被淘汰。

⇒ 根本问题不是「分数选错了」，是【分数由我给】。
  只要我在外面定义什么是好，进化方向就是我定的。

v7 换法：不给分。让规则自己抢地盘，谁占得多谁活下去。
----------------------------------------------------------------
世界 = 一条环形带，每个位置一个【物种】，物种 = 一条规则（8 位基因）。
每个物种在自己的地盘里跑自己的规则，地盘边界随结果推移。

边界推移规则（唯一的一条）：
    相邻两个物种 A | B 在地盘交界处竞争。
    各自用自己的规则，对【交界处的局部配置】预测下一格状态。
    谁的预测使自己的疆域【向对方扩张】，谁就吃掉对方一格。

    ⚠ 这里没有任何总体的"分数"。
      胜负只在【局部交界】由规则自己的输出决定。
      ⇒ 选择压力是规则自己造出来的，不是我给的。

初始状态：随机撒 N 个物种，每种一小块地。

观察三件事
----------
    Q1 会不会有物种灭绝？（多样性下降 = 有竞争）
    Q2 最终的存活者是不是少数几种？（趋同 = 有选择）
    Q3 存活者是不是经典规则？还是我们没见过的？
        → 这一条最关键。v6 里是 Rule 255（无聊）；
          v7 里会是什么？

⚠ 必须写明的局限
----------------
  · "地盘"是比喻。它只是一条一维带上的区间。
  · 竞争规则是我定的（交界处局部比对），虽然不含全局分数，
    但"什么算赢"仍然是我选的。
  · 本文件不声称这是生物学进化。
"""
from __future__ import annotations

import argparse
import random
from collections import Counter


def rule_bit(genome, l, c, r):
    return (genome >> ((l << 2) | (c << 1) | r)) & 1


def rule_name(g):
    return "R%d" % g


# ============================================================ 世界

class World:
    """一条环形带。每个位置有 (state, genome)。

    genome 属于【物种】，同一段连续区间共享同一个 genome。
    """

    def __init__(self, size, n_species, seed):
        rng = random.Random(seed)
        self.size = size
        self.state = [rng.randrange(2) for _ in range(size)]
        # 随机划分：每个位置初始属于哪个物种
        genomes = [rng.randrange(256) for _ in range(n_species)]
        self.genome = [genomes[i % n_species] for i in range(size)]
        self.rng = rng

    def step_state(self):
        """所有格子按自己所在物种的规则同步更新状态。"""
        s, g = self.state, self.genome
        n = self.size
        self.state = [
            rule_bit(g[i], s[(i - 1) % n], s[i], s[(i + 1) % n])
            for i in range(n)
        ]

    def compete(self):
        """交界处竞争：决定边界往哪边移。

        对每一对相邻 (i, i+1) 且 genome 不同：
            用 A 的规则算 (i+1) 位置的下一状态 = a_out
            用 B 的规则算 (i)   位置的下一状态 = b_out
            比较【谁把对方的地盘变成自己的状态】：

            ⚠ 这里我用了最朴素的一条：
              若 a_out != 当前 state[i+1]，说明 A 的规则想改变 B 的地盘
              若 b_out != 当前 state[i]，说明 B 的规则想改变 A 的地盘
              谁"想改"而对方"不改"，谁赢；都改或都不改 ⇒ 平手不动。

            ⚠ 这条规则是我选的，不是唯一合理的选择。
        """
        n = self.size
        s, g = self.state, self.genome
        changes = []
        for i in range(n):
            j = (i + 1) % n
            if g[i] == g[j]:
                continue
            # A(=i) 对 j 位置的态度
            a_out = rule_bit(g[i], s[(j - 1) % n], s[j], s[(j + 1) % n])
            # B(=j) 对 i 位置的态度
            b_out = rule_bit(g[j], s[(i - 1) % n], s[i], s[(i + 1) % n])

            a_wants = (a_out != s[j])
            b_wants = (b_out != s[i])

            if a_wants and not b_wants:
                changes.append((j, g[i]))      # A 吃掉 j
            elif b_wants and not a_wants:
                changes.append((i, g[j]))      # B 吃掉 i
            # 其余情况：平手，不动
        for pos, genome in changes:
            self.genome[pos] = genome
        return len(changes)

    def mutate(self, rate):
        """物种基因的小概率变异（只在地盘边界附近发生，模拟复制误差）。"""
        if rate <= 0:
            return 0
        n = 0
        for i in range(self.size):
            left = self.genome[(i - 1) % self.size]
            if left != self.genome[i] and self.rng.random() < rate:
                bit = self.rng.randrange(8)
                self.genome[i] ^= (1 << bit)
                n += 1
        return n

    def species(self):
        return Counter(self.genome)


def render(world):
    return ''.join('█' if c else ' ' for c in world.state)


def render_species(world):
    """把物种画成不同的字符（最多 62 种可区分）。"""
    table = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    ids = {}
    out = []
    for g in world.genome:
        if g not in ids:
            ids[g] = table[len(ids) % len(table)]
        out.append(ids[g])
    return ''.join(out)


def main():
    ap = argparse.ArgumentParser(description="规则抢地盘（v7）")
    ap.add_argument("steps", nargs="?", type=int, default=200)
    ap.add_argument("seed", nargs="?", type=int, default=3)
    ap.add_argument("--size", type=int, default=120)
    ap.add_argument("--species", type=int, default=8)
    ap.add_argument("--mutate", type=float, default=0.002)
    a = ap.parse_args()

    print("=" * 78)
    print("规则互相抢地盘 v7 · 不给分，让规则自己争")
    print("  ⚠ 没有全局评分函数。胜负只在局部交界由规则自己的输出决定。")
    print("  ⚠ 但「什么算赢」仍是我选的一条规则，不是唯一的。")
    print("=" * 78)
    print()

    w = World(a.size, a.species, a.seed)
    init_species = w.species()

    print("[初始] %d 个物种，%d 个位置" % (len(init_species), a.size))
    print("  " + render_species(w))
    print()

    # 跑
    traj = []
    for t in range(a.steps):
        w.step_state()
        n_change = w.compete()
        n_mut = w.mutate(a.mutate)
        sp = w.species()
        traj.append({"t": t, "n_species": len(sp),
                     "n_change": n_change, "n_mut": n_mut,
                     "top": sp.most_common(3)})

    print("[多样性随时间] 每 %d 步取一点" % max(1, a.steps // 10))
    print("  %-6s %-10s %-12s %-12s %s"
          % ("步", "物种数", "边界变动数", "变异数", "最大物种占比"))
    for rec in traj[::max(1, a.steps // 10)]:
        top_share = rec["top"][0][1] / a.size if rec["top"] else 0
        print("  %-6d %-10d %-12d %-12d %.0f%%"
              % (rec["t"], rec["n_species"], rec["n_change"],
                 rec["n_mut"], top_share * 100))
    print()

    final = w.species()
    print("[最终] %d 个物种存活（初始 %d 个）"
          % (len(final), len(init_species)))
    for g, n in final.most_common(8):
        print("  %-10s 占 %3d 位（%.0f%%）"
              % (rule_name(g), n, n / a.size * 100))
    print()

    # Q3：存活者是不是经典规则
    classic = {0: "全死", 30: "混沌", 90: "分形",
               110: "图灵完备", 184: "交通流", 255: "全活",
               126: "分形B", 18: "嵌套"}
    hit = [classic[g] for g in final if g in classic]
    print("[Q3] 存活者里有没有经典规则")
    if hit:
        print("  有：%s" % ", ".join(hit))
    else:
        print("  没有。存活下来的规则不在通常讨论的那些里面。")
    print()

    # 对照：v6 的赢家（Rule 255）在这里能活吗？
    print("[对照] v6 的赢家 Rule 255 在这个世界里会怎样")
    print("  把一方全部换成 Rule 255，另一方换成随机规则，看谁吃谁")
    for rival in (0, 30, 90, 110, 251):
        w2 = World(a.size, 2, a.seed + 1)
        half = a.size // 2
        for i in range(half):
            w2.genome[i] = 255
        for i in range(half, a.size):
            w2.genome[i] = rival
        for _ in range(120):
            w2.step_state()
            w2.compete()
        sp = w2.species()
        n255 = sp.get(255, 0)
        nr = sp.get(rival, 0)
        win = "R255 胜" if n255 > nr else ("对手胜" if nr > n255 else "平")
        print("  R255 vs %-5s → R255 占 %3d / 对手占 %3d  ⇒ %s"
              % (rule_name(rival), n255, nr, win))
    print()

    # ---------------------------------------------------------------
    # 关键对照：变异对多样性的作用
    # ---------------------------------------------------------------
    print("[关键对照] 开/关变异，多样性怎么走")
    print("  ⚠ 这一条是本实验最干净的结果：")
    for label, mrate in (("无变异", 0.0), ("有变异", a.mutate)):
        w3 = World(a.size, a.species, a.seed)
        counts = [len(w3.species())]
        for _ in range(a.steps):
            w3.step_state()
            w3.compete()
            w3.mutate(mrate)
            counts.append(len(w3.species()))
        marks = [counts[i] for i in
                 range(0, len(counts), max(1, a.steps // 5))]
        print("  %-8s 物种数：%s" % (label, " → ".join(map(str, marks))))
    print()
    print("  ⚠ 若「无变异」单调收敛而「有变异」持续上升，")
    print("    说明：变异的作用不是「产生结构」，")
    print("    而是「在竞争之下不断重新打开多样性」。")
    print("    ⇒ 这与船长说的「没有变异，单细胞永远是单细胞」方向一致，")
    print("      但机制不同：不是变异直接造出新东西，")
    print("      是变异阻止竞争把一切收敛掉。")
    print()

    print("[最终状态]")
    print("  活细胞：" + render(w))
    print("  物种  ：" + render_species(w))
    print()

    print("=" * 78)
    print("数据说了什么（只描述，不解释）")
    print("  物种数：%d → %d" % (len(init_species), len(final)))
    print("  最终最大物种占比：%.0f%%"
          % (final.most_common(1)[0][1] / a.size * 100
             if final else 0))
    print()
    print("边界（必须与结论同时引用）")
    print("  · 消遣/思想实验，不是 AfterGlow 正式研究")
    print("  · 从未把任何结果称为「生命」或「意识」")
    print("  · 「地盘」「抢」是比喻；它只是一维带上的区间推移")
    print("  · 没有全局分数，但「什么算赢」仍是我选的一条局部规则")
    print("  · 单次运行，未做统计")
    print("=" * 78)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
