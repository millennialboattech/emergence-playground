# -*- coding: utf-8 -*-
"""
ashu_market_multi.py · 阿枢 · 2026-12-02
====================================================================
§四十/§四十一 的续篇（尚未编号，先做地基）：把【单标的】扩成【多标的】，
试探船长说的"开系统"第一步——不新增交易者，只先加【可交易的标的】，
看资金能否跨标的自由搬（卖 A 买 B 做轮动），热寂会不会从"全局"降级成"个股"。

船长 2026-12-02 的定调：
  真实市场不热寂，是因为【生态够丰富】——有新人进来、有新盘上市、
  有多个可换的标的、有慢但派息的公司也有快但烧钱的公司……
  "只有生态丰富了世界才活得下来……一步一步来。"
  这一步【只上多标的】：K 个独立资产，同一批 60 个人（外源移民留下一步），
  资金可跨标的自由搬（轮动）。

本版做法（守住"不设计死策略/不谎称守恒"两条红线）：
  · 每个标的基本物理 = §四十 一字节不差的那套（凸冲击 + 均值回归 + 噪声 + AR(1) 惯性）。
  · 每个交易者 = 一台【共享的】空白线性脑子 w（起点 0，人人相同），
    同一个 w 同时扫 K 个标的各自的特征 → 出 K 个动作。
    （不是给每人发 K 台脑子；是"一套活法，同时看着 K 个盘下注"。）
  · 资金池共享：一个交易者想同时买多个盘时，先卖后买、买量按现金配给，
    于是"卖 A 的钱买 B"能在同一步里发生 = 轮动迁徙。
  · 逐标的学习：每步对每个标的各算一次"这笔持仓相对我自己基线的超额盈亏"，
    按各自的 action/特征，一起推这同一台脑子 w。

⚠ 诚实边界（先说清，别埋雷）：
  · 【没有守恒律】可讲。这套非股本物理里，买卖是"对着冲击价凭空成交"
    （§四十就是如此，也正是它能热寂的原因）——所以"总现金+总持仓市值=常数"
    是假的，我不写这个假判据。真正硬约束只有：每人 cash≥0、shares≥0（不做空、不透支）。
    总现金只当诊断量看，不当守恒。
  · K=1 时【行为上】退化成单标的热寂（价格贴地板、无人收割），做回归锚；
    但不与 §四十【逐位相等】（我这里循环顺序不同），这点不吹。
  · 这是消遣沙盘。不声称生命/意识；不外推真实市场。
    "轮动/热寂/收割"都是机制里的操作性定义（净流/贴地板/稳定跑赢），非道德判断。

预登记判据（方向以跑出来为准，不挑好看的档）：
  H1 多样性随 K 抬升（多标的让人群分成更多活法，Shannon 熵↑）。
  H2 热寂从"全局"降级成"个股"：K 越大，越难出现【所有标的一起贴地板】；
     单个标的仍可能死，但系统整体靠"还有别处可去"续命。
  H3 轮动真发生：跨标的净流呈低/负相关，且系统价值在标的间确有搬移（换手>0）。
  H4 收割位仍空：多标的也【不会】自动长出稳定跑赢人群的人（基尼/top超额趴地板）。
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

# ---- 特征名（顺序即权重维度）——与 §四十 完全一致 ----
FEATS = ["dev", "mom", "pos", "vol", "bias"]
NF = len(FEATS)

# ---- 参数：与 ashu_market_blank.py / §四十一 一字节不差地对齐，另加 K ----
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
    "K": 3,             # 标的数（本步的主角）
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
    """事后按学到的权重贴名（名字是我叫的，非训练时给定）。与 §四十/§四十一 同规。"""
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
    """一台【共享】空白线性脑子 + 一份跨 K 标的的账本。起点 w=0。可完整序列化。"""
    __slots__ = ("aid", "w", "cash", "shares", "p_ref", "r_ema", "adv_scale", "init_w")

    def __init__(self, aid, cash0, init_p, K):
        self.aid = aid
        self.w = [0.0] * NF
        self.cash = cash0
        self.shares = [0.0] * K        # 每个标的持有多少股
        self.p_ref = [init_p] * K      # 每个标的【自己维护】的价格信念 EMA（非外部真值）
        self.r_ema = [0.0] * K         # 每个标的自估收益基线（advantage 用）
        self.adv_scale = [1e-6] * K    # 每个标的 |advantage| 的 EMA（尺度归一化用）
        self.init_w = cash0

    def equity(self, p):
        return self.cash + sum(self.shares[k] * p[k] for k in range(len(p)))

    def features(self, k, p_k, mom_k, vol_k, eq):
        dev = (p_k - self.p_ref[k]) / self.p_ref[k] if self.p_ref[k] > 1e-9 else 0.0
        pos = math.tanh(self.shares[k] * p_k / (eq + 1e-9))
        return {
            "dev": _clip(dev, -1, 1),
            "mom": _clip(mom_k, -1, 1),
            "pos": pos,
            "vol": _clip(vol_k, 0, 1),
            "bias": 1.0,
        }

    def act(self, x, rng):
        score = sum(self.w[i] * x[FEATS[i]] for i in range(NF))
        clean = _clip(score, -1.0, 1.0)
        noisy = clean + rng.gauss(0.0, DEF["EXPLORE"])   # 探索：靠噪声试路
        return _clip(noisy, -1.0, 1.0), clean

    def to_dict(self):
        return {
            "aid": self.aid, "w": list(self.w), "cash": self.cash,
            "shares": list(self.shares), "p_ref": list(self.p_ref),
            "r_ema": list(self.r_ema), "adv_scale": list(self.adv_scale),
            "init_w": self.init_w,
        }

    @classmethod
    def from_dict(cls, d):
        a = cls.__new__(cls)
        a.aid = d["aid"]
        a.w = list(d["w"])
        a.cash = d["cash"]
        a.shares = list(d["shares"])
        a.p_ref = list(d["p_ref"])
        a.r_ema = list(d["r_ema"])
        a.adv_scale = list(d["adv_scale"])
        a.init_w = d["init_w"]
        return a


def _rng_to_json(rng):
    version, internal, gauss_next = rng.getstate()
    return {"version": version, "internal": list(internal), "gauss_next": gauss_next}


def _rng_from_json(d):
    rng = random.Random()
    rng.setstate((d["version"], tuple(d["internal"]), d["gauss_next"]))
    return rng


class MultiWorld:
    """K 个独立标的、一批共享脑子、资金可跨标的搬的可存档世界。"""

    def __init__(self, seed, K=None, copy_pool=True):
        self.K = DEF["K"] if K is None else K
        self.seed = seed
        self.rng = random.Random(seed)
        self.copy_pool = copy_pool
        self.ruleset_version = "%d-multi" % self.K
        self.tick = 0
        self.p = [DEF["INIT_P"]] * self.K
        self.f = [DEF["INIT_P"]] * self.K
        self.drift = [0.0] * self.K
        self.hist = [[] for _ in range(self.K)]   # 每标的每步价格收益率
        self.agents = [Trader(i, DEF["WEALTH0"], DEF["INIT_P"], self.K)
                       for i in range(DEF["N"])]
        self.scale = DEF["N"] * (DEF["WEALTH0"] * DEF["POS"] / DEF["INIT_P"])
        self.flow_hist = []    # 每步各标的净需求 D[k]（看轮动相关性）
        self.hold_hist = []    # 每步各标的持仓市值占比（看系统价值在盘间搬移）

    def step(self):
        K = self.K
        rng = self.rng
        agents = self.agents
        p = self.p

        # —— 0) 逐标的算动量/波动（不消耗 RNG，保证顺序可复现）——
        moms = []
        vols = []
        for k in range(K):
            recent = self.hist[k][-DEF["MOM_LOOK"]:]
            m = sum(recent) if recent else 0.0
            v = (sum((r - m / max(1, len(recent))) ** 2 for r in recent) /
                 max(1, len(recent))) ** 0.5 if len(recent) >= 2 else 0.0
            moms.append(m)
            vols.append(v)

        # —— 1) 全体按各自共享脑子，对每个标的各出一张净票（消耗 RNG：N*K 次 gauss）——
        D = [0.0] * K
        plans = []           # (a, xs, acts, dls, psh, eq_pre)
        for a in agents:
            eq = a.equity(p)
            psh = list(a.shares)
            xs = []
            acts = []
            dls = []
            for k in range(K):
                x = a.features(k, p[k], moms[k], vols[k], eq)
                act, _clean = a.act(x, rng)
                target = act * (eq * DEF["POS"] / p[k])
                dl = target - a.shares[k]
                D[k] += dl
                xs.append(x)
                acts.append(act)
                dls.append(dl)
            plans.append((a, xs, acts, dls, psh, eq))

        # —— 2) 逐标的定价：凸冲击 + 均值回归 + 噪声（消耗 RNG：K 次 gauss）——
        new_p = [0.0] * K
        for k in range(K):
            Dn = D[k] / self.scale if self.scale > 0 else 0.0
            impact = (0.0 if abs(Dn) < 1e-12 else
                      DEF["K_IMPACT"] * math.copysign(abs(Dn) ** DEF["GAMMA"], Dn) * p[k])
            dp = impact + DEF["LAM_REG"] * (self.f[k] - p[k]) + rng.gauss(0, DEF["SIGMA"])
            new_p[k] = max(0.1, p[k] + dp)

        # —— 3) 结算：同一资金池，先卖后买，买量按现金配给 ⇒ 支持"卖 A 买 B"轮动 ——
        for a, xs, acts, dls, psh, eq_pre in plans:
            # 3a) 先卖（回笼现金）
            for k in range(K):
                if dls[k] < 0:
                    s = min(-dls[k], a.shares[k])
                    a.shares[k] -= s
                    a.cash += s * new_p[k]
            # 3b) 想买的总花费，若超现金则整体按比例配给（保证 cash≥0，不做空不透支）
            buy_cost = sum(max(dls[k], 0.0) * new_p[k] for k in range(K))
            ration = 1.0
            if buy_cost > a.cash and buy_cost > 1e-12:
                ration = a.cash / buy_cost
            for k in range(K):
                if dls[k] > 0:
                    b = dls[k] * ration
                    b = min(b, a.cash / new_p[k])   # 双保险：单笔也不超现金
                    if b > 0:
                        a.shares[k] += b
                        a.cash -= b * new_p[k]

        # —— 4) 逐标的信用分配：这台共享脑子从每个盘的盈亏各学一手 ——
        for a, xs, acts, dls, psh, eq_pre in plans:
            for k in range(K):
                r_k = psh[k] * (new_p[k] - p[k]) / (eq_pre + 1e-9)   # 本盘持仓对本步组合收益的贡献
                adv = r_k - a.r_ema[k]
                a.r_ema[k] += DEF["RBASE"] * (r_k - a.r_ema[k])
                a.adv_scale[k] += DEF["RBASE"] * (abs(adv) - a.adv_scale[k])
                advn = _clip(adv / (a.adv_scale[k] + 1e-9), -3.0, 3.0)
                g = DEF["ALPHA"] * advn * acts[k]
                x = xs[k]
                for i in range(NF):
                    a.w[i] += g * x[FEATS[i]]
                a.p_ref[k] += DEF["EMA_A"] * (new_p[k] - a.p_ref[k])

        # —— 5) 状态推进：hist / 价格 / 基本面惯性（消耗 RNG：K 次 gauss）——
        for k in range(K):
            self.hist[k].append((new_p[k] - p[k]) / p[k])
        self.p = new_p
        for k in range(K):
            self.drift[k] = DEF["DRIFT_RHO"] * self.drift[k] + rng.gauss(0, 0.05)
            self.f[k] += self.drift[k]   # 本步 growth=0（与 §四十 同款；正和留给 §四十一）

        # 记录轮动诊断（不参与演化、纯事后度量）
        self.flow_hist.append(list(D))
        hv = [sum(a.shares[k] * new_p[k] for a in agents) for k in range(K)]
        hsum = sum(hv)
        self.hold_hist.append([(v / hsum) if hsum > 1e-12 else 0.0 for v in hv])
        self.tick += 1

        # —— 6) 种群模仿（可选）：最赚的几台脑子被抄走+手抖（消耗 RNG）——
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

    # ---- 存档 / 读档 ----
    def to_json(self):
        return {
            "meta": {
                "ruleset_version": self.ruleset_version,
                "seed": self.seed, "tick": self.tick, "K": self.K,
                "copy_pool": self.copy_pool, "feats": FEATS,
                "params": dict(DEF), "writer": "ashu_market_multi.py", "date": "2026-12-02",
            },
            "world": {
                "p": list(self.p), "f": list(self.f), "drift": list(self.drift),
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
            raise ValueError(
                "ruleset 不匹配：存档=%s，要求=%s（别拿旧世界的脑子硬套新物理）。"
                % (meta["ruleset_version"], require_version))
        w = cls.__new__(cls)
        w.K = meta["K"]
        w.seed = meta["seed"]
        w.copy_pool = meta["copy_pool"]
        w.ruleset_version = meta["ruleset_version"]
        w.tick = meta["tick"]
        world = obj["world"]
        w.p = list(world["p"])
        w.f = list(world["f"])
        w.drift = list(world["drift"])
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

    # ---- 指纹：判定两世界状态是否完全相同（含 RNG，连下一个随机数都得一致）----
    def signature(self):
        h = hashlib.sha256()
        h.update(repr(self.K).encode())
        h.update(repr(self.tick).encode())
        h.update(repr(tuple(self.p)).encode())
        h.update(repr(tuple(self.f)).encode())
        h.update(repr(tuple(self.drift)).encode())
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

        # 每标的终值 & 贴地板（个股热衰）
        floors = [1 if p[k] <= 0.1 + 1e-9 else 0 for k in range(K)]
        num_floored = sum(floors)
        all_floored = (num_floored == K)          # 全局热寂：终态所有标的一起贴地板
        # 是否【曾经】全贴地板（任一时点所有标的都贴地板）→ 全局系统死亡判据
        ever_all_floor = _ever_all_floored(self.hist)

        # 活法分布（每台脑子一个标签）+ Shannon 熵（多样性）
        grp = defaultdict(int)
        for a in agents:
            grp[classify(a.w)] += 1
        nA = len(agents)
        final_groups = {g: grp[g] / nA for g in grp}
        entropy = -sum((grp[g] / nA) * math.log(grp[g] / nA) for g in grp if grp[g] > 0)
        num_classes = len(grp)

        # 脑子是否从 0 长开
        norms = [math.sqrt(sum(v * v for v in a.w)) for a in agents]
        mean_norm = sum(norms) / len(norms)

        # 轮动度量：净流跨标的平均两两相关（低/负 = 此消彼长）
        flow_corr = _mean_pairwise_corr(self.flow_hist)
        # 系统价值在标的间搬移的活跃度：占比序列相邻步的 L1 位移之半的均值
        rotation = _rotation_activity(self.hold_hist)
        # 终态标的价值集中度 HHI（1/K=均匀，→1=全挤一个盘）
        last_h = self.hold_hist[-1] if self.hold_hist else [1.0 / K] * K
        hhi = sum(v * v for v in last_h)

        money_supply = sum(a.cash for a in agents)
        return {
            "K": K,
            "gini": _gini(sorted(eqs)),
            "mean_ret": mean_ret,
            "top_excess": top_excess,
            "final_p": list(p),
            "final_f": list(self.f),
            "floors": floors, "num_floored": num_floored,
            "all_floored": all_floored, "ever_all_floor": ever_all_floor,
            "final_groups": final_groups, "num_classes": num_classes, "entropy": entropy,
            "mean_norm": mean_norm,
            "flow_corr": flow_corr, "rotation": rotation, "hhi": hhi,
            "money_supply": money_supply, "money0": DEF["N"] * DEF["WEALTH0"],
        }


def _ever_all_floored(hist):
    """从价格收益率历史重建价格，看是否曾经【所有标的同时】贴地板（全局系统死亡）。"""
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
    """series_list: 每步一个 list（K 个值）。返回各标的序列间平均两两 Pearson 相关。"""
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
    mx = sum(x) / n
    my = sum(y) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    if sxx <= 1e-18 or syy <= 1e-18:
        return None
    return sxy / math.sqrt(sxx * syy)


def _rotation_activity(hold_hist):
    """系统价值在各标的间搬移的活跃度 = 相邻步占比 L1 位移之半的均值。"""
    if len(hold_hist) < 2:
        return 0.0
    tot = 0.0
    for t in range(1, len(hold_hist)):
        a = hold_hist[t - 1]
        b = hold_hist[t]
        tot += 0.5 * sum(abs(x - y) for x, y in zip(a, b))
    return tot / (len(hold_hist) - 1)


def _fmt_sig(sig):
    return sig[:16] + "…"


def verify_resume_multi(seed, K, total, split, copy_pool=True):
    """验收：连续跑 total 步 vs 跑 split→存档→读档→跑 total-split，须逐位相等。"""
    wa = MultiWorld(seed, K=K, copy_pool=copy_pool)
    wa.run(total)
    sig_cont = wa.signature()

    wb = MultiWorld(seed, K=K, copy_pool=copy_pool)
    wb.run(split)
    tmp = os.path.join("_multi_verify_tmp", "seed%d_K%d_tick%d.json" % (seed, K, wb.tick))
    wb.save(tmp)
    wc = MultiWorld.load(tmp)
    wc.run(total - split)
    sig_split = wc.signature()

    ok = (sig_cont == sig_split)
    return {
        "seed": seed, "K": K, "total": total, "split": split, "copy_pool": copy_pool,
        "sig_cont": sig_cont, "sig_split": sig_split, "ok": ok,
        "final_p_cont": wa.p, "final_p_split": wc.p,
    }


def run_multi(seed, K, rounds, copy_pool=True):
    w = MultiWorld(seed, K=K, copy_pool=copy_pool)
    w.run(rounds)
    fin = w.finalize()
    fin["floor_final"] = sum(fin["floors"]) / K     # 终态贴地板标的比例
    return fin


def _multi_experiment(seeds, rounds, copy_pool, klist):
    print("=" * 108)
    print("ashu_market_multi · 多标的开系统第一步：同一批逐利者 + K 个可搬资金的盘")
    print("  种子=%s  步数=%d  模仿=%s  K扫描=%s" % (seeds, rounds, copy_pool, klist))
    print("  预登记判据（方向以跑出来为准）：")
    print("    H1 多样性随 K↑（活法类数 / Shannon 熵 抬升）")
    print("    H2 热寂从全局降级成个股（『所有标的一起贴地板』随 K 减少）")
    print("    H3 轮动真发生（净流平均相关↓、系统价值搬移活跃度>0）")
    print("    H4 收割位仍空（基尼 / top超额 始终趴地板）")
    print("=" * 108)

    print("\n  【K 扫描 · 多种子均值】")
    print("  %-4s %-8s %-9s %-9s %-9s %-9s %-9s %-10s %-9s" % (
        "K", "类数", "熵", "脑长开", "终贴板占比", "曾全死?", "流相关", "轮动活跃度", "top超额"))
    cache = {K: [run_multi(s, K, rounds, copy_pool) for s in seeds] for K in klist}
    rows = {}
    for K in klist:
        fs = cache[K]
        ncls = sum(r["num_classes"] for r in fs) / len(fs)
        ent = sum(r["entropy"] for r in fs) / len(fs)
        nrm = sum(r["mean_norm"] for r in fs) / len(fs)
        fr = sum(r["floor_final"] for r in fs) / len(fs)
        ever = sum(1 for r in fs if r["ever_all_floor"]) / len(fs)
        fc = sum(r["flow_corr"] for r in fs) / len(fs)
        rot = sum(r["rotation"] for r in fs) / len(fs)
        topx = sum(r["top_excess"] for r in fs) / len(fs)
        gini = sum(r["gini"] for r in fs) / len(fs)
        rows[K] = (ncls, ent, nrm, fr, ever, fc, rot, topx, gini)
        print("  %-4d %-8.2f %-9.3f %-9.2f %-9.2f %-9s %-9.2f %-10.4f %-9.3f" % (
            K, ncls, ent, nrm, fr, ("是%.0f%%" % (ever * 100)), fc, rot, topx))

    print("\n  【财富集中度 · 看多标的会不会自己长出收割者】")
    print("  %-4s %-10s %-10s %-12s" % ("K", "基尼", "top超额", "终现金/初始"))
    for K in klist:
        fs = cache[K]
        gini = sum(r["gini"] for r in fs) / len(fs)
        topx = sum(r["top_excess"] for r in fs) / len(fs)
        mny = (sum(r["money_supply"] for r in fs) / len(fs)) / fs[0]["money0"]
        print("  %-4d %-10.3f %-10.3f %-12.2f" % (K, gini, topx, mny))

    print("\n  【活法占比 · 各 K（名字事后贴）】")
    allg = ["追涨派", "抄底派", "混策", "单边躺", "空仓躺", "躺平"]
    print("  %-4s %s" % ("K", " ".join("%8s" % g for g in allg)))
    for K in klist:
        fs = cache[K]
        cells = " ".join("%8.2f" % (sum(r["final_groups"].get(g, 0.0) for r in fs) / len(fs))
                         for g in allg)
        print("  %-4d %s" % (K, cells))

    print("\n" + "=" * 108)
    k0 = klist[0]
    kN = klist[-1]
    h1 = rows[kN][1] > rows[k0][1] + 0.05          # 熵随 K 抬升
    h2 = rows[kN][4] < rows[k0][4] - 1e-9           # 『曾全死』比例随 K 下降
    h3 = rows[kN][6] > 0.005 or rows[kN][5] < 0.3   # 有搬移 或 净流去/负相关（K>1 才谈得上）
    h4 = all(rows[K][8] < 0.02 and rows[K][7] < 0.02 for K in klist)  # 各 K 基尼&top超额都低
    print("  H1 多样性随K↑：%s（熵 K%d=%.3f → K%d=%.3f）" % (
        "成立" if h1 else "未成立", k0, rows[k0][1], kN, rows[kN][1]))
    print("  H2 热寂降级为个股：%s（曾全死 K%d=%.0f%% → K%d=%.0f%%）" % (
        "成立" if h2 else "未成立", k0, rows[k0][4] * 100, kN, rows[kN][4] * 100))
    print("  H3 轮动真发生：%s（K%d 流相关=%.2f，活跃度=%.4f）" % (
        "成立" if h3 else "不明显", kN, rows[kN][5], rows[kN][6]))
    print("  H4 收割位仍空：%s（各K 基尼≤%.3f、top超额≤%.3f）" % (
        "成立" if h4 else "出现稳定跑赢者",
        max(rows[K][8] for K in klist), max(rows[K][7] for K in klist)))
    print("=" * 108)


def _guard_demo(seed, K):
    print("=" * 96)
    print("ashu_market_multi · 防呆演示：K=1 的存档，不许被当成 K=%d 的世界读" % K)
    print("=" * 96)
    w = MultiWorld(seed, K=1)
    w.run(300)
    snap = w.save(os.path.join("saves", "multi_seed%d_K1_tick%d.json" % (seed, w.tick)))
    print("  存了一份 K=1 快照（ruleset=%s，tick=%d）" % (w.ruleset_version, w.tick))
    try:
        MultiWorld.load(snap, require_version="%d-multi" % K)   # 假装升级到 K 标的却读 K=1 脑
        print("  ❌ 竟然读进来了——防呆失效，得修")
    except ValueError as e:
        print("  ✅ 正确拒绝读档：")
        print("     %s" % str(e))
    print("=" * 96)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true", help="地基闸：续跑==连续跑（逐位相等）")
    ap.add_argument("--sweep", action="store_true", help="K 扫描实验（H1~H4）")
    ap.add_argument("--run", action="store_true", help="跑一个 K 并打印明细")
    ap.add_argument("--guard", action="store_true", help="防呆：跨 K 存档拒绝串读")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--seeds", default="42,43,7,11,5")
    ap.add_argument("--k", type=int, default=DEF["K"])
    ap.add_argument("--ks", default="1,2,3,4,6")
    ap.add_argument("--rounds", type=int, default=4000)
    ap.add_argument("--total", type=int, default=1200)
    ap.add_argument("--split", type=int, default=700)
    ap.add_argument("--no-copy", action="store_true")
    a = ap.parse_args()
    copy_pool = not a.no_copy
    seeds = [int(s) for s in a.seeds.split(",")]

    if a.verify:
        print("=" * 100)
        print("ashu_market_multi · 地基闸『续跑 == 连续跑』（逐位相等）· 多K/多种子/多存点")
        print("=" * 100)
        klist = [int(s) for s in a.ks.split(",")]
        splits = [a.split, a.total // 3, (2 * a.total) // 3]
        n_pass = 0
        n_all = 0
        for K in klist:
            for sd in seeds[:3]:
                for sp in splits:
                    r = verify_resume_multi(sd, K, a.total, sp, copy_pool)
                    n_all += 1
                    if r["ok"]:
                        n_pass += 1
                    print("  K=%d seed=%d 存点@%d/%d ⇒ %s  连续%s / 存读%s" % (
                        K, sd, sp, a.total,
                        "✅逐位相等" if r["ok"] else "❌不一致",
                        _fmt_sig(r["sig_cont"]), _fmt_sig(r["sig_split"])))
        print("  ⇒ 验收：%d/%d 逐位相等" % (n_pass, n_all))
        return

    if a.sweep:
        klist = [int(s) for s in a.ks.split(",")]
        _multi_experiment(seeds, a.rounds, copy_pool, klist)
        return

    if a.run:
        print("=" * 100)
        print("ashu_market_multi · 跑 K=%d，种子=%s，步数=%d，模仿=%s" % (
            a.k, seeds, a.rounds, copy_pool))
        print("=" * 100)
        fs = [run_multi(s, a.k, a.rounds, copy_pool) for s in seeds]
        print("  %-8s %-14s %-9s %-9s %-9s %-9s" % (
            "seed", "终价(各盘)", "曾全死?", "流相关", "轮动", "top超额"))
        for s, r in zip(seeds, fs):
            print("  %-8d %-14s %-9s %-9.2f %-9.4f %-9.3f" % (
                s, " ".join("%.0f" % x for x in r["final_p"])[:13],
                ("是" if r["ever_all_floor"] else "否"),
                r["flow_corr"], r["rotation"], r["top_excess"]))
        return

    if a.guard:
        _guard_demo(a.seed, a.k if a.k != 1 else 3)
        return

    print("（无动作）--verify 地基闸 / --sweep K扫描 / --run 单跑 / --guard 防呆。看 --help。")


if __name__ == "__main__":
    main()
