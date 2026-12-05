"""Offline local result viewer. Explicit selected output; snapshot, no file browsing."""
import argparse,json,sys
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
CORE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(CORE))
from biosoft_result_index import inventory
THREE=CORE/"viewer"/"node_modules"/"three"
def frontend():
    p=THREE/"package.json"
    if not p.is_file() or json.loads(p.read_text(encoding="utf-8"))["version"]!="0.170.0":
        raise ValueError("Install pinned local Three.js first using Setup_Viewer.ps1")
    html=(CORE/"viewer"/"index.html").read_text(encoding="utf-8")
    html=html.replace("https://cdn.jsdelivr.net/npm/three@0.170.0/","/three/")
    html=html.replace("外部 Three.js CDN 依赖；未本地化前请勿启用私有模型。","本地 Three.js 依赖；不访问 CDN。")
    return html.encode()
def js_asset(path):
    if not path.startswith("/three/"):return None
    rel=path.removeprefix("/three/")
    if not (rel.startswith("build/") or rel.startswith("examples/jsm/")) or not rel.endswith(".js"):return None
    root=THREE.resolve()
    p=(root/rel).resolve()
    if not p.is_relative_to(root) or not p.is_file():return None
    return p.read_bytes(),"text/javascript; charset=utf-8"
def make_handler(port,html,records,assets):
    fixed={"/":(html,"text/html; charset=utf-8"),"/manifest.json":(json.dumps(records).encode(),"application/json"),**assets}
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get("Host")!=f"127.0.0.1:{port}":
                self.send_error(403);return
            path=urlsplit(self.path).path
            pair=fixed.get(path) or js_asset(path)
            if pair is None:self.send_error(404);return
            data,mime=pair
            self.send_response(200)
            self.send_header("Content-Type",mime)
            self.send_header("Content-Length",str(len(data)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src 'self' blob: data:; worker-src 'none'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers();self.wfile.write(data)
    return Handler
def main():
    p=argparse.ArgumentParser();p.add_argument("folder",type=Path);p.add_argument("--port",type=int,default=8767);a=p.parse_args()
    html=frontend();records,assets=inventory(a.folder)
    print(f"Result viewer: http://127.0.0.1:{a.port}/",flush=True)
    ThreadingHTTPServer(("127.0.0.1",a.port),make_handler(a.port,html,records,assets)).serve_forever()
if __name__=="__main__":main()
