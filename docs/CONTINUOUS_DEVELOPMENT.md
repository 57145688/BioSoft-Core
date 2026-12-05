# Continuous development mode
Intermediate P52 execution is deferred by project owner. Existing DP03 and DP04 reported passes are historical evidence only. Candidate modules remain unverified.
V0.3 entry points: tools/studio.py (Tk local launcher), tools/outline_cli.py, tools/fabrication_cli.py, tools/serve_viewer.py. Example outline: examples/outline_demo.json.
Studio invokes explicit Python scripts, no arbitrary shell, no remote control. It does not yet embed a 3D viewport, edit a graph or regenerate browser models automatically. No hardware output. Private examples remain on the local workstation.
Remaining work: integrated local frontend and model manifest; typed parameter/graph contracts; general curve and hole import; pruned skeleton; connected chamber solids and port checks; actual split molds and manufacturing constraints; material fitting; solver integration; node execution; MCP; full final regression. No version freeze before execution and review.
