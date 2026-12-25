"""Gemensamma händelser ur 2024 (KTH) och 2026 (KoDa). Tider i epoksekunder, lokal tid via TZ."""
import duckdb,json,collections,datetime as dt,statistics as S,pickle,glob,os,csv,gzip,sys
pl=json.load(open('/tmp/rt/app.json'))['pl']; AR={k[:4]:v[0] for k,v in pl.items()}
stn=lambda s:AR.get(s[-7:][:4],s[-7:]); pf=lambda s:pl.get(s[-7:],[0,s[-1]])[1]
STAM='Hässelby strand,Hässelby gård,Johannelund,Vällingby,Råcksta,Blackeberg,Islandstorget,Ängbyplan,Åkeshov,Brommaplan,Abrahamsberg,Stora mossen,Alvik,Kristineberg,Thorildsplan,Fridhemsplan,S:t Eriksplan,Odenplan,Rådmansgatan,Hötorget,T-Centralen,Gamla stan,Slussen,Medborgarplatsen,Skanstull,Gullmarsplan'.split(',')
_i=lambda s:STAM.index(s) if s in STAM else 99
def vidare(fr,st,to):
    """True om tåget fortsatte åt samma håll: ny tur men ingen vändning (gröna linjens stam)"""
    return st in STAM and fr!=st!=to and (_i(fr)<_i(st))!=(_i(to)<_i(st))
def pairs(chain,y,E):
    """chain: turer för ett omlopp i tidsordning"""
    for i,A in enumerate(chain):
        B=chain[i+1] if i+1<len(chain) else None; P=chain[i-1] if i else None
        if A['n']<2: continue
        if P is None or A['t0']-P['t1']>=9000 or P['n']<2 and A['t0']-P['t1']>=9000:
            if A['full0']: E.append(dict(y=y,ty='forst',st=A['S0'],a=A['t0'],b=A['t0'],o=A['o'],l=A['line'],pa=A['p0'],x=A['ex'],to=A['S1']))
        if B is None or B['t0']-A['t1']>=18000:
            if A['full1']: E.append(dict(y=y,ty='sist',st=A['S1'],a=A['t1'],b=A['t1'],o=A['o'],l=A['line'],pa=A['p1'],x=A['ex'],fr=A['S0']))
            continue
        g=B['t0']-A['t1']
        if B['n']<2 or g<-120: continue
        if A['full1'] and B['full0'] and A['S1']==B['S0']:
            if vidare(A['S0'],A['S1'],B['S1']): continue
            E.append(dict(y=y,ty='vand',st=A['S1'],a=A['t1'],b=max(B['t0'],A['t1']),o=A['o'],l=A['line'],l2=B['line'],pa=A['p1'],pb=B['p0'],x=A['ex'] or B['ex'],fr=A['S0'],to=B['S1'],t0=A['t0'],t2=B['t1']))
        elif A['full1'] and B['full0'] and g<9000:
            E.append(dict(y=y,ty='flytt',st=A['S1'],st2=B['S0'],a=A['t1'],b=B['t0'],o=A['o'],l=A['line'],fr=A['S0'],to=B['S1']))
def build24():
    c=duckdb.connect('/tmp/kth/m.db',read_only=True)
    R=c.execute("select date,trip_id,o,line,ex,n,q0,q1,s0,s1,qo0,qo1,t0,t1 from t where t0 is not null and t1 is not null order by date,o,t0").fetchall()
    ep=lambda d:int(dt.datetime.strptime(d,'%Y%m%d').timestamp()); E=[];ch=[];k=None
    for d,tr,o,line,ex,n,q0,q1,s0,s1,qo0,qo1,t0,t1 in R:
        b=ep(d); cur=dict(o=o,line=line,ex=ex,n=n,full0=qo0==q0,full1=qo1==q1,S0=stn(s0),S1=stn(s1),p0=pf(s0),p1=pf(s1),t0=b+t0,t1=b+t1)
        if ex and n>=2: E.append(dict(y=24,ty='ex',st=cur['S0'],st2=cur['S1'],a=cur['t0'],b=cur['t1'],o=o,l=line))
        if (d,o)!=k:
            if ch: pairs(ch,24,E)
            ch=[];k=(d,o)
        ch.append(cur)
    pairs(ch,24,E); return E
