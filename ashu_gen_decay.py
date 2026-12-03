# -*- coding: utf-8 -*-
"""
ashu_gen_decay.py · 阿枢 · 2026-12-03（§五十七 补刀 A·解剖撤机制残留，纯诊断不入库）
§五十七 撤发生器后 6/16 种子熵仍 >0.15——是"真·部分自主"，还是"大噪声冲散后模仿一时没爬回来的惯性"？
（§五十七 已证：离人群方向 ≈ 随机方向 → 熵抬起本质是噪声，所以残留更可能是惯性。此实验验它。）

设计（活体移植：gen ON 跑到 4000→抓快照→翻 gen_enabled=False→再拖 12000 步·多档记录）：
  H1 真自主：某子集熵在 4000→12000 撤后仍**平台**于 >0.15（末段不再明显降）。
  H2 惯性假象：幸存者只是塌得慢，一路单调滑向 <0.15；拖够时间全灭。
  H3 掷硬币：gen 与 rand（同幅度随机方向对照）残留数/轨迹基本一致 → 残留与"反从众"无关，纯噪声冲散的惯性。
  另比"幸存者 vs 塌回者"在 fork 点的 occ_ratio/lab_ratio/类数——若无别 → 残留只取决于冲散幅度、与是否分家无关。

判读（跑前定死）：
  - 若 gen 残留 ⊋ rand 残留 且 gen 有平台 → 至少"部分自主"成立，§五十七 可上调半格。
  - 若 gen ≈ rand 且末段一起滑向 0 → **残留=噪声惯性**，坐实"散≠分、连残留都不是分家"。
"""
from __future__ import annotations
import io, os, math, json, copy, argparse, importlib.util
from multiprocessing import Pool

here = os.path.dirname(os.path.abspath(__file__))
def load(n, f):
    s = importlib.util.spec_from_file_location(n, os.path.join(here, f))
    m = importlib.util.module_from_spec(s); spec_run = s; spec_run.loader.exec_module(m); return m

K = 6
MODE = "open"          # 深核峰配置
EPS = 0.20
DELTA = 0.80
SPLIT = 4000
HORIZONS = [2000, 4000, 8000, 12000]   # 撤后累计步数
SEEDS = [42, 43, 7, 11, 5, 99, 123, 2024, 8, 17, 31, 55, 77, 101, 202, 999]

_MODS = {}
def getmod(which):
    if which not in _MODS:
        fn = "ashu_market_generator.py" if which == "gen" else "ashu_market_randkick.py"
        _MODS[which] = load(fn[:-3], fn)
    return _MODS[which]

# ---- 结构度量（单位归一化 w） ----
def unit(w):
    n = math.sqrt(sum(x * x for x in w)) + 1e-12; return [x / n for x in w]
def dd(ws):
    if len(ws) < 2: return 0.0
    t = 0; c = 0
    for i in range(len(ws)):
        for j in range(i + 1, len(ws)):
            t += sum(abs(ws[i][d] - ws[j][d]) for d in range(len(ws[i]))); c += 1
    return t / c if c else 0.0
def cent(ws):
    if not ws: return None
    return [sum(w[d] for w in ws) / len(ws) for d in range(len(ws[0]))]
def cd(a, b): return sum(abs(a[d] - b[d]) for d in range(len(a))) if a and b else 0.0
def occ_split(w, M, classify, topn=10):
    ag = w.agents; nk = w.K; rsum = [0] * len(ag)
    for k in range(nk):
        order = sorted(range(len(ag)), key=lambda i: -ag[i].shares[k])
        for pos, idx in enumerate(order): rsum[idx] += pos
    avg = [r / nk for r in rsum]
    top = sorted(range(len(ag)), key=lambda i: avg[i])[:topn]
    rest = [i for i in range(len(ag)) if i not in top]
    tu = [unit(ag[i].w) for i in top]; ru = [unit(ag[i].w) for i in rest]
    ow = (dd(tu) + dd(ru)) / 2.0
    return (cd(cent(tu), cent(ru)) / ow) if ow > 1e-9 else 0.0
def lab_ratio(w, M, classify):
    ag = w.agents; g = {}
    for a in ag: g.setdefault(classify(a.w), []).append(unit(a.w))
    ps = list(g.values())
    if len(g) < 2: return 0.0
    cs = [cent(v) for v in ps]; bt = 0; bc = 0
    for i in range(len(cs)):
        for j in range(i + 1, len(cs)): bt += cd(cs[i], cs[j]); bc += 1
    wt = 0; wn = 0
    for v in ps:
        if len(v) >= 2: wt += dd(v) * len(v); wn += len(v)
    wi = wt / wn if wn else float('inf')
    return (bt / bc if bc else 0.0) / (wi if wi < 1e6 else 1e9)


