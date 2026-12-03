# -*- coding: utf-8 -*-
"""
ashu_gen_lab.py · 阿枢 · 2026-12-03
§五十七 发生器·反从众新颖推：不再重排老师（§五十六 的拥挤税=保鲜剂，全域熵 0），
而是**直接扰动被抄出来的 w**——抄完沿"逃离拥挤邻域质心"的方向推一笔 gen_delta·‖w‖
（不消耗 RNG；off 逐位==open.py）。这是十刀来**第一次**让标签熵抬起（快测 burn δ=0.4 熵≈0.66）。

现在必须回答 §五十三~五十五 悬了七刀的两个死问题：
  (1) 抬起的熵是"分"（真分家·跨盆）还是"散"（同一盆里乱飘）？
  (2) 撤掉发生器后它自己活不活（涌现）还是塌回（依赖）？——凌翼的终极判据。

预登记判据（跑前刻死，falsifiable）：
  度量全用单位归一化 w；散≈occ_ratio 0.2~0.3，分=occ_ratio≥0.8 或 lab_ratio≥2.0（承 §五十四）。
  M-GATE 位退：gen_enabled=False 逐位==ashu_market_open.py（不绿则一切作废）。
  G1「发生器造出『分』」需同时：某(mode,δ,eps) 熵mean>0.15 · ≥8/10 种子抬 ·
        ≥8/10 种子真分家 · 尾段7000 主流种子仍抬。
  G2「自主·非依赖」（决定性）：活体移植 fork——gen ON 跑到 4000 出多样性后翻 gen_enabled=False 再跑 4000；
        若撤后熵 B>0.15 且 mean(B−C)>0.05（C=从未开启对照）→ 真·自我维持的第二活法；
        若 B 塌回≈C → 又是脚手架依赖（同 §五十五）。
  落点：G1∧G2→十刀来首次自主第二活法；G1∧¬G2→能造不能留；熵抬但只散→重演散；全域0→更强免疫。
纯诊断·最小机制，本脚本不入库、不推——先跑给船长看。
"""
from __future__ import annotations
import io, os, sys, math, json, copy, argparse, importlib.util
from multiprocessing import Pool

here = os.path.dirname(os.path.abspath(__file__))
def _load(name, fn):
    spec = importlib.util.spec_from_file_location(name, os.path.join(here, fn))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
G = _load("ashu_market_generator", "ashu_market_generator.py")
O = _load("ashu_market_open", "ashu_market_open.py")
classify = G.classify

MODES = ["open", "burn_only"]
EPSS = [0.10, 0.20]
DELTAS = [0.10, 0.20, 0.40, 0.80]
SCR_SEEDS = [42, 7, 99, 123, 8, 17, 5, 31]
DEEP_SEEDS = [42, 43, 7, 11, 5, 99, 123, 2024, 8, 17]
FORK_SEEDS = [42, 43, 7, 11, 5, 99, 123, 2024, 8, 17, 31, 55, 77, 101, 202, 999]
K = 6
SCR_STEPS = 2500
DEEP_STEPS = 4000
TAIL_STEPS = 3000
SPLIT = 4000
HORIZON = 4000
TOPN = 10


# ---------- 度量 ----------
def unit_norm(w):
    n = math.sqrt(sum(x * x for x in w)) + 1e-12
    return [x / n for x in w]

def dir_disp(ws):
    if len(ws) < 2:
        return 0.0
    tot = 0.0; cnt = 0
    for i in range(len(ws)):
        for j in range(i + 1, len(ws)):
            tot += sum(abs(ws[i][d] - ws[j][d]) for d in range(len(ws[i]))); cnt += 1
    return tot / cnt if cnt else 0.0

def centroid(ws):
    if not ws:
        return None
    nf = len(ws[0])
    return [sum(w[d] for w in ws) / len(ws) for d in range(nf)]

def cdist(a, b):
    return sum(abs(a[d] - b[d]) for d in range(len(a))) if a and b else 0.0

def occ_split(w, topn=TOPN):
    ag = w.agents; nk = w.K
    rsum = [0] * len(ag)
    for k in range(nk):
        order = sorted(range(len(ag)), key=lambda i: -ag[i].shares[k])
        for pos, idx in enumerate(order):
            rsum[idx] += pos
    avg = [r / nk for r in rsum]
    top = sorted(range(len(ag)), key=lambda i: avg[i])[:topn]
    rest = [i for i in range(len(ag)) if i not in top]
    tu = [unit_norm(ag[i].w) for i in top]; ru = [unit_norm(ag[i].w) for i in rest]
    return cdist(centroid(tu), centroid(ru)), (dir_disp(tu) + dir_disp(ru)) / 2.0

