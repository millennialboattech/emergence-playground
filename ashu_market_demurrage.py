# -*- coding: utf-8 -*-
"""
ashu_market_demurrage.py · 阿枢 · 2026-12-02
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
                 "init_w", "idle", "w_pre")

    def __init__(self, aid, cash0, init_p, K):
        self.aid = aid
        self.w = [0.0] * NF
        self.cash = cash0
        self.shares = [0.0] * K
        self.p_ref = [init_p] * K
        self.r_ema = [0.0] * K
        self.adv_scale = [1e-6] * K
        self.init_w = cash0
        self.idle = 0
        self.w_pre = list(self.w)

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
                "init_w": self.init_w, "idle": self.idle,
                "w_pre": list(self.w_pre)}

    @classmethod
    def from_dict(cls, d):
        a = cls.__new__(cls)
        a.aid = d["aid"]; a.w = list(d["w"]); a.cash = d["cash"]
        a.shares = list(d["shares"]); a.p_ref = list(d["p_ref"])
        a.r_ema = list(d["r_ema"]); a.adv_scale = list(d["adv_scale"])
        a.init_w = d["init_w"]
        a.idle = int(d.get("idle", 0))
        a.w_pre = list(d.get("w_pre", a.w))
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
                 demurr_enabled=False, demurr_rate=0.0, demurr_cap=0.5,
                 demurr_warmup=100, demurr_thresh=1e-4):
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
        dtag = ("-demurr-%g" % demurr_rate) if demurr_enabled else "-nodemurr"
        self.ruleset_version = "demurr-%d-%s%s" % (self.K, "".join(tmpl_names), dtag)
        self.demurr_enabled = bool(demurr_enabled)
        self.demurr_rate = float(demurr_rate)
        self.demurr_cap = float(demurr_cap)
        self.demurr_warmup = float(demurr_warmup)
        self.demurr_thresh = float(demurr_thresh)
        self.demurr_total = 0.0
        self.demurr_ticks = 0        # 累计被税步次（跨所有 agent）
        self.demurr_peak_idle = 0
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

        # 7) demurrage：对不动的技能/资本按静止时长累加抽取现金（不动=更贵）
        #    本块无 RNG；关闭时短路，逐位退化回 §四十三。
        if self.demurr_enabled:
            for a in agents:
                dw = 0.0
                for i in range(NF):
                    dw += abs(a.w[i] - a.w_pre[i])
                if dw < self.demurr_thresh:
                    a.idle += 1
                else:
                    a.idle = 0
                if a.idle > 0:
                    load = self.demurr_rate * (a.idle / self.demurr_warmup)
                    if load > self.demurr_cap:
                        load = self.demurr_cap
                    if load > 0.0:
                        d = a.cash * load
                        a.cash -= d
                        self.demurr_total += d
                        self.demurr_ticks += 1
                        if a.idle > self.demurr_peak_idle:
                            self.demurr_peak_idle = a.idle
                a.w_pre = list(a.w)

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
                     "writer": "ashu_market_demurrage.py", "date": "2026-12-02"},
            "world": {
                "p": list(self.p), "f": list(self.f), "drift": list(self.drift),
                "treasury": list(self.treasury),
                "float_total": list(self.float_total),
                "eps": list(self.eps), "roe": list(self.roe),
                "hist": [list(h) for h in self.hist],
                "scale": self.scale,
                "demurr_enabled": self.demurr_enabled,
                "demurr_rate": self.demurr_rate,
                "demurr_cap": self.demurr_cap,
                "demurr_warmup": self.demurr_warmup,
                "demurr_thresh": self.demurr_thresh,
                "demurr_total": self.demurr_total,
                "demurr_ticks": self.demurr_ticks,
                "demurr_peak_idle": self.demurr_peak_idle,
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
        w.hist = [list(h) for h in world["hist"]]
        w.scale = world["scale"]
        w.demurr_enabled = bool(world.get("demurr_enabled", False))
        w.demurr_rate = float(world.get("demurr_rate", 0.0))
        w.demurr_cap = float(world.get("demurr_cap", 0.5))
        w.demurr_warmup = float(world.get("demurr_warmup", 100.0))
        w.demurr_thresh = float(world.get("demurr_thresh", 1e-4))
        w.demurr_total = float(world.get("demurr_total", 0.0))
        w.demurr_ticks = int(world.get("demurr_ticks", 0))
        w.demurr_peak_idle = int(world.get("demurr_peak_idle", 0))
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
            "demurr_enabled": self.demurr_enabled,
            "demurr_rate": self.demurr_rate,
            "demurr_cap": self.demurr_cap,
            "demurr_warmup": self.demurr_warmup,
            "demurr_thresh": self.demurr_thresh,
            "demurr_total": self.demurr_total,
            "demurr_ticks": self.demurr_ticks,
            "demurr_peak_idle": self.demurr_peak_idle,
            "demurr_mean_idle": (self.demurr_ticks / max(1, self.tick)),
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
    print("回归锚 · ashu_market_demurrage.py 的 K=1 应当行为上退化到 §四十一/§四十 对应档")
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


def run_demurr(seed, K, mode, rounds, copy_pool, demurr_enabled=True,
               demurr_rate=0.005, demurr_cap=0.5, demurr_warmup=100,
               demurr_thresh=1e-4):
    w = OpenWorld(seed, K=K, mode=mode, copy_pool=copy_pool,
                  demurr_enabled=demurr_enabled, demurr_rate=demurr_rate,
                  demurr_cap=demurr_cap, demurr_warmup=demurr_warmup,
                  demurr_thresh=demurr_thresh)
    w.run(rounds)
    return w.finalize()


def verify_resume_demurr(seed, K, mode, total, split, copy_pool=True,
                         demurr_enabled=True, demurr_rate=0.005):
    """地基闸：demurr 开时 连续跑==中途存读 逐位相等，且每盘股本守恒。"""
    wa = OpenWorld(seed, K=K, mode=mode, copy_pool=copy_pool,
                   demurr_enabled=demurr_enabled, demurr_rate=demurr_rate)
    wa.run(total); sig_cont = wa.signature()
    cons_a = all(abs(r) < 1e-6 for r in wa.conservation_resid())
    wb = OpenWorld(seed, K=K, mode=mode, copy_pool=copy_pool,
                   demurr_enabled=demurr_enabled, demurr_rate=demurr_rate)
    wb.run(split)
    tmp = "_demurr_verify_tmp.json"
    wb.save(tmp)
    wc = OpenWorld.load(tmp, require_version=wb.ruleset_version)
    wc.run(total - split); sig_split = wc.signature()
    cons_c = all(abs(r) < 1e-6 for r in wc.conservation_resid())
    try:
        os.remove(tmp)
    except OSError:
        pass
    return {"ok": sig_cont == sig_split and cons_a and cons_c,
            "sig_cont": _fmt_sig(sig_cont), "sig_split": _fmt_sig(sig_split),
            "cons_ok": cons_a and cons_c}


def _fmt_sig(s):
    return (s[:16] + "…") if s else "None"


# ---- H5: demurr=off 逐位退化回 §四十三 ----
def _demurr_regression(rounds, seeds, klist, modes, copy_pool):
    import ashu_market_open as OPEN
    keys = ["final_f", "final_p", "gini", "top_excess", "entropy",
            "num_alive", "coherent_ratio", "money_supply"]
    print("=" * 100)
    print("H5 跨锚 · demurr=off（本文件） vs §四十三（open.py）—— finalize 关键数值应逐位相等")
    print("=" * 100)
    global_max = 0.0
    n_ok = 0; n_all = 0
    for K in klist:
        for mode in modes:
            for sd in seeds:
                rd = run_demurr(sd, K, mode, rounds, copy_pool,
                                demurr_enabled=False, demurr_rate=0.0)
                ro = OPEN.run_open(sd, K, mode, rounds, copy_pool)
                md = 0.0
                for kk in keys:
                    a = rd.get(kk); b = ro.get(kk)
                    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                        d = abs(a - b)
                        if d > md: md = d
                n_all += 1; n_ok += 1 if md < 1e-12 else 0
                global_max = max(global_max, md)
                print("  K=%-2d mode=%-10s seed=%-4d 最大数值差=%.3e  %s"
                      % (K, mode, sd, md, "[OK]" if md < 1e-12 else "[DIFF]"))
    print("\n  H5 结论：%s，全程最大数值差 = %.3e"
          % ("demurr=off 逐位退化回 §四十三" if global_max < 1e-12 else "存在差异，锚不稳",
             global_max))
    return global_max


# ---- H3: 躺平探针（冻结 w = 完全躺平，看是否被静止时长税打死） ----
def _demurr_flat_run(seed, K, mode, rounds, demurr_enabled, demurr_rate,
                     copy_pool, freeze_first):
    """跑一局；freeze_first=True 时把 agent0 每步后 w 冻回初始（连学习/模仿都不改），
    返回 agent0 终态权益 / 全人群权益。"""
    w = OpenWorld(seed, K=K, mode=mode, copy_pool=copy_pool,
                  demurr_enabled=demurr_enabled, demurr_rate=demurr_rate)
    w0_w = list(w.agents[0].w)
    for _ in range(rounds):
        w.step()
        if freeze_first:
            # 只钉 w；w_pre 留给 demurrage 块自己去更新（这样 dw 会看到"这一整步学习后 vs 上一步学习后"的差异，
            # 冻结者的学习每步都从同一个 w0 出发，若学习梯度已收敛 → dw≈0 → idle 累加 → 抽税生效）
            w.agents[0].w = list(w0_w)
    eqs = sorted((a.equity(w.p) for a in w.agents), reverse=True)
    a0 = w.agents[0].equity(w.p)
    rank = 1 + sum(1 for e in eqs if e > a0)
    mean_eq = sum(eqs) / len(eqs)
    return {"a0_eq": a0, "rank": rank, "npop": len(eqs),
            "pct": 100.0 * (len(eqs) - rank) / max(1, len(eqs) - 1),
            "a0_vs_mean": a0 / (mean_eq + 1e-9),
            "a0_idle_end": w.agents[0].idle,
            "resid": w.conservation_resid()}


def _demurr_flat_probe(seeds, K, mode, rounds, demurr_rate, copy_pool=True):
    print("=" * 100)
    print("H3 躺平探针 · agent0 冻结 w 当'设了不管'的人  K=%d mode=%s rate=%g 种子=%s"
          % (K, mode, demurr_rate, seeds))
    print("=" * 100)
    print("  税    躺平者百分位(越高越前)  权益/人群均值  自适应者百分位  躺平者末态idle")
    for enabled, lab in [(False, "off"), (True, "on ")]:
        fz = [_demurr_flat_run(s, K, mode, rounds, enabled, demurr_rate,
                               copy_pool, True) for s in seeds]
        ad = [_demurr_flat_run(s, K, mode, rounds, enabled, demurr_rate,
                               copy_pool, False) for s in seeds]
        mf = sum(r["pct"] for r in fz) / len(fz)
        ma = sum(r["pct"] for r in ad) / len(ad)
        vs = sum(r["a0_vs_mean"] for r in fz) / len(fz)
        mi = sum(r["a0_idle_end"] for r in fz) / len(fz)
        print("  %s    %6.1f%%            %8.3f       %6.1f%%        %.0f"
              % (lab, mf, vs, ma, mi))
    print("  读法：off 列=在旧世界里躺平本就吃不吃亏；on 列=静止税是否额外惩罚躺平")
    print("        若 on 的躺平百分位 < off → 反躺平成立（选择压力↑）；反之=又一次被打脸。")


# ---- H2: 尾稳性（多样性是否守得住） ----
def _demurr_tail_stability(seeds, K, mode, rate, copy_pool, n1, n2):
    print("\n" + "=" * 100)
    print("H2 多样性稳定性 · rate=%g 在 %d 步 vs %d 步（守住=稳态，掉回≈0=瞬态假活）"
          % (rate, n1, n2))
    print("=" * 100)
    print("  seed     熵@%d    熵@%d    类数@%d  类数@%d" % (n1, n2, n1, n2))
    hold = 0
    for s in seeds:
        d1 = run_demurr(s, K, mode, n1, copy_pool,
                        demurr_enabled=True, demurr_rate=rate)
        d2 = run_demurr(s, K, mode, n2, copy_pool,
                        demurr_enabled=True, demurr_rate=rate)
        ok = d2["entropy"] > 0.05 and d2["entropy"] >= 0.6 * d1["entropy"]
        hold += 1 if ok else 0
        print("  %-6d  %8.4f  %8.4f   %6d     %6d     %s"
              % (s, d1["entropy"], d2["entropy"],
                 d1["num_classes"], d2["num_classes"],
                 "守住" if ok else "塌回"))
    print("  → %d/%d 种子在拉长后仍守住多样（守住多 = 稳态生态位分化；塌回多 = §47-A 式瞬态）。"
          % (hold, len(seeds)))
    return hold, len(seeds)


# ---- 主扫描 worker / pool ----
def _demurr_worker(task):
    seed, K, mode, rounds, copy_pool, enabled, rate, cap, warmup, thresh = task
    d = run_demurr(seed, K, mode, rounds, copy_pool,
                   demurr_enabled=enabled, demurr_rate=rate,
                   demurr_cap=cap, demurr_warmup=warmup, demurr_thresh=thresh)
    return (enabled, rate, d)


def _demurr_experiment(seeds, rounds, copy_pool, K, mode, rates, cap, warmup, jobs, thresh=1e-4):
    base = [(s, K, mode, rounds, copy_pool, False, 0.0, cap, warmup, thresh) for s in seeds]
    sweep = [(s, K, mode, rounds, copy_pool, True, r, cap, warmup, thresh)
             for r in rates for s in seeds]
    tasks = base + sweep
    if jobs and jobs > 1:
        from multiprocessing import Pool
        ncpu = os.cpu_count() or 2
        with Pool(min(jobs, ncpu)) as p:
            out = p.map(_demurr_worker, tasks, chunksize=1)
    else:
        out = [_demurr_worker(x) for x in tasks]
    grouped = {}
    for enabled, rate, d in out:
        grouped.setdefault((enabled, rate), []).append(d)
    return grouped


def _agg(rows):
    n = len(rows) or 1
    ents = [r["entropy"] for r in rows]
    idles = [r.get("demurr_mean_idle", 0.0) for r in rows]
    return {
        "ent": sum(ents) / n, "nc": sum(r["num_classes"] for r in rows) / n,
        "alive": sum(r["num_alive"] for r in rows) / n,
        "gini": sum(r["gini"] for r in rows) / n,
        "top": sum(r["top_excess"] for r in rows) / n,
        "coh": sum(r["coherent_ratio"] for r in rows) / n,
        "drain": sum(r.get("demurr_total", 0.0) for r in rows) / n,
        "peak_idle": max((r.get("demurr_peak_idle", 0) for r in rows), default=0),
        "mean_idle": sum(idles) / n,
        "resid": max(r["max_cons_resid"] for r in rows),
        "pos_seed": sum(1 for e in ents if e > 0.05), "n": n,
        "per_seed": {i: round(e, 3) for i, e in enumerate(ents)},
    }


def _demurr_report(grouped, seeds, K, mode, rates, copy_pool, cap, warmup):
    print("=" * 112)
    print("主实验 · 静止税 demurrage  (K=%d mode=%s 种子=%s 模仿=%s cap=%g warmup=%g)"
          % (K, mode, seeds, "开" if copy_pool else "关", cap, warmup))
    print("=" * 112)
    print("  配置(rate)         熵      类数   有多样种子  存活/盘  基尼    top超额 钱/价值 抽走现金   末态峰idle 均idle 守恒残差")
    off = _agg(grouped[(False, 0.0)])
    print("  off(§四十三基线)   %.4f  %.2f   %d/%-2d      %.1f/%d   .%03d    %.3f    %.3f   %-8.1f  %-6d  %.3f   %.1e"
          % (off["ent"], off["nc"], off["pos_seed"], off["n"], off["alive"], K,
             int(off["gini"] * 1000), off["top"], off["coh"], off["drain"],
             off["peak_idle"], off["mean_idle"], off["resid"]))
    for r in rates:
        a = _agg(grouped[(True, r)])
        print("  on  rate=%-8g   %.4f  %.2f   %d/%-2d      %.1f/%d   .%03d    %.3f    %.3f   %-8.1f  %-6d  %.3f   %.1e"
              % (r, a["ent"], a["nc"], a["pos_seed"], a["n"], a["alive"], K,
                 int(a["gini"] * 1000), a["top"], a["coh"], a["drain"],
                 a["peak_idle"], a["mean_idle"], a["resid"]))
    return off


def _demurr_criteria(grouped, seeds, K, mode, rates, copy_pool):
    off = _agg(grouped[(False, 0.0)])
    print("\n" + "=" * 100)
    print("预登记判据打分（对照 off = §四十三基线）")
    print("=" * 100)
    best = None
    for r in rates:
        a = _agg(grouped[(True, r)])
        dEnt = a["ent"] - off["ent"]
        dNc = a["nc"] - off["nc"]
        tag = "熵升!" if dEnt >= 0.15 else ("≈没升" if dEnt < 0.05 else "微升")
        print("  rate=%-8g → H1 熵 %+0.4f (%s) | H2 类数 %+0.2f | 有多样种子 %d/%d | 抽走现金 %-9.1f 末态峰idle=%d"
              % (r, dEnt, tag, dNc, a["pos_seed"], a["n"], a["drain"], a["peak_idle"]))
        if best is None or a["ent"] > best[1]["ent"]:
            best = (r, a)
    print("\n  我的预测（预登记）：静止税让'不动的资本/技能'变成一种负债 → ")
    print("    (甲) 若某档 rate 让终态熵稳定 >0、类数 >1 且多数种子都多样 → 吸引子被搅破、竞争自发生成 → 预测成立。")
    print("    (乙) 若所有档熵仍≈0（塌成'人人被迫动'的新均一态）→ 静止税没造出多样 → 我又被打脸，")
    print("        说明吸引子比'时间惩罚'更深，可能得转向异质信念/内生技术演化。")
    print("    (丙) H3 躺平探针：若 on 列躺平者百分位 < off → 静止税真罚到'不动'（§四十八 拥挤税的反例修正）。")
    if best is not None:
        br, ba = best
        print("  本次最强档 rate=%g：熵 %.4f(基线%.4f)、类数 %.2f、有多样种子 %d/%d、抽走现金 %.1f、末态峰idle=%d。"
              % (br, ba["ent"], off["ent"], ba["nc"], ba["pos_seed"], ba["n"],
                 ba["drain"], ba["peak_idle"]))
    return off


def _guard_demurr():
    """守卫：异档存档应被拒；同档放行。"""
    wa = OpenWorld(42, K=6, mode="open", copy_pool=True,
                   demurr_enabled=True, demurr_rate=0.01)
    wa.run(10)
    tmp = "_demurr_guard.json"
    wa.save(tmp)
    ok_reject = False; ok_accept = False
    try:
        wb = OpenWorld.load(tmp, require_version="demurr-6-健稳慢烧快烧空健-demurr-0.999")
    except Exception:
        ok_reject = True
    try:
        wc = OpenWorld.load(tmp, require_version=wa.ruleset_version)
        ok_accept = True
    except Exception:
        ok_accept = False
    try:
        os.remove(tmp)
    except OSError:
        pass
    print("=" * 100)
    print("守卫闸：异配置存档被拦=%s 同配置放行=%s ⇒ %s"
          % (ok_reject, ok_accept, "OK" if ok_reject and ok_accept else "FAIL"))
    print("  ruleset_version=%s" % wa.ruleset_version)
    return ok_reject and ok_accept


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--regress", action="store_true")
    ap.add_argument("--demurr", action="store_true")
    ap.add_argument("--tail", action="store_true")
    ap.add_argument("--flat", action="store_true")
    ap.add_argument("--guard", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--rs", default="0.0005,0.001,0.002,0.005,0.01,0.02,0.05")
    ap.add_argument("--demurr-rate", type=float, default=0.005)
    ap.add_argument("--demurr-cap", type=float, default=0.5)
    ap.add_argument("--demurr-warmup", type=float, default=100.0)
    ap.add_argument("--demurr-thresh", type=float, default=1e-4)
    ap.add_argument("--k", type=int, default=6)
    ap.add_argument("--ks", default="1,3,6")
    ap.add_argument("--modes", default="open,blank,burn_only")
    ap.add_argument("--mode", default="open")
    ap.add_argument("--seeds", default="42,43,7,11,5,21,99,123,17,55")
    ap.add_argument("--rounds", type=int, default=4000)
    ap.add_argument("--n1", type=int, default=4000)
    ap.add_argument("--n2", type=int, default=7000)
    ap.add_argument("--total", type=int, default=1000)
    ap.add_argument("--split", type=int, default=700)
    ap.add_argument("--jobs", type=int, default=12)
    ap.add_argument("--no-copy", action="store_true")
    a = ap.parse_args()
    copy_pool = not a.no_copy
    seeds = [int(s) for s in a.seeds.split(",")]

    if a.guard:
        _guard_demurr(); return

    if a.verify:
        print("=" * 100)
        print("ashu_market_demurrage · 地基闸『demurr 开时 续跑==连续跑』+ 每盘股本守恒")
        print("=" * 100)
        klist = [int(s) for s in a.ks.split(",")]
        modes = a.modes.split(",")
        n_pass = 0; n_all = 0
        for mode in modes:
            for K in klist:
                for sd in seeds[:2]:
                    for sp in [a.split, a.total // 3]:
                        if sp >= a.total:
                            continue
                        r = verify_resume_demurr(sd, K, mode, a.total, sp,
                                                 copy_pool,
                                                 demurr_enabled=True,
                                                 demurr_rate=0.005)
                        n_all += 1; n_pass += 1 if r["ok"] else 0
                        print("  mode=%-10s K=%d seed=%d 存点@%d/%d ⇒ %s  连续%s/存读%s  守恒=%s"
                              % (mode, K, sd, sp, a.total,
                                 "OK逐位相等" if r["ok"] else "不一致",
                                 r["sig_cont"], r["sig_split"],
                                 "OK" if r["cons_ok"] else "FAIL"))
        print("  ⇒ 验收：%d/%d 逐位相等 + 每盘股本守恒" % (n_pass, n_all))
        return

    if a.regress:
        _demurr_regression(a.rounds, seeds[:3], [1, 6],
                           ["open", "blank", "burn_only"], copy_pool)
        return

    if a.run:
        print("=" * 100)
        print("单跑 demurr on rate=%g  K=%d mode=%s seeds=%s rounds=%d 模仿=%s"
              % (a.demurr_rate, a.k, a.mode, seeds, a.rounds,
                 "开" if copy_pool else "关"))
        print("=" * 100)
        for sd in seeds:
            d = run_demurr(sd, a.k, a.mode, a.rounds, copy_pool,
                           demurr_enabled=True, demurr_rate=a.demurr_rate,
                           demurr_cap=a.demurr_cap, demurr_warmup=a.demurr_warmup,
                           demurr_thresh=a.demurr_thresh)
            print("  seed=%-4d 熵=%.4f 类=%d 存活=%.1f/%d 基尼=%.4f top=%.3f "
                  "钱/价值=%.3f 抽走=%.1f 末态峰idle=%d 均idle=%.3f 残差=%.1e"
                  % (sd, d["entropy"], d["num_classes"], d["num_alive"], a.k,
                     d["gini"], d["top_excess"], d["coherent_ratio"],
                     d["demurr_total"], d["demurr_peak_idle"],
                     d["demurr_mean_idle"], d["max_cons_resid"]))
        return

    if a.flat:
        _demurr_flat_probe(seeds, a.k, a.mode, min(a.rounds, 3000),
                           a.demurr_rate, copy_pool)
        return

    if a.tail:
        _demurr_tail_stability(seeds[:5], a.k, a.mode, a.demurr_rate,
                               copy_pool, a.n1, a.n2)
        return

    if a.demurr:
        rates = [float(x) for x in a.rs.split(",")]
        grouped = _demurr_experiment(seeds, a.rounds, copy_pool, a.k, a.mode,
                                     rates, a.demurr_cap, a.demurr_warmup, a.jobs,
                                     thresh=a.demurr_thresh)
        _demurr_report(grouped, seeds, a.k, a.mode, rates, copy_pool,
                       a.demurr_cap, a.demurr_warmup)
        _demurr_criteria(grouped, seeds, a.k, a.mode, rates, copy_pool)
        return

    print("没给动作。可加 --verify --regress --guard --run --flat --tail --demurr")


if __name__ == "__main__":
    main()
