# -*- coding: utf-8 -*-
"""ashu_crowdpay_lab.py · 阿枢 · 2026-12-03  —  §六十一 拥挤折价·负频率依赖回报刀 测试台

§六十 的 C1 把靶心钉死：连谁也不抄(copy_pool=False)，60 颗脑子照样塌成同一种活法。
=> 吸引子不在"模仿"这条通道，在"学习"本身；根因是【我造的世界只有单一最优解】——
   mode=open 里"买跌"占优，多样性在这个世界不划算，学习自己就把它磨平。

这一刀不碰"抄"，只改【世界的报酬曲面】：让"活得像别人"变贵(负频率依赖)。
   r_k_eff = r_k - cp_beta * crowd_frac * max(0, r_k)
   crowd_frac = (# 单位w的L1<cp_eps 的同伴) / N
直觉：当所有人都收敛到同一种活法，crowd_frac→1、占优策略的回报被自己人套利到 0，
于是任何【偏离】都能吃到未被稀释的回报 → 学习自己把脑子推开 → 多种活法并存(mixed ESS)。
这是"负"频率依赖，与 §五十九 的"正"频率(越契合越赚→加深井)方向相反。

======================================================================
预登记判据（跑前说死，不改口）：
  G0 off 路径逐字节等价：cp_enabled=False 的模块，同种子同步数 signature() ==
     ashu_market_open.py == niche_off == assort_off。不等→有 bug，停。
  C1 纯学习无折价天花板：copy_pool=False + cp_enabled=False —— §六十 已测=熵0，本台复现作对照底线。
  P1 报酬曲面自撑多样性【本刀主判据】：copy_pool=False + cp_enabled=True，
     deep(4000, mode=open, K=6) 稳态 标签熵>0.30 占比 ≥0.5 且 家族(标签≥3人)≥2 占比 ≥0.5
     ——即【纯学习 + 拥挤折价】就能把熵从 C1 的 0 抬起来。抬不起 → 报酬曲面这一刀砍空。
  P2 长程稳定(新不动点)：cp ON、copy OFF 拖到 12000，标签熵不单调下滑
     (熵@12000 ≥ 熵@4000 − 0.10) 的种子占比 ≥0.5，且末段仍 >0.30。
  P3 分家质量(真聚成簇·非散)：按 单位L1<cp_eps 连簇，size≥3 的簇数 ≥2 占比 ≥0.5
     (不是"1 大簇"塌、也不是"60 独苗"散)。
  A1 模仿放大器回归：若 P1 有抬升，再把 copy_pool=True 开回去——
     看"择最富抄"是否把新长的多峰又冲回单峰(熵回落)。这验 §六十 那句"模仿只是放大器"。
  R1 撤回折价：cp ON 到 4000 成型后关掉(cp_enabled=False，恢复单最优世界)拖到 12000——
     若熵塌回 0 → 证明"分家"确由【报酬曲面】决定(改曲面=改吸引子)，非脚手架残留。

  总判定：宣称"改报酬曲面破吸引子/长出 mixed ESS"需 G0 且 P1 且 P2 且 P3。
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
import os, io, json, math, argparse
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
        elif which == "cp":
            import ashu_market_crowdpay as m
        elif which == "assort":
            import ashu_market_assort as m
        elif which == "niche":
            import ashu_market_niche as m
        else:
            raise ValueError(which)
        _MODS[which] = m
    return _MODS[which]

def _mk(seed, K, mode, beta, eps, enabled=True, copy_pool=False):
    m = _getmod("cp")
    return m.OpenWorld(seed, K=K, mode=mode, copy_pool=copy_pool,
                       cp_enabled=enabled, cp_beta=beta, cp_eps=eps)

def gate_regress(seeds, steps, modes):
    mo = _getmod("open"); mc = _getmod("cp"); ma = _getmod("assort"); mn = _getmod("niche")
    bad = tot = 0
    for mode in modes:
        for sd in seeds:
            for K in (3, 6):
                wa = mo.OpenWorld(sd, K=K, mode=mode); wa.run(steps)
                wb = mc.OpenWorld(sd, K=K, mode=mode, cp_enabled=False); wb.run(steps)
                wc = ma.OpenWorld(sd, K=K, mode=mode, assort_enabled=False); wc.run(steps)
                wd = mn.OpenWorld(sd, K=K, mode=mode, niche_enabled=False); wd.run(steps)
                tot += 1
                if not (wa.signature() == wb.signature() == wc.signature() == wd.signature()):
                    bad += 1
                    print("  [G0-FAIL] mode=%s seed=%s K=%s" % (mode, sd, K))
    print("== G0 off路径字节等价(4路): %d/%d 通过, 失败 %d ==" % (tot - bad, tot, bad))
    return bad == 0

def cp_one(args):
    """通用：跑一条 cp 轨迹(copy_pool 由 args 指定)。"""
    sd, K, mode, beta, eps, steps, copy_pool = args
    m = _getmod("cp")
    w = _mk(sd, K, mode, beta, eps, enabled=True, copy_pool=copy_pool)
    traj = []; cur = 0
    while cur < steps:
        nxt = min(cur + 500, steps); w.run(nxt - cur); cur = nxt
        traj.append(round(metrics(w, m, eps)["ent"], 4))
    mm = metrics(w, m, eps)
    return {"seed": sd, "beta": beta, "eps": eps, "copy": copy_pool, "traj": traj,
            **{k: round(v, 4) if isinstance(v, float) else v for k, v in mm.items()}}

def baseline_one(args):
    """C1：copy_pool=False + cp_enabled=False 纯学习无折价(=§六十 底线, 应熵0)。"""
    sd, K, mode, eps, steps = args
    m = _getmod("cp")
    w = _mk(sd, K, mode, 0.5, eps, enabled=False, copy_pool=False)
    w.run(steps)
    mm = metrics(w, m, eps)
    return {"seed": sd, **{k: round(v, 4) if isinstance(v, float) else v for k, v in mm.items()}}

def revert_one(args):
    sd, K, mode, beta, eps, warm, hor = args
    m = _getmod("cp")
    w = _mk(sd, K, mode, beta, eps, enabled=True, copy_pool=False); w.run(warm)
    warm_ent = round(metrics(w, m, eps)["ent"], 4)
    snap = w.to_json()
    w2 = m.OpenWorld.from_json(snap)
    w2.cp_enabled = False            # 撤回折价 → 恢复单最优世界
    traj = []; cur = 0
    for h in hor:
        w2.run(h - cur); cur = h
        traj.append(round(metrics(w2, m, eps)["ent"], 4))
    return {"seed": sd, "warm_ent": warm_ent, "ent": traj}

def _pool_map(fn, jobs, procs):
    from multiprocessing import Pool
    with Pool(processes=procs) as pool:
        return pool.map(fn, jobs)

def _summarize(title, res):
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

def cmd_gate(a):
    ok = gate_regress([int(s) for s in a.seeds.split(",")], a.steps, a.modes.split(","))
    print("GATE_RESULT", "PASS" if ok else "FAIL")

def cmd_baseline(a):
    seeds = [int(s) for s in a.seeds.split(",")]
    res = _pool_map(baseline_one, [(sd, a.K, a.mode, a.eps, a.steps) for sd in seeds], a.procs)
    _summarize("C1 纯学习无折价天花板 copy_pool=False cp_off mode=open K=%d steps=%d" % (a.K, a.steps), res)
    with io.open(a.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False)

def cmd_nocopy_screen(a):
    """本刀主战场：copy_pool=False + cp_enabled=True，扫 cp_beta × cp_eps。"""
    seeds = [int(s) for s in a.seeds.split(",")]; jobs = []
    for beta in a.betas.split(","):
        for eps in a.epss.split(","):
            for sd in seeds:
                jobs.append((sd, a.K, a.mode, float(beta), float(eps), a.steps, False))
    res = _pool_map(cp_one, jobs, a.procs)
    by = {}
    for r in res:
        by.setdefault((r["beta"], r["eps"]), []).append(r)
    for (beta, eps) in sorted(by):
        _summarize("NO-COPY cp_beta=%g cp_eps=%g mode=%s K=%d steps=%d"
                   % (beta, eps, a.mode, a.K, a.steps), by[(beta, eps)])
        for x in by[(beta, eps)]:
            print("    seed=%-4s ent=%.3f fams=%d bigcl=%d disp=%.3f occ=%.3f traj=%s"
                  % (x["seed"], x["ent"], x["fams"], x["bigcl"], x["disp"], x["occ"], x["traj"]))
    with io.open(a.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False)

def cmd_copy_screen(a):
    """A1：把模仿开回去(copy_pool=True)，看是否冲回单峰。"""
    seeds = [int(s) for s in a.seeds.split(",")]; jobs = []
    for beta in a.betas.split(","):
        for eps in a.epss.split(","):
            for sd in seeds:
                jobs.append((sd, a.K, a.mode, float(beta), float(eps), a.steps, True))
    res = _pool_map(cp_one, jobs, a.procs)
    by = {}
    for r in res:
        by.setdefault((r["beta"], r["eps"]), []).append(r)
    for (beta, eps) in sorted(by):
        _summarize("WITH-COPY cp_beta=%g cp_eps=%g mode=%s K=%d steps=%d"
                   % (beta, eps, a.mode, a.K, a.steps), by[(beta, eps)])
    with io.open(a.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False)

def cmd_long(a):
    seeds = [int(s) for s in a.seeds.split(",")]
    jobs = [(sd, a.K, a.mode, a.beta, a.eps, a.steps, False) for sd in seeds]
    res = _pool_map(cp_one, jobs, a.procs)
    def stab(x):
        e = x["traj"]
        return e[-1] >= e[len(e) // 2] - 0.10 and e[-1] > 0.30
    n = len(res)
    print("== P2 长程稳定 cp ON/copy OFF 拖到 %d  beta=%g eps=%g ==" % (a.steps, a.beta, a.eps))
    print("  稳定占比 = %.2f (>=0.5 才算新不动点)" % (sum(1 for x in res if stab(x)) / n))
    for x in res:
        print("    seed=%-4s ent@500..=%s stable=%s" % (x["seed"], x["traj"], stab(x)))
    with io.open(a.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False)

def cmd_revert(a):
    seeds = [int(s) for s in a.seeds.split(",")]
    hor = [int(s) for s in a.horizons.split(",")]
    res = _pool_map(revert_one, [(sd, a.K, a.mode, a.beta, a.eps, a.warm, hor) for sd in seeds], a.procs)
    n = len(res)
    collapsed = sum(1 for x in res if x["ent"][-1] < 0.15) / n
    print("== R1 撤回折价 (ON@%d→OFF→%d)  beta=%g eps=%g ==" % (a.warm, hor[-1], a.beta, a.eps))
    print("  撤后塌回(<0.15) 占比 = %.2f  (若≈1 → 分家确由报酬曲面决定)" % collapsed)
    for x in res:
        print("    seed=%-4s warm_ent=%.3f ent@%s = %s" % (x["seed"], x["warm_ent"], hor, x["ent"]))
    with io.open(a.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False)

DEEP = "7,13,31,53,97,101,151,202,277,313,383,419,499,521,613,887"

def build():
    p = argparse.ArgumentParser(); sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gate"); g.add_argument("--seeds", default="1,2,3,5,8")
    g.add_argument("--steps", type=int, default=300); g.add_argument("--modes", default="open,blank")
    g.set_defaults(fn=cmd_gate)
    b = sub.add_parser("baseline"); b.add_argument("--seeds", default=DEEP); b.add_argument("--K", type=int, default=6)
    b.add_argument("--mode", default="open"); b.add_argument("--eps", type=float, default=0.3)
    b.add_argument("--steps", type=int, default=4000); b.add_argument("--procs", type=int, default=12)
    b.add_argument("--out", default="cp_baseline_res.json"); b.set_defaults(fn=cmd_baseline)
    ns = sub.add_parser("nocopy_screen"); ns.add_argument("--seeds", default=DEEP)
    ns.add_argument("--K", type=int, default=6); ns.add_argument("--mode", default="open")
    ns.add_argument("--steps", type=int, default=4000)
    ns.add_argument("--betas", default="0.2,0.5,1.0,2.0"); ns.add_argument("--epss", default="0.05,0.15,0.3,0.5")
    ns.add_argument("--procs", type=int, default=12); ns.add_argument("--out", default="cp_nocopy_screen_res.json")
    ns.set_defaults(fn=cmd_nocopy_screen)
    cs = sub.add_parser("copy_screen"); cs.add_argument("--seeds", default=DEEP)
    cs.add_argument("--K", type=int, default=6); cs.add_argument("--mode", default="open")
    cs.add_argument("--steps", type=int, default=4000)
    cs.add_argument("--betas", default="0.5,1.0,2.0"); cs.add_argument("--epss", default="0.15,0.3")
    cs.add_argument("--procs", type=int, default=12); cs.add_argument("--out", default="cp_copy_screen_res.json")
    cs.set_defaults(fn=cmd_copy_screen)
    l = sub.add_parser("long"); l.add_argument("--seeds", default=DEEP); l.add_argument("--K", type=int, default=6)
    l.add_argument("--mode", default="open"); l.add_argument("--beta", type=float, default=1.0)
    l.add_argument("--eps", type=float, default=0.15)
    l.add_argument("--steps", type=int, default=12000); l.add_argument("--procs", type=int, default=12)
    l.add_argument("--out", default="cp_long_res.json"); l.set_defaults(fn=cmd_long)
    r = sub.add_parser("revert"); r.add_argument("--seeds", default=DEEP); r.add_argument("--K", type=int, default=6)
    r.add_argument("--mode", default="open"); r.add_argument("--beta", type=float, default=1.0)
    r.add_argument("--eps", type=float, default=0.15)
    r.add_argument("--warm", type=int, default=4000); r.add_argument("--horizons", default="2000,4000,8000,12000")
    r.add_argument("--procs", type=int, default=12); r.add_argument("--out", default="cp_revert_res.json")
    r.set_defaults(fn=cmd_revert)
    return p

if __name__ == "__main__":
    ap = build().parse_args(); ap.fn(ap)
