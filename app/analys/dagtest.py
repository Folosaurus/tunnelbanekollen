from playwright.sync_api import sync_playwright as P
import json,time,subprocess,sys
R='/home/claude/tunnelbanekollen'; subprocess.run(['git','-C',R,'fetch','-q','origin','vakt']); L=json.loads(subprocess.check_output(['git','-C',R,'show','FETCH_HEAD:nu.json']))
b=json.load(open('/tmp/rt/app.json')); pl={}
for k,v in b['pl'].items(): pl.setdefault((v[0],str(v[1])),k)
r14=[t[0] for t in b['trips'] if t[1]=='14'][:2]; g17=[t[0] for t in b['trips'] if t[1]=='17'][:2]; D=L['t']-L['t']%86400-3600
h=lambda x,m:D+x*3600+m*60
# påhittade vändningar: många på ovanlig plats under stoppet, en lång i Åkeshov, en vanlig i Åkeshov
L['vand']=[['20%03d'%i,h(5,i*9),h(5,i*9+6),pl['Östermalmstorg','1'],pl['Östermalmstorg','2'],*r14] for i in range(6)]+[['00061',h(10,12),h(10,31),pl['Åkeshov','2'],pl['Åkeshov','3'],*g17],['00062',h(10,40),h(10,46),pl['Åkeshov','2'],pl['Åkeshov','3'],*g17]]; L['vfran']=h(4,0)
with P() as p:
    br=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
    for w in (390,360,430):
        g=br.new_context(viewport={'width':w,'height':844},device_scale_factor=1.3,timezone_id='Europe/Stockholm',has_touch=True).new_page(); g.on('pageerror',lambda e:print('ERR',e)); g.route('**/*',lambda r:r.abort() if r.request.url.startswith('http') else r.continue_()); g.goto('file:///home/claude/Tunnelbanekollen.html'); g.wait_for_timeout(1000)
        g.evaluate("j=>{TK.und.stor([]);TK.und.vakt(j)}",L); g.evaluate("()=>{const b=document.querySelector('nav [data-v=stnr]');b.dataset.n=2;b.classList.add('har')}")
        print(w,g.evaluate("[document.querySelector('nav').scrollWidth,document.querySelector('nav').clientWidth,...[...document.querySelectorAll('nav button')].map(b=>b.innerText+' '+Math.round(b.offsetWidth))].join(' | ')"))
        if w!=390: continue
        g.click('nav [data-v=dag]'); g.wait_for_timeout(300); print(g.evaluate("document.querySelector('#sheet').innerText")); g.screenshot(path='/tmp/d1.png')
        n=g.locator('#dagl details').count()
        for i in range(n): g.locator('#dagl details > summary').nth(i).click(); g.wait_for_timeout(60)
        print('---- öppna'); print(g.evaluate("document.querySelector('#dagl').innerText")); g.evaluate("j=>TK.und.vakt(j)",L); g.wait_for_timeout(100); print('öppna efter uppdatering',g.evaluate("document.querySelectorAll('#dagl details.dh[open]').length"),'av',n)
        g.evaluate("document.querySelector('#sheet').scrollTop=0"); g.screenshot(path='/tmp/d2.png'); g.click('[data-dord]'); g.wait_for_timeout(200); print('äldst först:',g.evaluate("[...document.querySelectorAll('#dagl .kl')].map(x=>x.innerText).join(' ')")); g.click('[data-dord]')
        g.click('[data-dg="1"]'); g.wait_for_timeout(300); print('igår:',g.evaluate("document.querySelector('#sheet').innerText")[:900])
        g.click('nav [data-v=sido]'); g.wait_for_timeout(300); g.evaluate("[...document.querySelectorAll('#sheet h3')].find(x=>x.innerText.startsWith('Särsk')).scrollIntoView()"); g.locator('#sheet details.dh > summary').first.click(); g.wait_for_timeout(200); g.screenshot(path='/tmp/d3.png')
    br.close()
