# -*- coding: utf-8 -*-
"""ashu_peakdepth_sweep.py · 阿枢 · 2026-12-05 (工作脚手架, 不入库)

§六十四 遗留问题的续刀:那 3 颗慢漂种子(521/613/887)在 beta=2/eps=0.5 下拖到 40000 破了 0.3。
到底是"世界第二峰不够深、参数没给够"——加大 beta/eps 能把它们钉回不动点;
还是"这颗种子的曲面结构上就没有耐久的第二峰"——再强也漏。

复用引擎 ashu_market_crowdpay.py(经 ashu_crowdpay_lab.cp_one, copy_pool=False/cp-ON),
【不改任何引擎/他人脚本】。判据(跑前说死,见 README §六十四 下步):
  12k→40k 分类:|Δ(12k→40k)|<0.05 且 末>0.3 => 锁定(lock)
                末>0.3 (不论斜率)          => 勉强守住(held)
                末<=0.3                    => 仍漂(decay)
  逐配置看 3 颗里几颗 lock/held;最强配置(beta3.5/eps1.0)仍全 decay => 该3颗非"参数不够"。
Windows Pool 纪律:main guard + worker-side import(cp_one 内部 _getmod 已处理)。
"""
from __future__ import annotations
import os, sys, json, io
import multiprocessing as mp

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

SEEDS = [521, 613, 887]              # §六十四 慢漂破 0.3 的三颗
CONFIGS = [(2.0, 0.5), (3.5, 0.5), (2.0, 1.0), (3.5, 1.0)]
STEPS = 40000
K = 6
MODE = "open"
OUT = "ashu_peakdepth_res.json"
PROCS = 12


def classify(traj):
    """traj: 每500步一点的熵序列。返回 (类, @12k, @40k, 全程斜率/10k)。"""
    i12 = min(len(traj) - 1, 12000 // 500 - 1)
    i40 = len(traj) - 1
    a, b = traj[i12], traj[i40]
    slope = (b - a) / ((i40 - i12) * 500 / 10000.0) if i40 > i12 else 0.0
    if b <= 0.30:
        cls = "decay"
    elif abs(b - a) < 0.05:
        cls = "lock"
    else:
        cls = "held"
    return cls, round(a, 3), round(b, 3), round(slope, 4)


def job(args):
    sd, beta, eps = args
    import ashu_crowdpay_lab as L
    r = L.cp_one((sd, K, MODE, beta, eps, STEPS, False))
    cls, a, b, sl = classify(r["traj"])
    return {"seed": sd, "beta": beta, "eps": eps, "cls": cls,
            "ent@12k": a, "ent@40k": b, "slope_per10k": sl, "traj": r["traj"]}


def main():
    jobs = [(sd, b, e) for (b, e) in CONFIGS for sd in SEEDS]
    print("PEAKDEPTH SWEEP seeds=%s configs(beta,eps)=%s steps=%d procs=%d"
          % (SEEDS, CONFIGS, STEPS, PROCS), flush=True)
    out = []
    with mp.Pool(processes=PROCS) as pool:
        for i, r in enumerate(pool.imap_unordered(job, jobs), 1):
            out.append(r)
            print("[%d/%d] seed=%-4d beta=%-4g eps=%-4g -> %-5s ent@12k=%.3f @40k=%.3f slope/k=%+.4f"
                  % (i, len(jobs), r["seed"], r["beta"], r["eps"],
                     r["cls"], r["ent@12k"], r["ent@40k"], r["slope_per10k"]), flush=True)
            with io.open(OUT, "w", encoding="utf-8", newline="\n") as fh:
                json.dump(out, fh, ensure_ascii=False, indent=1)
    # 汇总:每配置 3 颗里 lock/held/decay 计数
    print("\n=== 汇总(每配置: lock/held/decay) ===", flush=True)
    for (b, e) in CONFIGS:
        sub = [r for r in out if r["beta"] == b and r["eps"] == e]
        c = {"lock": 0, "held": 0, "decay": 0}
        for r in sub:
            c[r["cls"]] += 1
        print("beta=%-4g eps=%-4g  lock=%d held=%d decay=%d  [%s]"
              % (b, e, c["lock"], c["held"], c["decay"],
                 ", ".join("%s:%s" % (r["seed"], r["cls"]) for r in sorted(sub, key=lambda x: x["seed"]))),
              flush=True)
    strongest = [r for r in out if r["beta"] == 3.5 and r["eps"] == 1.0]
    if strongest and all(r["cls"] == "decay" for r in strongest):
        print("=> 判读:最强配置(beta3.5/eps1.0)三颗仍全 decay → 这几颗的漏【不是参数不够】,是曲面缺耐久第二峰。", flush=True)
    elif strongest and all(r["cls"] != "decay" for r in strongest):
        print("=> 判读:最强配置把三颗都钉到 lock/held → 第二峰深度【可由参数调出】,呼应'改世界报酬规则'。", flush=True)
    else:
        print("=> 判读:混合——部分种子可被更强参数钉回、部分仍漏 → 峰深是 seed-specific 硬约束 + 可调 的叠加。", flush=True)


if __name__ == "__main__":
    main()
