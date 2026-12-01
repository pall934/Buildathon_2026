from datetime import date, time, datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import current_user
from extensions import db
from models import Medication, MedicationSchedule, MedicationLog
from backend.security import roles_required, audit
from backend.services.medication_service import now_local, occurrences, log_for
from backend.services.notification_service import refresh_medication_notifications
medications = Blueprint("medications", __name__, url_prefix="/medications")
def owned(mid):
    m = db.session.get(Medication, mid)
    if not m or m.patient_id != current_user.id: abort(404)
    return m
@medications.route("/")
@roles_required("patient")
def index():
    refresh_medication_notifications(current_user.id)
    meds = Medication.query.filter_by(patient_id=current_user.id).order_by(Medication.id.desc()).all()
    now = now_local()
    rows = [(m, at, log_for(m, at)) for m in meds for at in occurrences(m, now.date())]
    logs = MedicationLog.query.join(Medication, Medication.id == MedicationLog.medication_id).filter(Medication.patient_id == current_user.id, MedicationLog.scheduled_at >= datetime.combine(now.date()-timedelta(days=6),time.min)).all()
    taken = sum(l.status == "taken" for l in logs)
    missed = sum(l.status == "missed" for l in logs)
    return render_template("medications.html", meds=meds, rows=rows, now=now, taken=taken, missed=missed)
@medications.route("/add", methods=["POST"])
@roles_required("patient")
def add():
    name = request.form.get("name", "").strip()
    dose = request.form.get("dosage", "").strip()
    freq = request.form.get("frequency", "").strip()
    if not name or not dose or not freq or request.form.get("verified") != "yes": abort(400)
    db.session.add(Medication(patient_id=current_user.id,name=name[:150],dosage=dose[:100],frequency=freq[:100],active_ingredient=request.form.get("ingredient", "")[:150],verified=True,active=False))
    audit("Medication recorded", "medications")
    db.session.commit()
    return redirect(url_for("medications.index"))
@medications.route("/<int:mid>", methods=["GET","POST"])
@roles_required("patient")
def detail(mid):
    m = owned(mid)
    if request.method == "POST":
        try:
            start = date.fromisoformat(request.form["start"])
            end = date.fromisoformat(request.form["end"]) if request.form.get("end") else None
            expiry = date.fromisoformat(request.form["expiry"]) if request.form.get("expiry") else None
            stock = int(request.form["stock"]); threshold = int(request.form["threshold"])
            times = sorted(set(time.fromisoformat(x.strip()) for x in request.form.get("times", "").split(",") if x.strip()))
            if not times or len(times)>12 or any(t.tzinfo or t.second or t.microsecond for t in times) or (end and end<start) or not 0<=stock<=100000 or not 0<=threshold<=100000 or not m.verified or request.form.get("confirmed") != "yes": raise ValueError()
        except (ValueError, KeyError):
            flash("Check dates, stock, confirmation and HH:MM times.", "danger")
            return redirect(url_for("medications.detail",mid=mid))
        m.start_date=start; m.end_date=end; m.expiry_date=expiry; m.stock=stock; m.refill_threshold=threshold; m.active=True
        MedicationSchedule.query.filter_by(medication_id=mid).delete()
        for t in times: db.session.add(MedicationSchedule(medication_id=mid,reminder_time=t,enabled=True))
        audit("Medication schedule saved", "medications"); db.session.commit()
        return redirect(url_for("medications.index"))
    schedules=MedicationSchedule.query.filter_by(medication_id=mid,enabled=True).all()
    return render_template("medication_detail.html",m=m,times=", ".join(s.reminder_time.strftime("%H:%M") for s in schedules),today=now_local().date())
@medications.route("/<int:mid>/pause",methods=["POST"])
@roles_required("patient")
def pause(mid):
    owned(mid).active=False
    audit("Medication tracking paused", "medications"); db.session.commit()
    return redirect(url_for("medications.index"))
@medications.route("/<int:mid>/log",methods=["POST"])
@roles_required("patient")
def log(mid):
    m=owned(mid); now=now_local()
    try: at=datetime.fromisoformat(request.form["at"])
    except (ValueError,KeyError): abort(400)
    status=request.form.get("status")
    if at not in occurrences(m,now.date()) or at>now or status not in ("taken","missed"): abort(400)
    if not log_for(m,at):
        db.session.add(MedicationLog(medication_id=mid,scheduled_at=at,status=status))
        audit("Medication occurrence recorded", "medications"); db.session.commit()
    return redirect(url_for("medications.index"))
