# Provider meters in the sidebar footer (design/provider-meters, artboard 03)

The sidebar footer shows a tab per Pi provider with a session (NaN, OpenAI/Codex, Anthropic/Claude)
and the active provider's meters below it. Design spec: `design/provider-meters/03-pestanas-con-medidores.html`.

## Specs

- **S1** — "podemos dar soporte a OpenAI en este widget? ... La idea sería poder detectar en que
  proveedor está logeado Pi y mostrarlo en este panel." Providers: NaN, OpenAI, Anthropic.
- **S2** — Implement `design/provider-meters/03-pestanas-con-medidores.html` ("Pestañas con
  medidores"): a tab strip with the real marks (NaN PNG, OpenAI logo, Anthropic mark) and the active
  provider's panel with every window it reports; the footer grows from 127 to ~168 px in
  `layouts/my-green.json`. Tabs are real buttons (role `tab`, `aria_selected`), the panel is the
  provider's link, no hover background.
- **S3** — Detection: provider keys present in Pi's auth store (`~/.gentle-shell/agent/auth.json`
  or `~/.pi/agent/auth.json`, locally through `readTextFile`, else through the embedded python
  probe on the Herdr machines via `exec`'s `on`). Pi credential shapes: `{type:"api_key", key}`
  and `{type:"oauth", access, refresh, expires /* ms epoch */, ...}`. Skip `!command` keys, skip
  OAuth entries whose `expires` is in the past. **Never refresh tokens** (only GETs): a spent
  session hides that provider instead of rotating Pi's refresh token.
- **S4** — Meters per provider (all GETs, JSON):
  - NaN: `GET https://api.nan.builders/v1/usage?start_date=<hoy>&end_date=<hoy>` with Bearer key;
    `credits` (allowance, used, remaining, pack_credits, frozen, period_end). Panel: header
    `NaN credits` + `5,656 / 14,000`, one row bar + rounded pct. Link:
    `https://cloud.nan.builders/dashboard`.
  - OpenAI / Codex (provider ids `openai-codex`, `openai` when the entry is OAuth):
    `GET https://chatgpt.com/backend-api/wham/usage`, headers `Authorization: Bearer <access>` and
    `ChatGPT-Account-Id: <id>` (from the credential's `account_id`/`accountId`, else decoded from
    the access/id token JWT claim `["https://api.openai.com/auth"].chatgpt_account_id`). Answer:
    `plan_type` (e.g. `plus`), `rate_limit.primary_window` (5 h) and `secondary_window` (week),
    each `{ used_percent, resets_at? }`. Panel: header `Codex · Plus` + `resets HH:MM` (local time
    from the primary window), rows `5 h` and `semana`. Link:
    `https://chatgpt.com/codex/settings/usage`.
  - Anthropic / Claude (`anthropic` OAuth entry):
    `GET https://api.anthropic.com/api/oauth/usage`, headers `Authorization: Bearer <access>` and
    `anthropic-beta: oauth-2025-04-20`. Answer: `five_hour`, `seven_day`, `seven_day_opus`
    (nullable), each `{ utilization, resets_at? }`. Panel: header `Claude` + `resets HH:MM` (from
    `five_hour`), rows `5 h`, `semana` and, only when reported, `Opus`. Link:
    `https://claude.ai/settings/usage`.
  - Provider ids that only hold a pay-per-use API key (`openai` / `anthropic` `api_key` entries)
    have no usage source and are not shown.
- **S5** — Meter colours reuse the existing ramp `creditColor(pct, t)` (green ≤ 50 %, yellow 70 %,
  orange 85 %, red 100 %); a 91 % row is red. Only providers with a reading get a tab and only
  while at least one reading exists is the block drawn; hidden otherwise, as today.
- **S6** — Parity local/remote: the embedded python probe on the Herdr machines returns every
  provider's raw answer in one JSON object; the module normalises both sources with the same
  functions. One question per minute (`due()`), cache in `shared("nan.credits")`-style keys; the
  working route stays cached in `shared("nan.credits.route")`.
- **S7** — Everything already shipped keeps working: NaN panel numbers/tooltip/percentage,
  `creditDivider` hairline between the widget and Settings, Settings and Add machine rows, the
  rail (collapsed) shows a dot of the active provider's colour, `node --test
  mods/workspace-chrome-green/providers.test.mjs` and `python3 -m unittest discover -s tests`
  stay green, `python3 tools/sync-refresh-bundle.py --check` clean, and the repo reference clone
  `mods/workspace-chrome-green/main.js` still equals what the script generates.

## Tasks

- T1 — data layer in `mods/workspace-chrome-green/providers.js` (S3, S4, S5, S6): provider
  detection from the auth store, per-provider fetch + normalisation, active-provider selection,
  tests in `providers.test.mjs` — commit: d46410e
- T2 — remote probe multi-provider (S6): `REMOTE_PROBE` returns all providers' raw answers; node
  tests against a local HTTP server — commit: d46410e
- T3 — clone UI + layout (S2, S5, S7): `refresh-mod-clones.py` `CREDITS_METHODS` renders tabs and
  the active panel, icons `mods/workspace-chrome-green/{openai,anthropic}.svg` via `PROBE_FILES`,
  `layouts/my-green.json` `sidebar-footer` height, reference clone regenerated, python tests —
  commit: 9bee590
- T4 — docs (`docs/guia-tecnica.md`, `README.md`), bundle sync, full suites — commit: 9bee590

## Log

- L1 (user, verbatim): "podemos dar soporte a OpenAI en este widget? aqui puedes ver referencias de
  como tratar las suscripciones a varios proveedores https://github.com/egdev6/quorb La idea sería
  poder detectar en que proveedor está logeado Pi y mostrarlo en este panel. Antes de tocar codigo
  investigalo y propón diseños con soporte para NaN, OpenAI y Anthropic basado en lo que ya tenemos"
- L2 (user, verbatim): "Usa los iconos reales de OpenAI y Anthropic" (provider-meters/03 tabs;
  resolved, then propagated to 01 and 02).
- L3 (handoff, verbatim): "Implement the design artboard design/provider-meters/03-pestanas-con-medidores.html"
  — chose artboard 03 ("Pestañas con medidores") over 01 and 02.

- L4 (verification, this session): node --test 36/36; python unittest 140 OK (6 skipped); sync-refresh-bundle --check clean; standalone install parses with providers.js, nan.png, openai.svg, anthropic.svg. Slice boundary: 2 commits, 1692 authored lines — larger than the ~400-line unit (UI + data layer shipped together because the widget is one behavior); delivery shape (single PR or chained) left to the human. Handoff implemented without previewUrl (app runs on the user's Windows box).

- L5 (user + rename): the helper `nan-credits.js` now covers three providers, so it is `providers.js` (+ `providers.test.mjs`); the script's RETIRED map drops the old file from clones installed before the rename instead of refusing. All suites green (node 36/36, unittest 141 OK / 6 skipped, bundle in sync).
