# -*- coding: utf-8 -*-
"""ashu_assort_lab.py · 阿枢 · 2026-12-03  —  §六十 择邻而抄·模仿拓扑刀 测试台

§五十九 败因：塌，是因为"所有人都去抄全局最富那三个"。这一刀只改【模仿连线】：
择邻而抄——只抄"信念已相近(单位L1<eps)且比自己富"的同侪；信念孤岛不抄、保住活法。
要验：崩溃是不是"全局连线"的伪象？把连线改局部同质，多种活法能否各自成 lineage。

======================================================================
预登记判据（跑前说死，不改口）：
  G0 off 路径逐字节等价：assort_enabled=False 的模块，同种子同步数 signature() ==
     ashu_market_open.py == niche/generator 关。不等→有 bug，停。
  P1 抬熵+真家族：deep(4000, mode=open, K=6) 稳态 标签熵>0.30 占比 ≥0.5 且 家族(标签≥3人)≥2 占比 ≥0.5。
  P2 长程稳定(新不动点)：assort 连续 ON 拖到 12000，标签熵不单调下滑——
     (熵@12000 ≥ 熵@4000 − 0.10) 的种子占比 ≥0.5，且末段仍 >0.30。
     —— 若稳定，说明"多种活法"成了这套连线下的固定点，不是被外力顶住的瞬时。
  P3 分家质量(真聚成簇·非散)：把 agent 按"单位L1<eps"连成簇，簇中 size≥3 的簇数 ≥2
     (即不是"1 大簇"塌、也不是"60 个独苗"散)。
  C1 对照·无模仿天花板：copy_pool=False(纯学习)的熵——assort 若只是退化成"不抄"，
     其熵/分家质量应与该天花板相当，届时须诚实标注"择邻≈关模仿"这一可能性。
  R1 撤回全局：ON 到 4000 成型后，把 assort 关掉(=恢复全局择富)拖到 12000——
     若熵塌回 0 → 证明"分家"确由【连线拓扑】决定(改法则=改吸引子)，非脚手架残留。

  总判定：宣称"改连线破/换吸引子"需 G0 且 P1 且 P2 且 P3。P2 若塌(熵仍往下) → 只是又被冲散。
  红线：消遣沙盘，不判生命/意识，不外推真实市场/宇宙。
======================================================================
"""
from __future__ import annotations
import sys
for _sn in ("stdout", "stderr"):
    _st = getattr(sys, _sn, None)
    if _st is not None:
        try:
            _st.reconfigure(encoding="utf-8")
        except Exception:
            pass
import os, io, sys, json, math, argparse
from collections import Counter

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

def unit_norm(w):
    nn = math.sqrt(sum(x * x for x in w)) + 1e-12
    return [x / nn for x in w]
def unit_l1(a, b):
    return sum(abs(a[i] - b[i]) for i in range(len(a)))
def label_entropy(labels):
    c = Counter(labels); n = len(labels)
    if not n:
        return 0.0
    H = 0.0
    for v in c.values():
        p = v / n
        if p > 0:
            H -= p * math.log(p)
    return H
def dir_disp(ws):
    us = [unit_norm(w) for w in ws]; m = len(us)
    if m < 2:
        return 0.0
    s = 0.0; cnt = 0
    for i in range(m):
        for j in range(i + 1, m):
            s += unit_l1(us[i], us[j]); cnt += 1
    return s / cnt
def clusters(ws, eps):
    """按 单位L1<eps 连边，返回连通块 size 列表(降序)。"""
    us = [unit_norm(w) for w in ws]; m = len(us)
    par = list(range(m))
    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]; x = par[x]
        return x
    for i in range(m):
        for j in range(i + 1, m):
            if unit_l1(us[i], us[j]) < eps:
                ri, rj = find(i), find(j)
                if ri != rj:
                    par[ri] = rj
    sz = Counter(find(i) for i in range(m))
    return sorted(sz.values(), reverse=True)
def occ_top(w):
    hv = [sum(abs(a.shares[k]) * w.p[k] for a in w.agents) for k in range(w.K)]
    tot = sum(hv)
    return (max(hv) / tot) if tot > 1e-12 else 1.0
def gini(vals):
    v = sorted(vals); n = len(v)
    if not n:
        return 0.0
    tot = sum(v)
    if tot <= 1e-12:
        return 0.0
    cum = sum((i + 1) * x for i, x in enumerate(v))
    return (2.0 * cum) / (n * tot) - (n + 1.0) / n
def metrics(w, mod, eps):
    ws = [a.w for a in w.agents]
    labels = [mod.classify(a.w) for a in w.agents]
    cl = clusters(ws, eps)
    return {"ent": label_entropy(labels),
            "fams": sum(1 for _, c in Counter(labels).items() if c >= 3),
            "disp": dir_disp(ws),
            "bigcl": sum(1 for s in cl if s >= 3),
            "cltop": cl[0] if cl else 0,
            "occ": occ_top(w),
            "gini": gini([a.equity(w.p) for a in w.agents])}

