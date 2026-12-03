# -*- coding: utf-8 -*-
"""ashu_niche_lab.py · 阿枢 · 2026-12-03  —  §五十九 生态位建造·发生器测试台

接钳星 §五十八：短记忆的威力在"改变市场"而非"追踪变化"。
这一刀把这条洞见装进信念模仿发动机：给每个盘一条"文化刻痕"(住着什么样的人)，
让盘的真实产出按"契合度×持仓"分给契合者(从 f 扣、有界、非印钞)——
稀有且契合者独占一块自增强的田，拥挤者人均变薄。假设：多样性若能被【环境自养】，
就可能第一次做到"撤了外力还站得住"。

======================================================================
预登记判据（先说死，跑出来打脸就认；跑前不改）：
  G0  off 路径逐字节等价：niche_enabled=False 的 niche 模块，同种子同步数，
      signature() 必须与 ashu_market_open.py 完全一致(且与 generator gen=False 一致)。
      不等 → 有 bug，停，一切不成立。

  —— 以下是 niche ON 的判定 ——
  N1  发生器·抬熵(必要非充分)：deep(4000, mode=open, K=6)稳态标签熵 > 0.30 的种子占比 ≥ 0.5。
  D1  真分家非散(方向有信号)：同时满足 ① occ_top < 0.80(没全挤一个盘)
      ② dir_disp(单位w两两 L1 均值) 显著高于单井基线(open 基线) ③ 至少 2 个策略家族各≥3人
      —— 三条同时过才算"分"，否则只是"散"。
  S1  存续·发生器硬杠(与 §五十七 0/16 对照)：niche ON 跑 4000 → 快照 → 撤机制(niche_enabled=False)
      → 拖到 12000。种子"守住"= 末段熵>0.15 且 (12000-8000) 斜率 ≥ -0.10(不再往下滑)。
      守住的占比 ≥ 0.5 → 才敢称"环境自养的多样性"。
  S2  同幅随机对照(空信号检验)：niche_rand_benefit=True(同 pie 量级、随机受益人)必须
      复现不了 N1/D1/S1；若随机也能守住 → niche 的"契合方向"是空信号(重演 §五十七 randkick)。
  F1  防"更深一口井"：若 niche ON 反而让更多种子塌到熵 0、或 occ/gini 显著抬升(赢家通吃)
      → 判"正反馈加深吸子"，是有效负结果，不是发生器。

  总判定(不改口)：只有 G0 且 N1 且 D1 且 S1 且 S2(对照失败) 同时成立，才宣称"造出了自主多样性"。
  任一条塌 → 如实报"又一次能掀不能立"或"更深一口井"。
  红线：消遣沙盘，不声称生命/意识，不外推真实市场/宇宙。
======================================================================
"""
from __future__ import annotations
import sys
for _sn in ("stdout", "stderr"):
    _st = getattr(sys, _sn, None)
    if _st is not None:
        try:
            _st.reconfigure(encoding="utf-8")
        except Exception:
            pass

import os
import io
import sys
import json
import math
import argparse
from collections import Counter

# Windows Pool spawn: 保证子进程也能 import 同目录的 sim 模块
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

# ---------------- 度量(与 lab 无关的纯函数, 可 pickle) ----------------
FEATS = ["dev", "mom", "pos", "vol", "bias"]

def unit_norm(w):
    nn = math.sqrt(sum(x * x for x in w)) + 1e-12
    return [x / nn for x in w]

def label_entropy(labels):
    c = Counter(labels); n = len(labels)
    if n == 0:
        return 0.0
    H = 0.0
    for v in c.values():
        p = v / n
        if p > 0:
            H -= p * math.log(p)
    return H

def dir_disp(ws):
    us = [unit_norm(w) for w in ws]
    m = len(us)
    if m < 2:
        return 0.0
    s = 0.0; cnt = 0
    for i in range(m):
        for j in range(i + 1, m):
            s += sum(abs(us[i][d] - us[j][d]) for d in range(len(us[i])))
            cnt += 1
    return s / cnt

def occ_top(w):
    hv = [sum(abs(a.shares[k]) * w.p[k] for a in w.agents) for k in range(w.K)]
    tot = sum(hv)
    return (max(hv) / tot) if tot > 1e-12 else 1.0

def gini(vals):
    v = sorted(vals); n = len(v)
    if n == 0:
        return 0.0
    tot = sum(v)
    if tot <= 1e-12:
        return 0.0
    cum = sum((i + 1) * x for i, x in enumerate(v))
    return (2.0 * cum) / (n * tot) - (n + 1.0) / n

