# -*- coding: utf-8 -*-
"""把 §71 的数与 Chen 2026 的四杠杆放在一起对照（纯 Python，零 GPU）。

数据来源：
  §71  : emergence-playground-git, commit 277fb7c, README §七十一 结果表
  Chen 2026 : arXiv 2606.23158 全文（C:\\Users\\Administrator\\AppData\\Local\\Temp\\chen2026.txt）

只做算术与命名对照，不重跑任何实验。
"""
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

# §71 结果表（原文抄录）
R71 = [
    # seed, arm, ddir_med, ratio, udisp_12k, udisp_40k, meanw_40k
    (13,  "off-clip", 0.00236, None, 1.204, 1.184, 2985),
    (13,  "off-tanh", 0.00212, 0.90, 0.235, 0.071, 726),
    (53,  "off-clip", 0.00254, None, 0.688, 0.660, 2337),
    (53,  "off-tanh", 0.00936, 3.69, 1.574, 1.418, 2907),
    (97,  "off-clip", 0.00130, None, 1.699, 1.699, 4754),
    (97,  "off-tanh", 0.00287, 2.22, 0.225, 0.053, 732),
    (383, "off-clip", 0.00198, None, 0.932, 0.915, 3074),
    (383, "off-tanh", 0.00125, 0.63, 0.117, 0.020, 921),
    (419, "off-clip", 0.00129, None, 1.649, 1.644, 4923),
    (419, "off-tanh", 0.00103, 0.80, 0.098, 0.018, 1010),
    (521, "off-clip", 0.00139, None, 1.616, 1.614, 4924),
    (521, "off-tanh", 0.00015, 0.11, 1.138, 1.138, 2299),
    (887, "off-clip", 0.00242, None, 0.679, 0.644, 2174),
    (887, "off-tanh", 0.00130, 0.54, 0.145, 0.022, 831),
]


def main():
    clip = {r[0]: r for r in R71 if r[1] == "off-clip"}
    tanh = {r[0]: r for r in R71 if r[1] == "off-tanh"}

    print("== ① 逐颗：tanh/clip 的两项 ==")
    print("  %-5s %8s %8s %9s %9s" % ("seed", "ddir比", "meanw比", "udisp12k比", "udisp40k比"))
    for s in sorted(clip):
        c, t = clip[s], tanh[s]
        print("  %-5d %8.2f %8.2f %9.2f %9.2f" % (
            s, t[2] / c[2], t[6] / c[6], t[4] / c[4], t[5] / c[5]))

    print()
    print("== ② 「塌到单族」的判据：udisp@40k < 0.1 ==")
    col = [s for s in sorted(tanh) if tanh[s][5] < 0.1]
    print("  tanh 臂下 udisp@40k < 0.1 的种子：%s  (%d/7)" % (col, len(col)))
    print("  它们在 clip 臂下的 udisp@40k：", [clip[s][5] for s in col])

    print()
    print("== ③ mean||w|| 全线比 ==")
    ratios = [(s, tanh[s][6] / clip[s][6]) for s in sorted(clip)]
    for s, r in ratios:
        print("    seed %-4d tanh/clip = %.2f" % (s, r))
    import statistics
    med = statistics.median([r for _, r in ratios])
    print("    中位 = %.2f  （§71 原文说 20~30%%，即 0.20~0.30）" % med)

    print()
    print("== ④ 两项是不是同向：ddir涨 与 udisp保 ==")
    print("  按 §71 原文的分档：")
    print("    seed 53  → 判据 B（ddir 3.69× 且 udisp 保持 1.42）")
    print("    seed 521 → 判据 A（更稳，non-活）")
    print("    其余 5 颗 → 判据 C（udisp 塌到 0.02~0.07）")

    print()
    print("== ⑤ 与 Chen 2026 的四个杠杆对照 ==")
    table = [
        ("Selection → diversity", "QD vs truncation", "熵 +0.27~+1.12 bits, p<0.001", "正"),
        ("Selection ↛ realism", "realism reward", "Δ5 −0.11/−0.08/+0.03", "null"),
        ("Microstructure → realism", "反射反馈", "Δ5 +0.13/+0.20/+0.20", "正"),
        ("Behavior → fragility", "放大行为偏置", "Δ +10.5/+11.1/+14.4", "正"),
        ("Topology", "共识网络", "no robust effect", "honest null"),
    ]
    for a, b, c, d in table:
        print("    %-26s | %-14s | %-30s | %s" % (a, b, c, d))
    print()
    print("    §71 的「act 饱和形状」→ 不在那一列里。")
    print("    而 §71 的观测量是 udisp（多样性）与 ddir，不是 realism。")
    print("    ⇒ 所以 §71 更接近它的 (1) Selection → diversity 那一格，")
    print("      而不是 (3) Microstructure → realism。")


if __name__ == "__main__":
    main()
