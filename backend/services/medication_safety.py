from itertools import combinations
from backend.services.medication_service import now_local
from models import DrugInteraction, PatientProfile

def norm(value):
    return (value or "").strip().casefold()
def review(user_id, meds):
    alerts = []
    profile = PatientProfile.query.filter_by(user_id=user_id).first()
    allergies = {norm(x) for x in (profile.allergies or "").replace(";", ",").replace("\n", ",").split(",")} if profile else set()
    refs = [r for r in DrugInteraction.query.filter_by(verified=True).all() if (r.source or "").strip()]
    for m in meds:
        if m.expiry_date and m.expiry_date < now_local().date():
            alerts.append((m.name, "Recorded expiry date has passed. Ask a pharmacist about replacement; do not use expired medication.", "Recorded expiry date"))
        if not m.expiry_date:
            alerts.append((m.name, "Expiry date not recorded; check packaging.", ""))
        if not norm(m.active_ingredient):
            alerts.append((m.name, "Ingredient missing; safety review incomplete.", ""))
        if {norm(m.name), norm(m.active_ingredient)} & (allergies - {""}):
            alerts.append((m.name, "Possible recorded allergy match; consult a pharmacist or clinician.", "Patient profile"))
    for a,b in combinations(meds,2):
        x,y = norm(a.active_ingredient), norm(b.active_ingredient)
        if not x or not y: continue
        if x == y:
            alerts.append((a.name+" / "+b.name, "Possible duplicate ingredient; professional review needed.", "Recorded ingredients"))
        for r in refs:
            if r.source and {x,y} == {norm(r.ingredient_a),norm(r.ingredient_b)}:
                alerts.append((a.name+" / "+b.name, (r.severity or "Review")+": "+(r.description or ""), r.source))
    return alerts, len(refs)
