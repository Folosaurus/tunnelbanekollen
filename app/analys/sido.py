"""Återkommande gånger då ett tåg troligen har stått på ett sidospår: var, när, hur länge och vad som talar för det.

Två sorters mönster: 1 = SL rapporterar när tåget lämnade plattformen och kom tillbaka, 2 = tåget bytte spår under vändningen.
Mer än en timme räknas inte: då har tåget med största sannolikhet varit i depå. Undantaget är när SL hade en störning på linjen samtidigt.

Parkerade tåg sänder inget. Därför används vad som händer precis före och efter:
  in  tåget kör utan tur till en plats med sidospår och slutar sända, och inget annat tåg tar vid där
  ut  ett tåg utan tur börjar sända på en plats med sidospår, och inget tåg har slutat sända i närheten
  vs  tåget kom på ett spår och gick från ett annat med samma nummer efter minst 25 minuter
Bort sorteras depåer, slutstationer, nummerbyten, pendling fram och tillbaka och återkommande rutin.
"""
import csv,gzip,json,math,glob,os,collections,bisect,datetime as dt
ds=lambda p,q:math.hypot((p[0]-q[0])*111320,(p[1]-q[1])*56700)
TERM={'Kungsträdgården','Hjulsta','Akalla','Norsborg','Ropsten','Fruängen','Mörby centrum','Skarpnäck','Farsta strand','Hagsätra','Hässelby strand'}
# vid eller nära depå: tåg som dyker upp eller försvinner här kommer troligen från depån. Hökarängen har tunnel till Högdalsdepån
DEPA={'Högdalen','Vällingby','Liljeholmen','Gullmarsplan','Skärmarbrink','Rissne','Midsommarkransen','Hökarängen','Åkeshov','Globen','Axelsberg','Telefonplan','Alby'}
FALT=['o','t0','la0','lo0','tur0','hm','ht','t1','la1','lo1','tur1','sm','st','sla','slo']
def perioder(rader):
    """rader: (omlopp, tid, tur, lat, lon) -> en rad per sammanhängande sändning"""
    P=collections.defaultdict(dict); R=[]
    for o,t,tur,la,lo in rader: P[o][int(t)]=(float(la),float(lo),1 if tur else 0)
    for o,d in P.items():
        v=sorted((t,*x) for t,x in d.items()); k=0
        for i in range(1,len(v)+1):
            if i<len(v) and v[i][0]-v[i-1][0]<=900: continue
            x=v[k:i]; k=i; h=0
            while h<len(x) and not x[h][3]: h+=1
            s=len(x)
            while s and not x[s-1][3]: s-=1
            H,S=x[:h],x[s:]; m=lambda y:round(max(ds(z[1:3],y[0][1:3]) for z in y)) if y else 0
            c=S[0] if S else x[-1]; R.append([o,*x[0],m(H),x[h][0] if h<len(x) else 0,x[-1][0],x[-1][1],x[-1][2],x[-1][3],m(S),c[0],c[1],c[2]])
    return R
def las(mapp):
    V=[]
    for f in sorted(glob.glob(mapp+'/*.per.csv.gz')):
        for r in csv.DictReader(gzip.open(f,'rt')): V.append([r['o'][-5:]]+[float(r[k]) if k in('la0','lo0','la1','lo1','sla','slo') else int(r[k]) for k in FALT[1:]])
    V.sort(key=lambda x:(x[0],x[1])); U=[]
    for x in V:   # samma sändning över ett dygnsskifte
        if U and U[-1][0]==x[0] and x[1]-U[-1][7]<=900:
            p=U[-1]
            if p[10] or x[4] or not x[5] and x[6]: p[11:15]=x[11:15]
            elif x[6]==0: p[11]=round(max(p[11],ds((p[13],p[14]),(x[8],x[9]))))
            else: p[11:15]=x[11:15]
            p[7:11]=x[7:11]
            if not p[6]: p[6]=x[6]
        else: U.append(list(x))
    return U,[os.path.basename(f)[:10] for f in sorted(glob.glob(mapp+'/*.per.csv.gz'))]
