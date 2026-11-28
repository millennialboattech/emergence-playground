# -*- coding: utf-8 -*-
"""
emergence-playground · 第十一个世界：规则本身能不能进化？（v6）
================================================================
船长 2026-11-27：
    「其实规则是不是也可以进化了」

与 evolving_rules.py 的区别（重要）
-----------------------------------
evolving_rules.py 的规则会变，但【G 是写死的】：
    左右都为 1 → Rule 110，否则 → Rule 90
⇒ 那不是进化，是【切换】。规则按一个固定脚本在动。

真正的进化需要三样东西，缺一不可：
    ① 遗传    规则能被复制、带误差地传给下一代
    ② 变异    复制会出错
    ③ 选择    有东西在筛选（不是所有规则都活得一样好）

⇒ v6 补上 ③。没有选择压力，规则只是随机游走，不会"进化"成任何东西。

v6 的设计
---------
个体 = 一个格子的规则表，共 8 位（3 邻居 → 下一状态），
      即 2^8 = 256 种可能，等于一维初等元胞自动机的一个"基因型"。

世界 = 一条环形带，宽度 = 种群大小。
     每个位置一个个体，各自跑自己的规则。

每一代：
    1. 每个个体按自己的规则跑 T 步，得到一个【表现分】
    2. 按表现分做选择：好的留下后代，差的被淘汰
    3. 复制时按 MUTATION 概率翻转基因表的一位
    4. 存活者占据下一代的位置（空间上相邻 = 亲缘相近）

表现分（这里是最关键的设计，也是我承认的偏见所在）
--------------------------------------------------
我选的表现分是：【存活细胞数随时间的变化幅度】

    score = 该个体在 T 步内，"活着"这件事持续了多久

理由：这对应「结构能维持」这一件事，而且不需要我预先定义什么是好形状。
⚠ 但这仍然是我的选择：
    换个表现分（比如"变化多样性"），进化方向会完全不同。
    本文件不声称这个分数是"对的"，只声称它明确。

⚠ 另一个必须说明的：这不是生物学进化。
   它是【遗传算法】跑在元胞自动机的规则空间里。
   称之为"进化"是打比方，不是断言。
"""
from __future__ import annotations

import argparse
import random
from collections import Counter

# 基因型 = 8 位表，第 i 位对应邻居模式 i 的输出
# 邻居模式编码：p = (l<<2) | (c<<1) | r


def apply_rule(genome, l, c, r):
    p = (l << 2) | (c << 1) | r
    return (genome >> p) & 1


