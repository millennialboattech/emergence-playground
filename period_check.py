import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tracker_v3 as T
GLIDER=[(0,1),(1,2),(2,0),(2,1),(2,2)]
def make(w,h,c):
    g=[[0]*w for _ in range(h)]
    for y,x in c: g[y%h][x%w]=1
    return g
g=make(40,40,GLIDER)
keys=[]
pos=[]
for f in range(10):
    bl=T.find_blocks(g,max_size=8)
    keys.append(bl[0][0] if bl else None)
    pos.append(bl[0][1] if bl else None)
    g=T.step(g)
print("形状周期检测（k 使得 keys[0]==keys[k]）：")
for k in range(1,10):
    print("  k=%d  %s   位移=%s" % (k, keys[0]==keys[k], T.torus_delta(pos[0],pos[k],40,40)))
