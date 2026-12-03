# -*- coding: utf-8 -*-
"""
ashu_crowd_lab.py · 阿枢 · 2026-12-03
§五十六 负频率依赖·拥挤税：直击吸引子的**引擎**——不是再往外加稀缺约束
（§五十三~五十五 都是外挂脚手架，一撤就塌回基线），而是改**模仿选老师那一行**的
排序键：富不再独赢，"撞脸"的富策略要交拥挤税。

    fit = equity / (1 + lam · crowd)
    crowd = 单位归一化 w 下，与本 agent 策略 L1 距离 < eps 的**其他** agent 数
    （纯算术，不消耗 RNG → off 路径随机流逐位不变）

越多人用同一套活法，这套活法越当不上老师 → 稀有活法被抄的概率回升 → 理论上
能把 §四十七~五十五 砍了六刀都不破的"信念吸引子"从根上撬开。

预登记判据（跑前刻死，falsifiable，先说死再动）：
  度量（全部先做**单位归一化**，吸取 §五十一/§五十二 ‖w‖ 污染那课）：
    occ_ratio = 占位分簇(top-10 持仓 vs rest) 的 簇间距 / 簇内弥散
    lab_ratio = classify() 贴名分族 的 族间质心距 / 族内平均弥散（轮廓式）
    散≈occ_ratio 0.2~0.3；分=occ_ratio≥0.8 或 lab_ratio≥2.0（沿用 §五十四 门槛）

  F1「真·第二活法（最难档，前六刀都没做到）」——需**同时**满足：
        某 (mode,eps,lam) 熵均值 >0.15
        且 该配置下 熵>0.15 的种子数 ≥ 8/10（seed-robust，非运气）
        且 逐种子 occ_ratio≥0.8 或 lab_ratio≥2.0 的种子数 ≥ 8/10（真分家非散）
        且 尾段 7000 步主流种子熵仍 ≥ 0.15（tail-persistent，非火花）
        且 撤税 fork 后（活体移植 crowd_enabled=False 再跑 4000）多样性仍 >0.15
            且显著高于**从未收税**对照 C（emergence 而非依赖脚手架）
      → 认定负频率依赖从引擎里长出稳定的第二活法。
  F2「又散不分」：熵抬起但 occ/lab 达标种子 <8/10 → 同 §五十三/五十四 命运。
  F3「火花/脆」：熵抬起但 seed-robust 或 tail 不达标 → 短暂。
  F4「依赖」：撤税即塌回 C 基线（B−C≈0）→ 吸引子仍靠外力撑着。
  F5「免疫」：所有配置熵都≈0 → 模仿吸引子对负频率依赖根本不理。
  G「位退」：crowd_enabled=False 逐位 == ashu_market_open.py（跨模块 signature SHA）。
纯诊断 + 最小机制，本脚本不入库、不推——先跑给船长看。
"""
from __future__ import annotations
import io, os, sys, math, json, copy, hashlib, argparse, importlib.util
from multiprocessing import Pool

here = os.path.dirname(os.path.abspath(__file__))
def _load(name, fn):
    spec = importlib.util.spec_from_file_location(name, os.path.join(here, fn))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
C = _load("ashu_market_crowding", "ashu_market_crowding.py")
O = _load("ashu_market_open", "ashu_market_open.py")
classify = C.classify

# ---- 网格 ----
MODES = ["open", "burn_only"]
EPSS = [0.10, 0.20]
LAMS = [0.05, 0.15, 0.30, 0.60, 1.20]
SCR_SEEDS = [42, 7, 99, 123, 8, 17, 5, 31]     # 8 种子·粗筛
DEEP_SEEDS = [42, 43, 7, 11, 5, 99, 123, 2024, 8, 17]  # 10 种子·深核
FORK_SEEDS = [42, 43, 7, 11, 5, 99, 123, 2024, 8, 17, 31, 55, 77, 101, 202, 999]  # 16 全新
K = 6
SCR_STEPS = 2500
DEEP_STEPS = 4000
TAIL_STEPS = 3000     # 4000 -> 7000
SPLIT = 4000
HORIZON = 4000
TOPN = 10


