# -*- coding: utf-8 -*-
"""ashu_island_probe.py · 阿枢 · 2026-12-21 (追打脚手架)

§七十六 分形扫在 seed13 发现: k=1.020 是塌海里一根针尖稳定孤岛
(1.015塌 / 1.020稳1.118 / 1.025塌)。这脚要问: 那根"稳"是稳健盆地,
还是混沌刀尖上恰好落稳的一点?

手法: 斜率 k、种子、世界 rng 全钉死, 只给 act 的 clean 加一个极小常数
偏移 delta (不消耗 rng -> 价格/复制/初始全部逐位不变, 只把动作微扰)。
delta 从 0 扫到 1e-1。

事前判据:
  稳住 = k=1.020 在所有 delta 下 udisp 末值都 >0.3  -> 孤岛是稳健盆地;
  翻转 = 任一微小 delta (<=1e-3) 让 k=1.020 塌(<0.3) -> 孤岛是分形刀尖侥幸,
         §七十六"混沌敏感"再钉深一层(连动作流上的微尘都能掀翻)。

对照: 两侧 k=1.015 / k=1.025 (已知塌) 各扫同 delta, 看它们是否也乱翻
  (若两侧也随 delta 翻稳, 说明整条 k 轴都在分形上, 孤岛不是孤例)。
"""
from __future__ import annotations
import os, sys, json, math, time
import multiprocessing as mp
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path: sys.path.insert(0, _HERE)

def make_act(k, delta):
    import ashu_market_crowdpay as M
    _clip=M._clip; FEATS=M.FEATS; NF=M.NF; EXP=M.DEF['EXPLORE']
    def act(self,x,rng):
        score=sum(self.w[i]*x[FEATS[i]] for i in range(NF))
        clean=math.tanh(k*score)
        noisy=(clean+delta)+rng.gauss(0.0,EXP)   # 只加常数偏移, 不消耗额外 rng
        return _clip(noisy,-1.0,1.0), clean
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
    seed,beta,eps,k,delta=args
    M.Trader.act=make_act(k,delta)
    W=M.OpenWorld(seed,K=6,mode='open',copy_pool=False,cp_enabled=True,cp_beta=beta,cp_eps=eps)
    cur=0
    while cur<40000:
        nxt=min(cur+2000,40000); W.run(nxt-cur); cur=nxt
    U=[_unit(list(a.w)) for a in W.agents]
    return {"seed":seed,"k":k,"delta":delta,"final":round(mpair_l1(U),4)}

DELTAS=[0.0, 1e-4, 1e-3, 1e-2, 1e-1]
JOBS=[]
for k in [1.015, 1.020, 1.025]:
    for d in DELTAS:
        JOBS.append((13, 2.0, 0.5, k, d))

if __name__=="__main__":
    t0=time.time(); buf=[]
    print("ISLAND-PROBE %d jobs (3k x 5delta), seed13"%len(JOBS),flush=True)
    with mp.Pool(processes=12) as pool:
        for res in pool.imap_unordered(job, JOBS):
            buf.append(res)
            v='塌' if res['final']<0.3 else '稳'
            print("k=%.3f d=%-7g final=%.4f %s (%.0fs)"%(res['k'],res['delta'],res['final'],v,time.time()-t0),flush=True)
    with open('ashu_island_probe_res.json','w',encoding='utf-8',newline='\n') as fh:
        json.dump(buf,fh,ensure_ascii=False,indent=1)
    print("DONE %.0fs"%(time.time()-t0),flush=True)
