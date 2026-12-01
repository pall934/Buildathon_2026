from flask import Blueprint, current_app, send_from_directory
pwa = Blueprint('pwa', __name__)
@pwa.get('/service-worker.js')
def worker():
    response = send_from_directory(current_app.static_folder, 'service-worker.js', mimetype='application/javascript')
    response.headers['Cache-Control'] = 'no-store'
    return response
