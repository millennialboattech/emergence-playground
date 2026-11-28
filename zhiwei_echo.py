"""Track a single flipped cell in paired Rule 90 worlds, using run_rule.step."""
from random import Random

from run_rule import step


def trace(initial, site, steps):
    original = initial.copy()
    changed = initial.copy()
    changed[site] ^= 1
    masks = []
    for tick in range(steps + 1):
        masks.append(tuple(a ^ b for a, b in zip(original, changed)))
        if tick < steps:
            original = step(original, 90)
            changed = step(changed, 90)
    return masks


def first_quiet(masks):
    return next((t for t, row in enumerate(masks) if not any(row)), None)


def save_plot(path):
    from PIL import Image, ImageDraw

    scale = 6
    image = Image.new("RGB", (704, 287), "#f8f6ef")
    draw = ImageDraw.Draw(image)
    draw.text((16, 8), "RULE 90  /  Trace of one flipped cell", fill="#192e3a")
    draw.text((16, 28), "Blue: paired worlds differ.   Orange: difference at the original site.",
              fill="#354955")
    for column, width in enumerate((31, 32, 33)):
        x = 37 + 225 * column
        y = 79
        draw.text((x, 55), f"{width} cells", fill="#192e3a")
        for t, row in enumerate(trace([0] * width, width // 2, 32)):
            top = y + t * scale
            if column == 0 and t in (0, 8, 16, 24, 32):
                draw.text((6, top - 3), str(t), fill="#354955")
            for i, bit in enumerate(row):
                color = "#d26a25" if bit and i == width // 2 else "#196480" if bit else "#e9e6de"
                left = x + i * scale
                draw.rectangle((left, top, left + scale - 1, top + scale - 1), fill=color)
    image.save(path)


def main():
    steps = 128
    for width in (31, 32, 33):
        center = width // 2
        blank = [0] * width
        middle = trace(blank, center, steps)
        deaths = []
        for site in range(width):
            masks = trace(blank, site, steps)
            deaths.append(first_quiet(masks))
            for seed in (7, 42):
                rng = Random(seed)
                background = [rng.randrange(2) for _ in range(width)]
                assert trace(background, site, steps) == masks
        vanished = [t for t in deaths if t is not None]
        print(f"width={width} center={center} center_flip_extinct={first_quiet(middle)} "
              f"sites_extinct={len(vanished)}/{width} "
              f"last_extinction={max(vanished, default=None)}")
        seen = {}
        for t, mask in enumerate(middle):
            if mask in seen:
                start = seen[mask]
                print(f"  center-flip mask first repeats: t={t} matches t={start}, "
                      f"period={t-start}")
                break
            seen[mask] = t
        for t in (0, 1, 2, 15, 16, 17, 31, 32, 64, 128):
            print(f"  t={t:3} local={middle[t][center]} global={sum(middle[t]):2}  "
                  + ''.join('#' if bit else '.' for bit in middle[t]))
    print("Two seeded background controls matched the blank-background trace at every site and tick.")


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--png", metavar="PATH", help="also save the first 33 frames (requires Pillow)")
    args = parser.parse_args()
    main()
    if args.png:
        save_plot(args.png)
