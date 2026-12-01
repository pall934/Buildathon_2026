
from getpass import getpass

from app import app
from extensions import db
from models import User, AuditLog


with app.app_context():

    print("AYUSPHERE ADMIN ACCOUNT SETUP")

    name = input("Administrator name: ").strip()
    email = input("Administrator email: ").strip().lower()

    if not name or not email or "@" not in email:
        raise SystemExit("Invalid name or email.")

    existing = User.query.filter_by(email=email).first()

    if existing:
        raise SystemExit("This email is already registered.")

    password = getpass("Password: ")
    confirm = getpass("Confirm password: ")

    if len(password) < 8 or len(password) > 128:
        raise SystemExit("Use a password of 8 to 128 characters.")

    if password != confirm:
        raise SystemExit("Passwords do not match.")

    admin = User(
        name=name,
        email=email,
        role="admin",
        active=True
    )

    admin.set_password(password)

    db.session.add(admin)
    db.session.flush()

    db.session.add(
        AuditLog(
            user_id=admin.id,
            action="Administrator created",
            module="Administration"
        )
    )

    db.session.commit()

    print("Administrator account created successfully.")
