from flask import Blueprint, render_template
from flask_login import current_user
from models import Medication
from backend.security import roles_required
from backend.services.medication_safety import review
medication_safety=Blueprint("medication_safety",__name__,url_prefix="/medication-safety")
@medication_safety.route("/")
@roles_required("patient")
def index():
    meds=Medication.query.filter_by(patient_id=current_user.id,active=True,verified=True).all()
    alerts,count=review(current_user.id,meds)
    return render_template("medication_safety.html",alerts=alerts,count=count)
