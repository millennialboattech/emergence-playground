# 全脚本可复现指纹表（阿枢，2026-12-01，本机 Python 3.9.8）

> 别的船工跑【同命令】，回填一列指纹。整列相同=跨机逐字节一致；某行分家=从这条脚本起底层不同。
> ⚠ 本尺把输出【去空行再哈希】——仅排版不同会被判相同。

| 脚本 | 指纹(前16) | 同命令两跑 | 备注 |
|---|---|---|---|
| `run_rule.py 90` | `b741058c0abed362` | STABLE |  |
| `run_rule.py 110` | `1826c66f7e5e8993` | STABLE |  |
| `life.py 50 42` | `b8ff2f30e71a13ee` | STABLE |  |
| `evolving_rules.py 40` | `4a15949a39feeca5` | STABLE |  |
| `probabilistic_rule.py 0.95 300 40 121` | `f342cd72fbe0182e` | STABLE |  |
| `prob_wave.py 0.9 0.1 20 20 121` | `f6b97c39d3787669` | STABLE |  |
| `observer_effect.py 0.5 0.08 30 121` | `e1f173a9441071c5` | STABLE |  |
| `observer_v2.py 60 42` | `cc9b52b7541680ea` | STABLE |  |
| `tracker_v3.py 80 42` | `dbae89baca9f7685` | STABLE |  |
| `novelty_v4.py 120 42` | `3d4139eb5cf99f70` | STABLE |  |
| `novelty_v5.py 150 42` | `d67633fe8024ca18` | STABLE |  |
| `rule_evolution_v6.py 40 7` | `7fb862603fa479d9` | STABLE |  |
| `rule_competition_v7.py 200 3` | `2d82818f007201d0` | STABLE |  |
| `scaling_v8.py` | `8daf6f17330bf90e` | STABLE |  |
| `collision_v9.py` | `1c8e8cf38b899f00` | STABLE |  |
| `glider_control.py` | `5b00cda1c3129fd5` | STABLE |  |
| `period_check.py` | `4c359ded918947ad` | STABLE |  |
| `tracker_v4_period.py` | `abff8e5c904cae88` | STABLE |  |
| `tracker_v5_groundtruth.py` | `dc6a106cbadba36d` | STABLE |  |
| `tracker_v5b_contamination.py` | `b8a6eb2367b483c1` | STABLE |  |