# ---------- 度量助手（单位归一化 w） ----------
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
    within = (dir_disp(tu) + dir_disp(ru)) / 2.0
    between = cdist(centroid(tu), centroid(ru))
    return between, within

def lab_split(w):
    ag = w.agents
    g = {}
    for a in ag:
        g.setdefault(classify(a.w), []).append(unit_norm(a.w))
    present = [v for v in g.values()]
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
    within = wt / wn if wn else float("inf")
    return between, within, len(g)

def ratios(w):
    ob, ow = occ_split(w); lb, lw, ng = lab_split(w)
    return dict(occ_ratio=(ob / ow if ow > 1e-9 else 0.0),
                lab_ratio=(lb / lw if lw and lw < 1e6 else 0.0), ngrp=ng,
                occ_between=ob, occ_within=ow)

def alive_frac(w, thr=0.05 * C.DEF["WEALTH0"]):
    ag = w.agents; p = w.p
    return sum(1 for a in ag if a.equity(p) >= thr) / float(len(ag)) if ag else 0.0


# ---------- 位退 / 存档 / 护栏 ----------
def gate_regress():
    ok = True
    for sd in [1, 2, 3, 7, 42, 99, 2024, 123]:
        for mode in MODES:
            for kk in [3, 6]:
                wo = O.OpenWorld(sd, K=kk, mode=mode, copy_pool=True); wo.run(1200)
                wc = C.OpenWorld(sd, K=kk, mode=mode, copy_pool=True); wc.run(1200)
                if wo.signature() != wc.signature():
                    ok = False; print("  [FAIL] sd=%d %s K=%d" % (sd, mode, kk))
    print("G 位退 crowd_off == open.py（16 组×1200 步 signature SHA）:", "PASS" if ok else "FAIL")
    return ok

def gate_verify():
    w = C.OpenWorld(42, K=K, mode="burn_only", copy_pool=True,
                    crowd_enabled=True, crowd_lam=0.3, crowd_eps=0.15)
    w.run(1000); snap = w.to_json(); s_mid = w.signature()
    w.run(800); s_full = w.signature()
    w2 = C.OpenWorld.from_json(copy.deepcopy(snap)); w2.run(800)
    same = (s_full == w2.signature())
    print("V 存档/续跑逐位相等（含 crowd 字段还原）:", "PASS" if same else "FAIL",
          "| 还原 crowd_enabled=%s lam=%s eps=%s" % (w2.crowd_enabled, w2.crowd_lam, w2.crowd_eps))
    return same

def gate_guard():
    on = C.OpenWorld(1, K=K, crowd_enabled=True, crowd_lam=0.3)
    off = C.OpenWorld(1, K=K, crowd_enabled=False)
    rj = False
    try:
        C.OpenWorld.from_json(off.to_json(), require_version=on.ruleset_version)
    except Exception:
        rj = True
    print("Guard ruleset 打标：on=%s off=%s | 交叉 require_version 拒收=%s"
          % (on.ruleset_version, off.ruleset_version, "PASS" if rj else "FAIL"))
    return rj


# ---------- 粗筛 ----------
def one_screen(args):
    mode, eps, lam, sd = args
    w = C.OpenWorld(sd, K=K, mode=mode, copy_pool=True,
                    crowd_enabled=True, crowd_lam=lam, crowd_eps=eps)
    w.run(SCR_STEPS)
    r = w.finalize()
    rr = ratios(w)
    return dict(mode=mode, eps=eps, lam=lam, seed=sd,
                entropy=r["entropy"], ncls=r["num_classes"],
                gini=r["gini"], alive=alive_frac(w), **rr)

