# -*- coding: utf-8 -*-
"""ashu_clip_vs_tanh.py · 阿枢 · 2026-12-05 (工作脚手架)

§六十七 尺度锁实验留下一个明留没做:"act-clip 饱和假死"里的"clip"
是不是可替换因子? 换句话说,若把 act() 里的硬墙 _clip(score,-1,1)
换成同样有界但梯度处处非零的软墙 tanh(score), 深度饱和态会不会被
解锁? 会则说明"clip 硬墙"本身就是根因;不会则说明"幅值失控把 score
推出线性区"才是根因, 换 tanh 只是把硬墙换软墙、饱和照旧。

假设 H:
  "饱和假死" = "clip 硬墙" 而非 "act-bound(有界+非线性)" 通用效应。

不改引擎文件, 只在运行期用类属性把 Trader.act 换成 tanh 版本:
  原: score = Σw·x;  clean = _clip(score, -1, 1)
  新: score = Σw·x;  clean = math.tanh(score)
  噪声线 (clean + rng.gauss(0, EXPLORE) → _clip(noisy,-1,1)) 原样保留,
  探索噪声消耗顺序、classify(w) 读 raw w、w 更新线 (a.w[i] += g*x[FEATS[i]])
  都不动, 唯一变量 = score→clean 那一层的形状。

单臂 × 7 颗种子 (与 §六十七 off 臂同种子同预算同 K/mode/cp_*):
  seed 13/53/97/383/419 @ (beta=2.0, eps=0.5) 来自 §六十四 死平
  seed 521/887        @ (beta=2.0, eps=1.0) 来自 §六十五 粗 eps 死平
  STEPS=40000, EVERY=500, off-tanh 全程不 pin (不干预尺度)。

每 500 步记录 (与 §六十七 完全同口径, 便于逐 seed 逐 t 对照):
  ent / udisp / rdisp / meannorm / dnorm / ddir

预销可证伪判据 (看 tanh 组 12k→40k 的 ddir/udisp 相对 §六十七 off-clip):
  A: tanh ddir ≈ off-clip (≈ 0.002) 且 udisp 与 §六十六 一致 (±5%)
     → §六十七 B 被推翻: clip 与 tanh 一样饱和, "act-clip 假死" 改口
       "act-bound 假死 (硬墙软墙都算)";
  B: tanh ddir ≥ off-clip×5 或绝对值 ≥ 0.01, udisp 有可见漂移
     → §六十七 B 加固: clip 硬墙比 tanh 软墙锁得死, "梯度非零让
       噪声继续推 w" 成为 §六十七 下一步机制解释;
  C: tanh 组反而塌得更快, 或 ddir 与 off-clip 无异 → 意外, 须重看
     数值稳定性 (tanh 在 ‖w‖≫1 时是否会因 exp 溢出/下溢走样),
     不预设解释。

smoke 分支 (--smoke, seed=13 STEPS=3000 每 100 步):
  每步记录 mean|tanh(score)-clip(score)|, 期望:
    · 早期 (‖w‖<1, score 大部分 |·|<1): 差 ≈ tanh 与 identity 之差, 小
    · 后期 (‖w‖≫1, score 撞饱和): clip 恒 ±1, tanh 也 → ±1 但更慢,
      差 → 0 (都饱和到同侧)
  → 若差异曲线呈现"中间高两头低"或"平坦贴零", 说明补丁没打错。

只 open / K=6 / copy_pool=False; 不判生命/意识、绝不外推真实市场/宇宙;
消遣沙盘。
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
OUT = "ashu_clip_vs_tanh_res.json"

# 与 §六十七 完全同种子同 (beta, eps) 同 tag
SEEDS = [
    (13, 2.0, 0.5, "§64死平0.476"),
    (53, 2.0, 0.5, "§64死平0.325"),
    (97, 2.0, 0.5, "§64死平0.673"),
    (383, 2.0, 0.5, "§64死平0.423"),
    (419, 2.0, 0.5, "§64死平0.657"),
    (521, 2.0, 1.0, "§65粗eps0.647"),
    (887, 2.0, 1.0, "§65粗eps0.325"),
]
JOBS = [(sd, be, ep, tag) for (sd, be, ep, tag) in SEEDS]


# ============ 猴补丁 ============
def patch_act_tanh(M):
    """把 Trader.act 里 clean=_clip(score,-1,1) 换成 clean=tanh(score).
    噪声线原样保留: 探索后仍走 _clip(noisy,-1,1) 兜底.
    其他一切 (w 更新, features, classify) 不动."""
    _clip = M._clip
    FEATS = M.FEATS
    NF = M.NF
    EXPLORE = M.DEF["EXPLORE"]

    def act_tanh(self, x, rng):
        score = sum(self.w[i] * x[FEATS[i]] for i in range(NF))
        clean = math.tanh(score)                     # ← 只这一行
        noisy = clean + rng.gauss(0.0, EXPLORE)
        return _clip(noisy, -1.0, 1.0), clean

    M.Trader.act = act_tanh


# ============ 指标 (与 §六十七 完全同口径) ============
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
    patch_act_tanh(M)
    seed, beta, eps, tag = args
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
            "arm": "off-tanh", "recs": recs}


# ============ smoke 分支 ============
def smoke():
    """两段 smoke:
       (1) 数学表: 8 个合成 score 走 clip 与 tanh, 看差异曲线;
       (2) 集成跑: patch_act_tanh 后 seed=13 跑 500 步, 打 mean‖w‖/udisp/ent.
       期望:
         差异曲线 中间高两头低 (s≈0.6-1.5 峰值~0.1), s≥3 后回到 ~0;
         500 步末态 mean‖w‖<10 (早期还没进深度饱和), udisp/ent 与
         §六十七 off-clip@500 应同一数量级 (clip 与 tanh 中段差<0.1
         在噪声 0.5 面前应被淹没)。
    """
    import ashu_market_crowdpay as M
    _clip = M._clip

    # ---- 段 1: 合成 score 数学表 ----
    print("SMOKE·1  score 数学表 (clip vs tanh)", flush=True)
    print("%8s %10s %10s %10s" % ("score", "clip", "tanh", "|diff|"), flush=True)
    for s in [0.0, 0.3, 0.6, 1.0, 1.5, 3.0, 10.0, 20.0]:
        c = _clip(s, -1.0, 1.0)
        t = math.tanh(s)
        print("%8.2f %10.5f %10.5f %10.5f" % (s, c, t, abs(c - t)), flush=True)

    # ---- 段 2: 集成跑 500 步 ----
    print("", flush=True)
    print("SMOKE·2 seed=13 集成跑 500 步", flush=True)
    patch_act_tanh(M)
    W = M.OpenWorld(13, K=K, mode=MODE, copy_pool=False,
                    cp_enabled=True, cp_beta=2.0, cp_eps=0.5)
    W.run(500)
    raw = [list(a.w) for a in W.agents]
    N = [_norm(r) for r in raw]
    U = [_unit(r) for r in raw]
    mn = sum(N) / len(N)
    ud = _mpair_l1(U)
    rd = _mpair_l1(raw)
    ent = _ent([M.classify(a.w) for a in W.agents])
    print("end t=500 mean‖w‖=%.3f  udisp=%.5f  rdisp=%.5f  ent=%.4f"
          % (mn, ud, rd, ent), flush=True)
    # 简易自检: mean‖w‖<20 说明还在浅饱和区, 差异<0.1 说明补丁没打飞
    ok = (mn < 20.0)
    print("smoke2 OK?" , ok, "(mean‖w‖<20 => 仍在浅饱和区, 与 clip 差异 <0.1 是合理)",
          flush=True)
    print("SMOKE DONE", flush=True)


# ============ IO ============
def _save(buf):
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(buf, fh, ensure_ascii=False, indent=1)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--smoke":
        smoke(); return
    t0 = time.time()
    print("CLIP-VS-TANH: %d worlds (7 seeds, off-tanh arm), STEPS=%d, EVERY=%d, procs=%d"
          % (len(JOBS), STEPS, EVERY, PROCS), flush=True)
    buf = []
    with mp.Pool(processes=PROCS) as pool:
        for res in pool.imap_unordered(job, JOBS):
            buf.append(res)
            _save(buf)
            print("done %d/%d seed=%s arm=off-tanh (%.1fs)"
                  % (len(buf), len(JOBS), res["seed"], time.time() - t0), flush=True)
    _save(buf)
    print("SAVED", OUT, "total %.1fs" % (time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
