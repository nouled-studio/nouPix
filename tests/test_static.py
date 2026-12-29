# The bridge serves the interface's files (index.html, css/, js/, js/vendor/) and nothing else; its errors keep their
# connection open, as every reply does (some firewalls on Windows turn a connection the server ends into a reset)
import os, sys, http.client
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import start_bridge, fetch
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8156
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + str(detail)[:300] if detail != "" else ""), flush=True); ok or fails.append(name)
def get(p):
    r = fetch(f'http://127.0.0.1:{PORT}{p}')
    return r.status, r.headers.get('Content-Type', ''), r.body
b = start_bridge(PORT)
try:
    page = get('/')[2].decode()
    import re
    files = re.findall(r'(?:src|href)="((?:js|css)/[^"]+)"', page)
    check("the page loads its styles (fonts.css, app.css, paint.css) and 50 scripts", len(files) == 53 and files[:3] == ['css/fonts.css', 'css/app.css', 'css/paint.css'], files)
    for f in files:
        st, ct, body = get('/' + f)
        check(f"/{f} is served as {'CSS' if f.endswith('.css') else 'JavaScript'}", st == 200 and (('css' in ct) if f.endswith('.css') else ('javascript' in ct)) and body == open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), f), 'rb').read(), (st, ct))
    # the scripts share one scope: a name declared at the top of two of them would be one hiding the other (or stop the page)
    top, root = {}, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for f in [f for f in files if f.startswith('js/') and 'vendor' not in f and 'builtins' not in f]:
        for l in open(os.path.join(root, f)):
            m = re.match(r'(?:async )?function\*? ([\w$]+)|(?:const|let|var|class) ([\w$]+)', l)
            if m: top.setdefault(m.group(1) or m.group(2), []).append(f)
    check("no name is declared in two of them", not [k for k, v in top.items() if len(v) > 1], {k: v for k, v in top.items() if len(v) > 1})
    for f in [l.split('url(')[1].split(')')[0] for l in open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'css', 'fonts.css')) if 'url(' in l]:
        st, ct, body = get('/css/' + f)
        check(f"/css/{f} is served as a font", st == 200 and ct == 'font/woff2' and len(body) > 5000)
    for p in ['/js/nope.js', '/js/../noupix.py', '/js/%2e%2e/noupix.py', '/js/vendor/../../noupix.py', '/js/app.js.bak', '/tests/harness.py', '/examples/01-led-bars.json', '//etc/passwd', '/openledmapper.py', '/js/', '/css/app.css/', '/css/OFL.txt', '/icons/noupix.svg']:
        check(f"{p} is not served", get(p)[0] == 404)
    # errors on one connection that stays open: a 404, a 403 to a post with a body (read, so the next request is
    # clean), a 404 to a HEAD, and a page each time between them
    c = http.client.HTTPConnection('127.0.0.1', PORT, timeout=10)
    seen = []
    for method, path, body, headers in [('GET', '/js/nope.js', None, {}), ('GET', '/', None, {}),
                                        ('POST', '/media?name=x.webm', b'x' * 5000, {'Origin': 'https://example.com'}), ('GET', '/', None, {}),
                                        ('HEAD', '/nope', None, {}), ('GET', '/css/app.css', None, {})]:
        c.request(method, path, body=body, headers=headers); r = c.getresponse(); r.read()
        seen.append((r.status, r.will_close, c.sock is not None))
    check("errors keep their connection: 404, 403 to a post with a body, 404 to a HEAD, each followed by a page on the same connection",
          [s for s, *_ in seen] == [404, 200, 403, 200, 404, 200] and not any(w for _, w, _ in seen) and all(k for *_, k in seen), seen)
    # a post refused before its body was read (not a file nouPix takes, no JSON): the next request starts clean
    seen = []
    for method, path, body in [('POST', '/media?name=x.exe', b'GET / HTTP/1.1\r\n' * 20000), ('GET', '/', None), ('POST', '/package', b'nonsense'), ('GET', '/', None), ('POST', '/media/clean', b'[1]'), ('GET', '/', None)]:
        c.request(method, path, body=body); r = c.getresponse(); r.read(); seen.append(r.status)
    check("a post refused with its body unread leaves the connection clean for the next request", seen == [400, 200, 400, 200, 400, 200], seen)
    c.request('POST', '/media?name=x.webm', body=b'x', headers={'Origin': 'null'}); r = c.getresponse(); r.read()
    check("a post from a page with no address (another site's frame) is refused", r.status == 403, r.status)
    c.close()
    # the desktop app lets open only the windows it knows by name
    js = ''.join(open(os.path.join(root, f), encoding='utf-8').read() for f in files if f.endswith('.js'))
    main = open(os.path.join(root, 'desktop', 'main.js'), encoding='utf-8').read()
    opened = set(re.findall(r"window\.open\('', '(olm-\w+)'", js)) | ({'olm-cues', 'olm-timeline'} if "'olm-' + k" in js else set())
    known = set(re.findall(r"^  '(olm-[a-z]+)': \{", main, re.M))
    check("every window the page opens is one the desktop app lets open", len(opened) == 6 and opened == known, (sorted(opened), sorted(known)))
finally:
    b.terminate()
print("FAILED:", fails or "none")
