# DP04 professional geometry evidence / WP12 local viewer

## Evidence received
Project owner reported P52 final marker DP04 PROFESSIONAL GEOMETRY PASS and successful synchronization of BioSkin research files. Earlier DP03 eight tests passed and base BRep smoke passed. Professional generation success is user-reported, not an independent rerun. Exact per-part reports and artifact hashes not yet supplied for this checkpoint.

## Local viewer
Run from BioSoft-Core:
python tools/serve_viewer.py
Open http://127.0.0.1:8766/
For explicit local-only access to the synthetic private domain example, add --include-private.
Stop with Ctrl+C.

The server binds IPv4 loopback and serves only explicit allowlisted routes. No uploads, parameter writes, hardware control or arbitrary repository browsing. Private model routes are disabled by default. The initial viewer imports pinned Three.js 0.170.0 modules from jsDelivr. External frontend code executes in the viewer origin; do not enable private models until dependencies are reviewed and vendored or otherwise trusted. Production/private use requires local dependency packaging and review. Do not expose this development server through a tunnel or reverse proxy.

## Acceptance
- Open BR-001 actual GLB; rotate, zoom, pan and reset.
- Read flower.json and verify positive volume, solid count and artifact hashes.
- Verify private endpoints return 404 without flag.
- Before private visualization: vendor and audit Three.js; then verify the three HB layers and assembly report.
- Confirm physical dimensions and coordinate convention, including CAD Z-up to glTF Y-up mapping; existing export does not establish orientation correctness.
- No release freeze until review. Viewer is read-only; parameter editing and regeneration require a later validated API.

## Next
WP13 restricted SVG/DXF import with explicit units and closed-loop checks; WP14 skeleton; WP15 chamber design; WP16 mold. Keep BioSkin research separate.
