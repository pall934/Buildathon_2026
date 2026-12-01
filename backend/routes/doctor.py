from flask import Blueprint,render_template
from flask_login import current_user
from models import Appointment,User
from backend.security import roles_required
doctor=Blueprint('doctor',__name__,url_prefix='/doctor')
@doctor.route('/patients')
@roles_required('doctor')
def patients():
    rows=User.query.join(Appointment,Appointment.patient_id==User.id).filter(Appointment.doctor_id==current_user.id,Appointment.status.in_(['confirmed','completed'])).distinct().all()
    return render_template('doctor/patients.html',rows=rows)
@doctor.route('/prescriptions')
@roles_required('doctor')
def prescriptions():
    from models import Consultation
    rows=Consultation.query.join(Appointment).filter(Appointment.doctor_id==current_user.id,Consultation.approved==True).all()
    return render_template('doctor/prescription_editor.html',rows=rows)
