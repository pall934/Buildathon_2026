from datetime import datetime, timedelta, timezone
from extensions import db
from models import Appointment, Notification, User

def now(): return datetime.now(timezone.utc).replace(tzinfo=None)

class CallRecord(db.Model):
    __tablename__ = 'call_records'
    id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(db.Integer, db.ForeignKey('appointments.id'), nullable=False)
    caller_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    receiver_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    state = db.Column(db.String(24), nullable=False, default='ringing')
    created = db.Column(db.DateTime, default=now, nullable=False)
    touched = db.Column(db.DateTime, default=now, nullable=False)
    connected = db.Column(db.DateTime)
    ended = db.Column(db.DateTime)
    caller_seen = db.Column(db.DateTime)
    receiver_seen = db.Column(db.DateTime)

    @property
    def duration(self):
        return max(0,int(((self.ended or now())-self.connected).total_seconds())) if self.connected else 0

def active(): return CallRecord.query.filter(CallRecord.state.in_(['ringing','accepted','connected']))
def involved(q,uid): return q.filter(db.or_(CallRecord.caller_id==uid,CallRecord.receiver_id==uid))
def finish(r,state):
    r.state=state; r.ended=now()
    if state=='missed':
        for uid in (r.caller_id,r.receiver_id):
            key=f'call-missed:{r.id}:{uid}'
            if not Notification.query.filter_by(dedupe_key=key).first():
                db.session.add(Notification(user_id=uid,title='Missed consultation call',message='An unanswered call is available in your appointment history.',category='appointments',dedupe_key=key))

def expire():
    for r in active().all():
        a=db.session.get(Appointment,r.appointment_id)
        if not a or a.status not in ('pending','confirmed'): finish(r,'ended'); continue
        if r.state=='ringing' and r.created<now()-timedelta(seconds=90):
            finish(r,'missed')
            if a.status=='pending': a.status='missed'
        elif r.state in ('accepted','connected') and r.touched<now()-timedelta(seconds=45): finish(r,'disconnected')

def occupied(*ids):
    return active().filter(db.or_(CallRecord.caller_id.in_(ids),CallRecord.receiver_id.in_(ids))).first() is not None

def start(a,caller,receiver,state='ringing'):
    r=CallRecord(appointment_id=a.id,caller_id=caller,receiver_id=receiver,state=state); db.session.add(r); db.session.flush(); return r
