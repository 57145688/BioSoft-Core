"""Lightweight schema and DAG validation; not a physical safety check."""
import argparse
import json
from pathlib import Path
from jsonschema import Draft202012Validator

def validate(data):
    schema = json.loads((Path(__file__).parent / "schema/project.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(data)
    ids = [obj["id"] for obj in data["objects"]]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate object ID")
    edges = {i: set() for i in ids}
    for dep in data["dependencies"]:
        a,b = dep["source"],dep["target"]
        if a not in edges or b not in edges:
            raise ValueError("unknown dependency endpoint")
        edges[a].add(b)
    pending = set(ids)
    while pending:
        ready = {n for n in pending if not any(n in edges[p] for p in pending)}
        if not ready:
            raise ValueError("dependency cycle")
        pending -= ready
    return True

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("project", type=Path)
    args = parser.parse_args()
    validate(json.loads(args.project.read_text(encoding="utf-8")))
    print("PASS: schema and dependency DAG only")
