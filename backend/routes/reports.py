
import uuid
import math

from pathlib import Path
from datetime import date

from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, abort,
    current_app, send_from_directory
)

from flask_login import current_user
from werkzeug.utils import secure_filename

from extensions import db
from models import MedicalReport, ReportValue

from backend.security import roles_required, audit
from backend.services.ocr_service import extract_text

from backend.services.report_analyzer import (
    analyze_report,
    classify_value,
    compare_reports
)


reports = Blueprint(
    "reports", __name__, url_prefix="/reports"
)

ALLOWED = {".pdf", ".png", ".jpg", ".jpeg"}


def owned_report(report_id):

    report = db.session.get(
        MedicalReport, report_id
    )

    if not report:
        abort(404)

    if report.patient_id != current_user.id:
        abort(403)

    return report


def upload_directory():

    return (
        Path(current_app.config["UPLOAD_FOLDER"])
        / "reports"
    )


@reports.route("/", methods=["GET", "POST"])
@roles_required("patient")
def index():

    if request.method == "POST":

        file = request.files.get("file")
        title = request.form.get("title", "").strip()

        if not file or not file.filename or not title:
            flash("Enter a title and select a file.", "danger")
            return redirect(url_for("reports.index"))

        original = secure_filename(file.filename)
        extension = Path(original).suffix.lower()

        if extension not in ALLOWED:
            flash("Unsupported file type.", "danger")
            return redirect(url_for("reports.index"))

        stored = uuid.uuid4().hex + extension

        directory = upload_directory()
        directory.mkdir(parents=True, exist_ok=True)

        path = directory / stored

        try:

            report_date = date.fromisoformat(
                request.form.get("report_date", "")
            )

            file.save(path)

            extracted = extract_text(path)

            report = MedicalReport(
                patient_id=current_user.id,
                title=title[:200],
                report_type=request.form.get(
                    "report_type", "Other"
                )[:100],
                original_filename=original,
                stored_filename=stored,
                extracted_text=extracted,
                report_date=report_date,
                verified=False
            )

            db.session.add(report)
            db.session.flush()

            for result in analyze_report(extracted):

                db.session.add(
                    ReportValue(
                        report_id=report.id,
                        **result
                    )
                )

            audit("Report uploaded", "Medical Reports")

            db.session.commit()

        except Exception:

            db.session.rollback()
            path.unlink(missing_ok=True)

            current_app.logger.exception(
                "Report processing failed"
            )

            flash(
                "Unable to process the file. Check its format, "
                "date, size and readability.",
                "danger"
            )

            return redirect(url_for("reports.index"))

        flash("Report processed successfully.", "success")

        return redirect(
            url_for("reports.detail", report_id=report.id)
        )

    records = MedicalReport.query.filter_by(
        patient_id=current_user.id
    ).order_by(
        MedicalReport.report_date.desc()
    ).all()

    return render_template(
        "reports.html",
        records=records,
        today=date.today().isoformat()
    )


@reports.route("/<int:report_id>")
@roles_required("patient")
def detail(report_id):

    report = owned_report(report_id)

    values = ReportValue.query.filter_by(
        report_id=report.id
    ).all()

    return render_template(
        "report_detail.html",
        report=report,
        values=values
    )


@reports.route(
    "/<int:report_id>/value",
    methods=["POST"]
)
@roles_required("patient")
def save_value(report_id):

    report = owned_report(report_id)

    try:

        name = request.form["test_name"].strip()
        unit = request.form["unit"].strip()

        value = float(request.form["value"])
        low = float(request.form["reference_low"])
        high = float(request.form["reference_high"])

        if (
            not name or not unit
            or low > high
            or not all(
                math.isfinite(n)
                for n in [value, low, high]
            )
        ):
            raise ValueError()

        if request.form.get("verified") != "on":
            raise ValueError()

    except (ValueError, KeyError):

        flash(
            "Enter valid values and confirm manual verification.",
            "danger"
        )

        return redirect(
            url_for("reports.detail", report_id=report.id)
        )

    value_id = request.form.get("value_id", type=int)

    if value_id:

        item = db.session.get(ReportValue, value_id)

        if not item or item.report_id != report.id:
            abort(403)

    else:

        item = ReportValue(report_id=report.id)
        db.session.add(item)

    item.test_name = name[:150]
    item.unit = unit[:50]
    item.value = value
    item.reference_low = low
    item.reference_high = high
    item.status = classify_value(value, low, high)
    item.verified = True

    audit("Report value verified", "Medical Reports")

    db.session.commit()

    flash("Measurement saved.", "success")

    return redirect(
        url_for("reports.detail", report_id=report.id)
    )


@reports.route("/<int:report_id>/download")
@roles_required("patient")
def download(report_id):

    report = owned_report(report_id)

    audit("Report downloaded", "Medical Reports")
    db.session.commit()

    return send_from_directory(
        upload_directory(),
        report.stored_filename,
        as_attachment=True,
        download_name=report.original_filename
    )


@reports.route(
    "/<int:report_id>/delete",
    methods=["POST"]
)
@roles_required("patient")
def delete(report_id):

    report = owned_report(report_id)

    path = upload_directory() / report.stored_filename

    ReportValue.query.filter_by(
        report_id=report.id
    ).delete()

    db.session.delete(report)

    audit("Report deleted", "Medical Reports")
    db.session.commit()

    try:
        path.unlink(missing_ok=True)
    except OSError:
        current_app.logger.exception(
            "Unable to remove report file"
        )
        flash("Database record deleted, but file cleanup failed.",
              "warning")

    flash("Report record deleted.", "success")

    return redirect(url_for("reports.index"))


@reports.route("/compare", methods=["POST"])
@roles_required("patient")
def compare():

    old_id = request.form.get("old_id", type=int)
    new_id = request.form.get("new_id", type=int)

    if not old_id or not new_id or old_id == new_id:
        flash("Select two different reports.", "danger")
        return redirect(url_for("reports.index"))

    old = owned_report(old_id)
    new = owned_report(new_id)

    if (
        old.report_date and new.report_date
        and old.report_date > new.report_date
    ):
        old, new = new, old

    old_values = ReportValue.query.filter_by(
        report_id=old.id
    ).all()

    new_values = ReportValue.query.filter_by(
        report_id=new.id
    ).all()

    results = compare_reports(
        old_values, new_values
    )

    return render_template(
        "report_compare.html",
        old=old,
        new=new,
        results=results
    )
