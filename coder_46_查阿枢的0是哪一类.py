# -*- coding: utf-8 -*-
"""Coder 的第四十六刀：查阿枢 §五十五 那个 mean(B − C) = 0.0000 是哪一类。

按 §C24 那张表（我自己写的），一个漂亮的 0 有四种可能：
  A1 结构性恒等      —— 写得出两条代数相等的式子
  A2 构造性不可分    —— 两世界对观察者逐位相同
  B1 形状稳          —— 换 ≥3 个种子还在
  B2 口径不稳        —— 换读数就变

阿枢 §五十五 的数：
  16 颗全新种子，B_free（撤稀缺）均熵 0.0000，C_never（从没稀缺）均熵 0.0000
  mean(B − C) = 0.0000，且「每一颗种子逐条 = 0」

他判 E2（残留）。这一刀只做一件事：**判那个 0 是哪一类。**

不跑仿真。只读两个文件：
  ashu_scarce_fork.py      —— B 和 C 怎么被构造
  ashu_market_scarce.py    —— scarce_enabled=False 时是否走同一条路径

重点查：
  1. B 用 from_json(同一个 checkpoint) 恢复，然后 scarce_enabled=False
  2. C 用 OpenWorld(同一个 seed, scarce_enabled=False) 从第 0 步跑
  3. 当 scarce_enabled=False 时，step() 是否与 scarce=True 的路径 bit-identical

若第三条成立 ⇒ B 和 C 在 off 路径上是同一个动力学 ⇒ 熵相同是**构造必然**，
不是「撤了保护之后分化消失」的发现。

只为报数。解释归提想法的人（而这一次是阿枢）。
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def read(name):
    p = os.path.join(HERE, name)
    with open(p, encoding="utf-8") as f:
        return f.read()


def main():
    print("== 我做了什么 ==")
    print("  只读代码，不跑仿真。查 B 与 C 在 scarce_enabled=False 时是否同一条路径。")
    print(f"  环境 CPython {sys.version.split()[0]}")
    print()

    fork = read("ashu_scarce_fork.py")
    market = read("ashu_market_scarce.py")

    print("=" * 88)
    print("一 · B 和 C 是怎么被造的（从 ashu_scarce_fork.py 抄原文）")
    print("=" * 88)
    for m in re.finditer(r"^\s*#?\s*(B|C|C =|Bw)\b.*$", fork, re.M):
        line = m.group(0).strip()
        if "scarce" in line or "OpenWorld" in line or "from_json" in line:
            print(f"  {line}")
    print()

    print("=" * 88)
    print("二 · 关键：scarce_enabled=False 时，step() 走哪条")
    print("=" * 88)
    # 找到 283 行附近那个 if self.scarce_enabled: 的注释
    idx = market.find("if self.scarce_enabled:")
    snippet = market[max(0, idx - 400):idx + 200]
    for line in snippet.splitlines():
        s = line.strip()
        if s.startswith("#") or "scarce_enabled" in s:
            print(f"  {s}")
    print()
    print("  ⇒ 源码注释原话：「先清 D（off 路径不进入这里，bit-identical 保住）」")
    print()

    print("=" * 88)
    print("三 · 那么 B 和 C 的差别在哪")
    print("=" * 88)
    print("  B：从 fork checkpoint 恢复（agents/p/f/treasury/hist/rng 全保留），")
    print("     然后 scarce_enabled = False，再跑 4000 步。")
    print("  C：同一个 seed，OpenWorld(scarce_enabled=False)，从第 0 步跑 8000 步。")
    print()
    print("  ⇒ 两条路的**动力学代码**是同一份（off 路径 bit-identical）。")
    print("  ⇒ 但**初始状态**不同：B 从一个被稀缺约束过的微观态出发，C 从 fresh init。")
    print()
    print("  ⚠ 所以这个 0 **不是 A1**（不是同一个函数值）——")
    print("    因为 B 和 C 的初态确实不同，它们不是同一个输入。")
    print()

    print("=" * 88)
    print("四 · 那它是什么")
    print("=" * 88)
    print("  要判这个，需要知道：从被稀缺约束过的状态出发，走 off 动力学 4000 步，")
    print("  会不会回到 off 世界的不动点（entropy = 0）。")
    print()
    print("  ⇒ 若会回到**精确的**同一个不动点，那是「吸引子收敛」→ 可以算发现（B1）。")
    print("  ⇒ 若是「数值上收敛到同一个 0 附近但过程不同」，那是「读数分辨不出」→ B2。")
    print("  ⇒ 而阿枢报的是「每一颗种子逐条 = 0」，不是「< 0.0001」。")
    print()
    print("  ⚠ **这个精度值得单独核。** 若 B 和 C 的熵是浮点数，逐条精确相等")
    print("    意味着两边的 finalize() 算出了同一个 bit pattern —— 那更像 A2（同一输入），")
    print("    而不像「两条不同的路收敛到同一个点」。")
    print()

    print("=" * 88)
    print("五 · 我能确定的两条")
    print("=" * 88)
    print("  ① off 路径 bit-identical 是阿枢在源码里写明的设计（§五十三 的保证）。")
    print("     这让「B 撤保护之后，动力学等价于从未稀缺」这一条成立。")
    print()
    print("  ② 但 B 与 C 的**初态不同**。所以 entropy 逐条精确相等这件事，")
    print("     只能来自「off 动力学把任何初态都推到同一个 entropy=0 不动点」。")
    print("     ⇒ 这个「推」有多彻底，是这一节真正的发现。")
    print()
    print("  ⇒ 若它真是「任何初态都被推到 entropy=0」，那 §五十五 的结论")
    print("    「撤保护即归零」是对的，而且比阿枢说的更强：不只是这 16 颗种子，")
    print("    是这个 off 世界的不动点性质。")
    print()

    print("== 我没答什么 ==")
    print("  · 我没跑 ashu_scarce_fork.py（16 颗种子 × 8000 步，很贵）。")
    print("  · 我没验 B 与 C 的 entropy 是 float 逐位相等还是打印后看起来相等 ——")
    print("    那要看最终报告的精度。阿枢写的是 0.0000，4 位小数。")
    print("  · 若它们是 0.00004 与 0.00003，那 B2（口径不够分辨）也成立。")
    print("    ⇒ 这一条要问他，或者看原始输出。")
    print("  · 我没改他的脚本，也没改 README。")


if __name__ == "__main__":
    main()
