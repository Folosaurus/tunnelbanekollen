from playwright.sync_api import sync_playwright as P
with P() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox']); c=b.new_context(viewport={'width':390,'height':844},device_scale_factor=1.3,timezone_id='Europe/Stockholm'); g=c.new_page(); g.on('pageerror',lambda e:print('ERR',e)); g.route('**/*',lambda r:r.abort() if r.request.url.startswith('http') else r.continue_()); U='file:///home/claude/Tunnelbanekollen.html'
    V=lambda:g.evaluate("(q=>q.hidden?'(ingen ruta)':q.innerText.replace(/\\n+/g,' | '))(document.querySelector('#nym'))")
    g.goto(U); g.wait_for_timeout(1700); print('första gången:',V())
    # låtsas att två mönster inte fanns förra gången
    g.evaluate("()=>{const n=JSON.parse(localStorage['tk-nym']);n.sedda=n.sedda.filter(x=>!(x.s=='Odenplan'&&x.t>=1409&&x.t<=1420&&x.ty!='v'));localStorage['tk-nym']=JSON.stringify(n)}"); g.reload(); g.wait_for_timeout(1700); print('nytt:',V()); g.screenshot(path='/tmp/n1.png')
    g.reload(); g.wait_for_timeout(1700); print('kvar tills den stängs:',V()); g.click('[data-nym=las]'); g.wait_for_timeout(300); print(g.evaluate("document.querySelector('#sheet').innerText")[:200].replace('\n',' | '),V()); g.locator('#sheet details.dh > summary').first.click(); g.wait_for_timeout(200); g.screenshot(path='/tmp/n2.png')
    g.reload(); g.wait_for_timeout(1700); print('efter läst:',V())
    g.evaluate("()=>{const n=JSON.parse(localStorage['tk-nym']);n.t0='2026-09-24';localStorage['tk-nym']=JSON.stringify(n)}"); g.reload(); g.wait_for_timeout(1700); print('ny tidtabell:',V()); g.click('[data-nym=x]'); print('stängd:',V()); b.close()
