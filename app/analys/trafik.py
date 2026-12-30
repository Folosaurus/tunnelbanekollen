"""Hur tät trafiken brukar vara på varje delsträcka och timme, och hur det brukar gå för tåg som slocknar vid varje station.
Appen jämför detta med det som syns just nu: står det "stopp" men tågen rullar, eller står trafiken utan att SL skrivit något?"""
import csv,glob,gzip,os,json,collections,datetime as dt
C={'0':'G','1':'B','2':'R'}
def dygn(f,PL,vand=None):
    """[(färg, från, till, tid, omlopp)] för varje delsträcka som ett tåg faktiskt körde"""
    T=collections.defaultdict(list)
    for r in csv.DictReader(gzip.open(f,'rt')):
        s=PL.get(r['stopp']); x=int(r['ankomst'] or 0) or int(r['avgang'] or 0)
        # bara bekräftade passager: tiden stod kvar i flödet när den hade passerat. Turer som ställs in på vägen försvinner innan dess
        if s and x and int(r['sedd'] or 0)>=x-45: T[r['omlopp'][-5:],r['tur']].append((int(r['ordning']),s,x))
    U=[]
    for (o,_),S in T.items():
        if o[0] not in C: continue
        S.sort()
        S=[x for x in S if not x[1].startswith('Kymlinge')]
        for a,b in zip(S,S[1:]):
            if 1<=b[0]-a[0]<=2 and a[1]!=b[1] and 0<b[2]-a[2]<3600: U.append((C[o[0]],a[1],b[1],b[2],o))
    if vand is not None:   # kom från b till a och gick tillbaka mot b
        F={}
        for g,a,b,t,o in sorted(U,key=lambda x:x[3]):
            f=F.get(o)
            if f and f[1]==a and f[0]==b and t-f[2]<5400: vand.append((g,a,t))
            F[o]=(a,b,t)
    return U
def typ(d): return 1 if dt.date.fromisoformat(d).weekday()>4 else 0
def norm(mapp,PL,t0,spec):
    """{färg: {från>till: [[24 timmar från kl 03, vardag],[helg]]}}: median av antal tåg per timme"""
    N=collections.defaultdict(lambda:[collections.defaultdict(list),collections.defaultdict(list)]); dag=[0,0]
    alla=[f for f in sorted(glob.glob(mapp+'/*.csv.gz')) if len(os.path.basename(f))==17 and os.path.basename(f)[:10] not in spec]; valda=[]
    for w in(0,1):   # den här tidtabellens dagar, eller de tre senaste om den är alldeles ny
        x=[f for f in alla if typ(os.path.basename(f)[:10])==w]; y=[f for f in x if os.path.basename(f)[:10]>=t0]; valda+=(y if len(y)>=3 else x[-3:])[-12:]
    for f in valda:
        d=os.path.basename(f)[:10]; V=[]
        c=collections.Counter(); a0=dt.datetime.fromisoformat(d+'T03:00').timestamp()
        for g,a,b,t,o in dygn(f,PL,V):
            h=int((t-a0)//3600)
            if 0<=h<24: c[g,a,b,h]+=1
        for g,s,t in V:
            h=int((t-a0)//3600)
            if 0<=h<24: c[g,s,'',h]+=1
        w=typ(d); dag[w]+=1
        for (g,a,b,h),n in c.items(): N[g+a+'>'+b][w][h].append(n)
    med=lambda v,n:sorted(v+[0]*(n-len(v)))[n//2] if n else 0; T='0123456789abcdefghijklmnopqrstuvwxyz'
    # ett tecken per timme (0-9, a-z), först vardag och sedan helg
    n={k:'|'.join(''.join(T[min(35,med(v[w].get(h,[]),dag[w]))] for h in range(24)) for w in(0,1)) for k,v in N.items()}
    return dict(n={k:x for k,x in n.items() if k[-1]!='>' and x.strip('0|')},v={k[:-1]:x for k,x in n.items() if k[-1]=='>' and x.strip('0|')},d=dag)
