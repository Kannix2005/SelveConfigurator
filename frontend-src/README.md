# Selve Configurator (frontend)

Vue 3 / Quasar single-page app of the add-on. How to run it together with the backend and a simulated
gateway is described in the [README of the repository](../README.md#development).

```bash
npm ci
npm run dev     # hot reload, proxies /api to the backend on :8199
npm run build   # output in dist/spa, served by ../run.py
npm run lint
npm test        # protocol values and translations
```

- `src/selve.js` – what the values of the gateway protocol mean (units, states, limits); tested
- `src/api.js`, `src/data.js` – calls to the backend and the gateway's tables as plain objects
- `src/actions.js` – confirmations, messages and loading, used by every page
- `src/i18n/` – German and English texts, one file per page
- `src/theme.js`, `src/css/app.scss` – look, following the Home Assistant theme
