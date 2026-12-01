from flask import Blueprint, render_template, request, redirect, url_for, abort, current_app
from backend.security import roles_required, audit
from extensions import db
from models import User, DoctorProfile, AuditLog, AIConversation, AutomationLog, KnowledgeArticle, DrugInteraction
from backend.services.backup_service import create_backup
admin=Blueprint('admin',__name__,url_prefix='/admin')

def page(title, columns, rows, **kw):
    return render_template('admin/system.html',title=title,columns=columns,rows=rows,**kw)

@admin.get('/users')
@roles_required('admin')
def users():
    return page('Users',['ID','Name','Role','Active'],[(u.id,u.name,u.role,u.active) for u in User.query.limit(500).all()])

@admin.route('/verification',methods=['GET','POST'])
@roles_required('admin')
def verification():
    if request.method=='POST':
        d=db.session.get(DoctorProfile,request.form.get('id',type=int))
        if not d: abort(404)
        from flask import flash
        action=request.form.get('action')
        if action not in ('approve','revoke'): abort(400)
        approve=action=='approve'
        owner=db.session.get(User,d.user_id)
        if approve and (not owner or not owner.active or owner.role!='doctor' or request.form.get('checked')!='yes' or not all((v or '').strip() for v in (d.registration_number,d.qualification,d.specialization))):
            flash('Approval requires an active doctor, complete credentials and independent review.', 'danger')
            return redirect(url_for('admin.verification'))
        d.verified=approve
        audit('Doctor verification changed','admin',str(d.id)); db.session.commit()
        return redirect(url_for('admin.verification'))
    return render_template('admin/verification.html',doctors=DoctorProfile.query.all(), doctor_names={u.id:u.name for u in User.query.filter_by(role='doctor').all()})

@admin.get('/ai-activity')
@roles_required('admin')
def ai_activity():
    return page('AI activity (metadata only)',['ID','User ID','Agent','Date'],[(r.id,r.user_id,r.agent,r.created_at) for r in AIConversation.query.order_by(AIConversation.id.desc()).limit(100).all()])

@admin.get('/audit',endpoint='audit')
@roles_required('admin')
def audit_logs():
    return page('Audit logs',['User ID','Action','Module','Status','Date'],[(r.user_id,r.action,r.module,r.status,r.created_at) for r in AuditLog.query.order_by(AuditLog.id.desc()).limit(200).all()])

@admin.get('/knowledge')
@roles_required('admin')
def knowledge():
    return page('Database knowledge records',['Title','Category','Source','Verified'],[(r.title,r.category,r.source,r.verified) for r in KnowledgeArticle.query.limit(200).all()],notice='The existing AI uses a separate JSON knowledge base.')

@admin.route('/drug-database', methods=['GET','POST'])
@roles_required('admin')
def drug_database():
    if request.method=='POST':
        action=request.form.get('action')
        db.session.execute(db.text('BEGIN IMMEDIATE'))
        if action=='add':
            a,b=[request.form.get(k,'').strip().casefold() for k in ('ingredient_a','ingredient_b')]
            severity=request.form.get('severity','')
            description=request.form.get('description','').strip()
            source=request.form.get('source','').strip()
            if not a or not b or a==b or max(len(a),len(b))>150 or severity not in ('minor','moderate','major','unknown') or not description or not source or len(description)>4000 or len(source)>2000: abort(400)
            if any({a,b}=={r.ingredient_a.strip().casefold(),r.ingredient_b.strip().casefold()} for r in DrugInteraction.query.all()): abort(409)
            row=DrugInteraction(ingredient_a=a,ingredient_b=b,severity=severity,description=description,source=source,verified=False)
            db.session.add(row); db.session.flush()
        elif action in ('verify','revoke'):
            row=db.session.get(DrugInteraction,request.form.get('id',type=int))
            if not row: abort(404)
            if action=='verify' and (request.form.get('checked')!='yes' or not (row.source or '').strip() or not (row.description or '').strip()): abort(400)
            row.verified=action=='verify'
        else: abort(400)
        audit('Interaction record '+action,'admin',str(row.id)); db.session.commit()
        return redirect(url_for('admin.drug_database'))
    return render_template('admin/drug_database.html',rows=DrugInteraction.query.order_by(DrugInteraction.id.desc()).all())

@admin.route('/backups',methods=['GET','POST'])
@roles_required('admin')
def backups():
    if request.method=='POST':
        name=create_backup(); audit('Database backup created','admin',name); db.session.commit()
        return redirect(url_for('admin.backups'))
    from pathlib import Path
    from config import BASE_DIR
    return page('Database backups',['Filename'],[(p.name,) for p in sorted((BASE_DIR/'backups').glob('database_*.db'))],backup=True,notice='Database only. Keep backups private; uploaded files are not included.')

@admin.get('/system')
@roles_required('admin')
def system():
    r=current_app.extensions.get('ayusphere_routes',{})
    return page('System',['Module','Status'],[(x,'Registered') for x in r.get('registered',[])]+[(x,'Pending') for x in r.get('pending',[])])
