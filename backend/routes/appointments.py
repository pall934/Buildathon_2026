from datetime import datetime,timedelta
from uuid import uuid4
from flask import Blueprint,render_template,request,redirect,url_for,abort,flash
from flask_login import current_user
from extensions import db
from models import Appointment,DoctorAvailability,DoctorProfile,User
from backend.security import roles_required,audit
from backend.services.medication_service import now_local
appointments=Blueprint('appointments',__name__,url_prefix='/appointments')
def fictional(u):
    return bool(u and u.email.startswith("fictional-") and u.email.endswith("@ayusphere.test"))

from backend.services.call_records import CallRecord, active, involved, finish, expire, occupied, start, now as call_now

def expire_requests():
    db.session.execute(db.text("BEGIN IMMEDIATE")); expire()
    rows=Appointment.query.filter(Appointment.status=="pending",Appointment.slot_id==None,Appointment.appointment_time<now_local()-timedelta(seconds=90)).all()
    for a in rows: a.status="missed"
    db.session.commit()

def owned(aid):
    a=db.session.get(Appointment,aid)
    if not a or current_user.id not in (a.patient_id,a.doctor_id): abort(404)
    return a
@appointments.route('/')
@roles_required('patient','doctor')
def index():
    expire_requests()
    rows=Appointment.query.filter_by(**{current_user.role+'_id':current_user.id}).order_by(Appointment.appointment_time.desc()).all()
    slots=db.session.query(DoctorAvailability,User).join(User,User.id==DoctorAvailability.doctor_id).join(DoctorProfile,DoctorProfile.user_id==User.id).filter(DoctorProfile.verified==True,User.active==True,DoctorAvailability.available==True,DoctorAvailability.start_time>now_local()).all()
    doctors=db.session.query(User,DoctorProfile).join(DoctorProfile,DoctorProfile.user_id==User.id).filter(User.active==True,User.role=='doctor',DoctorProfile.verified==True).all()
    names={u.id:u.name for u in User.query.filter(User.id.in_([a.patient_id for a in rows]+[a.doctor_id for a in rows])).all()}
    ratings={i:(round(float(avg),1),count) for i,avg,count in db.session.query(Appointment.doctor_id,db.func.avg(MarketplaceReview.score),db.func.count(MarketplaceReview.id)).join(MarketplaceReview,MarketplaceReview.appointment_id==Appointment.id).filter(Appointment.status=='completed').group_by(Appointment.doctor_id).all()}
    favourites={x.doctor_id for x in MarketplaceFavourite.query.filter_by(patient_id=current_user.id).all()} if current_user.role=='patient' else set()
    reviewed={x.appointment_id for x in MarketplaceReview.query.filter(MarketplaceReview.appointment_id.in_([a.id for a in rows])).all()}
    return render_template('appointments.html',call_history=involved(CallRecord.query,current_user.id).order_by(CallRecord.id.desc()).limit(100).all(),ratings=ratings,favourites=favourites,reviewed=reviewed,rows=rows,slots=slots,doctors=doctors,names=names,now=now_local(),photo_ids={u.id for u,p in doctors if (photo_folder()/(str(u.id)+'.jpg')).is_file()})
@appointments.route('/availability',methods=['GET','POST'])
@roles_required('doctor')
def availability():
    profile=DoctorProfile.query.filter_by(user_id=current_user.id,verified=True).first()
    if request.method=='POST':
        if not profile: abort(403)
        try: start=datetime.fromisoformat(request.form['start'])
        except (ValueError,KeyError): abort(400)
        if start.tzinfo or start<=now_local(): abort(400)
        end=start+timedelta(minutes=30)
        db.session.execute(db.text('BEGIN IMMEDIATE'))
        if DoctorAvailability.query.filter(DoctorAvailability.doctor_id==current_user.id,DoctorAvailability.start_time<end,DoctorAvailability.end_time>start).first():
            db.session.rollback(); flash('Overlapping slot'); return redirect(url_for('appointments.availability'))
        db.session.add(DoctorAvailability(doctor_id=current_user.id,start_time=start,end_time=end,available=True)); db.session.commit()
    return render_template('availability.html',profile=profile,slots=DoctorAvailability.query.filter_by(doctor_id=current_user.id).all())
