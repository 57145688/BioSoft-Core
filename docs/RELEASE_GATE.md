# Research preview release gates
This is a release candidate workflow, not a formal product release.
- Lightweight regression: all tests green with exact revision evidence.
- Windows UI smoke: instantiate Studio and graph editor; test real menus and node operations. No CAD execution.
- Geometry: install locked heavy dependencies on approved workstation, rerun original BR/HB and new outline/graph/mold; reimport exports and inspect dimensions and topology.
- Viewer: exercise actual GLB, report export, visibility and camera; vendor audited Three.js before private models.
- Packaging: current-user Start Menu shortcut and source launcher require existing venv; clean-install, portable build, dependency lock and uninstall still pending.
- Engineering: actual solver adapters, material validation and independent review remain open. No human-contact or manufacturing release.
- Privacy: do not bundle private repository files or disclose local user workspace records.
