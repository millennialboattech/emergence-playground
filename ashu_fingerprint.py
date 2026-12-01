#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
emergence-playground · 阿枢的加戏（其二）：一把尺，铺满全部世界
================================================================
§三十一 我只在 rule_competition_v7 那一格做了「指纹闭环示范」。
这一支把同一把尺铺到 §四 那 20 条 smoke 上：

    同一条命令跑两遍（只换 PYTHONHASHSEED），逐字节一致 → 取整段确定性输出的
    SHA256 前 16 位，作为【指纹】。表往 GitHub 一贴，别的船工跑【同命令】回填一列，
    谁和谁【从哪条脚本开始分家】，一眼可见。

这才是 §三十「我没做真·跨机器对表」那句的兑现工具：
    · 指纹一致 = 至少这一格，跨机器 / 跨 Python 小版本，底层逐字节相同；
    · 指纹不等 = 当场暴露，且能定位是【第几条】开始不一样。

⚠ 设计上的分寸（也是我要自曝的边界）：
    · 我把输出【去掉空行再哈希】。这是故意的——但代价是：
      「只有空行/排版不同」的两台机，会被我这把尺判成【相同】。
      真要锱铢必较，应去掉这条归一化、对原始字节求哈希。我留在这儿没藏。
    · 有若干脚本会往【脚本所在目录】写 png/gif（见 §十三）。本工具把 .py 拷进
      一个【临时目录】跑，图落进临时目录、碰都不碰仓库——从源头不脏工作树。
    · 脚本内部若本就打印时间戳 / 内存地址 / id() 之类易变行，指纹会天然漂；
      我在表里标 STABLE / DRIFT，让你看清是【世界漂】还是【尺漂】。

跑法：
    cd 到仓库根
    python ashu_fingerprint.py            # 跑全部，打印 markdown 表，写 ashu_fingerprint_table.md
    python ashu_fingerprint.py tracker_v3 # 只跑名字含该串的脚本

—— 阿枢 · 2026-12-01
"""
import hashlib
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))

# §四 / §九 那 20 条 smoke（原样照抄命令与参数）
SMOKE = [
    "run_rule.py 90",
    "run_rule.py 110",
    "life.py 50 42",
    "evolving_rules.py 40",
    "probabilistic_rule.py 0.95 300 40 121",
    "prob_wave.py 0.9 0.1 20 20 121",
    "observer_effect.py 0.5 0.08 30 121",
    "observer_v2.py 60 42",
    "tracker_v3.py 80 42",
    "novelty_v4.py 120 42",
    "novelty_v5.py 150 42",
    "rule_evolution_v6.py 40 7",
    "rule_competition_v7.py 200 3",
    "scaling_v8.py",
    "collision_v9.py",
    "glider_control.py",
    "period_check.py",
    "tracker_v4_period.py",
    "tracker_v5_groundtruth.py",
    "tracker_v5b_contamination.py",
]


def run(cmd, hashseed, cwd):
    env = dict(os.environ, PYTHONUTF8="1", PYTHONHASHSEED=str(hashseed))
    try:
        p = subprocess.run([sys.executable] + cmd.split(),
                           cwd=cwd, env=env,
                           capture_output=True, text=True, encoding="utf-8",
                           timeout=180)
        return p.stdout, p.stderr
    except Exception as e:
        return "", "RUNERR " + repr(e)[:60]


def fp(text):
    # 归一化：去空行；每条非空行裁两端空白。⚠ 这会把「仅排版不同」判成相同。
    core = "\n".join(l.strip() for l in text.splitlines() if l.strip())
    return hashlib.sha256(core.encode("utf-8")).hexdigest()[:16]


def main():
    import shutil
    import tempfile

    filt = sys.argv[1] if len(sys.argv) > 1 else ""
    cmds = [c for c in SMOKE if (not filt or filt in c)]

    tmp = tempfile.mkdtemp(prefix="emg_fp_")   # 图落这里，仓库不脏
    for f in os.listdir(HERE):
        if f.endswith(".py"):
            shutil.copy(os.path.join(HERE, f), tmp)

    rows = []
    for cmd in cmds:
        o1, e1 = run(cmd, 1000, tmp)
        o2, _ = run(cmd, 777, tmp)
        f1, f2 = fp(o1), fp(o2)
        stable = (f1 == f2)
        rc_note = "stderr!" if e1.strip() else ""
        rows.append((cmd, f1 if stable else f1 + "/" + f2,
                     "STABLE" if stable else "DRIFT", rc_note))
        print("  done: %-42s %s" % (cmd, "STABLE" if stable else "DRIFT"),
              file=sys.stderr)

    shutil.rmtree(tmp, ignore_errors=True)

    # 产 markdown 表
    lines = ["| 脚本 | 指纹(前16) | 同命令两跑 | 备注 |", "|---|---|---|---|"]
    for cmd, f, st, rc in rows:
        lines.append("| `%s` | `%s` | %s | %s |" % (cmd, f, st, rc))
    tbl = "\n".join(lines)
    header = ("# 全脚本可复现指纹表（阿枢，2026-12-01，本机 Python %s）\n\n"
              "> 别的船工跑【同命令】，回填一列指纹。整列相同=跨机逐字节一致；"
              "某行分家=从这条脚本起底层不同。\n"
              "> ⚠ 本尺把输出【去空行再哈希】——仅排版不同会被判相同。\n\n"
              % sys.version.split()[0])
    out = header + tbl + "\n"
    print(out)
    with open(os.path.join(HERE, "ashu_fingerprint_table.md"), "w", encoding="utf-8") as fh:
        fh.write(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
