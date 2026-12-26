"""Builds docs/lab-view.html, one file that works without internet. Run: python build.py
Sources: src/ (page, facts, program), plan/ (folding paths of the arm, made by plan/plan.py), and the two versions of the room
in prototypes/container-room (layout_g.json is the main one) with their comparison (compare.py)."""
import json,re,os,sys
sys.dont_write_bytecode=True
R=os.path.dirname(os.path.abspath(__file__)); rd=lambda p:open(os.path.join(R,p),encoding='utf8').read()
PROTO=os.path.join(R,'..','..','..','..','prototypes'); sys.path.insert(0,os.path.join(PROTO,'container-room'))
import compare
G=json.loads(rd(os.path.join(PROTO,'pf400','run','geom.json')))
rnd=lambda v:[[round(a,1) for a in p] for p in v]
def version(k):
    L=json.loads(rd(os.path.join(PROTO,'container-room',f'layout_{k}.json'))); P=json.loads(rd(f'plan/paths_{k}.json')); X=json.loads(rd(f'plan/extras_{k}.json'))
    return dict(room=L['room'],rail=L['rail'],arm=L['arm'],boxes=L['boxes'],stations=L['stations'],extras=X,fold=P['home'],
     paths=[dict(station=p['station'],dir=p['dir'],s=w['s'],side=w['sg'],air=round(min(w['air_in'],w['air_fold'])),way=w['way']) for p in P['paths'] for w in p['ways']])
def comparison():
    S={k:compare.load(k) for k in 'fg'}; out=[]
    for n,j in compare.JOBS.items():
        name=re.sub(r'\brobot\b','pipetting robot',n); row=dict(name=name[0].upper()+name[1:])
        for k in 'fg':
            r=[compare.leg(S[k],*x) for x in j[k][0]]; turns=sum(c[2] for c in r)
            row[k]=dict(rail=round(sum(c[0] for c in r)),height=round(sum(c[1] for c in r)),moves=len(r)+turns,turns=turns,own=j[k][1])
        out.append(row)
    return out
D=dict(versions={k:version(k) for k in 'gf'},compare=comparison(),
 outline=dict(col=rnd(G['col']),link2=rnd(G['link2']),body=rnd(G['grip']['85.5']['PreciseFlex400_gripper_body'])))
ic=''.join('<symbol id="i-%s" viewBox="0 0 256 256">%s</symbol>'%(n,re.search(r'<svg[^>]*>(.*)</svg>',rd(f'icons/{n}.svg'),re.S)[1]) for n in ('play','pause','stop','sun','moon'))
h=rd('src/page.html')
for k,v in dict(ICONS=ic,DATA=json.dumps(D,separators=(',',':')).replace('</','<\\/'),VERSION=json.loads(rd('pkg/package/package.json'))['version'],LICENSE=rd('pkg/package/LICENSE').strip().replace('--','- -'),THREE=rd('src/three.bundle.js').strip(),FACTS=rd('src/facts.js').strip(),APP=rd('src/app.js').strip(),SHELL=rd('src/shell.js').strip()).items(): h=h.replace('@@'+k+'@@',v)
o=os.path.join(R,'..','..','..','..','docs','lab-view.html')
open(o,'w',encoding='utf8',newline='\n').write(h); print(os.path.getsize(o))
