from flask import (
    Blueprint, render_template,
    abort, request, redirect, url_for, flash, current_app
)

from flask_login import login_required, current_user

from extensions import db
from models import PatientProfile, DoctorProfile
from backend.security import audit


ui = Blueprint("ui", __name__)


from backend.module_registry import MODULES, COMMON, ROLE_MODULES, get_module_endpoint


@ui.route("/module/<slug>")
@login_required
def module(slug):

    if slug not in MODULES:
        abort(404)

    allowed = ROLE_MODULES.get(
        current_user.role, set()
    ) | COMMON

    if slug not in allowed:
        abort(403)

    if slug == "profile":
        return redirect(url_for("ui.profile"))

    if slug == "settings":
        return redirect(url_for("ui.settings"))

    endpoint = get_module_endpoint(slug, current_user.role)

    if endpoint and endpoint in current_app.view_functions:
        return redirect(url_for(endpoint))

    return render_template(
        "module.html",
        module_title=MODULES[slug]
    )


@ui.route("/profile", methods=["GET", "POST"])
@login_required
def profile():

    patient = None
    doctor = None

    if current_user.role == "patient":
        patient = PatientProfile.query.filter_by(
            user_id=current_user.id
        ).first()

    elif current_user.role == "doctor":
        doctor = DoctorProfile.query.filter_by(
            user_id=current_user.id
        ).first()

    if request.method == "POST":

        if current_user.role == "doctor" and doctor is None:
            doctor = DoctorProfile(user_id=current_user.id, verified=False)
            db.session.add(doctor)
        if doctor is not None:
            import math
            try:
                experience = int(request.form.get("experience", "0"))
                fee = float(request.form.get("consultation_fee", "0"))
                if not 0 <= experience <= 80 or not math.isfinite(fee) or not 0 <= fee <= 1000000: raise ValueError()
            except ValueError:
                flash("Enter valid experience and consultation fee.", "danger")
                return redirect(url_for("ui.profile"))
            if not all(request.form.get(k, "").strip() for k in ("specialization", "qualification", "registration_number")):
                flash("Complete all professional credential fields.", "danger")
                return redirect(url_for("ui.profile"))

        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()

        if not name or len(name) > 120 or len(phone) > 30:
            flash("Invalid profile information.", "danger")
            return redirect(url_for("ui.profile"))

        current_user.name = name
        current_user.phone = phone

        if patient:
            patient.blood_group = request.form.get(
                "blood_group", ""
            )[:10]

            patient.allergies = request.form.get(
                "allergies", ""
            )[:3000]

            patient.conditions = request.form.get(
                "conditions", ""
            )[:3000]

            patient.emergency_contact = request.form.get(
                "emergency_contact", ""
            )[:120]

            patient.emergency_phone = request.form.get(
                "emergency_phone", ""
            )[:30]

        if doctor:

            specialization = request.form.get(
                "specialization", ""
            )[:120]

            qualification = request.form.get(
                "qualification", ""
            )[:200]

            registration = request.form.get(
                "registration_number", ""
            )[:100]

            if (
                specialization != doctor.specialization
                or qualification != doctor.qualification
                or registration != doctor.registration_number
            ):
                doctor.verified = False

            doctor.specialization = specialization
            doctor.qualification = qualification
            doctor.registration_number = registration
            doctor.experience = experience
            doctor.consultation_fee = fee
            doctor.biography = request.form.get("biography", "").strip()[:3000]

        audit("Profile updated", "Profile")
        db.session.commit()

        flash("Profile saved successfully.", "success")

        return redirect(url_for("ui.profile"))

    return render_template(
        "profile.html",
        patient=patient,
        doctor=doctor
    )


@ui.route("/settings", methods=["GET", "POST"])
@login_required
def settings():

    if request.method == "POST":

        theme = request.form.get("theme", "light")

        if theme not in ["light", "dark"]:
            abort(400)

        current_user.theme = theme

        current_user.accessibility = (
            request.form.get("accessibility") == "on"
        )

        audit("Preferences updated", "Settings")
        db.session.commit()

        flash("Settings saved successfully.", "success")

        return redirect(url_for("ui.settings"))

    return render_template("settings.html")

