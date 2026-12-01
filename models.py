
from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(
        db.String(150), unique=True, nullable=False
    )
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="patient")
    phone = db.Column(db.String(30))
    language = db.Column(db.String(10), default="en")
    theme = db.Column(db.String(20), default="light")
    accessibility = db.Column(db.Boolean, default=False)
    active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=utcnow)

    @property
    def is_active(self):
        return self.active

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(
            self.password_hash, password
        )


class PatientProfile(db.Model):
    __tablename__ = "patient_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        unique=True, nullable=False
    )
    date_of_birth = db.Column(db.Date)
    gender = db.Column(db.String(30))
    blood_group = db.Column(db.String(10))
    allergies = db.Column(db.Text)
    conditions = db.Column(db.Text)
    emergency_contact = db.Column(db.String(120))
    emergency_phone = db.Column(db.String(30))


class DoctorProfile(db.Model):
    __tablename__ = "doctor_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        unique=True, nullable=False
    )
    specialization = db.Column(db.String(120))
    qualification = db.Column(db.String(200))
    registration_number = db.Column(db.String(100))
    experience = db.Column(db.Integer, default=0)
    consultation_fee = db.Column(db.Float, default=0)
    biography = db.Column(db.Text)
    verified = db.Column(db.Boolean, default=False)


class DoctorAvailability(db.Model):
    __tablename__ = "doctor_availability"

    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        nullable=False
    )
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    available = db.Column(db.Boolean, default=True)


class Appointment(db.Model):
    __tablename__ = "appointments"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        nullable=False
    )
    doctor_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        nullable=False
    )
    slot_id = db.Column(
        db.Integer,
        db.ForeignKey("doctor_availability.id")
    )
    appointment_time = db.Column(
        db.DateTime, nullable=False
    )
    consultation_type = db.Column(
        db.String(20), default="video"
    )
    reason = db.Column(db.Text)
    status = db.Column(db.String(30), default="pending")
    room_id = db.Column(db.String(100), unique=True)
    checked_in = db.Column(db.Boolean, default=False)
    admitted = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=utcnow)


class Consultation(db.Model):
    __tablename__ = "consultations"

    id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(
        db.Integer, db.ForeignKey("appointments.id"),
        nullable=False
    )
    doctor_notes = db.Column(db.Text)
    summary = db.Column(db.Text)
    prescription = db.Column(db.Text)
    follow_up_date = db.Column(db.DateTime)
    approved = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=utcnow)


class Message(db.Model):
    __tablename__ = "messages"

    id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(
        db.Integer, db.ForeignKey("appointments.id")
    )
    sender_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        nullable=False
    )
    receiver_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        nullable=False
    )
    content = db.Column(db.Text)
    attachment = db.Column(db.String(255))
    read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=utcnow)


class MedicalReport(db.Model):
    __tablename__ = "medical_reports"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        nullable=False
    )
    title = db.Column(db.String(200), nullable=False)
    report_type = db.Column(db.String(100))
    original_filename = db.Column(db.String(255))
    stored_filename = db.Column(db.String(255))
    extracted_text = db.Column(db.Text)
    ai_summary = db.Column(db.Text)
    report_date = db.Column(db.Date)
    verified = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=utcnow)


class ReportValue(db.Model):
    __tablename__ = "report_values"

    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(
        db.Integer, db.ForeignKey("medical_reports.id"),
        nullable=False
    )
    test_name = db.Column(db.String(150))
    value = db.Column(db.Float)
    unit = db.Column(db.String(50))
    reference_low = db.Column(db.Float)
    reference_high = db.Column(db.Float)
    status = db.Column(db.String(30))
    verified = db.Column(db.Boolean, default=False)


class Prescription(db.Model):
    __tablename__ = "prescriptions"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        nullable=False
    )
    doctor_id = db.Column(
        db.Integer, db.ForeignKey("users.id")
    )
    filename = db.Column(db.String(255))
    extracted_text = db.Column(db.Text)
    verified = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=utcnow)


class Medication(db.Model):
    __tablename__ = "medications"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        nullable=False
    )
    prescription_id = db.Column(
        db.Integer, db.ForeignKey("prescriptions.id")
    )
    name = db.Column(db.String(150), nullable=False)
    active_ingredient = db.Column(db.String(150))
    dosage = db.Column(db.String(100))
    frequency = db.Column(db.String(100))
    instructions = db.Column(db.Text)
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    expiry_date = db.Column(db.Date)
    stock = db.Column(db.Integer, default=0)
    refill_threshold = db.Column(db.Integer, default=5)
    verified = db.Column(db.Boolean, default=False)
    active = db.Column(db.Boolean, default=True)


class MedicationSchedule(db.Model):
    __tablename__ = "medication_schedules"

    id = db.Column(db.Integer, primary_key=True)
    medication_id = db.Column(
        db.Integer, db.ForeignKey("medications.id"),
        nullable=False
    )
    reminder_time = db.Column(db.Time, nullable=False)
    enabled = db.Column(db.Boolean, default=True)


