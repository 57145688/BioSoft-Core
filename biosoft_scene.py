"""Transactional graph-backed workbench document; UI-neutral, offline."""
import copy,json,math,re
from biosoft_graph_document import validate_graph
from biosoft_design_graph import evaluate
from biosoft_operations import OPERATIONS

def _id(s):
    return isinstance(s,str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}",s) is not None

def validate_scene(s):
    if set(s)!={"schema","graph","layers","objects"} or s["schema"]!="biosoft.scene/1":raise ValueError("unsupported scene")
    validate_graph(s["graph"])
    ids={n["id"] for n in s["graph"]["nodes"]}
    if set(s["objects"])!=ids or not 1<=len(s["layers"])<=100:raise ValueError("invalid object/layer set")
    for name,layer in s["layers"].items():
        if not _id(name) or set(layer)!={"visible","locked"} or not all(type(v) is bool for v in layer.values()):raise ValueError("invalid layer")
    for obj in s["objects"].values():
        if set(obj)!={"layer"} or obj["layer"] not in s["layers"]:raise ValueError("unknown object layer")
    json.dumps(s,allow_nan=False)
    return s

class Scene:
    def __init__(self,graph=None,document=None):
        if (graph is None)==(document is None):raise ValueError("provide exactly one input")
        if document is None:
            document={"schema":"biosoft.scene/1","graph":graph,"layers":{"Default":{"visible":True,"locked":False}},
                      "objects":{n["id"]:{"layer":"Default"} for n in graph["nodes"]}}
        self._doc=validate_scene(copy.deepcopy(document))
        self._undo=[];self._redo=[];self.selection=None
        self._values={};self._hashes={}
        self.stale=set(self._doc["objects"])
    def snapshot(self):return copy.deepcopy(self._doc)
    def results(self):return copy.deepcopy(self._values)
    def _layer(self,key,doc=None):
        d=self._doc if doc is None else doc
        return d["layers"][d["objects"][key]["layer"]]
    def select(self,key):
        if key is not None and not self._layer(key)["visible"]:raise ValueError("hidden object")
        self.selection=key
    def visible(self,key):return self._layer(key)["visible"]
    def _refresh_selection(self):
        if self.selection is not None and (self.selection not in self._doc["objects"] or not self.visible(self.selection)):self.selection=None
    def _invalidate(self,old,new):
        a={n["id"]:n for n in old["graph"]["nodes"]};b={n["id"]:n for n in new["graph"]["nodes"]}
        dirty={k for k in b if a.get(k)!=b[k]}
        while True:
            more={k for k,n in b.items() if set(n.get("inputs",{}).values())&dirty}
            if more<=dirty:break
            dirty|=more
        removed=set(a)-set(b)
        self.stale=(self.stale|dirty)-removed
        for k in dirty|removed:self._values.pop(k,None);self._hashes.pop(k,None)
    def _commit(self,d):
        validate_scene(d)
        if d==self._doc:return False
        self._undo.append(self._doc);self._undo=self._undo[-20:];self._redo.clear()
        self._invalidate(self._doc,d);self._doc=d;self._refresh_selection()
        return True
    def apply(self,command):
        """Structured commands, one atomic transaction; no eval or arbitrary code."""
        op=command["op"]
        if op=="select":self.select(command["id"]);return
        if op=="undo":return self.undo()
        if op=="redo":return self.redo()
        d=self.snapshot()
        if op=="layer_add":
            name=command["name"]
            if name in d["layers"]:raise ValueError("existing layer")
            d["layers"][name]={"visible":True,"locked":False}
        elif op=="layer_state":
            layer=d["layers"][command["name"]]
            if command["property"] not in ("visible","locked"):raise ValueError("unknown layer property")
            layer[command["property"]]=command["value"]
        elif op=="node_add":
            node=copy.deepcopy(command["node"])
            key=node["id"];layer=command.get("layer","Default")
            if key in d["objects"] or d["layers"][layer]["locked"]:raise ValueError("duplicate node or locked layer")
            d["graph"]["nodes"].append(node)
            d["objects"][key]={"layer":layer}
        elif op=="node_remove":
            key=command["id"]
            if self._layer(key)["locked"]:raise ValueError("object layer locked")
            if any(key in n.get("inputs",{}).values() for n in d["graph"]["nodes"]):raise ValueError("node has dependents")
            d["graph"]["nodes"]=[n for n in d["graph"]["nodes"] if n["id"]!=key]
            del d["objects"][key]
        elif op=="node_connect":
            key=command["id"]
            if self._layer(key)["locked"]:raise ValueError("object layer locked")
            node=next(n for n in d["graph"]["nodes"] if n["id"]==key)
            node.setdefault("inputs",{})[command["slot"]]=command["source"]
        elif op in ("assign_layer","set_parameter"):
            key=command["id"]
            if self._layer(key)["locked"]:raise ValueError("object layer locked")
            if op=="assign_layer":
                target=command["layer"]
                if d["layers"][target]["locked"]:raise ValueError("target layer locked")
                d["objects"][key]["layer"]=target
            else:
                node=next(n for n in d["graph"]["nodes"] if n["id"]==key)
                name=command["name"]
                if name not in node.get("parameters",{}):raise ValueError("unknown parameter")
                node["parameters"][name]=copy.deepcopy(command["value"])
        else:raise ValueError("unknown command")
        return self._commit(d)
    def undo(self):
        if not self._undo:return False
        d=self._undo.pop();self._redo.append(self._doc)
        self._invalidate(self._doc,d);self._doc=d;self._refresh_selection();return True
    def redo(self):
        if not self._redo:return False
        d=self._redo.pop();self._undo.append(self._doc)
        self._invalidate(self._doc,d);self._doc=d;self._refresh_selection();return True
    def calculate(self,allowed_ops=None):
        graph=self.snapshot()["graph"]
        validate_graph(graph)
        if allowed_ops is not None and any(n["op"] not in allowed_ops for n in graph["nodes"]):
            raise ValueError("operation outside this workbench preview")
        # Graph validation is structural; physical parameter validation happens here.
        # Reuse only currently valid results; discard candidate cache on failure.
        cache={digest:self._values[k] for k,digest in self._hashes.items() if k not in self.stale}
        v,h=evaluate(graph["nodes"],OPERATIONS,cache=cache)
        self._values=v;self._hashes=h;self.stale.clear()
        return dict(h)
