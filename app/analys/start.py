"""Var tåg börjar och tas ur trafik: tidtabellens första avgång utan att ett tåg finns inne, och sista ankomst utan fortsättning.

Räknas per veckodag och klockslag för de närmaste veckorna i tidtabellen, och jämförs med vad som faktiskt hänt.
"""
import csv,io,zipfile,collections,datetime as dt,bisect
GR={"9011001001000000":"10","9011001001100000":"11","9011001001300000":"13","9011001001400000":"14","9011001001700000":"17","9011001001800000":"18","9011001001900000":"19"}
COL={"10":"B","11":"B","13":"R","14":"R","17":"G","18":"G","19":"G"}
VD=["monday","tuesday","wednesday","thursday","friday","saturday","sunday"]
def plan(zipfil,start,antal=56):
    z=zipfile.ZipFile(zipfil); las=lambda n:csv.DictReader(io.TextIOWrapper(z.open(next(x for x in z.namelist() if x.endswith(n))),'utf-8-sig',newline=''))
    days=[start+dt.timedelta(i) for i in range(antal)]; akt={d:set() for d in days}; K={f'{d:%Y%m%d}':d for d in days}
    for r in las('calendar.txt'):
        for d in days:
            if r[VD[d.weekday()]]=='1' and r['start_date']<=f'{d:%Y%m%d}'<=r['end_date']: akt[d].add(r['service_id'])
    for r in las('calendar_dates.txt'):
        if r['date'] in K: (akt[K[r['date']]].add if r['exception_type']=='1' else akt[K[r['date']]].discard)(r['service_id'])
    alla=set().union(*akt.values()); T={r['trip_id']:(GR[r['route_id']],r['service_id'],r['direction_id']) for r in las('trips.txt') if r['route_id'] in GR and r['service_id'] in alla}
    SN={r['stop_id']:r['stop_name'] for r in las('stops.txt')}; sek=lambda t:sum(int(x)*y for x,y in zip(t.split(':'),(3600,60,1))); Q=collections.defaultdict(list)
    for r in las('stop_times.txt'):
        if r['trip_id'] in T: Q[r['trip_id']].append((int(r['stop_sequence']),sek(r['arrival_time'] or r['departure_time']),sek(r['departure_time'] or r['arrival_time']),SN[r['stop_id']]))
    S=collections.defaultdict(list)
    for t,l in Q.items(): l.sort(); S[T[t][1]].append((t,l))
    ep=lambda d:dt.datetime.combine(d,dt.time()); R=[]; G=collections.defaultdict(lambda:[[],[]]); CALL=collections.defaultdict(list); har=[]
    # hela perioden på en gemensam tidsaxel, så att nätterna hänger ihop
    for d in days:
        n=0; b=(d-days[0]).days*86400
        for sid in akt[d]:
            for t,l in S.get(sid,()):
                ln,_,ri=T[t]; c=COL[ln]; n+=1; G[c,l[0][3]][0].append((b+l[0][2],ln,l[-1][3],ri)); G[c,l[-1][3]][1].append((b+l[-1][1],ln,l[0][3],ri))
                for q in l[:-1]: CALL[c,q[3],ri].append(b+q[2])
        if n: har.append(d)
    for l in CALL.values(): l.sort()
    lo,hi=(har[0]-days[0]).days*86400+10800,(har[-1]-days[0]).days*86400+10800
    for (c,s),(dp,ar) in G.items():
        dp.sort(); ar.sort(); w,j=[],0
        for o in dp:
            while j<len(ar) and ar[j][0]<=o[0]-60: w.append(ar[j]); j+=1
            while w and o[0]-w[0][0]>2400: R.append((s,1,w.pop(0)))
            if w: w.pop(0)
            else: R.append((s,0,o))
        R+=[(s,1,o) for o in w+ar[j:]]
    U=[]
    for s,ty,(t,ln,an,ri) in R:
        if not lo<=t<hi: continue
        L=CALL[COL[ln],s,ri]; i=bisect.bisect_left(L,t)
        kant=not any(t-3600<=x<t for x in L[max(0,i-8):i]) if ty==0 else not any(t<x<=t+3600 for x in L[i:i+8])
        U.append((s,ty,ln,an,t,kant))
    slut={s for c,s in G if 1}; return dict(days=[d.isoformat() for d in days],har=[d.isoformat() for d in har],u=U,lo=lo,hi=hi)