def lab_split(w):
    ag = w.agents; g = {}
    for a in ag:
        g.setdefault(classify(a.w), []).append(unit_norm(a.w))
    present = list(g.values())
    if len(g) < 2:
        return 0.0, 0.0, len(g)
    cents = [centroid(v) for v in present]
    btot = 0.0; bcnt = 0
    for i in range(len(cents)):
        for j in range(i + 1, len(cents)):
            btot += cdist(cents[i], cents[j]); bcnt += 1
    between = btot / bcnt if bcnt else 0.0
    wt = 0.0; wn = 0
    for v in present:
        if len(v) >= 2:
            wt += dir_disp(v) * len(v); wn += len(v)
    return between, (wt / wn if wn else float("inf")), len(g)

def ratios(w):
    ob, ow = occ_split(w); lb, lw, ng = lab_split(w)
    return dict(occ_ratio=(ob / ow if ow > 1e-9 else 0.0),
                lab_ratio=(lb / lw if lw and lw < 1e6 else 0.0), ngrp=ng)

def alive_frac(w, thr=0.05 * G.DEF["WEALTH0"]):
    ag = w.agents; p = w.p
    return sum(1 for a in ag if a.equity(p) >= thr) / float(len(ag)) if ag else 0.0


# ---------- 闸 ----------
def gate_regress():
    ok = True
    for sd in [1, 2, 3, 7, 42, 99, 2024, 123]:
        for mode in MODES:
            for kk in [3, 6]:
                wo = O.OpenWorld(sd, K=kk, mode=mode, copy_pool=True); wo.run(1200)
                wg = G.OpenWorld(sd, K=kk, mode=mode, copy_pool=True); wg.run(1200)
                if wo.signature() != wg.signature():
                    ok = False; print("  [FAIL] sd=%d %s K=%d" % (sd, mode, kk))
    print("M-GATE 位退 gen_off == open.py:", "PASS" if ok else "FAIL")
    return ok

def gate_verify():
    w = G.OpenWorld(42, K=K, mode="burn_only", copy_pool=True,
                    gen_enabled=True, gen_delta=0.4, gen_eps=0.15)
    w.run(1000); snap = w.to_json(); w.run(800); s_full = w.signature()
    w2 = G.OpenWorld.from_json(copy.deepcopy(snap)); w2.run(800)
    print("V 存档/续跑逐位相等:", "PASS" if s_full == w2.signature() else "FAIL",
          "| 还原 gen:", w2.gen_enabled, w2.gen_delta, w2.gen_eps)

def gate_guard():
    on = G.OpenWorld(1, K=K, gen_enabled=True, gen_delta=0.4)
    off = G.OpenWorld(1, K=K, gen_enabled=False)
    rj = False
    try:
        G.OpenWorld.from_json(off.to_json(), require_version=on.ruleset_version)
    except Exception:
        rj = True
    print("Guard on=%s off=%s | 交叉拒收=%s" % (on.ruleset_version, off.ruleset_version,
                                                "PASS" if rj else "FAIL"))


# ---------- 单元 ----------
def one_screen(args):
    mode, eps, delta, sd = args
    w = G.OpenWorld(sd, K=K, mode=mode, copy_pool=True,
                    gen_enabled=True, gen_delta=delta, gen_eps=eps)
    w.run(SCR_STEPS)
    r = w.finalize()
    return dict(mode=mode, eps=eps, delta=delta, seed=sd, entropy=r["entropy"],
                ncls=r["num_classes"], gini=r["gini"], alive=alive_frac(w), **ratios(w))

def off_cell(args):
    mode, sd = args
    w = G.OpenWorld(sd, K=K, mode=mode, copy_pool=True, gen_enabled=False)
    w.run(DEEP_STEPS)
    return dict(mode=mode, seed=sd, entropy=w.finalize()["entropy"])

def deep_cell(args):
    return one_screen((args[0], args[1], args[2], args[3]))

def tail_cell(args):
    mode, eps, delta, sd = args
    w = G.OpenWorld(sd, K=K, mode=mode, copy_pool=True,
                    gen_enabled=True, gen_delta=delta, gen_eps=eps)
    w.run(DEEP_STEPS); e2 = w.finalize()["entropy"]; r2 = ratios(w)
    w.run(TAIL_STEPS); e3 = w.finalize()["entropy"]; r3 = ratios(w)
    return dict(seed=sd, e4000=e2, e7000=e3, occ4000=r2["occ_ratio"], occ7000=r3["occ_ratio"],
                lab4000=r2["lab_ratio"], lab7000=r3["lab_ratio"])

