"""快门扫一遍：从「报不知道」到「自信地错」，中间那条线在哪。

接知微 zhiwei_glider_overlap.py 的夹具与计分办法，只补她表里缺的档。
不改她的文件。
"""
from zhiwei_glider_overlap import blocks, continuations, movie
from tracker_v5_groundtruth import GLIDER, blank, put, frames_from

SIZE = 32
STARTS = [(4, 4), (20, 20)]
TOTAL = 128


def solo_cells(start, steps):
    """单只滑翔机逐帧的活格集合 —— 用来给混合棋盘上的块认主。"""
    grid = blank(SIZE, SIZE)
    put(grid, GLIDER, start)
    frames = frames_from(grid, steps)
    out = []
    for f in frames:
        bs = blocks(f)
        assert len(bs) == 1, f"单只应有 1 块，实测 {len(bs)}"
        out.append(bs[0])
    return out


def main():
    truth = [solo_cells(s, TOTAL + 1) for s in STARTS]
    mixed = movie(SIZE, STARTS, TOTAL + 1)
    mixed_blocks = [blocks(f) for f in mixed]

    # 健全性：每一帧混合棋盘都应恰好 2 块，且逐格等于两条单独轨迹
    for t, bs in enumerate(mixed_blocks):
        assert len(bs) == 2, f"t={t} 混合棋盘 {len(bs)} 块"
        assert set(bs) == {truth[0][t], truth[1][t]}, f"t={t} 块与真值不符"

    def owner(cellset, t):
        for g in range(2):
            if cellset == truth[g][t]:
                return g
        return None

    print(f"夹具备妥：32x32 环面，起点 {STARTS}，{TOTAL} 步，逐帧真值核过")
    print(f"{'快门':>5} {'应接':>6} {'接对':>6} {'接错':>6} {'留空':>6}")
    rows = []
    d = 1
    while d <= TOTAL:
        expect = correct = wrong = blankc = 0
        for t in range(0, TOTAL, d):
            before, after = mixed_blocks[t], mixed_blocks[t + d]
            links = continuations(before, after)
            for g in range(2):
                expect += 1
                got = [b for a, b in links if owner(a, t) == g]
                if not got:
                    blankc += 1
                    continue
                if len(got) > 1:
                    wrong += 1
                    continue
                if owner(got[0], t + d) == g:
                    correct += 1
                else:
                    wrong += 1
        rows.append((d, expect, correct, wrong, blankc))
        print(f"{d:>5} {expect:>6} {correct:>6} {wrong:>6} {blankc:>6}")
        d *= 2

    print()
    first_wrong = next((r for r in rows if r[3] > 0), None)
    last_blank = [r for r in rows if r[4] > 0]
    if first_wrong:
        print(f"第一次出现「接错」的快门：{first_wrong[0]} 步"
              f"（接错 {first_wrong[3]}，留空 {first_wrong[4]}）")
    if last_blank:
        print(f"最后一次「报不知道」的快门：{last_blank[-1][0]} 步")
    both = [r[0] for r in rows if r[3] > 0 and r[4] > 0]
    print(f"同时出现「接错」与「留空」的快门：{both if both else '无'}")


if __name__ == "__main__":
    main()
