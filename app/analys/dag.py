"""Dagssammanfattningar: vad som stack ut varje dag, jämfört med vad som är normalt på samma plats."""
import pickle,collections,datetime as dt,statistics,json,math
_ST={s[0]:(s[1],s[2]) for s in json.load(open('/tmp/rt/app.json'))['st']}
def km(a,b):
    if a not in _ST or b not in _ST: return 0
    p,q=_ST[a],_ST[b]; return 111.32*math.hypot(p[0]-q[0],(p[1]-q[1])*math.cos(math.radians(p[0])))
def sd(t): return (dt.datetime.fromtimestamp(t)-dt.timedelta(hours=3)).date()
def bucket(t):
    a=dt.datetime.fromtimestamp(t); return (sd(t).weekday()>4, a.hour//6)
def pct(v,p): v=sorted(v); return v[min(len(v)-1,int(len(v)*p))]
def build(src='/tmp/kth/e26.pkl',out='/tmp/rt/dag.json'):
    import era; P,spec=era.eras(); e=[]; D={}
    for i,(a,b) in enumerate(reversed(P)):       # nyaste tidtabellen först, perioderna blandas aldrig
        J=period(src,a,b,spec)
        for d,x in J.pop('d').items(): x['i']=i; D[d]=x; x.update({'sp':1} if dt.date.fromisoformat(d) in spec else {})
        J['f'],J['z']=a.isoformat(),b.isoformat(); e.append(J)
    J=dict(e=e,d=D); json.dump(J,open(out,'w'),ensure_ascii=False,separators=(',',':')); return J
def period(src,fr,to,spec,top=22):
    from fas import fas; E,_=pickle.load(open(src,'rb')); fas(E)
    for e in E: e['b']=max(e['a'],e['b']); e['d']=sd(e['a']).isoformat(); e['m']=(e['b']-e['a'])/60
    E=[e for e in E if fr.isoformat()<=e['d']<=to.isoformat()]; sp={d.isoformat() for d in spec}
    days=sorted({e['d'] for e in E}); nd=len(days)
    # en dag räknas bara om den har en hel dags data (minst hälften av mediandagens händelser)
    per=collections.Counter(e['d'] for e in E); med=statistics.median(per.values()); days=[d for d in days if per[d]>=med*.5]; nd=len(days); ok=set(days)
    E=[e for e in E if e['d'] in ok]
    wk={d:dt.date.fromisoformat(d).weekday()>4 for d in days}; nwk={True:sum(wk.values()),False:nd-sum(wk.values())}
    # normalvärden
    V=collections.defaultdict(list); VS=collections.defaultdict(list)
    for e in E:
        if e['d'] in sp: continue
        if e['ty']=='vand' and e['m']<180: V[(e['st'],)+bucket(e['a'])].append(e['m']); VS[e['st']].append(e['m'])
        if e['ty']=='shunt': VS['sh',e['st']].append(e['m'])
    def norm(e):
        v=V.get((e['st'],)+bucket(e['a']),[])
        if len(v)<25: v=VS.get(e['st'],[])
        return (statistics.median(v),pct(v,.9),len(v)) if len(v)>=12 else None
    DAYS=collections.defaultdict(set); CNT=collections.defaultdict(collections.Counter); PAIR=collections.defaultdict(set)
    for e in E:
        DAYS[e['ty'],e['st']].add(e['d']); CNT[e['ty'],e['st']][e['d']]+=1
        if 'st2' in e: PAIR[e['ty'],e['st'],e['st2']].add(e['d'])
    def normcount(ty,st,d):
        v=[CNT[ty,st].get(x,0) for x in days if wk[x]==wk[d] and x not in sp]; return statistics.median(v) if v else 0
    LD=collections.defaultdict(set)
    for e in E:
        if e['ty']=='vand' and e['m']>=25: LD[(e['st'],)+bucket(e['a'])].add(e['d'])
    # ---- återkommande mönster: samma sak, samma plats, samma klockslag, vissa veckodagar ----
    smin=lambda x:((dt.datetime.fromtimestamp(x)-dt.timedelta(hours=3)).hour*60+(dt.datetime.fromtimestamp(x)-dt.timedelta(hours=3)).minute)
    wdy=lambda d:dt.date.fromisoformat(d).weekday(); WDN=[sum(1 for d in days if wdy(d)==w and d not in sp) for w in range(7)]
    mode=lambda v:collections.Counter(x for x in v if x not in('',None)).most_common(1)[0][0] if any(x not in('',None) for x in v) else ''
    cand=collections.defaultdict(list)
    for e in E:
        ty=e['ty']; k=None
        if e['d'] in sp: continue
        if ty=='vand':
            n=norm(e); e['_n']=n and n[0]
            if e['m']>=25 or (n and e['m']>=max(n[0]*1.6,n[0]+5)): k=('v',e['st'],e.get('l',''))
        if k: e['_s']=smin(e['a']); cand[k].append(e)
    PT=[]
    for k,L in cand.items():
        L.sort(key=lambda e:e['_s']); cl=[[L[0]]]
        for e in L[1:]:
            if e['_s']-cl[-1][-1]['_s']>6 or e['_s']-cl[-1][0]['_s']>16: cl.append([e])
            else: cl[-1].append(e)
        for c in cl:
            dates=sorted({e['d'] for e in c})
            if len(dates)<3: continue
            wd=[0]*7
            for d in dates: wd[wdy(d)]+=1
            rate=[wd[w]/WDN[w] if WDN[w] else 0 for w in range(7)]
            strong=[w for w in range(7) if rate[w]>=0.6 and wd[w]>=2]; weak=[w for w in range(7) if rate[w]<=0.25]
            if min(WDN)<3:   # få dagar: vardagar och helg som grupper
                ha,hh=sum(wd[:5]),sum(wd[5:]); A=ha>=3 and ha/max(1,sum(WDN[:5]))>=.6; B=hh>=3 and hh/max(1,sum(WDN[5:]))>=.6
                if not(A or B): continue
                g='d' if A and B else 'a' if A else 'h'
            elif len(strong)==7: g='d'
            elif set(strong)>={0,1,2,3,4} and 5 in weak and 6 in weak: g='a'
            elif set(strong)=={5,6} and all(w in weak for w in range(5)): g='h'
            elif strong and all(w in strong or w in weak for w in range(7)): g='v'
            elif len(dates)>=max(4,0.15*nd): g='o'
            else: continue
            md=statistics.median(e['m'] for e in c); kind={'x':'extra','t':'tom','r':'rang'}.get(k[0]) or ('stod' if md>=25 else 'lang')
            nn=[e['_n'] for e in c if e.get('_n')]
            p=dict(k=kind,s=k[1],t=(int(statistics.median(e['_s'] for e in c))+180)%1440,wd=wd,n=len(dates),md=round(md,1),g=g,f=dates[0],z=dates[-1])
            if k[0] in('x','t'): p['s2']=k[2]
            for a,b in(('l',mode([e.get('l') for e in c])),('fr',mode([e.get('fr') for e in c])),('to',mode([e.get('to') for e in c])),('pa',mode([e.get('pa') for e in c])),('pb',mode([e.get('pb') for e in c])),('nn',round(statistics.median(nn),1) if nn else ''),('sw',strong if g=='v' else '')):
                if b not in('',None): p[a]=b
            p['q']=[[int(e['a']),int(e['b']-e['a']),e.get('u',0),e.get('i',0),f"{e.get('pa','')}/{e.get('pb','')}"] for e in sorted(c,key=lambda e:-e['a'])[:20]]
            for e in c: e['_p']=len(PT)
            PT.append(p)
    REC=collections.defaultdict(list)
    for e in E:
        if '_p' in e:
            p=PT[e['_p']]
            if p['k'] in('lang','stod','rang') or p['g'] in('v','o'): REC[e['d']].append([e['_p'],int(e['a']),round(e['m']),int(e['b']-e['a']),e.get('u',0),e.get('i',0),f"{e.get('pa','')}/{e.get('pb','')}"])
    H=collections.defaultdict(list)
    def add(d,score,k,e,**kw):
        if '_p' in e: return   # återkommande: visas under mönster, inte som avvikelse
        r=dict(k=k,sc=round(score,2),s=e['st'],a=int(e['a']),b=int(e['b']),o=e.get('o',''),l=e.get('l','')); r.update({x:y for x,y in kw.items() if y not in('',None)}); H[d].append(r)
    for e in E:
        d,ty=e['d'],e['ty']
        if ty=='vand':
            n=norm(e)
            if e['m']>=25:
                tb=len(LD[(e['st'],)+bucket(e['a'])])/max(1,nwk[wk[d]])   # andel dagar det händer här vid samma tid på dygnet
                if tb<0.15 or '_p' not in e: add(d,3+min(4,e['m']/60)-tb*4,'stod',e,pa=e['pa'],pb=e['pb'],fr=e.get('fr'),to=e.get('to'),u=e['u'],i=e['i'],n=n and round(n[0],1),sh=len(LD[(e['st'],)+bucket(e['a'])]))
            elif n and e['m']>=max(n[1]+3,n[0]*1.6,n[0]+5):
                add(d,1+(e['m']-n[1])/max(n[0],4),'lang',e,pa=e['pa'],pb=e['pb'],fr=e.get('fr'),to=e.get('to'),u=e['u'],i=e['i'],n=round(n[0],1))
    # ovanlig plats och ovanligt många, per dag och station
    for (ty,st),c in CNT.items():
        if ty not in('vand','sist'): continue
        share=len(DAYS[ty,st])/nd
        for d,n in c.items():
            ev=sorted((e for e in E if e['d']==d and e['ty']==ty and e['st']==st),key=lambda e:e['a']) if (share<=0.15 or n>=8) else []
            if not ev: continue
            m=normcount(ty,st,d)
            if share<=0.15 and ty in('vand','forst','sist'):
                r=dict(k='plats',sc=round(4+min(4,n/6)+(0.15-share)*10,2),s=st,a=int(ev[0]['a']),b=int(ev[-1]['a']),o='',l=ev[0].get('l',''),ty=ty,c=n,sh=len(DAYS[ty,st]))
                if ty=='vand': r['md']=round(statistics.median(e['m'] for e in ev),1)
                H[d].append(r)
            elif ty in('vand','ut','ex') and n>=2*m+8:
                H[d].append(dict(k='manga',sc=round(2+min(4,(n-m)/max(m,5)),2),s=st,a=int(ev[0]['a']),b=int(ev[-1]['a']),o='',l='',ty=ty,c=n,n=round(m)))
    # ovanligt få: tyder på störning eller avstängning
    for (ty,st),c in CNT.items():
        if ty!='vand': continue
        for d in days:
            m=normcount(ty,st,d); n=c.get(d,0)
            if m>=20 and n<=m*0.4:
                H[d].append(dict(k='fa',sc=round(2+min(3,(m-n)/m*3),2),s=st,a=0,b=0,o='',l='',ty=ty,c=n,n=round(m)))
    out_={}
    tot=collections.defaultdict(collections.Counter)
    for e in E: tot[e['d']][e['ty']]+=1
    medtot={w:[statistics.median([tot[d][k] for d in days if wk[d]==w and d not in sp] or [0]) for k in('vand','ex','shunt','ut')] for w in(False,True)}
    for d in days:
        h=sorted(H[d],key=lambda r:-r['sc']); 
        # högst tre av samma slag per station, så listan inte fylls av samma sak
        seen=collections.Counter(); keep=[]
        for r in h:
            seen[r['k'],r['s']]+=1
            if seen[r['k'],r['s']]<=3: keep.append(r)
        out_[d]=dict(t=[tot[d][k] for k in('vand','ex','shunt','ut')],x=len(H[d]),sc=round(sum(r['sc'] for r in keep[:10]),1),h=[{k:v for k,v in r.items() if k!='sc'} for r in keep[:top]],r=sorted(REC[d],key=lambda x:x[1]))
    bas={s:[round(statistics.median(v),1),round(pct(v,.9),1)] for s,v in VS.items() if isinstance(s,str) and len(v)>=12}
    import vp; J=dict(vp=vp.build(src,fr,to,spec),nd=nd,med=medtot[False],medh=medtot[True],bas=bas,d=out_,p=PT,wdn=WDN)
    return J
if __name__=='__main__': print([(e['f'],e['z'],e['nd'],len(e['p']),len(e['vp']['p'])) for e in build()['e']])
