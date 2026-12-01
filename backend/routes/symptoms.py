from flask import Blueprint,render_template,request,redirect,url_for,abort,flash,current_app,send_from_directory
from flask_login import current_user
from extensions import db
from backend.security import roles_required,audit
from datetime import datetime,date
from math import isfinite
from models import Symptom
symptoms=Blueprint('symptoms',__name__,url_prefix="/symptoms")
@symptoms.route('/',methods=['GET','POST'])
@roles_required('patient')
def index():
    if request.method=='POST':
        name=request.form.get('symptom','').strip()[:200]
        try: severity=int(request.form.get('severity',''))
        except ValueError: abort(400)
        if not name or not 1<=severity<=10: abort(400)
        db.session.add(Symptom(patient_id=current_user.id,symptom=name,severity=severity,duration=request.form.get('duration','')[:100],notes=request.form.get('notes','')[:2000])); audit('Symptom recorded','symptoms'); db.session.commit(); return redirect(url_for('symptoms.index'))
    return render_template('symptoms.html',rows=Symptom.query.filter_by(patient_id=current_user.id).order_by(Symptom.created_at.desc()).all())
