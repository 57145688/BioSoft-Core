# P52 V0.8 external runtime checkpoint — 2026-12-06
Evidence status: OPERATOR_REPORTED, displacement-only; not a release freeze.
Run directory: outputs/external-fe-20261206-073834
Executed commit: ce528b21efd15b786a24cd4c14f2813bea53ca0f (lightweight CI 47581651477 SUCCESS).
Paired external_solver_report.json supplied in operator console transcript. Overall HOLD, exit code 1.
SOFA: installed directory SOFA-26.06; child exit code 0; DISPLACEMENT_MATCH_REVIEW_REQUIRED. All 18 nodal vectors present, max absolute component error 5.689893001203927e-15 mm versus tolerance 0.001 mm. Loaded end ux 0.09999999999999432 mm, transverse contractions consistent with analytical small-strain reference. No synthetic fallback in this code path. Raw SOFA console not supplied; hash reported 4715dc90d73059794313e5765a99ecd49a1074e1f8c311e0082712df551aafd6. Need version/convergence log review and stress/reaction validation before closing external solver gate.
FEBio: executable found in FEBio-4.13/bin/febio4.exe; native return code 1, EXECUTION_NOT_CONFIRMED, no plot or solver log listed. Reported executable SHA256 7eee59b4141a83988fc4ade7d0469a9f6343fbfe29f30eaf4312bc903efec894. Native console file febio/console.log is 2151 bytes, reported SHA256 7a8a9f4ea355d2257f78b79796d26c56bda4e61e11ed5dba41e20721ec0d8c98. Need actual content before diagnosing XML, CLI or runtime failure. Do not speculate or weaken parser.
Next: request existing febio/console.log and sofa_console.log from P52; no reinstallation or rerun necessary to obtain these. Preserve previous P52 V0.6 baseline. V0.8 overall HOLD.

## FEBio 4.13 input failure follow-up
Operator supplied native console excerpt: FEBioChem.dll invalid SDK version; FEBioHeat.dll failed loading. Configuration read successfully, default Pardiso selected. Reading benchmark.feb failed with missing solver property at line 8. Fix: explicit Control/solver type="solid", max_refs=15, qn_method type="BFGS" (commit 9b16c69e26d278ebe5f8dfa73a5a990e85892c44); regression test commit 26306f69eec8f86f56346397ecef583e65f7b369. Reference: https://febiosoftware.github.io/febio-feature-manual/features/solid_solver_solid/ and https://febiosoftware.github.io/febio-docs/user/chapter3/3.3-control-section/. No plugin modifications; solid benchmark does not require heat or chemistry. Rerun FEBio alone in a fresh output directory, retain SOFA evidence. Actual corrected deck acceptance and numerical convergence still pending. No tolerance changes.

## FEBio corrected input: actual normal termination
Operator supplied FEBio 4.13 native console excerpt after Control fix: 10/10 completed steps, 20 equilibrium iterations, 10 stiffness reformations, 20 linear solves, peak memory 20.6 MB, final time 1, explicit NORMAL TERMINATION. Final 18-node displacement record has loaded-end ux 0.0998503984555 mm; reference 0.1 mm; maximum absolute component error 0.0001496015445 mm (0.1496015445% of reference peak), within unchanged 0.001 mm tolerance. Consistent with finite-strain vs infinitesimal-strain material response; not proof of general solver equivalence. Status OPERATOR_REPORTED_NORMAL_TERMINATION_AND_DISPLACEMENT_MATCH. Original report not generated; observed equals-sign separator after Data Record #1 incompatible with strict prior parser. Parser fixed afb7012c9b7fdc9b0550fa7739d5c8631ae9e8f9; real final record transcribed into regression test 9c55246ea94464e8f74a10d5b6be9a96a15306d8. Raw full solver log, exact rerun folder/commit, output file hashes and wrapper status not yet supplied. Re-review existing output or rerun in fresh directory to verify automated report; preserve previous runs. Both actual displacement benchmarks now supported by operator-provided evidence. Stress, reaction, SOFA raw convergence log, full release gates remain HOLD. No tolerance change.

## Automated FEBio displacement gate confirmed
Operator report: outputs/febio-verified-20261206-074638; wrapper exit 0, native returncode 0, DISPLACEMENT_MATCH_REVIEW_REQUIRED. The parser fix is verified on P52. Artifact inventory (operator-reported SHA256, not independently rehashed):
| Artifact | Bytes | SHA256 |
|---|---:|---|
| benchmark.feb | 4498 | 0bf71b4e22d055cc07b99fe3dfc854911752b1c20d1fc4271b6c5a6ad173421d |
| benchmark.log | 32268 | 17358200a9c8cca0425a275d88e0a16aaa5a09ca53ed8d6384c44c1c2357b987 |
| benchmark.xplt | 13938 | 0e974194bcb18d778eb904b99fddee3e91e27c3a4d110d38d1e3396cfdb77086 |
| console.log | 24936 | 92c50ca97f54e54ad6c735181d8968a3c8213a37eacf17fb6677822f5317e6eb |
| displacement_review.json | 1879 | 3a7b7ba0491f3c7f476447e4f7362add113771ef0f9610c4c28fcc5aed276b84 |
| internal_reference.json | 7181 | fec56e4ab7679302b296415028120b5d783f3487bcdf12945f345a733367cb90 |
| problem.json | 7602 | 99d21dfa4e84ddc47a7b87fe352e24e997e8d4951110f3c06a9c7d3a2320910e |
Problem and internal reference hashes match earlier SOFA paired run. Latest wrapper status confirms comparison passed; exact review JSON content and rerun HEAD not included in transcript. Parser regression CI 47584159951 SUCCESS (9c55246ea94464e8f74a10d5b6be9a96a15306d8). Milestone: both external engines actual displacement benchmark OPERATOR_REPORTED_PASS; full solver qualification remains HOLD (stress/reaction, SOFA log review, raw evidence audit). Preserve originals. No need to rerun displacement-only benchmark solely to regenerate evidence.
