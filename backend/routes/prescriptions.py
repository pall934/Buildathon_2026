
from pathlib import Path
from uuid import uuid4

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    abort,
    current_app,
    send_from_directory
)

from flask_login import current_user

from extensions import db

from models import Prescription, Medication

from backend.security import roles_required, audit

from backend.services.ocr_service import extract_text

from backend.services.prescription_analyzer import (
    analyze_prescription
)


prescriptions = Blueprint(
    "prescriptions",
    __name__,
    url_prefix="/prescriptions"
)

ALLOWED_EXTENSIONS = {
    ".pdf", ".jpg", ".jpeg", ".png"
}


def upload_directory():

    folder = (
        Path(current_app.config["UPLOAD_FOLDER"])
        / "prescriptions"
    )

    folder.mkdir(parents=True, exist_ok=True)

    return folder


def owned_prescription(prescription_id):

    record = db.session.get(
        Prescription, prescription_id
    )

    if record is None:
        abort(404)

    if record.patient_id != current_user.id:
        abort(403)

    return record


@prescriptions.route("/", methods=["GET", "POST"])
@roles_required("patient")
def index():

    if request.method == "POST":

        file = request.files.get("prescription")

        if not file or not file.filename:

            flash("Please select a prescription.", "danger")

            return redirect(
                url_for("prescriptions.index")
            )

        extension = Path(
            file.filename
        ).suffix.lower()

        if extension not in ALLOWED_EXTENSIONS:

            flash(
                "Only PDF, JPG, JPEG and PNG are supported.",
                "danger"
            )

            return redirect(
                url_for("prescriptions.index")
            )

        filename = uuid4().hex + extension

        path = upload_directory() / filename

        try:

            file.save(path)

            text = extract_text(str(path))

            record = Prescription(
                patient_id=current_user.id,
                filename=filename,
                extracted_text=text,
                verified=False
            )

            db.session.add(record)
            db.session.flush()

            record_id = record.id

            audit(
                "Prescription uploaded",
                "prescriptions",
                f"Prescription ID: {record_id}"
            )

            db.session.commit()

            flash(
                "Prescription uploaded and analyzed.",
                "success"
            )

            return redirect(
                url_for(
                    "prescriptions.detail",
                    prescription_id=record_id
                )
            )

        except Exception:

            db.session.rollback()

            path.unlink(missing_ok=True)

            current_app.logger.exception(
                "Prescription extraction failed"
            )

            flash(
                "Unable to process this prescription.",
                "danger"
            )

            return redirect(
                url_for("prescriptions.index")
            )

    records = Prescription.query.filter_by(
        patient_id=current_user.id
    ).order_by(
        Prescription.created_at.desc()
    ).all()

    return render_template(
        "prescriptions.html",
        records=records
    )


@prescriptions.route("/<int:prescription_id>")
@roles_required("patient")
def detail(prescription_id):

    record = owned_prescription(prescription_id)

    candidates = analyze_prescription(
        record.extracted_text or ""
    )

    medicines = Medication.query.filter_by(
        patient_id=current_user.id,
        prescription_id=record.id
    ).all()

    return render_template(
        "prescription_detail.html",
        record=record,
        candidates=candidates,
        medicines=medicines
    )