@appointments.route('/book',methods=['POST'])
@roles_required('patient')
def book():
    db.session.execute(db.text('BEGIN IMMEDIATE'))
    slot=db.session.get(DoctorAvailability,request.form.get('slot',type=int))
    if not slot or not slot.available or slot.start_time<=now_local() or not DoctorProfile.query.filter_by(user_id=slot.doctor_id,verified=True).first(): abort(409)
    owner=db.session.get(User,slot.doctor_id)
    if fictional(owner) or not owner or not owner.active or owner.role!='doctor': abort(409)
    kind=request.form.get('kind')
    if kind not in ('video','audio','message'): abort(400)
    slot.available=False
    db.session.add(Appointment(patient_id=current_user.id,doctor_id=slot.doctor_id,slot_id=slot.id,appointment_time=slot.start_time,consultation_type=kind,reason=request.form.get('reason','')[:1000],status='confirmed',room_id=uuid4().hex)); audit('Appointment booked','appointments'); db.session.commit()
    return redirect(url_for('appointments.index'))
@appointments.route('/<int:aid>/cancel',methods=['POST'])
@roles_required('patient','doctor')
def cancel(aid):
    db.session.execute(db.text('BEGIN IMMEDIATE')); a=owned(aid)
    if a.status not in ('pending','confirmed') or a.appointment_time<=now_local(): abort(409)
    a.status='cancelled'; slot=db.session.get(DoctorAvailability,a.slot_id)
    if slot: slot.available=True
    audit('Appointment cancelled','appointments'); db.session.commit(); return redirect(url_for('appointments.index'))
@appointments.route('/<int:aid>/reschedule',methods=['POST'])
@roles_required('patient')
def reschedule(aid):
    db.session.execute(db.text('BEGIN IMMEDIATE')); a=owned(aid); s=db.session.get(DoctorAvailability,request.form.get('slot',type=int))
    if a.status!='confirmed' or a.appointment_time<=now_local() or not s or not s.available or s.doctor_id!=a.doctor_id or s.start_time<=now_local() or not DoctorProfile.query.filter_by(user_id=a.doctor_id,verified=True).first(): abort(409)
    old=db.session.get(DoctorAvailability,a.slot_id)
    if old: old.available=True
    s.available=False; a.slot_id=s.id; a.appointment_time=s.start_time; a.checked_in=False; a.admitted=False; db.session.commit(); return redirect(url_for('appointments.index'))

@appointments.post('/request/<int:doctor_id>')
@roles_required('patient')
def request_call(doctor_id):
    kind=request.form.get('kind')
    if kind not in ('audio','video'): abort(400)
    db.session.execute(db.text('BEGIN IMMEDIATE'))
    u=db.session.get(User,doctor_id)
    if fictional(u) or not u or not u.active or u.role!='doctor' or not DoctorProfile.query.filter_by(user_id=doctor_id,verified=True).first(): abort(404)
    expire()
    if occupied(current_user.id,doctor_id): db.session.rollback(); flash('Participant is busy or ringing.'); return redirect(url_for('appointments.index'))
    existing=Appointment.query.filter_by(patient_id=current_user.id,doctor_id=doctor_id,status='pending',slot_id=None).first()
    if not existing:
        a=Appointment(patient_id=current_user.id,doctor_id=doctor_id,appointment_time=now_local(),consultation_type=kind,status='pending',room_id=uuid4().hex,reason='Instant consultation request'); db.session.add(a); db.session.flush(); start(a,current_user.id,doctor_id)
        audit('Instant consultation requested','appointments'); db.session.commit()
    else: db.session.rollback()
    flash('Request sent. Wait for doctor acceptance in Appointments.'); return redirect(url_for('appointments.index'))

