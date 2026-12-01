from pathlib import Path
import socket, msvcrt
import os, sys, subprocess, shutil, json, re, sqlite3, time, urllib.request, webbrowser
ROOT=Path(__file__).resolve().parent
TOOLS=Path(r'D:\AyuSphere-Tools')
N8N=TOOLS/'npm-global'/'n8n.cmd'
ENV=os.environ.copy(); ENV.update(N8N_USER_FOLDER=str(TOOLS/'n8n-data'),OLLAMA_MODELS=str(TOOLS/'ollama-models'),N8N_LISTEN_ADDRESS='127.0.0.1',APP_HOST='127.0.0.1',APP_PORT='5000',OLLAMA_HOST='127.0.0.1:11434',N8N_PORT='5678')
EVENTS='medication_reminder missed_medication refill_reminder expiry_reminder appointment_reminder followup_reminder weekly_health_summary caregiver_alert'.split()
def get(url):
    try:
        with urllib.request.urlopen(url,timeout=2) as r: return json.load(r)
    except Exception: return None
def cli(*args):
    return subprocess.run(['cmd.exe','/d','/c',str(N8N),*args],cwd=ROOT,env=ENV,capture_output=True,text=True,timeout=120)
def publish():
    if get('http://127.0.0.1:5678/healthz') is not None: raise RuntimeError('Stop n8n with Ctrl+C in its own CMD before publishing.')
    if not N8N.is_file(): raise RuntimeError('n8n executable not found')
    r=cli('list:workflow'); print(r.stdout)
    if r.returncode: raise RuntimeError(r.stderr)
    ids={}
    for line in r.stdout.splitlines():
        if '|' not in line: continue
        ident,name=map(str.strip,line.split('|',1))
        if name in ['AyuSphere '+e for e in EVENTS]:
            if name in ids or not re.fullmatch(r'[A-Za-z0-9_-]+',ident): raise RuntimeError('Ambiguous workflow list')
            ids[name]=ident
    if len(ids)!=8: raise RuntimeError('Expected exactly eight named workflows; no changes made.')
    h=cli('publish:workflow','--help')
    if h.returncode or '--id' not in h.stdout+h.stderr: raise RuntimeError('Publish command unsupported; no changes made.')
    for name,ident in ids.items():
        r=cli('publish:workflow','--id='+ident)
        if r.returncode: raise RuntimeError('Publishing stopped at '+name+'; earlier workflows may be published. '+r.stderr)
        print('[PUBLISHED]',name,flush=True)
def wait(url):
    for _ in range(90):
        r=get(url)
        if r is not None: return r
        time.sleep(1)
    raise RuntimeError('Service not ready: '+url)
def guard(port):
    with socket.socket() as sock:
        sock.settimeout(1)
        if sock.connect_ex(('127.0.0.1',port))==0:
            raise RuntimeError(f'Port {port} occupied by an unresponsive or unexpected service. Close it manually.')
def start():
    with (ROOT/'.launcher.lock').open('a+b') as lock:
        lock.seek(0)
        try: msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError: raise RuntimeError('Another launcher is starting services.')
        try: start_services()
        finally:
            lock.seek(0); msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)
def start_services():
    tags=get('http://127.0.0.1:11434/api/tags')
    if tags is None:
        guard(11434)
        exe=shutil.which('ollama') or str(Path(os.environ['LOCALAPPDATA'])/'Programs'/'Ollama'/'ollama.exe')
        if not Path(exe).is_file(): raise RuntimeError('Ollama executable not found')
        subprocess.Popen([exe,'serve'],env=ENV,creationflags=subprocess.CREATE_NEW_CONSOLE)
        tags=wait('http://127.0.0.1:11434/api/tags')
    if not any(m.get('name')=='qwen3:1.7b' for m in tags.get('models',[])): raise RuntimeError('Running Ollama lacks qwen3:1.7b. Quit Ollama from the system tray and close its serve window, then double-click Start_AyuSphere.cmd again. No process was killed.')
    print('[PASS] Ollama model available')
    if get('http://127.0.0.1:5000/api/health') is None:
        guard(5000)
        subprocess.Popen([str(ROOT/'.venv'/'Scripts'/'python.exe'),str(ROOT/'app.py')],cwd=ROOT,env=ENV,creationflags=subprocess.CREATE_NEW_CONSOLE)
    health=wait('http://127.0.0.1:5000/api/health')
    if health.get('application')!='AyuSphere' or health.get('database')!='connected': raise RuntimeError('Unexpected Flask health response')
    print('[PASS] Flask health')
    if get('http://127.0.0.1:5678/healthz') is None:
        guard(5678)
        if not N8N.is_file(): raise RuntimeError('n8n executable missing')
        subprocess.Popen(['cmd.exe','/d','/c',str(N8N),'start'],cwd=ROOT,env=ENV,creationflags=subprocess.CREATE_NEW_CONSOLE)
    wait('http://127.0.0.1:5678/healthz'); print('[PASS] n8n health')
    webbrowser.open('http://127.0.0.1:5000')
def setup():
    if not (ROOT/'app.py').is_file(): raise RuntimeError('Save in D:\\AyuSphere')
    with sqlite3.connect((ROOT/'database'/'ayusphere.db').as_uri()+'?mode=ro',uri=True) as db:
        assert db.execute('pragma integrity_check').fetchall()==[('ok',)]
        assert not db.execute('pragma foreign_key_check').fetchall()
    print('[PASS] Live database integrity and foreign keys')
    launcher=ROOT/'Start_AyuSphere.cmd'
    content='@echo off\ncd /d "%~dp0"\n".venv\\Scripts\\python.exe" "ayusphere_final_setup.py" start\npause\n'
    if launcher.exists() and launcher.read_text()!=content: raise RuntimeError('Existing launcher differs; not overwritten')
    launcher.write_text(content)
    print('[CREATED] Start_AyuSphere.cmd')
    if input('Publish the eight previously authenticated workflows now? Type YES: ').strip()=='YES': publish()
    start()
if __name__=='__main__':
    try: start() if sys.argv[1:]==['start'] else setup()
    except Exception as e: print('[STOP]',e); sys.exit(1)
