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

The research log comparator requires displacement, element stress and Rz to have the same terminal step and time. It uses only exact bottom support IDs and reverses raw Rz sign there for the validated FEBio 4.13 convention. Loaded top nodes also log Rz and must not be summed as support. This option does not run FEBio, accept arbitrary logs as native evidence, or provide attempt binding. The separate native runner below enforces the checked executable and exact input/output pairing.

## Attempt-bound native runner
Once an operator has independently verified the installed FEBio 4.13 executable hash and exact build version, generate and run in separate new directories. PowerShell example from the repository root (set the three variables from checked local evidence first):

```powershell
python tools/laminate_deck_cli.py examples/laminate_febio_research.json --axial --output out-deck; if ($LASTEXITCODE -eq 0) { python tools/laminate_native_cli.py examples/laminate_febio_research.json --input out-deck --output out-attempt --febio "$febio" --sha256 "$verifiedSha256" --version "$verifiedVersion" }
```

The version-only invocation may return 1 while reporting the exact matching build; a solve must return 0. The runner checks the generated axial deck and input receipt before invocation and will not accept hand-edited XML. It runs one new attempt and publishes an accepted research receipt only after the exact input and executable hashes, output presence/prefix and joint final log checks pass. The XPLT check covers the identifier/root header, not the numerical state. This is a local trusted-process receipt, not an attestation of external binaries/libraries or production validation. An accepted receipt does not release software, experimental materials, or P52 acceptance without separate evidence.

## Desktop Workbench
Open `examples/laminate_febio_research.json` explicitly in the Workbench, then choose 仿真 → FEBio 轴向试样（研究）, or enter `FebioAxial`. With multiple pairs, enter `FebioAxial <patch-id> <assignment-id>`. The default 10,000 Pa internal demo is unchanged and refuses this route before asking for the binary. Use independent executable verification; the app asks for the binary path, known SHA-256, version and evidence parent folder, without storing those choices. The worker uses only a committed graph snapshot, not editor drafts. During its bounded run a second start or application exit is prevented; work on the design can continue. A changed or replaced scene keeps the completed output on disk but does not publish it as current. The app shows signed support force, solver log checks and receipt path, not a native field plot.

`tools/workbench_axial_smoke.py` exercises live Tk menu, command, edit/undo and replacement paths with the pinned Linux binary. It is independent of the existing Workbench smoke and not P52 acceptance.

## Combined dock + worker acceptance candidate (2026-12-22)
This validation branch combines docking candidate `89d88dd010243d64d9ffdde0e2f9b0dcd7577c4b` with axial Workbench candidate `6dc5ce6bc2eea9d4169b9d769acecfdd25502beb`. Retains both the pending-worker close guard and the editor draft preflight. No changes to main or open PRs; the combined source is not a release or installed P52 software.

Run `python tools/workbench_joint_smoke.py` with real Tk. The test substitutes deterministic, event-gated completion **only** at the external execute seam. It opens the actual research graph, uses the real menu, command and Tcl exit binding, checks both exit paths with a malformed docked draft during and after the run, checks exact committed graph bytes and verifies identical-content project replacement invalidates the old result. It must produce no native receipt. The existing Workbench GUI workflow runs this regression on Linux and Windows. This is UI orchestration evidence only, not a native solve.

For native acceptance separately run `python tools/workbench_axial_smoke.py --output <new-directory> --febio <verified-executable> --sha256 <verified-hash> --version <verified-build>` on a qualified install. Verify installed files first; do not reinstall by default. Existing Linux native evidence is separate from hosted Windows UI. P52, the production material and solver gates, and owner-approved release freeze remain pending.