LANGA=[]
def build(mapp,t0='',spec=(),larm='',app='/tmp/rt/app.json',ev='/tmp/kth/e26.pkl'):
    A=json.load(open(app)); ST=[(s[0],s[1],s[2]) for s in A['st']]; near=lambda la,lo:min((ds((la,lo),s[1:]),s[0]) for s in ST)
    SPL={s['n'] for s in A['sid'] if s['k'] in('Vändspår','Uppställningsspår')}-TERM-DEPA
    U,dagar=las(mapp) if mapp else ([],[]); D=lambda t:(dt.datetime.fromtimestamp(t)-dt.timedelta(hours=3)).date(); E=[]
    B=sorted(U,key=lambda x:x[1]); bt=[x[1] for x in B]; Z=sorted(U,key=lambda x:x[7]); zt=[x[7] for x in Z]
    def borjar(o,p,a,b,r): return [x for x in B[bisect.bisect_left(bt,a):bisect.bisect_right(bt,b)] if x[0][0]==o[0] and ds((x[2],x[3]),p)<r]
    def slutar(o,p,a,b,r): return [x for x in Z[bisect.bisect_left(zt,a):bisect.bisect_right(zt,b)] if x[0][0]==o[0] and ds((x[8],x[9]),p)<r]
    allin=collections.defaultdict(list)
    for x in U:
        # tåg med tur som tystnar mitt på linjen: tecken på störning
        n=near(x[8],x[9])[1]
        if x[10] and n not in TERM|DEPA|{'Åkeshov','Alvik','Odenplan'}: allin[x[0][0]].append(x[7])
    for l in allin.values(): l.sort()
    stor=lambda o,t:bisect.bisect(allin[o[0]],t+2700)-bisect.bisect_left(allin[o[0]],t-2700)
    if dagar: lo,hi=min(bt)+1800,max(zt)-1800
    # minst nio tåg som tystnar inom 90 sekunder är ett avbrott i själva datan. Upp till åtta händer hela tiden, när turer tar slut
    tyst=lambda t:any(bisect.bisect_right(zt,t+45+d)-bisect.bisect_left(zt,t-45+d)>=9 for d in(-60,0,60))
    # ett tåg som börjar sin tur vid en slutstation längre bort har inte tagit vid här
    SL=[y[1:] for y in ST if y[0] in TERM]; egen=lambda y,p:any(ds((y[2],y[3]),q)<400 and ds(p,q)>1000 for q in SL)
    # störning: klart fler tåg än vanligt tystnar mitt på linjen
    niva={g:sorted(stor(g,t) for t in l) for g,l in allin.items()}; GR={g:max(5,v[int(len(v)*.85)]) for g,v in niva.items() if v}
    if __name__=='__main__': print('störningsgräns',GR,{g:(v[len(v)//2],v[-1]) for g,v in niva.items()})
    # tåg i trafik som bara syns på en kort bit av banan: samma nummer gör samma bit flera varv, eller dyker upp långt därifrån kort efteråt.
    # De har inte stått parkerade
    NR=collections.defaultdict(list); [NR[x[0]].append(x) for x in U]; DP=[d[1:3] for d in A['dep']]+[y[1:] for y in ST if y[0] in TERM|DEPA]
    def varv(x): return any(y is not x and not y[4] and abs(y[1]-x[1])<43200 and ds((y[2],y[3]),(x[2],x[3]))<1200 and ds((y[8],y[9]),(x[8],x[9]))<1500 for y in NR[x[0]])
    def kort(x): return not x[4] and x[7]-x[1]<300 and not any(ds((x[2],x[3]),d)<1500 for d in DP)
    def annan(x): y=min((y for y in NR[x[0]] if y[1]>x[7]),key=lambda y:y[1],default=None); return y and y[1]-x[7]<21600 and ds((y[2],y[3]),(x[8],x[9]))>2000
    def fore_(x): y=max((y for y in NR[x[0]] if y[7]<x[1]),key=lambda y:y[7],default=None); return y and x[1]-y[7]<21600 and ds((x[2],x[3]),(y[8],y[9]))>2000
    for x in U:
        o=x[0]
        if not x[10] and x[11]>700 and x[7]<hi and not tyst(x[7]) and not varv(x) and not kort(x) and not annan(x):
            p=(x[8],x[9]); d,s=near(*p)
            if s in SPL and d<700 and not [y for y in borjar(o,p,x[7]-120,x[7]+900,2500) if y is not x and not egen(y,p)]:
                nx=next((y for y in borjar(o,p,x[7]+900,x[7]+129600,600)),None)
                # samma nummer syns igen i närheten samma pass: då är tåget tillbaka, även om det dyker upp vid nästa station
                sm=next((y for y in borjar(o,p,x[7]+900,x[7]+21600,1500) if y[0]==o),None); till=''
                if sm and (not nx or sm[1]<=nx[1]): nx=sm; till=near(sm[2],sm[3])[1]
                E.append(dict(s=s,ty='in',till=till,a=x[7],b=nx[1] if nx else 0,o=o,o2=nx[0] if nx else '',k=x[12],fr=near(x[13],x[14])[1],st=stor(o,x[7]),m=round(d)))
        if not x[4] and x[1]>lo and (x[5]>700 or x[6]) and not varv(x) and not fore_(x):
            p=(x[2],x[3]); d,s=near(*p)
            if s in SPL and d<700 and not slutar(o,p,x[1]-1800,x[1]+120,2500): E.append(dict(s=s,ty='ut',a=x[1],b=0,o=o,o2='',k=x[6],fr='',st=stor(o,x[1]),m=round(d)))
    # pendling: samma nummer på samma plats flera gånger samma dygn
    c=collections.Counter((e['s'],e['o'],D(e['a'])) for e in E); E=[e for e in E if c[e['s'],e['o'],D(e['a'])]<3]
    # flera tomma tåg på samma linje som tystnar samtidigt är också ett avbrott i datan
    E=[e for e in E if not(e['ty']=='in' and any(g is not e and g['ty']=='in' and g['o']!=e['o'] and g['o'][0]==e['o'][0] and abs(g['a']-e['a'])<150 for g in E))]
    # ut som redan är slutet på ett in räknas en gång
    par={(e['s'],e['b']) for e in E if e['ty']=='in' and e['b']}; E=[e for e in E if not(e['ty']=='ut' and (e['s'],e['a']) in par)]
    ok=[dt.date.fromisoformat(d) for d in dagar if d>=t0 and d not in spec]; tot=collections.Counter(d.weekday() for d in ok); C=collections.defaultdict(list); T=[]
    for e in E:
        if D(e['a']) in ok and e['st']<(GR.get(e['o'][0],9)): m=dt.datetime.fromtimestamp(e['a']); C[e['s'],e['ty']].append(((m.hour*60+m.minute-240)%1440,D(e['a']),e))
    for (s,ty),l in sorted(C.items()):
        l.sort(key=lambda x:x[0]); cl=[]
        for x in l:
            if cl and x[0]-cl[-1][-1][0]<=8 and x[0]-cl[-1][0][0]<=20: cl[-1].append(x)
            else: cl.append([x])
        for c in cl:
            reg,h,v=_reg({x[1] for x in c},tot)
            if reg: T.append([s,ty,(c[len(c)//2][0]+240)%1440,reg,h,v,collections.Counter(x[2]['fr'] for x in c).most_common(1)[0][0]])
    M=monster(A,ev,t0,spec,U,ST) if ev else []
    H=handelser(A,ev,larm,'',M) if ev else []; LR,ld=lasalarm(larm); S={}
    # tomma tåg som släckts ner eller dykt upp vid ett sidospår: hur ofta fanns en störning samtidigt?
    for e in E:
        if e['ty'] not in('in','ut') or dt.datetime.fromtimestamp(e['a']).date().isoformat() not in ld: continue
        k=samtidigt(LR,e['o'],e['a']); r=S.setdefault(e['s'],{}).setdefault(e['ty'],[0,0,0,[]]); r[0]+=1; r[1]+=bool(k)
        if e['ty']=='in' and e['b'] and e['b']-e['a']<=5400: r[2]+=1; r[3].append(round((e['b']-e['a'])/60))
        if k and (e['ty']=='ut' or e['b'] and e['b']-e['a']<=7200): H.append([e['s'],int(e['a']),int(e['b'] or 0),'',e['ty'],'',e['fr'],k['rubrik'][:140],k['text'][:300],int(k['fran']),int(k['till'])])
    for x in S.values():
        for r in x.values(): r[3]=sorted(r[3])[len(r[3])//2] if r[3] else 0
    # särskilda händelser: ett tomt tåg släcktes ner vid ett sidospår och tystnade. Alla sparas, med det SL skrev. Appen visar dem över 20 min först
    X=[]; nst=lambda s:{y[0] for y in ST if ds(y[1:],next(z[1:] for z in ST if z[0]==s))<1200}
    for e in E:
        if e['ty']!='in' or e['s']=='Alvik': continue
        k=samtidigt(LR,e['o'],e['a']); f=None if k else fore(LR,e['o'],e['a'],nst(e['s']))
        X.append([e['s'],int(e['a']),int(e['b'] or 0),e['fr'],e['o'],k['rubrik'][:140] if k else '',[f['rubrik'][:140],int(f['till'])] if f else 0,e['till']])
    # samma plats och samma veckodag, oavsett klockslag. Två gånger: värt att hålla koll på. Tre: mönster
    V=collections.defaultdict(lambda:collections.defaultdict(list)); W=[]
    for e in E:
        if e['ty']=='in' and e['s']!='Alvik' and D(e['a']) in ok and e['st']<GR.get(e['o'][0],9): V[e['s'],D(e['a']).weekday()][D(e['a'])].append(int(e['a']))
    for (s,w),d in sorted(V.items()):
        if len(d)>=2 and len(d)/tot[w]>=.6: W.append([s,w,len(d),tot[w],sorted(min(x) for x in d.values())])
    # akuta störningar i den här tidtabellen, samma rubrik inom en timme slås ihop
    Q=[]
    for r in sorted((r for r in LR if dt.datetime.fromtimestamp(r['fran']).date().isoformat()>=t0),key=lambda r:r['fran']):
        q=next((q for q in Q if q[0]==r['rubrik'][:140] and r['fran']-q[2]<3600),None)
        if q: q[2]=max(q[2],int(r['till'])); q[4]=r['text'][:600]
        else: Q.append([r['rubrik'][:140],int(r['fran']),int(r['till']),sorted(r['linjer']),r['text'][:600]])
    return dict(a=Q,x=sorted(X,key=lambda x:-x[1]),w=W,m=M,t=T,p=len(ok),h=sorted(H,key=lambda x:-x[1])[:60],n=sum(1 for x in LANGA if dt.datetime.fromtimestamp(x).date().isoformat()>=t0),s=S,ld=[min(ld),len(ld)] if ld else ['',0])
def _reg(dagar,tot):
    """vilka veckodagar gäller det? vardagar och helg slås ihop, enskild veckodag kräver tre veckor"""
    wd=collections.Counter(d.weekday() for d in dagar); W=[]
    for g in ((0,1,2,3,4),(5,6)):
        n,v=sum(wd[w] for w in g),sum(tot[w] for w in g)
        if n>=3 and v and n/v>=.6: W+=[w for w in g if tot[w]]
        else: W+=[w for w in g if wd[w]>=3 and wd[w]/tot[w]>=.6]
    return sorted(W),sum(wd[w] for w in W),sum(tot[w] for w in W)
def monster(A,ev,t0,spec,U,ST):
    import pickle,statistics as S
    from fas import fas
    E=pickle.load(open(ev,'rb'))[0]; fas(E); SP={s['n'] for s in A['sid'] if s['k'] in('Vändspår','Uppställningsspår')}-TERM
    D=lambda a:(dt.datetime.fromtimestamp(a)-dt.timedelta(hours=3)).date(); mi=lambda a:(lambda x:x.hour*60+x.minute+x.second/60)(dt.datetime.fromtimestamp(a))
    ok={D(e['a']) for e in E if e['ty']=='vand'}; ok={d for d in ok if t0<=d.isoformat() and d.isoformat() not in spec and d<max(ok)}|{max(ok)} if t0 else ok
    ok={d for d in ok if d.isoformat() not in spec and d.isoformat()>=t0}
    # sista dygnet i arkivet är bara dess första timmar
    n=collections.Counter(D(e['a']) for e in E if e['ty']=='vand'); med=S.median(n[d] for d in ok); ok={d for d in ok if n[d]>med*.5}; tot=collections.Counter(d.weekday() for d in ok); M=[]
    C=collections.defaultdict(list)
    for e in E:
        if e['ty']=='vand' and e['st'] in SP and e.get('pa')!=e.get('pb') and D(e['a']) in ok and 300<=e['b']-e['a']<3600: C[e['st']].append(((mi(e['a'])-180)%1440,D(e['a']),e))
    for s,l in C.items():
        l.sort(key=lambda x:x[0])
        for hg in (0,1):
            cl=[]
            for x in l:
                if (x[1].weekday()>4)!=bool(hg): continue
                if cl and x[0]-cl[-1][-1][0]<=3 and x[0]-cl[-1][0][0]<=6: cl[-1].append(x)
                else: cl.append([x])
            for c in cl:
                reg,h,v=_reg({x[1] for x in c},tot)
                if not reg: continue
                X=[x[2] for x in c if x[1].weekday() in reg]; B=[e for e in X if e['u'] and e['i']]; tid=S.median(e['b']-e['a'] for e in X)
                kl=1 if len(B)>=max(3,.6*len(X)) else 2; borta=S.median(e['i'] for e in B) if kl==1 else 0
                # bara de som står tydligt länge: annars är det en vanlig omväxling
                if (borta if kl==1 else tid)<(840 if kl==1 else 720): continue
                Y=B if kl==1 else X; q=lambda f:round(S.median(f(e) for e in Y)); mm=lambda f:round((S.median(((mi(f(e))-180)%1440) for e in Y)+180)%1440)
                vv=[(e['i'] if kl==1 else e['b']-e['a']) for e in Y]
                M.append([kl,s,mm(lambda e:e['a']),mm(lambda e:e['b']),mm(lambda e:e['a']+e['u']) if kl==1 else 0,mm(lambda e:e['a']+e['u']+e['i']) if kl==1 else 0,q(lambda e:e['i'] if kl==1 else e['b']-e['a']),min(vv),max(vv),reg,h,v,
                    collections.Counter(e['l'] for e in X if e['l']).most_common(1)[0][0] if any(e['l'] for e in X) else '',collections.Counter(e['fr'] for e in X).most_common(1)[0][0],collections.Counter(e['to'] for e in X).most_common(1)[0][0],X[0]['pa'],X[0]['pb'],
                    [[int(e['a']),int(e['b']-e['a']),int(e['u'] or 0),int(e['i'] or 0)] for e in sorted(Y,key=lambda e:-e['a'])[:12]]])
    M.sort(key=lambda r:(r[0],r[1],(r[2]-180)%1440)); return M
GRON,ROD,BLA={'17','18','19'},{'13','14'},{'10','11'}
def lasalarm(larm):
    L=[]; F=sorted(glob.glob(larm+'/*.larm.json')) if larm else []
    for f in F: L+=json.load(open(f))
    return [r for r in L if AKUT(r)],{os.path.basename(f)[:10] for f in F}
def samtidigt(L,o,t):
    g={'0':GRON,'1':BLA,'2':ROD}.get(o[0],set()); K=[r for r in L if g&set(r['linjer']) and r['fran']-900<=t<=r['till']+2700]
    return min(K,key=lambda r:abs(r['fran']-t)) if K else None
def fore(L,o,t,namn):
    """en störning på samma linje och samma plats som tog slut högst sex timmar tidigare"""
    g={'0':GRON,'1':BLA,'2':ROD}.get(o[0],set()); K=[r for r in L if g&set(r['linjer']) and 0<t-r['till']<21600 and any(n.lower() in (r['rubrik']+' '+r['text']).lower() for n in namn)]
    return max(K,key=lambda r:r['till']) if K else None
def handelser(A,ev,larm,t0,M):
    """Ovanligt långa stopp (minst 25 min) på sidospår. Visas bara om SL hade ett meddelande om störning på linjen samtidigt."""
    import pickle
    E=pickle.load(open(ev,'rb'))[0]; SP={s['n'] for s in A['sid'] if s['k'] in('Vändspår','Uppställningsspår')}-TERM; L=[]
    for f in sorted(glob.glob(larm+'/*.larm.json')) if larm else []: L+=json.load(open(f))
    X=[]; LANGA.clear(); mi=lambda a:(lambda x:x.hour*60+x.minute)(dt.datetime.fromtimestamp(a))
    for e in E:
        if e['ty']!='vand' or e['st'] not in SP or e.get('pa')==e.get('pb') or not 1500<=e['b']-e['a']<43200: continue
        if dt.datetime.fromtimestamp(e['a']).date().isoformat()<t0: continue
        if any(m[1]==e['st'] and abs((m[2]-mi(e['a'])+720)%1440-720)<=8 for m in M): continue
        if e['st'] in DEPA and e['b']-e['a']>=3600: continue   # i depån, inte uppställt på linjen
        LANGA.append(e['a']); g=next((g for g in(GRON,ROD,BLA) if e['l'] in g),GRON if e['o'][0]=='0' else BLA if e['o'][0]=='1' else ROD)
        K=[r for r in L if g&set(r['linjer']) and r['fran']<=e['b'] and r['till']>=e['a']-1800 and AKUT(r)]
        if K: k=min(K,key=lambda r:abs(r['fran']-e['a'])); X.append([e['st'],int(e['a']),int(e['b']),e['l'],e['pa'],e['pb'],e.get('fr',''),k['rubrik'][:140],k['text'][:300],int(k['fran']),int(k['till'])])
    return sorted(X,key=lambda x:-x[1])
def AKUT(r):
    """akuta störningar: meddelandet kom och försvann samma dygn, inte planerade arbeten, hissar eller rulltrappor"""
    s=(r['rubrik']+' '+r['text']).lower()
    return r['till']-r['fran']<43200 and not any(w in s for w in('hiss','rulltrapp','entré','biljetthall','utgång','trygghet','väntetid','skyltsystem','bussterminal','namngivning'))
if __name__=='__main__':
    import time; os.environ['TZ']='Europe/Stockholm'; time.tzset()
    J=build('/tmp/dw/perioder','2026-12-13',{'2026-12-22','2026-12-23','2026-12-24','2026-12-25'},'/tmp/dw/larm'); print(len(J['m']),collections.Counter((m[0],m[1]) for m in J['m']),'långa utanför mönster',J['n'],'med störning',len(J['h']),J['s'],J['ld'],'upprepade tecken',J['t'],J['p']); print(J['h'][:3])
