"""Rule 30: compare the two fronts of a single-cell difference (fixed zero edges)."""
import argparse
from collections import Counter
from random import Random
from statistics import median

from run_rule import step


def follow(row, site, steps, rule=30):
    other = row.copy()
    other[site] ^= 1
    frames = []
    for t in range(steps + 1):
        frames.append(tuple(i for i, (a, b) in enumerate(zip(row, other)) if a != b))
        if t < steps:
            row, other = step(row, rule), step(other, rule)
    return frames


def check_fronts(row, frames, site):
    for t, frame in enumerate(frames):
        assert frame and frame[-1] == site + t
        if t + 1 < len(frames):
            left = frame[0]
            assert left > 0
            advanced = frames[t + 1][0] == left - 1
            assert advanced == (row[left - 1] == 0)
            row = step(row, 30)


def backgrounds():
    for seed in range(64):
        rng = Random(seed)
        yield [rng.randrange(2) for _ in range(161)]


def draw(path, examples):
    from PIL import Image, ImageDraw

    img = Image.new('RGB', (804, 279), '#faf7ee')
    pen = ImageDraw.Draw(img)
    pen.text((15, 8), 'RULE 30   |   One flip, three backgrounds', fill='#203744')
    pen.text((15, 28), 'Blue = different cells    Orange = rightmost difference    Time runs down', fill='#384c53')
    for panel, (title, frames) in enumerate(examples):
        x = 18 + 265 * panel
        pen.text((x, 53), title, fill='#203744')
        for t, frame in enumerate(frames):
            for i in frame:
                # Show a +-40-cell window around the flip, 3 x 4 pixels per cell.
                px = x + 3 * (i - 40)
                py = 78 + 4 * t
                pen.rectangle((px, py, px+2, py+3), fill='#d4672c' if i == frame[-1] else '#186685')
    img.save(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--png', metavar='PATH')
    args = parser.parse_args()
    # Fix the central bit to zero: the other member of each pair has it set.
    # Enumerate each unordered pair exactly once.
    exhaustive = Counter()
    for pattern in range(256):
        row = [(pattern >> i) & 1 for i in range(8)]
        row.insert(4, 0)
        frames = follow(row, 4, 4)
        check_fronts(row, frames, 4)
        exhaustive[4 - frames[-1][0]] += 1
    print('9 cells, t=4, left displacement -> number of pairs:', sorted(exhaustive.items()))

    left_distances = []
    counts = []
    examples = [('Zero background', follow([0]*161, 80, 40))]
    for seed, row in enumerate(backgrounds()):
        frames = follow(row, 80, 40)
        check_fronts(row, frames, 80)
        mirrored = follow(row[::-1], 80, 40, rule=86)
        assert all(tuple(160-i for i in reversed(f)) == m for f, m in zip(frames, mirrored))
        left_distances.append(80 - frames[-1][0])
        counts.append(len(frames[-1]))
        if seed == 0:
            examples.append((f'Random background, seed {seed}', frames))
    for label, values in [('left displacement', left_distances), ('different cells', counts)]:
        print(f'64 seeds, t=40, {label} min/median/max:', min(values), median(values), max(values))
    retreat_seed = left_distances.index(min(left_distances))
    extreme_row = next(row for seed, row in enumerate(backgrounds()) if seed == retreat_seed)
    examples.append((f'Most right-shifted, seed {retreat_seed}', follow(extreme_row, 80, 40)))
    print('Most right-shifted left edge at t=40: seed', retreat_seed)
    for label, frames in examples:
        print(label, 't=40 offsets:', frames[-1][0]-80, frames[-1][-1]-80, 'count:', len(frames[-1]))
    for neighbor in (0, 1):
        row = [0]*9
        row[3] = neighbor
        print('left neighbor', neighbor, 't=1 offsets:', [i-4 for i in follow(row, 4, 1)[1]])
    if args.png:
        draw(args.png, examples)


if __name__ == '__main__':
    main()
