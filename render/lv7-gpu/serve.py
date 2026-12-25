"""Tiny web page for the render machine (port 8000): progress, results to download, and one upload box for the media zip.
python3 serve.py OUTDIR UPLOAD_PATH"""
import http.server, os, sys, html

OUT, UP = sys.argv[1], sys.argv[2]


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=OUT, **k)

    def do_GET(self):
        if self.path not in ('/', '/index.html'): return super().do_GET()
        st = open(os.path.join(OUT, 'status.txt')).read() if os.path.exists(os.path.join(OUT, 'status.txt')) else ''
        files = ''.join(f'<li><a href="{html.escape(f)}">{html.escape(f)}</a> ({os.path.getsize(os.path.join(OUT, f)) // 1_000_000} MB)</li>'
                        for f in sorted(os.listdir(OUT)) if f != 'status.txt')
        need = '' if os.path.exists(UP) else '''<h2>Upload lv7-media.zip</h2><input type=file id=f> <button onclick="go()">Upload</button> <span id=s></span>
<script>function go(){const f=document.getElementById('f').files[0];if(!f)return;document.getElementById('s').textContent='uploading...';
fetch('/upload',{method:'PUT',body:f}).then(r=>r.text()).then(t=>{document.getElementById('s').textContent=t;setTimeout(()=>location.reload(),1500)})}</script>'''
        ref = '' if need else '<meta http-equiv=refresh content=60>'     # no auto-reload while an upload may be running
        body = f'<html><head>{ref}<title>LV7 render</title></head><body style="font-family:sans-serif">' \
               f'{need}<h2>Progress</h2><pre>{html.escape(st)}</pre><h2>Files</h2><ul>{files}</ul></body></html>'
        b = body.encode(); self.send_response(200); self.send_header('Content-Type', 'text/html'); self.send_header('Content-Length', str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def do_PUT(self):
        if self.path != '/upload' or os.path.exists(UP): self.send_error(403); return
        n = int(self.headers.get('Content-Length', 0)); left = n
        with open(UP + '.part', 'wb') as f:
            while left > 0:
                chunk = self.rfile.read(min(1 << 20, left))
                if not chunk: break
                f.write(chunk); left -= len(chunk)
        if left: self.send_error(400, 'upload incomplete'); return
        os.replace(UP + '.part', UP); b = b'uploaded, thank you'
        self.send_response(200); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

    def log_message(self, *a): pass


http.server.ThreadingHTTPServer(('0.0.0.0', 8000), H).serve_forever()
