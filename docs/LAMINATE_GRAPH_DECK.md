# Research laminate graph deck
This is a deck-only CLI. It neither launches a solver nor authorizes a result, real material qualification, manufacturing, or release.

```sh
python tools/laminate_deck_cli.py examples/laminate_febio_research.json --output out-deck
python tools/laminate_deck_cli.py examples/laminate_febio_research.json --verify out-deck
```

Use a new output directory. `--patch-node` and `--assignment-node` select the graph chain (defaults `patch` and `assignment`). The mesh and recipe must reference the same partition. The research example explicitly asks for 1,000 Pa; the existing 10,000 Pa internal demo is unchanged and is rejected by this narrow FEBio route. The 60 × 20 mm example's applied force is 1.2 N.

The receipt hashes exact source bytes, selected graph node fingerprints, evaluated mesh/recipe/assignment/problem and written deck. Catalog grades are separate from the synthetic card constants. Verification regenerates the expected artifacts and checks serialized element membership from tetrahedron geometry; equal shell cards do not make the upper and lower layers interchangeable. A recipe-only revision invalidates an earlier project receipt even when the deck bytes are identical. This is a deterministic local readback, not a signature, solver-run record, or proof of provenance from a third party. Exact bytes are required; formatted copies must be regenerated from the source graph. Future native execution must bind a new attempt and validate the output records separately.

## Separate axial-reaction input profile
Add `--axial` to either command to produce or verify an additional prescribed-zero-z deck and receipt while retaining the exact fixed-profile pair. The axial profile is bounded to ±1,000 Pa and makes no claim about full-vector reactions. It derives the bottom IDs and signed nodal reference from the verified geometry; do not assume a nine-node or fixed-ID support for other graphs. The unchanged x/y clamps do not make their reactions part of this check.

The research log comparator requires displacement, element stress and Rz to have the same terminal step and time. It uses only exact bottom support IDs and reverses raw Rz sign there for the validated FEBio 4.13 convention. Loaded top nodes also log Rz and must not be summed as support. This option does not run FEBio, accept arbitrary logs as native evidence, or provide attempt binding. A future runner must enforce executable identity and the exact sealed input/output pairing.
