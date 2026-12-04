# BioSoft Core

Architecture baseline: BioDesign Architecture V1.0 (approved direction; implementation not frozen).

Shared computational design kernel for BioRobot Studio and HumanBio Studio. Neither application depends on the other. Core owns versioned object schemas, units, dependency graphs, geometry and material adapters, pneumatic topology, fabrication and experiment interfaces. AI Lab and Fab Lab initially remain modules of Core.

## Decisions
- DP01: approved architecture direction; implementation verification pending.
- DP02: upstream inventory and license/compatibility review required before reuse.
- DP03: versioned object schema and graph contract; candidate until regression passes.
- BRep/NURBS for exact manufacturing geometry; SDF for implicit geometry; Mesh for numerical analysis; Graph for relations; Field for spatial attributes. Do not require every representation in the first release.
- Noodle is a replaceable candidate UI, not authoritative storage.
- Python CLI first; MCP adapters wrap the same validated operations.
- GitHub lightweight QA; heavy geometry and solver workloads on P52.
- No claim of human-contact safety from simulation alone. Domain-specific safety rules belong to the relevant application.

## First vertical slices
BR-001 five-petal pneumatic flower; HB-001 synthetic tissue phantom and passive contact pad. Both require traceable parameters, material references, derived artifacts and test evidence.

## Gates
DP01 architecture; DP02 dependencies; DP03 schema; DP04 geometry; DP05 graph; DP06 materials; DP07 pneumatics; DP08 fabrication; DP09 simulation; DP10 BR example; DP11 HB example; DP12 CLI/MCP; DP13 experiments; DP14 regression/freeze.

Local path: E:\codex\BioSoft-Core.
