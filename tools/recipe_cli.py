"""Export research recipe and BOM from a local JSON input."""
import argparse,csv,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from biosoft_recipe import recipe,dual_recipe,process_plan,catalog

def main():
    p=argparse.ArgumentParser()
    p.add_argument("input",type=Path)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if a.input.stat().st_size>100000:raise ValueError("recipe input too large")
    d=json.loads(a.input.read_text(encoding="utf-8"))
    mode=d.pop("mode")
    if mode=="single":
        result=recipe(**d)
        g=result["grade"];c=result["components_g"]
        bom=[{"grade":g["id"],"A_g":c["A"],"B_g":c["B"],"purchase_search":g["procurement_search"]}]
        if c["Slacker"]:
            bom.append({"grade":"Slacker","A_g":0,"B_g":0,"additive_g":c["Slacker"],"purchase_search":result["additive_search"]})
    elif mode=="dual":
        result=dual_recipe(**d);bom=result["bom"]
    else:raise ValueError("unknown recipe mode")
    a.output.mkdir(parents=True,exist_ok=False)
    (a.output/"recipe.json").write_text(json.dumps(result,indent=2,allow_nan=False),encoding="utf-8")
    with (a.output/"bom.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["grade","A_g","B_g","additive_g","purchase_search"])
        w.writeheader();w.writerows(bom)
    (a.output/"process_card.txt").write_text("RESEARCH ONLY - no manufacturing or human-contact approval\n"+"\n".join(f"{i}. {s}" for i,s in enumerate(process_plan(),1)),encoding="utf-8")
    print("RECIPE GENERATED")
if __name__=="__main__":main()
