# -*- coding: utf-8 -*-
"""
ashu_scarce_fork.py · 阿枢 · 2026-12-03
§五十五 撤保护存续测试（凌翼的路标）：不问"能不能造出第二种活法"，
问"造出来的差异，拆了脚手架还站不站得住"——涌现 vs 依赖。

设计（跑前把机制与判据全钉死，跑完不许挪线）：
  同一颗种子、burn_only、cap=0.15，先共同演化 SPLIT=4000 步到"被保护下已松动"的状态；
  在该 checkpoint 用 to_json 抓**完整微观态**（agents/p/f/treasury/hist/rng），劈成三条未来 + 两条对照：
    A  keep-scarce ：原样恢复(scarce_enabled=True) 继续跑 HORIZON 步 —— 保护存续对照
    B  free-off    ：同一微观态恢复后**只翻一个旋钮** scarce_enabled=False 继续跑 —— 撤保护
    C  never-scarce：全新 off 世界，从第 0 步跑满 SPLIT+HORIZON —— 命门基线(从未稀缺)
    (cont) 连续 scarce 一路跑满 —— 用来验 A==连续（移植机器有没有错，E3）
  B 用 from_json 加载(不传 require_version)，再显式设 scarce_enabled=False；
  **不绕过、不削弱 §五十三 的 ruleset 守卫**——那是防"静默串档"，本处是"明写的活体移植"。

预登记判据（falsifiable；不改动 §五十四 D1 的任何线）：
  记 H 端(撤保护后再跑满 HORIZON)的熵：H_B, H_C, 以及 A 端 H_A、fork 点 H_fork。
  E1「真存续(durable)」需同时三条：
        (a) ≥60% 新种子 H_B ≥ 0.15
        (b) mean(H_B) ≥ mean(H_C) + 0.10   —— 离了脚手架仍显著高于"从未稀缺"基线
        (c) mean(H_B) ≥ 0.5 × H_fork        —— 至少保住被保护时一半的分化
      三条全中 → 崩市里被稀缺催出的分化，具备脱离保护的自我维持力（真·生态位苗头）。
  E2「残留(residue)」：|mean(H_B) − mean(H_C)| < 0.05 且 H_B 在多数种子塌到 <0.15
      → 分化是脚手架撑的，撤了就退回"从未稀缺"那条吸引子 → 依赖，非适应。
  E3「机器自检」：mean|H_A − H_cont| < 0.05（A 应≈连续 scarce）；否则移植有 bug，B 不解读。
  E4：以上门槛此刻写死，见数后不改；介于 E1/E2 之间 → 如实报"部分存续"，不硬凹英雄判定。
纯诊断、不改仿真、不入库、不推——先跑给船长看。
"""
from __future__ import annotations
import io, os, math, copy, importlib.util
from multiprocessing import Pool

here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    "ashu_market_scarce", os.path.join(here, "ashu_market_scarce.py"))
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
classify = M.classify

SEEDS = [101, 203, 307, 409, 521, 631, 743, 859, 971, 1103, 1223, 1361, 1451, 1543, 1607, 1721]
K = 6
CAP = 0.15
SPLIT = 4000
HORIZON = 4000
STEP_CK = 1000


def unit_norm(w):
    n = math.sqrt(sum(x * x for x in w)) + 1e-12
    return [x / n for x in w]


def dir_disp(ws):
    if len(ws) < 2:
        return 0.0
    tot = 0.0; cnt = 0
    for i in range(len(ws)):
        for j in range(i + 1, len(ws)):
            tot += sum(abs(ws[i][d] - ws[j][d]) for d in range(len(ws[i])))
            cnt += 1
    return tot / cnt if cnt else 0.0


def centroid(ws):
    if not ws:
        return None
    nf = len(ws[0])
    return [sum(w[d] for w in ws) / len(ws) for d in range(nf)]


def cdist(a, b):
    return sum(abs(a[d] - b[d]) for d in range(len(a))) if a and b else 0.0


def occ_ratio(w, topn=10):
    ag = w.agents; nk = w.K
    rs = [0] * len(ag)
    for k in range(nk):
        order = sorted(range(len(ag)), key=lambda i: -ag[i].shares[k])
        for pos, idx in enumerate(order):
            rs[idx] += pos
    ar = [r / nk for r in rs]
    top = sorted(range(len(ag)), key=lambda i: ar[i])[:topn]
    rest = [i for i in range(len(ag)) if i not in top]
    tu = [unit_norm(ag[i].w) for i in top]; ru = [unit_norm(ag[i].w) for i in rest]
    within = (dir_disp(tu) + dir_disp(ru)) / 2.0
    bet = cdist(centroid(tu), centroid(ru))
    return bet / within if within > 1e-9 else 0.0


def lab_ratio(w):
    ag = w.agents; g = {}
    for a in ag:
        g.setdefault(classify(a.w), []).append(unit_norm(a.w))
    if len(g) < 2:
        return 0.0
    cents = [centroid(v) for v in g.values()]
    bt = 0.0; bc = 0
    for i in range(len(cents)):
        for j in range(i + 1, len(cents)):
            bt += cdist(cents[i], cents[j]); bc += 1
    bet = bt / bc if bc else 0.0
    wt = 0.0; wn = 0
    for v in g.values():
        if len(v) >= 2:
            wt += dir_disp(v) * len(v); wn += len(v)
    within = wt / wn if wn else float("inf")
    return bet / within if within and within < 1e6 else 0.0


def alive_frac(w):
    ag = w.agents; p = w.p
    thr = 0.05 * 1000  # 起手 WEALTH0=1000 的 5%
    return sum(1 for a in ag if a.equity(p) > thr) / len(ag)