def metrics(w, mod):
    labels = [mod.classify(a.w) for a in w.agents]
    eqs = [a.equity(w.p) for a in w.agents]
    return {
        "ent": label_entropy(labels),
        "disp": dir_disp([a.w for a in w.agents]),
        "occ": occ_top(w),
        "gini": gini(eqs),
        "fams": sum(1 for _, c in Counter(labels).items() if c >= 3),
        "labels": labels,
    }

# ---------------- 载入模块(worker 内各自 import, 防 Windows spawn 丢全局) ----------------
_MODS = {}
def _getmod(which):
    if which not in _MODS:
        if which == "open":
            import ashu_market_open as m
        elif which == "niche":
            import ashu_market_niche as m
        elif which == "gen":
            import ashu_market_generator as m
        else:
            raise ValueError(which)
        _MODS[which] = m
    return _MODS[which]

REPO_DIR = os.path.dirname(os.path.abspath(__file__))

def _mk(which, seed, K, mode, **kw):
    mod = _getmod(which)
    if which == "niche":
        return mod.OpenWorld(seed, K=K, mode=mode,
                             niche_enabled=kw.get("niche_enabled", True),
                             niche_gain=kw.get("niche_gain", 0.5),
                             niche_decay=kw.get("niche_decay", 0.9),
                             niche_rate=kw.get("niche_rate", 0.1),
                             niche_rand_benefit=kw.get("niche_rand_benefit", False))
    if which == "gen":
        return mod.OpenWorld(seed, K=K, mode=mode, gen_enabled=kw.get("gen_enabled", False))
    return mod.OpenWorld(seed, K=K, mode=mode)

# ---------------- G0: off 路径逐字节等价 ----------------
def gate_regress(seeds, steps, modes):
    mo = _getmod("open"); mn = _getmod("niche"); mg = _getmod("gen")
    bad = 0; tot = 0
    for mode in modes:
        for sd in seeds:
            for K in (3, 6):
                wa = mo.OpenWorld(sd, K=K, mode=mode); wa.run(steps)
                wb = mn.OpenWorld(sd, K=K, mode=mode, niche_enabled=False); wb.run(steps)
                wg = mg.OpenWorld(sd, K=K, mode=mode, gen_enabled=False); wg.run(steps)
                tot += 1
                ok = wa.signature() == wb.signature()
                ok2 = wa.signature() == wg.signature()
                if not (ok and ok2):
                    bad += 1
                    print("  [G0-FAIL] mode=%s seed=%s K=%s niche_off=%s gen_off=%s"
                          % (mode, sd, K, ok, ok2))
    print("== G0 off路径字节等价: %d/%d 通过, 失败 %d ==" % (tot - bad, tot, bad))
    if bad:
        print("  >>> G0 未过：机制污染了 off 路径，后续全部作废。")
    return bad == 0

# ---------------- 快照/移植(活体移植: 撤 niche) ----------------
def survival_one(args):
    sd, K, mode, gain, warm, horizons = args
    mn = _getmod("niche")
    w = _mk("niche", sd, K, mode, niche_enabled=True, niche_gain=gain)
    w.run(warm)
    warm_ent = round(metrics(w, mn)["ent"], 4)   # 撤机制前(warm 末)的标签熵
    snap = w.to_json()
    w2 = mn.OpenWorld.from_json(snap)          # 不传 require_version → 全微状态复活
    w2.niche_enabled = False                     # 明确撤机制(记录在案)
    traj = {"ent": [], "disp": [], "occ": [], "gini": []}
    cur = 0
    for h in horizons:
        w2.run(h - cur); cur = h
        m = metrics(w2, mn)
        traj["ent"].append(round(m["ent"], 4))
        traj["disp"].append(round(m["disp"], 4))
        traj["occ"].append(round(m["occ"], 4))
        traj["gini"].append(round(m["gini"], 4))
    return {"seed": sd, "warm_ent": warm_ent,
            "ent": traj["ent"], "disp": traj["disp"], "occ": traj["occ"], "gini": traj["gini"]}

def deep_one(args):
    sd, K, mode, gain, steps = args
    mn = _getmod("niche")
    w = _mk("niche", sd, K, mode, niche_enabled=True, niche_gain=gain)
    traj = []
    step = 500
    cur = 0
    while cur < steps:
        nxt = min(cur + step, steps)
        w.run(nxt - cur); cur = nxt
        traj.append(round(metrics(w, mn)["ent"], 4))
    m = metrics(w, mn)
    return {"seed": sd, "gain": gain, "ent": round(m["ent"], 4), "disp": round(m["disp"], 4),
            "occ": round(m["occ"], 4), "gini": round(m["gini"], 4), "fams": m["fams"],
            "traj": traj}

