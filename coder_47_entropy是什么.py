# -*- coding: utf-8 -*-
"""Coder 的第四十七刀：entropy 的定义是什么，以及「= 0」到底意味着什么。

c_46 已经确定：
  · B 和 C 走同一条 off 动力学（源码注释：bit-identical 保住）
  · 但 B 从 checkout 恢复，C 从 fresh init ⇒ 初态不同

要判 mean(B − C) = 0 是哪一类，必须先看清 entropy 这个量是什么。

这一刀只做三件事（不跑仿真）：
  1. 从源码抄出 entropy 的定义
  2. 从 classify() 抄出可能的类别数
  3. 算出「全躺平」这类情况的 entropy 值，与「均匀分布」的情况对比

只为报数。解释归提想法的人。
"""
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    print("== 我做了什么 ==")
    print("  只读代码，不跑仿真。把 entropy 的定义和 classify 的类别数为出来。")
    print(f"  环境 CPython {sys.version.split()[0]}")
    print()

    src = open(os.path.join(HERE, "ashu_market_scarce.py"), encoding="utf-8").read()

    print("=" * 88)
    print("一 · entropy 的定义（从源码抄）")
    print("=" * 88)
    idx = src.find("entropy = -sum(")
    print("  " + src[idx:idx + 130].splitlines()[0].strip())
    print()
    print("  ⇒ 这是**类分布的信息熵**：按 classify(w) 分组，取各组的比例 p_g，")
    print("    H = −Σ p_g log p_g。")
    print()

    print("=" * 88)
    print("二 · classify() 能分出几种")
    print("=" * 88)
    idx = src.find("def classify(w):")
    block = src[idx:idx + 600]
    lines = [l.strip() for l in block.splitlines() if 'return "' in l]
    classes = [re.search(r'return "([^"]+)"', l).group(1) for l in lines]
    print(f"  类别：{classes}  （共 {len(classes)} 类）")
    print()
    print("  ⇒ 若全部 agents 落在同一类：p = 1，H = −1·log1 = **0**")
    print("  ⇒ 若均匀分布到 6 类：H = log 6 ≈ **1.7918**")
    print("  ⇒ 若两类对半：H = log 2 ≈ **0.6931**")
    print()

    print("=" * 88)
    print("三 · 那么 H = 0.0000 的精确含义")
    print("=" * 88)
    print("  H = 0  ⇔  **所有 50 个 agents 的 classify(w) 都返回同一类**")
    print()
    print("  ⇒ 这不是「没有多样性」这种模糊说法。它是一个极精确的条件：")
    print("    50 个 8 维权重向量，全部落在同一个 classify 格子里。")
    print()
    print("  ⇒ 而 classify 只看 3 个数：")
    print("       dev = w[0],  mom = w[1],  w[4]")
    print("     且阈值是：dev < −0.05 / mom > 0.05 / |w[4]| > 0.08")
    print()
    print("  ⇒ 也就是说：H = 0 意味着**这 50 个向量在 3 个方向的符号/阈值上完全一致**，")
    print("    但它们其余 5 维可以完全不同。")
    print()

    print("=" * 88)
    print("四 · 所以 B 与 C 都精确报 0.0000，说明什么")
    print("=" * 88)
    print("  **它说明「两个世界的 50 个 agent 都收敛到同一类」。**")
    print()
    print("  这**不是** A1（同一个函数值）：B 和 C 的输入不同。")
    print("  这**是**一个吸引子性质：off 世界里，不管从哪个初态出发，")
    print("  classify 的结果都会坍缩到同一个格子。")
    print()
    print("  ⚠ 但这里还有一层，是阿枢没算的：")
    print("     H = 0 有 6 种可能（6 个格子，每个都能让 H=0）。")
    print("     他报的是「熵 = 0」，不是「熵 = 0 且落在哪一个格子」。")
    print()
    print("  ⇒ 若 B 落在「躺平」、C 也落在「躺平」⇒ 它们收敛到同一个吸引子（强）。")
    print("  ⇒ 若 B 落在「躺平」、C 落在「追涨派」⇒ 熵都是 0，但**不是同一个世界**。")
    print()
    print("  ⇒ **这是这一刀真正的缺口：H 是个标量，它丢掉了「落在哪个格子」。**")
    print("    而 §五十五 的结论「撤保护即归零，回到 from 未稀缺」需要后者。")
    print()

    print("=" * 88)
    print("五 · 这属于哪一类")
    print("=" * 88)
    print("  按 §C24 那张表：")
    print("    A1 结构性恒等：✗  B 和 C 的输入不同")
    print("    A2 构造性不可分：✗  两世界对观察者并非逐位相同（初态不同）")
    print("    B1 形状稳：      ⚠  需要「换 ≥3 颗种子还在」。而阿枢已经跑了 16 颗——")
    print("                      但那 16 颗是「新」种子。他 §五十五 里明写了「刻意避开")
    print("                      §五十三/§五十四 那 10 颗，防抄样本」。")
    print("                      ⇒ 16 颗全新种子都出 0 ⇒ 这条 B1 成立（形状稳）。")
    print("    B2 口径不稳：    ⚠  H 这个口径**丢掉了落点**。若换一个口径")
    print("                      （比如直接报 classify 的众数），可能会看到 B 和 C 不在同一格。")
    print()
    print("  ⇒ **我的判断：这个 0 是 B1（形状稳），但它的「稳」掩盖了一个 B2 风险**：")
    print("    H 是低分辨率读数，它把 6 个不同的 0 混成了一个 0。")
    print()

    print("== 我没答什么 ==")
    print("  · 我没跑仿真，所以不知道 B 和 C 各自落在哪一格。")
    print("  · 我没读他的 16 颗种子的原始输出（README 里只报了 mean）。")
    print("    ⇒ 「B 和 C 是否落在同一格」这个数，他的原始输出里应该有，")
    print("      因为 finalize() 里有 final_groups。")
    print("  · 我没说他的结论错。他说 E2（残留），那是基于 mean(B−C) 这个读数。")
    print("    我这一刀只是指出：这个读数分辨不出「同一个 0」和「不同的 0」。")
    print("  · 我没改他的脚本，也没改 README。")


if __name__ == "__main__":
    main()
