"""NodeGraphQt adapter. BioSoft JSON and typed slots remain authoritative."""
import json,copy
from pathlib import Path
from PySide6 import QtWidgets
from NodeGraphQt import NodeGraph,BaseNode
from biosoft_graph_document import SLOTS,DEFAULTS,validate_graph

def make_canvas(document):
    validate_graph(document,complete=False)
    graph=NodeGraph()
    classes=[]
    for op in SLOTS:
        def init(self,op=op):
            BaseNode.__init__(self)
            self.create_property("operation",op)
            self.create_property("parameters_json",json.dumps(DEFAULTS[op],ensure_ascii=False))
            for slot in SLOTS[op]:self.add_input(slot,multi_input=False)
            self.add_output(op,multi_output=True)
        cls=type("Op_"+op,(BaseNode,),{"__identifier__":"biosoft.design","NODE_NAME":op,"__init__":init})
        classes.append(cls)
    graph.register_nodes(classes)
    nodes={}
    for i,n in enumerate(document["nodes"]):
        node=graph.create_node("biosoft.design.Op_"+n["op"],name=n["id"],pos=[(i%3)*270,(i//3)*180])
        node.set_property("parameters_json",json.dumps(n.get("parameters",{}),ensure_ascii=False))
        nodes[n["id"]]=node
    for n in document["nodes"]:
        for slot,source in n.get("inputs",{}).items():
            nodes[source].output(0).connect_to(nodes[n["id"]].inputs()[slot])
    return graph

def to_document(graph):
    doc={"nodes":[]}
    for n in graph.all_nodes():
        op=n.get_property("operation")
        if op not in SLOTS:raise ValueError("unknown operation")
        inputs={}
        for name,port in n.inputs().items():
            connected=port.connected_ports()
            if len(connected)>1:raise ValueError("multiple sources on "+name)
            if connected:inputs[name]=connected[0].node().name()
        doc["nodes"].append({"id":n.name(),"op":op,"parameters":json.loads(n.get_property("parameters_json")),"inputs":inputs})
    return validate_graph(doc)

class GraphDialog(QtWidgets.QDialog):
    def __init__(self,parent,document,on_run):
        super().__init__(parent);self.setWindowTitle("BioSoft | Typed parametric design");self.resize(1060,680)
        self.graph=make_canvas(document);self.on_run=on_run
        layout=QtWidgets.QVBoxLayout(self);bar=QtWidgets.QHBoxLayout();layout.addLayout(bar)
        kind=QtWidgets.QComboBox();kind.addItems(list(SLOTS));bar.addWidget(kind)
        for label,callback in [("Add node",lambda:self.add(kind.currentText())),("Edit selected parameters",self.edit),("Validate",self.check),("Save JSON",self.save),("Save & calculate",lambda:self.save(run=True))]:
            b=QtWidgets.QPushButton(label);b.clicked.connect(lambda checked=False,fn=callback:fn());bar.addWidget(b)
        layout.addWidget(self.graph.widget)
        layout.addWidget(QtWidgets.QLabel("Connect typed ports, then validate. JSON is the calculation contract; visual positions are not saved."))
    def add(self,op):
        used={n.name() for n in self.graph.all_nodes()};i=1
        while f"{op}_{i}" in used:i+=1
        self.graph.create_node("biosoft.design.Op_"+op,name=f"{op}_{i}")
    def edit(self):
        nodes=self.graph.selected_nodes()
        if len(nodes)!=1:QtWidgets.QMessageBox.information(self,"Parameters","Select exactly one node.");return
        n=nodes[0]
        value,ok=QtWidgets.QInputDialog.getMultiLineText(self,"Parameters",n.name(),json.dumps(json.loads(n.get_property("parameters_json")),indent=2))
        if ok:
            try:
                p=json.loads(value)
                if not isinstance(p,dict):raise ValueError("JSON object required")
                n.set_property("parameters_json",json.dumps(p,allow_nan=False))
            except Exception as e:QtWidgets.QMessageBox.warning(self,"Parameters",str(e))
    def check(self):
        try:to_document(self.graph);QtWidgets.QMessageBox.information(self,"Validation","Typed design graph PASS; physical validity requires execution.")
        except Exception as e:QtWidgets.QMessageBox.warning(self,"Validation",str(e))
    def save(self,run=False):
        try:
            doc=to_document(self.graph)
            name,_=QtWidgets.QFileDialog.getSaveFileName(self,"Save typed graph","","JSON (*.json)")
            if not name:return
            p=Path(name)
            with p.open("x",encoding="utf-8") as f:json.dump(doc,f,indent=2,ensure_ascii=False,allow_nan=False)
            if run:self.on_run(p)
        except Exception as e:QtWidgets.QMessageBox.warning(self,"Graph",str(e))
