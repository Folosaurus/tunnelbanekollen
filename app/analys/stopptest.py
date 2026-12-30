"""Spelar upp en riktig dag ur arkivet genom bevakningen var femte minut och jämför delsträckorna med arkivets facit"""
import sys,os,csv,gzip,json,time,collections,datetime as dt; os.environ['TZ']='Europe/Stockholm'; time.tzset(); sys.dont_write_bytecode=True
R=__file__.rsplit('/app/',1)[0]; sys.path[:0]=[R+'/skript',R+'/app/analys']; import vakt,trafik
mapp,d,h0,h1=sys.argv[1],sys.argv[2],sys.argv[3],sys.argv[4]; b=json.loads(gzip.open(R+'/app/bas.json.gz').read()); pl={k:v[0] for k,v in b['pl'].items()}; st={s[0]:(s[1],s[2]) for s in b['st']}
Q=collections.defaultdict(list)
for r in csv.DictReader(gzip.open(f'{mapp}/{d}.csv.gz','rt')):
    if r['omlopp'][-5] in '012': Q[r['omlopp'][-5:],r['tur']].append((int(r['ordning']),r['stopp'],int(r['ankomst'] or 0),int(r['avgang'] or 0),int(r['sedd'] or 0)))
for v in Q.values(): v.sort()
a,z=[int(dt.datetime.fromisoformat(f'{d}T{x}').timestamp()) for x in(h0,h1)]; L={}; tot=0
for nu in range(a,z+1,300):
    T=[]
    for (i,tur),S in Q.items():
        s=[(q,k,x,y) for q,k,x,y,se in S if se>=nu and (x or y)<=nu+3600]
        if s: T.append((i,tur,0,s))
    t0=time.time(); vakt.steg(L,nu,{'00001':(nu,'x',59.3,18.0)},T,None,st,pl); tot+=time.time()-t0
F=collections.Counter(); H=collections.Counter()
for g,x,y,t,o in trafik.dygn(f'{mapp}/{d}.csv.gz',pl):
    if z-2700<t<z-600: F[g+x+'>'+y]+=1
for k,v in L['seg'].items(): H[k]=sum(z-2700<t<z-600 for t in v)
K=set(F)|set(H); print(d,h1,'delsträckor',len(K),'lika',sum(F[k]==H[k] for k in K),'högst 1 fel',sum(abs(F[k]-H[k])<=1 for k in K),'störst fel',sorted(((H[k]-F[k],k,F[k]) for k in K),key=lambda x:-abs(x[0]))[:4])
print('vändningar före slutstationen',collections.Counter(w[1] for w in L['vd'] if w[3]>z-5400).most_common(8)); print('kvar',len(L['kvar']),'ut',len(L['ut']),'storlek',{k:len(json.dumps(L[k])) for k in('seg','vd','sv','kvar','ut','kom','mal')},'ms per titt',round(tot/((z-a)/300+1)*1000))
json.dump(L,open('/tmp/spel.json','w'))
