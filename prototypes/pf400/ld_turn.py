from ld import *
import strip
j2=np.radians(np.arange(-90,91,6)); j3=np.radians(np.arange(18,343,6)); yw=np.radians(np.arange(0,360,15)); J2,J3,Y=np.meshgrid(j2,j3,yw,indexing="ij")
def thin(P,n): return P[::max(1,len(P)//n)]
for name,L1,L2 in (("standard",225,210),("extended",302,289)):
    P=[thin(q,24) for q in parts(L1,L2,146,"landscape")]; lst=[]
    for s in range(546,2547,200):
        m,ok=pose(P,s,L1,L2,J2,J3,Y,1158.); f=ok&(m>=MARG+5); sd=np.zeros_like(f); sd[...,6]=True
        if flood(f,sd)[...,18].any(): lst.append(s)
    print(name,"turn possible with shoulder x",lst,flush=True)