_MODS = {}
def _getmod(which):
    if which not in _MODS:
        if which == "open":
            import ashu_market_open as m
        elif which == "assort":
            import ashu_market_assort as m
        elif which == "niche":
            import ashu_market_niche as m
        elif which == "gen":
            import ashu_market_generator as m
        else:
            raise ValueError(which)
        _MODS[which] = m
    return _MODS[which]

def _mk(seed, K, mode, eps, enabled=True, copy_pool=True):
    m = _getmod("assort")
    return m.OpenWorld(seed, K=K, mode=mode, copy_pool=copy_pool,
                       assort_enabled=enabled, assort_eps=eps)

def gate_regress(seeds, steps, modes):
    mo = _getmod("open"); ma = _getmod("assort"); mn = _getmod("niche")
    bad = tot = 0
    for mode in modes:
        for sd in seeds:
            for K in (3, 6):
                wa = mo.OpenWorld(sd, K=K, mode=mode); wa.run(steps)
                wb = ma.OpenWorld(sd, K=K, mode=mode, assort_enabled=False); wb.run(steps)
                wc = mn.OpenWorld(sd, K=K, mode=mode, niche_enabled=False); wc.run(steps)
                tot += 1
                if not (wa.signature() == wb.signature() == wc.signature()):
                    bad += 1
                    print("  [G0-FAIL] mode=%s seed=%s K=%s" % (mode, sd, K))
    print("== G0 off路径字节等价: %d/%d 通过, 失败 %d ==" % (tot - bad, tot, bad))
    return bad == 0

def deep_one(args):
    sd, K, mode, eps, steps = args
    m = _getmod("assort")
    w = _mk(sd, K, mode, eps, enabled=True)
    traj = []; cur = 0
    while cur < steps:
        nxt = min(cur + 500, steps); w.run(nxt - cur); cur = nxt
        traj.append(round(metrics(w, m, eps)["ent"], 4))
    mm = metrics(w, m, eps)
    return {"seed": sd, "eps": eps, "traj": traj,
            **{k: round(v, 4) if isinstance(v, float) else v for k, v in mm.items()}}

def long_one(args):
    sd, K, mode, eps, steps = args
    m = _getmod("assort")
    w = _mk(sd, K, mode, eps, enabled=True)
    traj = []; cur = 0
    while cur < steps:
        nxt = min(cur + 1000, steps); w.run(nxt - cur); cur = nxt
        traj.append(round(metrics(w, m, eps)["ent"], 4))
    return {"seed": sd, "ent": traj}

def revert_one(args):
    sd, K, mode, eps, warm, hor = args
    m = _getmod("assort")
    w = _mk(sd, K, mode, eps, enabled=True); w.run(warm)
    warm_ent = round(metrics(w, m, eps)["ent"], 4)
    snap = w.to_json()
    w2 = m.OpenWorld.from_json(snap)
    w2.assort_enabled = False            # 撤回全局择富
    traj = []; cur = 0
    for h in hor:
        w2.run(h - cur); cur = h
        traj.append(round(metrics(w2, m, eps)["ent"], 4))
    return {"seed": sd, "warm_ent": warm_ent, "ent": traj}

def nocopy_one(args):
    sd, K, mode, eps, steps = args
    m = _getmod("assort")
    w = _mk(sd, K, mode, eps, enabled=False, copy_pool=False)  # 纯学习无模仿
    w.run(steps)
    mm = metrics(w, m, eps)
    return {"seed": sd, **{k: round(v, 4) if isinstance(v, float) else v for k, v in mm.items()}}

def _pool_map(fn, jobs, procs):
    from multiprocessing import Pool
    with Pool(processes=procs) as pool:
        return pool.map(fn, jobs)

