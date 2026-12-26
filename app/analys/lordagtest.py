"""Provar att samma plats samma veckodag blir mönster: påhittade tomma tåg läggs in vid Stadion i en tillfällig kopia av arkivet"""
import sys,os,time,json,gzip,shutil,datetime as dt,subprocess
os.environ['TZ']='Europe/Stockholm';time.tzset(); sys.dont_write_bytecode=True; import sido
def prov(dagar):
    M='/tmp/lp'; shutil.rmtree(M,ignore_errors=True); shutil.copytree('/tmp/dw/perioder',M)
    for d,h,m in dagar:
        t=int(dt.datetime.fromisoformat(f'{d}T{h:02}:{m:02}').timestamp()); f=f'{M}/{d}.per.csv.gz'; x=gzip.open(f,'rt').read()
        x+=f'720299,{t-300},59.32300,18.06700,0,2200,0,{t},59.34074,18.08173,0,2200,{t-300},59.32300,18.06700\n'; gzip.open(f,'wt').write(x)
    return sido.build(M,'2026-11-28',{'2026-12-22','2026-12-23','2026-12-24'},'/tmp/dw/larm')
J=prov([]); print('utan',J['w'])
J=prov([('2026-11-28',11,50),('2026-12-05',12,20)]); print('två lördagar av fyra',J['w'])
J=prov([('2026-11-28',11,50),('2026-12-05',12,20),('2026-12-19',11,40)]); print('tre lördagar',J['w'],sum(x[0]=='Stadion' for x in J['x']))
A=json.load(open('/tmp/app_ref.json')); A['sido']['w']=J['w']+[['Hötorget',2,2,2,[1797400000,1798004800]]]; json.dump(A,open('/tmp/rt/app.json','w'),ensure_ascii=False); subprocess.run(['python3','build.py'])
from playwright.sync_api import sync_playwright as P
with P() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox']); g=b.new_page(timezone_id='Europe/Stockholm'); g.on('pageerror',lambda e:print('ERR',e)); g.goto('file:///home/claude/Tunnelbanekollen.html'); g.wait_for_timeout(1200); g.click('nav [data-v=mer]'); g.click('[data-go=sido]'); t=g.evaluate("document.querySelector('#sheet').innerText"); i=t.index('Liljeholmen'); print(t[i:i+520]); b.close()
shutil.copy('/tmp/app_ref.json','/tmp/rt/app.json'); subprocess.run(['python3','build.py'])
