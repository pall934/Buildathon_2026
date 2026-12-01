from flask import Blueprint,render_template,request,redirect,url_for,abort,flash,current_app,send_from_directory
from flask_login import current_user
from extensions import db
from backend.security import roles_required,audit
from datetime import datetime,date
from math import isfinite
from models import HealthMeasurement,MedicalReport,ReportValue
analytics=Blueprint('analytics',__name__,url_prefix="/analytics")
@analytics.route('/',methods=['GET','POST'])
@roles_required('patient')
def index():
    if request.method=='POST':
        kind=request.form.get('kind',''); units={'Weight':'kg','Pulse':'bpm','Systolic blood pressure':'mmHg','Diastolic blood pressure':'mmHg'}
        try: value=float(request.form.get('value',''))
        except ValueError: abort(400)
        if kind not in units or not isfinite(value) or value<=0: abort(400)
        db.session.add(HealthMeasurement(patient_id=current_user.id,measurement_type=kind,value=value,unit=units[kind])); audit('Measurement added','analytics'); db.session.commit(); return redirect(url_for('analytics.index'))
    rows=HealthMeasurement.query.filter_by(patient_id=current_user.id).order_by(HealthMeasurement.recorded_at).all()
    labs=db.session.query(MedicalReport,ReportValue).join(ReportValue,ReportValue.report_id==MedicalReport.id).filter(MedicalReport.patient_id==current_user.id,ReportValue.verified==True).order_by(MedicalReport.report_date,MedicalReport.id).all()
    groups={}
    for r in rows: groups.setdefault(r.measurement_type+' ('+r.unit+')',[]).append([r.recorded_at.isoformat(),r.value])
    for report,v in labs: groups.setdefault(v.test_name+' ('+v.unit+')',[]).append([str(report.report_date),v.value])
    return render_template('analytics.html',groups=groups)
