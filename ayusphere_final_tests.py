from pathlib import Path
import tempfile, shutil, subprocess, sys, os, sqlite3, json, urllib.request, re, time
ROOT=Path(__file__).resolve().parent
if '--isolated' not in sys.argv:
    if not (ROOT/'app.py').is_file(): sys.exit('Save this script in D:\\AyuSphere')
    with tempfile.TemporaryDirectory(prefix='ayu_test_') as tmp:
        dest=Path(tmp)
        for name in ('backend','templates','static','translations','ai','knowledge_base','knowledge','data','rag'):
            if (ROOT/name).is_dir(): shutil.copytree(ROOT/name,dest/name,ignore=shutil.ignore_patterns('__pycache__','*.db','*.sqlite','*.sqlite3'))
        for name in ('app.py','models.py','extensions.py','config.py'):
            shutil.copy2(ROOT/name,dest/name)
        shutil.copy2(__file__,dest/'test_runner.py')
        (dest/'database').mkdir(exist_ok=True)
        env=os.environ.copy(); env['PYTHONUTF8']='1'
        # Force database and upload settings before the application is imported.
        with (dest/'config.py').open('a',encoding='utf-8') as f:
            f.write('\nConfig.SQLALCHEMY_DATABASE_URI = '+repr('sqlite:///'+(dest/'database'/'test.db').as_posix())+'\nConfig.UPLOAD_FOLDER = '+repr(str(dest/'uploads'))+'\nConfig.SECRET_KEY = "isolated-test-only"\nConfig.SESSION_COOKIE_SECURE = False\nConfig.PWA_ENABLED = True\n')
        r=subprocess.run([sys.executable,str(dest/'test_runner.py'),'--isolated'],cwd=dest,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace')
        output=r.stdout+'\n'+r.stderr
        print(output)
        (ROOT/'final_test_results.txt').write_text(output,encoding='utf-8')
        print('Report:',ROOT/'final_test_results.txt')
        sys.exit(r.returncode)
from datetime import timedelta
from io import BytesIO
from html import unescape
from app import app
from extensions import db
from models import *
from backend.module_registry import ROLE_MODULES, COMMON
from backend.services.medication_service import now_local
from backend.services.call_records import CallRecord, now as call_now
from backend.routes.appointments import MarketplaceReview, MarketplaceFavourite
from backend.services.automation_service import EVENTS
app.config.update(TESTING=True,PROPAGATE_EXCEPTIONS=False)
assert Path(db_path:=app.config['SQLALCHEMY_DATABASE_URI'].removeprefix('sqlite:///')).resolve()==(ROOT/'database'/'test.db').resolve()
counts={'PASS':0,'FAIL':0,'WARN':0}
def test(name,fn):
    try:
        assert fn(), 'Unexpected result'
        state='PASS'; detail=''
    except Exception as e: state='FAIL'; detail=' '+str(e)
    counts[state]+=1; print(f'[{state}] {name}{detail}',flush=True)
def query(model,**kw):
    with app.app_context(): return model.query.filter_by(**kw).count()
def first(model,**kw):
    with app.app_context(): return model.query.filter_by(**kw).first().id
with app.app_context():
    ids={}
    for key,role in [('p','patient'),('q','patient'),('d','doctor'),('c','caregiver'),('a','admin')]:
        u=User(name='Synthetic '+key,email=key+'@test.invalid',role=role,active=True); u.set_password('SyntheticPass123!'); db.session.add(u); db.session.flush(); ids[key]=u.id
        if role=='patient': db.session.add(PatientProfile(user_id=u.id))
        if role=='doctor': db.session.add(DoctorProfile(user_id=u.id,verified=True,specialization='Synthetic',qualification='Test',registration_number='TEST'))
    db.session.commit()
clients={k:app.test_client() for k in ids}
def csrf(c,path='/dashboard'):
    s=c.get(path,follow_redirects=True).get_data(as_text=True)
    for pattern in [r'<meta\s+name="csrf-token"\s+content="([^"]+)"',r'name="csrf_token"\s+value="([^"]+)"']:
        m=re.search(pattern,s,re.S)
        if m:return unescape(m[1])
    raise RuntimeError('CSRF token unavailable at '+path)
def post(k,path,data=None,expected=302,**kw):
    c=clients[k]; token=csrf(c); return c.post(path,data=data,headers={'X-CSRFToken':token},**kw).status_code==expected
def get(k,path,expected=200): return clients[k].get(path,follow_redirects=True).status_code==expected
for k in ids:
    def login(k=k):
        c=clients[k]; token=csrf(c,'/auth/login'); r=c.post('/auth/login',data={'email':k+'@test.invalid','password':'SyntheticPass123!','csrf_token':token}); return r.status_code==302 and get(k,'/dashboard') and b'Synthetic '+k.encode() in c.get('/dashboard',follow_redirects=True).data
    test('Login '+k,login)
for k,role in [('p','patient'),('d','doctor'),('c','caregiver'),('a','admin')]:
    for slug in sorted(ROLE_MODULES[role]|COMMON): test(role+' navigation '+slug,lambda k=k,slug=slug:get(k,'/module/'+slug))
test('Patient denied admin',lambda:get('p','/admin/users',403))
test('Caregiver denied patient vault',lambda:get('c','/documents/',403))
test('Anonymous protected page redirects',lambda:app.test_client().get('/dashboard').status_code==302)
test('CSRF rejects missing token',lambda:clients['p'].post('/medications/add').status_code==400)
test('Medication create',lambda:post('p','/medications/add',dict(name='Synthetic medicine',ingredient='test-only',dosage='test',frequency='test',verified='yes')) and query(Medication,patient_id=ids['p'])==1)
mid=first(Medication,patient_id=ids['p'])
test('Medication ownership',lambda:get('q',f'/medications/{mid}',404))
test('Medication schedule',lambda:post('p',f'/medications/{mid}',dict(start=str(now_local().date()),stock='0',threshold='5',times='00:00',confirmed='yes',expiry=str(now_local().date()))) and query(Medication,id=mid,active=True)==1)
test('Caregiver consent required',lambda:post('p','/caregiver/access',{'email':'c@test.invalid','permissions':'medications'},400))
test('Caregiver medication grant',lambda:post('p','/caregiver/access',{'email':'c@test.invalid','permissions':'medications','consent':'yes'}) and b'Synthetic medicine' in clients['c'].get('/caregiver/monitoring').data)
test('Caregiver revoke',lambda:post('p',f'/caregiver/revoke/{first(CaregiverAccess)}') and b'Synthetic medicine' not in clients['c'].get('/caregiver/monitoring').data)
test('Favourite add',lambda:post('p',f'/appointments/favourite/{ids["d"]}') and query(MarketplaceFavourite,patient_id=ids['p'])==1)
test('Favourite remove',lambda:post('p',f'/appointments/favourite/{ids["d"]}') and query(MarketplaceFavourite,patient_id=ids['p'])==0)
test('Doctor slot creation',lambda:post('d','/appointments/availability',{'start':(now_local()+timedelta(days=1)).isoformat(timespec='minutes')},200) and query(DoctorAvailability)==1)
slot=first(DoctorAvailability)
test('Book slot',lambda:post('p','/appointments/book',{'slot':slot,'kind':'video'}) and query(Appointment,slot_id=slot,status='confirmed')==1)
aid=first(Appointment,slot_id=slot)
test('Double booking denied',lambda:post('q','/appointments/book',{'slot':slot,'kind':'video'},409))
test('Consultation ownership',lambda:get('q',f'/consultations/{aid}',404))
test('Uncompleted rating denied',lambda:post('p',f'/appointments/review/{aid}',{'score':5},400))
test('Call ring',lambda:post('p',f'/appointments/live/{aid}/ring',{},200) and query(CallRecord,appointment_id=aid,state='ringing')==1)
test('Busy protection',lambda:post('p',f'/appointments/live/{aid}/ring',{},409))
with app.app_context():
    r=CallRecord.query.filter_by(appointment_id=aid).first(); r.created=call_now()-timedelta(seconds=100); db.session.commit()
test('Missed call expiration',lambda:post('p','/appointments/live/poll',{},200) and query(CallRecord,appointment_id=aid,state='missed')==1)
test('Missed call notices',lambda:query(Notification,title='Missed consultation call')==2)
with app.app_context(): db.session.get(Appointment,aid).status='completed'; db.session.commit()
test('Completed consultation rating',lambda:post('p',f'/appointments/review/{aid}',{'score':5}) and query(MarketplaceReview,appointment_id=aid)==1)
test('Duplicate rating denied',lambda:post('p',f'/appointments/review/{aid}',{'score':5},409))
test('HealthLens bookmark',lambda:post('p','/healthlens/',{'content':'Synthetic public text','language':'en','action':'save'}) and query(Bookmark,user_id=ids['p'])==1)
test('Bookmark ownership',lambda:post('q',f'/healthlens/delete/{first(Bookmark)}',{},404))
test('Language preference',lambda:post('p','/preferences/language',{'language':'kn'}) and query(User,id=ids['p'],language='kn')==1)
test('Settings preference',lambda:post('p','/settings',{'theme':'dark','accessibility':'on'}) and query(User,id=ids['p'],theme='dark',accessibility=True)==1)
test('Document upload',lambda:post('p','/documents/',{'title':'Synthetic PDF','file':(BytesIO(b'%PDF-1.4\n%%EOF\n'),'test.pdf')}) and query(Document,owner_id=ids['p'])==1)
rid=first(Document)
test('Document ownership',lambda:get('q',f'/documents/download/{rid}',404))
test('Document consent sharing',lambda:post('p',f'/documents/share/{rid}',{'email':'d@test.invalid','consent':'yes'}) and get('d',f'/documents/download/{rid}'))
test('Document revoke',lambda:post('p',f'/documents/revoke/{rid}') and get('d',f'/documents/download/{rid}',404))
test('Automation rejects missing token',lambda:app.test_client().post('/automation/run/refill_reminder').status_code in (403,503))
cred=ROOT/'automation'/'credentials'; cred.mkdir(parents=True,exist_ok=True); (cred/'local_token.txt').write_text('isolated-test-token')
for event in EVENTS:
    test('Automation '+event,lambda event=event:app.test_client().post('/automation/run/'+event,headers={'X-AyuSphere-Token':'isolated-test-token'}).status_code==200)
with sqlite3.connect(ROOT/'database'/'test.db') as con:
    test('Isolated database integrity',lambda:con.execute('pragma integrity_check').fetchall()==[('ok',)])
    test('Isolated foreign keys',lambda:not con.execute('pragma foreign_key_check').fetchall())
for label,url in [('Flask','http://127.0.0.1:5000/api/health'),('Ollama','http://127.0.0.1:11434/api/tags'),('n8n','http://127.0.0.1:5678/healthz')]:
    def health(url=url,label=label):
        with urllib.request.urlopen(url,timeout=5) as r: data=json.load(r)
        return any(m.get('name')=='qwen3:1.7b' for m in data.get('models',[])) if label=='Ollama' else (data.get('application')=='AyuSphere' if label=='Flask' else data.get('status')=='ok')
    test(label+' live health (read only)',health)
print('MANUAL REQUIRED: actual AI generation, OCR accuracy, browser media, voice, extension, cold start, remote calling, scheduled n8n execution, full localization and clinical reference coverage.')
print('SUMMARY',counts)
sys.exit(bool(counts['FAIL']))
