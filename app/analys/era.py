"""Hittar tidtabellsbyten i SL:s planerade avgångar. Ny period = minst tre av dagslagen (mån-tors, fre, lör, sön) får ny tidtabell inom sju dagar."""
import csv,gzip,glob,collections,datetime as dt,statistics as S
KL=[0,0,0,0,1,2,3]
def jul(d): return (d.month,d.day)>=(12,21) or (d.month,d.day)<=(1,6)   # helgtrafik startar aldrig en ny period
def eras(mapp='/tmp/kd/dagar'):
    T={}
    for f in sorted(glob.glob(mapp+'/*.plan.csv.gz')):
        x=collections.defaultdict(set)
        for r in csv.DictReader(gzip.open(f,'rt')): x[r['linje']].add((r['fran'][:4],r['till'][:4],r['avgang'][:5]))
        T[dt.date.fromisoformat(f[-22:-12])]=x
    lik=lambda a,b:S.mean(len(a[l]&b[l])/max(1,len(a[l]|b[l])) for l in set(a)|set(b))
    ref={}; start=[]; spec=set(); days=sorted(T)
    for d in days:
        k=KL[d.weekday()]
        if k not in ref: ref[k]=T[d]; continue
        if lik(ref[k],T[d])>=.9: continue
        if not jul(d):
            nya={KL[e.weekday()] for e in days if d<=e<d+dt.timedelta(7) and not jul(e) and KL[e.weekday()] in ref and lik(ref[KL[e.weekday()]],T[e])<.9}
            if len(nya)>=3:
                start.append(d); ref={}
                for e in days:
                    if d<=e<d+dt.timedelta(7) and not jul(e): ref.setdefault(KL[e.weekday()],T[e])
                continue
        spec.add(d)
    b=[days[0]]+start
    return [(a,(b[i+1]-dt.timedelta(1)) if i+1<len(b) else days[-1]) for i,a in enumerate(b)],spec
if __name__=='__main__': print(eras())
