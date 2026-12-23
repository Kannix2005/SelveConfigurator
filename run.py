"""Selve Configurator backend.

Serves the web UI and forwards its calls to the services of the Home Assistant
integration "Selve NG" (domain ``selve``). It holds no gateway logic of its own:
the integration talks to the gateway, the UI knows the protocol's meaning.
"""
import asyncio
import ipaddress
import json
import logging
import os
import re
import time
from collections import deque
from pathlib import Path
from urllib.parse import urlsplit

from aiohttp import ClientError, ClientSession, ClientTimeout, WSMsgType, web

_LOGGER = logging.getLogger("selve_configurator")

ROOT = Path(__file__).parent
PORT = 8199
# Home Assistant's ingress proxy; the only peer allowed unless direct access is on.
INGRESS_PROXY = "172.30.32.2"
OPTIONS_FILE = Path("/data/options.json")
CALL_TIMEOUT = 45
# A restart only answers once the gateway is back.
SLOW_CALLS = {"reset": 90, "factory_reset_gateway": 120}
LOG_SIZE = 500
MAX_BODY = 64 * 1024
# Older versions of the integration cannot write the members of a group as this add-on sends
# them: 3.4.x rejects the list, 3.3.x would take it and write other actuators.
GROUP_WRITE_SINCE = (3, 4, 2)
# Names of this server that no public DNS entry can have. With direct access a foreign
# website could otherwise point its own name at this address and act as the user.
LOCAL_SUFFIXES = (".local", ".home.arpa", ".internal")

# Services of the integration the UI may call. Not listed on purpose:
# firmware_update / firmware_get_version (no such gateway methods),
# command_result (sent by the gateway on its own, cannot be queried),
# device_set_value / _target_value / _state (only change the integration's cache)
# and get_temperature (not in the specification).
SERVICES = frozenset("""
ping_gateway gateway_state get_gateway_firmware_version get_gateway_serial get_gateway_spec
reset factory_reset_gateway set_led get_led update_all_devices set_forward get_forward
set_events get_events get_duty get_rf set_duty set_rf
device_scan_start device_scan_stop device_scan_result device_save device_get_ids
device_get_info device_get_values device_set_function device_set_label device_set_type
device_delete device_write_manual device_update_values
device_move_up device_move_down device_move_pos1 device_move_pos2 device_move_pos
device_move_stop device_move_step_up device_move_step_down device_save_pos1 device_save_pos2
group_read group_write group_get_ids group_delete group_move_up group_move_down group_stop
iveo_set_repeater iveo_get_repeater iveo_set_label iveo_set_type iveo_get_type iveo_get_ids
iveo_factory_reset iveo_teach iveo_learn iveo_command_manual iveo_command_automatic
iveo_command_result
sensor_teach_start sensor_teach_stop sensor_teach_result sensor_get_ids sensor_get_info
sensor_get_values sensor_set_label sensor_delete sensor_write_manual sensor_update_values
sender_teach_start sender_teach_stop sender_teach_result sender_get_ids sender_get_info
sender_get_values sender_set_label sender_delete sender_write_manual sender_update_values
sensim_get_ids sensim_get_config sensim_set_config sensim_get_values sensim_set_values
sensim_set_label sensim_drive sensim_store sensim_delete sensim_factory sensim_get_test
sensim_set_test
""".split())
# Registered without a response in the integration; asking for one is rejected.
NO_RESPONSE = frozenset({"update_all_devices"})


class Backend:
    """Configuration and state of one running configurator."""

    def __init__(self, ha_url: str, ha_token: str, supervised: bool, direct_access: bool, frontend: Path):
        self.ha_url, self.ha_token = ha_url.rstrip("/"), ha_token
        # Without a Supervisor (development) there is no ingress proxy to restrict to.
        self.supervised = supervised
        self.direct_access = direct_access
        self.frontend = frontend
        self.version = _version()
        self.session: ClientSession | None = None
        self.log: deque = deque(maxlen=LOG_SIZE)
        self.seq = 0
        self.events_connected = False


BACKEND = web.AppKey("backend", Backend)


