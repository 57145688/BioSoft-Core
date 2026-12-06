# BioSoft-Core — cross-platform agent collaboration
Owner-approved 2026-12-06. These instructions apply to all coding agents working on this repository. Existing engineering release requirements remain authoritative.

## Before editing
- Read current main HEAD and compare with your last verified baseline; inspect actual changes, active branches, open pull requests, CI and relevant source/tests.
- Read docs/CORE_FIRST_GATE.md, docs/UI_WORKBENCH_REQUIREMENTS.md, latest engineering evidence and docs/DEVELOPMENT_HANDOFF.md if present.
- Identify overlapping work and dependencies. Use a separate branch/PR for concurrent work; record intended scope in the PR or handoff before overlapping changes. A branch/PR is not an exclusive lock.
- On a local checkout inspect git status first. Never discard, stash, reset or overwrite another person's uncommitted work without approval. Unpushed work is not visible to remote agents.
- Preserve existing schemas, operation interfaces, frozen evidence and the approved architecture. Major incompatible changes require owner approval.

## During development
- Implement a bounded, testable increment. Keep GUI, CLI and MCP on shared validated engineering operations. Disable unsupported UI actions; no mockups presented as live screenshots.
- Keep lightweight QA and GUI smoke in GitHub; run heavy geometry, real solvers and Windows acceptance on P52. Do not invent test results or mark a release verified from generated decks or documentation.
- Before pushing, re-check HEAD, relevant file revisions and open overlapping PRs. If changed, inspect and reconcile before testing again. No force push or overwriting unknown changes. Do not auto-merge another agent's PR without authorization.
- Keep domain Studios as acceptance fixtures, research-only qualification, and other repositories outside scope.

## Handoff
Use PR description or docs/DEVELOPMENT_HANDOFF.md for substantive changes: baseline SHA, resulting commit/branch, changed files and interface changes, actual commands/test evidence, pending gates, blockers and next action. Clearly label unmerged and operator-reported evidence. If no substantive change, avoid churn-only commits.
Release V1.0 only after actual solver, GUI and complete P52 evidence; owner confirms final freeze.
