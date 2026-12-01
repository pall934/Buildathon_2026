MODULES = {
    "ai": "AI Health Assistant",
    "reports": "Medical Reports",
    "prescriptions": "Prescriptions",
    "medications": "Medication Management",
    "medication-safety": "Medication Safety",
    "appointments": "Appointments",
    "consultations": "Consultations",
    "messages": "Messages",
    "analytics": "Health Analytics",
    "symptoms": "Symptom Diary",
    "caregiver-access": "Caregiver Access",
    "emergency": "Emergency QR",
    "expenses": "Medical Expenses",
    "documents": "Document Vault",
    "education": "Health Education",
    "healthlens": "HealthLens AI",
    "timeline": "Health Timeline",
    "visit-preparation": "Visit Preparation",
    "availability": "Doctor Availability",
    "patients": "Patient Management",
    "family": "Authorized Patients",
    "monitoring": "Medication Monitoring",
    "users": "User Management",
    "verification": "Doctor Verification",
    "ai-activity": "AI Activity",
    "audit": "Audit Logs",
    "automation": "Automation",
    "knowledge": "Knowledge Base",
    "drug-database": "Medication Database",
    "backups": "Backup and Restore",
    "system": "System Monitoring",
    "profile": "My Profile",
    "settings": "Settings",
    "notifications": "Notifications"
}


COMMON = {"profile", "settings", "notifications"}

ROLE_MODULES = {
    "patient": {
        "ai", "reports", "prescriptions",
        "medications", "medication-safety",
        "appointments", "consultations", "messages",
        "analytics", "symptoms", "caregiver-access",
        "emergency", "expenses", "documents",
        "education", "healthlens", "timeline",
        "visit-preparation"
    },

    "doctor": {
        "appointments", "availability", "patients",
        "consultations", "messages", "prescriptions", "ai"
    },

    "caregiver": {
        "family", "monitoring", "appointments"
    },

    "admin": {
        "users", "verification", "ai-activity",
        "audit", "automation", "knowledge",
        "drug-database", "backups", "system"
    }
}


MODULE_ENDPOINTS = {
    "reports": "reports.index",
    "prescriptions": "prescriptions.index",
    "ai": "ai.index"
}

MODULES.update({"privacy": "Privacy and Data", "consent": "Consent Management", "exports": "Data Export"})
COMMON.update({"privacy", "consent", "exports"})
MODULE_ENDPOINTS.update({
    "medications": "medications.index", "medication-safety": "medication_safety.index",
    "notifications": "notifications.index", "appointments": "appointments.index",
    "availability": "appointments.availability", "consultations": "consultations.index",
    "messages": "messages.index", "patients": "doctor.patients", "analytics": "analytics.index",
    "symptoms": "symptoms.index", "caregiver-access": "caregiver.access", "family": "caregiver.family",
    "monitoring": "caregiver.monitoring", "emergency": "emergency.index", "expenses": "expenses.index",
    "documents": "documents.index", "education": "education.index", "healthlens": "healthlens.index",
    "timeline": "timeline.index", "visit-preparation": "exports.visit_preparation",
    "users": "admin.users", "verification": "admin.verification", "ai-activity": "admin.ai_activity",
    "audit": "admin.audit", "automation": "automation.index", "knowledge": "admin.knowledge",
    "drug-database": "admin.drug_database", "backups": "admin.backups", "system": "admin.system",
    "privacy": "privacy.index", "consent": "privacy.consent", "exports": "exports.index"
})
ROLE_ENDPOINT_OVERRIDES = {("doctor", "prescriptions"): "doctor.prescriptions", ("caregiver", "appointments"): "caregiver.appointments"}

def get_module_endpoint(slug, role):
    return ROLE_ENDPOINT_OVERRIDES.get((role, slug), MODULE_ENDPOINTS.get(slug))