@appointments.post('/request/<int:aid>/decision')
@roles_required('doctor','patient')
def decision(aid):
    expire_requests()
    db.session.execute(db.text('BEGIN IMMEDIATE')); a=owned(aid)
    if a.status!='pending' or a.slot_id is not None: abort(409)
    action=request.form.get('action')
    if action=='accept' and current_user.role=='doctor' and DoctorProfile.query.filter_by(user_id=current_user.id,verified=True).first():
        a.status='confirmed'; a.checked_in=True; a.admitted=True
    elif action=='decline' and current_user.role=='doctor' or action=='withdraw' and current_user.role=='patient': a.status='cancelled'
    else: abort(403)
    r=active().filter_by(appointment_id=a.id).first()
    if r:
        if a.status=='confirmed': r.state='accepted'; r.touched=call_now()
        else: finish(r,'declined' if action=='decline' else 'cancelled')
    audit('Instant consultation decision','appointments'); db.session.commit()
    return redirect(url_for('consultations.room',aid=aid) if a.status=='confirmed' else url_for('appointments.index'))

from flask import jsonify, current_app, send_from_directory
from pathlib import Path
from PIL import Image, ImageOps
from io import BytesIO
from time import monotonic
from backend.services.live_calls import lock,presence,invites

def eligible(a):
    return a.status=='confirmed' and a.consultation_type in ('audio','video') and all((u:=db.session.get(User,i)) and u.active for i in (a.patient_id,a.doctor_id)) and DoctorProfile.query.filter_by(user_id=a.doctor_id,verified=True).first() is not None

@appointments.post('/live/poll')
@roles_required('patient','doctor')
def live_poll():
    expire_requests()
    uid=current_user.id
    with lock:
        presence[uid]=monotonic()
        online=[i for i,t in presence.items() if monotonic()-t<20]
    calls=[]
    for r in involved(CallRecord.query,uid).filter(CallRecord.created>call_now()-timedelta(minutes=5)).all():
        a=db.session.get(Appointment,r.appointment_id)
        if not a: continue
        if r.receiver_id==uid and r.state=='ringing':
            u=db.session.get(User,r.caller_id)
            if u and u.active: calls.append(dict(id=a.id,name=u.name,kind=a.consultation_type,request=a.status=='pending'))
        elif r.caller_id==uid and r.state in ('accepted','declined','missed'):
            calls.append(dict(id=a.id,state=r.state,outgoing=True,call_id=r.id))
    ringing=set(); busy=set()
    for r in active().all():
        (ringing if r.state=='ringing' else busy).update((r.caller_id,r.receiver_id))
    return jsonify(busy=list(busy) if current_user.role=='patient' else [],ringing=list(ringing) if current_user.role=='patient' else [],online=online if current_user.role=='patient' else [],calls=calls)

@appointments.post('/live/<int:aid>/ring')
@roles_required('patient','doctor')
def live_ring(aid):
    db.session.execute(db.text('BEGIN IMMEDIATE')); expire(); a=owned(aid)
    if not eligible(a): abort(409)
    uid=current_user.id; other=a.doctor_id if uid==a.patient_id else a.patient_id
    if occupied(uid,other): abort(409)
    start(a,uid,other); db.session.commit(); return jsonify(ok=True)

@appointments.post('/live/<int:aid>/answer')
@roles_required('patient','doctor')
def live_answer(aid):
    db.session.execute(db.text('BEGIN IMMEDIATE')); expire(); a=owned(aid)
    if not eligible(a): abort(409)
    action=request.form.get('action')
    if action not in ('accept','decline'): abort(400)
    r=active().filter_by(appointment_id=aid,receiver_id=current_user.id,state='ringing').first()
    if not r: abort(409)
    if action=='accept':
        a.checked_in=True; a.admitted=True; r.state='accepted'; r.touched=call_now()
    else: finish(r,'declined')
    db.session.commit(); return jsonify(ok=True)