def bygg(P,E=None,t0='',spec=()):
    """grupperar till återkommande tider. E: händelser ur arkivet"""
    d0=dt.date.fromisoformat(P['days'][0]); n=len(P['days']); dag=lambda t:d0+dt.timedelta(t//86400)
    # antal av varje veckodag i perioden (kalenderdag, nätter räknas till dagen de infaller)
    tot=[0]*7
    for i in range(P['lo']//86400,(P['hi']-1)//86400+1): tot[(d0+dt.timedelta(i)).weekday()]+=1
    G=collections.defaultdict(list)
    for s,ty,ln,an,t,k in P['u']: G[s,ty,ln,an].append((t//60%1440,t,k))
    ut=[]; obs=collections.defaultdict(list); od=set(); tom=collections.defaultdict(list); gl=[]
    if E:
        D=lambda a:dt.datetime.fromtimestamp(a)
        for e in E:
            if e['ty'] in('forst','sist') and e.get('l') and not e.get('x'): gl.append([e['st'],int(e['ty']=='sist'),e['l'],e.get('to') or e.get('fr') or '',int(e['a'])])
            if D(e['a']).date().isoformat()<t0: continue
            if e['ty']=='ex' and e['st']!=e['st2']: tom[e['st2'],0].append((e['b'],e['st'])); tom[e['st'],1].append((e['a'],e['st2']))
            od.add(D(e['a']).date())
            if e['ty']=='forst' or e['ty']=='vand' and e['b']-e['a']>2400: obs[e['st'],0].append(e['b'] if e['ty']=='vand' else e['a'])
            if e['ty']=='sist' or e['ty']=='vand' and e['b']-e['a']>2400: obs[e['st'],1].append(e['a'])
        spec=set(spec); od={d for d in od if d.isoformat() not in spec and min(od)<d<max(od)}
    for (s,ty,ln,an),l in G.items():
        l.sort(); cl=[]
        for x in l:
            if cl and x[0]-cl[-1][-1][0]<=2 and x[0]-cl[-1][0][0]<=4: cl[-1].append(x)
            else: cl.append([x])
        for c in cl:
            ds=sorted({dag(x[1]) for x in c}); wd=[0]*7
            for d in ds: wd[d.weekday()]+=1
            m=collections.Counter(x[0] for x in c).most_common(1)[0][0]; reg=[w for w in range(7) if tot[w] and wd[w]/tot[w]>=.6]; h=v=0
            if reg and od:
                O={}
                for a in obs[s,ty]:
                    q=dt.datetime.fromtimestamp(a)
                    if abs(q.hour*60+q.minute-m)<=6: O[q.date()]=1
                R=[d for d in od if d.weekday() in reg]; v=len(R); h=sum(d in O for d in R)
            # kommer tåget tomt hit, eller går det tomt härifrån?
            q=''
            if reg and od and h<v*.6:
                C=collections.defaultdict(set)
                for a,x in tom[s,ty]:
                    y=dt.datetime.fromtimestamp(a); z=(m-(y.hour*60+y.minute))%1440 if ty==0 else (y.hour*60+y.minute-m)%1440
                    if (z<=25 or z>=1437) and y.date() in od and y.weekday() in reg: C[x].add(y.date())
                if C:
                    x=max(C,key=lambda k:len(C[k]))
                    if len(set().union(*C.values()))>=v*.6: q=x if len(C[x])>=v*.6 else '?'
            if v>=3 and h/v<.3 and not q: continue   # tidtabellen antyder det, men så har det inte gått till
            ut.append([s,ty,ln,an,m,reg,[] if reg else [d.isoformat() for d in ds][:6],len(ds),round(sum(x[2] for x in c)/len(c),2),h,v,q])
    ut.sort(key=lambda r:(r[0],r[1],(r[4]-240)%1440))
    # planerade enstaka gånger ur arkivet, på platser som inte har något återkommande av samma slag
    har={(r[0],r[1]) for r in ut if r[5]}; en=collections.Counter((g[0],g[1]) for g in gl); gl=sorted((g for g in gl if (g[0],g[1]) not in har and en[g[0],g[1]]<=12),key=lambda g:-g[4])
    return dict(f=P['har'][0],t=P['har'][-1],n=len(od),u=ut,g=gl)
if __name__=='__main__':
    import json,pickle,os,time; os.environ['TZ']='Europe/Stockholm'; time.tzset()
    P=plan('/tmp/rt/gtfs.zip',dt.date(2026,12,24)); print(P['har'][0],P['har'][-1],len(P['u'])); pickle.dump(P,open('/tmp/kth/startplan.pkl','wb'))
    J=bygg(P,pickle.load(open('/tmp/kth/e26.pkl','rb'))[0],'2026-12-13',('2026-12-22','2026-12-23','2026-12-24')); json.dump(J,open('/tmp/rt/start.json','w'),ensure_ascii=False)
    print(len(json.dumps(J,ensure_ascii=False)),len(J['u']),J['n']); print('enstaka',collections.Counter((g[0],g[1]) for g in J['g'])); hm=lambda m:'%02d:%02d'%(m//60,m%60)
    c=collections.Counter((r[0],r[1]) for r in J['u']); print(c)
    for r in J['u']:
        if r[0] in('Hallonbergen','Västra skogen','Rinkeby','Sätra','Axelsberg','Alby','Tekniska högskolan','Telefonplan','Odenplan','Åkeshov','Alvik'): print(r[0],['börjar','tas ur'][r[1]],r[2],r[3],hm(r[4]),''.join('mtotfls'[w] if w in r[5] else '-' for w in range(7)),r[6][:3],r[7],'kant',r[8],'sett',r[9],r[10],'tomt',r[11])
