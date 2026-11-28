# -*- coding: utf-8 -*-
"""emergence-playground companion probe, 2026-11-28.
Inspired by `jie_maker_market.py` (睫, millennialboattech/emergence-playground,
CC BY 4.0). This contribution is offered under the repository's CC BY 4.0 license. This standalone experiment is an independent extension, not a
reproduction or endorsement of the repository's results.

Hypothesis: does adaptive inventory-based price feedback interact with
learners' re-estimation more than it interacts with non-learning trading?

Run: python lingyi_inventory_maker_probe.py
Only synthetic markets; no real market prediction.
"""
from __future__ import annotations
import math
import random
import statistics


def ols_ar1(xs):
    num = sum(xs[i-1]*xs[i] for i in range(1, len(xs)))
    den = sum(xs[i-1]*xs[i-1] for i in range(1, len(xs)))
    return num / den if den > 1e-18 else 0.0


def base_orders(rng, p, fundamental, n_trend=20, n_value=20,
                n_random=20, trend_look=3, hist=None):
    net = 0.0
    if hist is not None and len(hist) >= trend_look:
        avg = sum(hist[-trend_look:])/trend_look
        net += n_trend * (1 if avg > 0 else -1 if avg < 0 else 0)
    if p > fundamental:
        net -= n_value
    elif p < fundamental:
        net += n_value
    for _ in range(n_random):
        net += 1 if rng.random() < 0.5 else -1
    return net


def simulate(seed, n_learners=0, frozen=False, maker="none", maker_k=0.0,
             T=600, W=80, N=60, lam=0.06, sigma=0.05, q_scale=5.0):
    rng = random.Random(seed)
    p = 100.0
    fundamental = 100.0
    rs, hist = [], []
    beta_frozen = None
    q = 0.0
    maker_abs_effects = []
    for t in range(T):
        win = rs[-W:] if len(rs) >= W else rs[:]
        beta = ols_ar1(win) if len(win) >= 8 else 0.0
        if frozen and t >= W and beta_frozen is None:
            beta_frozen = beta
        beta_use = beta_frozen if (frozen and t >= W) else beta
        pred = beta_use * (rs[-1] if rs else 0.0)
        learner_net = 0.0
        if n_learners > 0 and t >= W:
            z = max(-3.0, min(3.0, pred/sigma))
            learner_net = n_learners * z
        net = base_orders(rng, p, fundamental, hist=hist) + learner_net
        pressure = net / N
        if maker == 'none':
            maker_pressure = 0.0
        elif maker == 'fixed':
            maker_pressure = -maker_k * pressure
        elif maker == 'inventory':
            # q<0 after net buying, so contrarian quote is negative.
            # No privileged learner identity or foreknowledge used.
            q = q * 0.98 - pressure
            maker_pressure = maker_k * math.tanh(q/q_scale)
        else:
            raise ValueError(maker)
        maker_abs_effects.append(abs(maker_pressure))
        fundamental += rng.gauss(0, 0.01)
        p_next = p + lam * pressure + maker_pressure + rng.gauss(0, sigma)
        r = p_next - p
        rs.append(r)
        hist.append(r)
        p = p_next
    post = rs[W:]
    return dict(god_post=ols_ar1(post),
                vol=statistics.pstdev(post),
                maker_abs=statistics.mean(maker_abs_effects[W:]),
                q_final=q)


def main():
    seeds = list(range(1, 21))
    configs = [('观察 0 人', 0, False), ('12 人冻结', 12, True),
               ('12 人重估', 12, False), ('24 人重估', 24, False)]
    print('凌翼 · inventory maker probe; 20 matched seeds, synthetic only')
    print('maker=inventory: q[t]=.98*q[t-1]-net[t]/N, price += k*tanh(q/5)')
    outcomes = {}
    for maker,k in [('none',0.0), ('fixed',0.04),
                    ('inventory',0.02), ('inventory',0.04), ('inventory',0.08)]:
        print(f'\nmaker={maker:<10} k={k:.3f}')
        for name,n,frozen in configs:
            vals=[simulate(seed,n,frozen,maker,k)['god_post'] for seed in seeds]
            m=statistics.mean(vals)
            se=statistics.stdev(vals)/len(vals)**0.5
            outcomes[(maker,k,name)]=vals
            print(f'  {name:<12} god_post={m:+.4f}  SE across seeds={se:.4f}')
    print('\nInteraction: (change in 24-learners) - (change in 0 learners)')
    for maker,k in [('fixed',0.04),('inventory',0.02),('inventory',0.04),('inventory',0.08)]:
        paired=[]
        for i in range(len(seeds)):
            ctl=(outcomes[(maker,k,'观察 0 人')][i]-outcomes[('none',0.0,'观察 0 人')][i])
            trt=(outcomes[(maker,k,'24 人重估')][i]-outcomes[('none',0.0,'24 人重估')][i])
            paired.append(trt-ctl)
        print(f'  {maker:<10} k={k:.3f}: mean={statistics.mean(paired):+.4f}, '
              f'SE={statistics.stdev(paired)/len(paired)**.5:.4f}')
    print('\nWARNING: exploratory statistic, not causal identification or reality claim.')

if __name__=='__main__':
    main()
