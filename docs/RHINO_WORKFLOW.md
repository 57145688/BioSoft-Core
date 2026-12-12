# Rhino / Grasshopper-inspired professional workbench
Reuse upstream packages, not proprietary Rhino or Grasshopper source. Keep OCCT/build123d as the authoritative BRep kernel, Gmsh/scikit-fem as existing FE chain, and the Core typed graph as authoritative design semantics.
- https://github.com/mcneel/rhino3dm : 3DM exchange through openNURBS; triangle mesh exchange is not exact BRep conversion.
- https://github.com/compas-dev/compas : candidate for fabrication/geometry adapters; not integrated yet.
- https://github.com/pyvista/pyvista and https://github.com/pyvista/pyvistaqt : Qt/VTK display, mesh and field postprocessing.
- https://github.com/jchanvfx/NodeGraphQt : candidate visual graph layer; the existing typed graph validation/execution must remain authoritative.
- PySide6: Qt desktop binding, review LGPL/commercial obligations before distribution. Review all transitive licenses and Gmsh distribution obligations before packaging proprietary applications.
Pinned optional dependency manifest is a candidate, not a complete dependency lock. Use actual versions/CI evidence to approve. Keep legacy Tk applications working. No upload of HumanBio private assets to public workflows. No Rhino license bypass or proprietary binary reverse engineering.

## Workbench integration checkpoint
The existing Qt/VTK dependencies installed successfully in run 47487811963 but XCB platform initialization failed before UI tests. The updated CI installs additional documented X11/XCB dependencies and records ldd/plugin diagnostics. Do not label Qt viewport verified before the new test passes.
NodeGraphQt is now a real adapter over the existing typed design graph: import BioSoft JSON, create or connect registered nodes, edit JSON parameters, validate and export the authoritative document; calculation uses the existing design_cli.py in a new output folder. The UI does not execute arbitrary node scripts or use NodeGraphQt's native session format as engineering authority. Canvas position persistence and professional domain-specific operations are still open. The new smoke changes the demo extrusion thickness from 5 to 6 mm and asserts a BRep volume of 10,200 mm³ after actual computation.
Direct reuse policy: prefer pinned upstream packages and public APIs; do not fork without a concrete patch requirement. Keep upstream attribution and review dependency licenses before distribution. Keep the Qt environment separate from the verified legacy environment.

## Tk workbench CAD menu integration (2026-12-06)
The legacy Tk workbench now wires Rhino-style File / Solid / Transform / Analyze entries to build123d/OCCT through `biosoft_cad_toolkit.py`: STEP import, box / cylinder / sphere / cone, union / difference / intersection, move / rotate, volume / area / centroid, and STEP / STL / GLB export. CAD solids render as tessellated wireframe previews in the existing four projections with a distinct colour and a Tools toggle. This is interactive CAD only: no FEA qualification, no mold release, and imported STEP units are assumed to be millimetres. Local verification: 155 lightweight tests OK; Tk smoke creates a 40x20x10 mm box and displays 24 preview points. PySide6/VTK migration remains a separate phase.

## Menu scheme decision: Rhino backbone plus domain menus (2026-12-06)
`docs/UI_WORKBENCH_REQUIREMENTS.md` requires File / Edit / View / Curve / Surface / Solid / Mesh / Implicit / Assembly / Material / Simulation / Fabrication / Tools / Help. The first Rhino 8 reorganisation dropped the domain menus; that was a regression. The Tk workbench now keeps the Rhino-style CAD backbone and restores first-class 隐式 / 装配 / 材料 / 仿真 / 制造 menus plus 软体专属. Real entries: outline/skeleton, material lab, recipe lab, STEP small-displacement FEA, mold tray and flat cover, demold screen, pneumatic pressure response, results folder. "制造放行" stays disabled. GUI smoke now asserts these menus exist (33 checks PASS).

