"""Read verified SfePy benchmark frames. Native units only; no solver claim."""
import hashlib,json,re
from pathlib import Path

class BenchmarkSeries:
    def __init__(self,report):
        p=Path(report).resolve(strict=True)
        if p.name!="report.json" or p.stat().st_size>200000:raise ValueError("expected bounded benchmark report.json")
        self.root=p.parent
        self.report=json.loads(p.read_text(encoding="utf-8"))
        r=self.report
        if r.get("status")!="OUTPUT_SANITY_PASS" or r.get("solver")!="2026.3" or r.get("frames")!=11:raise ValueError("unsupported benchmark report")
        self.records=r["frame_records"]
        if len(self.records)!=11 or len({x["file"] for x in self.records})!=11:raise ValueError("frame list mismatch")
        for entry in self.records:
            if not re.fullmatch(r"hyperelastic[.A-Za-z0-9_-]*\.vtk",entry["file"]):raise ValueError("unexpected frame path")
            if not 0<entry["size_bytes"]<=50_000_000 or not 0<entry["nodes"]<=100000:raise ValueError("frame size limit")
    def load(self,index):
        import meshio,numpy as np
        if type(index) is not int or not 0<=index<len(self.records):raise ValueError("invalid frame")
        e=self.records[index];p=self.root/e["file"]
        if p.is_symlink() or not p.is_file() or p.stat().st_size!=e["size_bytes"]:raise ValueError("frame file mismatch")
        if hashlib.sha256(p.read_bytes()).hexdigest()!=e["sha256"]:raise ValueError("frame checksum mismatch")
        m=meshio.read(p)
        u=m.point_data.get("u")
        if len(m.points)!=e["nodes"] or u is None or u.shape!=m.points.shape or not np.all(np.isfinite(m.points)) or not np.all(np.isfinite(u)):raise ValueError("invalid frame field")
        maximum=float(np.linalg.norm(u,axis=1).max())
        if not np.isclose(maximum,e["max_displacement_native"],rtol=1e-9,atol=1e-12):raise ValueError("frame displacement mismatch")
        if not m.cells or sum(len(c.data) for c in m.cells)>400000:raise ValueError("invalid cell count")
        return m
