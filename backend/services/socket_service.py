from threading import Lock
from time import monotonic
from flask import abort

_lock=Lock()
_rooms={}

def exchange(aid, role, data):
    action=data.get('action')
    if action not in ('poll','offer','answer','end'): abort(400)
    if action in ('offer','answer'):
        sdp=data.get('sdp')
        if not isinstance(sdp,str) or not sdp.startswith('v=0') or len(sdp)>100000: abort(400)
        if role != ('doctor' if action=='offer' else 'patient'): abort(403)
    with _lock:
        now=monotonic()
        for key in list(_rooms):
            if now-_rooms[key]['updated']>120: del _rooms[key]
        if aid not in _rooms:
            if len(_rooms)>=100: abort(503)
            _rooms[aid]={'updated':now,'offer':None,'answer':None,'ended':False,'generation':0}
        room=_rooms[aid]
        if action=='offer':
            room.update(offer=sdp,answer=None,ended=False,generation=room['generation']+1)
        elif action=='answer':
            if not room['offer'] or room['ended'] or data.get('generation')!=room['generation']: abort(409)
            room['answer']=sdp
        elif action=='end':
            room.update(offer=None,answer=None,ended=True)
        room['updated']=now
        return {k:v for k,v in room.items() if k!='updated'}
