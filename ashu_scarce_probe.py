# -*- coding: utf-8 -*-
"""
ashu_scarce_probe.py · 阿枢 · 2026-12-03
§五十三 深挖探针：scarce 崩市里"熵 0→0.26"到底是 (a) 真形成"占位者 vs 抢不到者"
的策略分工，还是 (b) 只是吸引子松动、每个 agent 各走各的（散而不分）？
+ 尾段稳定性（防 §四十七 那种"单点撑起来"）+ 逐种子明细（防平均数掩盖）。

三问：
  Q1 按占位深度（各盘持仓排名平均）分 top-10 vs rest，两簇归一化 w 距离如何？
  Q2 熵是否**每个种子**都稳定抬到 0.15 以上（不是几个运气种子撑的）？
  Q3 熵在 4000→7000 步是否还稳（尾段持续 vs 短暂火花）？
纯诊断、不改仿真、不入库。
"""
from __future__ import annotations
import io, os, math, importlib.util

here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    "ashu_market_scarce", os.path.join(here, "ashu_market_scarce.py"))
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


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
    return tot / cnt


def centroid(ws):
    if not ws:
        return None
    NF = len(ws[0])
    return [sum(w[d] for w in ws) / len(ws) for d in range(NF)]


def q1_occupancy_split(w):
    """按"平均每盘持仓在 K 盘里的名次"分 top-10 vs rest（占位深度）"""
    K = w.K
    agents = w.agents
    p = w.p
    # 每盘按持仓降序 rank
    rank_sum = [0] * len(agents)
    for k in range(K):
        order = sorted(range(len(agents)),
                       key=lambda i: -agents[i].shares[k])
        for pos, idx in enumerate(order):
            rank_sum[idx] += pos
    avg_rank = [r / K for r in rank_sum]
    top_idx = sorted(range(len(agents)), key=lambda i: avg_rank[i])[:10]
    rest_idx = [i for i in range(len(agents)) if i not in top_idx]
    tu = [unit_norm(agents[i].w) for i in top_idx]
    ru = [unit_norm(agents[i].w) for i in rest_idx]
    within_top = dir_disp(tu)
    within_rest = dir_disp(ru)
    c1 = centroid(tu); c0 = centroid(ru)
    between = sum(abs(c1[d] - c0[d]) for d in range(len(c1))) if c1 and c0 else 0.0
    return {"within_top": within_top, "within_rest": within_rest,
            "between_top_rest": between}


def main():
    seeds = [42, 43, 7, 11, 5, 99, 123, 2024, 8, 17]
    K = 6
    print("=" * 100)
    print("§五十三 深挖探针 · scarce 是分工/散开/噪声？")
    print("=" * 100)
    print("\n== Q2 逐种子熵 · burn_only K=6 4000 步 ==")
    print("  %-6s %-10s %-10s %-10s %-10s" % ("seed", "off 熵", "scarce 熵", "off 类", "scarce 类"))
    ent_off = []; ent_sc = []
    for sd in seeds:
        wo = M.OpenWorld(sd, K=K, mode="burn_only", copy_pool=True,
                         scarce_enabled=False, niche_enabled=False)
        wo.run(4000)
        ro = wo.finalize()
        ws = M.OpenWorld(sd, K=K, mode="burn_only", copy_pool=True,
                         scarce_enabled=True, niche_enabled=False, cap_frac=0.15)
        ws.run(4000)
        rs = ws.finalize()
        ent_off.append(ro["entropy"]); ent_sc.append(rs["entropy"])
        print("  %-6d %-10.4f %-10.4f %-10d %-10d" % (
            sd, ro["entropy"], rs["entropy"],
            ro["num_classes"], rs["num_classes"]))
    print("  → 抬升种子数：scarce>0.15 的：%d/10；scarce>off+0.05 的：%d/10" % (
        sum(1 for e in ent_sc if e > 0.15),
        sum(1 for e, o in zip(ent_sc, ent_off) if e > o + 0.05)))

    print("\n== Q3 尾段稳定性 · burn_only scarce 熵 2000/4000/7000 步 ==")
    print("  %-6s %-10s %-10s %-10s" % ("seed", "t=2000", "t=4000", "t=7000"))
    for sd in seeds[:5]:
        w = M.OpenWorld(sd, K=K, mode="burn_only", copy_pool=True,
                        scarce_enabled=True, niche_enabled=False, cap_frac=0.15)
        w.run(2000); e1 = w.finalize()["entropy"]
        w.run(2000); e2 = w.finalize()["entropy"]
        w.run(3000); e3 = w.finalize()["entropy"]
        print("  %-6d %-10.4f %-10.4f %-10.4f" % (sd, e1, e2, e3))

    print("\n== Q1 按占位深度分簇 · top-10 占位者 vs rest · burn_only scarce ==")
    print("  %-6s %-14s %-14s %-14s" % ("seed", "w_top", "w_rest", "between"))
    for sd in seeds[:5]:
        w = M.OpenWorld(sd, K=K, mode="burn_only", copy_pool=True,
                        scarce_enabled=True, niche_enabled=False, cap_frac=0.15)
        w.run(4000)
        r = q1_occupancy_split(w)
        print("  %-6d %-14.4f %-14.4f %-14.4f" % (
            sd, r["within_top"], r["within_rest"], r["between_top_rest"]))

    print("\n判读：")
    print("  若 between >> within → 真形成'占位者 vs 抢不到者'的策略分工（罕见·大发现）")
    print("  若 between ≈ within → 只是吸引子松动、每个 agent 各走各的（散而不分）")
    print("  若尾段熵从>0.15 塌回 <0.05 → 短暂火花非稳态")


if __name__ == "__main__":
    main()
