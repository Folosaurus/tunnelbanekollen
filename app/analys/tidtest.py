from playwright.sync_api import sync_playwright as P
import json,subprocess,glob,os,sys
F=sys.argv[1]
j=json.loads(subprocess.check_output(['git','-C','/home/claude/tunnelbanekollen','show','origin/vakt:nu.json']))
with P() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox']); c=b.new_context(viewport={'width':390,'height':844},device_scale_factor=1.3,timezone_id='Europe/Stockholm'); g=c.new_page(); g.on('pageerror',lambda e:print('ERR',e)); g.goto(F); g.wait_for_timeout(5000)
    g.evaluate("j=>{TK.und.stor([]);TK.und.vakt(j)}",j); g.click('nav [data-v=stor]'); g.wait_for_timeout(600)
    print(g.evaluate("document.querySelector('#sheet').innerText")[:900]); g.click('#kol details summary'); g.wait_for_timeout(300); g.evaluate("j=>TK.und.vakt(j)",j); g.wait_for_timeout(300); print('öppen kvar',g.evaluate("document.querySelector('#kol details').open")); g.screenshot(path='/tmp/tid.png'); b.close()
