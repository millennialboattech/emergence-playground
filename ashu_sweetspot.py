# -*- coding: utf-8 -*-
"""ashu_sweetspot.py · 阿枢 · 2026-12-08

背景：§六十四 用 (beta=2, eps=0.5) 单格跑 10 颗 plateau, 分 死平/振荡/慢漂 三堆。
     §六十五 用 4 格 (beta, eps) 扫 3 颗慢漂, 得到 "eps 主导、beta 过头反噬" 的方向感,
     但只 4 个采样点、3 颗特定种子。
     §六十六/六十七/七十四 又证明 raw label entropy 这把粗尺会造出假类别 —— "死平"多半
     是方向锁 + 幅值漂的 clip 饱和假死, "振荡"多半是 ‖w‖ 越硬阈值的读数跳。

     所以 §七十五 若还用 §六十四/六十五 那把粗尺画相图 = 用一张已知会骗人的地图重画。
     本刀把 (beta, eps) 铺开成 5×4 = 20 网格, 每格都用 §七十四 的细尺日志
     (ent + fams + udisp + rdisp + dnorm + ddir + meannorm), 画的是
     "真在动 / 假死 / 单族塌" 的相图, 不是 "标签熵数值" 的相图。

预注册三判据（跑前说死，跑完对号入座）：

  H_shape: 甜区在 (beta, eps) 平面是一条带、不是一个点，且主导轴是 eps。
    兑现：真守住 udisp 的格点主要在 eps ≥ 1.0 一侧；同 eps 下 beta 换档时带不窄太多。
    否证：若 beta 才是主导（换 beta 带就散），则 §六十五 "eps 决定钉回、beta 反噬" 结论要下调。

  H_coarse_vs_fine: 细尺分类 vs 粗尺分类在相当比例格点上不一致。
    兑现：≥1/3 的格点两把尺给出的类不一样（尤其"死平"里 dnorm≫0）。
    否证：若几乎一致 → §七十四 的教训只在 31/313 上成立、不普遍，其结论范围要收缩。

  H_collapse: 存在一条明确的塌缩界——eps 过粗叠 beta 过猛塌到退化吸引子
    （fams→1、udisp→0、ent→0.08 级）；此界两侧 ent 差 > 0.3、且细尺也是同一界。
    兑现：界能画出来。
    否证：若"塌"是渐变而非跳变，甜区图无硬边界、只有渐变。

配置：3 颗代表种子 × 5 beta × 4 eps = 60 世界，open / K=6 / copy_pool=False。
  SEEDS: 13 (§六十四 死平代表)、31 (§七十四 振荡代表)、521 (§六十五 慢漂代表)
  BETAS: 0.5, 1.0, 2.0, 3.0, 4.0
  EPSS: 0.25, 0.5, 1.0, 2.0
  STEPS: 40000, snap every 1000, 从 t=1000 起（跳过全随机 t=0）。
  只 off 臂 —— 本刀不叠 pin（若 H_coarse_vs_fine 兑现得厉害，pin 留给 §七十六）。

完整性锚（跑后必核，对上 ≤0.001 才算 transferable）：
  (13, 2.0, 0.5)  @ t=12000/20000/40000 = §六十四 0.476/0.476/0.476
  (31, 2.0, 0.5)  @ t=12000/20000/40000 = §七十四 off 0.580/0.500/0.476
  (521, 2.0, 0.5) @ t=12000/20000/40000 = §六十四 0.325/0.199/0.245

只 open / K=6 / copy_pool=False；不判生命/意识、绝不外推真实市场/宇宙；消遣沙盘。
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
T_START = 1000
EVERY = 1000
PROCS = 10
OUT = "ashu_sweetspot_res.json"

SEEDS = [13, 31, 521]
BETAS = [0.5, 1.0, 2.0, 3.0, 4.0]
EPSS = [0.25, 0.5, 1.0, 2.0]
JOBS = [(sd, b, e) for sd in SEEDS for b in BETAS for e in EPSS]

ANCHOR = {
    13:  {12000: 0.476, 20000: 0.476, 40000: 0.476},
    31:  {12000: 0.580, 20000: 0.500, 40000: 0.476},
    521: {12000: 0.325, 20000: 0.199, 40000: 0.245},
}


def _ent(labels):
    from collections import Counter
    n = len(labels)
    c = Counter(labels)
    e = 0.0
    for v in c.values():
        p = v / n
        if p > 0:
            e -= p * math.log(p)
    return round(e, 4)


def _mpair_l1(vecs):
    n = len(vecs)
    if n < 2:
        return 0.0
    s = 0.0
    cnt = 0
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
    import ashu_market_crowdpay as M
    seed, beta, eps = args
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
        labels = [M.classify(a.w) for a in W.agents]
        rec = {"t": cur,
               "ent": _ent(labels),
               "fams": len(set(labels)),
               "udisp": round(_mpair_l1(U), 5),
               "rdisp": round(_mpair_l1(raw), 5),
               "meannorm": round(sum(N) / len(N), 4),
               "dnorm": round(dnorm, 5),
               "ddir": round(ddir, 6)}
        return rec, N, U

    def _safe_run(w, n, start_t):
        """跑 n 步；块级 try/except 捕获 OverflowError/ValueError。
        返回 (ok, end_t)。end_t 是"最后成功完成的步数+start_t"——
        若炸在第 i 步(1<=i<=n)，end_t=start_t+i-1。
        注意：块级捕获意味着 intra-block 精度是 1 步(不 1000)；
        但因为我们只在 block 边界 snap，blown_at 报的是 block 结束时的近似。
        """
        try:
            w.run(n)
            return True, start_t + n
        except (OverflowError, ValueError):
            # 逐步回退以精确定位炸点(罕见,一次代价可接受)
            cur = start_t
            for _ in range(n):
                try:
                    w.step()
                except (OverflowError, ValueError):
                    return False, cur + 1
                cur += 1
            return True, cur

    ok, cur = _safe_run(W, T_START, 0)
    if not ok:
        # 预热阶段就炸了：无 snap 可记
        return {"seed": seed, "beta": beta, "eps": eps,
                "recs": [], "blown_at": cur}

    recs = []
    r, pN, pU = snap(cur, None, None)
    recs.append(r)
    while cur < STEPS:
        nxt = min(cur + EVERY, STEPS)
        ok, cur2 = _safe_run(W, nxt - cur, cur)
        if not ok:
            # 在 (cur, cur2) 之间炸；把最后一步的 w 状态记下(即便 classify 可能已经不可靠)
            try:
                r, _, _ = snap(cur2, pN, pU)
                r["blown"] = True
                recs.append(r)
            except Exception:
                pass
            return {"seed": seed, "beta": beta, "eps": eps,
                    "recs": recs, "blown_at": cur2}
        cur = cur2
        r, pN, pU = snap(cur, pN, pU)
        recs.append(r)
    return {"seed": seed, "beta": beta, "eps": eps, "recs": recs, "blown_at": None}


def _save(buf):
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(buf, fh, ensure_ascii=False, indent=1)


def main():
    # resume：读旧 res.json,已完成的 (seed,beta,eps) 跳过
    buf = []
    done_set = set()
    if os.path.exists(OUT):
        try:
            buf = json.load(io.open(OUT, encoding="utf-8"))
            for r in buf:
                if r.get("blown_at", None) is None:
                    done_set.add((r["seed"], round(r["beta"], 4), round(r["eps"], 4)))
                else:
                    # 曾炸掉的也视作已跑完,不再重跑(它就是"这一格炸"的证据)
                    done_set.add((r["seed"], round(r["beta"], 4), round(r["eps"], 4)))
        except Exception:
            buf = []
            done_set = set()
    pending = [(sd, be, ep) for (sd, be, ep) in JOBS
               if (sd, round(be, 4), round(ep, 4)) not in done_set]
    print("SWEETSPOT: total=%d  already-done=%d  pending=%d  0->%d  every %d  procs=%d"
          % (len(JOBS), len(done_set), len(pending), STEPS, EVERY, PROCS), flush=True)
    if pending:
        with mp.Pool(processes=PROCS) as pool:
            for res in pool.imap_unordered(job, pending):
                buf.append(res)
                _save(buf)
                print("done %d/%d seed=%s beta=%s eps=%s blown_at=%s recs=%d"
                      % (len(buf), len(JOBS), res["seed"], res["beta"], res["eps"],
                         res.get("blown_at"), len(res["recs"])), flush=True)
        _save(buf)

    # 汇总有多少炸了
    n_blown = sum(1 for r in buf if r.get("blown_at") is not None)
    print("\n=== OVERVIEW ===", flush=True)
    print("  total worlds = %d, blown up (OverflowError before %d steps) = %d"
          % (len(buf), STEPS, n_blown), flush=True)
    for r in buf:
        if r.get("blown_at") is not None:
            print("  BLOWN seed=%s beta=%s eps=%s  blown_at t=%s  recs kept=%d"
                  % (r["seed"], r["beta"], r["eps"], r["blown_at"], len(r["recs"])),
                  flush=True)

    print("\n=== ANCHOR CHECK (2.0/0.5 vs §六十四/§六十五/§七十四) ===", flush=True)
    for sd in SEEDS:
        got = [r for r in buf if r["seed"] == sd and r["beta"] == 2.0 and r["eps"] == 0.5]
        if not got:
            print("  seed%-4d MISSING (2.0,0.5)" % sd, flush=True)
            continue
        at = {x["t"]: x["ent"] for x in got[0]["recs"]}
        for t, want in ANCHOR[sd].items():
            g = at.get(t, None)
            if g is None:
                flag = "NO SNAP"
            elif abs(g - want) <= 0.001:
                flag = "OK"
            else:
                flag = "MISMATCH"
            print("  seed%-4d t=%-6d 前值=%.4f  本次=%.4f  %s"
                  % (sd, t, want, g if g is not None else -1, flag), flush=True)
    print("SAVED", OUT, flush=True)


if __name__ == "__main__":
    main()
