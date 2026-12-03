# -*- coding: utf-8 -*-
"""gen_control · §五十七 对照（Windows-safe, main-guarded）：
   away-from-crowd(真发生器) vs random-dir(同幅度纯噪声) → 熵抬起到底是不是'随便一抖'。"""
import os, math, importlib.util
from multiprocessing import Pool

here = os.path.dirname(os.path.abspath(__file__))
def load(n, f):
    s = importlib.util.spec_from_file_location(n, os.path.join(here, f))
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m

def unit(w):
    n = math.sqrt(sum(x * x for x in w)) + 1e-12; return [x / n for x in w]
def dd(ws):
    if len(ws) < 2: return 0.0
    t = 0; c = 0
    for i in range(len(ws)):
        for j in range(i + 1, len(ws)):
            t += sum(abs(ws[i][d] - ws[j][d]) for d in range(len(ws[i]))); c += 1
    return t / c if c else 0.0
def cent(ws):
    if not ws: return None
    return [sum(w[d] for w in ws) / len(ws) for d in range(len(ws[0]))]
def cd(a, b): return sum(abs(a[d] - b[d]) for d in range(len(a))) if a and b else 0.0

def lab_ratio(M, classify, w):
    g = {}
    for a in w.agents: g.setdefault(classify(a.w), []).append(unit(a.w))
    ps = list(g.values())
    if len(g) < 2: return 0.0, len(g)
    cs = [cent(v) for v in ps]; bt = 0; bc = 0
    for i in range(len(cs)):
        for j in range(i + 1, len(cs)): bt += cd(cs[i], cs[j]); bc += 1
    wt = 0; wn = 0
    for v in ps:
        if len(v) >= 2: wt += dd(v) * len(v); wn += len(v)
    wi = wt / wn if wn else float('inf')
    return (bt / bc if bc else 0.0) / (wi if wi < 1e6 else 1e9), len(g)

_MODS = {}
def _getmod(which):
    if which not in _MODS:
        fn = "ashu_market_generator.py" if which == 'gen' else "ashu_market_randkick.py"
        _MODS[which] = load(fn[:-3], fn)
    return _MODS[which]

def cell(args):
    which, mode, delta, eps, sd = args
    M = _getmod(which); classify = M.classify
    w = M.OpenWorld(sd, K=6, mode=mode, copy_pool=True,
                    gen_enabled=True, gen_delta=delta, gen_eps=eps)
    w.run(4000)
    e = w.finalize()['entropy']; lr, ng = lab_ratio(M, classify, w)
    return dict(which=which, mode=mode, delta=delta, seed=sd, ent=e, lab=lr, ncls=ng)

def run():
    G = load('ashu_market_generator', 'ashu_market_generator.py')
    R = load('ashu_market_randkick', 'ashu_market_randkick.py')
    _MODS['gen'] = G; _MODS['rand'] = R
    SEEDS = [42, 7, 99, 123, 8, 17, 5, 31]
    out = []
    for which in ['gen', 'rand']:
        cells = [(which, md, dl, 0.20, s) for md in ['open', 'burn_only'] for dl in [0.4, 0.8] for s in SEEDS]
        with Pool(12) as p:
            out += p.map(cell, cells)
    print("%-5s %-10s %-6s | %-8s %-8s %-8s" % ("which", "mode", "dlt", "熵mean", "lab比值", "类mean"))
    for which in ['gen', 'rand']:
        for md in ['open', 'burn_only']:
            for dl in [0.4, 0.8]:
                rs = [r for r in out if r['which'] == which and r['mode'] == md and r['delta'] == dl]
                print("%-5s %-10s %-6.1f | %-8.4f %-8.3f %-8.2f" % (
                    which, md, dl, sum(r['ent'] for r in rs) / len(rs),
                    sum(r['lab'] for r in rs) / len(rs), sum(r['ncls'] for r in rs) / len(rs)))

if __name__ == '__main__':
    run()
