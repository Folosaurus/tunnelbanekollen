"""Tåg som troligen stått på ett sidospår fast SL inte rapporterar det.

Parkerade tåg sänder inget. Därför används vad som händer precis före och efter:
  in  tåget kör utan tur till en plats med sidospår och slutar sända, och inget annat tåg tar vid där
  ut  ett tåg utan tur börjar sända på en plats med sidospår, och inget tåg har slutat sända i närheten
  vs  tåget kom på ett spår och gick från ett annat med samma nummer efter minst 25 minuter
Bort sorteras depåer, slutstationer, nummerbyten, pendling fram och tillbaka och återkommande rutin.
"""
import csv,gzip,json,math,glob,os,collections,bisect,datetime as dt
ds=lambda p,q:math.hypot((p[0]-q[0])*111320,(p[1]-q[1])*56700)
TERM={'Kungsträdgården','Hjulsta','Akalla','Norsborg','Ropsten','Fruängen','Mörby centrum','Skarpnäck','Farsta strand','Hagsätra','Hässelby strand'}
DEPA={'Högdalen','Vällingby','Liljeholmen','Gullmarsplan','Skärmarbrink','Rissne','Midsommarkransen'}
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
def build(mapp,app='/tmp/rt/app.json',ev='/tmp/kth/e26.pkl'):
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
    # många tåg som tystnar i samma ögonblick: avbrott i själva datan
    tyst=lambda t:bisect.bisect_right(zt,t+45)-bisect.bisect_left(zt,t-45)>=5
    # störning: klart fler tåg än vanligt tystnar mitt på linjen
    niva={g:sorted(stor(g,t) for t in l) for g,l in allin.items()}; GR={g:max(5,v[int(len(v)*.85)]) for g,v in niva.items() if v}
    if __name__=='__main__': print('störningsgräns',GR,{g:(v[len(v)//2],v[-1]) for g,v in niva.items()})
    for x in U:
        o=x[0]
        if not x[10] and x[11]>700 and x[7]<hi and not tyst(x[7]):
            p=(x[8],x[9]); d,s=near(*p)
            if s in SPL and d<700 and not [y for y in borjar(o,p,x[7]-120,x[7]+900,2500) if y is not x]:
                nx=next((y for y in borjar(o,p,x[7]+900,x[7]+129600,600)),None)
                E.append(dict(s=s,ty='in',a=x[7],b=nx[1] if nx else 0,o=o,o2=nx[0] if nx else '',k=x[12],fr=near(x[13],x[14])[1],st=stor(o,x[7]),m=round(d)))
        if not x[4] and x[1]>lo and (x[5]>700 or x[6]):
            p=(x[2],x[3]); d,s=near(*p)
            if s in SPL and d<700 and not slutar(o,p,x[1]-1800,x[1]+120,2500): E.append(dict(s=s,ty='ut',a=x[1],b=0,o=o,o2='',k=x[6],fr='',st=stor(o,x[1]),m=round(d)))
    # pendling: samma nummer på samma plats flera gånger samma dygn
    c=collections.Counter((e['s'],e['o'],D(e['a'])) for e in E); E=[e for e in E if c[e['s'],e['o'],D(e['a'])]<3]
    # ut som redan är slutet på ett in räknas en gång
    par={(e['s'],e['b']) for e in E if e['ty']=='in' and e['b']}; E=[e for e in E if not(e['ty']=='ut' and (e['s'],e['a']) in par)]
    if ev:
        import pickle; V=[e for e in pickle.load(open(ev,'rb'))[0] if e['ty']=='vand' and e['st'] in SPL]; T=collections.defaultdict(list)
        V=[e for e in V if e['pa']!=e['pb'] and 1500<=e['b']-e['a']<43200]
        for e in V: T[e['st']].append(e['a'])
        for l in T.values(): l.sort()
        for e in V:
            if 1:
                likn={D(t) for t in T[e['st']] if abs(t-e['a'])<21.5*86400 and abs((t-e['a']+43200)%86400-43200)<1500 and D(t)!=D(e['a'])}
                if len(likn)<4: E.append(dict(s=e['st'],ty='vs',a=int(e['a']),b=int(e['b']),o=e['o'],o2=e['o'],k=0,fr=e.get('fr',''),st=0,m=0,pa=e['pa'],pb=e['pb'],to=e.get('to',''),l=e.get('l','')))
    # återkommande vid samma klockslag = rutin
    for e in E:
        likn={D(f['a']) for f in E if f['s']==e['s'] and f['ty']==e['ty'] and abs(f['a']-e['a'])<21.5*86400 and abs((f['a']-e['a']+43200)%86400-43200)<1200 and D(f['a'])!=D(e['a'])}
        e['r']=len(likn); e['g']=0 if e['st']>=(GR.get(e['o'][0],9) if dagar else 9) else 2 if e['ty']=='vs' or e['ty']=='in' and e['b'] and e['b']-e['a']<57600 else 1
    # flera tåg samtidigt på samma vändspår går inte: då har numren flyttats runt vid en störning
    W=[e for e in E if e['ty']=='vs']
    for e in W:
        if any(f is not e and f['s']==e['s'] and min(e['b'],f['b'])-max(e['a'],f['a'])>600 for f in W): e['g']=0
    E=[e for e in E if e['r']<4]; E.sort(key=lambda e:-e['a'])
    return dict(d=dagar,e=[[e['s'],e['ty'],e['a'],e['b'],e['o'],e['o2'],e['fr'],e.get('to',''),e.get('pa',''),e.get('pb',''),e['g'],e['k'],e['m']] for e in E])
if __name__=='__main__':
    import time; os.environ['TZ']='Europe/Stockholm'; time.tzset()
    J=build('/tmp/pos/per'); h=lambda t:dt.datetime.fromtimestamp(t).strftime('%d/%m %H:%M') if t else '-'
    print(J['d'][:1],len(J['e'])); print(collections.Counter((e[0],e[1],e[10]) for e in J['e']).most_common(60))
    for e in J['e']:
        print(e[0],e[1],'grad',e[10],h(e[2]),'→',h(e[3]),e[4],e[5],'från',e[6],e[8],e[9],'m',e[12])