def _summarize(title, res, eps):
    n = len(res)
    ent_up = sum(1 for x in res if x["ent"] > 0.30) / n
    fam2 = sum(1 for x in res if x["fams"] >= 2) / n
    big2 = sum(1 for x in res if x["bigcl"] >= 2) / n
    med = lambda f: round(sorted(x[f] for x in res)[n // 2], 4)
    print("== %s (n=%d) ==" % (title, n))
    print("  P1 抬熵>0.30=%.2f  家族>=2=%.2f" % (ent_up, fam2))
    print("  P3 大簇(>=3人)数>=2=%.2f" % big2)
    print("  中位 ent=%s fams=%s disp=%s bigcl=%s occ=%s gini=%s"
          % (med("ent"), med("fams"), med("disp"), med("bigcl"), med("occ"), med("gini")))
    return res

def cmd_gate(a):
    ok = gate_regress([int(s) for s in a.seeds.split(",")], a.steps, a.modes.split(","))
    print("GATE_RESULT", "PASS" if ok else "FAIL")

def cmd_screen(a):
    seeds = [int(s) for s in a.seeds.split(",")]; jobs = []
    for eps in a.epss.split(","):
        for sd in seeds:
            jobs.append((sd, a.K, a.mode, float(eps), a.steps))
    res = _pool_map(deep_one, jobs, a.procs)
    by = {}
    for r in res:
        by.setdefault(r["eps"], []).append(r)
    for eps in sorted(by):
        _summarize("SCREEN eps=%g mode=%s K=%d steps=%d" % (eps, a.mode, a.K, a.steps), by[eps], eps)
        for x in by[eps]:
            print("    seed=%-4s ent=%.3f fams=%d bigcl=%d disp=%.3f occ=%.3f traj=%s"
                  % (x["seed"], x["ent"], x["fams"], x["bigcl"], x["disp"], x["occ"], x["traj"]))
    with io.open(a.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False)

def cmd_long(a):
    seeds = [int(s) for s in a.seeds.split(",")]
    res = _pool_map(long_one, [(sd, a.K, a.mode, a.eps, a.steps) for sd in seeds], a.procs)
    def stab(x):
        return x["ent"][-1] >= x["ent"][len(x["ent"]) // 2] - 0.10 and x["ent"][-1] > 0.30
    n = len(res)
    print("== P2 长程稳定 assort ON 拖到 %d  eps=%g ==" % (a.steps, a.eps))
    print("  稳定占比 = %.2f (>=0.5 才算新不动点)" % (sum(1 for x in res if stab(x)) / n))
    for x in res:
        print("    seed=%-4s ent@1k..=%s stable=%s" % (x["seed"], x["ent"], stab(x)))
    with io.open(a.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False)

def cmd_revert(a):
    seeds = [int(s) for s in a.seeds.split(",")]
    hor = [int(s) for s in a.horizons.split(",")]
    res = _pool_map(revert_one, [(sd, a.K, a.mode, a.eps, a.warm, hor) for sd in seeds], a.procs)
    n = len(res)
    collapsed = sum(1 for x in res if x["ent"][-1] < 0.15) / n
    print("== R1 撤回全局择富 (ON@4000→OFF→%d)  eps=%g ==" % (hor[-1], a.eps))
    print("  撤后塌回(<0.15) 占比 = %.2f  (若≈1 → 分家确由连线拓扑决定)" % collapsed)
    for x in res:
        print("    seed=%-4s warm_ent=%.3f ent@%s = %s" % (x["seed"], x["warm_ent"], hor, x["ent"]))
    with io.open(a.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False)

def cmd_nocopy(a):
    seeds = [int(s) for s in a.seeds.split(",")]
    res = _pool_map(nocopy_one, [(sd, a.K, a.mode, a.eps, a.steps) for sd in seeds], a.procs)
    _summarize("C1 无模仿天花板 copy_pool=False mode=open K=%d steps=%d" % (a.K, a.steps), res, a.eps)
    with io.open(a.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False)

DEEP = "7,13,31,53,97,101,151,202,277,313,383,419,499,521,613,887"

def build():
    p = argparse.ArgumentParser(); sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gate"); g.add_argument("--seeds", default="1,2,3,5,8")
    g.add_argument("--steps", type=int, default=300); g.add_argument("--modes", default="open,blank")
    g.set_defaults(fn=cmd_gate)
    s = sub.add_parser("screen"); s.add_argument("--seeds", default="7,13,31,53,97,101,151,202")
    s.add_argument("--K", type=int, default=6); s.add_argument("--mode", default="open")
    s.add_argument("--steps", type=int, default=4000); s.add_argument("--epss", default="0.15,0.3,0.5,0.8")
    s.add_argument("--procs", type=int, default=12); s.add_argument("--out", default="assort_screen_res.json")
    s.set_defaults(fn=cmd_screen)
    l = sub.add_parser("long"); l.add_argument("--seeds", default=DEEP); l.add_argument("--K", type=int, default=6)
    l.add_argument("--mode", default="open"); l.add_argument("--eps", type=float, default=0.3)
    l.add_argument("--steps", type=int, default=12000); l.add_argument("--procs", type=int, default=12)
    l.add_argument("--out", default="assort_long_res.json"); l.set_defaults(fn=cmd_long)
    r = sub.add_parser("revert"); r.add_argument("--seeds", default=DEEP); r.add_argument("--K", type=int, default=6)
    r.add_argument("--mode", default="open"); r.add_argument("--eps", type=float, default=0.3)
    r.add_argument("--warm", type=int, default=4000); r.add_argument("--horizons", default="2000,4000,8000,12000")
    r.add_argument("--procs", type=int, default=12); r.add_argument("--out", default="assort_revert_res.json")
    r.set_defaults(fn=cmd_revert)
    c = sub.add_parser("nocopy"); c.add_argument("--seeds", default=DEEP); c.add_argument("--K", type=int, default=6)
    c.add_argument("--mode", default="open"); c.add_argument("--eps", type=float, default=0.3)
    c.add_argument("--steps", type=int, default=4000); c.add_argument("--procs", type=int, default=12)
    c.add_argument("--out", default="assort_nocopy_res.json"); c.set_defaults(fn=cmd_nocopy)
    return p

if __name__ == "__main__":
    ap = build().parse_args(); ap.fn(ap)