def build26(mapp='/tmp/kd/dagar'):
    rd=lambda f:csv.DictReader(gzip.open(f,'rt')); T={};LN={};PL={};tider=[]
    for f in sorted(glob.glob(mapp+'/*-??.csv.gz')):
        for r in rd(f.replace('.csv.gz','.plan.csv.gz')): LN[r['tur']]=r['linje']; PL[r['tur']]=(r['fran'],r['till'])
        tider+= [int(r['tid']) for r in rd(f.replace('.csv.gz','.tider.csv.gz'))]
        for r in rd(f):
            if r['typ']=='3': continue
            k=(r['omlopp'][1:],r['tur'] or 'x'+r['starttid']+r['stopp'],r['datum']); q=int(r['ordning']); t=T.setdefault(k,{'typ':r['typ'],'s':{}})
            a=int(r['ankomst']) if r['ankomst'] else None; dd=int(r['avgang']) if r['avgang'] else None; old=t['s'].get(q)
            if old is None or int(r['sedd'])>=old[3]: t['s'][q]=(r['stopp'],a,dd,int(r['sedd']),r['starttid'])
    C=collections.defaultdict(list); E=[]
    for (o,tur,sd),t in T.items():
        qs=sorted(t['s']); a=t['s'][qs[0]]; z=t['s'][qs[-1]]; t0=a[2] or a[1]; t1=z[1] or z[2]
        if not t0 or not t1: continue
        ex=t['typ']=='1' or tur not in PL; p=PL.get(tur)
        st0=None
        if a[4]:
            try:
                h,m,s=map(int,a[4].split(':')); d0=dt.datetime.fromtimestamp(t0); st0=int(d0.replace(hour=h%24,minute=m,second=s).timestamp())
                if st0-t0>43200: st0-=86400
                if t0-st0>43200: st0+=86400
            except Exception: st0=None
        cur=dict(o=o,line=LN.get(tur,''),ex=ex,n=len(qs),q=qs[0],full0=(a[0]==p[0]) if p else True,full1=(z[0]==p[1]) if p else True,S0=stn(a[0]),S1=stn(z[0]),p0=pf(a[0]),p1=pf(z[0]),t0=t0,t1=t1,st0=st0)
        if ex and len(qs)>=2: E.append(dict(y=26,ty='ex',st=cur['S0'],st2=cur['S1'],a=t0,b=t1,o=o,l=''))
        C[o].append(cur)
    for o,L in C.items():
        L.sort(key=lambda x:(x['t0'],x['t1']))
        # rangering: enstopps-extratur ut (ordning 1). Tillbaka = enstopps-extratur in (ordning 2) eller nästa tur från samma station
        for i,A in enumerate(L):
            if not(A['ex'] and A['n']==1 and A['q']<=1): continue
            X=L[i+1] if i+1<len(L) else None; prev=next((x for x in reversed(L[:i]) if x['n']>1),None); ln_=prev['line'] if prev else ''
            if X and X['S0']==A['S0'] and X['S1' if X['n']==1 else 'S0']==A['S0'] and not(X['n']==1 and X['q']<=1):
                tb=X['t1'] if X['n']==1 else X['t0']
                if 0<=tb-A['t0']<108000: E.append(dict(y=26,ty='shunt',st=A['S0'],a=A['t0'],b=tb,o=o,l=ln_,pa=A['p0'],pb=X['p1'] if X['n']==1 else X['p0'])); continue
            E.append(dict(y=26,ty='ut',st=A['S0'],a=A['t0'],b=A['t0'],o=o,l=ln_,pa=A['p0'],nx=X['S0'] if X else ''))
        pairs([x for x in L if x['n']>1],26,E)
    tider.sort(); return E,tider
if __name__=='__main__':
    if 'y24' in sys.argv: E=build24(); pickle.dump(E,open('/tmp/kth/e24.pkl','wb')); print(24,len(E),collections.Counter(e['ty'] for e in E))
    E,t=build26(); pickle.dump((E,t),open('/tmp/kth/e26.pkl','wb')); print(26,len(E),collections.Counter(e['ty'] for e in E),len(glob.glob('/tmp/kd/dagar/*-??.csv.gz')),'dagar')
    V=collections.defaultdict(list)
    for e in E:
        if e['ty'] in('vand','shunt'): V[e['ty'],e['st']].append(e)
    for s,v in sorted(V.items(),key=lambda x:-len(x[1])):
        g=[(e['b']-e['a'])/60 for e in v]; print(f"{s[0]:6}{s[1]:20}{len(v):6} median {S.median(g):5.1f} >=25: {sum(x>=25 for x in g):4} spår {collections.Counter((e['pa'],e['pb']) for e in v).most_common(4)}")
    for ty in('ex','forst','sist','ut','flytt'): print(ty,collections.Counter((e['st'],e.get('st2','')) for e in E if e['ty']==ty).most_common(30))