The attached Grasshopper workflow is now covered by a first fixed BRep chain, not a general component library: `brep_source` (box / cylinder / outline plate) → `brep_offset` (3D offset) → `brep_boundary` (largest planar face) → `brep_extrude`. It is registered in the typed DAG (`SLOTS` / `OPERATIONS`), offered as a node-editor template, and runnable as a guided workbench command with four-view preview and STEP / STL / GLB bake. `tools/design_cli.py` exports every BRep node. Still missing: arbitrary BRep-typed ports, multi-branch / data-tree evaluation, a general component library, and live preview inside the node canvas.

## Feature inventory wired into menus (2026-12-06)
| Area | Existing implementation | Menu entry | Honest scope |
|---|---|---|---|
| Procurement catalog | `biosoft_recipe.catalog()`: 6 Smooth-On grades with shore, density, pot life, cure, tensile, modulus, elongation, tear, manufacturer URL, Taobao search | 材料 → 材料目录 / 采购搜索 | `procurement_verified=False`; links are search/source links, not validated listings |
| Product spec cross-check | `biosoft_procurement.verify_product()` compares user-entered listing metadata with the catalog (observed manufacturer and full variant required, Shore scale/value exact, density within 5%; missing fields hold) | 材料 → 商品参数核对 | Listing metadata only; no scraping, supplier audit, order or release |
| Simulation | Internal laminate FEA, FEBio 4.13 displacement+stress benchmark, SOFA evidence, STEP small-displacement FEA, SfePy nonlinear benchmark, demold screen | 仿真 → calculate / laminate / STEP FEA / SfePy / status / results | FEBio stress gate PASS; reactions and interface models still HOLD; SfePy needs the separate `.venv-sfepy` |
| Soft-robot SOFA | Hollow BRep → gmsh Tet4 → `scene.json` + `run_sofa.py` (pressure cavity, fixed base) | 仿真 → SOFA 软体气腔 | `SCENE_GENERATED`; SOFA runtime not verified in this environment |
| MCP | `tools/biosoft_mcp.py` (computation), `tools/biosoft_agent_mcp.py` (design proposals), `tools/biosoft_fea_mcp.py` (CAE), smoke scripts | AI / MCP → help / three smokes / proposal review / workspace | MCP only proposes; local human approval with SHA-256 is required and cannot be self-approved |
| Upstream projects | `research/upstreams.lock.json`: geomdl, meshio, freecad-mcp, cadpilot, rhinomcp, rhino-gh-mcp, sfepy, sofa, softrobots, febio | 帮助 → 开源组件与流程 | Pinned research snapshots; geomdl/meshio/sfepy have runnable commands, the rest are reference-only |

Not included: live marketplace scraping, supplier qualification, automatic purchase, arbitrary Grasshopper component library / data trees, and manufacturing release. These remain explicit non-claims.

## Soft-robot SOFA scene generation (2026-12-06)
Inspired by the Cushion data model, a first scene generator now covers:

`hollow BRep` (concentric outer/cavity boxes, wall ≥ 0.5 mm) → `gmsh Tet4` (cavity surface classified by bounds, fixed base at z-min, volume cross-check ≤5%) → `scene.json` + `run_sofa.py` + `report.json`.

The runner uses `TetrahedronFEMForceField` (`method="large"`), `DiagonalMass`, `PartialFixedProjectiveConstraint` and SoftRobots `SurfacePressureConstraint`; units are mm / kPa / kg / s. Example: 30×20×10 mm outer, 20×8×4 mm cavity, 3 mm mesh → 480 nodes, 1521 tets, 212 cavity triangles, 102 fixed nodes, 5360 mm³, minSICN 0.324.

Status is `SCENE_GENERATED` with `sofa_runtime_verified=false`. Running requires SofaPython3 + SoftRobots on P52; this environment only verifies mesh/scene structure. No solver result, pressure rating or manufacturing release is claimed.

