# -*- coding: utf-8 -*-
"""
ashu_market_immig.py — 阿枢 · 2026-12-02
====================================================================
§四十四 开系统第三步（外源移民）：在 §四十三 已合成的"多标的×每盘各自
生产/退市"的混合生态上，开一道"移民闸"。每步以概率 p_immig×(1−N/N_MAX)
（logistic 容量项，人越多越难进）泊松式地放进一名"空白脑子"新人（w=全 0、
从零学起），现金 WEALTH0 由外部注入——这破了 §四十三 的零和假设，让"钱"不再
只是那 60 个人手里搬来搬去。只上"移民"这一件事：不加新标的上市 / IPO（留下一步）。

p_immig=0 时，移民判据在 rng.random() 之前短路 → 不消耗任何额外 RNG →
行为逐位退化回 §四十三（H5 回归锚）。

预登记判据（跑前写死，跑后如实打分）：
  H1 多样性随 λ 回升：若新鲜血真能把塌掉的活法熵重新养起来，Shannon 熵应随
     p_immig 单调上升（§四十三 open K≥2 熵塌到 0）。
  H2 队列分解：cohort_new_entropy vs cohort_old_entropy —— 若"熵回升"只是
     因为一批还没被市场训过的空白新人稀释了占比（他们随后也会学成追涨/抄底），
     那是暂态假象，不是真再多样化；要看新人自己也收敛后老+新两队列是否都高熵。
  H3 收割位随 λ 破线：老人有时间优势（复利+已学到的脑子），新人是天然猎物——
     基尼 / top_excess 若随 p_immig 上升，说明"外源性不对等"能造出收割位。
  H4 通胀：钱/(钱+真实价值) coherent_ratio 随 λ 上升——外源现金持续注入，若没有
     对应产出吸收，就是给热寂世界"印钞续命"，钱相对真实价值膨胀。
  H5 回归锚：λ=0 的 finalize 数值（final_f/final_p/gini/top_excess/entropy/
     num_alive）必须与 §四十三 run_open 逐位相等（跨文件对比数值，不比 signature
     ——immig 的 signature 多哈希了 p_immig/n_max/next_aid 三个字段）。

—— 阿枢 · 2026-12-02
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
import json
import math
import random
import hashlib
import argparse
from collections import defaultdict

# ---- 特征名 —— 与 §四十/§四十一/§四十二 一致 ----
FEATS = ["dev", "mom", "pos", "vol", "bias"]
NF = len(FEATS)

DEF = {
    "N": 60,
    "WEALTH0": 1000.0,
    "INIT_P": 100.0,
    "POS": 0.06,
    "K_IMPACT": 0.02,
    "GAMMA": 1.6,
    "LAM_REG": 0.02,
    "SIGMA": 0.3,
    "ALPHA": 0.12,
    "EXPLORE": 0.4,
    "EMA_A": 0.05,
    "DRIFT_RHO": 0.9,
    "RBASE": 0.1,
    "MOM_LOOK": 8,
    "G": 50,
    "COPY_K": 3,
    "COPY_RATE": 0.15,
    "MUT": 0.08,
    "K": 3,
}
# 每盘铸 FLOAT 股（与 §四十一 同校准：初始总市值）
FLOAT_PER_ASSET = DEF["N"] * DEF["WEALTH0"] / DEF["INIT_P"]   # 600

# ---- 公司体质模板（我给的原料，不是策略标签）： (名字, eps 每股派现, roe 每股真实产出) ----
TEMPLATES = {
    "健":   (0.3, 0.5),   # 产出>派息 → f 缓升
    "稳":   (0.3, 0.3),   # 产出=派息 → f 平
    "慢烧": (0.15, 0.0),  # 只派不生 → f 缓降
    "快烧": (0.5, 0.1),   # 大派小生 → 很快掏空退市
    "空":   (0.0, 0.0),   # §四十/§四十二 那台热寂基线
}
# 默认"生态混合"：一个健、一个稳、一个慢烧、一个快烧、一个空、再补一个健
MODES = {
    "open":      ["健", "稳", "慢烧", "快烧", "空", "健"],
    "blank":     ["空", "空", "空", "空", "空", "空"],   # 回归锚：应退化到 §四十二
    "grow_only": ["健", "健", "健", "健", "健", "健"],   # 对照：全健康
    "burn_only": ["快烧", "快烧", "快烧", "快烧", "快烧", "快烧"],  # 对照：全快死
}


def _clip(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def _gini(sorted_vals):
    n = len(sorted_vals)
    if n == 0:
        return 0.0
    tot = sum(sorted_vals)
    if tot <= 1e-12:
        return 0.0
    cum = 0.0
    for i, v in enumerate(sorted_vals, 1):
        cum += i * v
    return (2.0 * cum) / (n * tot) - (n + 1.0) / n


def classify(w):
    """事后贴名（与 §四十一/§四十二 同规）。"""
    dev, mom = w[0], w[1]
    contrarian = dev < -0.05
    momentum = mom > 0.05
    if contrarian and momentum:
        return "混策"
    if contrarian:
        return "抄底派"
    if momentum:
        return "追涨派"
    if w[4] > 0.08:
        return "单边躺"
    if abs(w[4]) > 0.08:
        return "空仓躺"
    return "躺平"


class Trader:
    __slots__ = ("aid", "w", "cash", "shares", "p_ref", "r_ema", "adv_scale", "init_w")

    def __init__(self, aid, cash0, init_p, K):
        self.aid = aid
        self.w = [0.0] * NF
        self.cash = cash0
        self.shares = [0.0] * K
        self.p_ref = [init_p] * K
        self.r_ema = [0.0] * K
        self.adv_scale = [1e-6] * K
        self.init_w = cash0

    def equity(self, p):
        return self.cash + sum(self.shares[k] * p[k] for k in range(len(p)))

    def features(self, k, p_k, mom_k, vol_k, eq):
        dev = (p_k - self.p_ref[k]) / self.p_ref[k] if self.p_ref[k] > 1e-9 else 0.0
        pos = math.tanh(self.shares[k] * p_k / (eq + 1e-9))
        return {"dev": _clip(dev, -1, 1), "mom": _clip(mom_k, -1, 1),
                "pos": pos, "vol": _clip(vol_k, 0, 1), "bias": 1.0}

    def act(self, x, rng):
        score = sum(self.w[i] * x[FEATS[i]] for i in range(NF))
        clean = _clip(score, -1.0, 1.0)
        noisy = clean + rng.gauss(0.0, DEF["EXPLORE"])
        return _clip(noisy, -1.0, 1.0), clean

    def to_dict(self):
        return {"aid": self.aid, "w": list(self.w), "cash": self.cash,
                "shares": list(self.shares), "p_ref": list(self.p_ref),
                "r_ema": list(self.r_ema), "adv_scale": list(self.adv_scale),
                "init_w": self.init_w}

    @classmethod
    def from_dict(cls, d):
        a = cls.__new__(cls)
        a.aid = d["aid"]; a.w = list(d["w"]); a.cash = d["cash"]
        a.shares = list(d["shares"]); a.p_ref = list(d["p_ref"])
        a.r_ema = list(d["r_ema"]); a.adv_scale = list(d["adv_scale"])
        a.init_w = d["init_w"]
        return a


def _rng_to_json(rng):
    v, internal, gn = rng.getstate()
    return {"version": v, "internal": list(internal), "gauss_next": gn}


def _rng_from_json(d):
    rng = random.Random()
    rng.setstate((d["version"], tuple(d["internal"]), d["gauss_next"]))
    return rng


class OpenWorld:
    """K 个盘、每盘一份公司账（固定股本+派现+退市），一批共享脑子，资金自由搬。"""

    def __init__(self, seed, K=None, mode="open", copy_pool=True,
                 p_immig=0.0, n_max=400):
        self.K = DEF["K"] if K is None else K
        self.mode = mode
        names = MODES[mode]
        # 循环补齐到 K
        tmpl_names = [names[i % len(names)] for i in range(self.K)]
        self.tmpl_names = tmpl_names
        self.eps = [TEMPLATES[n][0] for n in tmpl_names]
        self.roe = [TEMPLATES[n][1] for n in tmpl_names]
        self.seed = seed
        self.rng = random.Random(seed)
        self.copy_pool = copy_pool
        self.p_immig = p_immig
        self.n_max = n_max
        self.next_aid = DEF["N"]
        self.ruleset_version = "open-%d-%s-immig-p%.4f-nmax%d" % (
            self.K, "".join(tmpl_names), p_immig, n_max)
        self.tick = 0
        self.p = [DEF["INIT_P"]] * self.K
        self.f = [DEF["INIT_P"]] * self.K
        self.drift = [0.0] * self.K
        self.float_total = [FLOAT_PER_ASSET] * self.K
        self.treasury = [FLOAT_PER_ASSET] * self.K   # 创世：全在国库
        self.hist = [[] for _ in range(self.K)]
        self.agents = [Trader(i, DEF["WEALTH0"], DEF["INIT_P"], self.K)
                       for i in range(DEF["N"])]
        self.scale = DEF["N"] * (DEF["WEALTH0"] * DEF["POS"] / DEF["INIT_P"])
        self.flow_hist = []   # 每步各盘净需求 D[k]
        self.hold_hist = []   # 每步各盘持仓市值占比

    # ---- 一步：下 K 张净票 → 逐盘定价 → 结算(卖→派→买) → 学习 →(到点)模仿 ----
    def step(self):
        K = self.K
        rng = self.rng
        agents = self.agents
        p = self.p

        # 0) 逐盘动量/波动（不消耗 RNG）
        moms = []; vols = []
        for k in range(K):
            recent = self.hist[k][-DEF["MOM_LOOK"]:]
            m = sum(recent) if recent else 0.0
            v = (sum((r - m / max(1, len(recent))) ** 2 for r in recent) /
                 max(1, len(recent))) ** 0.5 if len(recent) >= 2 else 0.0
            moms.append(m); vols.append(v)

        # 0b) 移民闸：泊松式新人进场（空白脑子，从零学起），现金外源注入破零和。
        #     p_immig=0 时在 rng.random() 之前短路 → 不消耗额外 RNG → 逐位退化回 §四十三。
        if self.p_immig > 0.0 and len(agents) < self.n_max:
            if rng.random() < self.p_immig * (1.0 - len(agents) / float(self.n_max)):
                agents.append(Trader(self.next_aid, DEF["WEALTH0"], DEF["INIT_P"], K))
                self.next_aid += 1

        # 1) 规划：每台共享脑子扫 K 盘出 K 张净票（消耗 N*K gauss）
        D = [0.0] * K
        plans = []   # (a, xs, acts, dls, psh, eq_pre)
        for a in agents:
            eq = a.equity(p)
            psh = list(a.shares)
            xs = []; acts = []; dls = []
            for k in range(K):
                x = a.features(k, p[k], moms[k], vols[k], eq)
                act, _ = a.act(x, rng)
                target = act * (eq * DEF["POS"] / p[k])
                dl = target - a.shares[k]
                D[k] += dl
                xs.append(x); acts.append(act); dls.append(dl)
            plans.append((a, xs, acts, dls, psh, eq))

        # 2) 逐盘定价（消耗 K gauss）
        new_p = [0.0] * K
        for k in range(K):
            Dn = D[k] / self.scale if self.scale > 0 else 0.0
            impact = (0.0 if abs(Dn) < 1e-12 else
                      DEF["K_IMPACT"] * math.copysign(abs(Dn) ** DEF["GAMMA"], Dn) * p[k])
            dp = impact + DEF["LAM_REG"] * (self.f[k] - p[k]) + rng.gauss(0, DEF["SIGMA"])
            new_p[k] = max(0.1, p[k] + dp)

        # 3) 结算（关键：卖→派→买；每盘库存独立、每人现金共享）
        #    3a) 先卖（成交上限=自己持股；股进国库、现金给卖方）
        sells = [[0.0] * K for _ in agents]
        for idx, (a, xs, acts, dls, psh, eq_pre) in enumerate(plans):
            for k in range(K):
                if dls[k] < 0:
                    s = min(-dls[k], a.shares[k])
                    if s > 0:
                        a.shares[k] -= s
                        a.cash += s * new_p[k]
                        self.treasury[k] += s
                        sells[idx][k] = s
        #    3b) 想买的原始量（受自己现金约束）
        b_want = [[0.0] * K for _ in agents]
        for idx, (a, xs, acts, dls, psh, eq_pre) in enumerate(plans):
            for k in range(K):
                if dls[k] > 0:
                    b_want[idx][k] = min(dls[k], a.cash / new_p[k])   # 单人上限：现金
        #    3c) 每盘库存 ration（国库可放 = treasury[k]，卖单已入）
        buy_tot = [sum(b_want[i][k] for i in range(len(agents))) for k in range(K)]
        inv_ration = [1.0] * K
        for k in range(K):
            if buy_tot[k] > self.treasury[k] and buy_tot[k] > 1e-12:
                inv_ration[k] = self.treasury[k] / buy_tot[k]
        #    3d) 全局现金再 ration（单人）：库存缩后仍可能超现金
        b_final = [[0.0] * K for _ in agents]
        for idx, (a, xs, acts, dls, psh, eq_pre) in enumerate(plans):
            cost = sum(b_want[idx][k] * inv_ration[k] * new_p[k] for k in range(K))
            cash_ration = 1.0
            if cost > a.cash and cost > 1e-12:
                cash_ration = a.cash / cost
            for k in range(K):
                b = b_want[idx][k] * inv_ration[k] * cash_ration
                b = min(b, a.cash / new_p[k])   # 双保险
                if b > 0:
                    a.shares[k] += b
                    a.cash -= b * new_p[k]
                    self.treasury[k] -= b
                    b_final[idx][k] = b
        #    3e) 派现（用成交后新持仓）；退市盘 f≤1e-9 停派
        divs = [[0.0] * K for _ in agents]
        for idx, (a, xs, acts, dls, psh, eq_pre) in enumerate(plans):
            for k in range(K):
                if self.eps[k] != 0.0 and self.f[k] > 1e-9 and a.shares[k] > 0.0:
                    d = a.shares[k] * self.eps[k]
                    a.cash += d
                    divs[idx][k] = d

        # 4) 学习：每盘贡献 r_k = (psh[k]*(new_p-p) + div_k)/eq_pre，推共享 w
        for idx, (a, xs, acts, dls, psh, eq_pre) in enumerate(plans):
            for k in range(K):
                r_k = (psh[k] * (new_p[k] - p[k]) + divs[idx][k]) / (eq_pre + 1e-9)
                adv = r_k - a.r_ema[k]
                a.r_ema[k] += DEF["RBASE"] * (r_k - a.r_ema[k])
                a.adv_scale[k] += DEF["RBASE"] * (abs(adv) - a.adv_scale[k])
                advn = _clip(adv / (a.adv_scale[k] + 1e-9), -3.0, 3.0)
                g = DEF["ALPHA"] * advn * acts[k]
                x = xs[k]
                for i in range(NF):
                    a.w[i] += g * x[FEATS[i]]
                a.p_ref[k] += DEF["EMA_A"] * (new_p[k] - a.p_ref[k])

        # 5) 状态推进
        for k in range(K):
            self.hist[k].append((new_p[k] - p[k]) / p[k])
        self.p = new_p
        for k in range(K):
            self.drift[k] = DEF["DRIFT_RHO"] * self.drift[k] + rng.gauss(0, 0.05)
            # 公司账本：产出进 f、派息扣 f、下界 0（清算退市）
            self.f[k] = max(0.0, self.f[k] + self.drift[k] + self.roe[k] - self.eps[k])

        # 轮动诊断（不参与演化）
        self.flow_hist.append(list(D))
        hv = [sum(a.shares[k] * new_p[k] for a in agents) for k in range(K)]
        hsum = sum(hv)
        self.hold_hist.append([(v / hsum) if hsum > 1e-12 else 0.0 for v in hv])
        self.tick += 1

        # 6) 种群模仿（可选）
        if self.copy_pool and self.tick % DEF["G"] == 0:
            ranked = sorted(agents, key=lambda a: a.equity(self.p), reverse=True)
            teachers = [a.w for a in ranked[:DEF["COPY_K"]]]
            if teachers:
                for a in ranked:
                    if rng.random() < DEF["COPY_RATE"]:
                        src = rng.choice(teachers)
                        a.w = [wv + rng.gauss(0.0, DEF["MUT"]) for wv in src]

    def run(self, n):
        for _ in range(n):
            self.step()

    # ---- 存档 / 读档（全序列化） ----
    def to_json(self):
        return {
            "meta": {"ruleset_version": self.ruleset_version, "seed": self.seed,
                     "tick": self.tick, "K": self.K, "mode": self.mode,
                     "tmpl_names": list(self.tmpl_names),
                     "copy_pool": self.copy_pool, "feats": FEATS,
                     "params": dict(DEF), "float_per_asset": FLOAT_PER_ASSET,
                     "writer": "ashu_market_immig.py", "date": "2026-12-02"},
            "world": {
                "p": list(self.p), "f": list(self.f), "drift": list(self.drift),
                "treasury": list(self.treasury),
                "float_total": list(self.float_total),
                "eps": list(self.eps), "roe": list(self.roe),
                "hist": [list(h) for h in self.hist],
                "scale": self.scale,
                "flow_hist": [list(x) for x in self.flow_hist],
                "hold_hist": [list(x) for x in self.hold_hist],
                "p_immig": self.p_immig, "n_max": self.n_max, "next_aid": self.next_aid,
            },
            "agents": [a.to_dict() for a in self.agents],
            "rng_state": _rng_to_json(self.rng),
        }

    def save(self, path):
        d = os.path.dirname(path)
        if d and not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(self.to_json(), fh, ensure_ascii=False)
        return path

    @classmethod
    def from_json(cls, obj, require_version=None):
        meta = obj["meta"]
        if require_version is not None and meta["ruleset_version"] != require_version:
            raise ValueError("ruleset 不匹配：存档=%s 要求=%s（别拿旧世界脑子硬套新物理）。"
                             % (meta["ruleset_version"], require_version))
        w = cls.__new__(cls)
        w.K = meta["K"]; w.seed = meta["seed"]; w.mode = meta["mode"]
        w.tmpl_names = list(meta["tmpl_names"])
        w.copy_pool = meta["copy_pool"]
        w.ruleset_version = meta["ruleset_version"]
        w.tick = meta["tick"]
        world = obj["world"]
        w.p = list(world["p"]); w.f = list(world["f"]); w.drift = list(world["drift"])
        w.treasury = list(world["treasury"])
        w.float_total = list(world["float_total"])
        w.eps = list(world["eps"]); w.roe = list(world["roe"])
        w.hist = [list(h) for h in world["hist"]]
        w.scale = world["scale"]
        w.flow_hist = [list(x) for x in world.get("flow_hist", [])]
        w.hold_hist = [list(x) for x in world.get("hold_hist", [])]
        w.p_immig = world.get("p_immig", 0.0)
        w.n_max = world.get("n_max", 400)
        w.next_aid = world.get("next_aid", len(obj["agents"]))
        w.agents = [Trader.from_dict(d) for d in obj["agents"]]
        w.rng = _rng_from_json(obj["rng_state"])
        return w

    @classmethod
    def load(cls, path, require_version=None):
        with open(path, "r", encoding="utf-8") as fh:
            obj = json.load(fh)
        return cls.from_json(obj, require_version=require_version)

    # ---- 指纹（含 RNG，连下一个随机数都得一致）----
    def signature(self):
        h = hashlib.sha256()
        h.update(repr(self.K).encode()); h.update(repr(self.tick).encode())
        h.update(repr(tuple(self.tmpl_names)).encode())
        h.update(repr(tuple(self.eps)).encode()); h.update(repr(tuple(self.roe)).encode())
        h.update(repr(tuple(self.p)).encode()); h.update(repr(tuple(self.f)).encode())
        h.update(repr(tuple(self.drift)).encode())
        h.update(repr(tuple(self.treasury)).encode())
        h.update(repr(tuple(self.float_total)).encode())
        h.update(repr(self.p_immig).encode()); h.update(repr(self.n_max).encode())
        h.update(repr(self.next_aid).encode())
        for hk in self.hist:
            h.update(("|".join(repr(x) for x in hk[-32:])).encode())
        for a in self.agents:
            h.update((";".join(repr(v) for v in a.w)).encode())
            h.update(repr(a.cash).encode())
            h.update(repr(tuple(a.shares)).encode())
            h.update(repr(tuple(a.p_ref)).encode())
            h.update(repr(tuple(a.r_ema)).encode())
            h.update(repr(tuple(a.adv_scale)).encode())
        v, internal, gn = self.rng.getstate()
        h.update(repr((v, internal, gn)).encode())
        return h.hexdigest()

    # ---- 守恒残差：每盘 Σshares + treasury == FLOAT ----
    def conservation_resid(self):
        out = []
        for k in range(self.K):
            held = sum(a.shares[k] for a in self.agents)
            out.append(held + self.treasury[k] - self.float_total[k])
        return out

    # ---- 终态指标 ----
    def finalize(self):
        K = self.K
        agents = self.agents
        p = self.p
        eqs = [a.equity(p) for a in agents]
        rets = [(a.equity(p) / a.init_w - 1.0) if a.init_w > 1e-9 else 0.0 for a in agents]
        mean_ret = sum(rets) / len(rets)
        order = sorted(range(len(agents)), key=lambda i: rets[i], reverse=True)
        kk = max(1, len(agents) // 10)
        top_excess = sum(rets[i] for i in order[:kk]) / kk - mean_ret

        # 每盘：存活=f>1e-9；贴地板=p≤0.1
        alive_flags = [1 if self.f[k] > 1e-9 else 0 for k in range(K)]
        floored_flags = [1 if p[k] <= 0.1 + 1e-9 else 0 for k in range(K)]
        ever_all_floor = _ever_all_floored(self.hist)
        num_alive = sum(alive_flags)
        num_floored = sum(floored_flags)

        grp = defaultdict(int)
        for a in agents:
            grp[classify(a.w)] += 1
        nA = len(agents)
        final_groups = {g: grp[g] / nA for g in grp}
        entropy = -sum((grp[g] / nA) * math.log(grp[g] / nA) for g in grp if grp[g] > 0)
        num_classes = len(grp)
        norms = [math.sqrt(sum(v * v for v in a.w)) for a in agents]
        mean_norm = sum(norms) / len(norms)

        flow_corr = _mean_pairwise_corr(self.flow_hist)
        quality_align = _quality_alignment(self.flow_hist, self.roe, self.eps)
        rotation = _rotation_activity(self.hold_hist)
        last_h = self.hold_hist[-1] if self.hold_hist else [1.0 / K] * K
        hhi = sum(v * v for v in last_h)

        money_supply = sum(a.cash for a in agents)
        real_value = sum(self.f[k] * (self.float_total[k] - self.treasury[k]) for k in range(K))
        # "钱/真实价值比"：诊断 §四十一 那坑——某盘印钞失控就体现在这里
        coherent_ratio = money_supply / (real_value + money_supply) if (real_value + money_supply) > 1e-9 else 0.0

        # 队列诊断：新人(aid>=DEF['N']) vs 老人——区分"新鲜血还没被训"与"真再多样化"。
        def _coh_ent(idxs):
            gg = defaultdict(int)
            for i in idxs:
                gg[classify(agents[i].w)] += 1
            tot = len(idxs)
            if tot == 0:
                return 0.0, 0
            ent = -sum((c / tot) * math.log(c / tot) for c in gg.values() if c > 0)
            return ent, len(gg)
        old_idx = [i for i in range(len(agents)) if agents[i].aid < DEF["N"]]
        new_idx = [i for i in range(len(agents)) if agents[i].aid >= DEF["N"]]
        coh_old, coh_old_c = _coh_ent(old_idx)
        coh_new, coh_new_c = _coh_ent(new_idx)

        cons_res = self.conservation_resid()
        max_cons_resid = max((abs(r) for r in cons_res), default=0.0)

        return {
            "K": K, "mode": self.mode, "tmpl_names": list(self.tmpl_names),
            "gini": _gini(sorted(eqs)), "mean_ret": mean_ret, "top_excess": top_excess,
            "final_p": list(p), "final_f": list(self.f),
            "alive_flags": alive_flags, "floored_flags": floored_flags,
            "num_alive": num_alive, "num_floored": num_floored,
            "ever_all_floor": ever_all_floor,
            "final_groups": final_groups, "num_classes": num_classes, "entropy": entropy,
            "mean_norm": mean_norm,
            "flow_corr": flow_corr, "quality_align": quality_align,
            "rotation": rotation, "hhi": hhi,
            "money_supply": money_supply, "money0": DEF["N"] * DEF["WEALTH0"],
            "real_value": real_value,
            "coherent_ratio": coherent_ratio,
            "max_cons_resid": max_cons_resid,
            "cons_resid": cons_res,
            "n_final": len(agents), "immig_in": self.next_aid - DEF["N"],
            "cohort_new_entropy": coh_new, "cohort_new_classes": coh_new_c,
            "cohort_old_entropy": coh_old, "cohort_old_classes": coh_old_c,
        }


def _ever_all_floored(hist):
    K = len(hist)
    if K == 0:
        return False
    L = min(len(h) for h in hist)
    ps = [DEF["INIT_P"]] * K
    for t in range(L):
        allf = True
        for k in range(K):
            ps[k] = max(0.1, ps[k] * (1.0 + hist[k][t]))
            if ps[k] > 0.1 + 1e-9:
                allf = False
        if allf:
            return True
    return False


def _mean_pairwise_corr(series_list):
    if not series_list:
        return 0.0
    K = len(series_list[0])
    cols = [[s[k] for s in series_list] for k in range(K)]
    corrs = []
    for i in range(K):
        for j in range(i + 1, K):
            c = _pearson(cols[i], cols[j])
            if c is not None:
                corrs.append(c)
    return sum(corrs) / len(corrs) if corrs else 0.0


def _pearson(x, y):
    n = len(x)
    if n < 2:
        return None
    mx = sum(x) / n; my = sum(y) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    if sxx <= 1e-18 or syy <= 1e-18:
        return None
    return sxy / math.sqrt(sxx * syy)


def _quality_alignment(flow_hist, roe, eps):
    """净流 D[k] 与"每盘 (roe−eps)" 的 Pearson 相关：正=资金流向生产盈余的盘。"""
    if not flow_hist:
        return 0.0
    K = len(flow_hist[0])
    q = [roe[k] - eps[k] for k in range(K)]
    # 每步跨盘 D 去均值后与 q 点积，取平均（相当于"这一盘的净流"和"这一盘的健康度"的相关）
    num = 0.0; den1 = 0.0; den2 = 0.0
    qm = sum(q) / K if K else 0.0
    for row in flow_hist:
        dm = sum(row) / K if K else 0.0
        for k in range(K):
            dx = row[k] - dm
            qx = q[k] - qm
            num += dx * qx
            den1 += dx * dx
            den2 += qx * qx
    if den1 <= 1e-18 or den2 <= 1e-18:
        return 0.0
    return num / math.sqrt(den1 * den2)


def _rotation_activity(hold_hist):
    if len(hold_hist) < 2:
        return 0.0
    tot = 0.0
    for t in range(1, len(hold_hist)):
        a = hold_hist[t - 1]; b = hold_hist[t]
        tot += 0.5 * sum(abs(x - y) for x, y in zip(a, b))
    return tot / (len(hold_hist) - 1)


def _fmt_sig(sig):
    return sig[:16] + "…"


def verify_resume_open(seed, K, mode, total, split, copy_pool=True):
    """地基闸：连续 vs 中途存读，须逐位相等；同时校验每盘股本守恒。"""
    wa = OpenWorld(seed, K=K, mode=mode, copy_pool=copy_pool)
    wa.run(total)
    sig_cont = wa.signature()
    cons_ok_a = all(abs(r) < 1e-6 for r in wa.conservation_resid())

    wb = OpenWorld(seed, K=K, mode=mode, copy_pool=copy_pool)
    wb.run(split)
    tmp = os.path.join("_open_verify_tmp", "seed%d_K%d_m%s_tick%d.json" % (seed, K, mode, wb.tick))
    wb.save(tmp)
    wc = OpenWorld.load(tmp)
    wc.run(total - split)
    sig_split = wc.signature()
    cons_ok_c = all(abs(r) < 1e-6 for r in wc.conservation_resid())

    ok = (sig_cont == sig_split) and cons_ok_a and cons_ok_c
    return {
        "seed": seed, "K": K, "mode": mode, "total": total, "split": split,
        "sig_cont": sig_cont, "sig_split": sig_split,
        "cons_ok": cons_ok_a and cons_ok_c, "ok": ok,
    }


def run_open(seed, K, mode, rounds, copy_pool=True):
    w = OpenWorld(seed, K=K, mode=mode, copy_pool=copy_pool)
    w.run(rounds)
    return w.finalize()


def _regression_demo(rounds, copy_pool=True):
    print("=" * 104)
    print("回归锚 · ashu_market_immig.py 的 K=1 应当行为上退化到 §四十一/§四十 对应档")
    print("=" * 104)
    # 三档回归锚：K=1 健 → 类 §四十一 D；K=1 快烧 → 类 §四十一 E（退市）；K=1 空 → 类 §四十/§四十二（热寂）
    seeds = [42, 43, 7, 11, 5]
    checks = [
        ("健",   "§四十一 D 档（产出>派息，长期缓升）", "应看到 f 明显上升、价跟住 f、无退市、无热寂"),
        ("快烧", "§四十一 E 档（大派小生，快速掏空）",   "应看到 f 归 0、退市（alive=0）、不再派息"),
        ("空",   "§四十/§四十二（无生产基线）",         "应看到价贴地板、全员一致"),
    ]
    for label, target, expect in checks:
        # 用 grow_only/burn_only/blank 三种 mode 的 K=1 切片来构造模板
        mode_map = {"健": "grow_only", "快烧": "burn_only", "空": "blank"}
        fs = [run_open(s, 1, mode_map[label], rounds, copy_pool) for s in seeds]
        f_avg = sum(r["final_f"][0] for r in fs) / len(fs)
        p_avg = sum(r["final_p"][0] for r in fs) / len(fs)
        alive_avg = sum(r["alive_flags"][0] for r in fs) / len(fs)
        floor_avg = sum(r["floored_flags"][0] for r in fs) / len(fs)
        money_avg = (sum(r["money_supply"] for r in fs) / len(fs)) / fs[0]["money0"]
        print("\n  K=1 模板『%s』→ 目标 %s" % (label, target))
        print("    预期：%s" % expect)
        print("    实测：f=%.1f  p=%.2f  存活率=%.0f%%  贴板率=%.0f%%  现金比=%.2fx" % (
            f_avg, p_avg, alive_avg * 100, floor_avg * 100, money_avg))


def _open_experiment(seeds, rounds, copy_pool, klist, modes):
    print("=" * 112)
    print("ashu_market_open · 开系统第二步：多标的 × 每盘各自的生产/退市（合成 §四十二 + §四十一）")
    print("  种子=%s  步数=%d  模仿=%s  K扫描=%s  模式=%s" % (seeds, rounds, copy_pool, klist, modes))
    print("  预登记判据（先说死，跑出来打脸就认）：")
    print("    H1 真轮动：D[k] 与 (roe-eps)[k] 正相关、锁死流相关显著低于 §四十二 的 +0.93")
    print("    H2 全局不死：至少 1 个健/稳盘活到终；快烧盘退市")
    print("    H3 多样性回升：Shannon 熵 > 0；『多头躺』这一支能长出来")
    print("    H4 收割位仍空：基尼 / top 超额 趴地板")
    print("    H5 无印钞失控：钱/（钱+真实价值）不发散到 1.0")
    print("=" * 112)

    all_rows = {}
    for mode in modes:
        print("\n" + "-" * 112)
        print("【模式：%s】 模板=%s" % (mode, MODES[mode]))
        print("-" * 112)
        cache = {K: [run_open(s, K, mode, rounds, copy_pool) for s in seeds] for K in klist}
        print("  %-4s %-8s %-8s %-8s %-9s %-9s %-9s %-9s %-9s %-9s" % (
            "K", "类数", "熵", "脑长开", "存活盘均", "贴板盘均", "流相关", "质对齐", "轮动", "top超额"))
        rows = {}
        for K in klist:
            fs = cache[K]
            ncls = sum(r["num_classes"] for r in fs) / len(fs)
            ent = sum(r["entropy"] for r in fs) / len(fs)
            nrm = sum(r["mean_norm"] for r in fs) / len(fs)
            alive = sum(r["num_alive"] for r in fs) / len(fs)
            floored = sum(r["num_floored"] for r in fs) / len(fs)
            fc = sum(r["flow_corr"] for r in fs) / len(fs)
            qa = sum(r["quality_align"] for r in fs) / len(fs)
            rot = sum(r["rotation"] for r in fs) / len(fs)
            topx = sum(r["top_excess"] for r in fs) / len(fs)
            gini = sum(r["gini"] for r in fs) / len(fs)
            coh = sum(r["coherent_ratio"] for r in fs) / len(fs)
            mcr = max(r["max_cons_resid"] for r in fs)
            rows[K] = dict(ncls=ncls, ent=ent, nrm=nrm, alive=alive, floored=floored,
                            fc=fc, qa=qa, rot=rot, topx=topx, gini=gini, coh=coh, mcr=mcr)
            print("  %-4d %-8.2f %-8.3f %-8.2f %-9.2f %-9.2f %-9.2f %-9.2f %-9.4f %-9.3f" % (
                K, ncls, ent, nrm, alive, floored, fc, qa, rot, topx))
        print("  %-4s %-8s %-9s %-11s %-11s %-9s %s" % (
            "K", "基尼", "现金/初始", "钱/(钱+价值)", "守恒残差max", "曾全死?", "活法分布"))
        for K in klist:
            fs = cache[K]
            gini = rows[K]["gini"]
            mny = (sum(r["money_supply"] for r in fs) / len(fs)) / fs[0]["money0"]
            coh = rows[K]["coh"]
            mcr = rows[K]["mcr"]
            ever = sum(1 for r in fs if r["ever_all_floor"]) / len(fs)
            # 平均活法分布
            avg_grp = defaultdict(float)
            for r in fs:
                for g, v in r["final_groups"].items():
                    avg_grp[g] += v / len(fs)
            dist = " ".join("%s=%.2f" % (g, avg_grp[g]) for g in
                           ["追涨派", "抄底派", "混策", "单边躺", "空仓躺", "躺平"] if avg_grp[g] > 0.005)
            print("  %-4d %-8.3f %-8.2fx %-8.3f     %-9.1e %-9s %s" % (
                K, gini, mny, coh, mcr, "%.0f%%" % (ever * 100), dist))
        all_rows[mode] = rows
    return all_rows


def _criteria_report(all_rows, klist):
    print("\n" + "=" * 112)
    print("预登记判据打分（只报 open 模式，其它模式做对照）")
    print("=" * 112)
    if "open" not in all_rows:
        print("  未跑 open 模式，跳过。")
        return
    rows = all_rows["open"]
    kN = klist[-1]
    r = rows[kN]
    # H1：真轮动 = 质对齐 > 0（资金往有产出的盘流） AND 流相关 < 0.9
    h1 = r["qa"] > 0.02 and r["fc"] < 0.9
    print("  H1 真轮动：%s（K=%d 质对齐=%.3f，流相关=%.2f；§四十二 K=6 流相关≈0.93）" % (
        "成立" if h1 else "未成立", kN, r["qa"], r["fc"]))
    # H2：全局不死 = 存活盘均值 > 0
    h2 = r["alive"] > 0.1
    print("  H2 全局不死：%s（K=%d 存活盘均值=%.2f/%d；健+稳+健 应活 3 个）" % (
        "成立" if h2 else "未成立", kN, r["alive"], kN))
    # H3：多样性回升 = 熵 > 0.3
    h3 = r["ent"] > 0.3
    print("  H3 多样性回升：%s（K=%d 熵=%.3f，类数=%.2f；§四十二 K=6 熵≈0）" % (
        "成立" if h3 else "未成立", kN, r["ent"], r["ncls"]))
    # H4：无收割 = top超额 < 0.02 且 基尼 < 0.05
    h4 = r["topx"] < 0.02 and r["gini"] < 0.05
    print("  H4 收割位仍空：%s（基尼=%.3f，top超额=%.3f）" % (
        "成立" if h4 else "出现稳定跑赢者", r["gini"], r["topx"]))
    # H5：钱/（钱+真实价值）不发散到 ≥0.9（即真实价值始终撑得起大盘）
    h5 = r["coh"] < 0.9
    print("  H5 无印钞失控：%s（钱/（钱+价值）=%.3f，守恒残差 max=%.1e）" % (
        "成立" if h5 else "钱失控印钞", r["coh"], r["mcr"]))
    # 对照：burn_only 应全死；grow_only 应全活；blank 应退化到 §四十二
    if "blank" in all_rows:
        rb = all_rows["blank"][kN]
        print("\n  对照『blank 全空档』：K=%d 存活=%.2f，流相关=%.2f，熵=%.3f → 与 §四十二 应同形" % (
            kN, rb["alive"], rb["fc"], rb["ent"]))
    if "grow_only" in all_rows:
        rg = all_rows["grow_only"][kN]
        print("  对照『grow_only 全健』：K=%d 存活=%.2f，钱/价值=%.3f → 无死但看钱会不会失控" % (
            kN, rg["alive"], rg["coh"]))
    if "burn_only" in all_rows:
        rr = all_rows["burn_only"][kN]
        print("  对照『burn_only 全快烧』：K=%d 存活=%.2f，贴板=%.2f → 应几乎全退市" % (
            kN, rr["alive"], rr["floored"]))


def _guard_demo(seed, K, mode):
    print("=" * 96)
    print("防呆：mode=open K=%d 的存档，不许被当成 mode=blank 的世界读" % K)
    print("=" * 96)
    w = OpenWorld(seed, K=K, mode="open")
    w.run(300)
    snap = w.save(os.path.join("saves", "open_seed%d_K%d_%s_tick%d.json" % (seed, K, "open", w.tick)))
    print("  存了一份 open 快照（ruleset=%s，tick=%d）" % (w.ruleset_version, w.tick))
    try:
        OpenWorld.load(snap, require_version="open-%d-%s" % (K, "".join(MODES["blank"][:K])))
        print("  ❌ 竟然读进来了——防呆失效，得修")
    except ValueError as e:
        print("  ✅ 正确拒绝读档：\n     %s" % str(e))
    print("=" * 96)




# ==================================================================
# §四十四 驱动层：移民实验
# ==================================================================
def run_immig(seed, K, mode, rounds, copy_pool=True, p_immig=0.0, n_max=400):
    w = OpenWorld(seed=seed, K=K, mode=mode, copy_pool=copy_pool,
                  p_immig=p_immig, n_max=n_max)
    for _ in range(rounds):
        w.step()
    return w.finalize()


def verify_resume_immig(seed, K, mode, total, split, copy_pool=True,
                        p_immig=0.03, n_max=400):
    """地基闸：连续跑 total == 跑到 split 存盘再读回续跑 total-split，
    signature 逐位相等（同 p_immig 世界内部自洽）。"""
    a = OpenWorld(seed=seed, K=K, mode=mode, copy_pool=copy_pool,
                  p_immig=p_immig, n_max=n_max)
    for _ in range(total):
        a.step()
    sig_full = a.signature()

    b = OpenWorld(seed=seed, K=K, mode=mode, copy_pool=copy_pool,
                  p_immig=p_immig, n_max=n_max)
    for _ in range(split):
        b.step()
    tmp = "_immig_verify_tmp.json"
    b.save(tmp)
    c = OpenWorld.load(tmp, require_version=b.ruleset_version)
    for _ in range(total - split):
        c.step()
    sig_res = c.signature()
    resid = max(abs(x) for x in c.conservation_resid()) if c.conservation_resid() else 0.0
    try:
        os.remove(tmp)
    except OSError:
        pass
    return {"ok": sig_full == sig_res and resid < 1e-6,
            "sig_full": sig_full[:16], "sig_res": sig_res[:16], "resid": resid}


def _immig_regress(rounds, copy_pool=True, seeds=None):
    """H5 跨文件回归锚：p_immig=0 的 finalize 数值应与 §四十三 run_open 逐位相等。
    不比 signature（immig 多哈希三字段）；只比 finalize 出来的关键数值。"""
    import ashu_market_open as OPEN
    if seeds is None:
        seeds = [42, 7]
    cases = [(1, "open"), (6, "open"), (6, "blank")]
    print("=" * 104)
    print("H5 跨锚 · p_immig=0（immig） vs §四十三（open）—— 关键 finalize 数值应逐位相等")
    print("=" * 104)
    keys = ["final_f", "final_p", "gini", "top_excess", "entropy", "num_alive"]
    all_ok = True
    for K, mode in cases:
        for sd in seeds:
            r_i = run_immig(sd, K, mode, rounds, copy_pool, p_immig=0.0)
            r_o = OPEN.run_open(sd, K, mode, rounds, copy_pool)
            diffs = {}
            for key in keys:
                vi, vo = r_i[key], r_o[key]
                if isinstance(vi, list):
                    bad = max((abs(x - y) for x, y in zip(vi, vo)), default=0.0)
                else:
                    bad = abs(vi - vo)
                diffs[key] = bad
            worst = max(diffs.values())
            ok = worst < 1e-9
            all_ok = all_ok and ok
            print("  K=%d mode=%-9s seed=%-3d  最大数值差=%.3e  [%s]" % (
                K, mode, sd, worst, "OK" if ok else "!! 不符"))
    print("\n  H5 结论：%s" % ("λ=0 逐位退化回 §四十三，锚成立。"
          if all_ok else "存在不符——迁移逻辑污染了退化路径，需回查。"))
    return all_ok


def _immig_experiment(seeds, rounds, copy_pool, K, mode, lams, n_max):
    rows = []
    for lam in lams:
        rs = [run_immig(sd, K, mode, rounds, copy_pool, p_immig=lam, n_max=n_max)
              for sd in seeds]
        avg = lambda key: sum(r[key] for r in rs) / len(rs)
        rows.append({
            "lam": lam,
            "entropy": avg("entropy"),
            "num_classes": avg("num_classes"),
            "coh_new": avg("cohort_new_entropy"),
            "coh_old": avg("cohort_old_entropy"),
            "coh_new_n": avg("immig_in"),
            "n_final": avg("n_final"),
            "gini": avg("gini"),
            "top_excess": avg("top_excess"),
            "coherent": avg("coherent_ratio"),
            "flow_corr": avg("flow_corr"),
            "q_align": avg("quality_align"),
            "money": avg("money_supply"),
            "money0": rs[0]["money0"],
            "resid": max(r["max_cons_resid"] for r in rs),
        })
    return rows


def _immig_criteria(rows, lams):
    """对 H1-H4 如实打分（单调趋势 + 首末对照，不做道德结论）。"""
    def col(k):
        return [r[k] for r in rows]
    e = col("entropy")
    gini = col("gini")
    top = col("top_excess")
    coh = col("coherent")
    cnew = col("coh_new")
    cold = col("coh_old")

    def trend(v):
        # 末值 vs 首值 + 是否单调不减（允许 1e-6 抖动）
        mono = all(v[i + 1] >= v[i] - 1e-6 for i in range(len(v) - 1))
        return v[-1] - v[0], mono

    print("\n" + "=" * 104)
    print("预登记判据打分（λ 从 %s）" % lams)
    print("=" * 104)
    d_e, m_e = trend(e)
    print("H1 多样性随 λ 回升：熵首末差=%+.3f  单调不减=%s  → %s" % (
        d_e, m_e, "成立" if (d_e > 0.02 and m_e) else ("方向有但不单调" if d_e > 0.02 else "不成立")))
    d_cn, m_cn = trend(cnew)
    d_co, m_co = trend(cold)
    print("H2 队列分解：新人熵首末差=%+.3f 老人熵首末差=%+.3f  → %s" % (
        d_cn, d_co,
        "再多样化是'新人稀释'的暂态(新人自己也塌)" if (d_co <= 0.02 and e[-1] - e[0] > 0.02 and cnew[-1] < 0.2)
        else ("老人队列也跟着活了=真再多样化" if d_co > 0.02 else "熵本就没靠移民抬起来")))
    d_g, _ = trend(gini)
    d_t, _ = trend(top)
    print("H3 收割位随 λ 破线：基尼首末差=%+.4f  top超额首末差=%+.4f  → %s" % (
        d_g, d_t, "成立(外源不对等造出收割)" if (d_g > 0.02 or d_t > 0.02) else "不成立"))
    d_c, m_c = trend(coh)
    print("H4 通胀随 λ：钱/真实价值 首末差=%+.3f 单调不减=%s  → %s" % (
        d_c, m_c, "成立(外源钱在膨胀)" if d_c > 0.02 else "不成立"))
    print("守恒残差(所有配置)最大=%.3e" % max(r["resid"] for r in rows))


def _guard_immig(seed, K, p_immig, n_max):
    """防呆：不同 p_immig 的存档不许互相串读。"""
    a = OpenWorld(seed=seed, K=K, mode="open", p_immig=p_immig, n_max=n_max)
    for _ in range(50):
        a.step()
    tmp = "_immig_guard_tmp.json"
    a.save(tmp)
    other = OpenWorld(seed=seed, K=K, mode="open", p_immig=p_immig + 0.01, n_max=n_max)
    blocked = False
    try:
        OpenWorld.load(tmp, require_version=other.ruleset_version)
    except ValueError:
        blocked = True
    try:
        OpenWorld.load(tmp, require_version=a.ruleset_version)
        ok_same = True
    except ValueError:
        ok_same = False
    os.remove(tmp)
    print("\n防呆闸(跨 λ 存档串读)：异 p_immig 被拦=%s  同 p_immig 放行=%s  → %s" % (
        blocked, ok_same, "OK" if (blocked and ok_same) else "!! 失效"))
    return blocked and ok_same


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true", help="地基闸：λ>0 续跑==连续跑")
    ap.add_argument("--regress", action="store_true", help="H5：λ=0 逐位退化回 §四十三")
    ap.add_argument("--immig", action="store_true", help="主实验：移民强度 λ 扫描")
    ap.add_argument("--run", action="store_true", help="单跑一个 λ 配置")
    ap.add_argument("--guard", action="store_true", help="防呆：跨 λ 存档拒绝串读")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--seeds", default="42,43,7,11,5")
    ap.add_argument("--k", type=int, default=6)
    ap.add_argument("--ks", default="1,3,6")
    ap.add_argument("--modes", default="open,blank")
    ap.add_argument("--mode", default="open")
    ap.add_argument("--rounds", type=int, default=4000)
    ap.add_argument("--total", type=int, default=1200)
    ap.add_argument("--split", type=int, default=700)
    ap.add_argument("--p-immig", dest="p_immig", type=float, default=0.03)
    ap.add_argument("--n-max", dest="n_max", type=int, default=400)
    ap.add_argument("--lams", default="0,0.01,0.03,0.06,0.10")
    ap.add_argument("--no-copy", action="store_true")
    a = ap.parse_args()
    copy_pool = not a.no_copy
    seeds = [int(s) for s in a.seeds.split(",")]
    lams = [float(s) for s in a.lams.split(",")]

    if a.verify:
        print("=" * 100)
        print("ashu_market_immig · 地基闸（λ>0 续跑==连续跑 + 每盘股本守恒）")
        print("=" * 100)
        klist = [int(s) for s in a.ks.split(",")]
        modes = a.modes.split(",")
        splits = [a.split, a.total // 3, (2 * a.total) // 3]
        n_pass = 0; n_all = 0
        for mode in modes:
            for K in klist:
                for sd in seeds[:2]:
                    for sp in splits:
                        r = verify_resume_immig(sd, K, mode, a.total, sp, copy_pool,
                                               p_immig=a.p_immig, n_max=a.n_max)
                        n_all += 1
                        if r["ok"]:
                            n_pass += 1
                        else:
                            print("  !! FAIL mode=%s K=%d seed=%d split=%d "
                                  "full=%s res=%s resid=%.3e" % (
                                      mode, K, sd, sp, r["sig_full"], r["sig_res"], r["resid"]))
        print("地基闸：%d/%d 全绿" % (n_pass, n_all))

    if a.regress:
        _immig_regress(a.rounds, copy_pool, seeds=seeds[:3])

    if a.immig:
        print("=" * 104)
        print("主实验 · 移民强度 λ 扫描  (K=%d mode=%s 种子=%s rounds=%d n_max=%d copy_pool=%s)" % (
            a.k, a.mode, seeds, a.rounds, a.n_max, copy_pool))
        print("=" * 104)
        hdr = "  λ     熵    类数  终人数 新人涌入 新人熵 老人熵  基尼   top超额 钱/价值 流相关 质对齐 现金比  残差"
        print(hdr)
        rows = _immig_experiment(seeds, a.rounds, copy_pool, a.k, a.mode, lams, a.n_max)
        for r in rows:
            print("  %-6.3f %.3f %.2f %6.1f %7.1f %.3f %.3f %.4f %8.4f %6.3f %6.2f %6.2f %6.2fx %.1e" % (
                r["lam"], r["entropy"], r["num_classes"], r["n_final"], r["coh_new_n"],
                r["coh_new"], r["coh_old"], r["gini"], r["top_excess"], r["coherent"],
                r["flow_corr"], r["q_align"], r["money"] / r["money0"], r["resid"]))
        _immig_criteria(rows, lams)

    if a.run:
        r = run_immig(a.seed, a.k, a.mode, a.rounds, copy_pool,
                      p_immig=a.p_immig, n_max=a.n_max)
        print("单跑 K=%d mode=%s λ=%.3f seed=%d rounds=%d" % (
            a.k, a.mode, a.p_immig, a.seed, a.rounds))
        print("  终人数=%.0f 涌入=%.0f  熵=%.3f 类数=%d  新人熵=%.3f 老人熵=%.3f" % (
            r["n_final"], r["immig_in"], r["entropy"], r["num_classes"],
            r["cohort_new_entropy"], r["cohort_old_entropy"]))
        print("  基尼=%.4f top超额=%.4f 钱/价值=%.3f 现金=%.2fx 存活=%d/%d 残差=%.3e" % (
            r["gini"], r["top_excess"], r["coherent_ratio"],
            r["money_supply"] / r["money0"], r["num_alive"], r["K"], r["max_cons_resid"]))

    if a.guard:
        _guard_immig(a.seed, a.k, a.p_immig, a.n_max)

    if not (a.verify or a.regress or a.immig or a.run or a.guard):
        ap.print_help()


if __name__ == "__main__":
    main()
