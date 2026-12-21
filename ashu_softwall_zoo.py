# -*- coding: utf-8 -*-
"""ashu_softwall_zoo.py · 阿枢 · 2026-12-21 (工作脚手架)

§七十一 只拿 tanh 一种软墙, 就下了判语:
  "clip 硬墙的形状本身是维持多样性的共谋者, 不是被动受害者"
  (抽形状→塌; 抽幅值→复萌; 两干预方向相反)。
样本太薄: 一句"软墙→塌"只有一种墙撑着。

本刀换几种墙, 把"塌"这件事拆开问:
  (a) 是所有软墙的共性, 还是 tanh 独有?           → erf / tanh@0.5 / tanh@2
  (b) 若是软墙共性, 那"多软"(原点斜率)是不是旋钮?  → tanh@0.5 vs tanh@2
  (c) 复现性: erf 与 tanh 数学几乎同形, 应塌得一样 → erf≈tanh (否则有 bug)

唯一变量: Trader.act 里 score->clean 那一层的形状。
噪声线 (clean + rng.gauss → _clip(noisy,-1,1)) 原样保留, 与 §七十一 同规。
classify 读 raw w、w 更新线、探索噪声消耗顺序全不动。

臂 (arm):
  clip      : clean = _clip(score,-1,1)      基线, 复现 §六十七 off-clip
  tanh      : clean = math.tanh(score)       复现 §七十一 (锚)
  erf       : clean = math.erf(score)        与 tanh 几乎同形 → 复现性对照
  tanh@0.5  : clean = math.tanh(0.5*score)   原点斜率 0.5 (缓软墙)
  tanh@2    : clean = math.tanh(2.0*score)   原点斜率 2.0 (陡软墙)

种子: 与 §七十一 完全同 7 颗同 (beta,eps) 同 tag。
STEPS=40000, EVERY=500, off 全程不 pin。指标口径与 §六十七/七十一 逐字同。

预销可证伪判据 (看各软墙组 12k->40k 的 ddir/udisp 相对 §六十七 off-clip≈0.002):
  P1 软墙共性: erf/tanh@0.5/tanh@2 全塌 (ddir>=0.01 且 udisp 明显下降) ≈ tanh
     -> §七十一 成立且可推广到"任何软墙";
     推翻 = 任一软墙 ddir≈0.002 不塌 -> "塌"是 tanh 独有, §七十一 判语过泛。
  P2 斜率旋钮: tanh@2(陡) 比 tanh@0.5(缓) 更接近 clip 的冻结 (ddir 更小)
     -> 软度是连续旋钮;
     推翻 = 斜率两向 ddir 无系统差别 -> 斜率不是关键, 只有"硬/软"二值。
  P3 复现性: erf 与 tanh 的 ddir/udisp 曲线应同量级 (差<~2x)
     -> 无实现 bug;
     推翻 = erf 与 tanh 大相径庭 -> 数值/补丁有鬼, 结论作废重跑。

只 open / K=6 / copy_pool=False; 不判生命/意识、绝不外推; 消遣沙盘。
"""
from __future__ import annotations
import os, sys, json, io, math, time
import multiprocessing as mp

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

K = 6
MODE = "open"
STEPS = 40000
EVERY = 500
PROCS = 12
OUT = "ashu_softwall_zoo_res.json"

SEEDS = [
    (13, 2.0, 0.5, "§64死平0.476"),
    (53, 2.0, 0.5, "§64死平0.325"),
    (97, 2.0, 0.5, "§64死平0.673"),
    (383, 2.0, 0.5, "§64死平0.423"),
    (419, 2.0, 0.5, "§64死平0.657"),
    (521, 2.0, 1.0, "§65粗eps0.647"),
    (887, 2.0, 1.0, "§65粗eps0.325"),
]

ARMS = ["clip", "tanh", "erf", "tanh@0.5", "tanh@2"]

JOBS = [(sd, be, ep, tag, arm)
        for arm in ARMS
        for (sd, be, ep, tag) in SEEDS]


# ============ 墙函数工厂 ============
def make_act(M, arm):
    """返回一个 act(self,x,rng), 只改 score->clean 那层, 噪声线原样。"""
    _clip = M._clip
    FEATS = M.FEATS
    NF = M.NF
    EXPLORE = M.DEF["EXPLORE"]

    if arm == "clip":
        def wall(s): return _clip(s, -1.0, 1.0)
    elif arm == "tanh":
        def wall(s): return math.tanh(s)
    elif arm == "erf":
        def wall(s): return math.erf(s)
    elif arm == "tanh@0.5":
        def wall(s): return math.tanh(0.5 * s)
    elif arm == "tanh@2":
        def wall(s): return math.tanh(2.0 * s)
    else:
        raise ValueError("unknown arm " + arm)

    def act(self, x, rng):
        score = sum(self.w[i] * x[FEATS[i]] for i in range(NF))
        clean = wall(score)                          # ← 唯一变量
        noisy = clean + rng.gauss(0.0, EXPLORE)
        return _clip(noisy, -1.0, 1.0), clean
    return act


# ============ 指标 (与 §六十七/七十一 逐字同口径) ============
def _ent(labels):
    from collections import Counter
    n = len(labels); c = Counter(labels); e = 0.0
    for v in c.values():
        p = v / n
        if p > 0:
            e -= p * math.log(p)
    return round(e, 4)


