
from models import MedicalReport, ReportValue


AGENT_NAME = "Medical Report Assistant"

AGENT_PROMPT = """
Explain the supplied laboratory measurements.

Use only the supplied values, units and reference ranges.
Explain what measurements generally represent.
Do not diagnose disease from abnormal measurements.
Mention that user verification is not clinical approval.
Do not invent missing measurements.
"""


def build_patient_context(user_id):

    report = MedicalReport.query.filter_by(
        patient_id=user_id
    ).order_by(
        MedicalReport.report_date.desc(),
        MedicalReport.id.desc()
    ).first()

    if not report:

        return "No medical reports available."

    values = ReportValue.query.filter_by(
        report_id=report.id,
        verified=True
    ).limit(8).all()

    if not values:

        return (
            f"Report: {report.title}. "
            "No user-checked measurements available."
        )

    lines = [
        f"Report: {report.title}",
        f"Date: {report.report_date}",
        "User-checked measurements:"
    ]

    for value in values:

        lines.append(
            f"{value.test_name}: "
            f"{value.value} {value.unit}; "
            f"range {value.reference_low}-"
            f"{value.reference_high}; "
            f"status {value.status}"
        )

    return "\n".join(lines)
