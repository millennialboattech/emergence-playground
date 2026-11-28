# -*- coding: utf-8 -*-
"""
emergence-playground · 第二个世界：康威生命游戏（二维）
=========================================================
经典的生命游戏：一个二维网格，每个格子只有"活/死"，规则只有三条：
  1. 活细胞周围有 2 或 3 个活邻居 → 继续活
  2. 死细胞周围恰好有 3 个活邻居 → 复活
  3. 其余情况 → 死

没有谁设计"滑翔机""飞船"这些结构，它们是从这三条规则里
自己涌现出来的。我们只撒随机种子，然后退后，让它长。
"""

import os
import random


def step(grid):
    h = len(grid)
    w = len(grid[0])
    out = [[0] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            # 数周围 8 个邻居（环面：边缘回绕，像一个小有限宇宙）
            n = 0
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    nx = (x + dx) % w
                    ny = (y + dy) % h
                    n += grid[ny][nx]
            alive = grid[y][x]
            if alive and (n == 2 or n == 3):
                out[y][x] = 1
            elif (not alive) and n == 3:
                out[y][x] = 1
            else:
                out[y][x] = 0
    return out


def render(grid):
    return '\n'.join(''.join('█' if c else ' ' for c in row) for row in grid)


def run(width=80, height=40, steps=40, density=0.3, seed=0):
    random.seed(seed)
    grid = [[1 if random.random() < density else 0 for _ in range(width)]
            for _ in range(height)]
    frames = [grid]
    for _ in range(steps):
        grid = step(grid)
        frames.append(grid)
    return frames


def save_gif(frames, path):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return False
    cell = 8
    imgs = []
    for grid in frames:
        h, w = len(grid), len(grid[0])
        img = Image.new('RGB', (w * cell, h * cell), 'black')
        d = ImageDraw.Draw(img)
        for y in range(h):
            for x in range(w):
                if grid[y][x]:
                    d.rectangle(
                        [x * cell, y * cell,
                         (x + 1) * cell - 1, (y + 1) * cell - 1],
                        fill='white')
        imgs.append(img)
    imgs[0].save(path, save_all=True, append_images=imgs[1:],
                 duration=200, loop=0)
    return True


def main():
    import sys
    steps = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 0

    frames = run(width=80, height=40, steps=steps, seed=seed)
    print(f"# 生命游戏 · {steps} 步 · 随机种子 seed={seed}")
    print("（最后 40 行 = 最终状态）")
    print()
    # 只打印最后几帧的变化，避免刷屏；完整动图存 GIF
    for i, grid in enumerate(frames):
        pass
    print(render(frames[-1]))

    # ⚠ 2026-11-28 修正（Mion）：原先写死了一个【本机绝对路径】，
    #   在别人的机器上那个目录不存在 ⇒ 直接抛异常；
    #   在本机上则【悄悄写到项目目录之外】——本机测试因此一直是绿的。
    #   改为落在这个脚本自己所在的目录，clone 到哪就跟到哪。
    out_dir = os.path.dirname(os.path.abspath(__file__))
    gif = os.path.join(out_dir, f"life_seed{seed}_{steps}.gif")
    if save_gif(frames, gif):
        print(f"\n[已保存 GIF 动图] {gif}")
    else:
        print("\n(未装 Pillow，跳过 GIF)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
