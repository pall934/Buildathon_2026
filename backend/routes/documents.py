from flask import Blueprint,render_template,request,redirect,url_for,abort,flash,current_app,send_from_directory
from flask_login import current_user
from extensions import db
from backend.security import roles_required,audit
from datetime import datetime,date
from math import isfinite
from models import Document, DocumentShare, User, DoctorProfile, Appointment
from pathlib import Path
from uuid import uuid4
from werkzeug.utils import secure_filename
documents=Blueprint('documents',__name__,url_prefix="/documents")
@documents.route('/',methods=['GET','POST'])
@roles_required('patient')
def index():
    if request.method=='POST':
        f=request.files.get('file')
        if not f or not f.filename or not f.filename.lower().endswith('.pdf') or f.stream.read(5)!=b'%PDF-': abort(400)
        f.stream.seek(0); folder=Path(current_app.config['UPLOAD_FOLDER'])/'documents'; folder.mkdir(parents=True,exist_ok=True); name=uuid4().hex+'.pdf'; path=folder/name
        try:
            f.save(path); db.session.add(Document(owner_id=current_user.id,title=request.form.get('title','')[:200],category=request.form.get('category','')[:100],original_filename=secure_filename(f.filename) or 'document.pdf',stored_filename=name)); audit('Document uploaded','documents'); db.session.commit()
        except Exception:
            db.session.rollback(); path.unlink(missing_ok=True); raise
        return redirect(url_for('documents.index'))
    return render_template('documents.html',rows=Document.query.filter_by(owner_id=current_user.id).all())
@documents.get('/download/<int:rid>')
@roles_required('patient','doctor')
def download(rid):
    r=db.session.get(Document,rid)
    if not r or not allowed(r): abort(404)
    audit('Document downloaded','documents'); db.session.commit(); return send_from_directory(Path(current_app.config['UPLOAD_FOLDER'])/'documents',r.stored_filename,as_attachment=True,download_name=r.original_filename)


def allowed(r):
    if r.owner_id==current_user.id: return True
    owner=db.session.get(User,r.owner_id)
    return bool(owner and owner.active and current_user.role=='doctor' and DoctorProfile.query.filter_by(user_id=current_user.id,verified=True).first() and DocumentShare.query.filter_by(document_id=r.id,shared_with=current_user.id,active=True).first())

@documents.post('/share/<int:rid>')
@roles_required('patient')
def share(rid):
    r=Document.query.filter_by(id=rid,owner_id=current_user.id).first_or_404()
    u=User.query.filter_by(email=request.form.get('email','').strip().lower(),role='doctor',active=True).first()
    if not u or not DoctorProfile.query.filter_by(user_id=u.id,verified=True).first() or not Appointment.query.filter_by(patient_id=current_user.id,doctor_id=u.id).filter(Appointment.status.in_(['confirmed','completed'])).first(): abort(400)
    if request.form.get('consent')!='yes': abort(400)
    db.session.execute(db.text('BEGIN IMMEDIATE'))
    row=DocumentShare.query.filter_by(document_id=r.id,shared_with=u.id).first()
    if row: row.active=True
    else: db.session.add(DocumentShare(document_id=r.id,shared_with=u.id,active=True))
    audit('Document shared','documents'); db.session.commit(); return redirect(url_for('documents.index'))

@documents.post('/revoke/<int:rid>')
@roles_required('patient')
def revoke(rid):
    r=Document.query.filter_by(id=rid,owner_id=current_user.id).first_or_404()
    DocumentShare.query.filter_by(document_id=r.id).update({'active':False}); audit('Document shares revoked','documents'); db.session.commit(); return redirect(url_for('documents.index'))

@documents.get('/shared')
@roles_required('doctor')
def shared():
    rows=Document.query.join(DocumentShare,DocumentShare.document_id==Document.id).filter(DocumentShare.shared_with==current_user.id,DocumentShare.active==True).all()
    return render_template('shared_documents.html',rows=[r for r in rows if allowed(r)])
