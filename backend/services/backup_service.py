import sqlite3
from datetime import datetime
from config import BASE_DIR

def create_backup():
    folder=BASE_DIR/'backups'; folder.mkdir(exist_ok=True)
    name='database_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.db'
    source=sqlite3.connect(str(BASE_DIR/'database'/'ayusphere.db'))
    target=sqlite3.connect(str(folder/name))
    try:
        source.backup(target)
        if target.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise RuntimeError('Backup integrity check failed')
    finally:
        target.close(); source.close()
    return name
