# Finite-strain log-J coupon: native SOFA/FEBio cross-check

Baseline PR #10 head `228a893547805ef59ecb1b60bc878c87d1b7481e`. This is a separate synthetic coupon. It does not change the existing incompressible analytical benchmark, small-strain adapters, or pressure-cavity material.

Both runs use the same 24 nodes and 30 Tet4 elements in a 10 × 2 × 2 mm reference block (mesh SHA-256 `7b6b6df94dc07489a7d0589398ceab77f89a69802c029b26b2e8ab06c3c9cf86`). The common compressible log-J Neo-Hookean energy is μ/2 (I₁−3) − μ ln(J) + λ/2 ln²(J), with E = 200 kPa and ν = 0.30. Use N and mm in the native coupon, hence 0.2 N/mm² for E, not the cavity runner's numerical stress scaling. Only the x-normal DOF is fixed at x=0, the y-normal DOF at y=0, and the z-normal DOF at z=0. Signed dead nodal forces are integrated over the undeformed x=10 face and ramped over 20 load increments. The two solvers independently determine deformation from equilibrium.

| Target axial change (mm) | SOFA axial (mm) | FEBio axial (mm) | FEBio axial Cauchy stress (kPa) |
| ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 0 |
| −3 | −3.000000459 | −2.999999987 | −66.024282 |
| +5 | 4.999999530 | 5.000000096 | 97.657574 |

All three cases reached the full load with positive final cell volumes. Max axial face displacement disagreement between solvers: 5.67e-7 mm. Largest FEBio element Cauchy stress difference versus the analytical reference: 0.0021 Pa. Eight separate SOFA affine force-assembly checks (free/fixed transverse stretch, −30% to +100% axial engineering strain) matched analytical face forces within 1e-8 N, max observed 7.3e-16 N. This affine check is not an equilibrium support reaction measurement; live static solver reaction is not extracted.

### Replay on installed solvers

- In Python with NumPy and the official SOFA 26.06.00 + matching SofaPython3 activated: `python tools/sofa_log_j_coupon.py sofa-log-j.json`.
- In Python with NumPy and an installed trusted FEBio 4.13 binary: `python tools/febio_log_j_coupon.py --febio /path/to/febio4 --output febio-log-j`. Use an unused output directory. On Linux the official archive may need its lib directory in LD_LIBRARY_PATH.
- Executed with stock Linux SOFA v26.06.00 and FEBio 4.13.0.101d2b039. The FEBio archive obtained from `https://repo.febio.org/download/FEBio4.tar.gz` had SHA-256 `3274d5dda8645e44a9f5064d1dbba43a0141bc22b9f3f57b892cc93303a38373`. This records the exact tested archive, not a publisher-provided digest.
- `python -m unittest discover -s tests -p test_coupon_solver.py -v` (8 passed); `python -m unittest discover -s tests` (180 passed).

The agreement verifies the common constitutive convention in a homogeneous synthetic coupon. It does not validate a named commercial silicone, a two-material interface, cavity stability, or Windows P52. Next: measured tension/compression data with specimen splits; evaluate model bias before replacing cavity material.
