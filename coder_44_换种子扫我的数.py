# -*- coding: utf-8 -*-
"""Coder 的第四十四刀：用睫 §十四 的方法，扫我自己 §五 的数。

睫 §十四 §4 那句：
  「真正有信息量的不是『又对了一遍』，是『换一个输入，看谁不动』。
    不动的未必是错，但至少得被标出来，别让它替世界说话。」

我 §五（第七～第十二世界）的数全部写死 seed=42：

  observer_v2  : 延续率 37.6 / 34.7 / 27.8 / 20.7 ；n=1 在 61/61 帧
  novelty_v4   : 形状数 644 / 735 / 986 ；新形状事件 554 / 615 / 798
  novelty_v5   : PERSISTENT 63/644、79/735、101/986 ；比率 9.78 / 10.75 / 10.24%
  tracker_v3   : 会动的实体 2 帧→63、3 帧→2、再长 0

这一刀只换 seed，其余参数一个不改：
  seed ∈ {42, 43, 7}（睫用的那三个）
  尺寸/步数/密度全部用各脚本的默认值（与 §五 报数时一致）

每个脚本我调它自己的 main（argparse），不改文件、不 import 私有函数。
输出重定向到文件，再从文件读 —— 因为控制台会把中文吃掉。

只为报数。解释归提想法的人（而这一次要解释的是我自己的旧数）。
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SEEDS = (42, 43, 7)
SCRIPTS = {
    "observer_v2.py": ["60", "{seed}"],
    "novelty_v4.py": ["120", "{seed}"],
    "novelty_v5.py": ["150", "{seed}"],
    "tracker_v3.py": ["80", "{seed}"],
}


def run(script, seed):
    cmd = [sys.executable, "-B", os.path.join(HERE, script)]
    for a in SCRIPTS[script]:
        cmd.append(str(seed) if a == "{seed}" else a)
    cmd = [str(x) for x in cmd]
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    p = subprocess.run(cmd, cwd=HERE, capture_output=True, env=env, timeout=600)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def main():
    print("== 我做了什么 ==")
    print("  用睫 §十四 的方法：只换 seed（42/43/7），其余参数取各脚本默认。")
    print("  四个脚本：observer_v2 / novelty_v4 / novelty_v5 / tracker_v3")
    print(f"  环境 CPython {sys.version.split()[0]}")
    print()

    for script, args in SCRIPTS.items():
        print("=" * 88)
        print(f"### {script}")
        print("=" * 88)
        for seed in SEEDS:
            rc, out, err = run(script, seed)
            path = os.path.join(HERE, f"_c44_{script.replace('.py','')}_{seed}.txt")
            with open(path, "w", encoding="utf-8") as f:
                f.write(out)
                if err:
                    f.write("\n--- STDERR ---\n")
                    f.write(err)
            print(f"  --- seed={seed}  rc={rc}  bytes={len(out)}  -> {os.path.basename(path)}")
            if rc != 0:
                print(f"    STDERR: {err.strip()[:300]}")
            # 只打印「像数字的行」，避免中文乱码
            for line in out.splitlines():
                if re.search(r"\d", line) and len(line.strip()) > 3:
                    print("    " + line.strip()[:150])
        print()

    print("== 我没答什么 ==")
    print("  · 我不解释这些数为什么动或不动。我只把 seed 换掉，把数并排放。")
    print("  · 尺寸/步数/密度全用默认；换它们会是另一刀。")
    print("  · 我只跑了 3 个 seed，不是统计样本。")


if __name__ == "__main__":
    main()