def decay_cell(args):
    which, sd = args
    M = getmod(which); classify = M.classify
    ws = M.OpenWorld(sd, K=K, mode=MODE, copy_pool=True,
                     gen_enabled=True, gen_delta=DELTA, gen_eps=EPS)
    ws.run(SPLIT)
    snap = ws.to_json()
    fork = ws.finalize()
    f_ent = fork["entropy"]; f_lab = lab_ratio(ws, M, classify)
    f_occ = occ_split(ws, M, classify); f_cls = fork["num_classes"]
    # 活体移植：撤机制
    w = M.OpenWorld.from_json(copy.deepcopy(snap))
    assert w.gen_enabled is True
    w.gen_enabled = False
    traj = []
    prev = 0
    for h in HORIZONS:
        w.run(h - prev); prev = h
        traj.append(dict(t=h, ent=w.finalize()["entropy"]))
    last = traj[-1]["ent"]
    # 平台判定：末段(8000→12000)降幅小 且 值仍 >0.15
    plateau = (last > 0.15) and (traj[-1]["ent"] - traj[2]["ent"] > -0.10)
    return dict(which=which, seed=sd, fork_ent=f_ent, fork_lab=f_lab,
                fork_occ=f_occ, fork_cls=f_cls,
                traj=traj, last=last,
                survive15=last > 0.15, plateau=plateau)


def run():
    out = []
    for which in ["gen", "rand"]:
        cells = [(which, s) for s in SEEDS]
        with Pool(12) as p:
            out += p.map(decay_cell, cells)
    json.dump(out, io.open(os.path.join(here, "gen_decay_res.json"), "w",
                           encoding="utf-8", newline="\n"), ensure_ascii=False)

    print("=" * 116)
    print("§五十七 补刀A · 撤发生器后拖到 12000 步：残留是'平台(自主)' 还是 '滑向0(惯性)'？（mode=%s eps=%.2f δ=%.2f）" % (MODE, EPS, DELTA))
    print("=" * 116)
    hdr = "  %-5s %-6s | fork熵  " % ("which", "seed") + " ".join("%-8s" % ("%d后" % t["t"]) for t in
          [dict(t=h) for h in HORIZONS]) + "  末 判定"
    print(hdr)
    for which in ["gen", "rand"]:
        rs = [r for r in out if r["which"] == which]
        for r in rs:
            cells = " ".join("%-8.3f" % s["ent"] for s in r["traj"])
            tag = "★平台" if r["plateau"] else ("残留" if r["survive15"] else "塌回")
            print("  %-5s %-6d | %6.3f  %s  %5.3f %s" % (
                which, r["seed"], r["fork_ent"], cells, r["last"], tag))

    print("\n== 汇总 ==")
    for which in ["gen", "rand"]:
        rs = [r for r in out if r["which"] == which]
        n_s = sum(1 for r in rs if r["survive15"])
        n_p = sum(1 for r in rs if r["plateau"])
        # 末段斜率（8000→12000 平均降幅）
        slopes = [r["traj"][-1]["ent"] - r["traj"][2]["ent"] for r in rs]
        last_mean = sum(r["last"] for r in rs) / len(rs)
        print("  %-5s 12000步仍>0.15=%d/16  平台=%d/16  末段(8000→12000)均降幅=%.3f  末熵mean=%.3f" % (
            which, n_s, n_p, sum(slopes) / len(slopes), last_mean))

    print("\n== 幸存者 vs 塌回者：fork 点结构有无区别？（gen 侧，16 种子）==")
    gens = [r for r in out if r["which"] == "gen"]
    surv = [r for r in gens if r["survive15"]]
    coll = [r for r in gens if not r["survive15"]]
    def avg(rows, k): return (sum(r[k] for r in rows) / len(rows)) if rows else 0.0
    print("  幸存%d个: fork熵=%.3f lab=%.3f occ=%.3f 类=%.2f" % (
        len(surv), avg(surv, "fork_ent"), avg(surv, "fork_lab"), avg(surv, "fork_occ"), avg(surv, "fork_cls")))
    print("  塌回%d个: fork熵=%.3f lab=%.3f occ=%.3f 类=%.2f" % (
        len(coll), avg(coll, "fork_ent"), avg(coll, "fork_lab"), avg(coll, "fork_occ"), avg(coll, "fork_cls")))

    # 判定
    print("\n" + "=" * 116)
    g = [r for r in out if r["which"] == "gen"]
    rd = [r for r in out if r["which"] == "rand"]
    gp = sum(1 for r in g if r["plateau"]); rp = sum(1 for r in rd if r["plateau"])
    g_last = sum(r["last"] for r in g) / len(g); r_last = sum(r["last"] for r in rd) / len(rd)
    g_slope = sum(r["traj"][-1]["ent"] - r["traj"][2]["ent"] for r in g) / len(g)
    print("补刀A 判定：gen 平台=%d/16 · 末熵mean=%.3f · 末段斜率=%.3f | rand 平台=%d/16 · 末熵mean=%.3f" % (
        gp, g_last, g_slope, rp, r_last))
    if g_slope < -0.15 and abs(gp - rp) <= 1 and abs(g_last - r_last) < 0.10:
        print("  ⇒ H3/H2 成立：gen≈rand 且撤机制后一路滑向 0 → **残留=噪声冲散的惯性、非自主分家**")
    elif gp >= 3 and gp > rp + 1:
        print("  ⇒ H1 部分成立：gen 有子集平台且显著多于 rand → 反从众确留了点自主种子（可上调半格）")
    else:
        print("  ⇒ 介于两者：有残留但不平台/不优于随机对照 → 仍读作弱惯性，不升级为自主")


if __name__ == "__main__":
    run()