class CallError(Exception):
    """A call that did not do what was asked; ``kind`` tells the UI why."""

    def __init__(self, status: int, kind: str, message: str):
        super().__init__(message)
        self.status, self.kind, self.message = status, kind, message

    def as_dict(self) -> dict:
        return {"ok": False, "kind": self.kind, "error": self.message}


def _message(body: str) -> str:
    """The reason Home Assistant gives, empty if it gives none."""
    try:
        return str(json.loads(body)["message"])
    except (ValueError, KeyError, TypeError):
        return ""


async def call_service(app: Backend, service: str, data: dict | None) -> dict:
    """Call selve.<service> and return its response, or raise CallError."""
    if service not in SERVICES:
        raise CallError(404, "unknown_service", f"Unknown service: {service}")
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise CallError(400, "invalid", "The data of a call has to be a JSON object")
    url = f"{app.ha_url}/api/services/selve/{service}"
    if service not in NO_RESPONSE:
        url += "?return_response"
    started = time.monotonic()
    try:
        result = await (_write_group if service == "group_write" else _post)(app, service, url, data)
    except CallError as err:
        _record(app, "call", service, data, started, error=err)
        raise
    _record(app, "call", service, data, started, result=result)
    return result


async def _write_group(app, service: str, url: str, data: dict) -> dict:
    version = await _integration_version(app)
    if version is not None and version < GROUP_WRITE_SINCE:
        raise CallError(502, "integration", "Selve NG is older than 3.4.2")
    try:
        return await _post(app, service, url, data)
    except CallError as err:
        # 3.4.0 and 3.4.1 want a string and answer a list with a bare 400.
        if version is None and err.kind == "invalid" and not err.message and isinstance(data.get("ids"), list):
            raise CallError(502, "integration", "Selve NG is older than 3.4.2") from err
        raise


async def _integration_version(app) -> tuple | None:
    """The version of the integration, None if Home Assistant does not tell."""
    async def ask():
        async with app.session.ws_connect(_websocket_url(app)) as ws:
            await _authenticate(app, ws)
            await ws.send_json({"id": 1, "type": "manifest/get", "integration": "selve"})
            return (await ws.receive_json())["result"]["version"]

    try:
        version = await asyncio.wait_for(ask(), 10)
        found = re.match(r"(\d+)\.(\d+)\.(\d+)", str(version))
        return tuple(map(int, found.groups())) if found else None
    except (ClientError, asyncio.TimeoutError, ConnectionError, ValueError, KeyError, TypeError) as err:
        _LOGGER.debug("Version of Selve NG unknown: %r", err)
        return None


async def _post(app, service: str, url: str, data: dict) -> dict:
    headers = {"Authorization": f"Bearer {app.ha_token}"}
    timeout = ClientTimeout(total=SLOW_CALLS.get(service, CALL_TIMEOUT))
    try:
        async with app.session.post(url, json=data, headers=headers, timeout=timeout) as resp:
            status, body = resp.status, await resp.text()
    except (ClientError, asyncio.TimeoutError) as err:
        raise CallError(502, "unreachable", f"Home Assistant did not answer: {err or type(err).__name__}") from err
    if status in (401, 403):
        raise CallError(502, "auth", "Home Assistant rejected the add-on's access token")
    if status in (502, 503, 504):
        raise CallError(502, "unreachable", f"Home Assistant is not available (HTTP {status})")
    if status == 400:
        message = _message(body)
        # Without a reason it is an unknown service or data of the wrong shape.
        if not message and not await _service_exists(app, service):
            raise CallError(502, "integration", f"Home Assistant has no service selve.{service}")
        raise CallError(400, "invalid", message)
    if status >= 400:
        raise CallError(502, "gateway", _message(body))
    if service in NO_RESPONSE:
        return {}
    try:
        result = json.loads(body)["service_response"]
    except (ValueError, KeyError, TypeError):
        result = None
    if not isinstance(result, dict):
        raise CallError(502, "gateway", "Home Assistant sent no readable answer")
    # The integration reports what the gateway refused or did not answer as False or None.
    if ("state" in result and (result["state"] is False or result["state"] is None)) or result.get("version") is False:
        raise CallError(502, "refused", "The gateway did not carry out the command")
    return result


