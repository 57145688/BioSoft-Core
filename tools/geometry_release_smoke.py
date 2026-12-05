"""Full Core CAD pipeline smoke; synthetic public demo only."""
import hashlib,json,math,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from build123d import import_step
import trimesh
from biosoft_result_index import inventory

def main():
    with tempfile.TemporaryDirectory() as d:
        out=Path(d)/"run"
        subprocess.run([sys.executable,str(ROOT/"tools/design_cli.py"),str(ROOT/"examples/design_graph_demo.json"),"--output",str(out)],cwd=ROOT,check=True,timeout=120)
        manifest=json.loads((out/"manifest.json").read_text(encoding="utf-8"))
        assert manifest["status"]=="generated"
        expected={"body/body":8500,"tooling/tray":22300,"tooling/cover":11550}
        for rel,vol in expected.items():
            p=out/rel
            report=json.loads(p.with_suffix(".json").read_text(encoding="utf-8"))
            assert report["status"]=="PASS"
            shape=import_step(str(p.with_suffix(".step")))
            assert math.isclose(float(shape.volume),vol,rel_tol=1e-6), (rel,shape.volume,vol)
            assert len(shape.solids())==1
            mesh=trimesh.load(str(p.with_suffix(".glb")),force="mesh")
            assert mesh.is_watertight
            assert math.isclose(float(mesh.volume)*1e9,vol,rel_tol=.05)
            for name,item in report["artifacts"].items():
                raw=(p.parent/name).read_bytes()
                assert len(raw)==item["size_bytes"] and hashlib.sha256(raw).hexdigest()==item["sha256"]
            print("CAD REIMPORT PASS",rel,vol)
        models,routes=inventory(out)
        assert len(models)==3
        axis=json.loads((out/"axis/result.json").read_text(encoding="utf-8"))
        assert axis["nodes"] and axis["edges"]
        print("CORE GEOMETRY RELEASE SMOKE PASS")
if __name__=="__main__":main()
