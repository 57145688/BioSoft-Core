"""Strict extraction of named inline FEBio data records; mm displacements and Pa element stress."""
import math,re
from biosoft_febio import compare_displacements
from biosoft_fe_problem import traction_problem

def _read_final_records(log_text,name,width,count,expected_time):
    if type(count) is not int or not 1<=count<=100000 or not math.isfinite(expected_time):
        raise ValueError("invalid expected result dimensions")
    if len(log_text)>20_000_000:raise ValueError("log exceeds review limit")
    lines=log_text.splitlines()
    records=[]
    for i,line in enumerate(lines):
        if not re.fullmatch(r"\s*Data Record #\s*\d+\s*",line):continue
        # FEBio 4.13 prints an equals-sign separator immediately after the record title.
        header=i+1
        if header<len(lines) and re.fullmatch(r"\s*={3,}\s*",lines[header]):header+=1
        if header+2>=len(lines):continue
        step=re.fullmatch(r"\s*Step\s*=\s*(\d+)\s*",lines[header])
        time=re.fullmatch(r"\s*Time\s*=\s*(\S+)\s*",lines[header+1])
        data=re.fullmatch(r"\s*Data\s*=\s*(.*?)\s*",lines[header+2])
        if not data or data[1].strip('"')!=name:continue
        if not step or not time:raise ValueError("invalid "+name+" record header")
        t=float(time[1])
        if not math.isfinite(t):raise ValueError("invalid time")
        rows={}
        start=header+3
        for row in lines[start:start+count]:
            fields=row.strip().split(",")
            if len(fields)!=width+1:raise ValueError("invalid "+name+" row")
            k=int(fields[0]);v=[float(x) for x in fields[1:]]
            if not 1<=k<=count or k in rows or not all(math.isfinite(x) for x in v):raise ValueError("invalid or duplicate "+name+" entry")
            rows[k]=v
        if len(rows)!=count:raise ValueError("incomplete "+name+" record")
        following=start+count
        if following<len(lines) and re.match(r"\s*\d+\s*,",lines[following]):
            raise ValueError("unexpected extra "+name+" row")
        records.append((int(step[1]),t,[rows[k] for k in range(1,count+1)]))
    if not records:raise ValueError("no named "+name+" record")
    if any(b[0]<=a[0] or b[1]<=a[1] for a,b in zip(records,records[1:])):raise ValueError("nonmonotonic records")
    step,t,v=records[-1]
    if not math.isclose(t,expected_time,rel_tol=0,abs_tol=1e-8):raise ValueError("final time not reached")
    return {"step":step,"time":t,"rows":v}

def has_record(log_text,name):
    for line in log_text.splitlines():
        data=re.fullmatch(r"\s*Data\s*=\s*(.*?)\s*",line)
        if data and data[1].strip('"')==name:return True
    return False

def read_final_displacements(log_text,node_count,expected_time=1.0):
    r=_read_final_records(log_text,"biosoft_displacement",3,node_count,expected_time)
    return {"step":r["step"],"time":r["time"],"displacements_mm":r["rows"]}

def read_final_element_stress(log_text,element_count,expected_time=1.0):
    r=_read_final_records(log_text,"biosoft_stress",6,element_count,expected_time)
    # FEBio output convention: material "E" is in MPa, so logfile element_data
    # stress components (sx;sy;sz;sxy;syz;sxz) come out in MPa (N/mm^2).
    # Multiply to produce Pa for consistent SI comparison.
    return {"step":r["step"],"time":r["time"],
            "element_stress_pa":[[x*1e6 for x in row] for row in r["rows"]],
            "scope":"FEBio logfile element stress converted from MPa to Pa"}

def review_log(problem,log_text):
    if problem!=traction_problem(problem["mesh"],problem["material"],problem["traction_pa"]):raise ValueError("modified problem")
    # Require explicit normal termination, not an arbitrary substring.
    if not any(re.fullmatch(r"\s*N\s*O\s*R\s*M\s*A\s*L\s+T\s*E\s*R\s*M\s*I\s*N\s*A\s*T\s*I\s*O\s*N\s*",line,re.I) for line in log_text.splitlines()):
        raise ValueError("normal termination not found")
    result=read_final_displacements(log_text,len(problem["mesh"]["nodes_mm"]))
    return {**result,"comparison":compare_displacements(problem,result["displacements_mm"]),
            "scope":"named final nodal displacement comparison; not stress or general solver certification"}
