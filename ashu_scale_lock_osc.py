# -*- coding: utf-8 -*-
"""ashu_scale_lock_osc.py · 阿枢 · 2026-12-06 (工作脚手架 · §七十二之后的新刀)

背景: §六十四 把 §六十一 那批"平台"拖到 40000 步,10 颗分成三堆——5 死平 / 3 慢漂 /
      **2 颗"振荡守住"(31/313)**:31 标签熵 0.580→0.500→0.476 非单调、313 0.611→0.596→0.562,
      在带里来回摆、绕稳定值抖,§六十四 判"也算守住"。
      但 §六十六 的细尺 + §六十七 的 pin 只测了那 7 颗死平/粗eps锁,**从没上过这 2 颗振荡种子**。
      §六十六/六十七 已证明:off 臂"标签熵/方向平"往往是 raw‖w‖ 撞进 act()=clip 饱和区、
      classify 硬阈值把标签焊死造成的【假死】(平),幅值 dnorm 才是 ‖Δw‖ 的主量,方向 ddir≈0.002。

本刀要问的问题(31/313 专属): §六十四 看到的"标签熵来回振荡",到底住在哪一度量?
  是【信念方向 udisp 自己在环转】(真·极限环/非单调吸引子),
  还是【raw‖w‖ 幅值漂移把 classify 硬阈值上的标签来回掀】(§66/§67 那类幅值伪影,只是表现为振荡)?

做法(不改引擎文件,复用 ashu_scale_lock.py 同一套运行期 pin 钩子):
  三臂 × {31,313} @ β=2.0/ε=0.5,都 warm 到 t=12000(off 与 pin 此刻完全同态、同 RNG 流):
    · off  : 不干预 —— 应逐值复现 §六十四 那颗振荡世界(见下"完整性锚")。
    · pin3 : 从 12000 起每步把 ‖w‖ 重标定到 3.0(中度去饱和)。
    · pin1 : 同上摁到 1.0(强力去饱和,逼 act 回 graded 区)。
  每 500 步记: ent / udisp / rdisp / meannorm / dnorm(幅值漂移) / ddir(方向漂移)。

跑前钉死的可证伪判据(看 pin1/pin3 相对 off,以及 off 自身 udisp vs ent 谁在动):
  (H_amp)  幅值伪影说: off 臂 ent 在摆、但 off 臂 udisp 全程近平(Δudisp 小)且 off ddir≈0.002 量级
           (同 §六十七死平),dnorm 大 => 振荡住在 raw‖w‖/标签阈值,不在方向。
           **预测: pin 把 ‖w‖ 摁平后,31/313 的 ent 振荡应显著减弱/趋于稳**(振幅收窄或转单调)。
  (H_cycle) 真极限环说: off 臂 udisp 本身就随 12k→40k 来回摆,且 pin 后 ddir 仍大(不像死平那样
           仅 0.002)、ent 在 pin 下【照样振】不塌不静 => 信念方向确在环转,pin 治不了(它是世界动力学,非尺度伪影)。
  (H_mask)  掩盖塌缩说: pin 后 31/313 不但不摆,反而单调滑向 udisp 缩/ent 坠向 0(同 §六十七 B₁ 塌缩型)
           => "振荡守住"其实盖着一条缓慢往信念吸引子滑的趋势,来回摆只是噪声,多样性是暂态。
  三判据可叠合,以"pin 后 ent 振幅变化方向 + off/pin 的 ddir 与 Δudisp 谁在动"区分。

完整性锚(跑后必核,对不上则结论不 transfer):
  off 臂 seed31 ent@{12000,20000,40000} ≈ §六十四 (0.580, 0.500, 0.476)
  off 臂 seed313 ent@{12000,20000,40000} ≈ §六十四 (0.611, 0.596, 0.562)

只 open / K=6 / copy_pool=False;不判生命/意识、绝不外推真实市场/宇宙;消遣沙盘。
"""
from __future__ import annotations
import os, sys, json, io, math
import multiprocessing as mp

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

K = 6
MODE = "open"
STEPS = 40000
LATE_FROM = 12000
EVERY = 500
PROCS = 6
OUT = "ashu_scale_lock_osc_res.json"

# §六十四 判"振荡守住"的两颗,原始条件 β=2.0 / ε=0.5
SEEDS = [
    (31,  2.0, 0.5, "§64振荡31 0.580->0.476"),
    (313, 2.0, 0.5, "§64振荡313 0.611->0.562"),
]
ARMS = [("off", None), ("pin3", 3.0), ("pin1", 1.0)]
JOBS = [(sd, be, ep, tag, arm, S) for (sd, be, ep, tag) in SEEDS for (arm, S) in ARMS]

# §六十四 off 复现锚(判 transferable 用)
ANCHOR = {31: {12000: 0.580, 20000: 0.500, 40000: 0.476},
          313: {12000: 0.611, 20000: 0.596, 40000: 0.562}}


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


def job(args):
    """off 与 pin 都走 run(EVERY) 分块;pin 由实例属性 w.step 包装的钩子每步内联执行。"""
    import ashu_market_crowdpay as M
    seed, beta, eps, tag, arm, S = args
    NF = M.NF

    W = M.OpenWorld(seed, K=K, mode=MODE, copy_pool=False,
                    cp_enabled=True, cp_beta=beta, cp_eps=eps)

    def _pin_now(w):
        for a in w.agents:
            nn = _norm(a.w) + 1e-12
            sc = S / nn
            for i in range(NF):
                a.w[i] *= sc

    W.run(LATE_FROM)

    if arm.startswith("pin"):
        _pin_now(W)
        _orig = W.step
        def _wrapped(_o=_orig, _w=W):
            _o()
            _pin_now(_w)
        W.step = _wrapped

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
    cur = LATE_FROM
    r, pN, pU = snap(cur, None, None)
    recs.append(r)
    while cur < STEPS:
        nxt = min(cur + EVERY, STEPS)
        W.run(nxt - cur); cur = nxt
        r, pN, pU = snap(cur, pN, pU)
        recs.append(r)
    return {"seed": seed, "beta": beta, "eps": eps, "tag": tag,
            "arm": arm, "S": S, "recs": recs}


def _save(buf):
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(buf, fh, ensure_ascii=False, indent=1)


def main():
    print("SCALE-LOCK-OSC: %d worlds (2 振荡种子 x3 arms), pin from %d -> %d, every %d, procs=%d"
          % (len(JOBS), LATE_FROM, STEPS, EVERY, PROCS), flush=True)
    buf = []
    with mp.Pool(processes=PROCS) as pool:
        for res in pool.imap_unordered(job, JOBS):
            buf.append(res)
            _save(buf)
            print("done %d/%d seed=%s arm=%s"
                  % (len(buf), len(JOBS), res["seed"], res["arm"]), flush=True)
    _save(buf)

    # 完整性锚:off 臂复现 §六十四?
    print("\n=== ANCHOR CHECK (off 臂 vs §六十四) ===", flush=True)
    off = {r["seed"]: {x["t"]: x["ent"] for x in r["recs"]} for r in buf if r["arm"] == "off"}
    for sd, pts in ANCHOR.items():
        for t, want in pts.items():
            got = off.get(sd, {}).get(t, None)
            flag = "OK" if (got is not None and abs(got - want) < 0.02) else "MISMATCH"
            print("  seed%-4d t=%-6d §64=%.3f  off=%.4f  %s" % (sd, t, want, got if got is not None else -1, flag), flush=True)
    print("SAVED", OUT, flush=True)


if __name__ == "__main__":
    main()
