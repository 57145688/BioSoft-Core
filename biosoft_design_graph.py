"""Deterministic, in-memory design DAG executor with explicit operation registry."""
import hashlib
import json

def evaluate(nodes, operations, cache=None):
    cache = {} if cache is None else cache
    by_id = {}
    for n in nodes:
        key=n["id"]
        if key in by_id or not isinstance(key,str) or not key:
            raise ValueError("invalid or duplicate node")
        if n["op"] not in operations:
            raise ValueError("unknown operation: "+n["op"])
        by_id[key]=n
    values={}
    fingerprints={}
    pending=set(by_id)
    while pending:
        ready=[]
        for key in sorted(pending):
            deps=by_id[key].get("inputs",{})
            if any(v not in by_id for v in deps.values()):
                raise ValueError("unknown input")
            if all(v in values for v in deps.values()):
                ready.append(key)
        if not ready:
            raise ValueError("design graph cycle")
        for key in ready:
            node=by_id[key]
            deps=node.get("inputs",{})
            params=node.get("parameters",{})
            op,revision=operations[node["op"]]
            payload={"op":node["op"],"revision":revision,"parameters":params,
                     "dependencies":{k:fingerprints[v] for k,v in deps.items()}}
            digest=hashlib.sha256(json.dumps(payload,sort_keys=True,allow_nan=False).encode()).hexdigest()
            if digest not in cache:
                cache[digest]=op(params,{k:values[v] for k,v in deps.items()})
            values[key]=cache[digest]
            fingerprints[key]=digest
            pending.remove(key)
    return values,fingerprints
