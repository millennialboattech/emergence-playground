# -*- coding: utf-8 -*-
# 分析 ashu_scale_lock_osc_res.json：把 off/pin3/pin1 三臂的 ent/udisp/dnorm/ddir 轨迹
# 压成"振不振 / 动不动方向 / 谁在动"几个可读量，用于 adjudicate H_amp/H_cycle/H_mask。
import json, io, os

D = os.path.dirname(os.path.abspath(__file__))
buf = json.load(io.open(os.path.join(D, "ashu_scale_lock_osc_res.json"), encoding="utf-8"))

def series(recs, key):
    return {r["t"]: r[key] for r in recs}

def swing(vals, t0=12000, t1=40000):
    vs = [v for t, v in vals.items() if t0 <= t <= t1]
    return (max(vs) - min(vs)) if vs else 0.0

def at(vals, *ts):
    return [round(vals.get(t, float('nan')), 4) for t in ts]

TS = (12000, 16000, 20000, 26000, 32000, 40000)
print("seed arm    ent@12/16/20/26/32/40k                          entSwing  udisp@12..40k(Δ)              udispSwing dnorm_late ddir_early ddir_late")
for sd in (31, 313):
    for arm in ("off", "pin3", "pin1"):
        r = [x for x in buf if x["seed"] == sd and x["arm"] == arm][0]
        recs = r["recs"]
        ent = series(recs, "ent")
        ud  = series(recs, "udisp")
        dn  = series(recs, "dnorm")
        dd  = series(recs, "ddir")
        mn  = series(recs, "meannorm")
        # late dnorm/ddir = 20000..40000 平均；early = 12000..13500
        dn_late = [v for t, v in dn.items() if t >= 20000]
        dd_early = [v for t, v in dd.items() if 12000 < t <= 13500]
        dd_late = [v for t, v in dd.items() if t >= 20000]
        def mean(x): return round(sum(x)/len(x), 5) if x else 0.0
        du = ud[40000] - ud[12000]
        print("%-4d %-5s %-52s %6.3f  [%s Δ%+.3f]  %7.3f    %8.2f  %8.3f  %8.3f"
              % (sd, arm, str(at(ent, *TS)), swing(ent),
                 str(at(ud, *TS)), du, swing(ud),
                 mean(dn_late), mean(dd_early), mean(dd_late)))
    print()

# meannorm 轨迹(off 该一路涨、pin 应≈S)
print("=== meannorm @12/20/40k (off 涨=饱和; pin≈S=尺度被摁住) ===")
for sd in (31, 313):
    for arm in ("off", "pin3", "pin1"):
        r = [x for x in buf if x["seed"] == sd and x["arm"] == arm][0]
        mn = series(r["recs"], "meannorm")
        print("  seed%-4d %-5s %s" % (sd, arm, at(mn, 12000, 20000, 40000)))
