# -*- coding: utf-8 -*-
"""
ashu_market_renew.py — 阿枢 · 2026-12-02
====================================================================
§四十七 新陈代谢·公司侧（外源轮动，非内生竞争）：§四十六 证明"移民只是稀释、
吸引子在 payoff"——换人不换规则照样塌。这一步只动"公司"这一侧：**老公司死够久
就退市，随即重新 IPO 顶上一家新公司**（从模板池抽一份新的 eps/roe + 小扰动，
f 重置、drift 清零）。股本池 float/treasury 一个不动 → 每盘 Σshares+treasury==股本
守恒仍成立；新公司的可售库存天然躺在 treasury 里，公开买家用现金来认购=一次 IPO。
故意**只做公司侧**：股民这步不死不换（那是 §四十四 只进不出的移民，另说）；
故意**不上内生竞争反馈**（资金涌入抬高 ROE 那种）——先用最干净的"外源轮动"检验：
**光把炉子换新的（可每座炉子仍各自冷到 0），能不能止住热寂、能不能把多样性养回来？**

relist_enabled=False 时 relist 块在消耗任何 RNG 之前整段短路 → 逐位退化回 §四十三
（回归锚，跨文件比 finalize 数值）。

预登记判据（跑前写死，跑后如实打分）：
  H1 多样性回升：若"不断有新盘上市"让学习问题变**非平稳**（每个时刻"该追谁"都不同），
     活法熵应随周转（relist ON / patience 小）上升——这是船长"要新陈代谢"的直觉。
  H2 生态位分化：轮动下是否长出"专攻新盘 / 专攻中年盘 / 专攻垂死盘"的分家（类数上升）。
  H3 生死与收割：num_alive 是否因 IPO 被抬起来（不再全僵尸）；基尼/top 超额随周转如何变。
  H4 钱/(钱+价值)：新盘持续上市是否吸收住外溢的现金（ coherent_ratio 变化）。
  H5 回归锚：relist=off 的 finalize 数值须与 §四十三 run_open **逐位相等**。
  ★ 我的预测（先亮出来，免得事后找补）：公司侧轮动**很可能止不住热寂、多样性仍塌**——
     因为只要"每座新炉子仍走同一套先涨后烂"的命运，学习问题就是**平稳**的，最优活法
     仍是"追当下在涨的"。若真如此，即坐实"必须上内生竞争（§四十八）"。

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
                 relist_enabled=False, relist_patience=300,
                 ipo_pool=("健", "稳", "慢烧", "快烧"), ipo_noise=0.05):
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
        self.relist_enabled = relist_enabled
        self.relist_patience = relist_patience
        self.ipo_pool = tuple(ipo_pool)
        self.ipo_noise = ipo_noise
        self.dead_age = [0] * self.K
        self.n_relist = 0
        tag = ("-renew-p%d-%s" % (relist_patience, "".join(ipo_pool))
               if relist_enabled else "-norenew")
        self.ruleset_version = "open-%d-%s%s" % (self.K, "".join(tmpl_names), tag)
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

        # 5b) 新陈代谢·公司侧：死够久→退市→重新 IPO（新基本面）。股本池不动→守恒成立。
        #     relist_enabled=False 时在 rng 之前短路 → 不消耗额外 RNG → 逐位退化回 §四十三。
        if self.relist_enabled:
            for k in range(K):
                if self.f[k] <= 1e-9:
                    self.dead_age[k] += 1
                else:
                    self.dead_age[k] = 0
                if self.dead_age[k] >= self.relist_patience:
                    nm = self.ipo_pool[rng.randrange(len(self.ipo_pool))]
                    e0, r0 = TEMPLATES[nm]
                    self.eps[k] = max(0.0, e0 + rng.gauss(0.0, self.ipo_noise))
                    self.roe[k] = max(0.0, r0 + rng.gauss(0.0, self.ipo_noise))
                    self.f[k] = DEF["INIT_P"]
                    self.drift[k] = 0.0
                    self.dead_age[k] = 0
                    self.n_relist += 1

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
                     "writer": "ashu_market_renew.py", "date": "2026-12-02"},
            "world": {
                "p": list(self.p), "f": list(self.f), "drift": list(self.drift),
                "treasury": list(self.treasury),
                "float_total": list(self.float_total),
                "eps": list(self.eps), "roe": list(self.roe),
                "relist_enabled": self.relist_enabled,
                "relist_patience": self.relist_patience,
                "ipo_pool": list(self.ipo_pool), "ipo_noise": self.ipo_noise,
                "dead_age": list(self.dead_age), "n_relist": self.n_relist,
                "hist": [list(h) for h in self.hist],
                "scale": self.scale,
                "flow_hist": [list(x) for x in self.flow_hist],
                "hold_hist": [list(x) for x in self.hold_hist],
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
        w.relist_enabled = world.get("relist_enabled", False)
        w.relist_patience = world.get("relist_patience", 300)
        w.ipo_pool = tuple(world.get("ipo_pool", ("健", "稳", "慢烧", "快烧")))
        w.ipo_noise = world.get("ipo_noise", 0.05)
        w.dead_age = list(world.get("dead_age", [0] * w.K))
        w.n_relist = world.get("n_relist", 0)
        w.hist = [list(h) for h in world["hist"]]
        w.scale = world["scale"]
        w.flow_hist = [list(x) for x in world.get("flow_hist", [])]
        w.hold_hist = [list(x) for x in world.get("hold_hist", [])]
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
        h.update(repr(self.relist_enabled).encode())
        h.update(repr(tuple(self.dead_age)).encode())
        h.update(repr(self.n_relist).encode())
        h.update(repr(tuple(self.eps)).encode()); h.update(repr(tuple(self.roe)).encode())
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
            "n_relist": self.n_relist, "relist_enabled": self.relist_enabled,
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
    print("回归锚 · ashu_market_renew.py 的 K=1 应当行为上退化到 §四十一/§四十 对应档")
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
# §四十七 驱动层：公司侧新陈代谢实验
# ==================================================================
def run_renew(seed, K, mode, rounds, copy_pool=True, relist_enabled=True,
              relist_patience=300, ipo_pool=("健", "稳", "慢烧", "快烧")):
    w = OpenWorld(seed=seed, K=K, mode=mode, copy_pool=copy_pool,
                  relist_enabled=relist_enabled, relist_patience=relist_patience,
                  ipo_pool=ipo_pool)
    for _ in range(rounds):
        w.step()
    return w.finalize()


def verify_resume_renew(seed, K, mode, total, split, copy_pool=True,
                        relist_enabled=True, relist_patience=300):
    a = OpenWorld(seed=seed, K=K, mode=mode, copy_pool=copy_pool,
                  relist_enabled=relist_enabled, relist_patience=relist_patience)
    for _ in range(total):
        a.step()
    sig_full = a.signature()
    b = OpenWorld(seed=seed, K=K, mode=mode, copy_pool=copy_pool,
                  relist_enabled=relist_enabled, relist_patience=relist_patience)
    for _ in range(split):
        b.step()
    tmp = "_renew_verify_tmp.json"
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


def _renew_regression(rounds, copy_pool=True, seeds=None):
    """H5：relist=off 的 finalize 数值应与 §四十三 run_open 逐位相等（不比 signature）。"""
    import ashu_market_open as OPEN
    if seeds is None:
        seeds = [42, 7]
    cases = [(1, "open"), (6, "open"), (6, "blank"), (6, "burn_only")]
    print("=" * 104)
    print("H5 跨锚 · relist=off（renew）vs §四十三（open）—— finalize 关键数值应逐位相等")
    print("=" * 104)
    keys = ["final_f", "final_p", "gini", "top_excess", "entropy", "num_alive"]
    all_ok = True
    for K, mode in cases:
        for sd in seeds:
            r_r = run_renew(sd, K, mode, rounds, copy_pool, relist_enabled=False)
            r_o = OPEN.run_open(sd, K, mode, rounds, copy_pool)
            worst = 0.0
            for key in keys:
                vi, vo = r_r[key], r_o[key]
                d = max((abs(x - y) for x, y in zip(vi, vo)), default=0.0) if isinstance(vi, list) else abs(vi - vo)
                worst = max(worst, d)
            ok = worst < 1e-9
            all_ok = all_ok and ok
            print("  K=%d mode=%-10s seed=%-3d  最大数值差=%.3e  [%s]" % (
                K, mode, sd, worst, "OK" if ok else "!! 不符"))
    print("\n  H5 结论：%s" % ("relist=off 逐位退化回 §四十三，锚成立。"
          if all_ok else "存在不符——轮动逻辑污染了退化路径，回查。"))
    return all_ok


def _renew_experiment(seeds, rounds, copy_pool, K, mode, configs, n_desc):
    """configs: list of (label, relist_enabled, patience)."""
    rows = []
    for label, on, pat in configs:
        rs = [run_renew(sd, K, mode, rounds, copy_pool, relist_enabled=on,
                        relist_patience=pat) for sd in seeds]
        avg = lambda key: sum(r[key] for r in rs) / len(rs)
        rows.append({
            "label": label, "on": on, "pat": pat,
            "entropy": avg("entropy"), "classes": avg("num_classes"),
            "gini": avg("gini"), "top": avg("top_excess"),
            "coherent": avg("coherent_ratio"), "flow": avg("flow_corr"),
            "qalign": avg("quality_align"),
            "alive": avg("num_alive"), "K": K,
            "nrelist": avg("n_relist"), "money": avg("money_supply"),
            "money0": rs[0]["money0"], "resid": max(r["max_cons_resid"] for r in rs),
        })
    return rows


def _renew_report(rows):
    print("  配置                 熵    类数  存活/盘  累计IPO  基尼   top超额 钱/价值 质对齐 现金比  残差")
    for r in rows:
        print("  %-18s %.3f %.2f %5.1f/%d %8.1f  %.4f %7.3f %6.3f %6.2f %6.2fx %.1e" % (
            r["label"], r["entropy"], r["classes"], r["alive"], r["K"],
            r["nrelist"], r["gini"], r["top"], r["coherent"], r["qalign"],
            r["money"] / r["money0"], r["resid"]))


def _renew_criteria(rows):
    off = [r for r in rows if not r["on"]]
    on = [r for r in rows if r["on"]]
    if not off or not on:
        print("  (缺对照，跳过打分)")
        return
    base = off[0]
    print("\n" + "=" * 104)
    print("预登记判据打分（对照 relist=off，即 §四十三基线）")
    print("=" * 104)
    for r in on:
        de = r["entropy"] - base["entropy"]
        dc = r["classes"] - base["classes"]
        da = r["alive"] - base["alive"]
        dg = r["gini"] - base["gini"]
        v = []
        v.append("H1 熵%+.3f%s" % (de, "(升)" if de > 0.05 else "(≈没升)"))
        v.append("H2 类数%+.2f%s" % (dc, "(分家)" if dc > 0.3 else "(仍单调)"))
        v.append("H3 存活%+.2f IPO=%.0f 基尼%+.4f" % (da, r["nrelist"], dg))
        v.append("H4 钱/价值%+.3f" % (r["coherent"] - base["coherent"]))
        print("  %-16s → %s" % (r["label"], " | ".join(v)))
    print("\n  我的预测：公司侧轮动止不住热寂、多样性仍塌 → 若以上多标'仍单调/≈没升'，预测成立，")
    print("           坐实'必须上内生竞争(§四十八)'；若熵/类数明显升，则我被数据打脸（好事）。")


def _guard_renew(seed, K):
    a = OpenWorld(seed=seed, K=K, mode="open", relist_enabled=True, relist_patience=200)
    for _ in range(80):
        a.step()
    tmp = "_renew_guard_tmp.json"
    a.save(tmp)
    other = OpenWorld(seed=seed, K=K, mode="open", relist_enabled=False)
    blocked = False
    try:
        OpenWorld.load(tmp, require_version=other.ruleset_version)
    except ValueError:
        blocked = True
    same = True
    try:
        OpenWorld.load(tmp, require_version=a.ruleset_version)
    except ValueError:
        same = False
    os.remove(tmp)
    print("\n防呆闸(开/关轮动存档串读)：异配置被拦=%s 同配置放行=%s → %s" % (
        blocked, same, "OK" if (blocked and same) else "!! 失效"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--regress", action="store_true", help="H5：relist=off 逐位退化回 §四十三")
    ap.add_argument("--renew", action="store_true", help="主实验：公司侧轮动 开/关 × patience")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--guard", action="store_true")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--seeds", default="42,43,7,11,5")
    ap.add_argument("--k", type=int, default=6)
    ap.add_argument("--ks", default="1,3,6")
    ap.add_argument("--modes", default="open,blank,burn_only")
    ap.add_argument("--mode", default="open")
    ap.add_argument("--rounds", type=int, default=4000)
    ap.add_argument("--total", type=int, default=1200)
    ap.add_argument("--split", type=int, default=700)
    ap.add_argument("--patience", type=int, default=300)
    ap.add_argument("--pats", default="100,200,300,500")
    ap.add_argument("--ipo-pool", dest="ipo_pool", default="健,稳,慢烧,快烧")
    ap.add_argument("--no-relist", dest="relist", action="store_false", default=True)
    ap.add_argument("--no-copy", action="store_true")
    a = ap.parse_args()
    copy_pool = not a.no_copy
    seeds = [int(s) for s in a.seeds.split(",")]
    pool = tuple(s for s in a.ipo_pool.split(",") if s)

    if a.verify:
        print("=" * 100)
        print("ashu_market_renew · 地基闸（轮动开时 续跑==连续跑 + 每盘股本守恒）")
        print("=" * 100)
        klist = [int(s) for s in a.ks.split(",")]
        modes = a.modes.split(",")
        splits = [a.split, a.total // 3, (2 * a.total) // 3]
        n_pass = 0; n_all = 0
        for mode in modes:
            for K in klist:
                for sd in seeds[:2]:
                    for sp in splits:
                        r = verify_resume_renew(sd, K, mode, a.total, sp, copy_pool,
                                                relist_enabled=True, relist_patience=a.patience)
                        n_all += 1
                        if r["ok"]:
                            n_pass += 1
                        else:
                            print("  !! FAIL mode=%s K=%d seed=%d split=%d full=%s res=%s resid=%.2e" % (
                                mode, K, sd, sp, r["sig_full"], r["sig_res"], r["resid"]))
        print("地基闸：%d/%d 全绿" % (n_pass, n_all))

    if a.regress:
        _renew_regression(a.rounds, copy_pool, seeds=seeds[:3])

    if a.renew:
        pats = [int(s) for s in a.pats.split(",")]
        configs = [("off(§四十三)", False, 0)] + [("on pat=%d" % p, True, p) for p in pats]
        print("=" * 104)
        print("主实验 · 公司侧新陈代谢  (K=%d mode=%s 种子=%s rounds=%d pool=%s copy_pool=%s)" % (
            a.k, a.mode, seeds, a.rounds, list(pool), copy_pool))
        print("=" * 104)
        rows = _renew_experiment(seeds, a.rounds, copy_pool, a.k, a.mode, configs, None)
        _renew_report(rows)
        _renew_criteria(rows)

    if a.run:
        r = run_renew(a.seed, a.k, a.mode, a.rounds, copy_pool,
                      relist_enabled=a.relist, relist_patience=a.patience, ipo_pool=pool)
        print("单跑 K=%d mode=%s relist=%s pat=%d seed=%d" % (
            a.k, a.mode, a.relist, a.patience, a.seed))
        print("  熵=%.3f 类数=%d 存活=%d/%d 累计IPO=%d 基尼=%.4f top=%.3f 钱/价值=%.3f 残差=%.2e" % (
            r["entropy"], r["num_classes"], r["num_alive"], r["K"], r["n_relist"],
            r["gini"], r["top_excess"], r["coherent_ratio"], r["max_cons_resid"]))

    if a.guard:
        _guard_renew(a.seed, a.k)

    if not (a.verify or a.regress or a.renew or a.run or a.guard):
        ap.print_help()


if __name__ == "__main__":
    main()
