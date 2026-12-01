from flask import Blueprint, render_template, redirect, url_for, abort
from flask_login import login_required,current_user
from models import Notification
from extensions import db
from backend.services.notification_service import refresh_medication_notifications
notifications=Blueprint("notifications",__name__,url_prefix="/notifications")
@notifications.route("/")
@login_required
def index():
    if current_user.role=="patient": refresh_medication_notifications(current_user.id)
    return render_template("notifications.html",items=Notification.query.filter_by(user_id=current_user.id).order_by(Notification.id.desc()).limit(200).all())
@notifications.route("/<int:nid>/read",methods=["POST"])
@login_required
def read(nid):
    n=db.session.get(Notification,nid)
    if not n or n.user_id!=current_user.id: abort(404)
    n.read=True; db.session.commit()
    return redirect(url_for("notifications.index"))
