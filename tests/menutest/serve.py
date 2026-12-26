#!/usr/bin/env python3
# Local test server for the menu page: serves the app's assets folder at / and the disc's track 1 at /disc (Range requests),
# on 127.0.0.1 only. Usage: serve.py ASSETS_DIR DISC_BIN PORT
import http.server, os, sys, re
ASSETS, DISC, PORT = sys.argv[1], sys.argv[2], int(sys.argv[3])
HERE = os.path.dirname(os.path.abspath(__file__))
STUB = open(os.path.join(HERE, 'stub.js'), 'rb').read()
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(s, *a, **k): super().__init__(*a, directory=ASSETS, **k)
    def log_message(s, *a): pass
    def do_GET(s):
        if s.path.startswith('/stub.js'):
            s.send_response(200); s.send_header('Content-Type', 'text/javascript'); s.end_headers(); s.wfile.write(STUB); return
        if s.path.startswith('/linkstub.js'):
            s.send_response(200); s.send_header('Content-Type', 'text/javascript'); s.end_headers(); s.wfile.write(open(os.path.join(HERE, 'linkstub.js'), 'rb').read()); return
        if s.path.startswith('/ram/'):
            b = open(os.path.expanduser('~/sotn-work/look/map/ram_%s.bin' % re.sub(r'\W', '', s.path[5:])), 'rb').read()
            s.send_response(200); s.send_header('Content-Length', str(len(b))); s.end_headers(); s.wfile.write(b); return
        if s.path.startswith('/link/index.html'):
            t = open(os.path.join(ASSETS, 'link/index.html'), 'rb').read().replace(b'<head>', b'<head><script src="/linkstub.js"></script>', 1)
            s.send_response(200); s.send_header('Content-Type', 'text/html'); s.send_header('Cache-Control', 'no-store'); s.end_headers(); s.wfile.write(t); return
        if s.path.startswith('/disc'):
            size = os.path.getsize(DISC); m = re.match(r'bytes=(\d+)-(\d+)', s.headers.get('Range', ''))
            if s.path.startswith('/discsize'):
                b = str(size).encode(); s.send_response(200); s.send_header('Content-Length', str(len(b))); s.end_headers(); s.wfile.write(b); return
            a, z = (int(m.group(1)), int(m.group(2))) if m else (0, size - 1)
            with open(DISC, 'rb') as f: f.seek(a); b = f.read(z - a + 1)
            s.send_response(206); s.send_header('Content-Type', 'application/octet-stream'); s.send_header('Content-Length', str(len(b))); s.end_headers(); s.wfile.write(b); return
        if s.path.startswith('/menu/index.html'):
            t = open(os.path.join(ASSETS, 'menu/index.html'), 'rb').read().replace(b'<head>', b'<head><script src="/stub.js"></script>', 1)
            s.send_response(200); s.send_header('Content-Type', 'text/html'); s.end_headers(); s.wfile.write(t); return
        return super().do_GET()
    def end_headers(s):
        s.send_header('Cache-Control', 'no-store'); super().end_headers()
http.server.ThreadingHTTPServer(('127.0.0.1', PORT), H).serve_forever()
