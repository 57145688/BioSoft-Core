# Rhino / Grasshopper-inspired professional workbench
Reuse upstream packages, not proprietary Rhino or Grasshopper source. Keep OCCT/build123d as the authoritative BRep kernel, Gmsh/scikit-fem as existing FE chain, and the Core typed graph as authoritative design semantics.
- https://github.com/mcneel/rhino3dm : 3DM exchange through openNURBS; triangle mesh exchange is not exact BRep conversion.
- https://github.com/compas-dev/compas : candidate for fabrication/geometry adapters; not integrated yet.
- https://github.com/pyvista/pyvista and https://github.com/pyvista/pyvistaqt : Qt/VTK display, mesh and field postprocessing.
- https://github.com/jchanvfx/NodeGraphQt : candidate visual graph layer; the existing typed graph validation/execution must remain authoritative.
- PySide6: Qt desktop binding, review LGPL/commercial obligations before distribution. Review all transitive licenses and Gmsh distribution obligations before packaging proprietary applications.
Pinned optional dependency manifest is a candidate, not a complete dependency lock. Use actual versions/CI evidence to approve. Keep legacy Tk applications working. No upload of HumanBio private assets to public workflows. No Rhino license bypass or proprietary binary reverse engineering.
