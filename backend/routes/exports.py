import io,json
from flask import Blueprint,render_template,send_file
from flask_login import login_required,current_user
from backend.security import roles_required,audit
from extensions import db
from models import PatientProfile,MedicalReport,ReportValue,Medication,Symptom,HealthMeasurement
exports=Blueprint('exports',__name__,url_prefix='/exports')
def download(data,name):
    audit('Personal export downloaded','exports',name); db.session.commit()
    return send_file(io.BytesIO(json.dumps(data,default=str,ensure_ascii=False,indent=2).encode()),mimetype='application/json',as_attachment=True,download_name=name)
@exports.get('/')
@login_required
def index(): return render_template('exports.html')
@exports.get('/personal.json')
@login_required
def personal():
    data={'name':current_user.name,'email':current_user.email,'role':current_user.role}
    if current_user.role=='patient':
        for model in (MedicalReport,Medication,Symptom,HealthMeasurement):
            data[model.__tablename__]=[{c.name:getattr(r,c.name) for c in model.__table__.columns if c.name not in ('stored_filename','original_filename')} for r in model.query.filter_by(patient_id=current_user.id).all()]
    return download(data,'ayusphere-personal.json')
@exports.get('/visit-preparation')
@roles_required('patient')
def visit_preparation():
    return render_template('visit_preparation.html',meds=Medication.query.filter_by(patient_id=current_user.id,active=True,verified=True).all(),symptoms=Symptom.query.filter_by(patient_id=current_user.id).order_by(Symptom.id.desc()).limit(10).all())


def reviewed_rows():
    return db.session.query(MedicalReport,ReportValue).join(ReportValue,ReportValue.report_id==MedicalReport.id).filter(MedicalReport.patient_id==current_user.id,ReportValue.verified==True).order_by(MedicalReport.report_date.desc(),ReportValue.id).all()

@exports.get('/reports.pdf')
@roles_required('patient')
def reports_pdf():
    from backend.services.pdf_service import report_pdf
    buffer=report_pdf(current_user,reviewed_rows())
    audit('Report PDF downloaded','exports'); db.session.commit()
    return send_file(buffer,mimetype='application/pdf',as_attachment=True,download_name='ayusphere-report-measurements.pdf')

@exports.get('/fhir.json')
@roles_required('patient')
def fhir():
    from backend.services.fhir_service import build_bundle
    return download(build_bundle(current_user,reviewed_rows()),'ayusphere-fhir.json')
