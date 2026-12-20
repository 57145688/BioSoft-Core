# Research laminate graph deck
This is a deck-only CLI. It neither launches a solver nor authorizes a result, real material qualification, manufacturing, or release.

```sh
python tools/laminate_deck_cli.py examples/laminate_febio_research.json --output out-deck
python tools/laminate_deck_cli.py examples/laminate_febio_research.json --verify out-deck
```

Use a new output directory. `--patch-node` and `--assignment-node` select the graph chain (defaults `patch` and `assignment`). The mesh and recipe must reference the same partition. The research example explicitly asks for 1,000 Pa; the existing 10,000 Pa internal demo is unchanged and is rejected by this narrow FEBio route. The 60 × 20 mm example's applied force is 1.2 N.

The receipt hashes exact source bytes, selected graph node fingerprints, evaluated mesh/recipe/assignment/problem and written deck. Catalog grades are separate from the synthetic card constants. Verification regenerates the expected artifacts and checks serialized element membership from tetrahedron geometry; equal shell cards do not make the upper and lower layers interchangeable. A recipe-only revision invalidates an earlier project receipt even when the deck bytes are identical. This is a deterministic local readback, not a signature, solver-run record, or proof of provenance from a third party. Exact bytes are required; formatted copies must be regenerated from the source graph. Future native execution must bind a new attempt and validate the output records separately.
