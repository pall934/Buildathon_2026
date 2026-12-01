from flask import Blueprint, render_template, redirect, url_for
from flask_login import login_required, current_user

from models import (
    User, DoctorProfile, MedicalReport,
    Medication, Appointment, Document,
    HealthMeasurement, Symptom, Expense,
    CaregiverAccess, Notification, AuditLog,
    AIConversation, AutomationLog
)

from backend.security import roles_required
from backend.services.medication_service import now_local


portal = Blueprint("portal", __name__)


@portal.route("/")
def home():

    if current_user.is_authenticated:
        return redirect(url_for("portal.dashboard"))

    return redirect(url_for("auth.login"))


@portal.route("/dashboard")
@login_required
def dashboard():

    routes = {
        "patient": "portal.patient",
        "doctor": "portal.doctor",
        "caregiver": "portal.caregiver",
        "admin": "portal.admin"
    }

    return redirect(url_for(routes[current_user.role]))


@portal.route("/patient/dashboard")
@roles_required("patient")
def patient():

    uid = current_user.id

    stats = {
        "Medical Reports": MedicalReport.query.filter_by(
            patient_id=uid
        ).count(),

        "Active Medications": Medication.query.filter_by(
            patient_id=uid, active=True
        ).count(),

        "Appointments": Appointment.query.filter_by(
            patient_id=uid
        ).count(),

        "Documents": Document.query.filter_by(
            owner_id=uid
        ).count(),

        "Health Measurements": HealthMeasurement.query.filter_by(
            patient_id=uid
        ).count(),

        "Symptom Records": Symptom.query.filter_by(
            patient_id=uid
        ).count(),

        "Expense Records": Expense.query.filter_by(
            patient_id=uid
        ).count(),

        "AI Conversations": AIConversation.query.filter_by(
            user_id=uid
        ).count()
    }

    return render_template(
        "dashboard.html",
        portal_name="Patient Portal",
        stats=stats,
        upcoming=Appointment.query.filter_by(patient_id=uid,status="confirmed").filter(Appointment.appointment_time>=now_local()).order_by(Appointment.appointment_time).limit(5).all(),
        medicines=Medication.query.filter_by(patient_id=uid,active=True).limit(6).all(),
        notices=Notification.query.filter_by(user_id=uid).order_by(Notification.id.desc()).limit(5).all(),
        measurements=HealthMeasurement.query.filter_by(patient_id=uid).order_by(HealthMeasurement.recorded_at.desc()).limit(30).all()
    )


@portal.route("/doctor/dashboard")
@roles_required("doctor")
def doctor():

    uid = current_user.id

    profile = DoctorProfile.query.filter_by(
        user_id=uid
    ).first()

    stats = {
        "Total Appointments": Appointment.query.filter_by(
            doctor_id=uid
        ).count(),

        "Pending Appointments": Appointment.query.filter_by(
            doctor_id=uid, status="pending"
        ).count(),

        "Confirmed Appointments": Appointment.query.filter_by(
            doctor_id=uid, status="confirmed"
        ).count(),

        "Completed Consultations": Appointment.query.filter_by(
            doctor_id=uid, status="completed"
        ).count()
    }

    return render_template(
        "dashboard.html",
        portal_name="Doctor Portal",
        stats=stats,
        doctor_profile=profile
    )


@portal.route("/caregiver/dashboard")
@roles_required("caregiver")
def caregiver():

    uid = current_user.id

    stats = {
        "Authorized Patients": CaregiverAccess.query.filter_by(
            caregiver_id=uid, status="approved"
        ).count(),

        "Pending Requests": CaregiverAccess.query.filter_by(
            caregiver_id=uid, status="pending"
        ).count(),

        "Notifications": Notification.query.filter_by(
            user_id=uid, read=False
        ).count()
    }

    return render_template(
        "dashboard.html",
        portal_name="Caregiver Portal",
        stats=stats
    )


@portal.route("/admin/dashboard")
@roles_required("admin")
def admin():

    stats = {
        "Total Users": User.query.count(),

        "Patients": User.query.filter_by(
            role="patient"
        ).count(),

        "Doctors": User.query.filter_by(
            role="doctor"
        ).count(),

        "Caregivers": User.query.filter_by(
            role="caregiver"
        ).count(),

        "Pending Doctor Verifications": DoctorProfile.query.filter_by(
            verified=False
        ).count(),

        "Audit Events": AuditLog.query.count(),

        "Automation Events": AutomationLog.query.count(),

        "Appointments": Appointment.query.count()
    }

    return render_template(
        "dashboard.html",
        portal_name="Administrator Portal",
        stats=stats
    )