def _mpair_l1(vecs):
    n = len(vecs)
    if n < 2:
        return 0.0
    s = 0.0; cnt = 0
    for i in range(n):
        vi = vecs[i]
        for j in range(i + 1, n):
            vj = vecs[j]
            s += sum(abs(vi[d] - vj[d]) for d in range(len(vi)))
            cnt += 1
    return s / cnt


def _norm(w):
    return math.sqrt(sum(x * x for x in w))


def _unit(w):
    nn = _norm(w) + 1e-12
    return [x / nn for x in w]


# ============ 主 job ============
def job(args):
    import ashu_market_crowdpay as M
    seed, beta, eps, tag, arm = args
    M.Trader.act = make_act(M, arm)
    NF = M.NF

    W = M.OpenWorld(seed, K=K, mode=MODE, copy_pool=False,
                    cp_enabled=True, cp_beta=beta, cp_eps=eps)

    def snap(cur, pN, pU):
        raw = [list(a.w) for a in W.agents]
        U = [_unit(r) for r in raw]
        N = [_norm(r) for r in raw]
        dnorm = ddir = 0.0
        if pN is not None:
            m = len(raw)
            dnorm = sum(abs(N[i] - pN[i]) for i in range(m)) / m
            ddir = sum(math.sqrt(sum((U[i][d] - pU[i][d]) ** 2
                                     for d in range(NF))) for i in range(m)) / m
        rec = {"t": cur,
               "ent": _ent([M.classify(a.w) for a in W.agents]),
               "udisp": round(_mpair_l1(U), 5),
               "rdisp": round(_mpair_l1(raw), 5),
               "meannorm": round(sum(N) / len(N), 4),
               "dnorm": round(dnorm, 5),
               "ddir": round(ddir, 6)}
        return rec, N, U

    recs = []
    cur = 0
    r, pN, pU = snap(cur, None, None)
    recs.append(r)
    while cur < STEPS:
        nxt = min(cur + EVERY, STEPS)
        W.run(nxt - cur); cur = nxt
        r, pN, pU = snap(cur, pN, pU)
        recs.append(r)
    return {"seed": seed, "beta": beta, "eps": eps, "tag": tag,
            "arm": arm, "recs": recs}


# ============ smoke ============
def smoke():
    import ashu_market_crowdpay as M
    _clip = M._clip
    print("SMOKE·1  各墙数学表 (score, clip, tanh, erf, tanh@0.5, tanh@2)", flush=True)
    print("%8s %8s %9s %9s %9s %9s" % ("score", "clip", "tanh", "erf", "tanh@.5", "tanh@2"), flush=True)
    for s in [0.0, 0.2, 0.5, 1.0, 2.0, 5.0, 20.0]:
        print("%8.2f %8.3f %9.5f %9.5f %9.5f %9.5f" % (
            s, _clip(s, -1, 1), math.tanh(s), math.erf(s),
            math.tanh(0.5 * s), math.tanh(2.0 * s)), flush=True)
    # 原点斜率自检: d/ds at 0
    print("原点斜率(数值): tanh≈1.0 erf≈1.128 tanh@0.5≈0.5 tanh@2≈2.0", flush=True)
    h = 1e-4
    for name, f in [("tanh", math.tanh), ("erf", math.erf),
                    ("tanh@0.5", lambda s: math.tanh(0.5 * s)),
                    ("tanh@2", lambda s: math.tanh(2.0 * s))]:
        print("  slope0 %s = %.4f" % (name, (f(h) - f(-h)) / (2 * h)), flush=True)

    print("", flush=True)
    print("SMOKE·2 每臂 seed=13 跑 400 步, 看 mean‖w‖/udisp/ent 同数量级(补丁没打飞)", flush=True)
    for arm in ARMS:
        M.Trader.act = make_act(M, arm)
        W = M.OpenWorld(13, K=K, mode=MODE, copy_pool=False,
                        cp_enabled=True, cp_beta=2.0, cp_eps=0.5)
        W.run(400)
        raw = [list(a.w) for a in W.agents]
        N = [_norm(r) for r in raw]; U = [_unit(r) for r in raw]
        print("  arm=%-9s mean‖w‖=%.2f udisp=%.4f ent=%.4f" % (
            arm, sum(N) / len(N), _mpair_l1(U),
            _ent([M.classify(a.w) for a in W.agents])), flush=True)
    print("SMOKE DONE", flush=True)


# ============ IO ============
def _save(buf):
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(buf, fh, ensure_ascii=False, indent=1)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--smoke":
        smoke(); return
    t0 = time.time()
    print("SOFTWALL-ZOO: %d worlds (5 arms x 7 seeds), STEPS=%d EVERY=%d procs=%d"
          % (len(JOBS), STEPS, EVERY, PROCS), flush=True)
    buf = []
    with mp.Pool(processes=PROCS) as pool:
        for res in pool.imap_unordered(job, JOBS):
            buf.append(res)
            _save(buf)
            print("done %d/%d seed=%s arm=%s (%.1fs)"
                  % (len(buf), len(JOBS), res["seed"], res["arm"], time.time() - t0), flush=True)
    _save(buf)
    print("SAVED", OUT, "total %.1fs" % (time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
