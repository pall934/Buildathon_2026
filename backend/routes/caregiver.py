from flask import Blueprint,render_template,request,redirect,url_for,abort,flash,current_app,send_from_directory
from flask_login import current_user
from extensions import db
from backend.security import roles_required,audit
from datetime import datetime,date
from math import isfinite
from models import CaregiverAccess,User,Medication,Appointment
import json
caregiver=Blueprint('caregiver',__name__,url_prefix="/caregiver")
@caregiver.route('/access',methods=['GET','POST'])
@roles_required('patient')
def access():
    if request.method=='POST':
        if request.form.get('consent') != 'yes': abort(400)
        permissions=[p for p in ('medications','appointments') if p in request.form.getlist('permissions')]
        if not permissions: abort(400)
        u=User.query.filter_by(email=request.form.get('email','').strip().lower(),role='caregiver',active=True).first()
        if not u: abort(400)
        r=CaregiverAccess.query.filter_by(patient_id=current_user.id,caregiver_id=u.id).first()
        if not r: r=CaregiverAccess(patient_id=current_user.id,caregiver_id=u.id); db.session.add(r)
        r.relationship=request.form.get('relationship','')[:100]; r.status='approved'; r.permissions=json.dumps(permissions); r.consent_at=datetime.utcnow(); audit('Caregiver access granted','caregiver'); db.session.commit(); return redirect(url_for('caregiver.access'))
    return render_template('caregiver_access.html',rows=CaregiverAccess.query.filter_by(patient_id=current_user.id).all(), names={u.id:u.name for u in User.query.join(CaregiverAccess,CaregiverAccess.caregiver_id==User.id).filter(CaregiverAccess.patient_id==current_user.id).all()})
@caregiver.post('/revoke/<int:rid>')
@roles_required('patient')
def revoke(rid):
    r=CaregiverAccess.query.filter_by(id=rid,patient_id=current_user.id).first_or_404(); r.status='revoked'; audit('Caregiver access revoked','caregiver'); db.session.commit(); return redirect(url_for('caregiver.access'))
def authorized(permission=None):
    result=[]
    for r in CaregiverAccess.query.filter_by(caregiver_id=current_user.id,status='approved').all():
        patient=db.session.get(User,r.patient_id)
        if not patient or not patient.active or patient.role!='patient': continue
        try: permissions=json.loads(r.permissions or '[]')
        except (ValueError,TypeError): continue
        if isinstance(permissions,list) and any(p in permissions for p in ('medications','appointments')) and (permission is None or permission in permissions): result.append(r.patient_id)
    return result
@caregiver.get('/family')
@roles_required('caregiver')
def family(): return render_template('caregiver/family.html',rows=User.query.filter(User.id.in_(authorized())).all())
@caregiver.get('/monitoring')
@roles_required('caregiver')
def monitoring(): return render_template('caregiver/monitoring.html',names={u.id:u.name for u in User.query.filter(User.id.in_(authorized('medications'))).all()},rows=Medication.query.filter(Medication.patient_id.in_(authorized('medications')),Medication.active==True).all())
@caregiver.get('/appointments')
@roles_required('caregiver')
def appointments(): return render_template('caregiver/monitoring.html',names={u.id:u.name for u in User.query.filter(User.id.in_(authorized('appointments'))).all()},rows=Appointment.query.filter(Appointment.patient_id.in_(authorized('appointments'))).all())
