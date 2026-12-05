"""Headed smoke test for a clean synthetic workspace. Does not run CAD."""
import tkinter as tk
import tempfile
from pathlib import Path
from studio import Studio,CORE
from node_editor import NodeEditor
from material_lab import MaterialLab

def main():
    with tempfile.TemporaryDirectory() as d:
        root=tk.Tk()
        try:
            ui=Studio(root)
            root.update_idletasks();root.update()
            assert len(ui.tabs.tabs())==4
            assert root.cget("menu")
            assert ui.snapshot()["thickness"]==5
            ed=NodeEditor(root,CORE/"examples/design_graph_demo.json",lambda p:None)
            ed.kind.set("outline");ed.add()
            assert ed.selected
            ed.kind.set("body");ed.add()
            from biosoft_graph_document import connect,validate_graph
            connect(ed.doc,ed.selected,"outline","outline")
            validate_graph(ed.doc)
            root.update_idletasks();ed.destroy()
            lab=MaterialLab(root);root.update_idletasks()
            assert lab.result and abs(lab.result["results"][-1]["reaction_n"]-4.375)<1e-9
            lab.destroy()
            print("GUI SMOKE PASS: Studio, menus, tabs, node canvas and typed connection")
        finally:root.destroy()
if __name__=="__main__":main()
