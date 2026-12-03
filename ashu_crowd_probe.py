# -*- coding: utf-8 -*-
"""
ashu_crowd_probe.py · 阿枢 · 2026-12-03（§五十六 追加核验，纯诊断不入库）
问：F5「免疫」会不会只是我没把参数推够？
  (a) 极端 λ(2/5/10/20) × 极小 eps(0.02/0.05/0.10) 能否终于抬起熵？
  (b) 机制解释：塌缩态下平均拥挤度是否≈N-1（→ 税人人一样、自动抵消→排名退化回 equity）
"""
from __future__ import annotations
import io, os, math, importlib.util
from multiprocessing import Pool

here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("ashu_market_crowding", os.path.join(here, "ashu_market_crowding.py"))
C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)

K = 6
SEEDS = [42, 7, 99, 123, 8]
STEPS = 4000
MODES = ["open", "burn_only"]
EPSS = [0.02, 0.05, 0.10]
LAMS = [2.0, 5.0, 10.0, 20.0]

def unit(w):
    n = math.sqrt(sum(x * x for x in w)) + 1e-12
    return [x / n for x in w]

def avg_crowd(w, eps):
    ag = w.agents; un = [unit(a.w) for a in ag]; N = len(ag); tot = 0
    for i in range(N):
        for j in range(N):
            if i != j:
                tot += (sum(abs(un[i][d] - un[j][d]) for d in range(NF)) < eps)
    return tot / float(N)

NF = len(unit(C.OpenWorld(1, K=K).agents[0].w))

def cell(args):
    mode, eps, lam = args
    ents = []
    for sd in SEEDS:
        w = C.OpenWorld(sd, K=K, mode=mode, copy_pool=True,
                        crowd_enabled=True, crowd_lam=lam, crowd_eps=eps)
        w.run(STEPS)
        ents.append(w.finalize()["entropy"])
    return dict(mode=mode, eps=eps, lam=lam, ent=sum(ents) / len(ents),
                mx=max(ents))

def crowd_probe(args):
    mode, eps = args
    w = C.OpenWorld(42, K=K, mode=mode, copy_pool=True,
                    crowd_enabled=True, crowd_lam=20.0, crowd_eps=eps)
    w.run(STEPS)
    return dict(mode=mode, eps=eps, crowd=avg_crowd(w, eps), ent=w.finalize()["entropy"])

def main():
    print("=" * 100)
    print("§五十六 追加核验 · 极端 λ×小 eps 能否破熵？")
    print("=" * 100)
    cells = [(m, e, l) for m in MODES for e in EPSS for l in LAMS]
    with Pool(12) as p:
        out = p.map(cell, cells)
    print("  %-10s %-6s %-6s %-10s %-10s" % ("mode", "eps", "lam", "熵mean", "熵max"))
    for r in out:
        print("  %-10s %-6.2f %-6.1f %-10.4f %-10.4f" % (
            r["mode"], r["eps"], r["lam"], r["ent"], r["mx"]))
    print("  → 全域熵抬起的最大值 = %.4f（阈值 0.15）" % max(r["mx"] for r in out))
    print("\n== 机制核验：塌缩态平均拥挤度（N-1=59 为'人人全撞脸'）==")
    cp = [(m, e) for m in MODES for e in [0.02, 0.05, 0.10, 0.20]]
    for r in [crowd_probe(x) for x in cp]:
        print("  %-10s eps=%.2f  平均邻居数=%.1f  熵=%.3f" % (r["mode"], r["eps"], r["crowd"], r["ent"]))

if __name__ == "__main__":
    main()
