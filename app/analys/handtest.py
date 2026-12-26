from playwright.sync_api import sync_playwright as P
import json,time
L=json.load(open('/tmp/nuh.json')); d=int(time.time())-L['t']
with P() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox']); c=b.new_context(viewport={'width':390,'height':1500},device_scale_factor=1.2,timezone_id='Europe/Stockholm'); g=c.new_page(); g.on('pageerror',lambda e:print('ERR',e)); g.route('**/*',lambda r:r.abort() if r.request.url.startswith('http') else r.continue_()); g.goto('file:///home/claude/Tunnelbanekollen.html'); g.wait_for_timeout(1200)
    F=[dict(fordon='90310010025'+i,lat=f['p'][0],lon=f['p'][1],linje=None if not f['tur'] else 'metro:14',trip_id=None,tid=int(time.time())-10,bearing=0) for i,f in L['tag'].items() if not f.get('tyst')]
    g.evaluate("([j,F])=>{const n=Math.floor(Date.now()/1e3);TK.und.stor([]);TK.ext.takeTU({ts:n-20,t:[]});TK.take({fordon:F,vehicle_positions:{feed_tid:n-10}});TK.und.vakt(j)}",[L,F]); g.wait_for_timeout(300); print(g.evaluate("document.querySelector('#und').innerText"))
    g.click('nav [data-v=mer]'); g.click('[data-go=sido]'); g.wait_for_timeout(300); print(g.evaluate("document.querySelector('#sheet').innerText")[:3800]); g.evaluate("[...document.querySelectorAll('#sheet h3')].find(x=>x.innerText.startsWith('Håller')).scrollIntoView()"); g.wait_for_timeout(200); g.screenshot(path='/tmp/hand.png')
    g.evaluate("()=>{const n=Date.now()/1e3|0,s=[['Stadion',5,2,2,[n-7*86400,n]],['Hötorget',5,3,3,[n-14*86400-600,n-7*86400,n]]];SID.w=s}") if False else None
    b.close()
