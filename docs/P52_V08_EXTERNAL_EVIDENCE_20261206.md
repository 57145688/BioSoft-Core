# P52 V0.8 external runtime checkpoint — 2026-12-06
Evidence status: OPERATOR_REPORTED, displacement-only; not a release freeze.
Run directory: outputs/external-fe-20261206-073834
Executed commit: ce528b21efd15b786a24cd4c14f2813bea53ca0f (lightweight CI 47581651477 SUCCESS).
Paired external_solver_report.json supplied in operator console transcript. Overall HOLD, exit code 1.
SOFA: installed directory SOFA-26.06; child exit code 0; DISPLACEMENT_MATCH_REVIEW_REQUIRED. All 18 nodal vectors present, max absolute component error 5.689893001203927e-15 mm versus tolerance 0.001 mm. Loaded end ux 0.09999999999999432 mm, transverse contractions consistent with analytical small-strain reference. No synthetic fallback in this code path. Raw SOFA console not supplied; hash reported 4715dc90d73059794313e5765a99ecd49a1074e1f8c311e0082712df551aafd6. Need version/convergence log review and stress/reaction validation before closing external solver gate.
FEBio: executable found in FEBio-4.13/bin/febio4.exe; native return code 1, EXECUTION_NOT_CONFIRMED, no plot or solver log listed. Reported executable SHA256 7eee59b4141a83988fc4ade7d0469a9f6343fbfe29f30eaf4312bc903efec894. Native console file febio/console.log is 2151 bytes, reported SHA256 7a8a9f4ea355d2257f78b79796d26c56bda4e61e11ed5dba41e20721ec0d8c98. Need actual content before diagnosing XML, CLI or runtime failure. Do not speculate or weaken parser.
Next: request existing febio/console.log and sofa_console.log from P52; no reinstallation or rerun necessary to obtain these. Preserve previous P52 V0.6 baseline. V0.8 overall HOLD.