async def _service_exists(app, service: str) -> bool:
    """Whether Home Assistant knows selve.<service>; True if that cannot be found out."""
    try:
        async with app.session.get(f"{app.ha_url}/api/services",
                                   headers={"Authorization": f"Bearer {app.ha_token}"}) as resp:
            domains = await resp.json()
        return any(d["domain"] == "selve" and service in d["services"] for d in domains)
    except (ClientError, asyncio.TimeoutError, ValueError, KeyError, TypeError):
        return True


def _record(app, kind, name, data, started=None, result=None, error=None) -> None:
    app.seq += 1
    app.log.append({
        "seq": app.seq,
        "time": time.time(),
        "kind": kind,
        "name": name,
        "data": data,
        "ms": None if started is None else round((time.monotonic() - started) * 1000),
        "ok": error is None,
        "result": result,
        "error": None if error is None else error.message,
    })


# --- HTTP handlers -------------------------------------------------------------

async def _json_body(request: web.Request):
    if not request.can_read_body:
        return None
    try:
        return await request.json()
    except (ValueError, RecursionError) as err:
        raise web.HTTPBadRequest(text="Invalid JSON") from err


async def handle_call(request: web.Request) -> web.Response:
    try:
        result = await call_service(request.app[BACKEND], request.match_info["service"], await _json_body(request))
    except CallError as err:
        return web.json_response(err.as_dict(), status=err.status)
    return web.json_response({"ok": True, "result": result})


async def handle_batch(request: web.Request) -> web.Response:
    """Several calls at once; each entry answers for itself."""
    calls = await _json_body(request)
    if not isinstance(calls, list) or len(calls) > 200:
        raise web.HTTPBadRequest(text="Expected a list of calls")

    async def one(entry):
        try:
            if not isinstance(entry, dict):
                raise CallError(400, "invalid", "A call has to be a JSON object")
            return {"ok": True, "result": await call_service(
                request.app[BACKEND], str(entry.get("service")), entry.get("data"))}
        except CallError as err:
            return err.as_dict()

    return web.json_response(await asyncio.gather(*(one(c) for c in calls)))


async def handle_log(request: web.Request) -> web.Response:
    try:
        since = int(request.query.get("since", 0))
    except ValueError:
        since = 0
    app = request.app[BACKEND]
    return web.json_response({
        "seq": app.seq,
        "events_connected": app.events_connected,
        "entries": [e for e in app.log if e["seq"] > since],
    })


async def handle_log_clear(request: web.Request) -> web.Response:
    request.app[BACKEND].log.clear()
    return web.json_response({"ok": True})


async def handle_info(request: web.Request) -> web.Response:
    return web.json_response({
        "version": request.app[BACKEND].version,
        "direct_access": request.app[BACKEND].direct_access,
    })


async def handle_index(request: web.Request) -> web.StreamResponse:
    index = request.app[BACKEND].frontend / "index.html"
    if not index.is_file():
        raise web.HTTPNotFound(text="Frontend is not built")
    return web.FileResponse(index, headers={"Cache-Control": "no-cache"})


def _local_name(host: str) -> bool:
    """An IP address or a name that only exists in the local network."""
    name = (urlsplit("//" + host).hostname or "").rstrip(".")
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        return bool(name) and ("." not in name or name.endswith(LOCAL_SUFFIXES))


@web.middleware
async def guard(request: web.Request, handler):
    app = request.app[BACKEND]
    if request.remote != INGRESS_PROXY:  # the ingress proxy has checked the Home Assistant login
        if app.supervised and not app.direct_access:
            raise web.HTTPForbidden(text="Open the Selve Configurator from the Home Assistant sidebar.")
        origin = request.headers.get("Origin")
        if not _local_name(request.host) or (origin and urlsplit(origin).netloc != request.host):
            raise web.HTTPForbidden(text="Open the Selve Configurator by IP address or a local name.")
    # A foreign web page can send a form post, but not JSON, without asking first.
    if request.method not in ("GET", "HEAD") and request.content_type != "application/json":
        raise web.HTTPUnsupportedMediaType(text="application/json required")
    return await handler(request)


