# credits-footer-restart — the provider meters must appear on a cold start

Feature branch `fix/credits-footer-restart`. Small bugfix; the meters block in the sidebar
footer vanished on restart because the brand copy of the mod won `due()` and the footer never
adopted the shared cache.

## Specs

- **S1** — "cuando cierro herdr-app se pierde la seccion donde mostramos el consumo de las
  suscripciones [Image#1] para que vuelva a aparecer es necesario cambiar el layout en settings
  [Image#2]": after closing and reopening herdr-app, the footer block (provider tabs + the active
  provider's meter panel above Settings) is drawn from the shared cache without touching the
  layout in Settings, and it stays in sync when the active tab or the readings change.
- **S2** — Only the copy the layout marks with `props.footer` polls the usage endpoints and owns
  the 60 s timer and the footer resize; the brand copy of the same mod draws no meters and does
  not consume the interval.
- **S3** — Everything shipped keeps working: `node --test
  mods/workspace-chrome-green/providers.test.mjs`, `python3 -m unittest discover -s tests`,
  `python3 tools/sync-refresh-bundle.py --check` clean, and the reference clone
  `mods/workspace-chrome-green/main.js` equals what the patcher generates.

## Tasks

- T1 — RED: `footerCopy` test in `mods/workspace-chrome-green/providers.test.mjs` and the
  footer-only polling assertions in `tests/test_refresh_mod_clones.py` (S1, S2, S3).
- T2 — `footerCopy` in `providers.js`; footer-only polling in the clone patch
  (`refresh-mod-clones.py` `CREDITS_METHODS` + import) and the reference clone `main.js`;
  bundle sync (S1-S3) — commit: pending
- T3 — docs (`docs/guia-tecnica.md`), full suites, bundle check (S3) — commit: pending

## Log

- L1 (user, verbatim): "cuando cierro herdr-app se pierde la seccion donde mostramos el consumo
  de las suscripciones [Image#1] para que vuelva a aparecer es necesario cambiar el layout en
  settings [Image#2]"
- L2 (diagnosis, explorer): two mounts of the mod (`brand` and `sidebar-footer`,
  `layouts/my-green.json:16-20` and `:53-60`) share one module; brand, mounted first, spends
  `due()` (`providers.js:20-25`) in `refreshCredits` before reading anything, the footer's own
  `init` then returns at the `due()` gate and only ever read `shared(CREDITS_KEY/OTHER)` once at
  init (`main.js:30-32`). A Settings layout change remounts the block and re-reads the cache,
  which is why it came back then.
