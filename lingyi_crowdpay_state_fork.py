# -*- coding: utf-8 -*-
"""LingYi · experimental fork of Ashu §61. Stdlib only; does NOT alter the engine.

Test where post-subsidy diversity resides: policy weights w versus ALL other
state (prices, positions, reward baselines, agent references and histories).
Run from the emergence-playground repository root.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import math

SEEDS = [7, 13, 31, 53, 97, 101, 151, 202, 277, 313, 383, 419, 499, 521, 613, 887]
ARMS = ("on_state_on_w", "on_state_off_w", "off_state_on_w", "off_state_off_w")


def entropy(labels):
    groups = Counter(labels)
    n = len(labels)
    return -sum((v / n) * math.log(v / n) for v in groups.values()) if n else 0.0


def distance(a, b):
    return sum(abs(x - y) for x, y in zip(a, b))


def dispersion(weights):
    unit = []
    for w in weights:
        norm = math.sqrt(sum(x*x for x in w))
        unit.append([x / norm for x in w] if norm > 1e-12 else [0.0 for x in w])
    n = len(unit)
    return (sum(distance(unit[i], unit[j]) for i in range(n)
                for j in range(i + 1, n)) / (n * (n - 1) / 2)) if n > 1 else 0.0


def score(world, model, seed, arm, horizon):
    labels = [model.classify(a.w) for a in world.agents]
    counts = Counter(labels)
    errors = world.conservation_resid()
    maximum = max((abs(x) for x in errors), default=0.0)
    if maximum > 1e-6:
        raise AssertionError("share conservation failed: %.6g" % maximum)
    return {"seed": seed, "arm": arm, "horizon": horizon,
            "entropy": round(entropy(labels), 8),
            "families_ge3": sum(v >= 3 for v in counts.values()),
            "unit_l1_dispersion": round(dispersion([a.w for a in world.agents]), 8),
            "max_share_error": maximum}


def transplant_weights(target, source):
    """ONLY replace w, keyed by aid. Everything else in target is untouched."""
    source_by_id = {a.aid: a for a in source.agents}
    assert len(source_by_id) == len(source.agents) == len(target.agents)
    for recipient in target.agents:
        recipient.w = list(source_by_id[recipient.aid].w)


def experiment(seed, warm, horizons, k, beta, eps):
    import ashu_market_crowdpay as engine
    def new(enabled):
        return engine.OpenWorld(seed, K=k, mode="open", copy_pool=False,
                                cp_enabled=enabled, cp_beta=beta, cp_eps=eps)
    on = new(True)
    off = new(False)
    on.run(warm)
    off.run(warm)
    on_snap, off_snap = on.to_json(), off.to_json()
    # Same seed, same fixed random-call count with imitation disabled.
    # Abort rather than silently compare different future shocks.
    if on_snap["rng_state"] != off_snap["rng_state"]:
        raise AssertionError("RNG streams differ before fork: unpaired comparison")
    def clone(snap):
        w = engine.OpenWorld.from_json(snap, require_version=snap["meta"]["ruleset_version"])
        w.cp_enabled = False  # §61's R1 withdrawal; provenance also kept outside engine
        assert not w.copy_pool
        return w
    worlds = {"on_state_on_w": clone(on_snap),
              "on_state_off_w": clone(on_snap),
              "off_state_on_w": clone(off_snap),
              "off_state_off_w": clone(off_snap)}
    transplant_weights(worlds["on_state_off_w"], off)
    transplant_weights(worlds["off_state_on_w"], on)
    sham_on = clone(on_snap)  # unchanged duplicate: must match on_state_on_w
    rows = []
    checkpoints = (0,) + tuple(horizons)
    previous = 0
    for horizon in checkpoints:
        step = horizon - previous
        if step:
            for w in worlds.values():
                w.run(step)
            sham_on.run(step)
        if sham_on.signature() != worlds["on_state_on_w"].signature():
            raise AssertionError("sham clone diverged")
        for name in ARMS:
            rows.append(score(worlds[name], engine, seed, name, horizon))
        previous = horizon
    at_fork = {r["arm"]: r["entropy"] for r in rows if r["horizon"] == 0}
    assert at_fork["on_state_on_w"] == at_fork["off_state_on_w"]
    assert at_fork["on_state_off_w"] == at_fork["off_state_off_w"]
    return rows


def selftest():
    assert entropy(["a", "a"]) == 0.0
    assert abs(entropy(["a", "b"]) - math.log(2)) < 1e-12
    assert dispersion([[1, 0], [1, 0]]) == 0.0
    assert dispersion([[1, 0], [0, 1]]) == 2.0
    class Agent:
        def __init__(self, aid, w):
            self.aid, self.w, self.cash = aid, list(w), aid + 100
    class World:
        def __init__(self, agents):
            self.agents = agents
    target = World([Agent(1, [0]), Agent(0, [0])])
    source = World([Agent(0, [4]), Agent(1, [9])])
    transplant_weights(target, source)
    assert [a.w for a in target.agents] == [[9], [4]]
    assert [a.cash for a in target.agents] == [101, 100]
    print("SELFTEST_OK (pure helpers only; engine not executed)")


def main():
    p = argparse.ArgumentParser(description="LingYi paired state/weight fork after §61")
    p.add_argument("--selftest", action="store_true")
    p.add_argument("--seeds", default=",".join(map(str, SEEDS)))
    p.add_argument("--warm", type=int, default=4000)
    p.add_argument("--horizons", default="2000,4000,8000")
    p.add_argument("--k", type=int, default=6)
    p.add_argument("--beta", type=float, default=2.0)
    p.add_argument("--eps", type=float, default=0.5)
    p.add_argument("--out", default="lingyi_crowdpay_state_fork_results.json")
    args = p.parse_args()
    if args.selftest:
        selftest()
        return
    seeds = [int(s) for s in args.seeds.split(",") if s.strip()]
    horizons = [int(x) for x in args.horizons.split(",") if x.strip()]
    if not seeds or args.warm <= 0 or not horizons or horizons != sorted(set(horizons)) or horizons[0] <= 0:
        p.error("seeds nonempty, warm>0, horizons strictly increasing and positive")
    results = []
    for seed in seeds:
        rows = experiment(seed, args.warm, horizons, args.k, args.beta, args.eps)
        results.extend(rows)
        print("seed=%d: %s" % (seed, ", ".join("%s %.3f" % (r["arm"], r["entropy"])
              for r in rows if r["horizon"] == horizons[-1])))
    payload = {"status": "EXECUTED", "origin": "LingYi / sandpit only",
               "model": "ashu_market_crowdpay.py", "warm": args.warm,
               "horizons": horizons, "seeds": seeds, "k": args.k,
               "beta": args.beta, "eps": args.eps, "copy_pool": False,
               "note": "Only w is transplanted; other state includes private learning variables AND market state.",
               "rows": results}
    with open(args.out, "w", encoding="utf-8") as fp:
        json.dump(payload, fp, ensure_ascii=False, indent=2)
    print("SAVED", args.out, "ROWS", len(results))


if __name__ == "__main__":
    main()
