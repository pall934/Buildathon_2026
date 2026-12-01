from models import Notification, Medication, User
from extensions import db
from backend.services.medication_service import now_local, occurrences, log_for
from datetime import timedelta

def notify(user_id, key, title, message):
    user = db.session.get(User, user_id)
    if not user or not user.active: return
    keys = [key]
    if key.startswith("med:"):
        _, uid, mid, day, suffix = key.split(":",4)
        event = {"stock":"refill_reminder","expiry":"expiry_reminder"}.get(suffix,"medication_reminder")
        keys.append(f"auto:{event}:{uid}:{mid}:{day}" + (suffix if event == "medication_reminder" else ""))
    if not Notification.query.filter(Notification.dedupe_key.in_(keys)).first():
        db.session.add(Notification(user_id=user_id, dedupe_key=key, title=title, message=message, category="medication"))

def refresh_medication_notifications(user_id):
    if not db.session.connection().connection.driver_connection.in_transaction:
        db.session.execute(db.text("BEGIN IMMEDIATE"))
    now = now_local()
    day = now.date()
    for med in Medication.query.filter_by(patient_id=user_id, active=True, verified=True).all():
        if not med.start_date or day < med.start_date or (med.end_date and day > med.end_date):
            continue
        prefix = f"med:{user_id}:{med.id}:{day}:"
        if med.stock is not None and med.stock <= (med.refill_threshold or 0):
            notify(user_id, prefix+"stock", "Stock review", f"Review remaining stock for {med.name}.")
        if med.expiry_date and med.expiry_date <= day + timedelta(days=30):
            notify(user_id, prefix+"expiry", "Expiry review", f"Check expiry date for {med.name}: {med.expiry_date}.")
        for at in occurrences(med, day):
            if at <= now < at + timedelta(hours=1) and not log_for(med, at):
                notify(user_id, prefix+str(at.time()), "Medication schedule", f"Review your scheduled medication {med.name} at {at:%H:%M}. Follow your clinician's instructions.")
    db.session.commit()
