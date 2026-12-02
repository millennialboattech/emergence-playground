# -*- coding: utf-8 -*-
# ashu_market_pulse.py — §四十四 的"我没答"小实验：第一代移民变老后，塌不塌？
#
# 问题：§四十四 里整体熵随 λ 抬起来，但全在新人队列、老人恒 0。分不清这是
#   (甲) 真·再多样化（新脑子带来新活法，能守住），还是
#   (乙) 永远有一批"还没被训"的空白新到者在稀释（关闸后他们照样塌回吸引子）。
#
# 做法：给移民闸来一次脉冲——
#   相位A：λ 开着，灌进第一代移民（aid 落在 [N, g1_max) 这批人 = G1）。
#   相位B：λ 关死（=0），不再有新鲜血；让 G1 一路变老，跑足够长的尾。
#   若 G1 变老后熵仍高 → (甲)；若塌回 ~0 → (乙)：世界吸引子照样吞人。
#
# 关键：aid 单调，且关闸后无新到者，所以相位B末尾 aid∈[N,g1_max) 全是"第一代移民且已变老"。
# 只读 ashu_market_immig，不改它、不推库。
import io, math, sys
from collections import defaultdict
import ashu_market_immig as M

DEF = M.DEF
N = DEF["N"]


def _ent(classes):
    tot = len(classes)
    if tot == 0:
        return 0.0, 0
    gg = defaultdict(int)
    for wv in classes:
        gg[M.classify(wv)] += 1
    return -sum((c / tot) * math.log(c / tot) for c in gg.values() if c > 0), len(gg)


def _ent_of_aids(agents, lo, hi):
    cls = [a.w for a in agents if lo <= a.aid < hi]
    return _ent(cls) + (len(cls),)  # (entropy, nclasses, count)


def pulse(seed, K, mode, lam, W, T, copy_pool=True, n_max=400):
    w = M.OpenWorld(seed=seed, K=K, mode=mode, copy_pool=copy_pool,
                    p_immig=lam, n_max=n_max)
    # 相位A：开闸灌第一代
    for _ in range(W):
        w.step()
    g1_max = w.next_aid  # [N, g1_max) = G1
    nG1 = g1_max - N
    entA, ncA, cntA = _ent_of_aids(w.agents, N, g1_max)
    # 相位B：关闸，让 G1 变老
    w.p_immig = 0.0
    for _ in range(T):
        w.step()
    entB, ncB, cntB = _ent_of_aids(w.agents, N, g1_max)  # G1 老了之后
    entAll, ncAll = _ent([a.w for a in w.agents])        # 全场末尾
    entOld, _, _ = _ent_of_aids(w.agents, 0, N)           # 土著老人末尾
    return {
        "seed": seed, "nG1": nG1,
        "G1_entropy_fresh": entA, "G1_classes_fresh": ncA,
        "G1_entropy_aged": entB, "G1_classes_aged": ncB, "G1_count_aged": cntB,
        "all_entropy_end": entAll, "all_classes_end": ncAll,
        "old_entropy_end": entOld,
    }


def run(tag, copy_pool, lam=0.08, W=1500, T=2500, K=6, mode="open", seeds=(42, 43, 7, 11, 5)):
    rows = [pulse(s, K, mode, lam, W, T, copy_pool) for s in seeds]
    avg = lambda key: sum(r[key] for r in rows) / len(rows)
    print("\n[%s] λ=%.2f 开闸%d步 → 关闸%d步  K=%d mode=%s  种子=%s" % (
        tag, lam, W, T, K, mode, list(seeds)))
    print("  第一代移民人数 G1 = %.1f（5种子均值）" % avg("nG1"))
    print("  G1 熵：刚进完(新鲜) = %.3f   →   变老后 = %.3f   类数 %.2f→%.2f" % (
        avg("G1_entropy_fresh"), avg("G1_entropy_aged"),
        avg("G1_classes_fresh"), avg("G1_classes_aged")))
    print("  对照（同关闸尾）：土著老人熵 = %.3f   全场熵 = %.3f" % (
        avg("old_entropy_end"), avg("all_entropy_end")))
    drop = avg("G1_entropy_fresh") - avg("G1_entropy_aged")
    verdict = ("塌回吸引子（乙=稀释）" if avg("G1_entropy_aged") < 0.15
               else "守住了（甲=真再多样化）" if avg("G1_entropy_aged") > 0.3
               else "半塌（部分同化）")
    print("  → 判定：第一代移民变老后 %s（熵降 %.3f）" % (verdict, drop))
    return rows


def main():
    print("=" * 100)
    print("小实验 · 第一代移民变老后塌不塌（脉冲式移民：开一段闸再关死）")
    print("=" * 100)
    # 主对照：开模仿 / 关模仿 各测一次
    run("开模仿", copy_pool=True)
    run("关模仿", copy_pool=False)
    # 稳健性：更长的关闸尾（给足时间让吸引子吞人）
    run("开模仿·长尾", copy_pool=True, T=4000)
    run("关模仿·长尾", copy_pool=False, T=4000)


if __name__ == "__main__":
    main()
