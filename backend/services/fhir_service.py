import math

def build_bundle(user, rows):
    patient = {'resourceType':'Patient','id':str(user.id),'name':[{'text':user.name}]}
    entries=[{'resource':patient}]
    for report, value in rows:
        if value.value is None or not math.isfinite(value.value) or not value.test_name:
            continue
        observation={'resourceType':'Observation','id':str(value.id),'status':'unknown','code':{'text':value.test_name},'subject':{'reference':'Patient/'+str(user.id)},'valueQuantity':{'value':value.value}}
        if value.unit: observation['valueQuantity']['unit']=value.unit
        if report.report_date: observation['effectiveDateTime']=report.report_date.isoformat()
        observation['note']=[{'text':'User-reviewed extraction; not clinician validated.'}]
        entries.append({'resource':observation})
    return {'resourceType':'Bundle','type':'collection','entry':entries}
