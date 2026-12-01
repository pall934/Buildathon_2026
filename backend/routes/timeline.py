from flask import Blueprint,render_template,request,redirect,url_for,abort,flash,current_app,send_from_directory
from flask_login import current_user
from extensions import db
from backend.security import roles_required,audit
from datetime import datetime,date
from math import isfinite
from models import MedicalReport,Symptom,Appointment,HealthMeasurement
timeline=Blueprint('timeline',__name__,url_prefix="/timeline")
@timeline.get('/')
@roles_required('patient')
def index():
    rows=[]
    for model,field,label in [(MedicalReport,'created_at','Report'),(Symptom,'created_at','Symptom'),(Appointment,'appointment_time','Appointment'),(HealthMeasurement,'recorded_at','Measurement')]:
        for r in model.query.filter_by(patient_id=current_user.id).all(): rows.append((str(getattr(r,field)),label,str(r.id)))
    return render_template('timeline.html',rows=sorted(rows,reverse=True))
