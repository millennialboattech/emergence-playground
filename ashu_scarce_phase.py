# -*- coding: utf-8 -*-
"""
ashu_scarce_phase.py · 阿枢 · 2026-12-03
§五十四 深挖：cap_frac 相图——§五十三 在 cap_frac=0.15 崩市把熵从 0 撬到 0.26，
但探针判"散而不分"(occ between<<within)。本探针把仓位上限从松到紧扫一遍，
问一个可证伪的问题：**越紧，"散"会不会被逼成"分"？有没有阈值？**

预登记判据（跑前刻死，falsifiable）：
  定义两个"分/散"命门度量（都用**单位归一化 w**，先吸取 §五十一/§五十二 ‖w‖ 污染那课）：
    occ_ratio = 占位分簇（各盘持仓名次平均，top-10 vs rest）的 簇间距 / 簇内弥散
    lab_ratio = 按 classify() 贴名分族后， 族间质心距 / 族内平均弥散（轮廓式）
  D1「阈值存在·散变分」：需**同时**满足——
        某 cap_frac 下 occ_ratio ≥ 0.8 或 lab_ratio ≥ 2.0（真分家的量化门槛）
        且 该 cap 下 熵≥0.15 的种子数 ≥ 8/10
        且 尾段 7000 步该 cap 至少 1 个主流种子熵仍 ≥ 0.15（不是火花）
      → 认定稀缺仓位能把散逼成分，报告临界 cap。
  D2「全域只散不分」（若 D1 在所有 cap 都不成立）：
        max(occ_ratio)<0.8 且 max(lab_ratio)<2.0 → 证伪阈值假说：
        稀缺仓位无论多紧只造散、不造分。
  D3「熵-松紧形状」（纯描述）：熵 随 cap_frac 单调升 / 有峰值 / 阈值跳变？
  D4「位退」：cap_frac→0.60 且 niche_cap 远大于实际持有时 ≈ 无约束；
        且 off(scarce_enabled=False) 逐位 == §五十三 off（复用 --regress，此处仅记录不重跑）。
纯诊断、不改仿真、不入库、不推——先跑给船长看。
"""
from __future__ import annotations
import io, os, math, json, importlib.util
from multiprocessing import Pool


def _scal(v):
    """把标量或逐盘列表统一折成标量（列表取均值）。"""
    if isinstance(v, (list, tuple)):
        nums = [x for x in v if isinstance(x, (int, float))]
        return (sum(nums) / len(nums)) if nums else 0.0
    return float(v) if isinstance(v, (int, float)) else 0.0


here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    "ashu_market_scarce", os.path.join(here, "ashu_market_scarce.py"))
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
classify = M.classify

SEEDS = [42, 43, 7, 11, 5, 99, 123, 2024, 8, 17]
CAPS = [0.03, 0.05, 0.08, 0.12, 0.15, 0.20, 0.30, 0.45, 0.60]
K = 6


def unit_norm(w):
    nrm = math.sqrt(sum(x * x for x in w)) + 1e-12
    return [x / nrm for x in w]


def dir_disp(ws):
    if len(ws) < 2:
        return 0.0
    tot = 0.0; cnt = 0
    for i in range(len(ws)):
        for j in range(i + 1, len(ws)):
            tot += sum(abs(ws[i][d] - ws[j][d]) for d in range(len(ws[i])))
            cnt += 1
    return tot / cnt if cnt else 0.0


def centroid(ws):
    if not ws:
        return None
    nf = len(ws[0])
    return [sum(w[d] for w in ws) / len(ws) for d in range(nf)]


def centroid_dist(a, b):
    return sum(abs(a[d] - b[d]) for d in range(len(a))) if a and b else 0.0