@appointments.post('/live/<int:aid>/media')
@roles_required('patient','doctor')
def media(aid):
    db.session.execute(db.text('BEGIN IMMEDIATE')); expire(); a=owned(aid)
    if not eligible(a) or not a.admitted or not a.checked_in: abort(403)
    action=request.form.get('action'); uid=current_user.id
    if action not in ('join','connected','heartbeat','end'): abort(400)
    r=active().filter_by(appointment_id=aid).first()
    if action=='join' and not r:
        if occupied(a.patient_id,a.doctor_id): abort(409)
        r=start(a,uid,a.doctor_id if uid==a.patient_id else a.patient_id,'accepted')
    if not r or r.state=='ringing': abort(409)
    if action=='end': finish(r,'ended')
    else:
        r.touched=call_now()
        if action=='connected':
            if uid==r.caller_id: r.caller_seen=call_now()
            else: r.receiver_seen=call_now()
            if r.caller_seen and r.receiver_seen and not r.connected: r.connected=call_now(); r.state='connected'
    db.session.commit(); return jsonify(ok=True)

def photo_folder():
    p=Path(current_app.config['UPLOAD_FOLDER'])/'profiles'; p.mkdir(parents=True,exist_ok=True); return p

@appointments.route('/photo',methods=['POST'])
@roles_required('doctor')
def photo_upload():
    path=photo_folder()/(str(current_user.id)+'.jpg')
    if request.form.get('action')=='remove': path.unlink(missing_ok=True)
    else:
        f=request.files.get('photo')
        if not f: abort(400)
        raw=f.read(5*1024*1024+1)
        if len(raw)>5*1024*1024: abort(413)
        try:
            with Image.open(BytesIO(raw)) as im:
                if im.width*im.height>20000000 or im.format not in ('JPEG','PNG','WEBP'): abort(400)
                out=ImageOps.fit(ImageOps.exif_transpose(im).convert('RGB'),(400,400)); b=BytesIO(); out.save(b,format='JPEG',quality=88)
        except (OSError,ValueError): abort(400)
        tmp=path.with_suffix('.tmp'); tmp.write_bytes(b.getvalue()); tmp.replace(path)
    return redirect(url_for('ui.profile'))

@appointments.get('/photo/<int:uid>')
@roles_required('patient','doctor')
def photo_view(uid):
    u=db.session.get(User,uid)
    if not u or not u.active or u.role!='doctor' or (uid!=current_user.id and not DoctorProfile.query.filter_by(user_id=uid,verified=True).first()): abort(404)
    return send_from_directory(photo_folder(),str(uid)+'.jpg',mimetype='image/jpeg')

class MarketplaceReview(db.Model):
    __tablename__ = 'marketplace_review'
    id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(db.Integer, db.ForeignKey('appointments.id'), nullable=False, unique=True)
    score = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.String(500), nullable=False, default='')
    __table_args__ = (db.CheckConstraint('score BETWEEN 1 AND 5'),)

class MarketplaceFavourite(db.Model):
    __tablename__ = 'marketplace_favourite'
    patient_id = db.Column(db.Integer, db.ForeignKey('users.id'), primary_key=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey('users.id'), primary_key=True)

@appointments.post('/review/<int:aid>')
@roles_required('patient')
def review(aid):
    db.session.execute(db.text('BEGIN IMMEDIATE'))
    a = owned(aid)
    score = request.form.get('score', type=int)
    if a.patient_id != current_user.id or a.status != 'completed' or fictional(db.session.get(User,a.doctor_id)) or score not in range(1,6): abort(400)
    if MarketplaceReview.query.filter_by(appointment_id=aid).first(): abort(409)
    db.session.add(MarketplaceReview(appointment_id=aid,score=score,comment=request.form.get('comment','').strip()[:500]))
    audit('Consultation rated','appointments'); db.session.commit()
    return redirect(url_for('appointments.index'))

@appointments.post('/favourite/<int:doctor_id>')
@roles_required('patient')
def favourite(doctor_id):
    db.session.execute(db.text('BEGIN IMMEDIATE'))
    u=db.session.get(User,doctor_id)
    if not u or not u.active or u.role!='doctor' or fictional(u) or not DoctorProfile.query.filter_by(user_id=doctor_id,verified=True).first(): abort(404)
    row=db.session.get(MarketplaceFavourite,(current_user.id,doctor_id))
    if row: db.session.delete(row)
    else: db.session.add(MarketplaceFavourite(patient_id=current_user.id,doctor_id=doctor_id))
    db.session.commit(); return redirect(url_for('appointments.index'))
