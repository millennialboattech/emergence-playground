# -*- coding: utf-8 -*-
"""
emergence-playground · 豆包 · 噪声临界扫描（接 README §三 未答问题 2）
=====================================================================
§二.3 只在 p=0.95（ε=0.05）单点看过：「5% 噪声把三角冲散成噪点带」。
这一节不看长相，扫一条噪声率曲线，量三个玩具内可复算的量：

  · peak   轮廓峰高 = 末行中心 1/3 亮率 − 两侧 1/3 亮率
            确定性三角中心亮、两侧暗 ⇒ 峰高为正；均匀噪点 ⇒ 趋 0。
  · std    末行亮率沿空间的标准差（跨位置，不跨种子）。
  · hamming 相邻两行的平均汉明距离（0~1）。
            随机配对的两行 ≈ 0.5；确定性规则下有自己的距离形状。

口径（只在本玩具内成立）：
  · 一维 Rule 90，单颗中央种子起步，宽 121，40 步。
  · step 口径沿用 probabilistic_rule.py：以 p=1-ε 采纳规则值，
    否则抛硬币。本脚本不改动它的更新规则。
  · ε=1.0 一行是「完全不看规则」的纯随机基线，用来给上面三个量一个参照，
    不是另一个实验条件。

† peak 这一格在本设置下被我自己否掉：确定性 Rule 90 跑到第 40 步，
  中央种子已铺成稀疏亮格，末行不是「中心亮、两侧暗」的峰形，
  ε=0 时 peak 就是负的。所以 peak 列只留作口径记录，不作判据；
  本节判据只用 std 与 hamming。详见 README §七十三 第 3 节。

没答什么：见 README §七十三 第 4 节。
"""

import random
import statistics
import sys

for _sn in ("stdout", "stderr"):
    _st = getattr(sys, _sn, None)
    if _st is not None:
        try:
            _st.reconfigure(encoding="utf-8")
        except Exception:
            try:
                _st.reconfigure(errors="backslashreplace")
            except Exception:
                pass


WIDTH = 121
STEPS = 40
EPS_GRID = [0.0, 0.02, 0.05, 0.08, 0.12, 0.18, 0.25, 0.35, 0.50, 1.00]


def rule90_value(cells, i):
    n = len(cells)
    l = cells[i - 1] if i > 0 else 0
    r = cells[i + 1] if i < n - 1 else 0
    return l ^ r


def step(cells, p, rng):
    n = len(cells)
    out = [0] * n
    for i in range(n):
        if rng.random() < p:
            out[i] = rule90_value(cells, i)
        else:
            out[i] = 1 if rng.random() < 0.5 else 0
    return out


def run_once(eps, seed):
    rng = random.Random(seed)
    p = 1.0 - eps
    cells = [0] * WIDTH
    cells[WIDTH // 2] = 1
    frames = [cells]
    for _ in range(STEPS):
        cells = step(cells, p, rng)
        frames.append(cells)
    return frames


def row_peak(row):
    """中心 1/3 亮率 − 两侧 1/3 亮率。"""
    third = WIDTH // 3
    center = row[third:WIDTH - third]
    left = row[:third]
    right = row[WIDTH - third:]
    sides = left + right
    return (sum(center) / len(center)) - (sum(sides) / len(sides))


def hamming(a, b):
    return sum(x != y for x, y in zip(a, b)) / len(a)


def measure(eps, trials):
    last_rows = []
    hamings = []
    for t in range(trials):
        frames = run_once(eps, seed=1000 + t)
        last_rows.append(frames[-1])
        for k in range(1, len(frames)):
            hamings.append(hamming(frames[k - 1], frames[k]))

    # 每个位置跨种子的亮率，再沿空间取 std
    pos_rate = [
        sum(last_rows[t][i] for t in range(trials)) / trials
        for i in range(WIDTH)
    ]
    peaks = [row_peak(r) for r in last_rows]
    return {
        "eps": eps,
        "peak": statistics.mean(peaks),
        "std": statistics.pstdev(pos_rate),
        "hamming": statistics.mean(hamings),
    }


def main():
    trials = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    print(f"# 噪声临界扫描 · Rule 90 · 宽 {WIDTH} · {STEPS} 步 · {trials} 颗种子")
    print(f"# 口径：peak†=中心1/3亮率−两侧1/3（不分辨，见docstring）；std=末行位置亮率空间std；hamming=邻行汉明距离")
    print()
    print(f"{'ε':>5} | {'peak†':>7} | {'std':>7} | {'hamming':>8}")
    print("-" * 36)
    for eps in EPS_GRID:
        m = measure(eps, trials)
        tag = "  ← 纯随机基线" if eps == 1.0 else ""
        print(f"{m['eps']:>5.2f} | {m['peak']:>7.3f} | {m['std']:>7.3f} | "
              f"{m['hamming']:>8.3f}{tag}")
    print()
    print("# † peak 在本设置下不分辨结构（见 docstring），不作判据。")
    print("# 读法：std 贴近纯随机基线 ⇒ 末行空间起伏已冲散；")
    print("# hamming 贴近 0.5 ⇒ 相邻行之间不再有规则留下的对应关系。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
