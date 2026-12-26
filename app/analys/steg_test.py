from playwright.sync_api import sync_playwright as P
import sys
with P() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox']); c=b.new_context(viewport={'width':390,'height':1100},device_scale_factor=1.3,timezone_id='Europe/Stockholm'); g=c.new_page(); g.on('pageerror',lambda e:print('ERR',e)); g.route('**/*',lambda r:r.abort() if r.request.url.startswith('http') else r.continue_()); g.goto('file:///home/claude/Tunnelbanekollen.html'); g.wait_for_timeout(1500)
    js=r"""(slut)=>{const S=n=>DATA.st.find(s=>s[0]==n).slice(1,3),mix=(a,b,f)=>[a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f];window.R0??=Date.now;const T0=window.TT??=Math.floor(R0()/1e3);let T=T0;Date.now=()=>T*1e3;
     const log=[],led=['Farsta strand','Farsta','Hökarängen','Gubbängen','Tallkrogen','Skogskyrkogården','Sandsborg','Blåsut','Skärmarbrink','Gullmarsplan','Skanstull','Medborgarplatsen','Slussen','Gamla stan','T-Centralen','Hötorget','Rådmansgatan','Odenplan','S:t Eriksplan','Fridhemsplan','Thorildsplan','Kristineberg','Alvik'];
     const tr=(l,to)=>DATA.trips.filter(t=>t[1]==l&&DATA.sn[t[3]]==to),pl=(st,pf)=>Object.entries(DATA.pl).find(([k,v])=>v[0]==st&&String(v[1])==String(pf))?.[0],t17=tr('17','Odenplan')[0],u17=DATA.trips.find(t=>t[1]=='17'&&DATA.sn[t[2]]=='Odenplan');let f='';
     for(let m=window.MM||0;m<=slut;m++){T=T0+m*60;window.MM=m+1;const F=[],ad=(id,p,u,l,ti)=>F.push({fordon:'90310010025'+id,lat:p[0],lon:p[1],linje:u?null:'metro:'+l,trip_id:ti||null,tid:T-15,bearing:0});
      for(let k=0;k<14;k++){const L=led.length-1,per=L*4,pos=(m+k*6.28)%per,i=pos<per/2?pos/2:(per-pos)/2,a=Math.floor(i);ad('001'+String(k).padStart(2,'0'),mix(S(led[a]),S(led[Math.min(L,a+1)]),i-a),0,'18')}
      if(m>=15&&m<=27){const i=9+(m-15)/2,a=Math.floor(i);ad('00070',mix(S(led[a]),S(led[a+1]),i-a),1)} // kör tomt till Hötorget
      if(m>=75)ad('00090',S('Hötorget'),0,'19');
      if(m>=30&&m<=40)ad('00055',S('Skogskyrkogården'),0,'18',tr('18','Alvik')[0]?.[0]); // tystnar med tur
      if(m>=50)ad('10009',mix(S('Västra skogen'),S('Solna centrum'),Math.min(1,Math.max(0,m-54)/3)),1);
      if(m>=70&&m<=86)ad('00056',S('Fridhemsplan'),1);
      TK.und.stor(window.STOR&&m>=35?[{id:'9',rubrik:'Förseningar och inställda avgångar',text:'på grund av växelfel',cat:'Växelfel',akut:true,fran:T0+35*60,till:T0+9e3,linjer:[{nummer:'17'},{nummer:'18'},{nummer:'19'}]}]:[],T);
      const tu=[],V=id=>'90310010025'+id;
      if(m>=1&&m<(window.LG||34))tu.push({id:t17[0],veh:V('00072'),rel:0,s:[{q:9,a:T0+300,d:T0+330,id:pl('Hötorget',1)},{q:10,a:T0+780,d:0,id:pl('Odenplan',1)}]},{id:u17[0],veh:V('00072'),rel:0,s:[{q:1,a:0,d:T0+(window.LG||34)*60,id:pl('Odenplan',2)},{q:2,a:T0+(window.LG||34)*60+160,d:0,id:pl('Hötorget',2)}]});
      if(m>=14&&m<(window.LG||34))tu.push({id:'',veh:V('00072'),rel:1,s:[{q:1,a:0,d:T0+840,id:pl('Odenplan',1)}]});
      if(m>=90&&m<100)tu.push({id:'',veh:V('00080'),rel:1,s:[{q:1,a:0,d:T0+5400,id:pl('T-Centralen',1)},{q:9,a:T0+6000,d:0,id:pl('Tekniska högskolan',1)}]});
      TK.ext.takeTU({ts:T-20,t:tu});TK.take({fordon:F,vehicle_positions:{feed_tid:T-10}});
      const x=TK.und.undra(T).filter(x=>x.vis).map(x=>`STEG${x.vis} ${x.s}/${x.gr}/nr${x.id}/${Math.round((T-x.a)/60)>=30?'30+':'nu'}`).join(' | ');if(x!=f){log.push(m+': '+x);f=x}}
     return log.join('\n')}"""
    if 'lang' in sys.argv: g.evaluate('window.LG=48')
    if 'stor' in sys.argv: g.evaluate('window.STOR=1')
    print(g.evaluate(js,36)); g.wait_for_timeout(300); g.screenshot(path='/tmp/a1.png')
    g.click('#und details > summary'); g.wait_for_timeout(150); g.click('[data-spar]'); g.wait_for_timeout(300); print('efter klick:',g.evaluate("document.querySelector('#und').innerText")[:160]); print('ruta:',g.evaluate("document.querySelector('#toast').innerText")); g.screenshot(path='/tmp/a2.png'); print(g.evaluate("localStorage.getItem('tk-spar')"))
    print(g.evaluate(js,50)); print('ruta:',g.evaluate("document.querySelector('#toast').innerText"))
    print(g.evaluate(js,76)); print(g.evaluate("localStorage.getItem('tk-spar')"))
    g.click('nav [data-v=sido]'); g.wait_for_timeout(300); t=g.evaluate("document.querySelector('#sheet').innerText"); i=t.index('Särskilda'); print(t[i:i+420]); print([x for x in t.split('\n') if 'Kortare' in x]); b.close()