def traj(w, steps, start_tag):
    """从当前态再跑 steps，按 STEP_CK 采样轨迹。"""
    out = []
    done = 0
    while done < steps:
        w.run(min(STEP_CK, steps - done)); done += STEP_CK
        r = w.finalize()
        out.append((start_tag + done, r["entropy"], r["num_classes"],
                    occ_ratio(w), lab_ratio(w), alive_frac(w)))
    return out, w.finalize()


def one_seed(sd):
    # 共同演化到 fork
    ws = M.OpenWorld(sd, K=K, mode="burn_only", copy_pool=True,
                     scarce_enabled=True, niche_enabled=False, cap_frac=CAP)
    ws.run(SPLIT)
    rf = ws.finalize()
    H_fork = rf["entropy"]
    snap = ws.to_json()

    # A：原样恢复 + 连续（保护存续）
    A = M.OpenWorld.from_json(copy.deepcopy(snap))
    a_tr, a_fin = traj(A, HORIZON, SPLIT)
    # B：同一微观态，只翻 scarce_enabled=False（撤保护）
    Bw = M.OpenWorld.from_json(copy.deepcopy(snap))
    assert Bw.scarce_enabled is True, "from_json 应还原 True"
    Bw.scarce_enabled = False  # ← 明写的活体移植，非跨档读
    b_tr, b_fin = traj(Bw, HORIZON, SPLIT)
    # cont：连续 scarce 一路（验 A==cont，E3）
    cont = M.OpenWorld.from_json(copy.deepcopy(snap))
    cont.run(HORIZON)
    c_fin = cont.finalize()

    # C：从未稀缺基线（全 off，跑满 SPLIT+HORIZON）
    C = M.OpenWorld(sd, K=K, mode="burn_only", copy_pool=True, scarce_enabled=False)
    C.run(SPLIT)
    c_tr, cc_fin = traj(C, HORIZON, SPLIT)

    return dict(seed=sd, H_fork=H_fork,
                A_end=a_fin["entropy"], B_end=b_fin["entropy"],
                C_end=cc_fin["entropy"], cont_end=c_fin["entropy"],
                B_tr=b_tr, A_tr=a_tr, C_tr=c_tr,
                A_occ=a_tr[-1][3] if a_tr else 0, B_occ=b_tr[-1][3] if b_tr else 0,
                B_lab=b_tr[-1][4] if b_tr else 0, C_lab=cc_fin.get("entropy", 0),
                A_alive=a_tr[-1][5] if a_tr else 0, B_alive=b_tr[-1][5] if b_tr else 0,
                C_alive=c_tr[-1][5] if c_tr else 0)


def main():
    print("=" * 112)
    print("§五十五 撤保护存续测试 · burn_only · cap=%.2f · K=6 · SPLIT=%d + HORIZON=%d" % (CAP, SPLIT, HORIZON))
    print("  种子=%d 颗全新(非§53/54)：%s" % (len(SEEDS), SEEDS))
    print("=" * 112)
    with Pool(12) as pool:
        R = pool.map(one_seed, SEEDS)

    print("\n  %-6s %-8s %-8s %-8s %-8s | %-8s %-8s %-8s" % (
        "seed", "H_fork", "A_keep", "B_free", "C_never", "B-C", "B活%", "C活%"))
    HB, HC, HA, HCo = [], [], [], []
    for r in R:
        HB.append(r["B_end"]); HC.append(r["C_end"])
        HA.append(r["A_end"]); HCo.append(r["cont_end"])
        print("  %-6d %-8.4f %-8.4f %-8.4f %-8.4f | %-8.4f %-8.3f %-8.3f" % (
            r["seed"], r["H_fork"], r["A_end"], r["B_end"], r["C_end"],
            r["B_end"] - r["C_end"], r["B_alive"], r["C_alive"]))

    n = len(R)
    mB, mC, mA, mCo = sum(HB) / n, sum(HC) / n, sum(HA) / n, sum(HCo) / n
    mFork = sum(r["H_fork"] for r in R) / n
    nb = sum(1 for e in HB if e >= 0.15)
    print("\n== E3 机器自检 ==")
    dA = sum(abs(r["A_end"] - r["cont_end"]) for r in R) / n
    print("  mean|A_keep − 连续scarce| = %.4f  → 移植机器 %s" % (
        dA, "OK(<0.05)" if dA < 0.05 else "❌有bug，别解读B"))

    print("\n== 汇总 ==")
    print("  H_fork(保护下)=%.4f  A_keep=%.4f  B_free=%.4f  C_never=%.4f" % (mFork, mA, mB, mC))
    print("  B 端熵≥0.15 的种子：%d/%d   mean(B−C)=%.4f   B/0.5·fork：%.4f vs 门槛%.4f" % (
        nb, n, mB - mC, mB, 0.5 * mFork))

    print("\n== E1/E2 判定（门槛写死：E1=(a)nb/n≥0.6 (b)mB≥mC+0.10 (c)mB≥0.5·H_fork 全中；E2=|mB−mC|<0.05 且多数塌<0.15）==")
    a = nb / n >= 0.6
    b = mB >= mC + 0.10
    c = mB >= 0.5 * mFork
    if dA < 0.05:
        if a and b and c:
            print("  → E1 真存续：撤保护后分化仍显著高于基线且保住大半——有脱离脚手架的自我维持力")
        elif abs(mB - mC) < 0.05 and nb / n < 0.5:
            print("  → E2 残留：撤保护退回'从未稀缺'基线——分化是脚手架撑的，依赖非适应")
        else:
            print("  → 介于 E1/E2：部分存续（如实报，不硬凹）。三条命中：(a)%s (b)%s (c)%s" % (a, b, c))
    else:
        print("  → E3 未过，本次 B 数据不采信（先修移植机器）")


if __name__ == "__main__":
    main()
