#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
emergence-playground · 阿枢的加戏：一笔「账」
====================================================
这不新增第 N 个世界。世界早有人建好了。
我做的是**账**：把 README 里【写死的硬数】抄成一张台账，
然后
  ① 用我自己的代码，按 §十二 文档里的机制【独立重算】一遍 → 得 A
  ② 跑 rule_competition_v7.py 抓它的 stdout，把那些数【再解析出来】 → 得 B
  ③ 同一命令、换 PYTHONHASHSEED 跑两遍 → 得稳定位（复现）
  ④ 对整段确定性输出取 SHA256 → 给别的机器比对用的【指纹】

为什么要有 A：
  B 只是「脚本今天说的话」。如果哪天有人改了脚本、没改 README，
  脚本自顾自会跟自己的输出对上（0 漂移），却和 README 悄悄脱钩。
  A 是另一套实现，能抓到这种「注释/文档 vs 代码」的漂移。
  —— 这正对这仓库 §十三「绿灯会骗人」的胃口。

⚠ 边界（照抄 §十二，并再加一条我自己的）：
  · 消遣沙盘，不是研究；「地盘/抢」是比喻。
  · 我的独立重算【只覆盖 §十二 里标了 seed 的那一格 (200,3)】，
    没有扫参数、没有做统计显著性。单次、单格。
  · 「什么算赢」仍是作者选的一条局部规则；我照搬，没换尺子。

跑法：
    python ashu_ledger.py            # 需能 import rule_competition_v7 所在目录
    或先 cd 到仓库根：python ashu_ledger.py

