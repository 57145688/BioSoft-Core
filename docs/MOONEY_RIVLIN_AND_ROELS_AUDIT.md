# Mooney–Rivlin native constitutive check and measured data audit

## Synthetic native check

The previous log-J Neo-Hookean fixture and all material cards remain unchanged. The new check uses synthetic c1/c2/K = 40/20/6000 kPa on the same 24-node, 30-Tet4 coupon. The models are [SOFA MooneyRivlin stress](https://github.com/sofa-framework/sofa/blob/v26.06.00/Sofa/Component/SolidMechanics/FEM/HyperElastic/src/sofa/component/solidmechanics/fem/hyperelastic/material/MooneyRivlin.h) and [FEBio uncoupled Mooney-Rivlin](https://febiosoftware.github.io/febio-docs/features/features/solid_material_mooney-rivlin/) with `pressure_model=0`. Match deviatoric stresses and the log-J pressure contribution. SOFA uses mm, kg, s (kPa and mN); FEBio uses mm and N (N/mm²). The SOFA energy helper is not used as a validation target.

Apply five known diagonal deformations: identity, +2% on all axes, asymmetric stretches (0.87, 1.11, 1.09), and the analytically predicted free-side shapes for −30% and +50% axial strain. SOFA derives internal nodal forces from the initial explicit acceleration with known mass and zero other forces. Both signed face forces match the analytical nominal force. Its Cauchy stress is calculated from that native force using the deformed face area. FEBio prescribes motion on the positive faces (zero corresponding displacement on opposite faces), then reports native element Cauchy stresses and positive final cell volumes. The transverse boundary is prescribed in these trials even for the analytical free-side shapes; the study does not verify independent free-side equilibrium or pressure cavity stability. A preliminary dead-load asymmetric trial converged to a materially different deformation and is not included in the constitutive pass.

Native Linux SOFA 26.06.00 and FEBio 4.13.0.101d2b039 passed all five imposed-deformation cases. The largest SOFA signed face force difference against the reference was less than 1.7e-14 N; max SOFA/FEBio diagonal Cauchy stress difference was less than 4.3e-10 kPa for these homogeneous cases. Practical numerical tolerances are 1e-8 N, 0.02 kPa and 2e-4 mm, not the observed rounding-level errors. No support reaction or Windows acceptance claimed.

Replay in a Python environment with NumPy and SOFA/SofaPython3 activated: `python tools/mooney_rivlin_coupon.py --febio /path/to/febio4 --output mooney-coupon` (new output directory). See [solver setup](FINITE_STRAIN_COUPON.md) for executable provenance and runtime. Standard-library analytical check: `python biosoft_mooney_coupon.py`.

## Real data is a separate gate

[Roels, Costa Cornellà and Brancart's Zenodo record](https://doi.org/10.5281/zenodo.14983287) contains individually numbered specimens. Download the pinned [tension archive](https://zenodo.org/records/14983287/files/Uniaxial%20tension.zip?download=1) and [compression archive](https://zenodo.org/records/14983287/files/Uniaxial%20compression.zip?download=1). Run `python tools/roels_coupon_audit.py --tension TENSION_ZIP --compression COMPRESSION_ZIP`. The archive checksums are enforced; inputs are not redistributed. The input column says “Stress (MPa)” without specifying a stress measure in its header.

| Grade | Tension specimens at first rising 100% (mean ± sample SD, kPa) | Compression files at peak recorded strain (mean ± sample SD, kPa) |
| --- | ---: | ---: |
| Dragon Skin 20 | 4; 518.71 ± 57.94 | 6; 202.00 ± 34.51 |
| Ecoflex 00-30 | 3; 93.10 ± 2.77 | 5; 56.02 ± 1.26 |

The compression peaks are at 24.9–25.0%; each CSV contains one excursion reaching 24% after separating excursions by falling below 5%. The longer Dragon Skin files have 1,000 rows versus about 200, not additional full excursions by this check. The compression numbers are close to [paper Table 1](https://advanced.onlinelibrary.wiley.com/doi/10.1002/aisy.202500699). The tensile markers are not the table's 370 ± 40 / 80 ± 2 kPa, so reconcile strain origin, stress measure, filtering and specimen selection before calling these an exact table reproduction. Do not assume the cause or pool with Marechal. These are archive-marker diagnostics, not material fits. Freeze specimen-level splits only after verifying the protocol and markers.

Verification: standard Python regression suite ran 189 tests. No production card was changed.
