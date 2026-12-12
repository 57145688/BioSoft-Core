# Native SOFA 26.06 cavity pressure ramp

Baseline: PR #10 head `694ed47f2b5e8385bc01c9cc05360ba1310b81b4`.
This adds an opt-in ramp to the generated SOFA Python runner. `python run_sofa.py` still applies the original step load; `python run_sofa.py --pressure-ramp-s 0.05` ramps linearly from zero to the scene pressure in 50 ms and then holds. The command is the pressure averaged over the current integration interval, so a step straddling the ramp endpoint receives the correct integrated load. The report preserves the target and adds raw/physical commands and readbacks, ramp duration, and the zero-based scene tetrahedron index with the minimum relative Jacobian. All units and scene inputs remain compatible with the previous generator.

## Controlled Linux run

Stock SOFA 26.06.00, original synthetic material and 40×20×10 mm box with 30×10×4 mm cavity, zero gravity, 0.2 s requested. All four primary runs used the exact same 1,847 Tet4 connectivity and nodes, not independently regenerated meshes.

| Target | Ramp | Step | Result |
| --- | --- | --- | --- |
| 20 kPa | Step load | 1 ms | Stopped on inversion at 60 ms |
| 20 kPa | Step load | 0.5 ms | Stopped on inversion at 60 ms |
| 20 kPa | 50 ms | 1 ms | Stopped on inversion at 86 ms |
| 20 kPa | 50 ms | 0.5 ms | Stopped on inversion at 85.5 ms |
| 5 kPa | 50 ms | 0.5 ms | Same mesh completed 0.2 s; min relative Jacobian 0.8174 |
| 20 kPa | 50 ms | 0.5 ms | Separate 2 mm mesh (4,294 Tet4): stopped on inversion at 82 ms |

Native pressure readback tracked the varying commanded pressure through the failing steps. At 20 kPa all four fixed-mesh runs first inverted element 1395, with reference centroid approximately (−9.295, 3.075, 7.750) mm. The finer mesh first inverted a different top-wall element. No failed run left a final positions file. The five-kPa control's final cavity volume was 2388.64 mm³. Full `python -m unittest discover -s tests`: 175 passed with build123d/Gmsh present.

The ramp delays inversion but does not remove it. The sampled mesh refinement also does not remove it. The 5 kPa control is a run completion, not a pressure rating, stability boundary or material qualification. Next: validate finite-strain constitutive behavior on a coupon before cross-solver cavity comparison; replay on Windows P52.
