from pathlib import Path
import sqlite3, json, ast, sys
import urllib.request, urllib.error
ROOT = Path(__file__).resolve().parents[2]
failed = 0
def check(name, fn):
    global failed
    try:
        if not fn(): raise RuntimeError('Unexpected result')
        print('[PASS]', name)
    except Exception as exc:
        failed += 1
        print('[FAIL]', name, str(exc))
def database():
    with sqlite3.connect((ROOT/'database/ayusphere.db').as_uri()+'?mode=ro', uri=True) as con:
        return con.execute('PRAGMA quick_check').fetchone()[0]=='ok'
def http(path, expected):
    try:
        with urllib.request.urlopen('http://127.0.0.1:5000'+path,timeout=10) as r: return r.status==expected
    except urllib.error.HTTPError as e: return e.code==expected
check('Database integrity (read only)',database)
for path in sorted((ROOT/'backend').rglob('*.py')):
    check(str(path.relative_to(ROOT)),lambda p=path: bool(ast.parse(p.read_text(encoding='utf-8-sig'))))
check('Manifest JSON',lambda: json.loads((ROOT/'static/manifest.json').read_text())['start_url']=='/')
check('Backend health',lambda:http('/api/health',200))
check('Service worker',lambda:http('/service-worker.js',200))
check('Manifest served',lambda:http('/static/manifest.json',200))
print('Failures:',failed)
sys.exit(bool(failed))
