
from models import (
    MedicalReport,
    Medication,
    Appointment,
    Symptom
)


AGENT_NAME = "Health Summary Assistant"

AGENT_PROMPT = """
Summarize the supplied patient records.

Organize information clearly.
Do not infer diagnoses or treatment outcomes.
Mention missing or unverified information.
Prepare useful questions for a healthcare appointment.
"""


def build_patient_context(user_id):

    reports = MedicalReport.query.filter_by(
        patient_id=user_id
    ).order_by(
        MedicalReport.id.desc()
    ).limit(3).all()

    medicines = Medication.query.filter_by(
        patient_id=user_id,
        verified=True
    ).limit(5).all()

    appointments = Appointment.query.filter_by(
        patient_id=user_id
    ).order_by(
        Appointment.id.desc()
    ).limit(3).all()

    symptoms = Symptom.query.filter_by(
        patient_id=user_id
    ).order_by(
        Symptom.id.desc()
    ).limit(3).all()

    lines = ["Recorded medical reports:"]

    for report in reports:

        lines.append(
            f"{report.title}, {report.report_date}"
        )

    lines.append("User-checked medicines:")

    for medicine in medicines:

        lines.append(
            f"{medicine.name}, "
            f"{medicine.dosage}, "
            f"{medicine.frequency}"
        )

    lines.append("Appointments:")

    for appointment in appointments:

        lines.append(
            f"{appointment.appointment_time}: "
            f"{appointment.status}"
        )

    lines.append("Recorded symptoms:")

    for symptom in symptoms:

        lines.append(str(symptom.symptom))

    return "\n".join(lines)
