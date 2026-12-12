# A tensile fit is not a cavity material qualification

This research-only diagnostic retains the existing synthetic native Mooney–Rivlin check and all current cavity/material inputs. It uses the two byte-pinned public [Marechal et al.](https://doi.org/10.1089/soro.2019.0115) uniaxial engineering stress curves. Use the two CSV links in [the provenance note](MEASURED_SILICONE_FIT.md) and run `python tools/mr_tensile_screen.py DATA_DIR`. Nothing is downloaded by the tool; it verifies the pinned Git blob IDs.

Fit incompressible one-term Neo-Hookean and two-term Mooney–Rivlin to 10–50% and 10–100% engineering strain; check on the remaining rows through 200% of the same curve. Compare unrestricted coefficients with a nonnegative least-squares control. The biaxial diagnostic tests per-axis nominal tension and its tangent for equal stretches along both in-plane axes, from zero to 100% engineering strain per direction. A reversal on this path rejects the candidate only for this window. Not being rejected by this test is not a stability certificate or a reason to adopt a card.

| Grade | 100–200% same-curve check RMSE (kPa): one-term → unrestricted two-term | Unrestricted equal-biaxial turnover, strain per axis | Illustrative unrestricted biaxial nominal stress |
| --- | ---: | ---: | ---: |
| Dragon Skin 20 | 154.95 → 52.59 | 7.35% | −17.17 kPa at +20% per axis |
| Ecoflex 00-30 | 3.26 → 0.51 | 30.25% | −12.66 kPa at +100% per axis |

For both training windows and grades, the nonnegative two-term optimum reduces to one term. The unrestricted best-fit candidates are rejected by this screen for both windows and grades; this result does not establish a general rule on signs of individual coefficients. [Liao et al., Fig. 12](https://cronfa.swansea.ac.uk/Record/cronfa57203/Download/57203__20249__b514b6cfaabb4b49b4bd4e17b00e6f24.pdf#page=13) reports independent Ecoflex 00-30 equibiaxial loading with rising tensile response; keep it as a qualitative check, not pooled fit data.

This is a test of analytical predictions, not a diagnosis of the observed cavity inversion, a finite-element solve, or a replacement for independent specimen or load-mode data. Preserve the earlier SI units and native regression. Resolve the [Roels archive/printed tensile discrepancy](MOONEY_RIVLIN_AND_ROELS_AUDIT.md) before material calibration, and do not rescale the source to match the table without documented physical provenance.
