# Research-only silicone tensile calibration

This study measures the bias of the compressible log-J law already checked in the synthetic SOFA/FEBio coupon. It does not change the native benchmark, pressure-cavity inputs or any released material card.

## Reproduce

Save both unmodified files in the same directory using the names below. The program checks the Git blob IDs against the pinned database commit before reading data.

- [Ecoflex 00-30.csv](https://raw.githubusercontent.com/LucMarechal/Soft-Robotics-Materials-Database/8ff66c3bdc17bd226eabe83b778e13ea1e2ef8ce/Tensile-Tests-Data/Ecoflex%2000-30.csv)
- [Dragon Skin 20.csv](https://raw.githubusercontent.com/LucMarechal/Soft-Robotics-Materials-Database/8ff66c3bdc17bd226eabe83b778e13ea1e2ef8ce/Tensile-Tests-Data/Dragon%20Skin%2020.csv)

Run `python tools/measured_coupon_fit.py DATA_DIR` for JSON, or add `--plot silicone.png` for a chart (requires matplotlib). Raw data is attributed to [Marechal et al.](https://doi.org/10.1089/soro.2019.0115) and remains in their database under [its ODbL terms](https://github.com/LucMarechal/Soft-Robotics-Materials-Database/blob/8ff66c3bdc17bd226eabe83b778e13ea1e2ef8ce/License.md); no raw data is bundled. The worksheets describe 450 mm/min, nominal length 33 mm, ASTM D412, and global crosshead-derived strain. Fit engineering stress, not true stress. Grade is Dragon Skin 20, not 20 NV.

## Method and results

Fit only shear modulus to 18 samples in the 10–50% engineering strain interval using unweighted least squares. Test >50–100% (22 points) and extrapolate >100–200% (44 points) on the same published curve. This is a split by strain, not an independent specimen. Poisson ratios 0.30, 0.45, 0.49 and 0.499 are sensitivity assumptions, not independently fitted material properties.

| Material at assumed ν = 0.49 | Fit RMSE (kPa) | 50–100% check RMSE (kPa) | 100% nominal measured / predicted (kPa) | 200% nominal measured / predicted (kPa) |
| --- | ---: | ---: | ---: | ---: |
| Ecoflex 00-30 | 0.448 | 1.678 | 29.72 / 26.69 | 52.39 / 44.10 |
| Dragon Skin 20 | 7.095 | 54.938 | 318.36 / 228.51 | 722.26 / 377.57 |

At 100% strain the prediction is 6–10% low for Ecoflex and 25–28% low for Dragon Skin over the four Poisson assumptions. The measured 100% stress ratio between grades is 10.7× in these curves; [Roels et al., Table 1](https://advanced.onlinelibrary.wiley.com/doi/10.1002/aisy.202500699) reports about 4.6× at the same nominal strain (370 vs. 80 kPa). The measurements support a stiffer Dragon Skin 20 candidate and softer Ecoflex 00-30 candidate, but the measured stress ratios are not transferable stiffness constants. Do not combine the laboratories into a fitted material card.

Local Python replay matched all reported values; `python -m unittest discover -s tests` ran 183 tests. No new native or Windows solve was used in this study. Keep log-J as a verification fixture, not a broad-strain Dragon Skin 20 card. Next: use independently identified tension/compression specimens and compare an appropriate richer model at a predeclared error threshold before replacing the synthetic cavity material. Verify grade, lot, cure, strain measurement, rates, and geometry separately. No pressure, interface, fabrication or product qualification.
