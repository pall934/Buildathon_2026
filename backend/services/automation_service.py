from datetime import timedelta
import json
from extensions import db
from models import User, Medication, Appointment, Consultation, CaregiverAccess, AutomationLog, Notification
from backend.services.medication_service import now_local, occurrences, log_for
from backend.services.notification_service import notify

EVENTS = ('medication_reminder','missed_medication','refill_reminder','expiry_reminder','appointment_reminder','followup_reminder','weekly_health_summary','caregiver_alert')

def run_event(event):
    if event not in EVENTS: raise ValueError('Unknown event')
    now = now_local(); day = now.date()
    db.session.execute(db.text('BEGIN IMMEDIATE'))
    for u in User.query.filter_by(role='patient',active=True).all():
        def send(key,title,message,uid=None):
            notify(uid or u.id, 'auto:'+event+':'+str(u.id)+':'+key,title,message)
        if event in EVENTS[:4] or event == 'caregiver_alert':
            for m in Medication.query.filter_by(patient_id=u.id,active=True,verified=True).all():
                if not m.start_date or day < m.start_date or (m.end_date and day > m.end_date): continue
                key=f'{m.id}:{day}'
                if event == 'refill_reminder' and m.stock is not None and m.stock <= (m.refill_threshold or 0):
                    notify(u.id,f'med:{u.id}:{m.id}:{day}:stock','Stock review',f'Review remaining stock for {m.name}.')
                if event == 'expiry_reminder' and m.expiry_date and m.expiry_date <= day+timedelta(days=30):
                    notify(u.id,f'med:{u.id}:{m.id}:{day}:expiry','Expiry review',f'Check expiry date for {m.name}: {m.expiry_date}.')
                for at in occurrences(m,day):
                    if event == 'medication_reminder' and at <= now < at+timedelta(minutes=60) and not log_for(m,at):
                        notify(u.id,f'med:{u.id}:{m.id}:{day}:{at.time()}','Medication schedule',f'Review your scheduled medication {m.name} at {at:%H:%M}. Follow your clinician’s instructions.')
                    if event in ('missed_medication','caregiver_alert') and at+timedelta(hours=1)<=now and not log_for(m,at):
                        if event == 'missed_medication':
                            send(key+str(at.time()),'Unrecorded medication',f'No outcome recorded for {m.name} at {at:%H:%M}. Do not double doses.')
                        else:
                            for access in CaregiverAccess.query.filter_by(patient_id=u.id,status='approved').all():
                                caregiver=db.session.get(User,access.caregiver_id)
                                if caregiver and caregiver.active and caregiver.role=='caregiver' and 'medications' in json.loads(access.permissions or '[]'):
                                    send(key+str(at.time())+':'+str(caregiver.id),'Medication record review','An authorized patient has an unrecorded medication outcome. Check with them.',caregiver.id)
        if event == 'appointment_reminder':
            for a in Appointment.query.filter_by(patient_id=u.id,status='confirmed').all():
                if now <= a.appointment_time <= now+timedelta(days=1):
                    send(f'{a.id}:{a.appointment_time}','Appointment reminder',f'Appointment scheduled for {a.appointment_time:%d %b %H:%M}.')
        if event == 'followup_reminder':
            for c in Consultation.query.join(Appointment,Appointment.id==Consultation.appointment_id).filter(Appointment.patient_id==u.id,Consultation.approved==True).all():
                if c.follow_up_date and now <= c.follow_up_date <= now+timedelta(days=1):
                    send(f'{c.id}:{c.follow_up_date}','Follow-up reminder',f'Review follow-up scheduled for {c.follow_up_date:%d %b %H:%M}.')
        if event == 'weekly_health_summary':
            week=day-timedelta(days=day.weekday())
            count=Medication.query.filter_by(patient_id=u.id,active=True,verified=True).count()
            send(str(week),'Weekly health review',f'You have {count} active reviewed medication records. Review your timeline and appointments.')
    db.session.add(AutomationLog(workflow=event,event='scheduled review',status='success',details='Local notification review completed'))
    db.session.commit()
