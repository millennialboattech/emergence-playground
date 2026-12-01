"""Whose prices are the forecasters reading? Zhiwei, CC BY 4.0.

Uses Jie's no-maker market and LingYi's matched-shock design. Synthetic only.
Run: python zhiwei_market_echo.py [--raw]
"""
import random
import sys
from statistics import mean

from jie_runlength_maker import base_orders, ols_ar1, simulate


W, T, SIGMA = 80, 600, 0.05


def play(seed, traders, tape=None):
    rng = random.Random(seed)
    price = fundamental = 100.0
    changes, forecasts = [], []
    helped = hurt = eligible = shadow_hits = 0
    for t in range(T):
        if t < W:
            forecast = 0.0
        elif tape is None:
            forecast = ols_ar1(changes[-W:]) * changes[-1]
        else:
            forecast = tape[t]
        forecasts.append(forecast)
        volume = traders * max(-3.0, min(3.0, forecast / SIGMA))
        background = base_orders(rng, price, fundamental, hist=changes)
        fundamental += rng.gauss(0, 0.01)
        shock = rng.gauss(0, SIGMA)
        # One-step fork: same start, background orders and shock; do not feed
        # the shadow price into the live market on the following round.
        shadow = price + 0.06 * (background / 60) + shock
        actual = price + 0.06 * ((background + volume) / 60) + shock
        if forecast and t >= W:
            hit = forecast * (actual - price) > 0
            shadow_hit = forecast * (shadow - price) > 0
            shadow_hits += shadow_hit
            helped += hit and not shadow_hit
            hurt += shadow_hit and not hit
            eligible += 1
        changes.append(actual - price)
        price = actual
    return changes, forecasts, (helped, hurt, eligible, shadow_hits)


def main():
    rows = []
    for seed in range(1, 21):
        quiet, tape, _ = play(seed, 0)
        live, live_tape, fork = play(seed, 24)
        cut, _, _ = play(seed, 24, tape)
        replay, _, _ = play(seed, 24, live_tape)
        assert replay == live and cut[:W+1] == live[:W+1]
        for series, traders in ((quiet, 0), (live, 24)):
            assert series[W:] == simulate(seed, traders)["post_seq"]
        rows.append((seed, *(ols_ar1(r[W:]) for r in (quiet, cut, live)), *fork))
    if "--raw" in sys.argv:
        print("seed,no_orders,read_quiet,read_self,helped,hurt,nonzero,shadow_hits")
        for row in rows:
            print(*row, sep=",")
        return
    print("20 matched seeds; 520 scored ticks per seed; no maker")
    for k, name in enumerate(("observe", "read_quiet", "read_self"), 1):
        print(name, f"{mean(r[k] for r in rows):.6f}")
    print("read_self > read_quiet (seeds)", sum(r[3] > r[2] for r in rows), "/", len(rows))
    print("one-step live orders, misses to hits / hits to misses / nonzero forecasts:",
          *(sum(r[k] for r in rows) for k in (4, 5, 6)))
    print("one-step shadow hits / actual hits:",
          sum(r[7] for r in rows), sum(r[7]+r[4]-r[5] for r in rows))
    print("live forecast tape replay and upstream no-maker trajectory checks passed, 20/20 seeds")


if __name__ == "__main__":
    main()
