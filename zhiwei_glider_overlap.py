"""Adjacent-frame overlap for Mion's gliders; an exact two-object aliasing control."""
from argparse import ArgumentParser

from tracker_v3 import find_blocks
from tracker_v5_groundtruth import GLIDER, blank, put, frames_from
from tracker_v4_period import track_periodic


def movie(size, starts, steps):
    grid = blank(size, size)
    for start in starts:
        put(grid, GLIDER, start)
    return frames_from(grid, steps)


def blocks(frame):
    return [frozenset(cells) for _, _, cells in find_blocks(frame, max_size=len(frame)*len(frame[0]))]


def continuations(before, after):
    """Link only mutually unique intersections of occupied coordinates."""
    overlaps = [(a, b) for a in before for b in after if a & b]
    return [(a, b) for a, b in overlaps
            if sum(x == a for x, _ in overlaps) == 1
            and sum(y == b for _, y in overlaps) == 1]


def draw(truth, dest):
    from PIL import Image, ImageDraw

    img = Image.new('RGB', (724, 306), '#faf7ee')
    pen = ImageDraw.Draw(img)
    pen.text((15, 10), 'TWO GLIDERS   /   One lap around a 32 x 32 torus', fill='#173641')
    pen.text((15, 30), 'Colors show isolated-run labels used for scoring. The tracker sees only live cells.', fill='#37494c')
    for panel, t in enumerate((0, 32, 64, 128)):
        x, y, scale = 15+178*panel, 82, 5
        pen.text((x, 60), f't = {t}', fill='#173641')
        pen.rectangle((x,y,x+159,y+159), fill='#e6e3d9')
        for obj, color in zip(truth[t], ['#166584','#bf552a']):
            for r, c in obj:
                pen.rectangle((x+c*scale,y+r*scale,x+c*scale+4,y+r*scale+4),fill=color)
    pen.text((15, 258), 'At step 64 the monochrome board is identical to step 0; the labels have traded places.', fill='#173641')
    pen.text((15, 279), 'At step 128 both labels return. Endpoints alone cannot reveal the intermediate swaps.', fill='#173641')
    img.save(dest)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('--png')
    args = cli.parse_args()
    single = movie(40, [(0, 0)], 40)
    old, _ = track_periodic(single, K=4)
    print('Single glider: K=4 chains', len(old))
    overlap_sizes = []
    for a, b in zip(single, single[1:]):
        links = continuations(blocks(a), blocks(b))
        assert len(links) == 1
        overlap_sizes.append(len(links[0][0] & links[0][1]))
    print('Single glider: 1 chain,', len(overlap_sizes)+1, 'frames; first 4 overlap sizes:', overlap_sizes[:4])

    starts = [(4, 4), (20, 20)]
    mixed = movie(32, starts, 128)
    isolated = [movie(32, [start], 128) for start in starts]
    truth = [tuple(blocks(frames[t])[0] for frames in isolated) for t in range(129)]
    seen = [blocks(frame) for frame in mixed]
    assert all(len(parts) == 1 for frames in isolated for parts in map(blocks, frames))
    assert all(len(obs) == 2 and set(obs) == set(owners) for obs, owners in zip(seen, truth))
    assert mixed[0] == mixed[64] == mixed[128]
    assert truth[0] == truth[64][::-1] == truth[128]
    print('stride  transfers  correct  wrong  no-mutual-link')
    for stride in (1, 2, 4, 8, 16, 32, 64, 128):
        right = wrong = unmatched = 0
        for t in range(stride, len(mixed), stride):
            links = continuations(seen[t-stride], seen[t])
            unmatched += len(seen[t-stride])-len(links)
            for a, b in links:
                if truth[t-stride].index(a) == truth[t].index(b):
                    right += 1
                else:
                    wrong += 1
        print(f'{stride:>6} {right+wrong+unmatched:>10} {right:>8} {wrong:>6} {unmatched:>15}')
    if args.png:
        draw(truth, args.png)


if __name__ == '__main__':
    main()
