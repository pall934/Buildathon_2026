
import re

from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash
)

from flask_login import (
    login_user, logout_user,
    login_required, current_user
)

from sqlalchemy.exc import IntegrityError

from extensions import db
from models import User, PatientProfile, DoctorProfile
from backend.security import audit


auth = Blueprint("auth", __name__, url_prefix="/auth")


@auth.route("/register", methods=["GET", "POST"])
def register():

    if current_user.is_authenticated:
        return redirect(url_for("portal.dashboard"))

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        role = request.form.get("role", "patient")

        if role not in ["patient", "doctor", "caregiver"]:
            flash("Invalid account type.", "danger")
            return redirect(url_for("auth.register"))

        if not name or len(name) > 120:
            flash("Enter a valid name.", "danger")
            return redirect(url_for("auth.register"))

        if len(email) > 150 or not re.fullmatch(
            r"[^@\s]+@[^@\s]+\.[^@\s]+", email
        ):
            flash("Enter a valid email address.", "danger")
            return redirect(url_for("auth.register"))

        if len(password) < 8 or len(password) > 128:
            flash(
                "Password must contain 8 to 128 characters.",
                "danger"
            )
            return redirect(url_for("auth.register"))

        if password != confirm:
            flash("Passwords do not match.", "danger")
            return redirect(url_for("auth.register"))

        if User.query.filter_by(email=email).first():
            flash("Email already registered.", "danger")
            return redirect(url_for("auth.register"))

        user = User(
            name=name,
            email=email,
            role=role,
            active=True
        )

        user.set_password(password)

        try:
            db.session.add(user)
            db.session.flush()

            if role == "patient":
                db.session.add(
                    PatientProfile(user_id=user.id)
                )

            elif role == "doctor":
                db.session.add(
                    DoctorProfile(
                        user_id=user.id,
                        verified=False
                    )
                )

            audit(
                "Account registered",
                "Authentication",
                f"Account ID: {user.id}"
            )

            db.session.commit()

        except IntegrityError:
            db.session.rollback()
            flash("Unable to create account.", "danger")
            return redirect(url_for("auth.register"))

        flash(
            "Registration successful. Please log in.",
            "success"
        )

        return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


@auth.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:
        return redirect(url_for("portal.dashboard"))

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()

        if (
            not user
            or not user.active
            or not user.check_password(password)
        ):
            audit(
                "Failed login",
                "Authentication",
                status="failed"
            )
            db.session.commit()

            flash("Invalid login credentials.", "danger")
            return redirect(url_for("auth.login"))

        login_user(user)

        audit("Login", "Authentication")
        db.session.commit()

        return redirect(url_for("portal.dashboard"))

    return render_template("auth/login.html")


@auth.route("/logout", methods=["POST"])
@login_required
def logout():

    audit("Logout", "Authentication")
    db.session.commit()

    logout_user()

    flash("Logged out successfully.", "success")

    return redirect(url_for("auth.login"))
