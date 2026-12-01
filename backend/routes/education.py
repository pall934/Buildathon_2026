from flask import Blueprint, render_template, request, redirect, url_for
from flask_login import current_user
from backend.security import roles_required, audit
from extensions import db
from models import QuizResult
education=Blueprint('education',__name__,url_prefix='/education')
QUESTIONS=[('What should you do before changing a prescribed dose?', ['Ask your clinician','Double it','Stop immediately'],0),('What does a lab reference range represent?', ['A guaranteed diagnosis','A comparison interval','A medication schedule'],1),('Should you share a private health record without consent?', ['Yes','No'],1)]
@education.route('/',methods=['GET','POST'])
@roles_required('patient')
def index():
    if request.method=='POST':
        score=sum(request.form.get(str(i))==str(q[2]) for i,q in enumerate(QUESTIONS))
        db.session.add(QuizResult(user_id=current_user.id,category='Health literacy',score=score,total=len(QUESTIONS)))
        audit('Quiz completed','education'); db.session.commit()
        return redirect(url_for('education.index'))
    results=QuizResult.query.filter_by(user_id=current_user.id).order_by(QuizResult.id.desc()).limit(10).all()
    return render_template('education.html',questions=QUESTIONS,results=results)
