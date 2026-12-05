"""Editable graph document with structural and typed-slot validation, no execution."""
import json,re,copy
from biosoft_operations import OPERATIONS
SLOTS={"outline":{},"skeleton":{"outline":"outline"},"body":{"outline":"outline"},"mold":{"outline":"outline"},"material_fit":{},"network_check":{}}
DEFAULTS={"outline":{"points":[[0,0],[60,0],[60,20],[0,20]]},"skeleton":{"pitch_mm":0.5},"body":{"thickness_mm":5},"mold":{"thickness_mm":5,"border_mm":5,"floor_mm":3},"material_fit":{"samples":[[1,0],[1.2,12638.8889],[1.5,26388.8889]]},"network_check":{"network":{"nodes":[],"connections":[]}}}
SLOTS.update({"implicit":{},"implicit_mesh":{"field":"implicit"}})
DEFAULTS.update({"implicit":{"spec":{"op":"sphere","center":[0,0,0],"radius":10}},"implicit_mesh":{"lower_mm":[-12,-12,-12],"upper_mm":[12,12,12],"pitch_mm":1}})
def validate_graph(doc,complete=True):
    nodes=doc["nodes"]
    if not isinstance(nodes,list) or not 1<=len(nodes)<=100:raise ValueError("1–100 nodes required")
    ids={}
    for n in nodes:
        k=n["id"]; op=n["op"]
        if not isinstance(k,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}",k) or k.lower() in ids:
            raise ValueError("invalid or duplicate ID")
        if op not in OPERATIONS or op not in SLOTS:raise ValueError("unknown operation")
        if not isinstance(n.get("parameters",{}),dict) or not isinstance(n.get("inputs",{}),dict):raise ValueError("invalid node fields")
        ids[k.lower()]=k
    by={n["id"]:n for n in nodes}
    for k,n in by.items():
        slots=SLOTS[n["op"]]; inputs=n.get("inputs",{})
        if not set(inputs)<=set(slots) or (complete and set(inputs)!=set(slots)):raise ValueError("missing or unexpected inputs: "+k)
        for slot,src in inputs.items():
            if src not in by or src==k or by[src]["op"]!=slots[slot]:raise ValueError("incompatible connection: "+k)
    remaining=set(by);done=set()
    while remaining:
        ready={k for k in remaining if set(by[k].get("inputs",{}).values())<=done}
        if not ready:raise ValueError("dependency cycle")
        done|=ready;remaining-=ready
    json.dumps(doc,allow_nan=False)
    return doc

def new_node(doc,op):
    if op not in SLOTS:raise ValueError("unknown operation")
    used={n["id"].lower() for n in doc["nodes"]}
    i=1
    while f"{op}_{i}".lower() in used:i+=1
    n={"id":f"{op}_{i}","op":op,"inputs":{},"parameters":copy.deepcopy(DEFAULTS[op])}
    doc["nodes"].append(n)
    return n

def connect(doc,target,slot,source):
    candidate=copy.deepcopy(doc)
    n=next(n for n in candidate["nodes"] if n["id"]==target)
    n.setdefault("inputs",{})[slot]=source
    validate_graph(candidate,complete=False)
    doc.clear();doc.update(candidate)
