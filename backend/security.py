
from functools import wraps

from flask import abort
from flask_login import current_user, login_required

from extensions import db
from models import AuditLog


def roles_required(*roles):
    def decorator(function):
        @wraps(function)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role not in roles:
                abort(403)

            return function(*args, **kwargs)

        return wrapped

    return decorator


def audit(action, module, details="", status="success"):
    user_id = (
        current_user.id
        if current_user.is_authenticated
        else None
    )

    entry = AuditLog(
        user_id=user_id,
        action=action,
        module=module,
        details=details,
        status=status
    )

    db.session.add(entry)
