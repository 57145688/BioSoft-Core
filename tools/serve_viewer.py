"""Local-only read-only viewer. Explicit file allowlist; never serves repository roots."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse
import json
from urllib.parse import urlsplit

CORE = Path(__file__).resolve().parents[1]
ROOT = CORE.parent
BR = ROOT / "BioRobot-Studio" / "examples" / "BR-001" / "outputs"
HB = ROOT / "HumanBio-Studio" / "examples" / "HB-001" / "outputs"

def routes(include_private=False):
    paths = {"/": (CORE / "viewer/index.html", "text/html; charset=utf-8"),
             "/br/flower.glb": (BR / "flower.glb", "model/gltf-binary"),
             "/br/report.json": (BR / "flower.json", "application/json")}
    if include_private:
        for name in ("base", "middle", "surface"):
            paths[f"/hb/{name}.glb"] = (HB / f"{name}.glb", "model/gltf-binary")
        paths["/hb/report.json"] = (HB / "assembly.json", "application/json")
    return paths

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--include-private", action="store_true")
    args = parser.parse_args()
    if args.include_private:
        parser.error('Private models require the offline result_viewer.py and explicitly selected output directory')
    paths = routes(False)
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get("Host") not in (f"127.0.0.1:{args.port}", f"localhost:{args.port}"):
                self.send_error(403)
                return
            path = urlsplit(self.path).path
            if path == "/manifest.json":
                models = [{"id":"BR-001","name":"Flower","parts":[{"url":"/br/flower.glb","color":"#75b5a0"}],"report":"/br/report.json"}]
                if args.include_private:
                    models.append({"id":"HB-001","name":"Layered synthetic coupon","parts":[{"url":f"/hb/{n}.glb","color":c} for n,c in (("base","#bfa487"),("middle","#e3b486"),("surface","#dca0a6"))],"report":"/hb/report.json"})
                data, mime = json.dumps(models).encode(), "application/json"
            elif path in paths:
                file, mime = paths[path]
                if not file.is_file():
                    self.send_error(404, "Generate the model first")
                    return
                data = file.read_bytes()
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)
    print(f"Viewer: http://127.0.0.1:{args.port}/ (private models: {args.include_private})", flush=True)
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()

if __name__ == "__main__":
    main()
