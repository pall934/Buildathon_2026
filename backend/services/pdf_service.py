from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4

def report_pdf(user, rows):
    buffer=BytesIO()
    styles=getSampleStyleSheet()
    def para(text, style='BodyText'):
        return Paragraph(escape(str(text)),styles[style])
    story=[para('AyuSphere | Report measurements','Title'),para('Patient: '+user.name),para('User-reviewed extracted values only. Not a clinical report or diagnosis.'),Spacer(1,12)]
    if not rows: story.append(para('No user-reviewed measurements available.'))
    for report, value in rows:
        story.extend([para(str(report.title)+' | '+str(report.report_date),'Heading3'),para(f'{value.test_name}: {value.value} {value.unit or ""}'),para(f'Recorded reference range: {value.reference_low} to {value.reference_high}; status: {value.status}'),Spacer(1,8)])
    SimpleDocTemplate(buffer,pagesize=A4).build(story)
    buffer.seek(0)
    return buffer