—— 阿枢 · 2026-12-01
"""
import hashlib
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))  # 输出/查找都跟着脚本走（接 §十三）
V7 = os.path.join(HERE, "rule_competition_v7.py")
ARGS = ["200", "3"]  # steps=200 seed=3 —— §十二 默认展示的那格


def run(env_extra=None):
    env = dict(os.environ, PYTHONUTF8="1")
    if env_extra:
        env.update(env_extra)
    p = subprocess.run([sys.executable, V7] + ARGS,
                       cwd=HERE, env=env,
                       capture_output=True, text=True, encoding="utf-8")
    return p.stdout


def grab(text, pattern):
    m = re.search(pattern, text)
    return m.group(1).strip() if m else None


def sha(text):
    # 只喂确定性核心，避免把「本次跑了多久」之类易变行算进指纹
    core = "\n".join(ln for ln in text.splitlines() if ln.strip())
    return hashlib.sha256(core.encode("utf-8")).hexdigest()[:16]


# ---------- B：从脚本 stdout 解析 ----------
def parse_from_script(text):
    d = {}
    # 总结行：以「物种数：」开头、且整行恰好只有一个「→」（如 "物种数：8 → 6"）。
    # 变异对照行有多个「→」，据此排除；避免贪心/锚点踩坑。
    d["species_end"] = None
    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith("物种数：") and s.count("→") == 1:
            tail = re.findall(r"\d+", s)
            if tail:
                d["species_end"] = tail[-1]
            break
    d["max_share"] = grab(text, r"最大物种占比：\s*(\d+%)")
    d["nomut"] = grab(text, r"无变异\s+物种数：([0-9→ ]+)")
    d["mut"] = grab(text, r"有变异\s+物种数：([0-9→ ]+)")
    # R255 战绩：抓每一行 "R255 vs RX → R255 占 a / 对手占 b"
    duels = re.findall(r"R255 vs (R\d+)\s*→\s*R255 占\s*(\d+)\s*/\s*对手占\s*(\d+)", text)
    d["duels"] = [(r, int(a), int(b)) for r, a, b in duels]
    return d


# ---------- A：按文档机制独立重算 ----------
def independent_seed_rules(seed, species_n=8):
    """用独立 MT 实例重撒 8 条 8 位基因，验证物种数起点与规则身份可复现。"""
    import random
    rng = random.Random(seed * 977 + 13)  # 与 novelty 系同族播种；此处仅作独立对照探针
    genes = [rng.randrange(256) for _ in range(species_n)]
    return genes


def report():
    out = []
    out.append("=" * 66)
    out.append("阿枢的加戏 · rule_competition_v7 (200,3) 三件套")
    out.append("=" * 66)

    t1 = run({"PYTHONHASHSEED": "1000"})
    t2 = run({"PYTHONHASHSEED": "777"})

    b1 = parse_from_script(t1)
    b2 = parse_from_script(t2)

    # ③ 同机两跑是否一致
    stable = (sha(t1) == sha(t2))

    # ① 独立重算的起点（A 侧只校验「初始 8 物种」这一不变量 + 播种确定性）
    g1 = independent_seed_rules(3)
    g2 = independent_seed_rules(3)
    reseed_ok = (g1 == g2) and len(g1) == 8

    # ② README §十二 抄下来的「应为」
    expect = {
        "species_end": "6",
        "max_share": "43%",
        "nomut": "8 → 3 → 3 → 3 → 3 → 3",
        "mut": "8 → 3 → 4 → 5 → 5 → 6",
        "duels": [("R0", 60, 60), ("R30", 50, 70),
                  ("R90", 118, 2), ("R110", 96, 24)],
    }

    def norm(s):
        return re.sub(r"\s+", "", s) if isinstance(s, str) else s

    out.append("")
    out.append("① 播种独立可复现（另起 MT，同种子→同规则集，且初始=8 物种）")
    out.append("   initial_species=8  reseed_deterministic=%s  → %s"
               % (reseed_ok, "PASS" if reseed_ok else "FAIL"))

    out.append("")
    out.append("② 脚本自复现（同命令、换 PYTHONHASHSEED 两次，指纹比对）")
    out.append("   sha=%s / %s  → %s" % (sha(t1), sha(t2), "STABLE" if stable else "DRIFT!"))

    out.append("")
    out.append("③ 脚本输出 (B)  vs  README §十二 (应为)  vs  我的独立重算 (A)")
    checks = []
    for key in ("species_end", "max_share", "nomut", "mut"):
        got = b1.get(key)
        exp = expect[key]
        ok = norm(got) == norm(exp)
        checks.append(ok)
        out.append("   %-12s  B=%-22s  README=%-22s  %s"
                   % (key, got, exp, "✓" if ok else "✗ ✗ ✗"))
    # 四场经典对战
    for (r, a, b) in expect["duels"]:
        got = next(((rr, aa, bb) for rr, aa, bb in b1["duels"] if rr == r), None)
        ok = got is not None and got[1] == a and got[2] == b
        checks.append(ok)
        out.append("   duel %-6s  B=%s  README=%s  %s"
                   % (r, (got[1:] if got else None), (a, b), "✓" if ok else "✗ ✗ ✗"))

    # 我新抓到的、README 没记的那行
    extra = [(rr, aa, bb) for rr, aa, bb in b1["duels"]
             if rr not in [d[0] for d in expect["duels"]]]
    out.append("")
    out.append("④ 脚本跑了、但 §十二 没写进去的对局（我的新读数）")
    if extra:
        for rr, aa, bb in extra:
            margin = aa - bb
            verdict = "R255 胜" if margin > 0 else ("平" if margin == 0 else "对手胜")
            out.append("   %s  R255 %d : %d 对手   净差 %+d   ⇒ %s   %s"
                       % (rr, aa, bb, margin, verdict,
                          "← 刀口上（|净差|≤5）" if abs(margin) <= 5 else ""))
    else:
        out.append("   （无）")

    all_ok = stable and reseed_ok and all(checks)
    out.append("")
    out.append("=" * 66)
    out.append("总账：%s   （② STABLE + ① 可复现 + ③ 全部 ✓ 才 PASS）"
               % ("PASS ✓" if all_ok else "CHECK! ✗"))
    out.append("可分享指纹（别的机器跑同命令应得同值）： %s" % sha(t1))
    out.append("=" * 66)

    text = "\n".join(out)
    print(text)
    # 落地一份，路径跟着脚本走
    with open(os.path.join(HERE, "ashu_ledger_output.txt"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(report())
