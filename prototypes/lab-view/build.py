import json,re,os,sys
R=os.path.dirname(os.path.abspath(__file__)); rd=lambda p:open(os.path.join(R,p),encoding='utf8').read()
L=json.loads(rd('../container-room/layout_f.json')); P=json.loads(rd('plan/paths.json')); G=json.loads(rd('../pf400/run/geom.json')); X=json.loads(rd('plan/extras.json'))
rnd=lambda v:[[round(a,1) for a in p] for p in v]
D=dict(room=L['room'],rail=L['rail'],arm=L['arm'],boxes=L['boxes'],stations=L['stations'],extras=X,fold=P['home'],
 paths=[dict(station=p['station'],dir=p['dir'],s=w['s'],side=w['sg'],air=round(min(w['air_in'],w['air_fold'])),way=w['way']) for p in P['paths'] for w in p['ways']],
 outline=dict(col=rnd(G['col']),link2=rnd(G['link2']),body=rnd(G['grip']['85.5']['PreciseFlex400_gripper_body'])))
ic=''.join('<symbol id="i-%s" viewBox="0 0 256 256">%s</symbol>'%(n,re.search(r'<svg[^>]*>(.*)</svg>',rd(f'icons/{n}.svg'),re.S)[1]) for n in ('play','pause','stop','sun','moon'))
h=rd('src/page.html')
for k,v in dict(ICONS=ic,DATA=json.dumps(D,separators=(',',':')).replace('</','<\\/'),VERSION=json.loads(rd('pkg/package/package.json'))['version'],LICENSE=rd('pkg/package/LICENSE').strip().replace('--','- -'),THREE=rd('src/three.bundle.js').strip(),FACTS=rd('src/facts.js').strip(),APP=rd('src/app.js').strip()).items(): h=h.replace('@@'+k+'@@',v)
o=os.path.join(R,'..','..','docs','lab-view.html')
open(o,'w',encoding='utf8',newline='\n').write(h); print(os.path.getsize(o))
