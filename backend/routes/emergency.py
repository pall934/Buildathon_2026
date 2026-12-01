from flask import Blueprint,render_template,request,redirect,url_for,abort,flash,current_app,send_from_directory
from flask_login import current_user
from extensions import db
from backend.security import roles_required,audit
from datetime import datetime,date
from math import isfinite
from models import EmergencyProfile,PatientProfile
import secrets,io,base64,qrcode
emergency=Blueprint('emergency',__name__,url_prefix="/emergency")
@emergency.route('/',methods=['GET','POST'])
@roles_required('patient')
def index():
    r=EmergencyProfile.query.filter_by(patient_id=current_user.id).first()
    if request.method=='POST':
        if request.form.get('action') not in ('enable','disable'): abort(400)
        if request.form.get('action')=='enable' and request.form.get('consent')!='yes': abort(400)
        if not r: r=EmergencyProfile(patient_id=current_user.id); db.session.add(r)
        r.enabled=request.form.get('action')=='enable'; r.public_token=secrets.token_urlsafe(32); r.consent_at=datetime.utcnow(); audit('Emergency sharing changed','emergency'); db.session.commit(); return redirect(url_for('emergency.index'))
    link=qr=offline_qr=None
    if r and r.enabled:
        link=url_for('emergency.public',token=r.public_token,_external=True); b=io.BytesIO(); qrcode.make(link).save(b,format='PNG'); qr=base64.b64encode(b.getvalue()).decode()
    if request.args.get('offline')=='yes' and r and r.enabled:
        p=PatientProfile.query.filter_by(user_id=current_user.id).first()
        if p:
            content='Emergency information (self-reported; verify clinically)\nBlood group: '+str(p.blood_group or 'Unknown')[:40]+'\nAllergies: '+str(p.allergies or 'Not recorded')[:350]+'\nEmergency contact: '+str(p.emergency_contact or 'Not recorded')[:100]+'\nPhone: '+str(p.emergency_phone or 'Not recorded')[:60]
            b=io.BytesIO(); qrcode.make(content).save(b,format='PNG'); offline_qr=base64.b64encode(b.getvalue()).decode()
    return render_template('emergency.html',link=link,qr=qr,offline_qr=offline_qr)
@emergency.get('/public/<token>')
def public(token):
    r=EmergencyProfile.query.filter_by(public_token=token,enabled=True).first_or_404(); p=PatientProfile.query.filter_by(user_id=r.patient_id).first_or_404(); return render_template('emergency_public.html',p=p)
