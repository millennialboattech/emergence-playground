# -*- coding: utf-8 -*-
# _ashu_sweetspot_analyze.py · 阿枢 · 2026-12-08 (工作脚手架)
#
# 读 ashu_sweetspot_res.json，把 60 世界(3 seed × 5 beta × 4 eps)
# 压成一张 (beta,eps) 相图 + 每 seed 的轨迹表。
#
# 判据(在 ashu_sweetspot.py 头里预注册过,这里只做落定):
#   H_shape            : 相图上"高多样"团不是单一 β/ε 定值,而是住在某条带里。
#   H_coarse_vs_fine   : 粗尺 (raw label ent@40k) 与细尺 (udisp/ddir/fams@40k)
#                        会把同一批格子判成不同堆 -> §74"三堆同类"在相图尺度成立。
#   H_collapse         : 高 β/低 ε 角 (强 crowd-pay + 弱阈值) 会塌向 fams=1
#                        (信念吸引子),而不是"守多样"。
#
# 只 open / K=6 / copy_pool=False;不判生命/意识、绝不外推真实市场/宇宙;消遣沙盘。

from __future__ import annotations
import json, io, os, math

D = os.path.dirname(os.path.abspath(__file__))
buf = json.load(io.open(os.path.join(D, "ashu_sweetspot_res.json"), encoding="utf-8"))

SEEDS = [13, 31, 521]
BETAS = [0.5, 1.0, 2.0, 3.0, 4.0]
EPSS  = [0.25, 0.5, 1.0, 2.0]

TS_SHOW = (5000, 12000, 20000, 30000, 40000)


def find(seed, beta, eps):
    for r in buf:
        if r["seed"] == seed and abs(r["beta"] - beta) < 1e-9 and abs(r["eps"] - eps) < 1e-9:
            return r
    return None


def series(recs, key):
    return {x["t"]: x[key] for x in recs}


def at(sv, *ts):
    return [sv.get(t, None) for t in ts]


def last(recs, key, t=40000):
    for x in recs:
        if x["t"] == t:
            return x[key]
    return None


def fmt(v, prec=3):
    if v is None:
        return "  --  "
    if isinstance(v, float):
        return ("%" + "." + str(prec) + "f") % v
    return str(v)


def print_traj_table(seed):
    print("\n=== seed %d · 每 (β,ε) 的 ent/fams/udisp/ddir/dnorm@40000 ===" % seed)
    print("  β    ε    ent@40k fams@40k udisp@40k rdisp@40k  mn@40k  dnorm_l  ddir_l  ent@{5k,12k,20k,30k,40k}")
    for b in BETAS:
        for e in EPSS:
            r = find(seed, b, e)
            if r is None:
                continue
            recs = r["recs"]
            ent = series(recs, "ent"); fams = series(recs, "fams")
            ud = series(recs, "udisp"); rd = series(recs, "rdisp")
            mn = series(recs, "meannorm")
            dn = series(recs, "dnorm"); dd = series(recs, "ddir")
            # late means over t >= 20000
            dn_late = [v for t, v in dn.items() if t >= 20000]
            dd_late = [v for t, v in dd.items() if t >= 20000]
            dnl = round(sum(dn_late) / len(dn_late), 3) if dn_late else 0
            ddl = round(sum(dd_late) / len(dd_late), 5) if dd_late else 0
            evo = ",".join(fmt(ent.get(t), 3) for t in TS_SHOW)
            print("  %-4.1f %-4.2f  %-6s  %-5s   %-7s   %-8s  %-7s  %-7s  %-8s   [%s]"
                  % (b, e,
                     fmt(ent.get(40000), 3), fmt(fams.get(40000), 0),
                     fmt(ud.get(40000), 3), fmt(rd.get(40000), 1),
                     fmt(mn.get(40000), 1),
                     fmt(dnl, 2), fmt(ddl, 5), evo))


def phase_grid(seed, metric, prec=3):
    """一张 β×ε 网格,填 metric@40k。metric in ('ent','fams','udisp','ddir','dnorm','rdisp','meannorm')"""
    print("\n[seed %d] 相图 · %s @ 40000 (行=β, 列=ε)" % (seed, metric))
    hdr = "   β\\ε  " + "".join("%-8s" % ("%.2f" % e) for e in EPSS)
    print(hdr)
    for b in BETAS:
        row = "  %-4.1f " % b
        for e in EPSS:
            r = find(seed, b, e)
            if r is None:
                row += "%-8s" % "--"
            else:
                v = last(r["recs"], metric)
                row += "%-8s" % fmt(v, prec)
        print(row)


