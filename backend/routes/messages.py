from flask import Blueprint,render_template,request,redirect,url_for,abort,send_from_directory,current_app
from flask_login import current_user
from extensions import db
from models import Appointment,Message
from backend.security import roles_required
from backend.routes.appointments import owned
from pathlib import Path
from uuid import uuid4
messages=Blueprint('messages',__name__,url_prefix='/messages')
@messages.route('/')
@roles_required('patient','doctor')
def index():
    return render_template('messages.html',rows=Appointment.query.filter_by(**{current_user.role+'_id':current_user.id}).filter(Appointment.status.in_(['confirmed','completed'])).all(),a=None)
@messages.route('/<int:aid>',methods=['GET','POST'])
@roles_required('patient','doctor')
def thread(aid):
    a=owned(aid)
    if a.status not in ('confirmed','completed'): abort(403)
    if request.method=='POST':
        content=request.form.get('content','').strip()[:4000]; f=request.files.get('attachment'); name=None
        if f and f.filename:
            if Path(f.filename).suffix.lower()!='.pdf': abort(400)
            if f.stream.read(5)!=b'%PDF-': abort(400)
            f.stream.seek(0); name=uuid4().hex+'.pdf'; f.save(Path(current_app.config['UPLOAD_FOLDER'])/'messages'/name)
        if not content and not name: abort(400)
        db.session.add(Message(appointment_id=aid,sender_id=current_user.id,receiver_id=a.doctor_id if current_user.id==a.patient_id else a.patient_id,content=content,attachment=name)); db.session.commit(); return redirect(url_for('messages.thread',aid=aid))
    return render_template('messages.html',a=a,items=Message.query.filter_by(appointment_id=aid).order_by(Message.id).all())
@messages.route('/file/<int:mid>')
@roles_required('patient','doctor')
def download(mid):
    m=db.session.get(Message,mid)
    if not m or current_user.id not in (m.sender_id,m.receiver_id) or not m.attachment: abort(404)
    owned(m.appointment_id)
    return send_from_directory(Path(current_app.config['UPLOAD_FOLDER'])/'messages',m.attachment,as_attachment=True)