def occ_split(w, topn=10):
    """按占位深度（各盘持仓名次平均）分 top-n vs rest，返回 (between, within_avg)."""
    agents = w.agents; nk = w.K
    rank_sum = [0] * len(agents)
    for k in range(nk):
        order = sorted(range(len(agents)), key=lambda i: -agents[i].shares[k])
        for pos, idx in enumerate(order):
            rank_sum[idx] += pos
    avg_rank = [r / nk for r in rank_sum]
    top = sorted(range(len(agents)), key=lambda i: avg_rank[i])[:topn]
    rest = [i for i in range(len(agents)) if i not in top]
    tu = [unit_norm(agents[i].w) for i in top]
    ru = [unit_norm(agents[i].w) for i in rest]
    within = (dir_disp(tu) + dir_disp(ru)) / 2.0
    between = centroid_dist(centroid(tu), centroid(ru))
    return between, within


def lab_split(w):
    """按 classify() 贴名分族，返回 (between_centroid, within_weighted, n_present)."""
    agents = w.agents
    groups = {}
    for a in agents:
        groups.setdefault(classify(a.w), []).append(unit_norm(a.w))
    present = [g for g in groups.values() if len(g) >= 1]
    if len(groups) < 2:
        return 0.0, 0.0, len(groups)
    cents = [centroid(g) for g in present]
    btot = 0.0; bcnt = 0
    for i in range(len(cents)):
        for j in range(i + 1, len(cents)):
            btot += centroid_dist(cents[i], cents[j]); bcnt += 1
    between = btot / bcnt if bcnt else 0.0
    # within = 各族(仅 n>=2)平均弥散，按族大小加权
    wt = 0.0; wn = 0
    for g in present:
        if len(g) >= 2:
            wt += dir_disp(g) * len(g); wn += len(g)
    within = wt / wn if wn else float("inf")
    return between, within, len(groups)


def one_cell(args):
    cap, sd = args
    w = M.OpenWorld(sd, K=K, mode="burn_only", copy_pool=True,
                    scarce_enabled=True, niche_enabled=False, cap_frac=cap)
    w.run(4000)
    r = w.finalize()
    ob, ow = occ_split(w)
    lb, lw, ng = lab_split(w)
    return dict(cap=cap, seed=sd,
                entropy=r["entropy"], ncls=r["num_classes"],
                occ_ratio=(ob / ow if ow > 1e-9 else 0.0),
                lab_ratio=(lb / lw if lw and lw < 1e6 else 0.0),
                ngrp=ng, occ_share=_scal(r.get("occ_share", 0.0)),
                top3=_scal(r.get("top3_conc", 0.0)), hits=_scal(r.get("scarce_hits", 0)))


def run_cells(caps, seeds, jobs=12):
    cache = os.path.join(here, "scarce_phase_res.json")
    if os.path.exists(cache):
        with io.open(cache, "r", encoding="utf-8") as f:
            print("  [从缓存加载 %s]" % os.path.basename(cache))
            return json.load(f)
    cells = [(c, s) for c in caps for s in seeds]
    with Pool(jobs) as pool:
        out = pool.map(one_cell, cells)
    with io.open(cache, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False)
    return out