@prescriptions.route(
    "/<int:prescription_id>/medicine",
    methods=["POST"]
)
@roles_required("patient")
def save_medicine(prescription_id):

    record = owned_prescription(prescription_id)

    if request.form.get("verified") != "yes":

        flash(
            "Check the original prescription before saving.",
            "warning"
        )

        return redirect(
            url_for(
                "prescriptions.detail",
                prescription_id=record.id
            )
        )

    name = request.form.get(
        "name", ""
    ).strip()

    dosage = request.form.get(
        "dosage", ""
    ).strip()

    frequency = request.form.get(
        "frequency", ""
    ).strip()

    ingredient = request.form.get(
        "active_ingredient", ""
    ).strip()

    instructions = request.form.get(
        "instructions", ""
    ).strip()

    if not name or not dosage or not frequency:

        flash(
            "Medicine name, dosage and frequency are required.",
            "danger"
        )

        return redirect(
            url_for(
                "prescriptions.detail",
                prescription_id=record.id
            )
        )

    if (
        len(name) > 100
        or len(dosage) > 100
        or len(frequency) > 100
        or len(ingredient) > 100
        or len(instructions) > 2000
    ):

        flash("Input exceeds allowed length.", "danger")

        return redirect(
            url_for(
                "prescriptions.detail",
                prescription_id=record.id
            )
        )

    existing = Medication.query.filter_by(
        patient_id=current_user.id,
        prescription_id=record.id,
        name=name,
        dosage=dosage,
        frequency=frequency
    ).first()

    if existing:

        flash(
            "This medicine has already been saved.",
            "warning"
        )

        return redirect(
            url_for(
                "prescriptions.detail",
                prescription_id=record.id
            )
        )

    medicine = Medication(
        patient_id=current_user.id,
        prescription_id=record.id,
        name=name,
        active_ingredient=ingredient,
        dosage=dosage,
        frequency=frequency,
        instructions=instructions,
        verified=True,
        active=False
    )

    db.session.add(medicine)

    # A checked medicine does not mean the entire
    # prescription has been reviewed.
    record.verified = False

    audit(
        "Prescription medicine checked",
        "prescriptions",
        f"Prescription ID: {record.id}"
    )

    db.session.commit()

    flash(
        "Medicine saved. Scheduling is not activated.",
        "success"
    )

    return redirect(
        url_for(
            "prescriptions.detail",
            prescription_id=record.id
        )
    )


@prescriptions.route(
    "/<int:prescription_id>/verify",
    methods=["POST"]
)
@roles_required("patient")
def verify_prescription(prescription_id):

    record = owned_prescription(prescription_id)

    count = Medication.query.filter_by(
        patient_id=current_user.id,
        prescription_id=record.id,
        verified=True
    ).count()

    if (
        count == 0
        or request.form.get("reviewed") != "yes"
    ):

        flash(
            "Save checked medicines and review the full document.",
            "warning"
        )

    else:

        record.verified = True

        audit(
            "Prescription reviewed by patient",
            "prescriptions",
            f"Prescription ID: {record.id}"
        )

        db.session.commit()

        flash(
            "Prescription marked as user-reviewed.",
            "success"
        )

    return redirect(
        url_for(
            "prescriptions.detail",
            prescription_id=record.id
        )
    )


@prescriptions.route(
    "/<int:prescription_id>/download"
)
@roles_required("patient")
def download(prescription_id):

    record = owned_prescription(prescription_id)

    audit(
        "Prescription downloaded",
        "prescriptions",
        f"Prescription ID: {record.id}"
    )

    db.session.commit()

    return send_from_directory(
        str(upload_directory()),
        record.filename,
        as_attachment=True
    )


@prescriptions.route(
    "/<int:prescription_id>/delete",
    methods=["POST"]
)
@roles_required("patient")
def delete(prescription_id):

    record = owned_prescription(prescription_id)

    linked_medicines = Medication.query.filter_by(
        prescription_id=record.id
    ).count()

    if linked_medicines:

        flash(
            "This prescription contains saved medicines. "
            "Remove linked medicines before deleting it.",
            "warning"
        )

        return redirect(
            url_for(
                "prescriptions.detail",
                prescription_id=record.id
            )
        )

    path = upload_directory() / record.filename

    audit(
        "Prescription deleted",
        "prescriptions",
        f"Prescription ID: {record.id}"
    )

    db.session.delete(record)
    db.session.commit()

    try:

        path.unlink(missing_ok=True)

    except OSError:

        current_app.logger.exception(
            "Prescription file cleanup failed"
        )

        flash(
            "Record deleted, but file cleanup failed.",
            "warning"
        )

        return redirect(
            url_for("prescriptions.index")
        )

    flash("Prescription deleted.", "success")

    return redirect(
        url_for("prescriptions.index")
    )
