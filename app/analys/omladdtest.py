"""Provar att en öppen sida laddar om sig själv när en nyare version publicerats, och stannar på samma flik"""
import http.server,threading,os,time,email.utils
from playwright.sync_api import sync_playwright as P
F='/home/claude/Tunnelbanekollen.html'; T={'m':time.time()-7200}; N=[]
class H(http.server.BaseHTTPRequestHandler):
    def svar(s,b):
        s.send_response(200); s.send_header('Content-Type','text/html; charset=utf-8'); s.send_header('Last-Modified',email.utils.formatdate(T['m'],usegmt=True)); s.end_headers()
        if b: N.append(s.path); s.wfile.write(open(F,'rb').read())
    def do_GET(s): s.svar(1) if s.path.startswith('/k') else s.send_error(404)
    def do_HEAD(s): s.svar(0)
    def log_message(*a): pass
S=http.server.ThreadingHTTPServer(('127.0.0.1',8765),H); threading.Thread(target=S.serve_forever,daemon=True).start()
with P() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox']); g=b.new_context(timezone_id='Europe/Stockholm').new_page(); g.on('pageerror',lambda e:print('ERR',e)); g.route('**/*',lambda r:r.continue_() if '127.0.0.1' in r.request.url else r.abort()); g.goto('http://127.0.0.1:8765/k/'); g.wait_for_timeout(1500)
    g.click('[data-sv="Odenplan"]'); vis="document.dispatchEvent(new Event('visibilitychange'))"
    g.evaluate(vis); g.wait_for_timeout(800); print('samma version, laddningar:',len(N))
    T['m']=time.time(); g.evaluate("()=>{const d=Date.now;Date.now=()=>d()+7e4}"); g.evaluate(vis); g.wait_for_timeout(3500); print('ny version, laddningar:',len(N),N,g.evaluate("document.querySelector('#sheet h2').innerText"))
    g.evaluate("()=>{const d=Date.now;Date.now=()=>d()+7e4}"); g.evaluate(vis); g.wait_for_timeout(1500); print('ingen slinga:',len(N)); b.close()
