import json,struct,sys,math,os
def quat(q):
    x,y,z,w=q
    return [[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]
def local(n):
    if 'matrix' in n:
        m=n['matrix']; return [[m[c*4+r] for c in range(4)] for r in range(4)]
    t=n.get('translation',[0,0,0]); s=n.get('scale',[1,1,1]); r=quat(n.get('rotation',[0,0,0,1]))
    return [[r[i][j]*s[j] for j in range(3)]+[t[i]] for i in range(3)]+[[0,0,0,1]]
def mul(a,b): return [[sum(a[i][k]*b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]
def load(p):
    b=open(p,'rb').read(); assert b[:4]==b'glTF'
    ln,ty=struct.unpack('<II',b[12:20]); d=json.loads(b[20:20+ln]); bin_=b[20+ln+8:]
    return d,bin_
def verts(d,bin_,acc):
    a=d["accessors"][acc]; l,h=a["min"],a["max"]
    return [(x,y,z) for x in (l[0],h[0]) for y in (l[1],h[1]) for z in (l[2],h[2])]
def verts_old(d,bin_,acc):
    a=d['accessors'][acc]; bv=d['bufferViews'][a['bufferView']]
    off=bv.get('byteOffset',0)+a.get('byteOffset',0); st=bv.get('byteStride',12)
    assert a['componentType']==5126
    return [struct.unpack_from('<3f',bin_,off+i*st) for i in range(a['count'])]
def measure(p):
    d,bin_=load(p); out=[]; I=[[1.0*(i==j) for j in range(4)] for i in range(4)]
    lo=[1e9]*3; hi=[-1e9]*3; tris=0
    def walk(i,m,depth):
        nonlocal tris
        n=d['nodes'][i]; m=mul(m,local(n)); nl=[1e9]*3; nh=[-1e9]*3; nt=0; mats=[]
        if 'mesh' in n:
            for pr in d['meshes'][n['mesh']]['primitives']:
                cnt=d['accessors'][pr['indices']]['count'] if 'indices' in pr else d['accessors'][pr['attributes']['POSITION']]['count']
                nt+=cnt//3
                if 'material' in pr: mats.append(d['materials'][pr['material']].get('name'))
                for v in verts(d,bin_,pr['attributes']['POSITION']):
                    w=[1000*(m[r][0]*v[0]+m[r][1]*v[1]+m[r][2]*v[2]+m[r][3]) for r in range(3)]
                    for k in range(3): nl[k]=min(nl[k],w[k]); nh[k]=max(nh[k],w[k])
            for k in range(3): lo[k]=min(lo[k],nl[k]); hi[k]=max(hi[k],nh[k])
            tris+=nt
        out.append(('  '*depth+str(n.get('name')),nt,mats,[round(x,1) for x in nl] if nt else None,[round(x,1) for x in nh] if nt else None))
        for c in n.get('children',[]): walk(c,m,depth+1)
    for r in d['scenes'][d.get('scene',0)]['nodes']: walk(r,I,0)
    return dict(asset=d['asset'],ext=d.get('extensionsUsed'),anim=len(d.get('animations',[])),lo=lo,hi=hi,tris=tris,nodes=out,extras=d.get('extras'),nmesh=len(d.get('meshes',[])),bytes=os.path.getsize(p))
if __name__=='__main__':
    for p in sys.argv[1:]:
        m=measure(p); print('==',os.path.basename(p),m['bytes'],'B',m['asset'],'ext',m['ext'],'anim',m['anim'])
        print('  size',[round(h-l,1) for l,h in zip(m['lo'],m['hi'])],'min',[round(x,1) for x in m['lo']],'max',[round(x,1) for x in m['hi']],'tris',m['tris'],'extras',m['extras'])
        for n in m['nodes'][:40]: print('   ',*n)
