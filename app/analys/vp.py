"""Vändplatser: var tåg vänder, när det återkommer och hur länge de står. Bara vändningar (sista ankomst till nästa avgång)."""
import pickle,collections,datetime as dt,statistics as S,json
ORD={'Kungsträdgården','Hjulsta','Akalla','Norsborg','Ropsten','Fruängen','Mörby centrum','Skarpnäck','Farsta strand','Hagsätra','Hässelby strand'}
H3=dt.timedelta(hours=3); q=lambda v,p:sorted(v)[min(len(v)-1,int(len(v)*p))]
def build(src='/tmp/kth/e26.pkl',fr=None,to=None,spec=()):
    from fas import fas; E,_=pickle.load(open(src,'rb')); fas(E)
    for e in E: e['D']=dt.datetime.fromtimestamp(e['a'])-H3
    if fr: E=[e for e in E if fr<=e['D'].date()<=to]
    per=collections.Counter(e['D'].date() for e in E); med=S.median(per.values()); days=sorted(d for d in per if per[d]>=med*.5); alla=set(days); days=[d for d in days if d not in spec]; ok=set(days); nd=len(days)
    W=[sum(d.weekday()==w for d in days) for w in range(7)]
    P=collections.defaultdict(list); PA=collections.defaultdict(list)
    # få dagar i perioden: slå ihop vardagar respektive helg i stället för enskilda veckodagar
    UN=[[w] for w in range(7)] if min(W)>=3 else [[0,1,2,3,4],[5,6]]; ui={w:i for i,u in enumerate(UN) for w in u}; UW=[sum(W[w] for w in u) for u in UN]; MIN=4 if min(W)>=3 else 3
    for e in E:
        if e['ty']=='vand' and e['D'].date() in alla: (P if e['D'].date() in ok else PA)[e['st']].append((e['D'].date(),e['D'].hour*60+e['D'].minute,max(0,(e['b']-e['a'])/60),e.get('l',''),e.get('fr',''),e.get('to',''),int(e['a']),max(0,int(e['b']-e['a'])),e['u'],e['i'],e.get('pa',''),e.get('pb','')))
    clk=lambda m:(int(m)+180)%1440; mode=lambda v:[a for a,_ in collections.Counter(x for x in v if x).most_common(2)]
    out=[];spor=[]
    for s,L in P.items():
        if s in ORD: continue
        # per veckodag och halvtimme: andel dagar då minst ett tåg vänder
        sl=collections.defaultdict(set)
        for d,t,*_ in L:
            for k in {(t-10)//30,(t+10)//30}: sl[ui[d.weekday()],k].add(d)
        B=[]
        for w in range(len(UN)):
            on=[k for k in range(-1,49) if UW[w]>=3 and len(sl[w,k])/UW[w]>=.6]; run=[]
            for k in on:
                if run and k-run[-1][1]<=2: run[-1][1]=k
                else: run.append([k,k])
            for a,b in run:
                x=[e for e in L if ui[e[0].weekday()]==w and a*30-10<=e[1]<=b*30+40]; by=collections.defaultdict(list)
                for e in x: by[e[0]].append(e[1])
                B.append((w,S.median(min(v) for v in by.values()),S.median(max(v) for v in by.values())))
        G=[]
        for w,a,b in B:
            g=next((g for g in G if UN[w][0] not in g['w'] and abs(g['a']-a)<=25 and abs(g['b']-b)<=25),None)
            if g: g['w']+=UN[w]
            else: G.append(dict(w=list(UN[w]),a=a,b=b))
        used=set()
        for g in G:
            ws=set(g['w']); D=[d for d in days if d.weekday() in ws]; x=[e for e in L if e[0].weekday() in ws and g['a']-15<=e[1]<=g['b']+15]; hit={e[0] for e in x}
            if len(hit)<MIN or len(hit)/len(D)<.6: continue
            used|=set(x); by=collections.Counter(e[0] for e in x); m=[e[2] for e in x]
            r=dict(s=s,w=sorted(ws),a=clk(g['a']),b=clk(g['b']),n=len(hit),av=len(D),c=round(S.median(by.values())),md=round(S.median(m)),lo=round(q(m,.1)),hi=round(q(m,.9)),l=[a for a,_ in collections.Counter(e[3] for e in x if e[3]).most_common(3)],fr=mode(e[4] for e in x),to=mode(e[5] for e in x),f=min(hit).isoformat(),z=max(hit).isoformat(),k=[])
            # enskilda klockslag
            x.sort(key=lambda e:e[1]); cl=[]
            for e in x:
                if cl and e[1]-cl[-1][-1][1]<=3 and e[1]-cl[-1][0][1]<=8: cl[-1].append(e)
                else: cl.append([e])
            for c in cl:
                h={e[0] for e in c}
                if len(h)/len(D)>=.6 and len(h)>=MIN: v=[e[2] for e in c]; r['k'].append([clk(S.median(e[1] for e in c)),round(S.median(v)),round(q(v,.1)),round(q(v,.9)),len(h),mode(e[4] for e in c)[:1],mode(e[5] for e in c)[:1],''.join(mode(e[10] for e in c)[:1]),''.join(mode(e[11] for e in c)[:1]),[[*e[6:10],f'{e[10]}/{e[11]}'] for e in sorted(c,key=lambda e:-e[6])[:20]]])
            if r['k']: r['snitt']=len(x)/len(D); out.append(r)
        rest=L; dd=collections.defaultdict(list)
        for e in rest: dd[e[0]].append(e)
        if 0: spor.append(dict(s=s,n=len(dd),d=[[d.isoformat(),len(v),clk(min(e[1] for e in v)),clk(max(e[1] for e in v)),round(S.median(e[2] for e in v))] for d,v in sorted(dd.items(),reverse=True)][:12]))
    har={o['s'] for o in out}
    for s in set(P)|set(PA):
        if s in ORD or s in har: continue
        dd=collections.defaultdict(list)
        for e in P.get(s,[])+PA.get(s,[]): dd[e[0]].append(e)
        spor.append(dict(s=s,n=len(dd),d=[[d.isoformat(),len(v),clk(min(e[1] for e in v)),clk(max(e[1] for e in v)),round(S.median(e[2] for e in v))] for d,v in sorted(dd.items(),reverse=True)][:12]))
    tot={s:round(len({(e[0],e[1]) for e in L})/nd,1) for s,L in P.items() if s not in ORD}
    for r in out: r.pop('snitt')
    return dict(tot=tot,nd=nd,f=days[0].isoformat(),z=days[-1].isoformat(),wdn=W,p=out,x=sorted(spor,key=lambda r:-r['n']))
if __name__=='__main__':
    J=build(); print(J['nd'],J['wdn'],J['f'],J['z']); hm=lambda t:'%02d:%02d'%(t//60,t%60)
    for r in J['p']: print(r['s'],''.join('mtotfls'[w] if w in r['w'] else '-' for w in range(7)),hm(r['a']),hm(r['b']),'%d/%d'%(r['n'],r['av']),'st/dag',r['c'],'min',r['md'],r['lo'],r['hi'],r['l'],r['fr'],r['to'],'klockslag',[(hm(k[0]),k[1],k[2],k[3],k[4]) for k in r['k']][:9])
    for r in J['x']: print(r)
