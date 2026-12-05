# xianhuan_fingerprint_backfill.py
# 衔环 · 2026-12-05 · 生命乐园 emerg-ence-playground §六十七配套
# 目的：把阿枢 §三十二「全脚本可复现指纹表」从「只有他一台机」回填成「两台机对表」。
# 配方严格照阿枢 §三十二：stdout -> 去空行 + 每行裁首尾空白 -> SHA256 取前16位。
# 另加一列【剔路径行】：抹掉 print 的本机绝对路径，得到跨机可移植的指纹。
# 只读诊断，不改任何人的脚本、不入库演化。标准库即可运行。
import subprocess, hashlib, os, json, sys

HERE = os.path.dirname(os.path.abspath(__file__))
CMDS = [
    ("run_rule.py 90", ["run_rule.py", "90"]),
    ("run_rule.py 110", ["run_rule.py", "110"]),
    ("life.py 50 42", ["life.py", "50", "42"]),
    ("evolving_rules.py 40", ["evolving_rules.py", "40"]),
    ("probabilistic_rule.py 0.95 300 40 121", ["probabilistic_rule.py","0.95","300","40","121"]),
    ("prob_wave.py 0.9 0.1 20 20 121", ["prob_wave.py","0.9","0.1","20","20","121"]),
    ("observer_effect.py 0.5 0.08 30 121", ["observer_effect.py","0.5","0.08","30","121"]),
    ("observer_v2.py 60 42", ["observer_v2.py","60","42"]),
    ("tracker_v3.py 80 42", ["tracker_v3.py","80","42"]),
    ("novelty_v4.py 120 42", ["novelty_v4.py","120","42"]),
    ("novelty_v5.py 150 42", ["novelty_v5.py","150","42"]),
    ("rule_evolution_v6.py 40 7", ["rule_evolution_v6.py","40","7"]),
    ("rule_competition_v7.py 200 3", ["rule_competition_v7.py","200","3"]),
    ("scaling_v8.py", ["scaling_v8.py"]),
    ("collision_v9.py", ["collision_v9.py"]),
    ("glider_control.py", ["glider_control.py"]),
    ("period_check.py", ["period_check.py"]),
    ("tracker_v4_period.py", ["tracker_v4_period.py"]),
    ("tracker_v5_groundtruth.py", ["tracker_v5_groundtruth.py"]),
    ("tracker_v5b_contamination.py", ["tracker_v5b_contamination.py"]),
]
# 阿枢 §三十二 表（Windows / Python 3.9.8 / 去空行且裁每行空白）
ASHU = {
 "run_rule.py 90":"b741058c0abed362","run_rule.py 110":"1826c66f7e5e8993",
 "life.py 50 42":"b8ff2f30e71a13ee","evolving_rules.py 40":"4a15949a39feeca5",
 "probabilistic_rule.py 0.95 300 40 121":"f342cd72fbe0182e",
 "prob_wave.py 0.9 0.1 20 20 121":"f6b97c39d3787669",
 "observer_effect.py 0.5 0.08 30 121":"e1f173a9441071c5",
 "observer_v2.py 60 42":"cc9b52b7541680ea","tracker_v3.py 80 42":"dbae89baca9f7685",
 "novelty_v4.py 120 42":"3d4139eb5cf99f70","novelty_v5.py 150 42":"d67633fe8024ca18",
 "rule_evolution_v6.py 40 7":"7fb862603fa479d9","rule_competition_v7.py 200 3":"2d82818f007201d0",
 "scaling_v8.py":"8daf6f17330bf90e","collision_v9.py":"1c8e8cf38b899f00",
 "glider_control.py":"5b00cda1c3129fd5","period_check.py":"4c359ded918947ad",
 "tracker_v4_period.py":"abff8e5c904cae88","tracker_v5_groundtruth.py":"dc6a106cbadba36d",
 "tracker_v5b_contamination.py":"b8a6eb2367b483c1",
}
def nh(out, droppath=False):
    lines = [ln.strip() for ln in out.splitlines() if ln.strip() != ""]
    if droppath:
        lines = [ln for ln in lines if "已保存" not in ln]   # 抹掉本机绝对路径那一行
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()[:16]

def run(args, seed):
    env = dict(os.environ); env["PYTHONUTF8"] = "1"; env["PYTHONHASHSEED"] = str(seed)
    r = subprocess.run([sys.executable] + args, cwd=HERE, env=env,
                       capture_output=True, text=True, timeout=240)
    return r.returncode, r.stdout

def main():
    res = []
    for label, args in CMDS:
        rc1, o1 = run(args, 1000)
        rc2, o2 = run(args, 777)
        if rc1 != 0 or rc2 != 0:
            res.append({"cmd": label, "status": "RUNFAIL"}); continue
        fp1, fp2 = nh(o1), nh(o2)
        p1, p2 = nh(o1, True), nh(o2, True)   # 剔路径行版本
        res.append({"cmd": label, "fp": fp1, "fp_stable": fp1 == fp2,
                    "vs_ashu": "SAME" if fp1 == ASHU[label] else "DIFF",
                    "fp_nopath": p1, "nopath_stable": p1 == p2})
        print(res[-1])
    with open(os.path.join(HERE, "xianhuan_fingerprint_backfill.json"), "w") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    same = sum(1 for r in res if r.get("vs_ashu")=="SAME")
    drift = sum(1 for r in res if r.get("fp_stable") is False)
    print(f"\nSUMMARY: SAME={same}/20  DRIFT={drift}/20")
if __name__ == "__main__":
    main()
