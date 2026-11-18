# Activity inspector for `my-green`

Continue the agreed Gentle Shell activity roadmap. Keep the Windows Herdr App → Add machine → Debian setup and the already proven terminal-to-session matching.

## Specs

- **S1** — «ok, continúa con todo el plan»
- **S2** — «ok, planea todo y vamos a empezar por lo que propones»
- **S3** — «ok, bueno haz que sea compatible con todas las sesiones y asocie cada subagente a su sesion principal»

## Tasks

- **T1** — S1–S3. Share a single remote read across Agents and Activity, publish only a bounded read-only projection, and prevent stale/mismatched sessions from being displayed. Route: reader/publisher + tests; Risk 2 and 4; `9d9ace0` (15 local tests; independently verified projection and invalidation).
- **T2** — S1. Add an Activity tab beside Files / Changes / Issues following the focused session with subagents, tasks and jobs; no remote execution inside the tab. Route: layout, tabs, mod and tests; `35980c0` (18 local tests; independent synthetic verification; Windows smoke pending).
- **T3** — S1–S3. Surface actionable attention in the existing Needs you zone without exposing the question or duplicating cards; preserve native blocked precedence. Route: Zones and tests; `03a49ce` (local RED/GREEN and six-case differential passed; independent execution blocked by the environment guard).
- **T4** — S1. Verify the combined behavior locally, document installation and the Windows → Debian smoke test. Route: structural/integration checks; `docs(activity): document Windows installation and smoke test` (this commit). Windows validation remains open and requires the user's client.

## Log

- **L1** — «ok, continúa con todo el plan»
- **L2** — First milestone completed before this continuation: Zones shows `Waiting on N subagent(s)` while the parent turn is idle and workers remain; 12 local tests passed. Its actual Windows visual verification remains open.
- **L3** — Preserve the experimental changes as the foundation and review the rest in behavior-oriented slices. Keep `refresh-mod-clones.py` unchanged while integrating the feature; document the manual install/refresh limitation. No publishing is authorized.
- **L4** — Foundation (`6021088` on `feat/gentle-activity-inspector`): one self-contained carry-in slice of 739 authored lines from the already implemented remote Zones experiment, including 12 passing tests and its docs. T1–T4 follow as separate units. No remote publication.
- **L5** — Combined local verification: 19 tests passed, all five JavaScript modules passed syntax checks, the layout and mod metadata parsed, and the SVG was present. The CRLF-aware diff check passed and `refresh-mod-clones.py` is unchanged. The Windows smoke test remains pending. T3's independent command was denied before execution; do not treat that as a passing check or rerun through another executor.
