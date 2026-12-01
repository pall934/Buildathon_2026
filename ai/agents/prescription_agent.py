
from models import Medication


AGENT_NAME = "Prescription Assistant"

AGENT_PROMPT = """
Explain the supplied user-checked prescription information.

Repeat medication instructions accurately.
Do not calculate or change medication doses.
Do not infer active ingredients from unknown brand names.
Do not claim that a medication combination is safe.
For interaction questions, recommend checking with
a pharmacist or prescribing healthcare professional.
"""


def build_patient_context(user_id):

    medicines = Medication.query.filter_by(
        patient_id=user_id,
        verified=True
    ).order_by(
        Medication.id.desc()
    ).limit(6).all()

    if not medicines:

        return "No user-checked medicines available."

    lines = []

    for medicine in medicines:

        lines.append(
            f"Medicine: {medicine.name}; "
            f"recorded dosage: {medicine.dosage}; "
            f"frequency: {medicine.frequency}; "
            f"active ingredient: "
            f"{medicine.active_ingredient or 'Unknown'}; "
            f"scheduling active: {medicine.active}"
        )

    return "\n".join(lines)
