# -*- coding: utf-8 -*-
"""ashu_scale_lock.py · 阿枢 · 2026-12-05 (工作脚手架)

§六十六 量到:"死平"种子标签熵/方向纹丝不动,可原始 w 幅值每颗翻近三倍、
每 500 步 ‖Δw‖ 稳定 14–67 一路不收敛。机制假说:act()=clip(w·feat,-1,1)、
学习更新 w+=g·x 无衰减无归一化 → ‖w‖ 撞进 score≫1 的【深度饱和区】
(smoke: step3000 处平均 ‖w‖≈227, clip 只到 ±1), act 退化成 sign(w·feat)
bang-bang,幅值再涨也不改动作;classify 又拿 raw w 硬阈值(±0.05/0.08)贴名
→ 幅值一大标签焊死。=> 那批"真·混合 ESS 不动点"多半只是"尺度失控+clip 饱和"
冻出来的【假死】?

这一刀做因果实验(不改引擎文件,只在运行期用实例属性把 w.step 包一层):
  三臂 × 7 颗死平种子,都先跑到 t=12000(off 与 pin 此刻完全同态,同 RNG 流):
    · off  : 不干预(对照,复刻 §六十六)。
    · pin3 : 从 12000 起,每步把每个 agent 的 ‖w‖ 重标定为常数 3.0(中度去饱和)。
    · pin1 : 同上,摁到 1.0(强力去饱和,逼 act 回到 graded 区)。
  每 500 步记录:
    ent      = classify(原始 w) 标签熵(raw 阈值,受尺度污染,仅对照)
    udisp    = 单位化 w 的两两 L1 均 —— 【尺度无关的方向分散度·主判据】
    rdisp    = 原始 w 的两两 L1 均
    meannorm = 平均 ‖w‖(off 该持续涨、pin 应被摁平)
    dnorm    = 本 500 步窗 mean|‖w(t)‖-‖w(t-500)‖| —— 【幅值漂移】
    ddir     = 本 500 步窗 mean‖unit_w(t)-unit_w(t-500)‖₂ —— 【方向漂移】

跑前说死的可证伪判据(看 pin1/pin3 相对 off 在 12k→40k 的 udisp 变化):
  (A) 真·尺度稳健:pin 臂 udisp 与 off 一样平(|Δudisp| < 0.05)、多族方向不塌
      => "多样性住在方向、与尺度无关"坐实(§六十六伪影论加固)。
  (B) 饱和假死:off udisp 也平,但 pin 臂 udisp 显著移动/收拢 或 ent 破 0.3 下坠
      => "死平"是被 clip 饱和冻住,抽掉失控尺度后信念重新蠕行(ESS 被掩盖非缺席)。
  (C) 反直觉:pin 臂反而塌成单族(off 却多样)=> 失控幅值在【阻止】塌缩,另找解释。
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
PROCS = 12
OUT = "ashu_scale_lock_res.json"

SEEDS = [
    (13, 2.0, 0.5, "§64死平0.476"),
    (53, 2.0, 0.5, "§64死平0.325"),
    (97, 2.0, 0.5, "§64死平0.673"),
    (383, 2.0, 0.5, "§64死平0.423"),
    (419, 2.0, 0.5, "§64死平0.657"),
    (521, 2.0, 1.0, "§65粗eps0.647"),
    (887, 2.0, 1.0, "§65粗eps0.325"),
]
ARMS = [("off", None), ("pin3", 3.0), ("pin1", 1.0)]
JOBS = [(sd, be, ep, tag, arm, S) for (sd, be, ep, tag) in SEEDS for (arm, S) in ARMS]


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

    # warm 段(0→12000)off/pin 完全同态,同 RNG 流;pin 钩子在 12000 之后才装上
    W.run(LATE_FROM)

    if arm.startswith("pin"):
        _pin_now(W)  # 12000 处先把尺度摁到 S(方向不动,幅值骤缩)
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
    print("SCALE-LOCK v2: %d worlds (7 seeds x3 arms), pin from %d -> %d, every %d, procs=%d"
          % (len(JOBS), LATE_FROM, STEPS, EVERY, PROCS), flush=True)
    buf = []
    with mp.Pool(processes=PROCS) as pool:
        for res in pool.imap_unordered(job, JOBS):
            buf.append(res)
            _save(buf)
            print("done %d/%d seed=%s arm=%s"
                  % (len(buf), len(JOBS), res["seed"], res["arm"]), flush=True)
    _save(buf)
    print("SAVED", OUT, flush=True)


if __name__ == "__main__":
    main()
