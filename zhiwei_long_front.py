"""Continue the 64 Rule 30 pairs of section 18 with two explicit random exteriors."""
from argparse import ArgumentParser
from itertools import product
from random import Random
from statistics import median

from run_rule import step
from zhiwei_rule30_fronts import backgrounds, follow

STEPS = 1024
WIDTH = 4 * STEPS + 1
CENTER = WIDTH // 2
MASK = (1 << WIDTH) - 1
TIMES = (40, 80, 160, 320, 640, 1024)


def pack(cells):
    # Bit i denotes column i, so a left shift supplies the left neighbour.
    return int(''.join(str(cell) for cell in reversed(cells)), 2)


def advance(row, mask):
    return ((row << 1) ^ (row | (row >> 1))) & mask


def trajectory(core, seed, extension, reference):
    # Independent of the generator that built the core. Both arms share all cells.
    rng = Random(100000 * (extension + 1) + seed)
    flank = (WIDTH - len(core)) // 2
    row = rng.getrandbits(flank) | (pack(core) << flank) | (rng.getrandbits(flank) << (flank + len(core)))
    other = row ^ (1 << CENTER)
    left = []
    first_center = None
    for t in range(STEPS + 1):
        diff = row ^ other
        assert diff.bit_length() - 1 == CENTER + t
        offset = (diff & -diff).bit_length() - 1 - CENTER
        left.append(offset)
        if t <= 40:
            expected = sum(1 << (flank + i) for i in reference[t])
            assert diff == expected
        if t > 40 and first_center is None and diff & (1 << CENTER):
            first_center = t
        row, other = advance(row, MASK), advance(other, MASK)
    return left, first_center


def draw(paths, dest):
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 4.7))
    for group, color, style, name in zip(paths, ['#176581', '#bb5329'], ['-', '--'], ['A', 'B']):
        for line in group:
            ax.plot(line, color=color, alpha=0.06, linewidth=.7)
        ax.plot(group[62], style, color=color, linewidth=1.8, label='seed 62, exterior ' + name)
    ax.axhline(0, color='black', linewidth=.7)
    ax.scatter([40], [9], color='black', s=16, zorder=5)
    ax.set(xlabel='Step', ylabel='Leftmost difference relative to the flip (cells)',
           title='Rule 30: following the left edge past step 40')
    ax.legend()
    fig.tight_layout()
    fig.savefig(dest, dpi=150)
    plt.close(fig)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('--png')
    args = cli.parse_args()
    for cells in product((0, 1), repeat=9):
        assert advance(pack(cells), 511) == pack(step(cells, 30))
    paths = [[], []]
    for seed, core in enumerate(backgrounds()):
        reference = follow(core, 80, 40)
        for extension, group in enumerate(paths):
            left, first_center = trajectory(core, seed, extension, reference)
            group.append(left)
            if seed == 62:
                first_left = next((t for t in range(41, STEPS + 1) if left[t] <= 0), None)
                print('seed 62', 'AB'[extension], 'first left edge <=0 after 40:', first_left,
                      'first differing center:', first_center, 'offsets:', [left[t] for t in TIMES])
    for ext, group in zip('AB', paths):
        print('exterior', ext, 'step / min / median / max / strictly left of origin')
        for t in TIMES:
            obs = [path[t] for path in group]
            print(t, min(obs), median(obs), max(obs), sum(x < 0 for x in obs))
    if args.png:
        draw(paths, args.png)


if __name__ == '__main__':
    main()
