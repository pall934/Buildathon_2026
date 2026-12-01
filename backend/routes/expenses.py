from flask import Blueprint,render_template,request,redirect,url_for,abort,flash,current_app,send_from_directory
from flask_login import current_user
from extensions import db
from backend.security import roles_required,audit
from datetime import datetime,date
from math import isfinite
from models import Expense
expenses=Blueprint('expenses',__name__,url_prefix="/expenses")
@expenses.route('/',methods=['GET','POST'])
@roles_required('patient')
def index():
    if request.method=='POST':
        try: amount=float(request.form.get('amount','')); day=date.fromisoformat(request.form.get('date',''))
        except ValueError: abort(400)
        if not isfinite(amount) or not 0<amount<=100000000: abort(400)
        db.session.add(Expense(patient_id=current_user.id,category=request.form.get('category','')[:100],description=request.form.get('description','')[:1000],amount=round(amount,2),expense_date=day)); audit('Expense recorded','expenses'); db.session.commit(); return redirect(url_for('expenses.index'))
    rows=Expense.query.filter_by(patient_id=current_user.id).order_by(Expense.expense_date.desc()).all()
    return render_template('expenses.html',rows=rows,total=sum(r.amount for r in rows))