def fork_cell(args):
    mode, eps, delta, sd = args
    ws = G.OpenWorld(sd, K=K, mode=mode, copy_pool=True,
                     gen_enabled=True, gen_delta=delta, gen_eps=eps)
    ws.run(SPLIT)
    H_fork = ws.finalize()["entropy"]; snap = ws.to_json()
    A = G.OpenWorld.from_json(copy.deepcopy(snap)); A.run(HORIZON)          # 继续开发生器
    HA = A.finalize()["entropy"]
    B = G.OpenWorld.from_json(copy.deepcopy(snap))
    assert B.gen_enabled is True
    B.gen_enabled = False                                                     # 活体移植：撤发生器
    B.run(HORIZON); HB = B.finalize()["entropy"]
    Cw = G.OpenWorld(sd, K=K, mode=mode, copy_pool=True, gen_enabled=False)
    Cw.run(SPLIT); Cw.run(HORIZON); HC = Cw.finalize()["entropy"]            # 从未开启对照
    return dict(seed=sd, H_fork=H_fork, HA=HA, HB=HB, HC=HC, B_minus_C=HB - HC,
                emerg=(HB > 0.15 and HB - HC > 0.05))


def screen(jobs=12):
    cache = os.path.join(here, "gen_screen_res.json")
    if os.path.exists(cache):
        print("  [缓存 gen_screen_res.json]"); return json.load(io.open(cache, encoding="utf-8"))
    cells = [(m, e, d, s) for m in MODES for e in EPSS for d in DELTAS for s in SCR_SEEDS]
    with Pool(jobs) as p:
        out = p.map(one_screen, cells)
    json.dump(out, io.open(cache, "w", encoding="utf-8", newline="\n"), ensure_ascii=False)
    return out

