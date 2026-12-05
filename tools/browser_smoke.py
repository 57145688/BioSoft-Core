"""Headless Chromium real WebGL smoke using a tiny synthetic triangle GLB."""
import hashlib,json,struct,subprocess,sys,tempfile,time,urllib.request
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
def fixture(folder):
    binary=struct.pack("<9f",0,0,0,.05,0,0,0,.05,0)
    obj={"asset":{"version":"2.0"},"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"mesh":0}],
         "meshes":[{"primitives":[{"attributes":{"POSITION":0},"mode":4,"material":0}]}],
         "materials":[{"doubleSided":True}],
         "buffers":[{"byteLength":len(binary)}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":len(binary),"target":34962}],
         "accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[.05,.05,0]}]}
    raw=json.dumps(obj,separators=(",",":")).encode();raw+=b" "*((-len(raw))%4)
    glb=struct.pack("<4sII",b"glTF",2,12+8+len(raw)+8+len(binary))+struct.pack("<I4s",len(raw),b"JSON")+raw+struct.pack("<I4s",len(binary),b"BIN\0")+binary
    (folder/"demo.glb").write_bytes(glb)
    (folder/"demo.json").write_text(json.dumps({"status":"PASS","glb_units":"m","scope":"synthetic browser fixture, no CAD validation","artifacts":{"demo.glb":{"size_bytes":len(glb),"sha256":hashlib.sha256(glb).hexdigest()}}}),encoding="utf-8")
def main():
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d);fixture(folder);url="http://127.0.0.1:8767/"
        proc=subprocess.Popen([sys.executable,str(ROOT/"tools/result_viewer.py"),str(folder)],cwd=ROOT)
        try:
            for _ in range(50):
                if proc.poll() is not None:raise RuntimeError("viewer exited")
                try:
                    with urllib.request.urlopen(url+"manifest.json",timeout=1):break
                except OSError:time.sleep(.2)
            else:raise RuntimeError("viewer startup timeout")
            with sync_playwright() as p:
                browser=p.chromium.launch(args=["--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"])
                page=browser.new_page(viewport={"width":1440,"height":900},accept_downloads=True)
                errors=[];remote=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                def route(r):
                    if urlsplit(r.request.url).hostname!="127.0.0.1":
                        remote.append(r.request.url);r.abort()
                    else:r.continue_()
                page.route("**/*",route)
                page.goto(url);expect(page.locator("#status")).to_have_text("R001 · demo.glb",timeout=30000)
                expect(page.locator("#report")).to_contain_text("PASS")
                expect(page.locator("#stage canvas")).to_be_visible()
                page.locator("#wire").click();page.locator("#top").click();page.locator("#iso").click()
                page.locator("#layers input").uncheck();page.locator("#layers input").check()
                page.locator("nav details").first.locator("summary").click()
                with page.expect_download() as dl:page.locator("#saveReport").click()
                assert dl.value.suggested_filename=="R001-report.json"
                out=ROOT/"browser-artifacts";out.mkdir(exist_ok=True);page.screenshot(path=str(out/"viewer.png"))
                assert not errors,errors
                assert not remote,remote
                browser.close()
            print("BROWSER WEBGL SMOKE PASS")
        finally:
            proc.terminate();proc.wait(timeout=5)
if __name__=="__main__":main()
