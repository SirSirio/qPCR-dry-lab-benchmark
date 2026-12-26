"""Builds the 3D page of the lab. The page has two modes, made from the same sources:
  the tour   docs/lab-view.html, one file that works without internet. Run: python build.py
  live       html(live={"room": "g", "ws": "/ws"}): the same room, and it follows a run. The server of the run sends it.
Only the live page holds the code that connects to a server, so a file opened from docs/ can never try to connect.
Sources: src/ (page, facts, program, live mode), live_places.json (where the places of an experiment are in the room), plan/
(folding paths of the arm, made by plan/plan.py), and the two versions of the room in prototypes/container-room (layout_g.json
is the main one) with their comparison (compare.py)."""
import json,re,os,sys
sys.dont_write_bytecode=True
R=os.path.dirname(os.path.abspath(__file__)); rd=lambda p:open(os.path.join(R,p),encoding='utf8').read()
PROTO=os.path.join(R,'..','..','..','..','prototypes'); sys.path.insert(0,os.path.join(PROTO,'container-room'))
import compare
DOCS_PAGE=os.path.join(R,'..','..','..','..','docs','lab-view.html')
rnd=lambda v:[[round(a,1) for a in p] for p in v]
as_json=lambda d:json.dumps(d,separators=(',',':')).replace('</','<\\/')
def layout(k): return json.loads(rd(os.path.join(PROTO,'container-room',f'layout_{k}.json')))
def version(k):
    L=layout(k); P=json.loads(rd(f'plan/paths_{k}.json')); X=json.loads(rd(f'plan/extras_{k}.json'))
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
def lab_data():
    G=json.loads(rd(os.path.join(PROTO,'pf400','run','geom.json')))
    return dict(versions={k:version(k) for k in 'gf'},compare=comparison(),
     outline=dict(col=rnd(G['col']),link2=rnd(G['link2']),body=rnd(G['grip']['85.5']['PreciseFlex400_gripper_body'])))

def live_places(k):
    """The places of an experiment in room k: {name: machine in the picture, text for the player, point (x, y, height of the seat)}."""
    table=json.loads(rd('live_places.json')); L=layout(k); out={}
    for name,p in {**table['both rooms'],**table['room '+k]}.items():
        if 'station' in p:
            s=next(s for s in L['stations'] if s['station']==p['station']); point=[*s['plate_centre'],s['seat_height']]
        else:                                     # a tray that the arm does not reach: the plate stands in its middle
            b=next(b for b in L['boxes'] if b['id']==p['tray']); point=[b['x']+b['w']/2,b['y']+b['d']/2,b['z']+b['h']]
        if 'plate_lies_at' in p: point[2]=p['plate_lies_at']
        out[name]=dict(p,point=point)
    return out

def html(live=None):
    """The page as text. live: None for the tour, or {"room": "g" or "f", "ws": path of the websocket on the same server}."""
    ic=''.join('<symbol id="i-%s" viewBox="0 0 256 256">%s</symbol>'%(n,re.search(r'<svg[^>]*>(.*)</svg>',rd(f'icons/{n}.svg'),re.S)[1]) for n in ('play','pause','stop','sun','moon'))
    parts=dict(LIVE_STYLE='',LIVE_BODY='',LIVE_SCRIPT='',ICONS=ic,DATA=as_json(lab_data()),VERSION=json.loads(rd('pkg/package/package.json'))['version'],
     LICENSE=rd('pkg/package/LICENSE').strip().replace('--','- -'),THREE=rd('src/three.bundle.js').strip(),FACTS=rd('src/facts.js').strip(),APP=rd('src/app.js').strip(),SHELL=rd('src/shell.js').strip())
    if live:
        settings=dict(live,places={k:live_places(k) for k in 'gf'})
        parts.update(LIVE_STYLE=rd('src/live.css'),LIVE_BODY=rd('src/live.html'),
         LIVE_SCRIPT='<script type="application/json" id="live-data">'+as_json(settings)+'</script>\n<script>\n'+rd('src/live_core.js')+rd('src/live.js')+'</script>\n')
    h=rd('src/page.html')
    if live and live['room']=='f': h=h.replace('value="g" checked','value="g"').replace('name="version" value="f"','name="version" value="f" checked')
    for k,v in parts.items(): h=h.replace('@@'+k+'@@',v)
    return h

if __name__=='__main__':
    open(DOCS_PAGE,'w',encoding='utf8',newline='\n').write(html()); print(os.path.getsize(DOCS_PAGE))
