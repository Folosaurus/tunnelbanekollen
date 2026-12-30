"""Hela dygn genom bevakningen: hur ofta säger appen att tågen står stilla utan att SL skrivit något? Ska vara nästan aldrig"""
import sys; sys.argv=['x','99']; exec(open('/home/claude/s/rortest.py').read().split("with P() as p:")[0])
def dygn(d):
    Q=collections.defaultdict(list); d2=(dt.date.fromisoformat(d)+dt.timedelta(1)).isoformat()
    for r in csv.DictReader(gzip.open(f'/tmp/dw/dagar/{d}.csv.gz','rt')):
        if r['omlopp'][-5] in '012': Q[r['omlopp'][-5:],r['tur']].append((int(r['ordning']),r['stopp'],int(r['ankomst'] or 0),int(r['avgang'] or 0),int(r['sedd'] or 0)))
    for v in Q.values(): v.sort()
    L={}; ut=[]
    for nu in range(ts(f'{d}T04:00'),ts(f'{d2}T02:30'),300):
        T=[(i,tur,0,[x[:4] for x in S if x[4]>=nu and (x[2] or x[3])<=nu+3600]) for (i,tur),S in Q.items()]; T=[x for x in T if x[3]]
        vakt.steg(L,nu,{'00001':(nu,'x',59.3,18.0)},T,None,st,pl)
        if nu%600==0: ut.append(json.loads(json.dumps(dict(t=nu,seg=L['seg'],segf=L['segf']))))
    return ut
with P() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox']); tot=0
    for d in ['2026-12-14','2026-12-16','2026-12-18','2026-12-19','2026-12-20','2026-12-24','2026-12-25','2026-12-27','2026-12-28','2026-12-29']:
        U=dygn(d); g=b.new_page(timezone_id='Europe/Stockholm'); g.on('pageerror',lambda e:print('ERR',e)); g.route('**/*',lambda r:r.abort() if r.request.url.startswith('http') else r.continue_()); g.goto('file:///home/claude/Tunnelbanekollen.html'); g.wait_for_timeout(700)
        R=g.evaluate("U=>{const o=[],f=x=>new Date(x*1e3).toTimeString().slice(0,5);for(const s of U){Date.now=()=>s.t*1e3;TK.und.vakt({...s,tag:{}});if(!TK.und.dataok()){o.push([s.t,f(s.t),'DATA','']);continue}for(const c of['G','R','B'])for(const x of TK.und.stilla(c))if(x.n>1)o.push([s.t,f(s.t),c,x.e.join(' – ')+' sen '+f(x.sen)])}return o}",U)
        A=json.load(open(f'/tmp/dw/larm/{d}.larm.json')); NR={'G':{'17','18','19'},'R':{'13','14'},'B':{'10','11'}}; tot+=len(U)
        print(d,len(U),'kollar',len(R),'träffar'); sett=collections.OrderedDict()
        for t,h,c,x in R:
            m=[a['rubrik'] for a in A if c in NR and set(a['linjer'])&NR[c] and a['fran']-900<=t<=a['till']+2700 and not any(w in a['rubrik'].lower() for w in('hiss','entré','rulltrapp'))]
            sett.setdefault((c,x.split(' sen')[0],m[0] if m else 'INGET MEDDELANDE'),[]).append(h)
        for k,v in sett.items(): print('  ',*k,v[0],v[-1],len(v))
        g.close()