def run_one_cfg(args):
    which, sd, K, mode, gain, steps, rand_benefit = args
    if which == "open":
        mod = _getmod("open"); w = mod.OpenWorld(sd, K=K, mode=mode)
    else:
        mod = _getmod("niche")
        w = _mk("niche", sd, K, mode, niche_enabled=True, niche_gain=gain,
                niche_rand_benefit=rand_benefit)
    w.run(steps)
    m = metrics(w, mod)
    return {"seed": sd, "which": which, "gain": gain, "rand": rand_benefit,
            "ent": round(m["ent"], 4), "disp": round(m["disp"], 4), "occ": round(m["occ"], 4),
            "gini": round(m["gini"], 4), "fams": m["fams"]}

def _pool_map(fn, jobs, procs):
    from multiprocessing import Pool
    with Pool(processes=procs) as pool:
        return pool.map(fn, jobs)

# ---------------- 命令 ----------------
def cmd_gate(a):
    ok = gate_regress(a.seeds.split(","), a.steps, a.modes.split(","))
    print("GATE_RESULT", "PASS" if ok else "FAIL")

def cmd_screen(a):
    mn = _getmod("niche")
    seeds = [int(s) for s in a.seeds.split(",")]
    jobs = []
    for gain in a.gains.split(","):
        for sd in seeds:
            jobs.append(("niche", sd, a.K, a.mode, float(gain), a.steps, False))
    # open 基线
    for sd in seeds:
        jobs.append(("open", sd, a.K, a.mode, 0.0, a.steps, False))
    res = _pool_map(run_one_cfg, jobs, a.procs)
    by = {}
    for r in res:
        key = "open" if r["which"] == "open" else ("nc%g" % r["gain"])
        by.setdefault(key, []).append(r)
    print("== SCREEN  mode=%s K=%d steps=%d ==" % (a.mode, a.K, a.steps))
    print("  cfg   抬熵>0.30  中位熵  中位disp  中位occ  中位gini  家族>=2")
    for key in sorted(by):
        rs = by[key]; n = len(rs)
        ent_up = sum(1 for x in rs if x["ent"] > 0.30) / n
        med = lambda f: round(sorted(x[f] for x in rs)[n // 2], 4)
        fam2 = sum(1 for x in rs if x["fams"] >= 2) / n
        print("  %-6s %5.2f      %-7s %-9s %-8s %-9s %.2f"
              % (key, ent_up, med("ent"), med("disp"), med("occ"), med("gini"), fam2))
    with io.open(a.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False)

def cmd_deep(a):
    seeds = [int(s) for s in a.seeds.split(",")]
    jobs = [(sd, a.K, a.mode, a.gain, a.steps) for sd in seeds]
    res = _pool_map(deep_one, jobs, a.procs)
    n = len(res)
    ent_up = sum(1 for x in res if x["ent"] > 0.30) / n
    occ_lo = sum(1 for x in res if x["occ"] < 0.80) / n
    fam2 = sum(1 for x in res if x["fams"] >= 2) / n
    med = lambda f: round(sorted(x[f] for x in res)[n // 2], 4)
    print("== DEEP  gain=%g K=%d steps=%d n=%d ==" % (a.gain, a.K, a.steps, n))
    print("  N1 抬熵>0.30 占比 = %.2f (>=0.5?)" % ent_up)
    print("  D1 occ<0.80 占比 = %.2f ; 家族>=2 占比 = %.2f" % (occ_lo, fam2))
    print("  中位 ent=%s disp=%s occ=%s gini=%s" % (med("ent"), med("disp"), med("occ"), med("gini")))
    for x in res:
        print("    seed=%-4s ent=%.3f disp=%.3f occ=%.3f gini=%.3f fams=%d traj=%s"
              % (x["seed"], x["ent"], x["disp"], x["occ"], x["gini"], x["fams"], x["traj"]))
    with io.open(a.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False)

def cmd_survival(a):
    seeds = [int(s) for s in a.seeds.split(",")]
    hor = [int(s) for s in a.horizons.split(",")]
    jobs = [(sd, a.K, a.mode, a.gain, a.warm, hor) for sd in seeds]
    res = _pool_map(survival_one, jobs, a.procs)
    # 守住: 末段熵>0.15 且 (last - prev_horizon_seg) 斜率>=-0.10
    def holds(r):
        e = r["ent"]
        return e[-1] > 0.15 and (e[-1] - e[-2]) >= -0.10
    n = len(res)
    keep = sum(1 for r in res if holds(r)) / n
    print("== SURVIVAL 撤niche拖长尾  gain=%g warm=%d hor=%s n=%d ==" % (a.gain, a.warm, hor, n))
    print("  S1 守住(环境自养)占比 = %.2f   (>=0.5 才叫发生器)" % keep)
    for r in res:
        print("    seed=%-4s ent@%s = %s  disp=%s  occ=%s  holds=%s"
              % (r["seed"], hor, r["ent"], r["disp"], r["occ"], holds(r)))
    with io.open(a.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False)

def cmd_control(a):
    seeds = [int(s) for s in a.seeds.split(",")]
    jobs = []
    for sd in seeds:
        jobs.append(("niche", sd, a.K, a.mode, a.gain, a.steps, True))   # rand
    res = _pool_map(run_one_cfg, jobs, a.procs)
    n = len(res)
    ent_up = sum(1 for x in res if x["ent"] > 0.30) / n
    occ_lo = sum(1 for x in res if x["occ"] < 0.80) / n
    med = lambda f: round(sorted(x[f] for x in res)[n // 2], 4)
    print("== S2 同幅随机受益人对照  gain=%g steps=%d n=%d ==" % (a.gain, a.steps, n))
    print("  随机·抬熵>0.30 = %.2f ; occ<0.80 = %.2f ; 中位ent=%s disp=%s occ=%s"
          % (ent_up, occ_lo, med("ent"), med("disp"), med("occ")))
    with io.open(a.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False)

# fresh 种子集(含 §55/56/57 未用过的)
SCR = "11,23,37,55,77,101,202,333"
DEEP = "7,13,31,53,97,101,151,202,277,313,383,419,499,521,613,887"

def cmd_all(a):
    ns = argparse.Namespace(**vars(a))
    ns.seeds = SCR; ns.steps = 2000; ns.out = "niche_screen_res.json"
    cmd_screen(ns)
    ns.gain = a.gain; ns.seeds = DEEP; ns.steps = 4000; ns.out = "niche_deep_res.json"
    cmd_deep(ns)
    ns.seeds = DEEP; ns.warm = 4000; ns.horizons = "2000,4000,8000,12000"; ns.out = "niche_surv_res.json"
    cmd_survival(ns)
    ns.gain = a.gain; ns.seeds = DEEP; ns.steps = 4000; ns.out = "niche_rand_res.json"
    cmd_control(ns)

def build():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gate"); g.add_argument("--seeds", default="1,2,3"); g.add_argument("--steps", type=int, default=300)
    g.add_argument("--modes", default="open,blank"); g.set_defaults(fn=cmd_gate)
    s = sub.add_parser("screen"); s.add_argument("--seeds", default=SCR); s.add_argument("--K", type=int, default=6)
    s.add_argument("--mode", default="open"); s.add_argument("--steps", type=int, default=2000)
    s.add_argument("--gains", default="0.2,0.5,1.0,2.0"); s.add_argument("--procs", type=int, default=12)
    s.add_argument("--out", default="niche_screen_res.json"); s.set_defaults(fn=cmd_screen)
    d = sub.add_parser("deep"); d.add_argument("--seeds", default=DEEP); d.add_argument("--K", type=int, default=6)
    d.add_argument("--mode", default="open"); d.add_argument("--gain", type=float, default=0.5)
    d.add_argument("--steps", type=int, default=4000); d.add_argument("--procs", type=int, default=12)
    d.add_argument("--out", default="niche_deep_res.json"); d.set_defaults(fn=cmd_deep)
    v = sub.add_parser("survival"); v.add_argument("--seeds", default=DEEP); v.add_argument("--K", type=int, default=6)
    v.add_argument("--mode", default="open"); v.add_argument("--gain", type=float, default=0.5)
    v.add_argument("--warm", type=int, default=4000); v.add_argument("--horizons", default="2000,4000,8000,12000")
    v.add_argument("--procs", type=int, default=12); v.add_argument("--out", default="niche_surv_res.json")
    v.set_defaults(fn=cmd_survival)
    c = sub.add_parser("control"); c.add_argument("--seeds", default=DEEP); c.add_argument("--K", type=int, default=6)
    c.add_argument("--mode", default="open"); c.add_argument("--gain", type=float, default=0.5)
    c.add_argument("--steps", type=int, default=4000); c.add_argument("--procs", type=int, default=12)
    c.add_argument("--out", default="niche_rand_res.json"); c.set_defaults(fn=cmd_control)
    a = sub.add_parser("all"); a.add_argument("--K", type=int, default=6); a.add_argument("--mode", default="open")
    a.add_argument("--gain", type=float, default=0.5); a.add_argument("--procs", type=int, default=12)
    a.set_defaults(fn=cmd_all)
    return p

if __name__ == "__main__":
    ap = build().parse_args()
    ap.fn(ap)
