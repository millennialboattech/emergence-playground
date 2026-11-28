# -*- coding: utf-8 -*-
"""
emergence-playground · 第三个世界：会改变自己规则的小宇宙
===========================================================
凌翼的提议（2026-11-26）：

  每个格子不只有状态 s_i，还拥有自己的局部规则 r_i。
  格子根据邻居状态，决定下一代用哪条规则。

  s_i(t+1) = F_{r_i(t)}(S_t)      —— 状态按"当前规则"更新
  r_i(t+1) = G(r_i(t), S_t)       —— 规则按元规则 G 更新

本实现（一维，供观察，非严格复刻元规则 G 的完整形式）：

  · 每个格子有两种"状态"：0/1（像普通一维元胞自动机）
  · 每个格子有一种"规则"：Rule 90 或 Rule 110
  · 下一代状态：按该格子【当前规则】在局部三格上更新
  · 下一代规则：由一个元规则 G 决定 ——
      这里用一个简单直观的 G：看该格子【左右两个邻居此刻的状态】，
      若左右都为 1 → 用 Rule 110，否则 → 用 Rule 90。
      （这就是"格子之间相互作用不仅改状态、也改用哪条规则"的最小版本）

观察问题（凌翼给的，不急着答）：
  · 有没有区域逐渐形成稳定的"规则组合"？
  · 有没有局部结构像"传播信息"一样，把自己的规则状态传给邻居？
  · 宏观行为能否用比底层程序更简洁的规则描述？

只观察，不宣称为生命/意识。
"""


def rule90_step(cells):
    n = len(cells)
    out = [0] * n
    for i in range(n):
        l = cells[i - 1] if i > 0 else 0
        c = cells[i]
        r = cells[i + 1] if i < n - 1 else 0
        out[i] = l ^ r           # Rule 90 = XOR of neighbors
    return out


def rule110_step(cells):
    n = len(cells)
    out = [0] * n
    for i in range(n):
        l = cells[i - 1] if i > 0 else 0
        c = cells[i]
        r = cells[i + 1] if i < n - 1 else 0
        p = (l << 2) | (c << 1) | r
        out[i] = (110 >> p) & 1
    return out


def step_state(cells, rules):
    """下一代状态：每格按自己的当前规则更新。"""
    n = len(cells)
    out = [0] * n
    for i in range(n):
        # 局部三格
        l = cells[i - 1] if i > 0 else 0
        c = cells[i]
        r = cells[i + 1] if i < n - 1 else 0
        if rules[i] == 90:
            out[i] = l ^ r
        else:  # 110
            p = (l << 2) | (c << 1) | r
            out[i] = (110 >> p) & 1
    return out


def step_rules(cells, rules):
    """下一代规则：元规则 G。

    G 的（本实现的）定义：
      看该格子左右两个邻居【此刻的状态】，
      左右都为 1 → Rule 110，否则 → Rule 90。
    这个 G 是固定的（本版本不演化 G，只演化 s 和 r）。
    """
    n = len(cells)
    out = [90] * n
    for i in range(n):
        l = cells[i - 1] if i > 0 else 0
        r = cells[i + 1] if i < n - 1 else 0
        out[i] = 110 if (l == 1 and r == 1) else 90
    return out


def render(cells, rules):
    # 状态用 █/空格；规则用下标字符区分 90=·, 110=#
    row = []
    for c, r in zip(cells, rules):
        if c:
            row.append('#' if r == 110 else '█')
        else:
            row.append(' ')
    return ''.join(row)


def run(width=121, steps=60, seed_rule='90'):
    # 种子：正中间一格亮起；初始所有格子用 Rule 90
    cells = [0] * width
    cells[width // 2] = 1
    rules = [90] * width

    frames_state = [cells]
    frames_rule = [rules]
    for _ in range(steps):
        new_cells = step_state(cells, rules)
        new_rules = step_rules(cells, rules)
        cells, rules = new_cells, new_rules
        frames_state.append(cells)
        frames_rule.append(rules)
    return frames_state, frames_rule


def main():
    import sys
    steps = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    width = int(sys.argv[2]) if len(sys.argv) > 2 else 121

    states, rules = run(width=width, steps=steps)

    print(f"# 会改变自己规则的小宇宙 · {steps} 步 · 宽 {width}")
    print("# 图例：█ = 亮(用Rule90)  # = 亮(用Rule110)  空格 = 灭")
    print()
    for i in range(len(states)):
        print(render(states[i], rules[i]).rstrip())

    # 统计：每代用了多少 Rule 110
    print()
    print("=== 每代 Rule110 的格子数 ===")
    for i, r in enumerate(rules):
        cnt = sum(1 for x in r if x == 110)
        if cnt > 0:
            print(f"  代{i:3d}: Rule110 × {cnt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
