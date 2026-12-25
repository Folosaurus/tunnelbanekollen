"""Alla vändningar per station och dag, för fliken Stationer. Alla dagar i arkivet, så att ett datum går att välja i kalendern."""
import pickle,collections,datetime as dt,bisect,statistics as S
from fas import fas
from vp import ORD
def build(src='/tmp/kth/e26.pkl',senaste=14):
    E,_=pickle.load(open(src,'rb')); fas(E); D=lambda a:(dt.datetime.fromtimestamp(a)-dt.timedelta(hours=3))
    ut=collections.defaultdict(list)
    for e in E:
        if e['ty']in('ut','shunt'): ut[e['o'],e['st']].append(int(e['a']))
    for l in ut.values(): l.sort()
    alla=sorted({D(e['a']).date() for e in E}); import era; t0=era.eras()[0][-1][0]; ny={d for d in alla if d>=t0}|set(alla); K={}; out=collections.defaultdict(lambda:collections.defaultdict(list)); vst={e['st'] for e in E if e['ty']=='vand' and D(e['a']).date() in ny}
    for e in sorted(E,key=lambda e:e['a']):
        if e['ty'] not in('vand','sist') or e['st'] not in vst: continue
        d=D(e['a']); day=d.date()
        if day not in ny: continue
        s=d.hour*3600+d.minute*60+d.second; dur=int(e['b']-e['a']); u=i=0
        if e['ty']=='vand': u,i=e['u'],e['i']
        else:   # slutade här: när lämnade det plattformen tomt, om det syns
            l=ut.get((e['o'],e['st']),[]); j=bisect.bisect_left(l,int(e['a'])-90); dur=max(1,l[j]-int(e['a'])) if j<len(l) and l[j]-e['a']<3600 else 0
        k=(e.get('l')or'',e.get('fr')or'',e.get('to')or'',str(e.get('pa')or''),str(e.get('pb')or''),int(e['ty']=='sist')); k=K.setdefault(k,len(K))
        r=f'{s},{dur},{k}'+(f',{u},{i}' if u else ''); out[e['st']][day.isoformat()].append(r)
    return dict(k=[list(k) for k in K],s={st:{d:';'.join(v) for d,v in x.items()} for st,x in out.items()},d=[d.isoformat() for d in sorted(ny)],o=sorted(ORD),t0=t0.isoformat())
if __name__=='__main__':
    import json; J=build(); json.dump(J,open('/tmp/rt/stn.json','w'),ensure_ascii=False,separators=(',',':')); print(len(J['k']),{s:len(x) for s,x in J['s'].items()})
    c=collections.Counter()
    for x in J['s']['Högdalen'].values():
        for r in x.split(';'):
            r=r.split(',')
            if J['k'][int(r[2])][5]: c[int(r[1])]+=1
    print('slutade här, sek till tomt ut',c.most_common(14),sum(c.values()))
