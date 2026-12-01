"""No regime clock. After a dip, learners decide whether to buy one unit.

Background orders and pricing follow Jie's no-maker market (CC BY 4.0).
Python standard library. Results use the clearing quote as the entry mark.
"""
import csv
import random
import sys
from collections import deque
from statistics import mean

from jie_runlength_maker import base_orders, simulate


WINDOWS = (6, 12, 18, 24)
WARMUP, T = 80, 600


def shocks(seed):
    rng = random.Random(seed)
    for _ in range(T):
        random_orders = base_orders(rng, 100, 100, n_trend=0, n_value=0)
        yield random_orders, rng.gauss(0, 0.01), rng.gauss(0, 0.05)


def quote(price, value, recent, noise, buyers):
    random_orders, _, shock = noise
    background = base_orders(None, price, value, hist=recent, n_random=0)
    return price + 0.06 * ((background + random_orders + buyers) / 60) + shock


def willing(history, cap):
    signs = list(history)
    groups = sum(len(signs) >= w and sum(signs[-w:]) > w / 2 for w in WINDOWS)
    return groups * (cap // len(WINDOWS))


def play(seed, cap, grade, require_discount):
    tape = list(shocks(seed))
    price = value = 100.0
    moves = []
    history = deque(maxlen=max(WINDOWS))
    pending = None
    events = []
    for t, noise in enumerate(tape):
        cue = bool(moves and moves[-1] < 0 and (not require_discount or price < value))
        buyers = willing(history, cap) if cue and t >= WARMUP else 0
        fill = quote(price, value, moves[-3:], noise, buyers)
        if pending is not None:
            # Yesterday's after-entry label becomes available ONLY at this close.
            pending["late"] = fill - price
            if grade == "late":
                history.append(pending["late"] > 0)
            # Remove yesterday's new buyers for just that round. All other
            # traders respond to the alternate price. Today's learner order
            # is held at its factual value, isolating the first order's effect.
            alt_price = pending.pop("alt_price")
            alt_recent = moves[-3:].copy()
            alt_recent[-1] = pending["alt_early"]
            alt_next = quote(alt_price, value, alt_recent, noise, buyers)
            pending["alt_late"] = alt_next - alt_price
            if pending["t"] >= WARMUP:
                events.append(pending)
        pending = None
        if cue:
            alt = quote(price, value, moves[-3:], noise, 0)
            pending = dict(t=t, buyers=buyers, early=fill-price, alt_price=alt,
                           alt_early=alt-price)
            if grade == "early":
                history.append(fill > price)
        moves.append(fill-price)
        price = fill
        value += noise[1]
    if cap == 0:
        assert moves[WARMUP:] == simulate(seed, 0)["post_seq"]
    for e in events:
        assert abs(e["early"] - e["alt_early"] - 0.001 * e["buyers"]) < 1e-11
        if not e["buyers"]:
            assert e["late"] == e["alt_late"]
    return events


def summarize(rows):
    active = [e for e in rows if e["buyers"]]
    def rate(es, key):
        return mean(e[key] > 0 for e in es) if es else None
    return (len(rows), len(active), mean(e["buyers"] for e in rows),
            rate(rows, "early"), rate(rows, "late"), rate(active, "early"),
            rate(active, "alt_early"), rate(active, "late"), rate(active, "alt_late"),
            mean(e["late"] for e in active) if active else None,
            mean(e["alt_late"] for e in active) if active else None)


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    raw = "--raw" in sys.argv
    prefix = ["seed"] if raw else []
    writer.writerow(prefix + "discount cap grade cues active mean_buyers early_up late_up active_early_up shadow_early_up active_late_up shadow_late_up active_late_mean shadow_late_mean".split())
    for discount in (False, True):
        for cap, grade in ((0, "early"), (12, "early"), (48, "early"), (48, "late")):
            pooled = []
            for seed in range(1, 21):
                rows = play(seed, cap, grade, discount)
                if raw:
                    writer.writerow([seed, discount, cap, grade, *summarize(rows)])
                else:
                    pooled.extend(rows)
            if not raw:
                values = summarize(pooled)
                writer.writerow([discount, cap, grade, *[round(x, 5) if isinstance(x, float) else x for x in values]])
