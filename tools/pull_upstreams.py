"""Read-only research checkout, pinned exact commits. Never runs upstream code."""
import argparse,json,re,subprocess
from pathlib import Path
CORE=Path(__file__).resolve().parents[1]
def run(args,cwd):
    return subprocess.check_output(["git",*args],cwd=cwd,text=True,stderr=subprocess.STDOUT,timeout=180).strip()
def main():
    p=argparse.ArgumentParser();p.add_argument("--destination",required=True,type=Path);a=p.parse_args()
    target=a.destination.resolve();target.mkdir(parents=True,exist_ok=True)
    lock=json.loads((CORE/"research/upstreams.lock.json").read_text())
    for r in lock["repositories"]:
        name,repo,sha=r["name"],r["repository"],r["commit"]
        if not re.fullmatch(r"[A-Za-z0-9_.-]+",name) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",repo) or not re.fullmatch(r"[0-9a-f]{40}",sha):raise ValueError("invalid lock entry")
        dest=target/name
        if dest.exists():
            if dest.is_symlink() or not dest.is_dir():raise ValueError("invalid existing checkout")
            if run(["rev-parse","HEAD"],dest)!=sha or run(["status","--porcelain"],dest):raise ValueError("existing checkout differs; refusing overwrite")
        else:
            dest.mkdir()
            run(["init","--quiet"],dest)
            run(["-c","protocol.file.allow=never","fetch","--depth=1","--no-tags","https://github.com/"+repo+".git",sha],dest)
            run(["-c","core.hooksPath=/dev/null","checkout","--detach","FETCH_HEAD"],dest)
        actual=run(["rev-parse","HEAD"],dest)
        if actual!=sha:raise ValueError("checkout hash mismatch")
        print("UPSTREAM PINNED",repo,actual,flush=True)
    print("UPSTREAM SOURCE CHECKOUT PASS",len(lock["repositories"]),flush=True)
if __name__=="__main__":main()