class MedicationLog(db.Model):
    __tablename__ = "medication_logs"

    id = db.Column(db.Integer, primary_key=True)
    medication_id = db.Column(
        db.Integer, db.ForeignKey("medications.id"),
        nullable=False
    )
    scheduled_at = db.Column(db.DateTime)
    recorded_at = db.Column(db.DateTime, default=utcnow)
    status = db.Column(db.String(30), default="pending")


class DrugInteraction(db.Model):
    __tablename__ = "drug_interactions"

    id = db.Column(db.Integer, primary_key=True)
    ingredient_a = db.Column(db.String(150), nullable=False)
    ingredient_b = db.Column(db.String(150), nullable=False)
    severity = db.Column(db.String(30))
    description = db.Column(db.Text)
    source = db.Column(db.Text)
    verified = db.Column(db.Boolean, default=False)


class HealthMeasurement(db.Model):
    __tablename__ = "health_measurements"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        nullable=False
    )
    measurement_type = db.Column(db.String(100))
    value = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(30))
    notes = db.Column(db.Text)
    recorded_at = db.Column(db.DateTime, default=utcnow)


class Symptom(db.Model):
    __tablename__ = "symptoms"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        nullable=False
    )
    symptom = db.Column(db.String(200))
    severity = db.Column(db.Integer)
    duration = db.Column(db.String(100))
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=utcnow)


class CaregiverAccess(db.Model):
    __tablename__ = "caregiver_access"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        nullable=False
    )
    caregiver_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        nullable=False
    )
    relationship = db.Column(db.String(100))
    permissions = db.Column(db.Text, default="[]")
    status = db.Column(db.String(30), default="pending")
    consent_at = db.Column(db.DateTime)


class EmergencyProfile(db.Model):
    __tablename__ = "emergency_profiles"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        unique=True, nullable=False
    )
    public_token = db.Column(db.String(100), unique=True)
    enabled = db.Column(db.Boolean, default=False)
    consent_at = db.Column(db.DateTime)


class Expense(db.Model):
    __tablename__ = "expenses"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        nullable=False
    )
    category = db.Column(db.String(100))
    description = db.Column(db.Text)
    amount = db.Column(db.Float, nullable=False)
    expense_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=utcnow)


class Document(db.Model):
    __tablename__ = "documents"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        nullable=False
    )
    title = db.Column(db.String(200))
    category = db.Column(db.String(100))
    original_filename = db.Column(db.String(255))
    stored_filename = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=utcnow)


class DocumentShare(db.Model):
    __tablename__ = "document_shares"

    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(
        db.Integer, db.ForeignKey("documents.id"),
        nullable=False
    )
    shared_with = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        nullable=False
    )
    active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=utcnow)


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        nullable=False
    )
    title = db.Column(db.String(200))
    message = db.Column(db.Text)
    category = db.Column(db.String(50))
    dedupe_key = db.Column(db.String(255), unique=True)
    read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=utcnow)


class AIConversation(db.Model):
    __tablename__ = "ai_conversations"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        nullable=False
    )
    agent = db.Column(db.String(100))
    question = db.Column(db.Text)
    answer = db.Column(db.Text)
    sources = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=utcnow)


class KnowledgeArticle(db.Model):
    __tablename__ = "knowledge_articles"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200))
    category = db.Column(db.String(100))
    content = db.Column(db.Text)
    source = db.Column(db.Text)
    verified = db.Column(db.Boolean, default=False)


class QuizQuestion(db.Model):
    __tablename__ = "quiz_questions"

    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(100))
    question = db.Column(db.Text)
    options = db.Column(db.Text)
    correct_answer = db.Column(db.String(200))
    explanation = db.Column(db.Text)


class QuizResult(db.Model):
    __tablename__ = "quiz_results"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        nullable=False
    )
    category = db.Column(db.String(100))
    score = db.Column(db.Integer)
    total = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=utcnow)


class Bookmark(db.Model):
    __tablename__ = "bookmarks"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        nullable=False
    )
    title = db.Column(db.String(200))
    content = db.Column(db.Text)
    source_url = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=utcnow)


class Consent(db.Model):
    __tablename__ = "consents"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"),
        nullable=False
    )
    consent_type = db.Column(db.String(100))
    granted = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=utcnow)


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id")
    )
    action = db.Column(db.String(200))
    module = db.Column(db.String(100))
    details = db.Column(db.Text)
    status = db.Column(db.String(30), default="success")
    created_at = db.Column(db.DateTime, default=utcnow)


class AutomationLog(db.Model):
    __tablename__ = "automation_logs"

    id = db.Column(db.Integer, primary_key=True)
    workflow = db.Column(db.String(150))
    event = db.Column(db.String(150))
    status = db.Column(db.String(30))
    details = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=utcnow)
