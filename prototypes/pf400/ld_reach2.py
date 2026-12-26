from ld2 import *
for name,L1,L2 in (("standard",225,210),("extended",302,289)):
  for TCP in (146,162):
    print(name,"tool",TCP)
    for k,t in T.items():
        for d in t["dirs"]:
            land=(d[1]!=0)!=(t["long"]=="y"); P=parts(L1,L2,TCP,"landscape" if land else "portrait"); near=t["own"]+t.get("near",[]); res=[]; best=0; raw=0
            for s in range(546,2547,20):
                for a,b in ik(t["p"][0]-TCP*d[0]-s,t["p"][1]-TCP*d[1]-YR,L1,L2):
                    raw+=1; m,ok=pose(P,s,L1,L2,np.array(a),np.array(b),np.array(math.atan2(d[1],d[0])),t["z"]+20,((),(),near,near))
                    if ok and m>=MARG: res.append(s); best=max(best,float(m))
            print(f"  {k:10s} gripper points {d} {'short sides' if land else 'long sides'}: ik {raw}, free at shoulder x {spans(sorted(set(res)),20)} gap {best:.0f}",flush=True)