@ui.post('/preferences/display')
@login_required
def save_display_preferences():
    from flask import jsonify

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        abort(400)

    theme = data.get('theme')

    if theme not in ('light', 'dark'):
        abort(400)

    current_user.theme = theme

    if isinstance(data.get('accessibility'), bool):
        current_user.accessibility = data['accessibility']

    db.session.commit()

    return jsonify(ok=True)
@ui.app_context_processor
def language_context():
    from backend.services.translation_service import dictionary
    language = current_user.language if current_user.is_authenticated else 'en'
    if language not in ('en','hi','kn','ta','te','ml','mr','bn','gu','pa'): language='en'
    words=dictionary(language)
    return {'ayu_language':language,'tr':lambda text:words.get(text,text)}

@ui.post('/preferences/language')
@login_required
def language():
    value=request.form.get('language')
    if value not in ('en','hi','kn','ta','te','ml','mr','bn','gu','pa'): abort(400)
    current_user.language=value
    audit('Language preference updated','settings')
    db.session.commit()
    return redirect(url_for('portal.dashboard'))

@ui.route('/specialized-assistants',methods=['GET','POST'])
@login_required
def specialized():
    from backend.services.ollama_service import generate_response
    from backend.services.ai_safety import emergency_detected, emergency_response, SAFETY_PROMPT
    from models import AIConversation
    import json
    if current_user.role not in ('patient','doctor'): abort(403)
    modes={'medication':'Explain general medication safety and suggest questions for a pharmacist. Never recommend doses or claim interaction clearance.', 'appointment':'Help prepare questions and a checklist for a medical appointment. Do not diagnose.', 'education':'Explain general health concepts in simple language. Do not invent sources.', 'healthlens':'Explain supplied health text and flag claims that require independent verification. Do not claim fact checking.'}
    answer=''
    if request.method=='POST':
        mode=request.form.get('mode'); question=request.form.get('question','').strip()
        if mode not in modes or not question or len(question)>800: abort(400)
        try:
            if emergency_detected(question): answer=emergency_response()
            else: answer=generate_response(SAFETY_PROMPT+' '+modes[mode]+' Respond in '+{'en':'English','hi':'Hindi','kn':'Kannada'}.get(current_user.language,'English'),question)
            db.session.add(AIConversation(user_id=current_user.id,agent=mode,question=question,answer=answer,sources=json.dumps([])))
            audit('Specialized assistant request','ai',mode); db.session.commit()
        except Exception:
            db.session.rollback(); answer='Local AI unavailable. Try again later.'
    return render_template('specialized_assistants.html',modes=modes,answer=answer)
@ui.post('/api/floating-ai')
@login_required
def floating_ai():
    from flask import jsonify
    from backend.services.ollama_service import generate_response
    from backend.services.ai_safety import (
        emergency_detected,
        emergency_response,
        SAFETY_PROMPT
    )

    if current_user.role not in ('patient', 'doctor'):
        abort(403)

    data = request.get_json(silent=True) or {}

    question = str(data.get('question', '')).strip()

    if not question or len(question) > 800:
        return jsonify(error="Enter a valid question."), 400

    languages = {
        'en': 'English',
        'hi': 'Hindi',
        'kn': 'Kannada',
        'ta': 'Tamil',
        'te': 'Telugu',
        'ml': 'Malayalam',
        'mr': 'Marathi',
        'bn': 'Bengali',
        'gu': 'Gujarati',
        'pa': 'Punjabi'
    }

    try:
        if emergency_detected(question):
            answer = emergency_response()
        else:
            answer = generate_response(
                SAFETY_PROMPT +
                " Provide general health education. "
                "Do not diagnose or prescribe. "
                "Respond in " +
                languages.get(current_user.language, 'English'),
                question
            )

        return jsonify(answer=answer)

    except Exception:
        return jsonify(
            error="Local AI unavailable. Check Ollama."
        ), 503