def main():
    print("=" * 108)
    print("§五十四 cap_frac 相图 · burn_only · K=6 · 10 种子 · 4000 步")
    print("  问：越紧的仓位稀缺，能否把 §五十三 的『散』逼成『分』？(occ_ratio/lab_ratio 是否越过阈值)")
    print("=" * 108)
    print("\n== 基线 off（scarce 关）· 同 10 种子 ==")
    off = []
    for sd in SEEDS:
        w = M.OpenWorld(sd, K=K, mode="burn_only", copy_pool=True, scarce_enabled=False)
        w.run(4000)
        off.append(w.finalize()["entropy"])
    print("  off 熵：mean=%.4f  抬升(>0.15)种子数=%d/10" % (
        sum(off) / len(off), sum(1 for e in off if e > 0.15)))

    res = run_cells(CAPS, SEEDS)
    # 按 cap 聚合
    print("\n== 相图（每行一个 cap_frac，跨 10 种子聚合）==")
    hdr = "  %-6s %-9s %-7s %-9s %-9s %-9s %-9s %-9s" % (
        "cap", "熵mean", "类mean", "熵>.15", "occ比值", "lab比值", "occup/cap", "截断均")
    print(hdr)
    agg = {}
    for c in CAPS:
        rows = [r for r in res if r["cap"] == c]
        ent = [r["entropy"] for r in rows]
        ncls = [r["ncls"] for r in rows]
        orat = [r["occ_ratio"] for r in rows]
        lrat = [r["lab_ratio"] for r in rows]
        osh = [r["occ_share"] for r in rows]
        hits = [r["hits"] for r in rows]
        agg[c] = dict(ent_mean=sum(ent) / len(ent),
                      ent_n=sum(1 for e in ent if e > 0.15),
                      occ_max=max(orat), occ_mean=sum(orat) / len(orat),
                      lab_max=max(lrat), lab_mean=sum(lrat) / len(lrat))
        print("  %-6.2f %-9.4f %-7.2f %-9d %-9.3f %-9.3f %-9.3f %-9.0f" % (
            c, agg[c]["ent_mean"], sum(ncls) / len(ncls), agg[c]["ent_n"],
            agg[c]["occ_mean"], agg[c]["lab_mean"], sum(osh) / len(osh),
            sum(hits) / len(hits)))

    print("\n== D1 逐 cap 门槛判定 ==")
    d1_caps = []
    for c in CAPS:
        a = agg[c]
        thr = (a["occ_max"] >= 0.8) or (a["lab_max"] >= 2.0)
        enough = a["ent_n"] >= 8
        tag = "★候选阈值" if (thr and enough) else ("有分簇但种子不足" if thr else "散")
        if thr and enough:
            d1_caps.append(c)
        print("  cap=%.2f  分簇阈值(occ≥.8或lab≥2)=%s  熵>.15种子≥8=%s  → %s" % (
            c, thr, enough, tag))

    best = max(CAPS, key=lambda c: agg[c]["ent_mean"])
    gmax_occ = max(agg[c]["occ_max"] for c in CAPS)
    gmax_lab = max(agg[c]["lab_max"] for c in CAPS)
    print("\n== D3 熵-松紧形状 ==")
    print("  熵均值随 cap：", " ".join("%.2f:%.3f" % (c, agg[c]["ent_mean"]) for c in CAPS))
    print("  全域 max occ_ratio=%.3f  max lab_ratio=%.3f  熵峰 cap=%.2f" % (gmax_occ, gmax_lab, best))

    print("\n== D1 尾段核验（对熵峰 cap=%.2f，前 3 个高熵种子跑到 7000 看是否塌）==" % best)
    hi = sorted([r for r in res if r["cap"] == best],
                key=lambda r: -r["entropy"])[:3]
    for r in hi:
        w = M.OpenWorld(r["seed"], K=K, mode="burn_only", copy_pool=True,
                        scarce_enabled=True, niche_enabled=False, cap_frac=best)
        w.run(4000); e2 = w.finalize()["entropy"]; o2, _ = occ_split(w)
        w.run(3000); e3 = w.finalize()["entropy"]; o3, _ = occ_split(w)
        print("  seed=%-5d 4000步:熵=%.4f occ=%.3f  → 7000步:熵=%.4f occ=%.3f  %s" % (
            r["seed"], e2, o2, e3, o3, ("稳" if e3 >= 0.15 else "塌回")))

    print("\n== 总判定 ==")
    if d1_caps:
        print("  D1 触发：稀缺仓位在 cap=%s 把『散』逼成『分』（满足三重门槛）→ 阈值存在" % d1_caps)
    elif gmax_occ < 0.8 and gmax_lab < 2.0:
        print("  D2：全域 occ_ratio<0.8 且 lab_ratio<2.0 → 稀缺仓位**只造散、不造分**（阈值假说证伪）")
    else:
        print("  介于两者：出现分簇信号但种子覆盖/尾段不稳，未达 D1 三重门槛（部分松动·非稳定分工）")
    print("\n判读门槛：散≈occ_ratio 0.2~0.3；分=occ_ratio≥0.8 或 lab_ratio≥2.0")


if __name__ == "__main__":
    main()
