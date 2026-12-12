# Native SOFA 26.06 cavity pressure smoke test (Linux)

Baseline for this increment: PR #10 head `36e7a4b59d8ce8089338ea6ed4f055ff44065a44`.
Repository regression: `python -m unittest discover -s tests` ran 175 tests, all passed, with real build123d/Gmsh.
This evidence is a short single-material Linux run. It does not verify pressure capacity, mesh/time convergence, default-duration behavior, Windows P52, or manufacturing release.

## Runner contract

Run the generated `run_sofa.py` under the official SOFA 26.06.00 release with matching SofaPython3, NumPy and SoftRobots. Native evidence used the stock Linux Python 3.12 archive (SHA-256 `2a5c80dd012a433c36bae11ed06df701eb447387b6d2657410b2ef76ff2e32be`; runtime reports `v26.06`).
The scene retains physical kPa. For this verified legacy Euler/constraint-correction path only, the raw command is `pressure_kpa * dt_s` and reported physical pressure is raw readback divided by the step size. Other SOFA versions are rejected rather than assumed equivalent. The runner supplies outward pressure faces without changing winding in the saved scene.
The completed report is `results/sofa_run.json` and includes scene SHA-256, solver time, raw/physical readback, cavity volume from current positions, maximum displacement, and relative tetrahedron Jacobians. Failure returns a nonzero exit code, reports the failing step when applicable, and leaves no final position file. `report.json` still only describes scene generation.

## Reproducible fixture and results

Use `build_softrobot([40,20,10], [30,10,4], output, mesh_size_mm=3, pressure_kpa=p, dt_s=dt, duration_s=0.01)` in a fresh directory per case. Set `solver.gravity_mm_s2` to `[0,0,0]` in the generated scene for this controlled test, then execute its runner. Starts from rest; material uses the fixture defaults.

| Time step, s | 0 kPa | 0.02 kPa final volume, mm³ | 20 kPa final volume, mm³ | 20 kPa max displacement, mm | 200 kPa fail-closed control |
| --- | --- | ---: | ---: | ---: | --- |
| 0.001 | Static | 1200.46350 | 1668.93737 | 2.04742 | 53 inverted cells at 0.006 s |
| 0.0005 | Static | 1200.46371 | 1669.62150 | 2.04391 | 27 inverted cells at 0.0055 s |

The positive runs listed as complete had zero inverted cells at every step. At 20 kPa, halving the step changed final cavity volume by 0.041% and maximum displacement by 0.17% relative to the coarser run. This two-step sensitivity check is not convergence evidence.
As an independent first-step check, for 0.02 and 20 kPa at both step sizes, each outward triangle's area vector times pressure was distributed equally among its three nodes and applied instead through `ConstantForceField`. The largest displacement-component difference from the pressure runner was below `4e-15 mm`. This checks load magnitude/sign, not finite-strain material validity. Next: replay with native Windows SOFA and add mesh/step/duration convergence and cross-solver calibration.
