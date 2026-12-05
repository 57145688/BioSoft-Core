"""Read-only dependency preflight. No automatic installation or network access."""
import importlib
import importlib.metadata
import json
import sys

REQUIRED={"jsonschema":"jsonschema","build123d":"build123d","trimesh":"trimesh","numpy":"numpy","shapely":"shapely","skimage":"scikit-image","ezdxf":"ezdxf"}

def check():
    results={}
    for module,distribution in REQUIRED.items():
        try:
            importlib.import_module(module)
            results[module]={"status":"PASS","version":importlib.metadata.version(distribution)}
        except Exception as exc:
            results[module]={"status":"FAIL","error":str(exc)}
    ok=sys.version_info[:2]==(3,12) and all(v["status"]=="PASS" for v in results.values())
    return {"status":"PASS" if ok else "FAIL","python":sys.version.split()[0],"modules":results}

if __name__=="__main__":
    report=check()
    print(json.dumps(report,indent=2))
    sys.exit(0 if report["status"]=="PASS" else 1)
