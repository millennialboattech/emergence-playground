# -*- coding: utf-8 -*-
"""ashu_slope_probe.py · 阿枢 · 2026-12-21 (追打脚手架)
在 tanh(斜率1.0) 与 erf(斜率1.128) 之间插桩细扫斜率, 看 seed13/seed521
的"塌/稳"会不会随微小斜率差反复翻转 -> 判定是混沌敏感还是有临界阈值。
"""
from __future__ import annotations
import os, sys, json, math, time
import multiprocessing as mp
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path: sys.path.insert(0, _HERE)

def make_act(k):
    import ashu_market_crowdpay as M
    _clip=M._clip; FEATS=M.FEATS; NF=M.NF; EXP=M.DEF['EXPLORE']
    def act(self,x,rng):
        score=sum(self.w[i]*x[FEATS[i]] for i in range(NF))
        clean=math.tanh(k*score); noisy=clean+rng.gauss(0.0,EXP)
        return _clip(noisy,-1.0,1.0),clean
    return act

def _norm(w): return math.sqrt(sum(x*x for x in w))
def _unit(w):
    n=_norm(w)+1e-12; return [x/n for x in w]
def mpair_l1(vs):
    s=0;c=0
    for i in range(len(vs)):
        for j in range(i+1,len(vs)):
            s+=sum(abs(vs[i][d]-vs[j][d]) for d in range(len(vs[i])));c+=1
    return s/c if c else 0.0

def job(args):
    import ashu_market_crowdpay as M
    seed,beta,eps,k=args
    M.Trader.act=make_act(k)
    W=M.OpenWorld(seed,K=6,mode='open',copy_pool=False,cp_enabled=True,cp_beta=beta,cp_eps=eps)
    traj=[];cur=0
    while cur<40000:
        nxt=min(cur+2000,40000);W.run(nxt-cur);cur=nxt
        U=[_unit(list(a.w)) for a in W.agents]
        traj.append((cur,round(mpair_l1(U),3)))
    return {"seed":seed,"k":k,"traj":traj,"final":traj[-1][1]}

SLOPES=[1.0,1.02,1.04,1.06,1.08,1.10,1.12,1.14]
JOBS=[]
for seed,beta,eps in [(13,2.0,0.5),(521,2.0,1.0)]:
    for k in SLOPES:
        JOBS.append((seed,beta,eps,k))

if __name__=="__main__":
    t0=time.time(); buf=[]
    print("SLOPE-PROBE %d jobs"%len(JOBS),flush=True)
    with mp.Pool(processes=12) as pool:
        for res in pool.imap_unordered(job, JOBS):
            buf.append(res)
            v='塌' if res['final']<0.3 else '稳'
            print("seed%-4d k=%.2f final=%.3f %s (%.0fs)"%(res['seed'],res['k'],res['final'],v,time.time()-t0),flush=True)
    json.dump(buf,open('ashu_slope_probe_res.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print("DONE %.0fs"%(time.time()-t0),flush=True)
