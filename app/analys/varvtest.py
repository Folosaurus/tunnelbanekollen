"""Spelar upp lördag 26 december ur arkivet genom bevakningen, var femte minut: 20015 och 20002 körde varv och ska inte bli händelser.
Ett påhittat tåg som verkligen kör in och släcks ner ska bli det"""
import os,sys,time,csv,gzip,json; os.environ['TZ']='Europe/Stockholm'; time.tzset(); sys.dont_write_bytecode=True
R=__file__.rsplit('/app/',1)[0]; sys.path[:0]=[R+'/skript',R+'/app/analys']; import vakt,sido
b=json.loads(gzip.open(R+'/app/bas.json.gz').read()); st={s[0]:(s[1],s[2]) for s in b['st']}; sp={x['n'] for x in b['sid'] if x['k'] in('Vändspår','Uppställningsspår')}-vakt.VARDAG
U,_=sido.las(sys.argv[1]); d0=1798239600; U=[x for x in U if d0<=x[1]<d0+86400]
# äkta: kommer med tur från Norsborg till Bredäng, kör tomt till Sätra och är borta 50 min
t=d0+12*3600; U.append(['20099',t-1500,59.2434,17.8145,1,900,0,t,*st['Sätra'],0,900,t-240,*st['Axelsberg']])
L={}; sett={}; f=lambda t:time.strftime('%H:%M',time.localtime(t))
for nu in range(d0+3600,d0+86000,300):
    V={}
    for x in U:
        if x[1]<=nu<=x[7]+600:
            k=min(1,(nu-x[1])/max(1,x[7]-x[1])); p=(x[2]+(x[8]-x[2])*k,x[3]+(x[9]-x[3])*k); tt=min(nu,x[7]); V[x[0]]=(tt,'tur' if x[4] and (x[10] or tt<x[12]) else '',*p)
    vakt.steg(L,nu,V,[],None,st,{}) 
    for g in L['tag'].values():
        if g.get('tyst'): g['pass']=['a','b','c']
    vakt.spara(L,nu,st,sp)
    for k,h in L['hand'].items(): sett[k]=(h['s'],f(h['a']),h['o'])
print('någon gång händelse:',sorted(sett.values(),key=lambda x:x[1])); print('kvar vid dygnets slut:',[(h['s'],f(h['a']),h['o']) for h in L['hand'].values()]); print('bitar',len(json.dumps(L['bitar'])),'tecken')
