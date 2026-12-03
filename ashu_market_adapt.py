# -*- coding: utf-8 -*-
"""
ashu_market_open.py · 阿枢 · 2026-12-02
====================================================================
§四十二 的续（尚未编号，先做实验）：把"开系统"的第二根轴接上——
【多标的 × 每盘各自有生产/退市】——看 §四十二 那个"所有盘一起烧、
资金搬不出正在冷掉的世界"的死结，能否被"有盘在产热"解开。

船长 2026-12-02 的定调（承 §四十二 末段）：
  §四十二 的负命题很清楚：多标的 alone 不够——每个盘的基本面各自做
  无增长的 AR(1) 下漂，于是 K 越多越单调、热寂越整齐、"轮动"其实是
  一起夺门逃现金。真正的丰富是"生态"——有慢但派息的公司、有快但烧
  钱的公司、有真的会退市消失的公司——资金才有【该去的地方】。
  这一步就是把 §四十一 那本真账（产出背书 / 派息 / 退市断供）
  一份份装到每个盘上，再看会长出什么。

本版做法（守两条红线：不设计死策略 / 不谎称守恒）：
  · 每盘独立跑 §四十一 那套【固定股本+派现+退市】的公司账本：
      f[k] += drift[k] + roe[k] - eps[k]   （价值每轮加真实产出、扣分红）
      f[k] 下界 0（烧穿即退市、之后停派）
      国库守恒：Σ_a shares[a][k] + treasury[k] == FLOAT
  · 每盘一份【体质模板】（我事先给定的原料，不是策略标签）：
      "健"  产出>派息（长期缓升）
      "稳"  产出=派息（reits 型，f 平）
      "慢烧" 只派不生（f 缓降）
      "快烧" 大派小生（很快掏空退市）
      "空"  啥都没有（§四十/§四十二 那台热寂基线）
  · 交易者是 §四十二 那批【共享脑子】——一台 w 同时扫 K 个盘出 K 张净票；
    资金池共享：先卖后派再买，卖衰盘的钱能买健盘。
  · 学习：每盘贡献 r_k = (psh[k]*(new_p[k]-p[k]) + div_k) / eq_pre 推同一台 w，
    其中 div_k 是本步【该盘】给这台的派现（若未退市）——这一笔正是 §四十二 缺的
    "长持派息盘也算得分"，是"多头躺"这一活法能否被学出来的关键。

⚠ 诚实边界：
  · 没有全系统守恒律。派现是【从生产/价值往现金里的转移】，总现金会随时间涨，
    但每股 f 因扣 EPS 而下滑；健康档两者平衡，"钱翻倍"是生产显形不是印钞。
    K 盘并行时钱涨得更凶——§四十一 那个"退市断供"闸门是关键，我会盯住
    "钱/真实价值比" 这个诊断量，一旦某盘钱失控印钞就报出来。
  · K=1 时【行为上】退化到 §四十一 对应档（健档=D、空档=§四十），
    但循环顺序不同 ⇒ 不声称与 §四十一/§四十二 逐位相等。
  · 消遣沙盘；不声称生命/意识；不外推真实市场。

预登记判据（先说死，跑出来打脸就认）：
  H1 真轮动：资金净流与"每盘 (产出−分红)"呈【正相关】（往健盘流）；
     §四十二 的锁死流相关 +0.93 应显著下降。
  H2 全局不死：至少 1 个"健/稳"盘活到 4000 步（f>1e-9、价未贴地板），
     "快烧"盘退市——即【个股会死但世界不寂】。
  H3 多样性回升：Shannon 熵 > §四十二 的 ~0；至少出现"多头躺"这一支
     （因为派息让"长持"真能得分）。
  H4 收割位仍空：基尼 & top 超额 依旧趴地板。
  H5（新增，专门盯 §四十一 那个印钞坑）：钱/真实价值比 不发散
     （各盘 Σcash / Σ shares·f 不出现 K=6 时某档爆到 10x+ 的失控）。
  任一条被证伪 → 如实报，不改判据迁就结果。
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

# ---- §五十一 异质"要什么"：四档天生胆量（把信念转成仓位的力度）----
# 不是策略、不是眼镜，只 multiplier：>1 激进加仓 / <1 保守浅仓。
RISK_TIER = (0.5, 1.0, 1.5, 2.0)          #  timid / steady / bold / levered
RISK_NAME = {0.5: "谨慎", 1.0: "稳健", 1.5: "激进", 2.0: "梭哈"}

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
    __slots__ = ("aid", "w", "cash", "shares", "p_ref", "r_ema", "adv_scale",
                 "init_w", "risk")

    def __init__(self, aid, cash0, init_p, K, risk=None):
        self.aid = aid
        self.w = [0.0] * NF
        self.cash = cash0
        self.shares = [0.0] * K
        self.p_ref = [init_p] * K
        self.r_ema = [0.0] * K
        self.adv_scale = [1e-6] * K
        self.init_w = cash0
        # risk=None → 1.0：target 逐位等价原版（异质关时的退化保证）
        self.risk = 1.0 if risk is None else risk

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
                "init_w": self.init_w, "risk": self.risk}

    @classmethod
    def from_dict(cls, d):
        a = cls.__new__(cls)
        a.aid = d["aid"]; a.w = list(d["w"]); a.cash = d["cash"]
        a.shares = list(d["shares"]); a.p_ref = list(d["p_ref"])
        a.r_ema = list(d["r_ema"]); a.adv_scale = list(d["adv_scale"])
        a.init_w = d["init_w"]
        a.risk = d.get("risk", 1.0)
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
                 risk_enabled=False, adaptive_enabled=False,
                 adapt_eta=0.15, adapt_rmin=0.2, adapt_rmax=4.0):
        self.K = DEF["K"] if K is None else K
        self.mode = mode
        self.risk_enabled = risk_enabled
        self.adaptive_enabled = adaptive_enabled
        self.adapt_eta = adapt_eta
        self.adapt_rmin = adapt_rmin
        self.adapt_rmax = adapt_rmax
        names = MODES[mode]
        # 循环补齐到 K
        tmpl_names = [names[i % len(names)] for i in range(self.K)]
        self.tmpl_names = tmpl_names
        self.eps = [TEMPLATES[n][0] for n in tmpl_names]
        self.roe = [TEMPLATES[n][1] for n in tmpl_names]
        self.seed = seed
        self.rng = random.Random(seed)
        self.copy_pool = copy_pool
        self.ruleset_version = "adapt-%d-%s%s%s" % (
            self.K, "".join(tmpl_names),
            ("-rk4" if risk_enabled else "-norm"),
            ("-ad%g" % adapt_eta if adaptive_enabled else "-off"))
        self.tick = 0
        self.p = [DEF["INIT_P"]] * self.K
        self.f = [DEF["INIT_P"]] * self.K
        self.drift = [0.0] * self.K
        self.float_total = [FLOAT_PER_ASSET] * self.K
        self.treasury = [FLOAT_PER_ASSET] * self.K   # 创世：全在国库
        self.hist = [[] for _ in range(self.K)]
        self.agents = [Trader(i, DEF["WEALTH0"], DEF["INIT_P"], self.K)
                       for i in range(DEF["N"])]
        if self.risk_enabled:
            for i, a in enumerate(self.agents):
                a.risk = RISK_TIER[i % len(RISK_TIER)]   # 无随机，天生胆量
        self.initial_risk = {a.aid: a.risk for a in self.agents}
        self.scale = DEF["N"] * (DEF["WEALTH0"] * DEF["POS"] / DEF["INIT_P"])
        self.flow_hist = []   # 每步各盘净需求 D[k]
        self.hold_hist = []   # 每步各盘持仓市值占比
        self.risk_hist = []   # 每步全体 a.risk（诊断 boom-bust，不进 signature）
        self.pf_hist = []     # 每步各盘 价/基本面 p/f（诊断泡沫，不进 signature）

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
                target = act * a.risk * (eq * DEF["POS"] / p[k])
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

        # 4.5) 自适应胆量（顺势型过度自信）：赢→敢加、输→发怵。不消耗 RNG。
        if self.adaptive_enabled:
            for (_aa, _xs, _acts, _dls, _psh, _eqpre) in plans:
                eq_now = _aa.equity(new_p)
                r1 = (eq_now - _eqpre) / (_eqpre + 1e-9)
                _aa.risk = _clip(_aa.risk * math.exp(self.adapt_eta * r1),
                                 self.adapt_rmin, self.adapt_rmax)
            # 诊断轨迹（不参与演化、不进 signature）
            self.risk_hist.append([a.risk for a in agents])
            # p/f 只统计"仍存活"的盘（基本面>1，INIT_P=100 的 1%），
            # 否则被烧到 f≈0 的退市盘会让比值假性爆炸、淹没真泡沫信号
            _live = [new_p[k] / self.f[k] for k in range(K) if self.f[k] > 1.0]
            self.pf_hist.append(_live)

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
                     "risk_enabled": self.risk_enabled,
                     "adaptive_enabled": self.adaptive_enabled,
                     "adapt_eta": self.adapt_eta,
                     "adapt_rmin": self.adapt_rmin,
                     "adapt_rmax": self.adapt_rmax,
                     "params": dict(DEF), "float_per_asset": FLOAT_PER_ASSET,
                     "writer": "ashu_market_adapt.py", "date": "2026-12-03"},
            "world": {
                "p": list(self.p), "f": list(self.f), "drift": list(self.drift),
                "treasury": list(self.treasury),
                "float_total": list(self.float_total),
                "eps": list(self.eps), "roe": list(self.roe),
                "hist": [list(h) for h in self.hist],
                "scale": self.scale,
                "flow_hist": [list(x) for x in self.flow_hist],
                "hold_hist": [list(x) for x in self.hold_hist],
                "risk_hist": [list(x) for x in self.risk_hist],
                "pf_hist": [list(x) for x in self.pf_hist],
                "initial_risk": {str(k): v for k, v in self.initial_risk.items()},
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
        w.risk_enabled = meta.get("risk_enabled", False)
        w.initial_risk = {int(k): v for k, v in obj["world"].get("initial_risk", {}).items()}
        w.adaptive_enabled = meta.get("adaptive_enabled", False)
        w.adapt_eta = meta.get("adapt_eta", 0.15)
        w.adapt_rmin = meta.get("adapt_rmin", 0.2)
        w.adapt_rmax = meta.get("adapt_rmax", 4.0)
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
        w.risk_hist = [list(x) for x in world.get("risk_hist", [])]
        w.pf_hist = [list(x) for x in world.get("pf_hist", [])]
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

        # §五十一 异质胆量诊断
        tier_head = defaultdict(int)
        tier_ret = defaultdict(list)
        tier_w = defaultdict(list)
        for a, r in zip(agents, rets):
            _bk = self.initial_risk.get(a.aid, a.risk)   # §52 按起手档归族
            tier_head[_bk] += 1
            tier_ret[_bk].append(r)
            tier_w[_bk].append(a.w)
        # 档内 w 两两平均 |Δw|（同胆量的人，被共享眼睛+共享模仿是否抹平）
        within_tier = {}
        for rk in RISK_TIER:
            ws = tier_w[rk]
            if len(ws) >= 2:
                tot = 0.0; cnt = 0
                for i in range(len(ws)):
                    for j in range(i + 1, len(ws)):
                        tot += sum(abs(ws[i][d] - ws[j][d]) for d in range(NF))
                        cnt += 1
                within_tier[rk] = tot / cnt
            else:
                within_tier[rk] = 0.0
        # 跨档 w 质心距离（不同胆量→不同已实现经验→是否学成不同的脑子）
        cent = {}
        for rk in RISK_TIER:
            ws = tier_w[rk]
            if ws:
                cent[rk] = [sum(w[d] for w in ws) / len(ws) for d in range(NF)]
        centroid_disp = 0.0
        cens = list(cent.values())
        if len(cens) >= 2:
            tot = 0.0; cnt = 0
            for i in range(len(cens)):
                for j in range(i + 1, len(cens)):
                    tot += sum(abs(cens[i][d] - cens[j][d]) for d in range(NF))
                    cnt += 1
            centroid_disp = tot / cnt
        # 各档终权益占比
        eq_by_tier = defaultdict(float)
        for a in agents:
            eq_by_tier[self.initial_risk.get(a.aid, a.risk)] += a.equity(p)
        eq_tot = sum(eq_by_tier.values())
        tier_equity_share = {rk: (eq_by_tier[rk] / eq_tot if eq_tot > 1e-12 else 0.0)
                             for rk in RISK_TIER}
        tier_mean_ret = {rk: (sum(v) / len(v) if v else 0.0)
                         for rk, v in tier_ret.items()}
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

        # §五十二 自适应胆量诊断
        mean_risk_path = [sum(rr) / len(rr) for rr in self.risk_hist] if self.risk_hist else []
        # 风险轨迹振幅（boom-bust 强度）：max-min 均值化
        if mean_risk_path:
            risk_amp = max(mean_risk_path) - min(mean_risk_path)
            # 反转次数：相邻步 risk 斜率符号变化（周期迹象）
            revs = 0
            for t in range(2, len(mean_risk_path)):
                d1 = mean_risk_path[t - 1] - mean_risk_path[t - 2]
                d2 = mean_risk_path[t] - mean_risk_path[t - 1]
                if d1 * d2 < 0:
                    revs += 1
        else:
            risk_amp = 0.0; revs = 0
        # 泡沫：max_t mean_k(p/f)，仅统计仍存活的盘，>1 说明价被追到基本面之上
        bubble_peak = (max((sum(pf) / len(pf)) for pf in self.pf_hist if pf)
                       if self.pf_hist else 0.0)
        # 胆量流动：终态 risk 极差 vs 起手（0.5~2.0）→ 是否洗牌
        risk_final = [a.risk for a in agents]
        risk_final_spread = (max(risk_final) - min(risk_final)) if risk_final else 0.0
        # 各初始档的终态平均 risk（看有没有阶层漂移）
        tier_risk_now = defaultdict(list)
        _initmap = getattr(self, "initial_risk", {})
        for a in agents:
            tier_risk_now[_initmap.get(a.aid, a.risk)].append(a.risk)
        tier_risk_drift = {RISK_NAME.get(k, k): (sum(v) / len(v) if v else 0.0)
                           for k, v in tier_risk_now.items()}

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
            "tier_head": {RISK_NAME.get(k, k): v for k, v in tier_head.items()},
            "within_tier": {RISK_NAME.get(k, k): v for k, v in within_tier.items()},
            "centroid_disp": centroid_disp,
            "tier_equity_share": {RISK_NAME.get(k, k): v for k, v in tier_equity_share.items()},
            "tier_mean_ret": {RISK_NAME.get(k, k): v for k, v in tier_mean_ret.items()},
            "risk_amp": risk_amp,
            "risk_reversals": revs,
            "bubble_peak": bubble_peak,
            "risk_final_spread": risk_final_spread,
            "tier_risk_drift": tier_risk_drift,
            "mean_risk_end": (mean_risk_path[-1] if mean_risk_path else 0.0),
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
    print("回归锚 · ashu_market_open.py 的 K=1 应当行为上退化到 §四十一/§四十 对应档")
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



# ============================================================
# §五十一 异质胆量 · 驱动层  （_fmt_sig 沿用 open.py 已定义的）
# ============================================================

def run_gamma(seed, K, mode, rounds, copy_pool=True, risk_enabled=True):
    w = OpenWorld(seed, K=K, mode=mode, copy_pool=copy_pool,
                  risk_enabled=risk_enabled)
    w.run(rounds)
    return w.finalize()


def verify_resume_gamma(seed, K, mode, total, split, copy_pool=True,
                        risk_enabled=True):
    """地基闸：连续 vs 中途存读 逐位相等 + 每盘股本守恒。"""
    wa = OpenWorld(seed, K=K, mode=mode, copy_pool=copy_pool,
                   risk_enabled=risk_enabled)
    wa.run(total)
    sig_cont = wa.signature()
    cons_ok_a = all(abs(r) < 1e-6 for r in wa.conservation_resid())

    wb = OpenWorld(seed, K=K, mode=mode, copy_pool=copy_pool,
                   risk_enabled=risk_enabled)
    wb.run(split)
    tmp = os.path.join("_gamma_verify_tmp",
                       "seed%d_K%d_m%s_rk%d_tick%d.json" % (
                           seed, K, mode, int(risk_enabled), wb.tick))
    wb.save(tmp)
    wc = OpenWorld.load(tmp)
    wc.run(total - split)
    sig_split = wc.signature()
    cons_ok_c = all(abs(r) < 1e-6 for r in wc.conservation_resid())

    ok = (sig_cont == sig_split) and cons_ok_a and cons_ok_c
    return {
        "seed": seed, "K": K, "mode": mode, "total": total, "split": split,
        "risk_enabled": risk_enabled,
        "sig_cont": sig_cont, "sig_split": sig_split,
        "cons_ok": cons_ok_a and cons_ok_c, "ok": ok,
    }


def _gamma_regression(rounds, copy_pool=True, seeds=None):
    """位退闸：risk_enabled=False 应与 ashu_market_open.py 逐位相等（跨模块比 SHA）。"""
    import importlib.util
    print("=" * 104)
    print("位退闸 · risk_enabled=False 应逐位等于 ashu_market_open.py")
    print("=" * 104)
    here = os.path.dirname(os.path.abspath(__file__))
    op_path = os.path.join(here, "ashu_market_open.py")
    if not os.path.isfile(op_path):
        print("  ⚠ 找不到 %s，跳过位退闸。" % op_path)
        return False
    spec = importlib.util.spec_from_file_location("_ashu_open_ref_g", op_path)
    ref = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ref)

    seeds = seeds or [42, 43, 7, 11, 5, 99, 123, 2024, 8, 17]
    klist = [3, 6]
    modes = ["open", "burn_only"]
    n_all = 0; n_pass = 0
    for mode in modes:
        for K in klist:
            for sd in seeds:
                a = OpenWorld(sd, K=K, mode=mode, copy_pool=copy_pool,
                              risk_enabled=False)
                a.run(rounds)
                b = ref.OpenWorld(sd, K=K, mode=mode, copy_pool=copy_pool)
                b.run(rounds)
                sig_a = a.signature(); sig_b = b.signature()
                ok = sig_a == sig_b
                n_all += 1
                if ok:
                    n_pass += 1
                else:
                    print("  ❌ mode=%s K=%d seed=%d 签名不一致 %s vs %s" % (
                        mode, K, sd, _fmt_sig(sig_a), _fmt_sig(sig_b)))
    print("  ⇒ 位退：%d/%d 逐位相等（risk off == open.py）" % (n_pass, n_all))
    return n_pass == n_all


def _gamma_worker(task):
    seed, K, mode, rounds, copy_pool, rk_on = task
    return run_gamma(seed, K, mode, rounds, copy_pool, rk_on)


def _gamma_experiment(seeds, rounds, copy_pool, K, mode, jobs):
    """主扫：off（人人同胆量）vs on（四档天生胆量，共享眼睛+共享模仿）。"""
    from multiprocessing import Pool
    tasks = []
    for rk_on in (False, True):
        for sd in seeds:
            tasks.append((sd, K, mode, rounds, copy_pool, rk_on))
    print("=" * 112)
    print("ashu_market_gamma · §五十一 异质胆量（同眼·同模仿池·只胆量不同 %s）" % (
        list(RISK_TIER)))
    print("  种子=%s  步数=%d  K=%d  mode=%s  模仿=%s  workers=%s" % (
        seeds, rounds, K, mode, copy_pool, jobs))
    print("  预登记判据（先说死，跑出来打脸就认）：")
    print("    Q1 行为异质存续：胆量在 w 之外→抄不掉，看各档权益占比是否长期分化")
    print("    Q2 经验回塑脑子：不同胆量→不同已实现收益→跨档 w 质心距是否 >0（欲塑见）")
    print("    Q3 档内仍塌：共享眼睛+共享模仿下，同档内部 |Δw| 是否仍趋吸引子水平")
    print("    Q4 财富选择：谁这轮活得久——谨慎/稳健/激进/梭哈 平均收益排序")
    print("    Q5 位退：off 必须逐位 == open.py（见 --regress）")
    print("=" * 112)
    if jobs and jobs > 1:
        with Pool(jobs) as pool:
            results = pool.map(_gamma_worker, tasks)
    else:
        results = [_gamma_worker(t) for t in tasks]

    out = {}
    for rk_on in (False, True):
        rows = [r for t, r in zip(tasks, results) if t[5] == rk_on]
        n = len(rows)
        out[rk_on] = {
            "ent": sum(r["entropy"] for r in rows) / n,
            "ncls": sum(r["num_classes"] for r in rows) / n,
            "gini": sum(r["gini"] for r in rows) / n,
            "topx": sum(r["top_excess"] for r in rows) / n,
            "centroid_disp": sum(r["centroid_disp"] for r in rows) / n,
            "within_tier": {RISK_NAME[rk]: sum(r["within_tier"].get(RISK_NAME[rk], 0.0) for r in rows) / n
                            for rk in RISK_TIER},
            "tier_equity_share": {RISK_NAME[rk]: sum(r["tier_equity_share"].get(RISK_NAME[rk], 0.0) for r in rows) / n
                                  for rk in RISK_TIER},
            "tier_mean_ret": {RISK_NAME[rk]: sum(r["tier_mean_ret"].get(RISK_NAME[rk], 0.0) for r in rows) / n
                              for rk in RISK_TIER},
            "coh": sum(r["coherent_ratio"] for r in rows) / n,
            "rows": rows,
        }
    _gamma_report(out, seeds, K, mode, copy_pool)
    return out


def _gamma_report(out, seeds, K, mode, copy_pool):
    off = out[False]; on = out[True]
    print("\n【对照表：off=人人同胆量 · on=四档天生胆量】 mode=%s K=%d" % (mode, K))
    print("  %-14s %-12s %-12s %-9s" % ("指标", "off", "on", "Δ(on-off)"))
    def line(name, vo, vn):
        print("  %-14s %-12.4f %-12.4f %-9.4f" % (name, vo, vn, vn - vo))
    line("熵(事后类)", off["ent"], on["ent"])
    line("类数", off["ncls"], on["ncls"])
    line("跨档w质心距", off["centroid_disp"], on["centroid_disp"])
    line("基尼", off["gini"], on["gini"])
    line("top超额", off["topx"], on["topx"])
    line("钱/价值比", off["coh"], on["coh"])
    print("\n  各档终权益占比（Q1 行为异质是否存续；off 时退化无意义）：")
    for rk in RISK_TIER:
        nm = RISK_NAME[rk]
        print("    %-4s(risk=%.1f) off=%.4f on=%.4f" % (
            nm, rk, off["tier_equity_share"].get(nm, 0.0),
            on["tier_equity_share"].get(nm, 0.0)))
    print("\n  档内 w 两两平均 |Δw|（Q3 同胆量内部是否仍塌到吸引子）：")
    for rk in RISK_TIER:
        nm = RISK_NAME[rk]
        print("    %-4s off=%.4f on=%.4f" % (
            nm, off["within_tier"].get(nm, 0.0), on["within_tier"].get(nm, 0.0)))
    print("\n  各档平均收益（Q4 财富选择）：")
    for rk in RISK_TIER:
        nm = RISK_NAME[rk]
        print("    %-4s off=%+.4f on=%+.4f" % (
            nm, off["tier_mean_ret"].get(nm, 0.0), on["tier_mean_ret"].get(nm, 0.0)))


def _gamma_criteria(out, seeds, K, mode, copy_pool):
    on = out[True]
    print("\n" + "=" * 104)
    print("预登记判据打分 · §五十一 异质胆量  (mode=%s K=%d)" % (mode, K))
    print("=" * 104)
    shares = [on["tier_equity_share"].get(RISK_NAME[rk], 0.0) for rk in RISK_TIER]
    sspread = max(shares) - min(shares) if shares else 0.0
    q1 = sspread > 0.05
    print("  Q1 行为异质存续：on 各档权益占比极差=%.4f → %s" % (
        sspread, "胆量差异长期存在（非瞬态）" if q1 else "权益占比抹平"))
    cd = on["centroid_disp"]
    q2 = cd > 0.05
    print("  Q2 经验回塑脑子：on 跨档 w 质心距=%.4f → %s" % (
        cd, "不同欲塑出不同脑（吸引子松动了！）" if q2
        else "跨档仍同脑（共享学习照样抹平，胆量只改仓位不改 w）"))
    wd = [on["within_tier"].get(RISK_NAME[rk], 0.0) for rk in RISK_TIER]
    wd_mean = sum(wd) / max(1, len(wd))
    print("  Q3 档内塌缩：on 平均档内 |Δw|=%.4f（对照 off 全体≈3.3）→ %s" % (
        wd_mean, "档内仍塌到吸引子" if wd_mean < 6.0 else "档内未塌"))
    mrets = [on["tier_mean_ret"].get(RISK_NAME[rk], 0.0) for rk in RISK_TIER]
    rank = sorted(zip(RISK_TIER, mrets), key=lambda t: -t[1])
    order = " > ".join("%s(%+.3f)" % (RISK_NAME[rk], v) for rk, v in rank)
    spread = max(mrets) - min(mrets)
    print("  Q4 财富选择：收益排序 %s 极差=%.4f → %s" % (
        order, spread, "胆量决定命运" if spread > 0.1 else "几乎同命"))


def _gamma_tail_stability(seeds, K, mode, copy_pool, n1, n2, jobs):
    from multiprocessing import Pool
    print("\n" + "=" * 104)
    print("尾部稳定 · §五十一 异质胆量  mode=%s K=%d  %d→%d 步" % (mode, K, n1, n2))
    print("=" * 104)
    tasks = [(sd, K, mode, n2, copy_pool, True) for sd in seeds]
    tasks1 = [(sd, K, mode, n1, copy_pool, True) for sd in seeds]
    if jobs and jobs > 1:
        with Pool(jobs) as pool:
            full = pool.map(_gamma_worker, tasks)
            snap = pool.map(_gamma_worker, tasks1)
    else:
        full = [_gamma_worker(t) for t in tasks]
        snap = [_gamma_worker(t) for t in tasks1]
    n = len(seeds)

    def sh_at(rows, nm):
        return sum(r["tier_equity_share"].get(nm, 0.0) for r in rows) / n
    print("  %-6s %-12s %-12s" % ("档", "%d步权益占比" % n1, "%d步权益占比" % n2))
    for rk in RISK_TIER:
        nm = RISK_NAME[rk]
        print("  %-6s %-12.4f %-12.4f" % (nm, sh_at(snap, nm), sh_at(full, nm)))
    cd_n1 = sum(r["centroid_disp"] for r in snap) / n
    cd_n2 = sum(r["centroid_disp"] for r in full) / n
    print("  跨档w质心距 %d步=%.4f  %d步=%.4f" % (n1, cd_n1, n2, cd_n2))
    shspread_n2 = max(sh_at(full, RISK_NAME[rk]) for rk in RISK_TIER) - \
                  min(sh_at(full, RISK_NAME[rk]) for rk in RISK_TIER)
    keep = shspread_n2 > 0.05
    print("  ⇒ Q1尾部：各档权益占比极差 %.4f → %s" % (
        shspread_n2, "胆量分层撑到尾部" if keep else "尾部抹平（瞬态）"))


def _guard_gamma(seed, K, mode, rk_on):
    print("\n" + "=" * 104)
    print("异档闸 · ruleset_version 守卫  (seed=%d K=%d mode=%s rk=%s)" % (
        seed, K, mode, rk_on))
    print("=" * 104)
    w = OpenWorld(seed, K=K, mode=mode, risk_enabled=rk_on)
    w.run(10)
    obj = w.to_json()
    print("  存档 ruleset_version = %s" % obj["meta"]["ruleset_version"])
    wrong = w.ruleset_version.replace("-rk4", "-XXBAD") if rk_on else "-XXBAD"
    try:
        OpenWorld.from_json(obj, require_version=wrong)
        print("  ❌ 异档竟被接受（守卫失效）")
        return False
    except ValueError as e:
        print("  ✅ 异档被拒收：%s" % str(e)[:60])
    try:
        OpenWorld.from_json(obj, require_version=w.ruleset_version)
        print("  ✅ 同档放行")
        return True
    except ValueError as e:
        print("  ❌ 同档被误拒：%s" % str(e)[:60])
        return False



# ============================================================
# §五十二 自适应胆量 · 驱动层  （_fmt_sig 沿用已定义的）
# ============================================================

def run_adapt(seed, K, mode, rounds, copy_pool=True, risk_enabled=True,
              adaptive_enabled=True, eta=0.15):
    w = OpenWorld(seed, K=K, mode=mode, copy_pool=copy_pool,
                  risk_enabled=risk_enabled, adaptive_enabled=adaptive_enabled,
                  adapt_eta=eta)
    w.run(rounds)
    return w.finalize()


def verify_resume_adapt(seed, K, mode, total, split, copy_pool=True,
                        risk_enabled=True, adaptive_enabled=True, eta=0.15):
    wa = OpenWorld(seed, K=K, mode=mode, copy_pool=copy_pool,
                   risk_enabled=risk_enabled, adaptive_enabled=adaptive_enabled,
                   adapt_eta=eta)
    wa.run(total)
    sig_cont = wa.signature()
    cons_ok_a = all(abs(r) < 1e-6 for r in wa.conservation_resid())

    wb = OpenWorld(seed, K=K, mode=mode, copy_pool=copy_pool,
                   risk_enabled=risk_enabled, adaptive_enabled=adaptive_enabled,
                   adapt_eta=eta)
    wb.run(split)
    tmp = os.path.join("_adapt_verify_tmp",
                       "seed%d_K%d_m%s_ad%d_tick%d.json" % (
                           seed, K, mode, int(adaptive_enabled), wb.tick))
    wb.save(tmp)
    wc = OpenWorld.load(tmp)
    wc.run(total - split)
    sig_split = wc.signature()
    cons_ok_c = all(abs(r) < 1e-6 for r in wc.conservation_resid())
    ok = (sig_cont == sig_split) and cons_ok_a and cons_ok_c
    return {"seed": seed, "K": K, "mode": mode, "ok": ok,
            "cons_ok": cons_ok_a and cons_ok_c,
            "sig_cont": sig_cont, "sig_split": sig_split,
            "adaptive_enabled": adaptive_enabled}


def _adapt_regression(rounds, copy_pool=True, seeds=None):
    """位退闸：adaptive_enabled=False 应逐位等于 ashu_market_gamma.py（risk on）。"""
    import importlib.util
    print("=" * 104)
    print("位退闸 · adaptive_enabled=False 应逐位等于 ashu_market_gamma.py(risk_enabled=True)")
    print("=" * 104)
    here = os.path.dirname(os.path.abspath(__file__))
    gp_path = os.path.join(here, "ashu_market_gamma.py")
    if not os.path.isfile(gp_path):
        print("  ⚠ 找不到 %s，跳过位退闸。" % gp_path)
        return False
    spec = importlib.util.spec_from_file_location("_ashu_gamma_ref", gp_path)
    ref = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ref)

    seeds = seeds or [42, 43, 7, 11, 5, 99, 123, 2024, 8, 17]
    n_all = 0; n_pass = 0
    for mode in ("open", "burn_only"):
        for K in (3, 6):
            for sd in seeds:
                a = OpenWorld(sd, K=K, mode=mode, copy_pool=copy_pool,
                              risk_enabled=True, adaptive_enabled=False)
                a.run(rounds)
                b = ref.OpenWorld(sd, K=K, mode=mode, copy_pool=copy_pool,
                                  risk_enabled=True)
                b.run(rounds)
                ok = a.signature() == b.signature()
                n_all += 1
                if ok:
                    n_pass += 1
                else:
                    print("  ❌ mode=%s K=%d seed=%d 签名不一致" % (mode, K, sd))
    print("  ⇒ 位退：%d/%d 逐位相等（adapt off == gamma risk-on）" % (n_pass, n_all))
    return n_pass == n_all


def _adapt_worker(task):
    seed, K, mode, rounds, copy_pool, rk_on, ad_on, eta = task
    return run_adapt(seed, K, mode, rounds, copy_pool, rk_on, ad_on, eta)


def _adapt_experiment(seeds, rounds, copy_pool, K, mode, jobs, eta):
    """三向对照：off=同胆量(==open.py基线) · frozen=固定四档(§五十一) · adapt=自适应(§五十二)。"""
    from multiprocessing import Pool
    cfgs = [("off", False, False), ("frozen", True, False), ("adapt", True, True)]
    tasks = []
    for nm, rk_on, ad_on in cfgs:
        for sd in seeds:
            tasks.append((sd, K, mode, rounds, copy_pool, rk_on, ad_on, eta))
    print("=" * 112)
    print("ashu_market_adapt · §五十二 自适应胆量（顺势型过度自信 risk*=exp(η·r1)）")
    print("  η=%.3f  种子=%s  步数=%d  K=%d  mode=%s  模仿=%s  workers=%s" % (
        eta, seeds, rounds, K, mode, copy_pool, jobs))
    print("  预登记判据（先说死，跑出来打脸就认）：")
    print("    R1 泡沫/boom-bust：自适应是否让 mean-risk 轨迹出现大振幅+多次反转、价/基本面峰>1")
    print("    R2 阶层洗牌：各初始档终态平均 risk 是否漂移（还是稳在 0.5<1<1.5<2 的次序）")
    print("    R3 财富分层变化：对比 frozen，adapt 的 gini/top 是更极端还是反转")
    print("    R4 吸引子仍不破？熵是否照旧≈0")
    print("    R5 位退：off==open.py(见 gamma)、frozen 逐位==gamma risk-on")
    print("=" * 112)
    if jobs and jobs > 1:
        with Pool(jobs) as pool:
            results = pool.map(_adapt_worker, tasks)
    else:
        results = [_adapt_worker(t) for t in tasks]
    out = {}
    for nm, rk_on, ad_on in cfgs:
        rows = [r for t, r in zip(tasks, results) if (t[5], t[6]) == (rk_on, ad_on)]
        n = len(rows)
        out[nm] = {
            "ent": sum(r["entropy"] for r in rows) / n,
            "gini": sum(r["gini"] for r in rows) / n,
            "topx": sum(r["top_excess"] for r in rows) / n,
            "risk_amp": sum(r["risk_amp"] for r in rows) / n,
            "risk_rev": sum(r["risk_reversals"] for r in rows) / n,
            "bubble_peak": sum(r["bubble_peak"] for r in rows) / n,
            "risk_spread": sum(r["risk_final_spread"] for r in rows) / n,
            "mean_risk_end": sum(r["mean_risk_end"] for r in rows) / n,
            "tier_equity_share": {k: sum(r["tier_equity_share"].get(k, 0.0) for r in rows) / n
                                  for k in ("谨慎", "稳健", "激进", "梭哈")},
            "tier_risk_drift": {k: sum(r["tier_risk_drift"].get(k, 0.0) for r in rows) / n
                                for k in ("谨慎", "稳健", "激进", "梭哈")},
            "tier_mean_ret": {k: sum(r["tier_mean_ret"].get(k, 0.0) for r in rows) / n
                              for k in ("谨慎", "稳健", "激进", "梭哈")},
        }
    _adapt_report(out, mode, K)
    return out


def _adapt_report(out, mode, K):
    off = out["off"]; fro = out["frozen"]; ad = out["adapt"]
    print("\n【对照：off=同胆量 · frozen=固定四档(§51) · adapt=自适应(§52)】 mode=%s K=%d" % (mode, K))
    print("  %-16s %-12s %-12s %-12s" % ("指标", "off", "frozen", "adapt"))
    def line(nm, vo, vf, va):
        print("  %-16s %-12.4f %-12.4f %-12.4f" % (nm, vo, vf, va))
    line("熵", off["ent"], fro["ent"], ad["ent"])
    line("基尼", off["gini"], fro["gini"], ad["gini"])
    line("top超额", off["topx"], fro["topx"], ad["topx"])
    line("风险轨迹振幅", off["risk_amp"], fro["risk_amp"], ad["risk_amp"])
    line("风险反转次数", off["risk_rev"], fro["risk_rev"], ad["risk_rev"])
    line("泡沫峰(p/f)", off["bubble_peak"], fro["bubble_peak"], ad["bubble_peak"])
    line("终态risk极差", off["risk_spread"], fro["risk_spread"], ad["risk_spread"])
    line("末态mean risk", off["mean_risk_end"], fro["mean_risk_end"], ad["mean_risk_end"])
    print("\n  各初始档 终态平均 risk（R2 阶层漂移；frozen 应≈起手，adapt 看是否洗牌）：")
    for k in ("谨慎", "稳健", "激进", "梭哈"):
        print("    %-4s frozen=%.3f adapt=%.3f" % (k, fro["tier_risk_drift"][k], ad["tier_risk_drift"][k]))
    print("\n  各初始档 终态权益占比（R3 财富分层）：")
    for k in ("谨慎", "稳健", "激进", "梭哈"):
        print("    %-4s frozen=%.4f adapt=%.4f" % (k, fro["tier_equity_share"][k], ad["tier_equity_share"][k]))
    print("\n  各初始档 平均收益（R3 财富选择）：")
    for k in ("谨慎", "稳健", "激进", "梭哈"):
        print("    %-4s frozen=%+.4f adapt=%+.4f" % (k, fro["tier_mean_ret"][k], ad["tier_mean_ret"][k]))


def _adapt_criteria(out, mode, K):
    ad = out["adapt"]; fro = out["frozen"]
    print("\n" + "=" * 104)
    print("预登记判据打分 · §五十二 自适应胆量  (mode=%s K=%d)" % (mode, K))
    print("=" * 104)
    r1 = ad["risk_amp"] > 0.3 or ad["bubble_peak"] > 1.5
    print("  R1 boom-bust/泡沫：风险振幅=%.3f 反转=%d 泡沫峰=%.3f → %s" % (
        ad["risk_amp"], round(ad["risk_rev"]), ad["bubble_peak"],
        "自举出过度自信回路" if r1 else "未见明显 boom-bust"))
    drifts = [ad["tier_risk_drift"][k] for k in ("谨慎", "稳健", "激进", "梭哈")]
    froz = [fro["tier_risk_drift"][k] for k in ("谨慎", "稳健", "激进", "梭哈")]
    reordered = not all(drifts[i] <= drifts[i + 1] + 1e-9 for i in range(len(drifts) - 1))
    print("  R2 阶层漂移：adapt 各档终态risk %s vs frozen %s → %s" % (
        " ".join("%.2f" % d for d in drifts), " ".join("%.2f" % d for d in froz),
        "次序被打乱(胆量不再是天生)" if reordered else "次序仍在(自举放大而非抹平)"))
    dg = ad["gini"] - fro["gini"]; dt = ad["topx"] - fro["topx"]
    print("  R3 财富分层变化：Δ基尼=%+.4f Δtop=%+.4f → %s" % (
        dg, dt, "自适应加剧分层" if (dg > 0 or dt > 0) else "自适应反让分层缓和/反转"))
    print("  R4 吸引子：adapt 熵=%.4f → %s" % (
        ad["ent"], "照旧≈0（信念仍未破）" if ad["ent"] < 0.05 else "熵升！(需再核是否构造性)"))


def _guard_adapt(seed, K, mode, eta):
    print("\n" + "=" * 104)
    print("异档闸 · ruleset_version 守卫  (seed=%d K=%d mode=%s η=%g)" % (seed, K, mode, eta))
    print("=" * 104)
    w = OpenWorld(seed, K=K, mode=mode, risk_enabled=True, adaptive_enabled=True,
                  adapt_eta=eta)
    w.run(10)
    obj = w.to_json()
    print("  存档 ruleset_version = %s" % obj["meta"]["ruleset_version"])
    wrong = w.ruleset_version.replace("-ad", "-XX")
    try:
        OpenWorld.from_json(obj, require_version=wrong)
        print("  ❌ 异档竟被接受"); return False
    except ValueError as e:
        print("  ✅ 异档被拒收：%s" % str(e)[:60])
    try:
        OpenWorld.from_json(obj, require_version=w.ruleset_version)
        print("  ✅ 同档放行"); return True
    except ValueError as e:
        print("  ❌ 同档被误拒：%s" % str(e)[:60]); return False


def main():
    ap = argparse.ArgumentParser(description="§五十二 自适应胆量 · ashu_market_adapt.py")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--regress", action="store_true")
    ap.add_argument("--adapt", action="store_true")
    ap.add_argument("--guard", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--seeds", default="42,43,7,11,5,99,123,2024,8,17")
    ap.add_argument("--k", type=int, default=6)
    ap.add_argument("--mode", default="open")
    ap.add_argument("--rounds", type=int, default=4000)
    ap.add_argument("--total", type=int, default=1000)
    ap.add_argument("--split", type=int, default=700)
    ap.add_argument("--jobs", type=int, default=12)
    ap.add_argument("--eta", type=float, default=0.15)
    ap.add_argument("--no-copy", action="store_true")
    a = ap.parse_args()

    seeds = [int(s) for s in a.seeds.split(",") if s.strip()]
    copy_pool = not a.no_copy
    os.makedirs("_adapt_verify_tmp", exist_ok=True)

    if a.regress:
        ok = _adapt_regression(min(a.rounds, 1000), copy_pool, seeds)
        print("\n位退闸总判定：%s" % ("✅ 全绿" if ok else "❌ 有偏差"))
        return

    if a.verify:
        n_all = 0; n_pass = 0
        for ad_on in (False, True):
            for mode in ("open", "burn_only"):
                for K in (3, 6):
                    for sd in seeds[:3]:
                        sp = min(a.split, a.total - 50)
                        r = verify_resume_adapt(sd, K, mode, a.total, sp, copy_pool,
                                                True, ad_on, a.eta)
                        n_all += 1
                        if r["ok"]:
                            n_pass += 1
                        print("  ad=%s mode=%-10s K=%d seed=%d ⇒ %s 守恒=%s" % (
                            int(r["adaptive_enabled"]), mode, K, sd,
                            "✅逐位相等" if r["ok"] else "❌不一致",
                            "OK" if r["cons_ok"] else "BAD"))
        print("  ⇒ 验收：%d/%d 逐位相等 + 每盘股本守恒" % (n_pass, n_all))
        return

    if a.guard:
        sd0 = seeds[0] if seeds else 42
        ok = _guard_adapt(sd0, a.k, a.mode, a.eta)
        print("\n异档闸总判定：%s" % ("✅" if ok else "❌"))
        return

    if a.run:
        print("=" * 100)
        print("ashu_market_adapt · 单跑 K=%d mode=%s η=%g seeds=%s rounds=%d" % (
            a.k, a.mode, a.eta, seeds[:5], a.rounds))
        print("=" * 100)
        for s in seeds[:5]:
            r = run_adapt(s, a.k, a.mode, a.rounds, copy_pool, True, True, a.eta)
            print("  seed=%-5d 熵=%.3f 风险振幅=%.3f 反转=%d 泡沫峰=%.2f 基尼=%.3f top=%.3f" % (
                s, r["entropy"], r["risk_amp"], r["risk_reversals"],
                r["bubble_peak"], r["gini"], r["top_excess"]))
        return

    if a.adapt:
        out = _adapt_experiment(seeds, a.rounds, copy_pool, a.k, a.mode, a.jobs, a.eta)
        _adapt_criteria(out, a.mode, a.k)
        if a.mode == "open":
            out2 = _adapt_experiment(seeds, a.rounds, copy_pool, a.k, "burn_only", a.jobs, a.eta)
            _adapt_criteria(out2, "burn_only", a.k)
        return

    print("（无动作）--verify / --regress / --adapt / --guard / --run")


if __name__ == "__main__":
    main()
