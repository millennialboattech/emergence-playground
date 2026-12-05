# -*- coding: utf-8 -*-
"""ashu_fine_ruler.py · 阿枢 · 2026-12-05 (工作脚手架, 不入库)

§六十一~§六十五 的招牌话"真·混合 ESS 不动点"全建立在 classify【粗标签熵】纹丝不动上。
但 classify 用阈值带(dev<-0.05/mom>0.05/w[4]>0.08)贴名——w 完全可能在带内【亚阈值蠕行】,
熵看不见。这把"细尺"绕开标签,直接量原始 w:
  · creep(t)=每 500 步窗口内全体 agent 的 mean ||w(t)-w(t-500)||₂  —— w 还在不在动
  · udisp(t) = 单位化 w 的平均两两 L1 —— 信念几何分散度(是否单调收拢)
  · rdisp(t) = 原始(未单位化) w 的平均两两 L1 —— 捕捉幅度漂移
  · ent(t)   = classify 标签熵(对照:它该是平的)
问题:那批"死平"是真冻结(creep→0、udisp 平),还是粗标签掩盖的慢漂(creep 持续>0、udisp 单调降)?
不改任何引擎/他人脚本。晚段(12000→40000)每 500 步采样。
"""
from __future__ import annotations
import os, sys, json, io, math
import multiprocessing as mp

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

K = 6
MODE = "open"
STEPS = 40000
LATE_FROM = 12000
EVERY = 500
PROCS = 7
OUT = "ashu_fine_ruler_res.json"

# (seed, beta, eps, tag) —— §六十四 5 颗死平 + §六十五 2 颗粗eps新锁
JOBS = [
    (13, 2.0, 0.5, "§64死平0.476"),
    (53, 2.0, 0.5, "§64死平0.325"),
    (97, 2.0, 0.5, "§64死平0.673"),
    (383, 2.0, 0.5, "§64死平0.423"),
    (419, 2.0, 0.5, "§64死平0.657"),
    (521, 2.0, 1.0, "§65粗eps锁0.647"),
    (887, 2.0, 1.0, "§65粗eps锁0.325"),
]


def _ent(labels):
    from collections import Counter
    n = len(labels); c = Counter(labels)
    e = 0.0
    for v in c.values():
        p = v / n
        if p > 0:
            e -= p * math.log(p)
    return round(e, 4)


def _mpair_l1(vecs):
    n = len(vecs)
    if n < 2:
        return 0.0
    s = 0.0; cnt = 0
    for i in range(n):
        vi = vecs[i]
        for j in range(i + 1, n):
            vj = vecs[j]
            s += sum(abs(vi[d] - vj[d]) for d in range(len(vi)))
            cnt += 1
    return s / cnt


def _l2(a, b):
    return math.sqrt(sum((a[d] - b[d]) ** 2 for d in range(len(a))))


def ruler(args):
    import ashu_market_crowdpay as M
    seed, beta, eps, tag = args
    w = M.OpenWorld(seed, K=K, mode=MODE, copy_pool=False,
                    cp_enabled=True, cp_beta=beta, cp_eps=eps)
    w.run(LATE_FROM)  # 先沉到 12000
    prev = [list(a.w) for a in w.agents]
    recs = []
    cur = LATE_FROM
    # 记一份 12000 处的基线
    def snap_metrics(creep):
        U = [M._unit_norm(a.w) for a in w.agents]
        raw = [list(a.w) for a in w.agents]
        return {"t": cur, "ent": _ent([M.classify(a.w) for a in w.agents]),
                "udisp": round(_mpair_l1(U), 5), "rdisp": round(_mpair_l1(raw), 5),
                "creep": round(creep, 6)}
    creep0 = 0.0
    recs.append(snap_metrics(creep0))
    while cur < STEPS:
        nxt = min(cur + EVERY, STEPS)
        w.run(nxt - cur); cur = nxt
        now = [list(a.w) for a in w.agents]
        creep = sum(_l2(now[i], prev[i]) for i in range(len(now))) / len(now)
        prev = now
        recs.append(snap_metrics(creep))
    return {"seed": seed, "beta": beta, "eps": eps, "tag": tag, "recs": recs}


def main():
    print("FINE RULER: %d worlds, settle to %d, sample every %d -> %d"
          % (len(JOBS), LATE_FROM, EVERY, STEPS), flush=True)
    with mp.Pool(processes=PROCS) as pool:
        out = pool.map(ruler, JOBS)
    out.sort(key=lambda x: x["seed"])
    for r in out:
        recs = r["recs"]
        # 抽几个时刻
        def at(t):
            return min(recs, key=lambda x: abs(x["t"] - t))
        a, b, c = at(12000), at(25000), at(40000)
        late_creep = [x["creep"] for x in recs if x["t"] >= 20000]
        cmin, cmax = (min(late_creep), max(late_creep)) if late_creep else (0, 0)
        udrop = round(b["udisp"] - a["udisp"], 5)
        # 判定
        frozen = cmax < 1e-4
        creeping = cmin > 1e-3
        verdict = "真冻结(creep<1e-4)" if frozen else ("仍在蠕行(creep>1e-3)" if creeping else "介于两者(微弱残动)")
        print("\nseed=%-4d %s (beta=%g eps=%g)" % (r["seed"], r["tag"], r["beta"], r["eps"]))
        print("  标签熵  ent 12k/25k/40k = %.3f / %.3f / %.3f" % (a["ent"], b["ent"], c["ent"]))
        print("  单位分散 udisp 12k/25k/40k = %.4f / %.4f / %.4f  (Δ12k→25k=%+.5f)"
              % (a["udisp"], b["udisp"], c["udisp"], udrop))
        print("  原始分散 rdisp 12k/25k/40k = %.4f / %.4f / %.4f"
              % (a["rdisp"], b["rdisp"], c["rdisp"]))
        print("  晚段蠕行 creep(‖Δw‖/500步) 20k~40k 区间 = [%.6f, %.6f]" % (cmin, cmax))
        print("  => 判定: %s" % verdict, flush=True)
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print("\nSAVED", OUT, flush=True)


if __name__ == "__main__":
    main()
