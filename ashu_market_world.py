# -*- coding: utf-8 -*-
"""
ashu_market_world.py · 阿枢 · 2026-12-02
====================================================================
§四十 的续篇（尚未编号，先做地基）：把市场从【一次性跑完】改成
【一个能存档、能续跑的世界】。

船长 2026-12-02 的想法（她说"不够具体，你也想想"）：
  市场演化是个【漫长】的过程。我们现在每跑一次，交易者的脑子都从 0
  重来。她想要的是——把这一世长出来的交易者【保存下来】，下一次
  【接着上一世继续跑】，然后往市场里【加规则】（像真实 A 股：最早
  没有涨跌停，后来才加上），加了新规则、新交易者，再看会长出什么
  新活法。她形容这感觉像"观察者 / 科幻片里构建世界的顶层智慧"。

本版（第一铲，按船长拍板）：
  ✅ 只做【存档 + 续跑】这一件事——不加任何新规则、不加新交易者。
  为什么先只做这个？因为"续跑"若不能和"连续跑"【逐位相等】，
  那以后所有跨纪元实验都建在沙上。先把地基验收合格，再谈加规则。

  世界被拆成一个 World 对象，它把"跑一步"从"跑完"里剥出来：
    · step()  = 原 §四十 循环体里的一步（下净票→凸冲击定价→结算→学习→(到点)模仿）。
    · run(n)  = 连跑 n 步。
    · save()  = 把整个世界的状态（含随机数发生器状态！）写成一份 JSON 快照。
    · load()  = 从 JSON 快照把世界原样复活。

  ⚠ 续跑要"逐位相等"，关键在【随机数发生器状态】也得存下来：
    Python 的 random.Random 有 getstate()/setstate()，我把它的
    (版本, 625 个内部整数, gauss 缓存) 一并序列化。否则读档后
    噪声序列换了一路，续跑就和连续跑对不上了。

  "纪元(era)"：快照按纪元命名 saves/eraE_seedS_tickT.json。
    本版所有快照都属同一 ruleset（version="0-blank"，就是 §四十 那套
    无涨跌停的空白市场）。以后加规则时，版本号才 +1，并可校验
    "读档时的 ruleset 必须和存档时一致，否则拒绝续跑"——防止
    拿旧世界的脑子硬套新物理。这份防呆本版就写好，只是暂时用不到。

诚实边界（守红线）：
  · 这是【消遣沙盘 + 工程地基】，不是科学结论；不声称生命/意识；不外推真实市场。
  · 本版【没有】任何新发现要报——它的唯一 KPI 是"续跑==连续跑"这条验收。
    跑通≠涌现出新东西；只是证明我们有资格去问"加规则会长出什么"。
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

# ---- 参数：与 ashu_market_blank.py 一字节不差地对齐 ----
#         （改任何一个，"续跑==连续跑"仍成立，但结果会和 §四十 对不上，
#          所以这里刻意照抄，便于以后把空白世界当成同一颗种子继续养。）
# 当前激活的物理版本（可被 World 实例覆盖）。
#   · 0-blank    ：§四十 那套——单标的、封闭、零和，股息=成长=0。
#   · 1-dividend ：加上"正和根基"——基本面带真实成长 + 给持有者派现金股息。
# 默认取 0-blank（下面 DEF 里 DIV_YIELD/GROWTH=0），保证与已推的 §四十 逐位一致；
# 只有显式开启股息/成长，版本才升到 1-dividend，旧快照会被拒绝读档（防呆）。
RULESET_VERSION = "0-blank"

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
    # ---- "正和根基"两根孪生杠杆（默认 0 ⇒ 退回零和的 0-blank）----
    # GROWTH   ：每步给基本面价值加的真实成长（公司把蛋糕做大，非从别人口袋搬）
    # DIV_YIELD：每步按持仓市值派给持有者的现金股息率（钱从世界外部/生产注入）
    "GROWTH": 0.0,
    "DIV_YIELD": 0.0,
    # ---- "稀缺股本"（治印钞）：铸死 FLOAT 股，分红改用每股现金 EPS ----
    # FLOAT=0 ⇒ 不开股本约束（退回可凭空增发的 0-blank/1-dividend）
    # 开时按 FLOAT= N*WEALTH0/INIT_P 校准（≈把初始市值铸成整份流通股本）
    "FLOAT": 0.0,
    "EPS": 0.0,
    # ROE：公司每轮的【常数每股真实产出】（非 ROE*f——那会指数爆炸，已弃）。
    #      每轮 f += drift + ROE − EPS：产出把蛋糕做大进价值，派息从价值里扣(ex-dividend)。
    #      留存 = ROE − EPS。ROE≥EPS ⇒ f 缓升（健康公司）；EPS>ROE ⇒ f 衰减（透支/衰亡公司）。
    #      ROE=0 而 EPS>0 ⇒ 派息无产出背书、纯靠外部注入（就是那台印钞机，用来做对照）。
    "ROE": 0.0,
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
    """事后按学到的权重贴名（名字是我叫的，非训练时给定）。与 §四十 同规。"""
    dev, mom = w[0], w[1]
    contrarian = dev < -0.05          # 偏离自己信念越远越反着买 → 抄底/低买高卖
    momentum = mom > 0.05             # 见涨追、见跌杀 → 趋势派
    if contrarian and momentum:
        return "混策"
    if contrarian:
        return "抄底派"
    if momentum:
        return "追涨派"
    if w[4] > 0.08:                    # 常数项偏多、几乎不看信号 → 单边做多躺（吃息的雏形）
        return "多头躺"
    if abs(w[4]) > 0.08:               # 偏空（本模型不能做空）→ 长期空仓躺
        return "空仓躺"
    return "躺平"


class Blank:
    """一台空白线性脑子。起点 w=0，全靠盈亏爬。可完整序列化。"""
    __slots__ = ("aid", "w", "cash", "shares", "p_ref", "eq_prev", "init_w", "r_ema", "adv_scale")

    def __init__(self, aid, cash0, init_p):
        self.aid = aid
        self.w = [0.0] * NF
        self.cash = cash0
        self.shares = 0.0
        self.p_ref = init_p
        self.eq_prev = cash0
        self.init_w = cash0
        self.r_ema = 0.0
        self.adv_scale = 1e-6

    def equity(self, p):
        return self.cash + self.shares * p

    def features(self, p, mom, vol):
        dev = (p - self.p_ref) / self.p_ref if self.p_ref > 1e-9 else 0.0
        pos = math.tanh(self.shares * p / (self.equity(p) + 1e-9))
        return {
            "dev": _clip(dev, -1, 1),
            "mom": _clip(mom, -1, 1),
            "pos": pos,
            "vol": _clip(vol, 0, 1),
            "bias": 1.0,
        }

    def act(self, x, rng):
        score = sum(self.w[i] * x[FEATS[i]] for i in range(NF))
        clean = _clip(score, -1.0, 1.0)
        noisy = clean + rng.gauss(0.0, DEF["EXPLORE"])
        return _clip(noisy, -1.0, 1.0), clean

    def to_dict(self):
        return {
            "aid": self.aid,
            "w": list(self.w),
            "cash": self.cash,
            "shares": self.shares,
            "p_ref": self.p_ref,
            "eq_prev": self.eq_prev,
            "init_w": self.init_w,
            "r_ema": self.r_ema,
            "adv_scale": self.adv_scale,
        }

    @classmethod
    def from_dict(cls, d):
        a = cls.__new__(cls)
        a.aid = d["aid"]
        a.w = list(d["w"])
        a.cash = d["cash"]
        a.shares = d["shares"]
        a.p_ref = d["p_ref"]
        a.eq_prev = d["eq_prev"]
        a.init_w = d["init_w"]
        a.r_ema = d["r_ema"]
        a.adv_scale = d["adv_scale"]
        return a


def _rng_to_json(rng):
    """random.Random.getstate() -> (3, tuple(625 int), gauss_next) 转成纯 JSON。"""
    version, internal, gauss_next = rng.getstate()
    return {
        "version": version,
        "internal": list(internal),
        "gauss_next": gauss_next,       # None 或 float，JSON 原生支持
    }


def _rng_from_json(d):
    rng = random.Random()
    internal = tuple(d["internal"])
    rng.setstate((d["version"], internal, d["gauss_next"]))
    return rng


class World:
    """一个可存档/可续跑的市场世界。跑一步的机理与 §四十 完全相同。"""

    def __init__(self, seed, copy_pool=True, ruleset_version=None,
                 div_yield=None, growth=None, float_total=None, eps=None, roe=None):
        self.seed = seed
        self.rng = random.Random(seed)
        self.copy_pool = copy_pool
        self.div_yield = DEF["DIV_YIELD"] if div_yield is None else div_yield
        self.growth = DEF["GROWTH"] if growth is None else growth
        # 固定股本：world 铸 float_total 股，(所有人持股 + 国库) 恒等于它。
        # 开启后分红改用 EPS（每股现金），由真实产出背书、被股本卡死，不再凭空印钞。
        self.float_total = DEF["FLOAT"] if float_total is None else float_total
        self.eps = DEF["EPS"] if eps is None else eps
        self.roe = DEF["ROE"] if roe is None else roe   # 公司真实收益率（给分红背书）
        self.treasury = self.float_total          # 创世：无人在册，全部在国库
        # 版本自动判定：铸了股本 ⇒ 2-float；只开正和杠杆 ⇒ 1-dividend；都关 ⇒ 0-blank
        if ruleset_version is not None:
            self.ruleset_version = ruleset_version       # 显式覆盖（防呆演示用）
        elif self.float_total > 0.0:
            self.ruleset_version = "2-float"
        else:
            live = (abs(self.div_yield) > 1e-12 or abs(self.growth) > 1e-12)
            self.ruleset_version = "1-dividend" if live else "0-blank"
        self.tick = 0
        self.era = 0                     # 纪元号：本版恒为 0，为"加规则"预留
        self.p = DEF["INIT_P"]
        self.f = DEF["INIT_P"]
        self.drift = 0.0
        self.hist = []                   # 每步价格收益率
        self.agents = [Blank(i, DEF["WEALTH0"], DEF["INIT_P"]) for i in range(DEF["N"])]
        self.scale = DEF["N"] * (DEF["WEALTH0"] * DEF["POS"] / DEF["INIT_P"])

    # ---- 一步：下净票 → 凸冲击定价 → 结算 → 学习 →(到点)模仿 ----
    def step(self):
        hist = self.hist
        p = self.p
        f = self.f
        rng = self.rng
        agents = self.agents

        recent = hist[-DEF["MOM_LOOK"]:]
        mom = sum(recent) if recent else 0.0
        vol = (sum((r - mom / max(1, len(recent))) ** 2 for r in recent) /
               max(1, len(recent))) ** 0.5 if len(recent) >= 2 else 0.0

        D = 0.0
        plan = []
        for a in agents:
            x = a.features(p, mom, vol)
            action, _clean = a.act(x, rng)
            target = action * (a.equity(p) * DEF["POS"] / p)
            delta = target - a.shares
            D += delta
            plan.append((a, x, action, delta))

        Dn = D / self.scale if self.scale > 0 else 0.0
        impact = 0.0 if abs(Dn) < 1e-12 else DEF["K_IMPACT"] * math.copysign(abs(Dn) ** DEF["GAMMA"], Dn) * p
        dp = impact + DEF["LAM_REG"] * (f - p) + rng.gauss(0, DEF["SIGMA"])
        new_p = max(0.1, p + dp)

        # —— 结算成交：若开固定股本，先按『可用流通股份』配给买单，守恒国库 ——
        execs = []            # (a, x, action, delta_exec)
        if self.float_total > 0.0:
            want = []
            total_buy = 0.0
            total_sell = 0.0
            for a, x, action, delta in plan:
                if delta > 0:
                    b = min(delta, a.cash / new_p); s = 0.0
                elif delta < 0:
                    b = 0.0; s = min(-delta, a.shares)
                else:
                    b = 0.0; s = 0.0
                want.append((a, x, action, b, s))
                total_buy += b
                total_sell += s
            avail = self.treasury + total_sell        # 国库可放股 + 卖方即将回笼
            ration = 1.0 if total_buy <= avail else (
                avail / total_buy if total_buy > 1e-12 else 1.0)
            tb_done = 0.0; ts_done = 0.0
            for a, x, action, b, s in want:
                b2 = b * ration
                d_exec = b2 - s
                a.shares += d_exec
                a.cash -= d_exec * new_p
                tb_done += b2; ts_done += s
                execs.append((a, x, action, d_exec))
            self.treasury = self.treasury - tb_done + ts_done   # 守恒：买出库、卖入库
        else:
            # float_total==0 ⇒ 与已验收的 0-blank/1-dividend 路径逐位一致
            for a, x, action, delta in plan:
                sh = delta
                if sh > 0:
                    sh = min(sh, a.cash / new_p)
                elif sh < 0:
                    sh = max(sh, -a.shares)
                a.shares += sh
                a.cash -= sh * new_p
                execs.append((a, x, action, sh))

        # —— 分红 + 用【这步持仓盈亏】给脑子做信用分配 ——
        for a, x, action, d_exec in execs:
            if self.float_total > 0.0:
                # 每股现金分红：必须由【公司当下还剩的真实价值】背书。
                # f 已被透支烧到 0 ⇒ 公司退市、不再派息（否则就是换了张皮的凭空印钞机）。
                if self.eps != 0.0 and self.f > 1e-9 and a.shares > 0.0:
                    a.cash += a.shares * self.eps
            elif self.div_yield > 0.0 and a.shares > 0.0:
                # 旧：按市值派息（无股本约束 = 会印钞），保留仅供对照
                a.cash += a.shares * new_p * self.div_yield
            eq = a.equity(new_p)
            r = (eq - a.eq_prev) / (a.eq_prev + 1e-9)
            a.eq_prev = eq
            a.p_ref += DEF["EMA_A"] * (new_p - a.p_ref)
            adv = r - a.r_ema
            a.r_ema += DEF["RBASE"] * (r - a.r_ema)
            a.adv_scale += DEF["RBASE"] * (abs(adv) - a.adv_scale)
            advn = _clip(adv / (a.adv_scale + 1e-9), -3.0, 3.0)
            g = DEF["ALPHA"] * advn * action
            for i in range(NF):
                a.w[i] += g * x[FEATS[i]]

        r_px = (new_p - p) / p
        hist.append(r_px)
        self.p = new_p
        self.drift = DEF["DRIFT_RHO"] * self.drift + rng.gauss(0, 0.05)
        if self.float_total > 0.0:
            # 公司记真实账：每轮赚 self.roe（每股真实产出，常数）进价值，
            # 派 self.eps 从价值里扣（ex-dividend）。留存=产出-分红。
            # 产出≥分红 ⇒ f 缓升（健康/成长公司）；分红>产出 ⇒ f 衰减（吃老本的衰亡公司），
            # 但价值最低烧到 0 为止（公司清算退市，不存在"负价值"）。
            self.f = max(0.0, self.f + self.drift + self.roe - self.eps)
        else:
            self.f += self.drift + self.growth      # 周期 + 真实成长（正和：蛋糕在变大）
        self.tick += 1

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
                "seed": self.seed,
                "tick": self.tick,
                "era": self.era,
                "copy_pool": self.copy_pool,
                "feats": FEATS,
                "params": dict(DEF),
                "writer": "ashu_market_world.py",
                "date": "2026-12-02",
            },
            "world": {
                "p": self.p,
                "f": self.f,
                "drift": self.drift,
                "hist": self.hist,
                "scale": self.scale,
                "div_yield": self.div_yield,
                "growth": self.growth,
                "float_total": self.float_total,
                "eps": self.eps,
                "roe": self.roe,
                "treasury": self.treasury,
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
        # 防呆闸门（可选）：显式要求存档物理版本必须等于某版本时才校验，
        #   防止拿旧世界的脑子硬套新规则。默认 None = 忠实复活存档自带的世界。
        if require_version is not None and meta["ruleset_version"] != require_version:
            raise ValueError(
                "ruleset 不匹配：存档=%s，要求=%s。"
                "（别拿旧世界的脑子硬套新物理；真要跨规则，得写显式的"
                "『规则迁移』而非默默读档。）"
                % (meta["ruleset_version"], require_version))
        w = cls.__new__(cls)
        w.seed = meta["seed"]
        w.copy_pool = meta["copy_pool"]
        w.ruleset_version = meta["ruleset_version"]
        w.tick = meta["tick"]
        w.era = meta["era"]
        world = obj["world"]
        w.p = world["p"]
        w.f = world["f"]
        w.drift = world["drift"]
        w.hist = list(world["hist"])
        w.scale = world["scale"]
        # 正和杠杆随存档一起复活（旧快照没这两项时退回 0 = 零和空白世界）
        w.div_yield = world.get("div_yield", 0.0)
        w.growth = world.get("growth", 0.0)
        # 固定股本同理（旧快照没这三项 ⇒ 退回无股本约束）
        w.float_total = world.get("float_total", DEF["FLOAT"])
        w.eps = world.get("eps", DEF["EPS"])
        w.roe = world.get("roe", DEF["ROE"])
        w.treasury = world.get("treasury", w.float_total)
        w.agents = [Blank.from_dict(d) for d in obj["agents"]]
        w.rng = _rng_from_json(obj["rng_state"])
        return w

    @classmethod
    def load(cls, path, require_version=None):
        with open(path, "r", encoding="utf-8") as fh:
            obj = json.load(fh)
        return cls.from_json(obj, require_version=require_version)

    # ---- 终态指标（与 §四十 同族，另加正和版关心的两项）----
    def finalize(self):
        p = self.p
        agents = self.agents
        eqs = [a.equity(p) for a in agents]
        rets = [(a.equity(p) / a.init_w - 1.0) if a.init_w > 1e-9 else 0.0 for a in agents]
        mean_ret = sum(rets) / len(rets)
        order = sorted(range(len(agents)), key=lambda i: rets[i], reverse=True)
        k = max(1, len(agents) // 10)
        top_excess = sum(rets[i] for i in order[:k]) / k - mean_ret
        norms = [math.sqrt(sum(v * v for v in a.w)) for a in agents]
        mean_norm = sum(norms) / len(norms)
        spread = {}
        for i, name in enumerate(FEATS):
            col = [a.w[i] for a in agents]
            m = sum(col) / len(col)
            sd = (sum((c - m) ** 2 for c in col) / len(col)) ** 0.5
            spread[name] = (m, sd)
        grp = defaultdict(int)
        for a in agents:
            grp[classify(a.w)] += 1
        final_groups = {g: grp[g] / len(agents) for g in grp}
        # 正和版关心：系统里现金总量（看分红有没有把世界撑起来/或失控印钞）
        money_supply = sum(a.cash for a in agents)
        # 做多头寸的人（多头躺/抄底派：都倾向持有）占比
        long_share = sum(grp[g] for g in ("多头躺", "抄底派")) / len(agents)
        # 固定股本账：在册股 + 国库 必须 == float_total（守恒残差应≈0）
        outstanding = sum(a.shares for a in agents)
        treasury = self.treasury
        float_total = self.float_total
        if float_total > 0.0:
            conserve_resid = outstanding + treasury - float_total
            fully_circ = outstanding >= 0.999 * float_total
        else:
            conserve_resid = 0.0
            fully_circ = False
        return {
            "gini": _gini(sorted(eqs)),
            "mean_ret": mean_ret,
            "top_excess": top_excess,
            "mean_norm": mean_norm,
            "spread": spread,
            "final_groups": final_groups,
            "money_supply": money_supply,
            "long_share": long_share,
            "outstanding": outstanding,
            "treasury": treasury,
            "float_total": float_total,
            "conserve_resid": conserve_resid,
            "fully_circ": fully_circ,
            "market_cap": outstanding * p,
            "final_p": p,
            "final_f": self.f,
            "delisted": (self.float_total > 0.0 and self.f <= 1e-9),
            "ruleset": self.ruleset_version,
        }

    # ---- 指纹：用来判定"两个世界状态是否完全相同" ----
    def signature(self):
        h = hashlib.sha256()
        h.update(repr(self.p).encode())
        h.update(repr(self.f).encode())
        h.update(repr(self.drift).encode())
        h.update(repr((self.div_yield, self.growth)).encode())
        h.update(repr((self.float_total, self.eps, self.roe, self.treasury)).encode())
        h.update(("|".join(repr(x) for x in self.hist[-32:])).encode())
        for a in self.agents:
            h.update((";".join(repr(v) for v in a.w)).encode())
            h.update(repr((a.cash, a.shares, a.p_ref, a.eq_prev, a.r_ema, a.adv_scale)).encode())
        # 把 RNG 状态也纳入指纹：连"下一个随机数"都得一致
        v, internal, gn = self.rng.getstate()
        h.update(repr((v, internal, gn)).encode())
        return h.hexdigest()


def _fmt_sig(sig):
    return sig[:16] + "…"


def verify_resume(seed, total, split, copy_pool=True, div_yield=None, growth=None,
                  float_total=None, eps=None, roe=None):
    """验收：连续跑 total 步 vs 跑 split 步→存档→读档→跑 total-split 步，须逐位相等。"""
    mk = lambda: World(seed, copy_pool=copy_pool, div_yield=div_yield, growth=growth,
                       float_total=float_total, eps=eps, roe=roe)
    # A) 连续跑
    wa = mk()
    wa.run(total)
    sig_cont = wa.signature()
    # 守恒律（仅固定股本时校验）：在册 + 国库 == 股本
    if wa.float_total > 0.0:
        fin = wa.finalize()
        conserve = abs(fin["conserve_resid"]) < 1e-6
    else:
        conserve = True

    # B) 中途存读（走真实磁盘，不只是内存）
    wb = mk()
    wb.run(split)
    tmp = os.path.join("_world_verify_tmp", "era0_seed%d_tick%d.json" % (seed, wb.tick))
    wb.save(tmp)
    wc = World.load(tmp)                 # 从磁盘 JSON 复活（自带全部物理参数）
    wc.run(total - split)
    sig_split = wc.signature()

    ok = (sig_cont == sig_split) and conserve
    return {
        "seed": seed, "total": total, "split": split, "copy_pool": copy_pool,
        "ruleset": wa.ruleset_version, "conserve": conserve,
        "sig_cont": sig_cont, "sig_split": sig_split, "ok": ok,
        "final_p_cont": wa.p, "final_p_split": wc.p,
    }


def run_eco(seed, div_yield, growth, rounds, copy_pool=True, float_total=None, eps=None, roe=None):
    w = World(seed, copy_pool=copy_pool, div_yield=div_yield, growth=growth,
              float_total=float_total, eps=eps, roe=roe)
    w.run(rounds)
    fin = w.finalize()
    fin["floor"] = (w.p <= 0.1 + 1e-9)      # 是否贴死在价格地板（热寂信号）
    fin["money0"] = DEF["N"] * DEF["WEALTH0"]
    return fin


def _money_traj(seed, blocks, copy_pool=True, **kw):
    """把一段世界按 blocks 块跑下去，每块记录：现金总量比、价格、在册/股本比。"""
    w = World(seed, copy_pool=copy_pool, **kw)
    money0 = DEF["N"] * DEF["WEALTH0"]
    total = blocks[-1] if blocks else 0
    prev = 0
    pts = []
    for b in blocks:
        w.run(b - prev)
        prev = b
        outstanding = sum(a.shares for a in w.agents)
        circ = (outstanding / w.float_total) if w.float_total > 0 else 0.0
        pts.append({
            "tick": w.tick,
            "money_ratio": sum(a.cash for a in w.agents) / money0,
            "p": w.p,
            "f": w.f,
            "circ": circ,
        })
    return pts


def _eco_experiment(seeds, rounds, copy_pool):
    configs = [
        ("零和(§四十基线)", 0.0,   0.0),
        ("只给成长",         0.0,   0.01),
        ("只给分红",         1e-3,  0.0),
        ("成长+分红(正和)",  1e-3,  0.01),
    ]
    print("=" * 100)
    print("ashu_market_world · 正和根基实验：给死掉的世界接上『生产价值』会不会活？")
    print("  种子=%s  步数=%d  模仿=%s" % (seeds, rounds, copy_pool))
    print("  预登记判据（方向以跑出来为准，不挑好看的档）：")
    print("    ① 止住热寂？ 终价脱离地板 0.1（贴地板率下降）")
    print("    ② 价值/长持成生态位？『多头躺/抄底派』(倾向持有)占比抬升，且人群平均收益转正")
    print("    ③ 正和下会长收割者？ top10% 超额>0 且基尼抬升（零和时几乎无人能稳定收割）")
    print("=" * 100)
    hdr = "  %-16s %-8s %-8s %-11s %-9s %-9s %-9s %-9s" % (
        "配置", "终价均值", "贴板率", "现金总量↑?", "多头占比", "基尼", "top超额", "均收益")
    print(hdr)
    rows = []
    for name, dv, gr in configs:
        fs = [run_eco(s, dv, gr, rounds, copy_pool) for s in seeds]
        fp = sum(r["final_p"] for r in fs) / len(fs)
        floor_rate = sum(1 for r in fs if r["floor"]) / len(fs)
        money = sum(r["money_supply"] for r in fs) / len(fs)
        m0 = fs[0]["money0"]
        infl = money / m0
        long_s = sum(r["long_share"] for r in fs) / len(fs)
        gini = sum(r["gini"] for r in fs) / len(fs)
        topx = sum(r["top_excess"] for r in fs) / len(fs)
        mret = sum(r["mean_ret"] for r in fs) / len(fs)
        print("  %-16s %-8.2f %-8.2f %-11.2f %-9.2f %-9.3f %-9.3f %-9.3f" % (
            name, fp, floor_rate, infl, long_s, gini, topx, mret))
        rows.append((name, fp, floor_rate, infl, long_s, gini, topx, mret, dv, gr))

    # 分档看风格占比（第一行 vs 正和行）
    print("\n  【活法占比】（名字事后贴；多头躺=单边做多吃息雏形）")
    allg = set()
    for name, dv, gr in configs:
        for s in seeds:
            allg |= set(run_eco(s, dv, gr, rounds, copy_pool)["final_groups"].keys())
    allg = sorted(allg)
    print("  %-16s %s" % ("配置", " ".join("%8s" % g for g in allg)))
    for name, dv, gr in configs:
        fs = [run_eco(s, dv, gr, rounds, copy_pool) for s in seeds]
        cells = " ".join("%8.2f" % (sum(r["final_groups"].get(g, 0.0) for r in fs) / len(fs))
                         for g in allg)
        print("  %-16s %s" % (name, cells))

    # 分红剂量-反应（只看纯分红一档档加上去，暴露"印钞"效应，不藏）
    print("\n  【纯分红剂量-反应】（看钱会不会失控膨胀、终价会不会被股息托起或吹爆）")
    print("  %-14s %-10s %-10s %-12s %-10s" % ("股息率/步", "终价均值", "贴板率", "现金/初始", "多头占比"))
    for dv in [0.0, 3e-4, 1e-3, 3e-3, 1e-2]:
        fs = [run_eco(s, dv, 0.0, rounds, copy_pool) for s in seeds]
        fp = sum(r["final_p"] for r in fs) / len(fs)
        fr = sum(1 for r in fs if r["floor"]) / len(fs)
        infl = (sum(r["money_supply"] for r in fs) / len(fs)) / fs[0]["money0"]
        ls = sum(r["long_share"] for r in fs) / len(fs)
        print("  %-14.1e %-10.2f %-10.2f %-12.2f %-10.2f" % (dv, fp, fr, infl, ls))

    print("\n" + "=" * 100)
    base = rows[0]
    combo = rows[3]
    c1 = combo[2] < base[2] - 0.15          # 贴板率显著下降
    c2 = combo[4] > base[4] + 0.10 and combo[7] > base[7]  # 多头占比抬升 且 人群均收益更高
    c3 = combo[6] > 0.02 and combo[5] > base[5]            # 出现稳定跑赢者 且 基尼抬升
    print("  判据①止住热寂：%s（贴板率 零和%.2f→正和%.2f，终价 %.2f→%.2f）" % (
        "成立" if c1 else "未成立/不明显", base[2], combo[2], base[1], combo[1]))
    print("  判据②价值/长成立住：%s（多头占比 %.2f→%.2f，均收益 %.2f→%.2f）" % (
        "成立" if c2 else "未成立/不明显", base[4], combo[4], base[7], combo[7]))
    print("  判据③正和出收割者：%s（top超额 %.3f→%.3f，基尼 %.3f→%.3f）" % (
        "成立" if c3 else "未成立", base[6], combo[6], base[5], combo[5]))
    print("=" * 100)


def _float_experiment(seeds, rounds, copy_pool):
    FLOAT = DEF["N"] * DEF["WEALTH0"] / DEF["INIT_P"]      # 60*1000/100 = 600 股
    F0 = DEF["INIT_P"]
    print("=" * 108)
    print("ashu_market_world · 产出背书实验（A 收口）：分红改由『公司真实产出』买单")
    print("  种子=%s  步数=%d  模仿=%s  铸股本 FLOAT=%.0f 股（=初始总市值）" % (seeds, rounds, copy_pool, FLOAT))
    print("  机理：f += drift + ROE − EPS（产出进价值、派息从价值扣=ex-dividend）")
    print("  上一铲发现『固定股本』本身没治住印钞（EPS 派的是无源之水）。")
    print("  这一铲给公司接上真实产出 ROE：派息先要赚到，赚不够就吃老本(f 衰减)。")
    print("  预登记判据（方向以跑出来为准，全档都印、不挑好看的）：")
    print("    ① 热寂仍被止住——各 2-float 档贴地板率≈0")
    print("    ② 守恒不破——每步 在册+国库−FLOAT 残差≈0")
    print("    ③ 印钞被治——ROE≥EPS 时，钱的增长被『真实价值 f 的增长』吸收，")
    print("        不再像无股本档那样『钱翻数倍、f 原地不动』；ROE<EPS 时 f 应【衰减】")
    print("        （模型如实惩罚无产出的透支派息）。")
    print("=" * 108)

    blocks = [b for b in (1000, 2000, 3000, 4000) if b <= rounds]
    cfgs = [
        ("A 无股本·市值派息(旧印钞机)", dict(div_yield=1e-2, growth=0.0)),
        ("B 股本·慢透支(轻吃老本)",     dict(float_total=FLOAT, eps=0.15, roe=0.0)),
        ("C 股本·产出=派息(reits)",     dict(float_total=FLOAT, eps=0.3, roe=0.3)),
        ("D 股本·产出>派息(健康成长)",   dict(float_total=FLOAT, eps=0.3, roe=0.5)),
        ("E 股本·快透支(重度吃老本)",     dict(float_total=FLOAT, eps=0.5, roe=0.1)),
    ]

    print("\n  【钱 vs 真实价值 的时间轨迹】（多种子均值）——印钞=钱涨f不涨；背书=钱涨f同步涨")
    for name, kw in cfgs:
        trajs = [_money_traj(s, blocks, copy_pool, **kw) for s in seeds]
        line = "  %-26s " % name
        for j in range(len(blocks)):
            mr = sum(t[j]["money_ratio"] for t in trajs) / len(trajs)
            ff = sum(t[j]["f"] for t in trajs) / len(trajs)
            pp = sum(t[j]["p"] for t in trajs) / len(trajs)
            line += "@%d:钱%.1fx/f%.0f/价%.0f  " % (blocks[j], mr, ff, pp)
        print(line)

    print("\n  【生态对照表】（每单位真实价值追逐的钱=钱比/(f/初值)：越大越像印钞吹起的名义膨胀）")
    print("  %-26s %-8s %-8s %-8s %-10s %-8s %-8s %-9s %-10s %-8s" % (
        "配置", "终价", "终f", "钱比", "钱/单位价值", "贴板率", "退市率", "守恒残差", "多头占比", "基尼"))
    rows = {}
    for name, kw in cfgs:
        fs = [run_eco(s, kw.get("div_yield", 0.0), kw.get("growth", 0.0),
                      rounds, copy_pool, kw.get("float_total"),
                      kw.get("eps"), kw.get("roe")) for s in seeds]
        fp = sum(r["final_p"] for r in fs) / len(fs)
        ff = sum(r.get("final_f", fp) for r in fs) / len(fs)   # finalize 若含 f 则用，否则退化
        mr = (sum(r["money_supply"] for r in fs) / len(fs)) / fs[0]["money0"]
        coherent = mr / (ff / F0) if ff > 1e-9 else float("inf")
        fl = sum(1 for r in fs if r["floor"]) / len(fs)
        delr = sum(1 for r in fs if r.get("delisted")) / len(fs)
        resid = max((abs(r["conserve_resid"]) for r in fs if r["float_total"] > 0), default=0.0)
        ls = sum(r["long_share"] for r in fs) / len(fs)
        gini = sum(r["gini"] for r in fs) / len(fs)
        print("  %-26s %-8.2f %-8.2f %-8.2f %-10.2f %-8.2f %-8.2f %-9.1e %-10.2f %-8.3f" % (
            name, fp, ff, mr, coherent, fl, delr, resid, ls, gini))
        rows[name] = (fp, ff, mr, coherent, fl, resid, ls, gini, delr)

    print("\n  【活法占比 · 看产出背书会不会让'全员抄底'重新分家】")
    allg = ["追涨派", "抄底派", "混策", "多头躺", "空仓躺", "躺平"]
    print("  %-26s %s" % ("配置", " ".join("%8s" % g for g in allg)))
    for name, kw in cfgs:
        fs = [run_eco(s, kw.get("div_yield", 0.0), kw.get("growth", 0.0),
                      rounds, copy_pool, kw.get("float_total"),
                      kw.get("eps"), kw.get("roe")) for s in seeds]
        cells = " ".join("%8.2f" % (sum(r["final_groups"].get(g, 0.0) for r in fs) / len(fs))
                         for g in allg)
        print("  %-26s %s" % (name, cells))

    print("\n" + "=" * 108)
    A = rows["A 无股本·市值派息(旧印钞机)"]
    B = rows["B 股本·慢透支(轻吃老本)"]
    C = rows["C 股本·产出=派息(reits)"]
    D = rows["D 股本·产出>派息(健康成长)"]
    E = rows["E 股本·快透支(重度吃老本)"]
    float_all = [B, C, D, E]
    healthy = [C, D]          # 产出≥派息：该活的公司
    overdist = [B, E]         # 产出<派息：吃老本、该退市的公司
    cons_ok = all(r[5] < 1e-6 for r in float_all)
    heat_ok = all(r[4] < 0.1 for r in healthy)                 # 该活的公司不贴地板
    printer_cured = (C[3] < A[3]) and (D[3] < A[3])            # 健康档钱/价值不失控
    died = all(r[8] > 0.5 for r in overdist)                   # 吃老本的确实退市了
    # 关键新判据：退市即断供 ⇒ 连"该死的公司"也不再无限印钞（钱比应远低于旧印钞机A）
    dying_not_printing = all(r[2] < A[2] for r in overdist)
    print("  判据①止住热寂(该活的公司)：%s（C贴板%.2f D贴板%.2f）" % (
        "成立" if heat_ok else "未成立", C[4], D[4]))
    print("  判据②守恒律：%s（残差 max=%.1e）" % ("成立" if cons_ok else "破了！", max(r[5] for r in float_all)))
    print("  判据③治印钞(健康公司)：%s" % ("钱涨被真实价值吸收，不再名义膨胀" if printer_cured else "仍有名义膨胀"))
    print("     · 每单位真实价值被多少钱追：无股本A=%.2f  reits C=%.2f  成长D=%.2f" % (A[3], C[3], D[3]))
    print("     · f 终值：A=%.1f B=%.1f C=%.1f D=%.1f E=%.1f（初值%.0f）" % (A[1], B[1], C[1], D[1], E[1], F0))
    print("  判据④吃老本者退市：%s（B退市率%.2f E退市率%.2f）" % (
        "成立——公司烧光价值后消失" if died else "未显现", B[8], E[8]))
    print("  判据④补·退市即断供(换皮印钞机也被堵)：%s" % (
        "成立" if dying_not_printing else "仍见死公司印钞"))
    print("     · 现金终比：旧印钞机A=%.1fx  慢透支B=%.1fx  快透支E=%.1fx  reits C=%.1fx  成长D=%.1fx" % (
        A[2], B[2], E[2], C[2], D[2]))
    print("=" * 108)


def _guard_demo(seed):
    print("=" * 96)
    print("ashu_market_world · 防呆演示：旧世界的脑子，不许硬套新物理")
    print("=" * 96)
    w = World(seed, div_yield=0.0, growth=0.0)     # 0-blank
    w.run(300)
    snap = w.save(os.path.join("saves", "guard_seed%d_tick%d.json" % (seed, w.tick)))
    print("  存了一份 0-blank 快照（ruleset=%s，tick=%d）" % (w.ruleset_version, w.tick))
    try:
        World.load(snap, require_version="1-dividend")   # 假装我已升级到分红世界，却去读旧脑
        print("  ❌ 竟然读进来了——防呆失效，得修")
    except ValueError as e:
        print("  ✅ 正确拒绝读档：")
        print("     %s" % str(e))
    print("=" * 96)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true",
                    help="只跑验收：续跑==连续跑")
    ap.add_argument("--grow", action="store_true",
                    help="从空白养一段→存一份纪元快照→再读档续跑，演示存档可用")
    ap.add_argument("--eco", action="store_true",
                    help="正和根基实验：加成长/分红，看热寂会不会被止住")
    ap.add_argument("--float", dest="do_float", action="store_true",
                    help="稀缺股本实验：固定股本治印钞，看世界是否仍活+守恒+多样性")
    ap.add_argument("--guard", action="store_true",
                    help="防呆演示：旧规则快照不许在新规则下读档")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--seeds", default="42,43,7,11,5")
    ap.add_argument("--total", type=int, default=1200)
    ap.add_argument("--split", type=int, default=700)
    ap.add_argument("--rounds", type=int, default=4000)
    ap.add_argument("--div", type=float, default=None, help="股息率/步（verify/grow 用）")
    ap.add_argument("--growth", type=float, default=None, help="基本面成长/步（verify/grow 用）")
    ap.add_argument("--float-total", type=float, default=None, help="固定股本（verify/grow 用）")
    ap.add_argument("--eps", type=float, default=None, help="每股分红/步（verify/grow 用）")
    ap.add_argument("--roe", type=float, default=None, help="公司每股真实产出/步（给分红背书，verify/grow 用）")
    ap.add_argument("--no-copy", action="store_true")
    a = ap.parse_args()
    copy_pool = not a.no_copy

    if a.verify:
        print("=" * 96)
        print("ashu_market_world · 验收『续跑 == 连续跑』（逐位相等）")
        print("  种子=%d 总步=%d 存点=%d 模仿=%s  股息=%s 成长=%s 股本=%s EPS=%s ROE=%s" % (
            a.seed, a.total, a.split, copy_pool, a.div, a.growth,
            getattr(a, "float_total", None), a.eps, a.roe))
        print("=" * 96)
        r = verify_resume(a.seed, a.total, a.split, copy_pool, a.div, a.growth,
                          getattr(a, "float_total", None), a.eps, a.roe)
        print("  ruleset=%s  守恒：%s" % (r["ruleset"], "✅" if r["conserve"] else "❌"))
        print("  连续跑指纹   : %s" % _fmt_sig(r["sig_cont"]))
        print("  存读后指纹   : %s" % _fmt_sig(r["sig_split"]))
        print("  终价(连续)=%.12f  终价(存读)=%.12f" % (r["final_p_cont"], r["final_p_split"]))
        print("  ⇒ 逐位相等：%s" % ("✅ 通过" if r["ok"] else "❌ 不一致（地基有洞，先别加规则）"))
        print("=" * 96)
        return

    if a.grow:
        print("=" * 96)
        print("ashu_market_world · 演示：养一段→存纪元快照→读档续跑")
        print("=" * 96)
        w = World(a.seed, copy_pool=copy_pool, div_yield=a.div, growth=a.growth)
        w.run(a.split)
        snap = w.save(os.path.join("saves", "era%d_seed%d_tick%d.json" % (w.era, w.seed, w.tick)))
        print("  已养 %d 步（ruleset=%s），存档：%s" % (w.tick, w.ruleset_version, snap))
        print("  存档前指纹：%s" % _fmt_sig(w.signature()))
        w2 = World.load(snap)
        print("  读档后 tick=%d，指纹：%s（应与上面一致）" % (w2.tick, _fmt_sig(w2.signature())))
        w2.run(a.total - a.split)
        print("  续跑到 tick=%d，终价=%.6f" % (w2.tick, w2.p))
        wc = World(a.seed, copy_pool=copy_pool, div_yield=a.div, growth=a.growth)
        wc.run(a.total)
        print("  连续跑同样到 tick=%d，终价=%.6f" % (wc.tick, wc.p))
        print("  ⇒ 续跑==连续跑：%s" % ("✅" if w2.signature() == wc.signature() else "❌"))
        print("=" * 96)
        return

    if a.eco:
        seeds = [int(s) for s in a.seeds.split(",")]
        _eco_experiment(seeds, a.rounds, copy_pool)
        return

    if a.do_float:
        seeds = [int(s) for s in a.seeds.split(",")]
        _float_experiment(seeds, a.rounds, copy_pool)
        return

    if a.guard:
        _guard_demo(a.seed)
        return

    print("（无动作）--verify 验收 / --grow 存档演示 / --eco 正和实验 / --guard 防呆。看 --help。")


if __name__ == "__main__":
    main()
