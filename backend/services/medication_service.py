from datetime import datetime, timedelta, timezone, time
from models import Medication, MedicationSchedule, MedicationLog
from extensions import db
IST = timezone(timedelta(hours=5, minutes=30))
def now_local():
    return datetime.now(IST).replace(tzinfo=None)
def occurrences(med, day):
    if not med.active or not med.verified or not med.start_date or day < med.start_date or (med.end_date and day > med.end_date):
        return []
    return [datetime.combine(day, s.reminder_time) for s in MedicationSchedule.query.filter_by(medication_id=med.id, enabled=True).all()]
def log_for(med, at):
    return MedicationLog.query.filter_by(medication_id=med.id, scheduled_at=at).first()
