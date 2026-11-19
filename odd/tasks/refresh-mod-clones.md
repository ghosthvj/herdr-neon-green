# Refresh Herdr mods without losing customizations

Implement the reviewed refresh plan on the existing feature branch. Exercise the installer only in isolated test homes; an installed Herdr layout and its preferences remain user-owned.

## Specs

- **S1** — «haz commit de los cambios pendientes y sigamos ahora con el plan para actualizar refresh-mod-clones.py»
- **S2** — «ok, prepara commits y el plan para actualizar refresh-mod-clones.py»
- **S3** — «ok, lo dejamos con soporte solo para gentle-shell»

## Tasks

- **T1** — S1–S2. Reproduce the refresh safety bugs in isolated fixtures, then use a common preflight for dry-run and install. Compare the whole generated tree, refuse files that would be dropped, perform recoverable replacement, and preserve scoped `--only` behavior. Risk 5; `d8d1c95` + `596582d` (eight local tests; independent retention, refusal and rollback checks).
- **T2** — S1–S3. Synchronize the canonical Agents and Tabs customizations with the installed Herdr bases using strict anchors. Verify parity against authentic versioned base fixtures without silently substituting an incompatible source. Risk 5; commit pending.
- **T3** — S1–S3. Include the Agents probe and explicit Activity package at runtime; test dependencies and ensure no layout or preference writes. Document release behavior and verify the integrated installer in isolated homes. Risk 5; commit pending.

## Log

- **L1** — «haz commit de los cambios pendientes y sigamos ahora con el plan para actualizar refresh-mod-clones.py»
- **L2** — The pre-existing UI changes were committed separately as `f370e85`; all 26 Node tests passed. No push, merge, or real installation is authorized.
- **L3** — The independently reviewed plan identified pre-existing writes inside `--dry-run`, comparison of only `main.js`, and no recovery from a failed replacement. The approved scope also preserves Windows panel bindings, including Better Files, and keeps internal subagents Gentle Shell only.
- **L4** — T1 independent review identified retention by inherited clone mtime and a false-positive dry-run for an obstructed backup directory. Commit `596582d` corrected both; the independent follow-up confirmed chronological/same-second retention and common refusals without writes.
