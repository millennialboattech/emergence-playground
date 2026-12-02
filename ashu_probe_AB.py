# -*- coding: utf-8 -*-
"""
ashu_probe_AB.py — §四十七 两个小实验，多进程并行一次跑完。

A) pat=300 那根刺：burn_only 下密集扫 patience，逐个种子记录熵/类数，
   并做 开模仿 vs 关模仿 对照 → 判"换血偶发多样"到底是稳性还是运气种子+模仿瞬分叉。
B) 供给端拆锁：把 IPO 体质池从 4 模板 → 5 内置 → 36 点稠密网格(近连续供给)，
   同样开/关模仿 → 判"多样性塌"有多少来自"模板太少"。

不改 ashu_market_renew.py；只读诊断、不推仓库。作者：阿枢  2026-07-... 2026-12-02
"""
import io, os, sys, math, statistics as st
from multiprocessing import Pool
import ashu_market_renew as R

# —— 模块级注入 6x6 稠密体质网格(worker 导入时即执行) ——
GRID = []
for ie in range(6):
    for ir in range(6):
        nm = "g%d%d" % (ie, ir)
        R.TEMPLATES[nm] = (round(0.1 * ie, 3), round(0.1 * ir, 3))
        GRID.append(nm)

POOLS = {
    "base4": ("健", "稳", "慢烧", "快烧"),
    "all5":  ("健", "稳", "慢烧", "快烧", "空"),
    "grid36": tuple(GRID),
}

K, MODE, ROUNDS = 6, "burn_only", 4000
SEEDS = [42, 43, 7, 11, 5, 21, 99, 123, 17, 55]
PATS = [250, 280, 300, 320, 350]


def job(args):
    pool_name, copy_pool, patience, seed = args
    names = POOLS[pool_name]
    d = R.run_renew(seed=seed, K=K, mode=MODE, rounds=ROUNDS,
                    copy_pool=copy_pool, relist_enabled=True,
                    relist_patience=patience, ipo_pool=names)
    return (pool_name, copy_pool, patience, seed,
            d["entropy"], d["num_classes"], d["num_alive"], d.get("n_relist", 0),
            d["gini"], d["top_excess"], d.get("coherent_ratio", 0.0))


def agg(rows):
    n = len(rows) or 1
    ents = [r[4] for r in rows]
    return {
        "mean_ent": sum(ents) / n, "mean_nc": sum(r[5] for r in rows) / n,
        "alive": sum(r[6] for r in rows) / n, "relist": sum(r[7] for r in rows) / n,
        "gini": sum(r[8] for r in rows) / n, "top": sum(r[9] for r in rows) / n,
        "coh": sum(r[10] for r in rows) / n,
        "min_ent": min(ents) if ents else 0.0, "max_ent": max(ents) if ents else 0.0,
        "n_pos_ent": sum(1 for e in ents if e > 0.05),
        "per_seed": {r[3]: round(r[4], 3) for r in rows},
    }


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    # 组装任务
    tasks = []
    # A: base4 密 patience × 开/关模仿 × 全种子
    for cp in (True, False):
        for pt in PATS:
            for s in SEEDS:
                tasks.append(("base4", cp, pt, s))
    # B: 三档供给池 × 开/关模仿 × pat=300 × 全种子
    for cp in (True, False):
        for pn in ("base4", "all5", "grid36"):
            for s in SEEDS:
                tasks.append((pn, cp, 300, s))
    print("并行跑 %d 个 4000 步 run…(12 核)" % len(tasks)); sys.stdout.flush()
    with Pool(min(12, os.cpu_count() or 4)) as p:
        out = p.map(job, tasks, chunksize=2)
    print("\n" + "=" * 100)
    print("小实验 A · pat=300 那根刺 · burn_only 密 patience 扫(每格 %d 种子)" % len(SEEDS))
    print("=" * 100)
    for cp in (True, False):
        print("\n【%s模仿】" % ("开" if cp else "关"))
        print("  pat    平均熵  熵min~max  类数  有多样种子  存活/盘 IPO   基尼   top   钱/价值")
        for pt in PATS:
            rows = [r for r in out if r[0] == "base4" and r[1] == cp and r[2] == pt]
            a = agg(rows)
            print("  %-5d  %.4f  %.3f~%.3f  %.2f   %d/%d        %.1f/%d  %.1f  .%03d  %.3f  %.3f"
                  % (pt, a["mean_ent"], a["min_ent"], a["max_ent"], a["mean_nc"],
                     a["n_pos_ent"], len(rows), a["alive"], K, a["relist"],
                     int(a["gini"]*1000), a["top"], a["coh"]))
            print("        逐种子熵:", a["per_seed"])
    print("\n" + "=" * 100)
    print("小实验 B · 供给端拆锁 · burn_only pat=300(每池 %d 种子)" % len(SEEDS))
    print("=" * 100)
    for cp in (True, False):
        print("\n【%s模仿】" % ("开" if cp else "关"))
        print("  供给池     平均熵  熵min~max  类数  有多样种子  存活/盘  IPO   基尼   top   钱/价值")
        for pn in ("base4", "all5", "grid36"):
            rows = [r for r in out if r[0] == pn and r[1] == cp and r[2] == 300]
            a = agg(rows)
            print("  %-9s  %.4f  %.3f~%.3f  %.2f   %d/%d        %.1f/%d   %.1f  .%03d  %.3f  %.3f"
                  % (pn, a["mean_ent"], a["min_ent"], a["max_ent"], a["mean_nc"],
                     a["n_pos_ent"], len(rows), a["alive"], K, a["relist"],
                     int(a["gini"]*1000), a["top"], a["coh"]))
            print("        逐种子熵:", a["per_seed"])


if __name__ == "__main__":
    main()
