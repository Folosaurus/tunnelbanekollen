"""Provar vändningsloggen: turer försvinner ur flödet så fort de är klara, och vi tittar bara var femte minut"""
import sys,random,collections; sys.dont_write_bytecode=True; sys.path.insert(0,__file__.rsplit('/app/',1)[0]+'/skript'); import vakt
pl={'A1':'Skarpnäck','A2':'Skarpnäck','M':'Slussen','O1':'Odenplan','O2':'Odenplan'}; st={'Skarpnäck':(59.26,18.13),'Slussen':(59.32,18.07),'Odenplan':(59.34,18.05)}
for kor in range(3):
    random.seed(kor); N0=1798000000; F=collections.defaultdict(list); fac=[]
    for k in range(12):
        t=N0-3000+k*300; o=k%2; n=0
        while t<N0+20000:
            ank=t+2400; F[f'0{k:04}'].append((f't{k}_{n}',t,ank,('A1','O1') if o else ('O1','A1')) if n%2==0 else (f't{k}_{n}',t,ank,('O2','A2') if o else ('A2','O2')))
            v=random.choice([240,400,660,900,1500]); t=ank+v; n+=1
        for a,b in zip(F[f'0{k:04}'],F[f'0{k:04}'][1:]): fac.append((f'0{k:04}',a[2],b[1],pl[a[3][1]]))
    L={}; nu=N0
    while nu<N0+16000:
        T=[]
        for i,r in F.items():
            for tur,d,a,(s1,s2) in r:
                if a<nu-15 or d>nu+1500: continue   # klara turer försvinner, bara nära framtid syns
                f=lambda x:x+(random.randint(-20,40) if x>nu else 0)
                S=[(1,s1,0,f(d)),(9,'M',f((d+a)//2),f((d+a)//2)),(18,s2,f(a),0)]; S=[x for x in S if (x[2] or x[3])>nu-600]
                if S: T.append((i,tur,0,S))
        vakt.steg(L,nu,{'00001':(nu,'x',59.3,18.0)},T,[],st,pl); nu+=300
    har=L['vand']; vill=[f for f in fac if N0+600<f[1] and f[2]<nu-600 and (f[3]!='Skarpnäck' or f[2]-f[1]>=900)]
    hit=sum(any(w[0]==f[0] and abs(w[1]-f[1])<90 and abs(w[2]-f[2])<90 for w in har) for f in vill); fel=[w for w in har if not any(w[0]==f[0] and abs(w[1]-f[1])<90 and abs(w[2]-f[2])<90 for f in fac)]
    print('vändningar',len(vill),'hittade',hit,'felaktiga',len(fel),fel[:2],'senaste per station',len(L['vsist']))
