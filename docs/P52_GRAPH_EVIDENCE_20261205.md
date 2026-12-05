# P52 graph regression evidence — 2026-12-05
Status: OPERATOR_REPORTED_PASS; not an independently audited release freeze.
Previously reported local HEAD: 5340b9d7caee17039c23b37c6c13ed45df9b8ed8 (same testing sequence, not reprinted in final run).
Initial integration failure: ModuleNotFoundError: shapely. Operator installed outline requirements, including Shapely 2.2.0 and scikit-image 0.26.0.
Retest transcript: pip check no broken requirements; geometry imports PASS; 42 unittest tests in 0.063 s, OK; DESIGN GRAPH GENERATED; P52 DESIGN GRAPH PASS.
Manifest reported five nodes: outline, axis, body, tooling, material. Three geometries exported. Reported byte lengths STEP/STL/GLB: body 29134/1484/1460, tray 43852/2284/1784, cover 15414/684/1212. Manifest 1020 bytes. The operator's script requested pip freeze to local requirements-p52.lock.txt; its contents were not supplied.
Scope: research geometry and data only. Raw geometry reports, artifact hashes, independent reimport/measurement, physical mold validation, external FEM, UI interaction and release packaging remain outside this evidence. No CHP-50, CAD-NEUK or HumanBio baseline change.
