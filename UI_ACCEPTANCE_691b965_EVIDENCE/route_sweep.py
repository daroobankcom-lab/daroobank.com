import os, sys, json, urllib.request, urllib.parse, http.cookiejar
sys.path.insert(0, '/tmp/ui-acc2-d')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.synthetic_test_settings')
os.environ['POSTGRES_DB'] = 'daroobank_uiacc2'
import django; django.setup()
from django.urls import get_resolver

BASE = 'http://127.0.0.1:8002'
PW = 'ui-review-password'

def walk(patterns, prefix=''):
    out = []
    for p in patterns:
        if hasattr(p, 'url_patterns'):
            out += walk(p.url_patterns, prefix + str(p.pattern))
        else:
            out.append({'url': prefix + str(p.pattern), 'name': p.name})
    return out

routes = walk(get_resolver().url_patterns)

def subst(url):
    u = url.replace('<int:pk>', '1').replace('<str:kind>', 'package')
    return u

def make_client():
    cj = http.cookiejar.CookieJar()
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj)), cj

def login(opener, cj, username):
    # GET login page for csrf cookie
    with opener.open(BASE + '/staff/login/') as r:
        html = r.read().decode('utf-8', 'replace')
    import re
    tok = re.search(r'csrfmiddlewaretoken" value="([^"]+)', html).group(1)
    data = urllib.parse.urlencode({'username': username, 'password': PW, 'csrfmiddlewaretoken': tok}).encode()
    req = urllib.request.Request(BASE + '/staff/login/', data=data, headers={'Referer': BASE + '/staff/login/'})
    try:
        opener.open(req)
    except urllib.error.HTTPError:
        pass

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def get_status(opener, path):
    try:
        with opener.open(BASE + path, timeout=20) as r:
            body = r.read().decode('utf-8', 'replace')
            return r.status, body
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode('utf-8', 'replace')
        except Exception:
            body = ''
        return e.code, body
    except Exception as e:
        return -1, str(e)

roles = ['anon', 'ui-allstaff', 'ui-price-reviewer', 'ui-owner', 'ui-viewer']
clients = {}
for role in roles:
    op, cj = make_client()
    op2 = urllib.request.build_opener(NoRedirect, urllib.request.HTTPCookieProcessor(cj))
    if role != 'anon':
        login(op, cj, role)
    clients[role] = op2

results = []
for rt in routes:
    path = '/' + subst(rt['url'])
    row = {'url': rt['url'], 'name': rt['name']}
    for role in roles:
        st, body = get_status(clients[role], path)
        row[role] = st
        if st >= 500 or 'Traceback' in body or 'IntegrityError' in body:
            row[role + '_LEAK'] = True
    results.append(row)

open('/tmp/ui-acc2-evidence/route_sweep.json', 'w').write(json.dumps(results, ensure_ascii=False, indent=1))
for r in results:
    print(r['url'], '| anon', r['anon'], '| allstaff', r['ui-allstaff'], '| reviewer', r['ui-price-reviewer'], '| owner', r['ui-owner'], '| viewer', r['ui-viewer'], '| LEAK' if any(k.endswith('_LEAK') for k in r) else '')
print('SWEEP_DONE routes=', len(results))
