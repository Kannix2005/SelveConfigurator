# Selve Configurator

[![Version](https://img.shields.io/github/v/release/Kannix2005/SelveConfigurator)](https://github.com/Kannix2005/SelveConfigurator/releases)

A Home Assistant add-on for setting up and maintaining a Selve USB-RF gateway from the browser: search for
and save commeo actuators, name them, build groups, teach in sensors and senders, manage IVEO channels and
the sensor simulation, and look at the gateway's settings.

It appears in the Home Assistant sidebar, follows the active Home Assistant theme and speaks German and
English.

![The actuators page](docs/screenshot.png)

## Requirements

- Home Assistant OS or Supervised (add-ons are required)
- The integration **Selve NG** ([homeassistant-selve](https://github.com/Kannix2005/homeassistant-selve)),
  version **3.4.2 or newer**, set up with your gateway. The add-on has no connection of its own to the
  gateway; everything goes through the integration, so both always see the same state.

## Installation

1. In Home Assistant: **Settings → Add-ons → Add-on Store → ⋮ → Repositories**
2. Add `https://github.com/Kannix2005/SelveConfigurator`
3. Install **Selve Configurator**, start it and open **Selve** in the sidebar

How to use it, and what the option *Direct access without login* does, is described in [DOCS.md](DOCS.md).

## How it works

```
Browser ──► add-on backend (run.py, aiohttp) ──► Home Assistant ──► Selve NG ──► gateway
   ▲                                                  │
   └──────── log, live events (websocket) ◄───────────┘
```

- `run.py` forwards calls to the services of the integration (`selve.*`) and passes their answers and
  errors on unchanged. It only forwards services it knows, and only answers Home Assistant's ingress proxy
  unless direct access is switched on.
- `frontend-src/` is a Vue 3 / Quasar single-page app. What the numbers of the gateway protocol mean
  (units, states, limits) lives in `frontend-src/src/selve.js`, texts in `frontend-src/src/i18n/`.

## Development

```bash
pip install -r requirements.txt
python dev/fake_ha.py                                         # simulated Home Assistant + gateway on :8123
HA_URL=http://127.0.0.1:8123 HA_TOKEN=x python run.py          # backend on :8199
cd frontend-src && npm ci && npm run build                     # run.py serves frontend-src/dist/spa
```

`npm run dev` starts the frontend with hot reload and proxies `/api` to the backend.

Tests: `python -m unittest discover tests` (backend against the simulated gateway) and
`cd frontend-src && npm test` (protocol values, translations).

To try it against a real Home Assistant, point `HA_URL` to it and put a long-lived access token into
`HA_TOKEN`. Never commit a token.
