from importlib import import_module
from pathlib import Path
from flask import Blueprint
CORE_ROUTES = ("auth", "portal", "ui", "reports", "prescriptions", "ai")
FEATURE_ROUTES = ("medications", "medication_safety", "notifications", "automation", "appointments", "consultations", "messages", "doctor", "analytics", "symptoms", "caregiver", "emergency", "expenses", "documents", "education", "healthlens", "admin", "privacy", "exports", "timeline", "pwa")
def register_routes(app):
    registered, pending = [], []
    for name in CORE_ROUTES + FEATURE_ROUTES:
        path = Path(__file__).resolve().parent / "routes" / (name + ".py")
        if name in FEATURE_ROUTES and (not path.exists() or not path.read_text(encoding="utf-8-sig").strip() or (name == "pwa" and not app.config.get("PWA_ENABLED"))):
            pending.append(name)
            continue
        blueprint = getattr(import_module("backend.routes." + name), name, None)
        if not isinstance(blueprint, Blueprint):
            raise RuntimeError("Invalid blueprint: " + name)
        app.register_blueprint(blueprint)
        registered.append(name)
    app.extensions["ayusphere_routes"] = {"registered": registered, "pending": pending}
    print(f"[ROUTES] Registered: {len(registered)}")
    print(f"[ROUTES] Pending: {len(pending)}")