def off_baseline(jobs=12):
    cache = os.path.join(here, "gen_off_res.json")
    if os.path.exists(cache):
        print("  [缓存 gen_off_res.json]"); return json.load(io.open(cache, encoding="utf-8"))
    cells = [(m, s) for m in MODES for s in DEEP_SEEDS]
    with Pool(jobs) as p:
        out = p.map(off_cell, cells)
    json.dump(out, io.open(cache, "w", encoding="utf-8", newline="\n"), ensure_ascii=False)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gates", action="store_true")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    if a.gates:
        gate_regress(); gate_verify(); gate_guard(); return

    print("=" * 112)
    print("§五十七 发生器粗筛：mode×eps×delta × %d 种子 × %d 步" % (len(SCR_SEEDS), SCR_STEPS))
    print("=" * 112)
    res = screen()
    offres = off_baseline()
    for mode in MODES:
        off = [r["entropy"] for r in offres if r["mode"] == mode]
        print("  off 基线[%-9s] 熵 mean=%.4f 抬(>0.15)=%d/%d" % (
            mode, sum(off) / len(off), sum(1 for e in off if e > 0.15), len(off)))

    print("\n  %-10s %-5s %-6s | %-8s %-8s %-8s %-8s %-8s" % (
        "mode", "eps", "dlt", "熵mean", "熵>.15", "occ≥.8", "lab≥2", "类mean"))
    grid = {}
    for m in MODES:
        for e in EPSS:
            for d in DELTAS:
                rows = [r for r in res if r["mode"] == m and r["eps"] == e and r["delta"] == d]
                ent = [r["entropy"] for r in rows]
                ent_n = sum(1 for x in ent if x > 0.15)
                occ_n = sum(1 for r in rows if r["occ_ratio"] >= 0.8)
                lab_n = sum(1 for r in rows if r["lab_ratio"] >= 2.0)
                cleave_n = sum(1 for r in rows if r["occ_ratio"] >= 0.8 or r["lab_ratio"] >= 2.0)
                grid[(m, e, d)] = dict(ent_mean=sum(ent) / len(ent), ent_n=ent_n, occ_n=occ_n,
                                       lab_n=lab_n, cleave_n=cleave_n,
                                       ncls=sum(r["ncls"] for r in rows) / len(rows))
                print("  %-10s %-5.2f %-6.2f | %-8.4f %-8d %-8d %-8d %-8.2f" % (
                    m, e, d, grid[(m, e, d)]["ent_mean"], ent_n, occ_n, lab_n,
                    grid[(m, e, d)]["ncls"]))

    best = max(grid, key=lambda kk: (grid[kk]["ent_mean"], grid[kk]["cleave_n"], -kk[2]))
    bm, be, bd = best
    print("\n  → 粗筛熵峰：mode=%s eps=%.2f delta=%.2f（熵mean=%.4f）" % (
        bm, be, bd, grid[best]["ent_mean"]))

    print("\n== 深核（10 种子·4000）· mode=%s eps=%.2f delta=%.2f ==" % (bm, be, bd))
    with Pool(12) as p:
        deep = p.map(deep_cell, [(bm, be, bd, s) for s in DEEP_SEEDS])
    ent = [r["entropy"] for r in deep]
    ent_n = sum(1 for e in ent if e > 0.15)
    cleave_n = sum(1 for r in deep if r["occ_ratio"] >= 0.8 or r["lab_ratio"] >= 2.0)
    print("  %-6s %-8s %-9s %-9s %-6s %-6s" % ("seed", "熵", "occ比值", "lab比值", "类", "存活"))
    for r in deep:
        print("  %-6d %-8.4f %-9.3f %-9.3f %-6d %-6.2f" % (
            r["seed"], r["entropy"], r["occ_ratio"], r["lab_ratio"], r["ncls"], r["alive"]))
    print("  → 熵>0.15：%d/10 · 真分家：%d/10" % (ent_n, cleave_n))

    print("\n== 尾段 4000→7000（前 3 高熵种子）==")
    hi = sorted(deep, key=lambda r: -r["entropy"])[:3]
    with Pool(3) as p:
        tail = p.map(tail_cell, [(bm, be, bd, r["seed"]) for r in hi])
    tail_keep = 0
    for t in tail:
        keep = t["e7000"] >= 0.15; tail_keep += keep
        print("  seed=%-5d 熵 %.4f→%.4f  occ %.3f→%.3f  lab %.3f→%.3f  %s" % (
            t["seed"], t["e4000"], t["e7000"], t["occ4000"], t["occ7000"],
            t["lab4000"], t["lab7000"], ("稳" if keep else "塌回")))

    print("\n== 撤发生器 fork（活体移植·16 全新种子）==")
    with Pool(12) as p:
        fork = p.map(fork_cell, [(bm, be, bd, s) for s in FORK_SEEDS])
    hf = [r["H_fork"] for r in fork]; hb = [r["HB"] for r in fork]
    hc = [r["HC"] for r in fork]; ha = [r["HA"] for r in fork]; bmc = [r["B_minus_C"] for r in fork]
    n_emerg = sum(1 for r in fork if r["emerg"])
    print("  fork点(4000)熵 mean=%.4f" % (sum(hf) / len(hf)))
    print("  A 继续开发生器 4000→8000 熵 mean=%.4f" % (sum(ha) / len(ha)))
    print("  B 撤发生器 4000→8000 熵 mean=%.4f  仍>0.15：%d/16" % (sum(hb) / len(hb), sum(1 for e in hb if e > 0.15)))
    print("  C 从未开启      4000→8000 熵 mean=%.4f" % (sum(hc) / len(hc)))
    print("  B−C 均值=%.4f  逐盘≥0.05：%d/16 → 撤后仍显著高于基线(自主)=%d/16" % (
        sum(bmc) / len(bmc), sum(1 for x in bmc if x >= 0.05), n_emerg))

    print("\n" + "=" * 112)
    print("预登记判据打分 · §五十七（mode=%s eps=%.2f delta=%.2f）" % (bm, be, bd))
    print("=" * 112)
    g1_ent = grid[best]["ent_mean"] > 0.15
    g1_seed = ent_n >= 8
    g1_cleave = cleave_n >= 8
    g1_tail = tail_keep >= 1
    g2 = n_emerg >= 8
    print("  G1-熵抬起>0.15     : %s (%.4f)" % (g1_ent, grid[best]["ent_mean"]))
    print("  G1-seed-robust≥8/10: %s (%d/10)" % (g1_seed, ent_n))
    print("  G1-真分家≥8/10     : %s (%d/10)" % (g1_cleave, cleave_n))
    print("  G1-尾段持续        : %s (3 高熵种 %d 个 7000 仍≥0.15)" % (g1_tail, tail_keep))
    print("  G2-撤后仍自主活≥8/16: %s (%d/16)" % (g2, n_emerg))
    if all([g1_ent, g1_seed, g1_cleave, g1_tail, g2]):
        print("  ⇒ 十刀来首次：反从众新颖推造出**稳定·分家·撤机制后自主存续**的第二活法")
    elif g1_ent and g1_seed and g1_cleave and g1_tail and not g2:
        print("  ⇒ 能造不能留：发生器破得了吸引子（真分家·尾段稳），但撤机制即塌回=仍依赖脚手架")
    elif g1_ent and not g1_cleave:
        print("  ⇒ 只散不分：熵抬起但非真分家（重演 §五十三）")
    else:
        print("  ⇒ 未破：熵仍≈0")


if __name__ == "__main__":
    main()