# --- gateway events ------------------------------------------------------------

def _websocket_url(app: Backend) -> str:
    return app.ha_url.replace("http", "ws", 1) + ("/websocket" if app.supervised else "/api/websocket")


async def _authenticate(app: Backend, ws) -> None:
    await ws.receive_json()
    await ws.send_json({"type": "auth", "access_token": app.ha_token})
    if (await ws.receive_json()).get("type") != "auth_ok":
        raise ConnectionError("authentication failed")


async def _listen_events(app: Backend) -> None:
    """Record the integration's ``selve_event`` bus events for the log view."""
    while True:
        try:
            async with app.session.ws_connect(_websocket_url(app), heartbeat=30) as ws:
                await _authenticate(app, ws)
                await ws.send_json({"id": 1, "type": "subscribe_events", "event_type": "selve_event"})
                if not (await ws.receive_json()).get("success"):
                    raise ConnectionError("subscription refused")
                app.events_connected = True
                async for msg in ws:
                    if msg.type != WSMsgType.TEXT:
                        continue
                    payload = json.loads(msg.data)
                    if payload.get("type") == "event":
                        data = dict(payload["event"].get("data") or {})
                        data.pop("device_id", None)
                        _record(app, "event", str(data.pop("type", "event")), data)
        except asyncio.CancelledError:
            raise
        except Exception as err:  # keep trying; the log view shows the state
            _LOGGER.debug("Event stream ended: %s", err)
        app.events_connected = False
        await asyncio.sleep(10)


async def _lifecycle(app: web.Application):
    backend = app[BACKEND]
    backend.session = ClientSession(timeout=ClientTimeout(total=CALL_TIMEOUT))
    listener = asyncio.create_task(_listen_events(backend))
    yield
    listener.cancel()
    await asyncio.gather(listener, return_exceptions=True)
    await backend.session.close()


# --- setup ---------------------------------------------------------------------

def _version() -> str:
    try:
        for line in (ROOT / "config.yaml").read_text(encoding="utf-8").splitlines():
            if line.startswith("version:"):
                return line.split(":", 1)[1].strip().strip('"')
    except OSError:
        pass
    return "dev"


def _options() -> dict:
    try:
        return json.loads(OPTIONS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _frontend_dir() -> Path:
    """The built frontend: ./frontend in the image, the build output in a checkout."""
    checkout = ROOT / "frontend-src" / "dist" / "spa"
    return checkout if checkout.is_dir() else ROOT / "frontend"


def create_app(ha_url: str | None = None, ha_token: str | None = None,
               frontend: Path | None = None, direct_access: bool | None = None) -> web.Application:
    ha_url = ha_url or os.environ.get("HA_URL")  # only given for development and tests
    backend = Backend(
        ha_url=ha_url or "http://supervisor/core",
        ha_token=ha_token or os.environ.get("SUPERVISOR_TOKEN") or os.environ.get("HA_TOKEN", ""),
        supervised=not ha_url,
        direct_access=bool(_options().get("direct_access")) if direct_access is None else direct_access,
        frontend=frontend or _frontend_dir(),
    )
    app = web.Application(middlewares=[guard], client_max_size=MAX_BODY)
    app[BACKEND] = backend
    app.cleanup_ctx.append(_lifecycle)
    app.router.add_post("/api/call/{service}", handle_call)
    app.router.add_post("/api/batch", handle_batch)
    app.router.add_get("/api/log", handle_log)
    app.router.add_post("/api/log/clear", handle_log_clear)
    app.router.add_get("/api/info", handle_info)
    app.router.add_get("/", handle_index)
    if backend.frontend.is_dir():
        app.router.add_static("/", backend.frontend)
    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    # No access log: the UI asks every few seconds while a page with a search or the log is open.
    web.run_app(create_app(), host="0.0.0.0", port=PORT, access_log=None)
