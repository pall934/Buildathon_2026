from flask import Blueprint,render_template,request,redirect,url_for,abort
from flask_login import login_required,current_user
from models import Consent
from extensions import db
from backend.security import audit
privacy=Blueprint('privacy',__name__,url_prefix='/privacy')
@privacy.get('/')
@login_required
def index():
    return render_template('privacy.html')
@privacy.route('/consent',methods=['GET','POST'])
@login_required
def consent():
    if request.method=='POST':
        if request.form.get('choice') not in ('yes','no'): abort(400)
        db.session.add(Consent(user_id=current_user.id,consent_type='optional_feedback',granted=request.form['choice']=='yes'))
        audit('Feedback preference recorded','privacy'); db.session.commit(); return redirect(url_for('privacy.consent'))
    rows=Consent.query.filter_by(user_id=current_user.id).order_by(Consent.id.desc()).limit(50).all()
    return render_template('consent.html',rows=rows)

@privacy.route('/deactivate', methods=['GET','POST'])
@login_required
def deactivate():
    from flask import flash, session
    from flask_login import logout_user
    from models import EmergencyProfile, CaregiverAccess, User
    if current_user.role not in ('patient','doctor','caregiver'):
        abort(403)
    if request.method == 'POST':
        if request.form.get('confirm') != 'DEACTIVATE' or not current_user.check_password(request.form.get('password','')):
            flash('Password or confirmation incorrect.', 'danger')
            return redirect(url_for('privacy.deactivate'))
        uid = current_user.id
        try:
            EmergencyProfile.query.filter_by(patient_id=uid).update({'enabled':False})
            CaregiverAccess.query.filter((CaregiverAccess.patient_id==uid)|(CaregiverAccess.caregiver_id==uid)).update({'status':'revoked'}, synchronize_session=False)
            current_user.active = False
            audit('Account deactivated','privacy')
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise
        logout_user()
        session.clear()
        flash('Account deactivated. Records retained.', 'success')
        return redirect(url_for('auth.login'))
    return render_template('deactivate_account.html')