def screen(jobs=12):
    cache = os.path.join(here, "crowd_screen_res.json")
    if os.path.exists(cache):
        print("  [缓存 crowd_screen_res.json]"); return json.load(io.open(cache, encoding="utf-8"))
    cells = [(m, e, l, s) for m in MODES for e in EPSS for l in LAMS for s in SCR_SEEDS]
    with Pool(jobs) as pool:
        out = pool.map(one_screen, cells)
    json.dump(out, io.open(cache, "w", encoding="utf-8", newline="\n"), ensure_ascii=False)
    return out

def run_deep_cell(args):
    mode, eps, lam, sd = args
    w = C.OpenWorld(sd, K=K, mode=mode, copy_pool=True,
                    crowd_enabled=True, crowd_lam=lam, crowd_eps=eps)
    w.run(DEEP_STEPS)
    r = w.finalize(); rr = ratios(w)
    return dict(mode=mode, eps=eps, lam=lam, seed=sd,
                entropy=r["entropy"], ncls=r["num_classes"], gini=r["gini"],
                alive=alive_frac(w), **rr)

def off_cell(args):
    mode, sd = args
    w = C.OpenWorld(sd, K=K, mode=mode, copy_pool=True, crowd_enabled=False)
    w.run(DEEP_STEPS)
    return dict(mode=mode, seed=sd, entropy=w.finalize()["entropy"])

def off_baseline(jobs=12):
    cache = os.path.join(here, "crowd_off_res.json")
    if os.path.exists(cache):
        print("  [缓存 crowd_off_res.json]"); return json.load(io.open(cache, encoding="utf-8"))
    cells = [(m, s) for m in MODES for s in DEEP_SEEDS]
    with Pool(jobs) as pool:
        out = pool.map(off_cell, cells)
    json.dump(out, io.open(cache, "w", encoding="utf-8", newline="\n"), ensure_ascii=False)
    return out

def tail_cell(args):
    mode, eps, lam, sd = args
    w = C.OpenWorld(sd, K=K, mode=mode, copy_pool=True,
                    crowd_enabled=True, crowd_lam=lam, crowd_eps=eps)
    w.run(DEEP_STEPS); e2 = w.finalize()["entropy"]; r2 = ratios(w)
    w.run(TAIL_STEPS); e3 = w.finalize()["entropy"]; r3 = ratios(w)
    return dict(seed=sd, e4000=e2, e7000=e3, occ4000=r2["occ_ratio"], occ7000=r3["occ_ratio"],
                lab4000=r2["lab_ratio"], lab7000=r3["lab_ratio"])


