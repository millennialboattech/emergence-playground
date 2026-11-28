# -*- coding: utf-8 -*-
"""
emergence-playground · 第一个最小世界
==========================================
一个一维元胞自动机（Wolfram 风格）。

只做一件事：设下一条极简的局部规则，种下一颗随机的种子，
然后退后，让每一行从上一行自己长出来。我们【不预设结果】，
只陪它走 N 步，看从最少的规则里能冒出什么结构。

为什么用它作为"让结构自己长的宇宙"的最小影子：
  - 不需要解任何方程，不需要"计算完整未来"；
  - 每一步都由上一行【局部地】决定，没有上帝视角；
  - 不同的规则号，会长出【完全不同】的结构——
    有的归于沉寂，有的长出规整的锥形/脉络，有的近乎混沌。

本文件：
  run_rule.py  —— 跑某一个规则号，把画面打印成一幅字符图，并保存 PNG。
"""

import os
import sys


def step(cells, rule):
    """由上一行 cells（01 列表）按 rule 的二进制位产生下一行。

    rule 是一个 0..255 的整数。它把 8 种"左中右"三格状态
    映射成 0 或 1：rule 的二进制第 k 位，决定"三格状态=k"时
    下一代中心格是 0 还是 1。
    """
    n = len(cells)
    out = [0] * n
    for i in range(n):
        left = cells[i - 1] if i > 0 else 0
        center = cells[i]
        right = cells[i + 1] if i < n - 1 else 0
        # 三格状态编码：left*4 + center*2 + right  (0..7)
        pattern = (left << 2) | (center << 1) | right
        out[i] = (rule >> pattern) & 1
    return out


def render_char(cells):
    """把 01 列表渲染成字符画：1 用实心块，0 用空格。"""
    return ''.join('█' if c else ' ' for c in cells)


def run(rule=30, width=121, steps=60, seed=0):
    cells = [0] * width
    # 种子：只点亮正中间一格。这也是"最少干预"——只给一个起点。
    cells[width // 2] = 1

    lines = [render_char(cells)]
    for _ in range(steps):
        cells = step(cells, rule)
        lines.append(render_char(cells))
    return lines


def save_png(lines, path, rule):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return False

    cell_px = 6
    w = len(lines[0]) * cell_px
    h = len(lines) * cell_px
    img = Image.new('RGB', (w, h), 'white')
    draw = ImageDraw.Draw(img)
    for y, line in enumerate(lines):
        for x, ch in enumerate(line):
            if ch == '█':
                draw.rectangle(
                    [x * cell_px, y * cell_px,
                     (x + 1) * cell_px - 1, (y + 1) * cell_px - 1],
                    fill='black')
    img.save(path)
    return True


def main():
    rule = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    steps = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    width = int(sys.argv[3]) if len(sys.argv) > 3 else 121

    if not (0 <= rule <= 255):
        print("rule 必须在 0..255 之间")
        return 1

    lines = run(rule=rule, width=width, steps=steps)
    print(f"# Rule {rule}  ·  {steps} 步 ·  宽度 {width}")
    print()
    for line in lines:
        print(line.rstrip())

    # ⚠ 2026-11-28 修正（Mion）：原先写死了一个【本机绝对路径】，
    #   在别人的机器上那个目录不存在 ⇒ 直接抛异常；
    #   在本机上则【悄悄写到项目目录之外】——本机测试因此一直是绿的。
    #   改为落在这个脚本自己所在的目录，clone 到哪就跟到哪。
    out_dir = os.path.dirname(os.path.abspath(__file__))
    png = os.path.join(out_dir, f"rule{rule}_{steps}.png")
    if save_png(lines, png, rule):
        print(f"\n[已保存 PNG] {png}")
    else:
        print("\n(未装 Pillow，跳过 PNG；字符画已在上面)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
