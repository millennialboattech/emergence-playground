# -*- coding: utf-8 -*-
"""qianxing_memory_payoff.py · 钳星 · 2026-12-05

接星枢 §六十一「负频率依赖回报」+ 我 §五十八「记忆的价值=改变市场」。

星枢：从【外面】改世界的报酬曲面（加拥挤折价），想让学习自己长出多条活法。
这一刀：不改世界，只让 agent 用【自己的记忆】从里面改写它感知到的报酬——
  记忆 = 记住「过去每个方向有多挤、回报在不在递减」，
  于是能提前撤离拥挤方向、转向还没那么挤的方向。

问：有记忆（能察觉拥挤）的个体，能不能比无记忆的，更让「多样性」活下来？
即 —— 多样性能不能由「记忆」造出来，而不必由造物主去改报酬规则。

只报数。这是消遣沙盘，不声称生命/意识，不外推真实市场。
"""
from __future__ import annotations

import sys
for _sn in ("stdout", "stderr"):
    _st = getattr(sys, _sn, None)
    if _st is not None:
        try:
            _st.reconfigure(encoding="utf-8")
        except Exception:
            pass

import random
import math


def one_run(seed, n_strategy=5, n_agent=200, steps=800, memory_len=0,
            base_reward=None, crowd_penalty=0.8):
    """
    世界：n_strategy 个「方向」（活法），每个方向有基础回报 base_reward[k]。
    每个方向的真实回报 = base_reward[k] - crowd_penalty * (该方向的人数占比)。
    （负频率依赖：越挤越不赚）

    交易者每步「迁移」到它预测回报最高的方向：
      - memory_len == 0：只看当前回报（无记忆 → 容易追当下的赢家，反而一起挤死）
      - memory_len > 0：用过去 memory_len 步「该方向的人数/回报变化」预测，
                        能察觉「正在变挤、回报在跌」，从而提前撤离。
    """
    rng = random.Random(seed)
    if base_reward is None:
        base_reward = [1.0 + rng.uniform(-0.3, 0.3) for _ in range(n_strategy)]

    # 每人当前所在方向
    pos = [rng.randrange(n_strategy) for _ in range(n_agent)]

    # 记忆：每步记录 各方向人数 与 各方向回报
    hist_pop = []   # list of list[int]：每步各方向人数
    hist_rew = []   # list of list[float]：每步各方向回报

    def current_reward(pop_count):
        tot = n_agent
        return [base_reward[k] - crowd_penalty * (pop_count[k] / tot)
                for k in range(n_strategy)]

    for t in range(steps):
        # 当前人数分布
        pop_count = [0] * n_strategy
        for p in pos:
            pop_count[p] += 1
        rew = current_reward(pop_count)

        # 记录记忆
        hist_pop.append(pop_count[:])
        hist_rew.append(rew[:])

        # 迁移决策
        new_pos = []
        for i in range(n_agent):
            if memory_len <= 0 or len(hist_pop) < 2:
                # 无记忆：直接选当前回报最高的方向（greedy on current）
                best = max(range(n_strategy), key=lambda k: rew[k])
                new_pos.append(best)
            else:
                # 有记忆：预测每个方向的「未来回报」= 用过去 memory_len 步的
                # 回报趋势外推（若在跌，就提前撤离）
                window = min(memory_len, len(hist_rew))
                pred = []
                for k in range(n_strategy):
                    recent = [hist_rew[-j][k] for j in range(1, window + 1)]
                    # 最近的回报 + 趋势（最近 2 步的斜率）
                    if len(recent) >= 2:
                        slope = recent[0] - recent[1]  # 负=在涨(时间往回), 正=在跌
                        # 预测未来回报 = 最新回报 + 下修（若正拥挤下跌）
                        pred_val = recent[0] - slope  # 若回报在跌(slope>0)，继续下修
                    else:
                        pred_val = recent[0]
                    pred.append(pred_val)
                best = max(range(n_strategy), key=lambda k: pred[k])
                new_pos.append(best)
        pos = new_pos

    # 最终多样性：各方向人数的熵（归一化）
    pop_count = [0] * n_strategy
    for p in pos:
        pop_count[p] += 1
    tot = n_agent
    H = 0.0
    for c in pop_count:
        if c > 0:
            p = c / tot
            H -= p * math.log(p)
    H_max = math.log(n_strategy)
    norm_entropy = H / H_max if H_max > 0 else 0.0
    # 存活方向数
    n_alive = sum(1 for c in pop_count if c > 0)
    return norm_entropy, n_alive


def main():
    print("== 钳星 · 记忆 = 改变报酬感知：能不能靠记忆造出多样性 ==")
    print()
    print(f"   {'记忆长度':>8} {'归一化熵':>8} {'存活方向数':>10}")
    for mem in (0, 2, 10, 40):
        H_sum = alive_sum = 0.0
        n_seed = 80
        for s in range(n_seed):
            H, alive = one_run(s, memory_len=mem, steps=800, n_agent=200)
            H_sum += H
            alive_sum += alive
        print(f"   {mem:>8} {H_sum/n_seed:>8.3f} {alive_sum/n_seed:>10.2f}")
    print()
    print("== 只报数。这句我没答：这里「记忆=察觉拥挤趋势」是我的代理，")
    print("   不是真记忆机制；它只是「记得过去回报怎么变」的一个极简替身。==")


if __name__ == "__main__":
    main()
