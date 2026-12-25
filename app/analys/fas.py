"""Kopplar omväxlingen till varje vändning: u = sekunder från ankomst tills tåget lämnade plattformen, i = tills det kom tillbaka (0 = okänt)."""
import collections,bisect
def fas(E):
    S=collections.defaultdict(list)
    for e in E:
        if e['ty']=='shunt': S[e['o'],e['st']].append((e['a'],e['b']))
    for l in S.values(): l.sort()
    for v in E:
        if v['ty']!='vand': continue
        v['u']=v['i']=0; l=S.get((v['o'],v['st']))
        if not l: continue
        j=bisect.bisect_left(l,(v['a']-90,0))
        if j<len(l) and l[j][0]<=v['b'] and l[j][1]<=v['b']+60:
            v['u']=max(1,int(l[j][0]-v['a'])); r=int(l[j][1]-v['a'])
            if l[j][1]<v['b']-1 and r>v['u']: v['i']=r
    return E
