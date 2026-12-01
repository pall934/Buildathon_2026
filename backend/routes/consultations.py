from datetime import datetime
from backend.services.medication_service import now_local
from flask import Blueprint,render_template,request,redirect,url_for,abort
from flask_login import current_user
from extensions import db
from models import Appointment,Consultation,DoctorProfile
from backend.security import roles_required,audit
from backend.routes.appointments import owned, eligible
from backend.services.call_records import active, finish
consultations=Blueprint('consultations',__name__,url_prefix='/consultations')
@consultations.route('/')
@roles_required('patient','doctor')
def index():
    return render_template('consultations.html',rows=Appointment.query.filter_by(**{current_user.role+'_id':current_user.id}).filter(Appointment.status.in_(['confirmed','completed'])).all())
@consultations.route('/<int:aid>',methods=['GET','POST'])
@roles_required('patient','doctor')
def room(aid):
    a=owned(aid)
    if a.status not in ('confirmed','completed'): abort(403)
    if request.method=='POST':
        if a.status!='confirmed': abort(409)
        action=request.form.get('action')
        if action=='checkin' and current_user.role=='patient': a.checked_in=True
        elif current_user.role=='doctor' and DoctorProfile.query.filter_by(user_id=current_user.id,verified=True).first():
            if action=='admit' and a.checked_in: a.admitted=True
            elif action=='complete' and a.admitted:
                if request.form.get('approved')!='yes': abort(400)
                follow = request.form.get('follow_up_date','').strip()
                try: follow = datetime.fromisoformat(follow) if follow else None
                except ValueError: abort(400)
                if follow and (follow.tzinfo or follow <= now_local()): abort(400)
                db.session.add(Consultation(appointment_id=a.id,follow_up_date=follow,summary=request.form.get('summary','')[:10000],prescription=request.form.get('prescription','')[:10000],approved=True)); a.status='completed'; a.admitted=False
            else: abort(400)
        else: abort(403)
        audit('Consultation updated','consultations'); db.session.commit(); return redirect(url_for('consultations.room',aid=aid))
    return render_template('consultation_room.html',a=a,records=Consultation.query.filter_by(appointment_id=aid,approved=True).all())


from flask import jsonify
from backend.services.socket_service import exchange

@consultations.route('/<int:aid>/signal', methods=['POST'])
@roles_required('patient','doctor')
def signal(aid):
    a=owned(aid)
    if a.status!='confirmed' or not a.admitted or not a.checked_in or a.consultation_type not in ('audio','video'):
        abort(403)
    if not DoctorProfile.query.filter_by(user_id=a.doctor_id,verified=True).first():
        abort(403)
    data=request.get_json(silent=True)
    if not isinstance(data,dict): abort(400)
    if not eligible(a): abort(403)
    if data.get('action')!='end' and not active().filter_by(appointment_id=aid).filter_by(state='accepted').first() and not active().filter_by(appointment_id=aid,state='connected').first(): abort(409)
    result=exchange(aid,current_user.role,data)
    return jsonify(result)
