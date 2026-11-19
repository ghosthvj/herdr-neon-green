# Refresh Herdr mods without losing customizations

Implement the reviewed refresh plan on the existing feature branch. Exercise the installer only in isolated test homes; an installed Herdr layout and its preferences remain user-owned.

## Specs

- **S1** — «haz commit de los cambios pendientes y sigamos ahora con el plan para actualizar refresh-mod-clones.py»
- **S2** — «ok, prepara commits y el plan para actualizar refresh-mod-clones.py»
- **S3** — «ok, lo dejamos con soporte solo para gentle-shell»
- **S4** — «esto antes no era necesario, los mod se regeneraban a partir de lo que había en el home de herdr-app»; choice: «Recuperar el script autónomo».

## Tasks

- **T1** — S1–S2. Reproduce the refresh safety bugs in isolated fixtures, then use a common preflight for dry-run and install. Compare the whole generated tree, refuse files that would be dropped, perform recoverable replacement, and preserve scoped `--only` behavior. Risk 5; `d8d1c95` + `596582d` (eight local tests; independent retention, refusal and rollback checks).
- **T2** — S1–S3. Synchronize the canonical Agents and Tabs customizations with the installed Herdr bases using strict anchors. Verify parity against authentic versioned base fixtures without silently substituting an incompatible source. Risk 5; `ec10730` + `1f23a7a` (local immutable v0.1.16 parity and mixed-EOL repro/repair; independent runtime setup unavailable, static review only).
- **T3** — S1–S3. Include the Agents probe and explicit Activity package at runtime; test dependencies and ensure no layout or preference writes. Document release behavior and verify the integrated installer in isolated homes. Risk 5; `57bc06a` + `d4fb70f` (independent package and dependency probes passed; live Windows smoke remains unrun).

- **T4** — S4. Restore single-file refresh with a generated, verifiable bundle of the existing inputs. Keep Herdr's installed mods as the bases, preserve dry-run/backup behavior, and test the standalone copy in a temporary directory. Risk 5; commit pending.

## Log

- **L1** — «haz commit de los cambios pendientes y sigamos ahora con el plan para actualizar refresh-mod-clones.py»
- **L2** — The pre-existing UI changes were committed separately as `f370e85`; all 26 Node tests passed. No push, merge, or real installation is authorized.
- **L3** — The independently reviewed plan identified pre-existing writes inside `--dry-run`, comparison of only `main.js`, and no recovery from a failed replacement. The approved scope also preserves Windows panel bindings, including Better Files, and keeps internal subagents Gentle Shell only.
- **L4** — T1 independent review identified retention by inherited clone mtime and a false-positive dry-run for an obstructed backup directory. Commit `596582d` corrected both; the independent follow-up confirmed chronological/same-second retention and common refusals without writes.
- **L5** — T2 pins unmodified Herdr App v0.1.16 Agents and Tabs with Apache license and hashes. The T2 slice includes vendored reference fixtures, not another handwritten copy of the customizations. `1f23a7a` preserves original line endings in unchanged context. Independent execution could not be set up; the subsequent source review confirmed the correction path without running commands against real installs.
- **L6** — A temporary home with official v0.1.16 entry points for all four mods and the tracked layout exercised default dry-run, install and repeat. It generated exactly five targets, did not create files during dry-run, preserved existing layout/preferences byte for byte and did not replace unchanged clone directories on repeat.
- **L7** — T3 packaging and scoped installation passed independent probes. A follow-up at `d4fb70f` confirmed invalid installed dependencies are refused without changes in dry-run and apply, while valid ones only affect selected destinations. Final local suite: 14 Python and 26 Node tests. No real installation or publishing.
- **L8** — «esto antes no era necesario, los mod se regeneraban a partir de lo que había en el home de herdr-app». The user selected «Recuperar el script autónomo» after reproducing the missing companions with a single copied script.
