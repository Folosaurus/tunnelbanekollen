"""Spelar upp riktiga dagar i appen: bevakningens logg + appens egna ögonblicksbilder, och kollar domen"""
import sys,os,csv,gzip,json,time,collections,datetime as dt; os.environ['TZ']='Europe/Stockholm'; time.tzset(); sys.dont_write_bytecode=True
from playwright.sync_api import sync_playwright as P
R='/home/claude/tunnelbanekollen'; sys.path[:0]=[R+'/skript']; import vakt
A=json.load(open('/tmp/rt/app.json')); pl={k:v[0] for k,v in A['pl'].items()}; st={s[0]:(s[1],s[2]) for s in A['st']}; TT={v:k for k,v in enumerate(A.get('ti',[]))}
def spela(d,h0,h1,app=2400):
    Q=collections.defaultdict(list)
    for r in csv.DictReader(gzip.open(f'/tmp/dw/dagar/{d}.csv.gz','rt')):
        if r['omlopp'][-5] in '012': Q[r['omlopp'],r['tur']].append((int(r['ordning']),r['stopp'],int(r['ankomst'] or 0),int(r['avgang'] or 0),int(r['sedd'] or 0)))
    for v in Q.values(): v.sort()
    a,z=[int(dt.datetime.fromisoformat(f'{d}T{x}').timestamp()) for x in(h0,h1)]; L={}; snap=[]
    for nu in range(a,z+1,60):
        T=[];O=[]
        for (veh,tur),S in Q.items():
            s=[x for x in S if x[4]>=nu and (x[2] or x[3])<=nu+3600]
            if not s: continue
            T.append((veh[-5:],tur,0,[x[:4] for x in s])); O.append(dict(id=tur,veh='90310010025'+veh[-5:],rel=0,s=[dict(q=x[0],id=x[1],a=x[2],d=x[3]) for x in s]))
        if (nu-a)%300==0 and nu<=z-240: vakt.steg(L,nu,{'00001':(nu,'x',59.3,18.0)},T,None,st,pl)
        if nu>=z-app: snap.append(dict(ts=nu,t=O))
    return z,L,snap
JS='''([z,L,snap,D])=>{let T=snap[0]?.ts||z;Date.now=()=>T*1e3;const O=TK.und;O.stor([],T);if(L)O.vakt(L);for(const s of snap){T=s.ts;TK.ext.takeTU(s)}T=z;O.stor(D,T);if(L)O.vakt(L);
 const U=O.kollar(z),f=x=>new Date(x*1e3).toTimeString().slice(0,5);return{rnu:f(O.rnu()),data:O.dataok(),dom:U.map(u=>[u.M[0].d.rubrik,O.dom(u,z).k,O.dom(u,z).tx]),stilla:['G','R','B'].flatMap(c=>O.stilla(c).map(x=>c+' '+x.e.join(' – ')+' '+f(x.sen))),tysta:O.tysta(z).length,vand:['G','R','B'].map(c=>JSON.stringify(O.vander(c,z-3600,z))),statt:O.statt(z).map(x=>x.s+' '+f(x.a)),enst:D.map(d=>O.enst(d)).filter(Boolean).map(e=>[f(e.t),...O.enstTx({...e,l:['14'],a:e.t})])}}'''
m=lambda i,r,x,f,l:dict(id=i,rubrik=r,text=x,cat='',akut=True,fran=f,till=f+9000,linjer=[dict(nummer=n) for n in l])
ts=lambda s:int(dt.datetime.fromisoformat(s).timestamp())
F=[('2026-12-29','15:00','17:20',[('Inställd delsträcka','Mörby centrum - Östermalmstorg kl 16:26 är inställd 2026-12-29 på grund av vagnfel','16:31',['14'])]),
('2026-12-29','15:00','17:20',[('Stopp mellan Mörby centrum och Östermalmstorg','Stopp mellan Mörby centrum och Östermalmstorg på grund av vagnfel','16:31',['14'])]),
('2026-10-23','15:00','16:50',[('Stopp mellan Kista och Hallonbergen','Stopp mellan Kista och Hallonbergen i båda riktningarna för tunnelbanans blå linje 11 på grund av ordningsproblem.','16:27',['11'])]),
('2026-10-23','15:00','17:10',[('Stopp mellan Kista och Hallonbergen','Stopp mellan Kista och Hallonbergen i båda riktningarna för tunnelbanans blå linje 11.','16:27',['11'])]),
('2026-10-23','15:00','17:10',[]),
('2026-10-23','15:30','17:50',[('Stopp mellan Kista och Hallonbergen','Stopp mellan Kista och Hallonbergen i båda riktningarna för tunnelbanans blå linje 11.','16:27',['11'])]),
('2026-12-29','18:00','20:30',[]),('2026-12-28','03:40','06:00',[]),('2026-12-27','08:30','10:30',[])]
with P() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
    for d,h0,h1,M in F[int(sys.argv[1]) if len(sys.argv)>1 else 0:]:
        z,L,snap=spela(d,h0,h1); D=[m(str(i),r,x,ts(f'{d}T{t}'),l) for i,(r,x,t,l) in enumerate(M)]
        for namn,args in(('båda',[z,L,snap,D]),('bara appen',[z,None,snap,D]),('bara bevakningen',[z,L,[],D])):
            c=b.new_context(viewport={'width':390,'height':1300},timezone_id='Europe/Stockholm'); g=c.new_page(); g.on('pageerror',lambda e:print('ERR',e)); g.route('**/*',lambda r:r.abort() if r.request.url.startswith('http') else r.continue_()); g.goto('file:///home/claude/Tunnelbanekollen.html'); g.wait_for_timeout(700)
            r=g.evaluate(JS,args); print(d,h1,namn,json.dumps(r if namn=='båda' else {k:r[k] for k in('rnu','dom','stilla')},ensure_ascii=False)); c.close()
