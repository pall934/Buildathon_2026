from flask import Blueprint,request,abort,jsonify,render_template,current_app
from pathlib import Path
from hmac import compare_digest
from extensions import db,csrf
from models import AutomationLog
from backend.security import roles_required
from backend.services.automation_service import EVENTS,run_event
automation=Blueprint('automation',__name__,url_prefix='/automation')
@automation.get('/')
@roles_required('admin')
def index():
    return render_template('admin/automation.html',events=EVENTS,rows=AutomationLog.query.order_by(AutomationLog.id.desc()).limit(50).all())
@automation.post('/run/<event>')
@csrf.exempt
def run(event):
    if request.remote_addr not in ('127.0.0.1','::1'): abort(403)
    path=Path(current_app.root_path)/'automation'/'credentials'/'local_token.txt'
    if not path.is_file(): abort(503)
    token=path.read_text(encoding='utf-8').strip()
    if not token or not compare_digest(request.headers.get('X-AyuSphere-Token','').encode(),token.encode()): abort(403)
    if event not in EVENTS: abort(404)
    try: run_event(event)
    except Exception:
        db.session.rollback(); current_app.logger.exception('Automation failed'); return jsonify(ok=False),500
    return jsonify(ok=True,event=event)