def run_ca(genome, width, steps, seed_cells=None, rng=None):
    """跑一条一维元胞自动机，返回每帧的活细胞数。"""
    if seed_cells is None:
        cells = [0] * width
        if rng is not None:
            # 随机种子：稀疏
            for i in range(width):
                if rng.random() < 0.1:
                    cells[i] = 1
        else:
            cells[width // 2] = 1
    else:
        cells = list(seed_cells)

    pop_by_step = []
    for _t in range(steps):
        nxt = [0] * width
        for i in range(width):
            l = cells[i - 1]
            c = cells[i]
            r = cells[(i + 1) % width]
            nxt[i] = apply_rule(genome, l, c, r)
        cells = nxt
        pop_by_step.append(sum(cells))
    return pop_by_step


def score_of(pop_by_step):
    """表现分。

    ⚠ 这是本实验最关键、也最主观的一处，见文件头说明。

    我选：T 步之后仍活着的细胞数 + 中途最大活细胞数的一小部分。
    ⇒ 奖励「能活下来」，轻微奖励「能长起来」。
    """
    if not pop_by_step:
        return 0.0
    final = pop_by_step[-1]
    peak = max(pop_by_step)
    return final + 0.1 * peak


# ============================================================ 种群进化

def evolve(pop_size, width, steps_per_gen, generations, mutation_rate,
           seed, elite_keep=0.2):
    rng = random.Random(seed)

    # 初始种群：随机基因型
    pop = [rng.randrange(256) for _ in range(pop_size)]
    history = []

    for g in range(generations):
        # 1. 评估
        scores = []
        for genome in pop:
            pbs = run_ca(genome, width, steps_per_gen, rng=rng)
            scores.append(score_of(pbs))
        best = max(scores)
        avg = sum(scores) / len(scores)
        history.append({"gen": g, "best": best, "avg": avg,
                        "pop": list(pop)})

        # 2. 选择：按分数排序，保留前 elite_keep
        order = sorted(range(pop_size), key=lambda i: -scores[i])
        n_keep = max(1, int(pop_size * elite_keep))
        keepers = [pop[i] for i in order[:n_keep]]

        # 3. 繁殖 + 变异
        new_pop = list(keepers)  # 精英直接保留（无变异）
        while len(new_pop) < pop_size:
            parent = rng.choice(keepers)
            child = parent
            # 每个位独立变异
            for bit in range(8):
                if rng.random() < mutation_rate:
                    child ^= (1 << bit)
            new_pop.append(child)
        pop = new_pop

    # 最后一代评估
    scores = [score_of(run_ca(gm, width, steps_per_gen, rng=rng))
              for gm in pop]
    history.append({"gen": generations, "best": max(scores),
                    "avg": sum(scores) / len(scores), "pop": list(pop)})
    return pop, scores, history


def render_ca(genome, width, steps):
    cells = [0] * width
    cells[width // 2] = 1
    out = []
    for _t in range(steps):
        out.append(''.join('█' if c else ' ' for c in cells))
        nxt = [0] * width
        for i in range(width):
            nxt[i] = apply_rule(genome, cells[i - 1], cells[i],
                                cells[(i + 1) % width])
        cells = nxt
    return '\n'.join(out)


def rule_name(genome):
    """Wolfram 编号（与 run_rule.py 的叫法一致）。"""
    return "Rule %d" % genome


def main():
    ap = argparse.ArgumentParser(description="规则进化（v6，遗传算法）")
    ap.add_argument("generations", nargs="?", type=int, default=40)
    ap.add_argument("seed", nargs="?", type=int, default=7)
    ap.add_argument("--pop", type=int, default=24)
    ap.add_argument("--width", type=int, default=41)
    ap.add_argument("--steps", type=int, default=40)
    ap.add_argument("--mutation", type=float, default=0.08)
    a = ap.parse_args()

    print("=" * 78)
    print("规则本身能不能进化？ v6")
    print("  遗传 = 规则表复制；变异 = 每位 %.2f；选择 = 按存活分淘汰"
          % a.mutation)
    print("  ⚠ 这是遗传算法，不是生物学进化")
    print("=" * 78)
    print()

    pop, scores, hist = evolve(a.pop, a.width, a.steps, a.generations,
                               a.mutation, a.seed)

    print("[进化曲线] 每代最好分 / 平均分")
    print("  %-6s %-10s %-10s %s" % ("代", "最好", "平均", "种群最多样的规则"))
    for h in hist[::max(1, a.generations // 8)]:
        c = Counter(h["pop"])
        top = c.most_common(1)[0]
        print("  %-6d %-10.1f %-10.1f %s ×%d"
              % (h["gen"], h["best"], h["avg"],
                 rule_name(top[0]), top[1]))
    print()

    # 最终种群组成
    c = Counter(pop)
    print("[最终种群] 共 %d 个个体，%d 种不同规则"
          % (len(pop), len(c)))
    for g, n in c.most_common(6):
        print("  %-14s ×%-4d (%.0f%%)"
              % (rule_name(g), n, n / len(pop) * 100))
    print()

    # 关键对照：赢家是不是那些"经典"规则？
    print("[对照] 最终种族里有没有经典规则")
    classic = {90: "Rule 90（分形）", 30: "Rule 30（混沌）",
               110: "Rule 110（图灵完备）", 184: "Rule 184（交通流）",
               0: "Rule 0（全死）", 255: "Rule 255（全活）"}
    found = [classic[g] for g in c if g in classic]
    if found:
        print("  出现：%s" % ", ".join(found))
    else:
        print("  一个都没有 —— 进化的结果不在通常被讨论的那些规则里")
    print()

    # 展示最好的规则
    best_genome = max(c, key=lambda g: scores[pop.index(g)])
    print("[表现最好的规则] %s" % rule_name(best_genome))
    print("  基因表（邻居模式 → 输出）：")
    print("  %-10s %s" % ("模式(二进制)", "输出"))
    for p in range(8):
        pat = format(p, '03b')
        print("    %s       %d" % (pat, (best_genome >> p) & 1))
    print()
    print("  跑出来的样子（前 24 步）：")
    print(render_ca(best_genome, a.width, min(24, a.steps)))
    print()

    # 对照：经典规则的表现分
    print("[对照] 同样评分下，经典规则能得多少分")
    rng = random.Random(a.seed)
    for g in (0, 30, 90, 110, 184, 255):
        pbs = run_ca(g, a.width, a.steps, rng=rng)
        print("  %-30s 分 %6.1f" % (rule_name(g), score_of(pbs)))
    print()

    print("=" * 78)
    print("数据说了什么（只描述）")
    h0, hN = hist[0], hist[-1]
    print("  第 0 代  最好 %.1f / 平均 %.1f" % (h0["best"], h0["avg"]))
    print("  第 %d 代 最好 %.1f / 平均 %.1f"
          % (hN["gen"], hN["best"], hN["avg"]))
    d = hN["avg"] - h0["avg"]
    print("  平均分变化：%+.1f" % d)
    print()
    print("  ⚠ 平均分上升只能说明【按我这个尺子】它变好了。")
    print("    尺子换了，方向就换了。")
    print()
    print("边界（必须与结论同时引用）")
    print("  · 消遣/思想实验，不是 AfterGlow 正式研究")
    print("  · 从未把任何结果称为「生命」或「意识」")
    print("  · 这是遗传算法，不是生物学进化")
    print("  · 表现分是我选的；换分数方向会完全改变")
    print("  · 单次运行，未做统计")
    print("  · 未实现「基因组重组」，只有点变异")
    print("=" * 78)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