def coarse_vs_fine():
    """H_coarse_vs_fine:粗尺 ent vs 细尺 udisp/fams 是否分歧。"""
    print("\n=== 粗尺 vs 细尺 分裂诊断 (H_coarse_vs_fine) ===")
    print("  对每颗 seed,取 ent@40k 与 udisp@40k 分别排序,数名次不一致的对数 (Kendall τ 简化)")
    for seed in SEEDS:
        pairs = []
        for b in BETAS:
            for e in EPSS:
                r = find(seed, b, e)
                if r is None:
                    continue
                ent = last(r["recs"], "ent")
                ud = last(r["recs"], "udisp")
                dd = last(r["recs"], "ddir")
                fam = last(r["recs"], "fams")
                if ent is None or ud is None:
                    continue
                pairs.append((b, e, ent, ud, fam, dd))
        n = len(pairs)
        # 名次分歧:按 ent 排 vs 按 udisp 排,同格名次差
        by_ent = sorted(range(n), key=lambda i: -pairs[i][2])
        by_ud = sorted(range(n), key=lambda i: -pairs[i][3])
        rank_e = {i: k for k, i in enumerate(by_ent)}
        rank_u = {i: k for k, i in enumerate(by_ud)}
        dsum = sum(abs(rank_e[i] - rank_u[i]) for i in range(n))
        # Spearman-style: 平均秩差
        mean_d = dsum / n if n else 0
        # 找 4 对最"粗高细低"和 4 对"粗低细高"的错位
        gaps = [(rank_u[i] - rank_e[i], pairs[i]) for i in range(n)]
        gaps.sort()
        coarse_high_fine_low = [g for g in gaps if g[0] < 0][:4]  # 粗尺名次比细尺靠前
        coarse_low_fine_high = [g for g in gaps if g[0] > 0][-4:]
        print("  seed%-4d  n=%d  平均秩差=%.2f" % (seed, n, mean_d))
        print("     粗高细低 (raw ent 排前但 udisp 排后,§74 类【假多样】候选):")
        for gap, p in coarse_high_fine_low:
            b, e, ent, ud, fam, dd = p
            print("        β=%.1f ε=%.2f  ent=%.3f  udisp=%.3f  fams=%d  ddir=%.5f"
                  % (b, e, ent, ud, fam, dd))
        print("     粗低细高 (raw ent 排后但 udisp 排前,§74 类【被掩盖的方向活】候选):")
        for gap, p in coarse_low_fine_high:
            b, e, ent, ud, fam, dd = p
            print("        β=%.1f ε=%.2f  ent=%.3f  udisp=%.3f  fams=%d  ddir=%.5f"
                  % (b, e, ent, ud, fam, dd))


def h_collapse():
    """H_collapse:高 β/低 ε 角是否 fams=1 塌。"""
    print("\n=== 塌缩角 (H_collapse):高 β (3.0,4.0) × 低 ε (0.25,0.5) 处 fams@40k ===")
    for seed in SEEDS:
        for b in (3.0, 4.0):
            for e in (0.25, 0.5):
                r = find(seed, b, e)
                if r is None:
                    continue
                fam = last(r["recs"], "fams")
                ent = last(r["recs"], "ent")
                ud = last(r["recs"], "udisp")
                mn = last(r["recs"], "meannorm")
                tag = "COLLAPSE" if (fam is not None and fam <= 1) else ""
                print("  seed%-4d β=%.1f ε=%.2f  fams=%s  ent=%s  udisp=%s  mean‖w‖=%s  %s"
                      % (seed, b, e, fam, fmt(ent), fmt(ud), fmt(mn, 1), tag))


def anchor_check():
    """锈校 (β=2.0, ε=0.5) 三点复现 §六十四:
       seed13@12000/20000/40000 = 0.476/0.476/0.476 (死平代表)
       seed31@12000/20000/40000 = 0.580/0.500/0.476 (振荡代表)
       seed521@12000/20000/40000 = 0.325/0.199/0.245 (慢漂代表)
    """
    ANCHOR = {13: {12000: 0.476, 20000: 0.476, 40000: 0.476},
              31: {12000: 0.580, 20000: 0.500, 40000: 0.476},
              521: {12000: 0.325, 20000: 0.199, 40000: 0.245}}
    print("\n=== ANCHOR CHECK (β=2.0, ε=0.5 off 单臂) ===")
    for sd, pts in ANCHOR.items():
        r = find(sd, 2.0, 0.5)
        if r is None:
            print("  seed%-4d 缺失" % sd); continue
        ents = series(r["recs"], "ent")
        for t, want in pts.items():
            got = ents.get(t, None)
            if got is None:
                print("  seed%-4d t=%-6d §64=%.3f  本次=NO SNAP" % (sd, t, want))
                continue
            flag = "OK" if abs(got - want) <= 0.001 else "MISMATCH"
            print("  seed%-4d t=%-6d §64=%.3f  本次=%.4f  %s" % (sd, t, want, got, flag))


def main():
    print("# SWEETSPOT 相图分析 · 60 世界 = 3 seeds × 5 β × 4 ε · open/K=6/no_copy_pool")
    print("# 记号:ent=raw label 熵(粗尺),fams=distinct labels,udisp=信念方向均对 L1(细尺),")
    print("#       rdisp=raw w 均对 L1(含幅值),meannorm=mean ‖w‖,")
    print("#       dnorm=每步 |Δ‖w‖| 均值,ddir=每步 unit(w) L2 距离均值")

    anchor_check()
    h_collapse()
    coarse_vs_fine()

    for sd in SEEDS:
        print_traj_table(sd)

    # 相图网格 (5 metric × 3 seed)
    for sd in SEEDS:
        for metric, prec in [("ent", 3), ("fams", 0), ("udisp", 3),
                             ("ddir", 5), ("dnorm", 2), ("meannorm", 1)]:
            phase_grid(sd, metric, prec)


if __name__ == "__main__":
    main()
