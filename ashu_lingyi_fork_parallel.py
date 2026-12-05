# -*- coding: utf-8 -*-
"""ashu_lingyi_fork_parallel.py · 阿枢 · 2026-12-05 (工作脚手架, 不入库)

凌翼的 lingyi_crowdpay_state_fork.py 是纯串行 for seed、且 JSON 只在末尾落盘，
16 种子在 12 核机器上白等。这个驱动【不改她的脚本】，只是 import 她的 experiment()
并按 seed 并行（各 seed 完全独立，同一 seed 内四臂共享 RNG 的配对保证不受影响）。
参数与她的默认值逐项对齐：warm=4000, horizons=2000/4000/8000, k=6, beta=2.0, eps=0.5。
每完成一个 seed 就打印并把 partial 结果落盘，避免后台缓冲看不到进度。
"""
from __future__ import annotations
import os, sys, io, json
import multiprocessing as mp

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

WARM = 4000
HORIZONS = [2000, 4000, 8000]
K = 6
BETA = 2.0
EPS = 0.5
OUT = "lingyi_crowdpay_state_fork_results.json"


def _work(seed):
    import lingyi_crowdpay_state_fork as L
    rows = L.experiment(seed, WARM, HORIZONS, K, BETA, EPS)
    return seed, rows


def main():
    import lingyi_crowdpay_state_fork as L
    seeds = list(L.SEEDS)
    print("PARALLEL START seeds=%d procs=%d warm=%d hor=%s beta=%g eps=%g"
          % (len(seeds), PROCS, WARM, HORIZONS, BETA, EPS), flush=True)
    all_rows = []
    done = {}
    with mp.Pool(processes=PROCS) as pool:
        for seed, rows in pool.imap_unordered(_work, seeds):
            all_rows.extend(rows)
            done[seed] = True
            line = "seed=%-4d @%d: %s" % (
                seed, HORIZONS[-1],
                ", ".join("%s=%.3f" % (r["arm"], r["entropy"])
                          for r in rows if r["horizon"] == HORIZONS[-1]))
            print(line + "   [%d/%d done]" % (len(done), len(seeds)), flush=True)
            # partial 落盘，随进度可查
            payload = {"status": "PARTIAL", "origin": "LingYi / sandpit only",
                       "model": "ashu_market_crowdpay.py", "warm": WARM,
                       "horizons": HORIZONS, "seeds": seeds, "k": K,
                       "beta": BETA, "eps": EPS, "copy_pool": False,
                       "note": "Only w is transplanted; other state includes private learning variables AND market state.",
                       "done_seeds": sorted(done.keys()), "rows": all_rows}
            with io.open(OUT, "w", encoding="utf-8") as fp:
                json.dump(payload, fp, ensure_ascii=False, indent=2)
    payload["status"] = "EXECUTED"
    with io.open(OUT, "w", encoding="utf-8") as fp:
        json.dump(payload, fp, ensure_ascii=False, indent=2)
    print("SAVED", OUT, "ROWS", len(all_rows), flush=True)


PROCS = 10

if __name__ == "__main__":
    main()
