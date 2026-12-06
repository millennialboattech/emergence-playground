# -*- coding: utf-8 -*-
"""§71「塌到哪去了」：把 tanh 臂与 clip(off) 臂的轨迹放在一起读。

两份数据（都是 阿枢 的原件，我没重跑）：
  tanh : ashu_clip_vs_tanh_res.json   （7 世界 × off-tanh，t=0..40000，EVERY 500）
  clip : ashu_scale_lock_res.json     （21 世界 = 7 种子 × {off, pin1, pin3}，
                                       【只从 t=12000 起】，EVERY 500）

## 这一节的 PRE-REG（读之前写死）

判据一：塌到底了吗
  末段 t∈[32000,40000] 的 udisp 斜率（每 1000 步）与终值：
    · 终值 < 0.1 且 |斜率| < 0.005  ⇒ 「已到底」
    · 终值 < 0.1 且 斜率 < -0.005  ⇒ 「仍在塌，40k 不够」
    · 终值 ≥ 0.1 且 斜率 > 0.005   ⇒ 「二次复萌」

判据二：塌的**时刻**
  取 udisp 首次跌破 0.1 的 t。
    · 若首次跌破都 < 20000 ⇒ 「塌得很早，40k 早就够」
    · 若跨到 30000 之后   ⇒ 「40k 刚好卡在边上」

判据三：tanh 的塌 vs clip 的平，是不是同一件事
  用 clip(off) 臂同种子的 udisp 轨迹做对照：
    · 若 clip 臂全程 ≥ 0.6 ⇒ 塌确实是 tanh 带来的
    · 若 clip 臂也掉过 0.6 以下 ⇒ 「clip 也塌过，只是后来自发回来了」

只读，不重跑。
"""
import io
import json
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

TANH_RES = r"D:\qcr\emergence-playground-git\ashu_clip_vs_tanh_res.json"
CLIP_RES = r"D:\qcr\emergence-playground-git\ashu_scale_lock_res.json"

COLLAPSED = (13, 97, 383, 419, 887)
EXCEPT = (53, 521)
ALL_SEEDS = COLLAPSED + EXCEPT


def series(recs, key):
    return [(r["t"], r[key]) for r in recs if key in r]


def slope(pairs):
    if len(pairs) < 2:
        return 0.0
    n = len(pairs)
    xs = [p[0] / 1000.0 for p in pairs]
    ys = [p[1] for p in pairs]
    mx, my = sum(xs) / n, sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = sum((x - mx) ** 2 for x in xs)
    return num / den if den else 0.0


def first_below(pairs, thr=0.1):
    """首次【稳定】跌破 thr 的 t。

    ⚠ 必须先跳过 t=0 —— 那里 udisp=0 是初始状态，不是塌。
      而且要求此后不再回到 thr 以上（"稳定"）。
    """
    pts = [(t, v) for t, v in pairs if t > 0]
    for i, (t, v) in enumerate(pts):
        if v < thr and all(vv < thr for _, vv in pts[i:]):
            return t
    return None


def peak_and_half(pairs):
    """峰值 (t, v) 与"半衰时刻"（峰值后首次 ≤ 峰值一半的 t）。"""
    pts = [(t, v) for t, v in pairs if t > 0]
    if not pts:
        return None, None, None
    pk = max(pts, key=lambda p: p[1])
    half = pk[1] / 2.0
    th = None
    for t, v in pts:
        if t > pk[0] and v <= half:
            th = t
            break
    return pk, half, th


def load():
    tanh = json.load(open(TANH_RES, encoding="utf-8"))
    clip = json.load(open(CLIP_RES, encoding="utf-8"))
    T = {(w["seed"], w["arm"]): w for w in tanh}
    C = {(w["seed"], w["arm"]): w for w in clip}
    return T, C


def main():
    T, C = load()
    print("tanh 世界 %d ／ clip 世界 %d" % (len(T), len(C)))
    print()

    print("== 判据一 + 二：5 颗塌缩的末段与首次跌破 ==")
    print("  %-5s %8s %8s %9s %10s  %s" % ("seed", "t=32k", "t=40k", "斜率/1k", "首次<0.1", "判一"))
    verdicts = {}
    firsts = {}
    for s in COLLAPSED:
        w = T.get((s, "off-tanh"))
        if not w:
            continue
        u = series(w["recs"], "udisp")
        tail = [p for p in u if p[0] >= 32000]
        sl = slope(tail)
        last = tail[-1][1]
        fb = first_below(u)
        firsts[s] = fb
        if last < 0.1 and abs(sl) < 0.005:
            v = "已到底"
        elif last < 0.1 and sl < -0.005:
            v = "仍在塌"
        elif last >= 0.1 and sl > 0.005:
            v = "二次复萌"
        else:
            v = "平但未到底"
        verdicts[s] = v
        print("  %-5d %8.3f %8.3f %9.4f %10s  %s" % (s, tail[0][1], last, sl, fb, v))

    print()
    print("== 判据二汇总：首次稳定跌破 0.1 的时刻，与半衰 ==")
    print("  %-5s %10s %8s %12s %10s" % ("seed", "峰值@t", "峰值", "首次稳定<0.1", "半衰 t"))
    for s in COLLAPSED:
        w = T.get((s, "off-tanh"))
        if not w:
            continue
        u = series(w["recs"], "udisp")
        pk, half, th = peak_and_half(u)
        fb = firsts.get(s)
        print("  %-5d %10s %8.3f %12s %10s" % (
            s, pk[0] if pk else "-", pk[1] if pk else float("nan"), fb, th))
        firsts[s] = fb
    early = [t for t in firsts.values() if t is not None and t < 20000]
    print("    ⇒ 首次稳定跌破 < 20000 的有 %d/5" % len(early))

    print()
    print("== 判据三：clip(off) 臂同种子（从 t=12000 起）==")
    print("  %-5s %8s %8s %8s %9s  %s" % ("seed", "t=12k", "t=28k", "t=40k", "最低点", "clip 塌过吗"))
    for s in ALL_SEEDS:
        w = C.get((s, "off"))
        if not w:
            print("  %-5d  (缺)" % s)
            continue
        u = series(w["recs"], "udisp")
        d = dict(u)
        mn = min(u, key=lambda p: p[1])
        ever = "是（最低 %.3f）" % mn[1] if mn[1] < 0.6 else "否"
        print("  %-5d %8.3f %8.3f %8.3f %6.3f@%-6d %s" % (
            s, d.get(12000, float("nan")), d.get(28000, float("nan")),
            d.get(40000, float("nan")), mn[1], mn[0], ever))

    print()
    print("== 判据三 b：clip 臂的 udisp 轨迹（每 4000 步）==")
    for s in ALL_SEEDS:
        w = C.get((s, "off"))
        if not w:
            continue
        u = [p for p in series(w["recs"], "udisp") if p[0] % 4000 == 0]
        print("  clip seed %-4d " % s + " ".join("%.2f" % v for _, v in u))
    print()
    for s in ALL_SEEDS:
        w = T.get((s, "off-tanh"))
        if not w:
            continue
        u = [p for p in series(w["recs"], "udisp") if p[0] % 4000 == 0]
        print("  tanh seed %-4d " % s + " ".join("%.2f" % v for _, v in u))

    print()
    from collections import Counter
    print("== 判一汇总 ==")
    for k, v in Counter(verdicts.values()).most_common():
        print("  %-12s %d/5" % (k, v))


if __name__ == "__main__":
    main()