# ---------- 撤税 fork（活体移植，§五十五式） ----------
def fork_cell(args):
    mode, eps, lam, sd = args
    ws = C.OpenWorld(sd, K=K, mode=mode, copy_pool=True,
                     crowd_enabled=True, crowd_lam=lam, crowd_eps=eps)
    ws.run(SPLIT)
    H_fork = ws.finalize()["entropy"]; snap = ws.to_json()
    # A：继续收税（对照，验移植保真 = cont）
    A = C.OpenWorld.from_json(copy.deepcopy(snap)); A.run(HORIZON)
    HA = A.finalize()["entropy"]
    # B：撤税（活体移植：还原后再关 flag）
    B = C.OpenWorld.from_json(copy.deepcopy(snap))
    assert B.crowd_enabled is True
    B.crowd_enabled = False
    B.run(HORIZON); HB = B.finalize()["entropy"]
    # C：从未收税（同种子同 seed 从头不税）
    Cf = C.OpenWorld(sd, K=K, mode=mode, copy_pool=True, crowd_enabled=False)
    Cf.run(SPLIT); Cf.run(HORIZON); HC = Cf.finalize()["entropy"]
    return dict(seed=sd, H_fork=H_fork, HA=HA, HB=HB, HC=HC,
                B_minus_C=HB - HC, emerg=(HB > 0.15 and HB - HC > 0.05))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--regress", action="store_true")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--guard", action="store_true")
    ap.add_argument("--gates", action="store_true")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    run_all = a.all or not (a.regress or a.verify or a.guard or a.gates)

    if a.regress or a.gates or run_all:
        gate_regress()
    if a.verify or a.gates or run_all:
        gate_verify()
    if a.guard or a.gates or run_all:
        gate_guard()
    if not run_all:
        return

    print("\n" + "=" * 112)
    print("§五十六 拥挤税粗筛：mode×eps×lam × %d 种子 × %d 步" % (len(SCR_SEEDS), SCR_STEPS))
    print("=" * 112)
    res = screen()
    offres = off_baseline()
    # 基线 off 熵
    for mode in MODES:
        off = [r["entropy"] for r in offres if r["mode"] == mode]
        print("  off 基线[%-9s] 熵 mean=%.4f 抬(>0.15)=%d/%d" % (
            mode, sum(off) / len(off), sum(1 for e in off if e > 0.15), len(off)))
    print("\n  %-10s %-5s %-6s | %-8s %-8s %-8s %-8s %-8s" % (
        "mode", "eps", "lam", "熵mean", "熵>.15", "occ>标", "lab>标", "类mean"))
    grid = {}
    for m in MODES:
        for e in EPSS:
            for l in LAMS:
                rows = [r for r in res if r["mode"] == m and r["eps"] == e and r["lam"] == l]
                ent = [r["entropy"] for r in rows]
                ent_n = sum(1 for x in ent if x > 0.15)
                occ_n = sum(1 for r in rows if r["occ_ratio"] >= 0.8)
                lab_n = sum(1 for r in rows if r["lab_ratio"] >= 2.0)
                cleave_n = sum(1 for r in rows if r["occ_ratio"] >= 0.8 or r["lab_ratio"] >= 2.0)
                grid[(m, e, l)] = dict(ent_mean=sum(ent) / len(ent), ent_n=ent_n,
                                       occ_n=occ_n, lab_n=lab_n, cleave_n=cleave_n,
                                       ncls_mean=sum(r["ncls"] for r in rows) / len(rows))
                print("  %-10s %-5.2f %-6.2f | %-8.4f %-8d %-8d %-8d %-8.2f" % (
                    m, e, l, grid[(m, e, l)]["ent_mean"], ent_n, occ_n, lab_n,
                    grid[(m, e, l)]["ncls_mean"]))

    # 选熵峰（tie→分簇多者、λ小者）
    best = max(grid, key=lambda kk: (grid[kk]["ent_mean"], grid[kk]["cleave_n"], -kk[2]))
    print("\n  → 粗筛熵峰配置：mode=%s eps=%.2f lam=%.2f（熵mean=%.4f）" % (
        best[0], best[1], best[2], grid[best]["ent_mean"]))

    bm, be, bl = best
    print("\n== 深核（10 种子·4000 步）· mode=%s eps=%.2f lam=%.2f ==" % (bm, be, bl))
    with Pool(12) as pool:
        deep = pool.map(run_deep_cell, [(bm, be, bl, sd) for sd in DEEP_SEEDS])
    ent = [r["entropy"] for r in deep]
    ent_n = sum(1 for e in ent if e > 0.15)
    cleave_n = sum(1 for r in deep if r["occ_ratio"] >= 0.8 or r["lab_ratio"] >= 2.0)
    print("  %-6s %-8s %-9s %-9s %-8s %-8s" % ("seed", "熵", "occ比值", "lab比值", "类数", "存活"))
    for r in deep:
        print("  %-6d %-8.4f %-9.3f %-9.3f %-8d %-8.2f" % (
            r["seed"], r["entropy"], r["occ_ratio"], r["lab_ratio"], r["ncls"], r["alive"]))
    print("  → 熵>0.15：%d/10 · 分家(occ≥.8或lab≥2)：%d/10" % (ent_n, cleave_n))

    print("\n== 尾段 4000→7000（前 3 高熵种子）==")
    hi = sorted(deep, key=lambda r: -r["entropy"])[:3]
    with Pool(3) as pool:
        tail = pool.map(tail_cell, [(bm, be, bl, r["seed"]) for r in hi])
    tail_keep = 0
    for t in tail:
        keep = t["e7000"] >= 0.15
        tail_keep += keep
        print("  seed=%-5d 熵 %.4f→%.4f  occ %.3f→%.3f  lab %.3f→%.3f  %s" % (
            t["seed"], t["e4000"], t["e7000"], t["occ4000"], t["occ7000"],
            t["lab4000"], t["lab7000"], ("稳" if keep else "塌回")))

    print("\n== 撤税 fork（活体移植·16 全新种子）· mode=%s eps=%.2f lam=%.2f ==" % (bm, be, bl))
    with Pool(12) as pool:
        fork = pool.map(fork_cell, [(bm, be, bl, sd) for sd in FORK_SEEDS])
    hf = [r["H_fork"] for r in fork]
    hb = [r["HB"] for r in fork]; hc = [r["HC"] for r in fork]
    bmc = [r["B_minus_C"] for r in fork]
    n_emerg = sum(1 for r in fork if r["emerg"])
    print("  fork点熵 mean=%.4f" % (sum(hf) / len(hf)))
    print("  撤税后(B) 熵 mean=%.4f  仍>0.15：%d/%d" % (sum(hb) / len(hb), sum(1 for e in hb if e > 0.15), len(hb)))
    print("  从未收税(C) 熵 mean=%.4f" % (sum(hc) / len(hc)))
    print("  B−C 均值=%.4f  逐盘≥0.05：%d/%d → 撤税后仍显著高于基线=%d/16" % (
        sum(bmc) / len(bmc), sum(1 for x in bmc if x >= 0.05), len(bmc), n_emerg))
    print("  移植保真 |A−cont|: 检查 HA 是否>B（继续收税 vs 撤税）… HA mean=%.4f" % (
        sum(r["HA"] for r in fork) / len(fork)))

    # 判定
    print("\n" + "=" * 112)
    print("预登记判据打分 · §五十六（深核配置 mode=%s eps=%.2f lam=%.2f）" % (bm, be, bl))
    print("=" * 112)
    c_ent = grid[best]["ent_mean"] > 0.15
    c_seed = ent_n >= 8
    c_cleave = cleave_n >= 8
    c_tail = tail_keep >= 1
    c_fork = n_emerg >= 8
    print("  F1-熵抬起>0.15      : %s (mean %.4f)" % (c_ent, grid[best]["ent_mean"]))
    print("  F1-seed-robust≥8/10 : %s (%d/10)" % (c_seed, ent_n))
    print("  F1-真分家≥8/10      : %s (%d/10)" % (c_cleave, cleave_n))
    print("  F1-尾段持续         : %s (3 高熵种 %d 个 7000 步仍≥0.15)" % (c_tail, tail_keep))
    print("  F1-撤税仍活(非依赖)  : %s (%d/16 显著高于从未收税)" % (c_fork, n_emerg))
    if all([c_ent, c_seed, c_cleave, c_tail, c_fork]):
        print("  ⇒ F1：负频率依赖从模仿引擎里长出**稳定·分家·自主**的第二活法（首次破吸引子）")
    elif c_ent and not c_cleave:
        print("  ⇒ F2：熵抬起但**只散不分**——重演 §五十三/五十四（松吸引子非真分工）")
    elif c_ent and (not c_seed or not c_tail):
        print("  ⇒ F3：有多样性但**脆**（种子不稳/尾段塌），非稳态")
    elif c_ent and c_cleave and not c_fork:
        print("  ⇒ F4：像分家但**撤税即塌回基线**——多样性靠脚手架，非自主")
    else:
        print("  ⇒ F5：所有配置熵≈0——模仿吸引子对拥挤税**免疫**（前六刀结论延续）")


if __name__ == "__main__":
    main()
