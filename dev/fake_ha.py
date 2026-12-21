"""A stand-in for Home Assistant with the "Selve NG" integration.

Answers the service calls the configurator makes, with the same response
shapes as the integration, from an in-memory gateway. For development,
tests and screenshots; no hardware involved.

    python dev/fake_ha.py            # listens on 127.0.0.1:8123
    HA_URL=http://127.0.0.1:8123 HA_TOKEN=x python run.py
"""
import asyncio
import inspect
import json
import re
import time

from aiohttp import WSMsgType, web

FORBIDDEN = set("&<>\"'")
VALUES = {"movementState": 1, "value": 0, "targetValue": 0, "unreachable": False,
          "overload": False, "obstructed": False, "alarm": False, "lostSensor": False,
          "automaticMode": True, "gatewayNotLearned": False, "windAlarm": False,
          "rainAlarm": False, "freezingAlarm": False, "dayMode": 3}
SENSOR_VALUES = {"wind_digital": 1, "rain_digital": 1, "temp_digital": 1, "light_digital": 3,
                 "sensor_state": 1, "temp_analog": 117, "wind_analog": 9, "sun_1_analog": 64,
                 "day_light_analog": 250, "sun_2_analog": -1, "sun_3_analog": -1}


class Invalid(Exception):
    """Rejected input: HTTP 400 like a ServiceValidationError."""


class Unknown(Exception):
    """No such service, or data of the wrong shape: Home Assistant answers 400 without a reason."""


class Failed(Exception):
    """No valid answer from the gateway: HTTP 500 like a HomeAssistantError."""


def _label(text) -> str:
    text = str(text)
    if len(text.encode()) > 23:
        raise Invalid("Label is too long (max. 23 bytes)")
    if FORBIDDEN & set(text):
        raise Invalid("Label contains characters the gateway cannot store")
    return text


class Gateway:
    def __init__(self):
        def dev(name, address, kind=1, **values):
            return {"name": name, "rfAddress": str(address), "deviceType": kind, "state": 1,
                    "values": {**VALUES, **values}}
        self.devices = {
            0: dev("Schlafzimmer", 327070), 1: dev("Büro", 331422, value=100, targetValue=100),
            2: dev("Terrassentür", 402114, value=38, targetValue=38),
            3: dev("Markise", 418800, kind=3, windAlarm=True),
            4: dev("Wohnzimmer", 455002, obstructed=True, value=61, targetValue=100),
            5: dev("Badezimmer", 475226, unreachable=True, value=None, targetValue=None),
            9: dev("Flurlicht", 480113, kind=4, value=100, targetValue=100, automaticMode=False),
        }
        self.iveo = {5: {"name": "Küche", "activity": True, "device_type": 1},
                     6: {"name": "Garage", "activity": True, "device_type": 0}}
        self.groups = {0: {"name": "Alle Rollläden", "ids": [0, 1, 2, 4, 5]},
                       1: {"name": "Südseite", "ids": [2, 3]}}
        self.sensors = {0: {"name": "Wetterstation", "rf_address": "14620584", "values": dict(SENSOR_VALUES)},
                        1: {"name": "Windwächter", "rf_address": "14620590", "values": {
                            **SENSOR_VALUES, "wind_digital": 2, "rain_digital": 0, "temp_digital": 0,
                            "light_digital": 0, "sensor_state": 2, "temp_analog": -1, "wind_analog": 31,
                            "sun_1_analog": -1, "day_light_analog": -1}}}
        self.senders = {0: {"name": "Handsender", "rf_address": "8389915", "rf_channel": 1,
                            "rf_reset_count": 130, "last_event": 3},
                        1: {"name": "Wandsender Flur", "rf_address": "8390210", "rf_channel": 0,
                            "rf_reset_count": 12, "last_event": 0}}
        self.sensim = {0: {"name": "KNX-Wetter", "activity": True, "test_mode": 0, "actors": [3],
                           "values": {"wind_digital": 1, "rain_digital": 2, "temp_digital": 1,
                                      "light_digital": 4, "temp_analog": 124, "wind_analog": 14,
                                      "sun_1_analog": 180, "day_light_analog": -1,
                                      "sun_2_analog": -1, "sun_3_analog": -1}}}
        self.led, self.forward, self.repeater = 1, 1, "NONE"
        self.events = {"eventDevice": True, "eventSensor": True, "eventSender": True,
                       "eventLogging": True, "eventDuty": True}
        self.duty = {"dutyMode": 0, "rfTraffic": 4}
        self.rf = {"netAddress": 45970, "resetCount": 129, "rfBaseId": 15777088,
                   "sensorNetAddress": 45970, "rfSensorId": 14620584, "iveoResetCount": 1,
                   "rfIveoId": 62976}
        self.started = {}          # scan / teach: name -> start time
        self.iveo_result = {"command": "STOP", "state": "IDLE", "executed_ids": []}
        self.fail = {}             # service -> "refused" | "failed" | "invalid"
        self.calls = []            # (service, data) of every call, for tests
        self.listeners = set()     # websocket connections subscribed to events

    # --- helpers ---------------------------------------------------------------
    def _get(self, table, data, what):
        try:
            return table[int(data["id"])]
        except KeyError as err:
            raise Failed(f"No valid answer from the Selve gateway ({what})") from err

    def _device(self, data):
        if data.get("type") == "IVEO":
            table, what = self.iveo, "IVEO"
        else:
            table, what = self.devices, "DEVICE"
        if int(data["id"]) not in table:
            raise Invalid(f"No Selve device with id {data['id']} of type {what}")
        return table[int(data["id"])]

    def _free(self, table, limit):
        return next(i for i in range(limit) if i not in table)

    def _elapsed(self, name):
        return time.monotonic() - self.started[name] if name in self.started else None

    def _settle(self, device):
        """Movement ends after a short while."""
        values = device["values"]
        if values["movementState"] in (2, 3) and time.monotonic() >= values.get("_until", 0):
            values["movementState"], values["value"] = 1, values["targetValue"]

    def _drive(self, data, state, target):
        device = self._device(data)
        if data.get("type") == "IVEO":
            return True
        device["values"].update(movementState=state, targetValue=target, _until=time.monotonic() + 3)
        return True

    def emit(self, kind, **data):
        payload = {"type": "event", "id": 1, "event": {
            "event_type": "selve_event", "data": {"device_id": "GW-USB-00F0FAKE", "type": kind, **data}}}
        for ws in list(self.listeners):
            asyncio.ensure_future(ws.send_json(payload))

    # --- services --------------------------------------------------------------
    def handle(self, service, d):  # noqa: C901 - one flat table of small cases
        ok = {"state": True}
        match service:
            case "ping_gateway" | "reset" | "factory_reset_gateway" | "update_all_devices":
                return ok
            case "gateway_state": return {"state": 3}
            case "get_gateway_firmware_version": return {"version": "24.6.4.2"}
            case "get_gateway_serial": return {"state": "GW-USB-00F0FAKE"}
            case "get_gateway_spec": return {"state": "2.0"}
            case "get_led": return {"state": self.led}
            case "set_led": self.led = int(bool(d.get("state", True))); return {"state": self.led}
            case "get_forward": return {"forwarding": self.forward}
            case "set_forward": self.forward = int(bool(d.get("state", True))); return ok
            case "get_events": return dict(self.events)
            case "set_events":
                for key in self.events:
                    self.events[key] = bool(d.get("event_" + key[5:].lower(), True))
                return ok
            case "get_duty": return dict(self.duty)
            case "set_duty": self.duty["dutyMode"] = int(d["mode"]); return ok
            case "get_rf":
                return {**self.rf, "parameters": [["int", str(v)] for v in self.rf.values()]}
            case "set_rf":
                self.rf.update(netAddress=int(d["net_address"]), resetCount=int(d["reset_count"]))
                return ok

            # devices (commeo)
            case "device_get_ids": return {"state": sorted(self.devices)}
            case "device_get_info":
                device = self._get(self.devices, d, service)
                return {k: device[k] for k in ("name", "rfAddress", "deviceType", "state")}
            case "device_get_values":
                device = self._get(self.devices, d, service)
                self._settle(device)
                return {k: v for k, v in device["values"].items() if not k.startswith("_")}
            case "device_update_values": self._get(self.devices, d, service); return ok
            case "device_set_label": self._get(self.devices, d, service)["name"] = _label(d["label"]); return ok
            case "device_set_type":
                self._get(self.devices, d, service)["deviceType"] = DEVICE_TYPES.index(d["type"]); return ok
            case "device_set_function": self._get(self.devices, d, service); return ok
            case "device_delete": self._get(self.devices, d, service); del self.devices[int(d["id"])]; return ok
            case "device_write_manual":
                if int(d["id"]) in self.devices:
                    return {"state": False}
                self.devices[int(d["id"])] = {
                    "name": _label(d["name"]), "rfAddress": str(int(d["address"])),
                    "deviceType": DEVICE_TYPES.index(d["type"]), "state": 1, "values": dict(VALUES)}
                return ok
            case "device_scan_start": self.started["scan"] = time.monotonic(); return ok
            case "device_scan_stop":
                self.started.pop("scan", None)
                self.devices = {i: v for i, v in self.devices.items() if v["state"] != 2}
                return ok
            case "device_scan_result":
                t = self._elapsed("scan")
                if t is None:
                    return {"foundIds": [], "noNewDevices": 0, "scanState": 0}
                if t < 3:
                    return {"foundIds": [], "noNewDevices": 0, "scanState": 1 if t < 2 else 2}
                found = [i for i, v in self.devices.items() if v["state"] == 2]
                if not found:
                    for _ in range(2):
                        new = self._free(self.devices, 64)
                        self.devices[new] = {"name": f"Aktor {new}", "rfAddress": str(500100 + new),
                                             "deviceType": 1, "state": 2, "values": dict(VALUES)}
                        found.append(new)
                return {"foundIds": found, "noNewDevices": len(found), "scanState": 3}
            case "device_save": self._get(self.devices, d, service)["state"] = 1; return ok
            case "device_move_up": self._drive(d, 2, 0); return ok
            case "device_move_down": self._drive(d, 3, 100); return ok
            case "device_move_stop":
                device = self._device(d)
                if "values" in device:
                    device["values"]["movementState"] = 1
                return ok
            case "device_move_pos1": self._drive(d, 3, 50); return ok
            case "device_move_pos2": self._drive(d, 3, 80); return ok
            case "device_move_pos" | "device_move_step_up" | "device_move_step_down" \
                    | "device_save_pos1" | "device_save_pos2":
                if d.get("type") == "IVEO":
                    raise Invalid("Type IVEO is not supported by this service, use DEVICE or COMMEO")
                if service == "device_move_pos":
                    self._drive(d, 3, int(d.get("position", 0)))
                else:
                    self._device(d)
                return ok

            # groups
            case "group_get_ids": return {"ids": sorted(self.groups)}
            case "group_read":
                group = self._get(self.groups, d, service)
                return {"id": int(d["id"]), "mask": "", "ids": group["ids"], "name": group["name"]}
            case "group_write":
                ids = d["ids"]
                if isinstance(ids, str):
                    ids = [int(x) for x in ids.split(",") if x.strip()]
                self.groups[int(d["id"])] = {"name": _label(d["name"]), "ids": sorted(set(ids))}
                return ok
            case "group_delete": self._get(self.groups, d, service); del self.groups[int(d["id"])]; return ok
            case "group_move_up" | "group_move_down" | "group_stop":
                if int(d["id"]) not in self.groups:
                    raise Invalid(f"No Selve device with id {d['id']} of type GROUP")
                state, target = {"group_move_up": (2, 0), "group_move_down": (3, 100)}.get(service, (1, None))
                for member in self.groups[int(d["id"])]["ids"]:
                    values = self.devices.get(member, {}).get("values")
                    if values and target is not None:
                        values.update(movementState=state, targetValue=target, _until=time.monotonic() + 3)
                    elif values:
                        values["movementState"] = 1
                return ok

            # iveo
            case "iveo_get_ids": return {"ids": sorted(self.iveo)}
            case "iveo_get_type":
                return dict(self._get(self.iveo, d, service))
            case "iveo_set_type":
                entry = self.iveo.setdefault(int(d["id"]), {"name": "", "activity": False, "device_type": 0})
                entry.update(activity=bool(int(d["activity"])), device_type=DEVICE_TYPES.index(d["type"]))
                if not entry["activity"]:
                    del self.iveo[int(d["id"])]
                return ok
            case "iveo_set_label": self._get(self.iveo, d, service)["name"] = _label(d["label"]); return ok
            case "iveo_factory_reset": self.iveo.pop(int(d["id"]), None); return ok
            case "iveo_teach" | "iveo_learn":
                self.iveo_result = {"command": "TEACHTELEGRAMSENT" if service == "iveo_teach"
                                    else "LEARNTELEGRAMSENT", "state": "IDLE", "executed_ids": [int(d["id"])]}
                return ok
            case "iveo_command_manual" | "iveo_command_automatic":
                self._get(self.iveo, d, service)
                self.iveo_result = {"command": d.get("command", "STOP"), "state": "IDLE",
                                    "executed_ids": [int(d["id"])]}
                return ok
            case "iveo_command_result": return dict(self.iveo_result)
            case "iveo_get_repeater": return {"repeater_state": self.repeater}
            case "iveo_set_repeater": self.repeater = d["config"]; return ok

            # sensors
            case "sensor_get_ids": return {"ids": sorted(self.sensors)}
            case "sensor_get_info":
                sensor = self._get(self.sensors, d, service)
                return {"name": sensor["name"], "rf_address": sensor["rf_address"]}
            case "sensor_get_values": return dict(self._get(self.sensors, d, service)["values"])
            case "sensor_update_values": self._get(self.sensors, d, service); return ok
            case "sensor_set_label": self._get(self.sensors, d, service)["name"] = _label(d["label"]); return ok
            case "sensor_delete": self._get(self.sensors, d, service); del self.sensors[int(d["id"])]; return ok
            case "sensor_write_manual":
                self.sensors[int(d["id"])] = {"name": _label(d["name"]), "rf_address": str(int(d["address"])),
                                              "values": dict(SENSOR_VALUES)}
                return ok
            case "sensor_teach_start": self.started["sensor"] = time.monotonic(); return ok
            case "sensor_teach_stop": self.started.pop("sensor", None); return ok
            case "sensor_teach_result":
                t = self._elapsed("sensor")
                if t is None:
                    return {"teach_state": 0, "time_left": 0, "found_id": -1}
                if t < 3:
                    return {"teach_state": 1, "time_left": int(240 - t), "found_id": -1}
                new = self.started.setdefault("sensor_id", self._free(self.sensors, 8))
                self.sensors.setdefault(new, {"name": f"Sensor {new}", "rf_address": str(14620600 + new),
                                              "values": dict(SENSOR_VALUES)})
                return {"teach_state": 2, "time_left": int(240 - t), "found_id": new}

            # senders
            case "sender_get_ids": return {"ids": sorted(self.senders)}
            case "sender_get_info":
                sender = self._get(self.senders, d, service)
                return {k: sender[k] for k in ("name", "rf_address", "rf_channel", "rf_reset_count")}
            case "sender_get_values": return {"last_event": self._get(self.senders, d, service)["last_event"]}
            case "sender_update_values": self._get(self.senders, d, service); return ok
            case "sender_set_label": self._get(self.senders, d, service)["name"] = _label(d["label"]); return ok
            case "sender_delete": self._get(self.senders, d, service); del self.senders[int(d["id"])]; return ok
            case "sender_write_manual":
                self.senders[int(d["id"])] = {
                    "name": _label(d["name"]), "rf_address": str(int(d["address"])),
                    "rf_channel": int(d["channel"]), "rf_reset_count": int(d["reset_count"]), "last_event": 0}
                return ok
            case "sender_teach_start": self.started["sender"] = time.monotonic(); return ok
            case "sender_teach_stop": self.started.pop("sender", None); return ok
            case "sender_teach_result":
                t = self._elapsed("sender")
                if t is None:
                    return {"name": "", "teach_state": 0, "time_left": 0, "sender_id": 0, "sender_event": 0}
                if t < 3:
                    return {"name": "", "teach_state": 1, "time_left": int(240 - t), "sender_id": 0,
                            "sender_event": 12 if t > 1.5 else 0}
                new = self.started.setdefault("sender_id", self._free(self.senders, 63))
                self.senders.setdefault(new, {"name": f"Sender {new}", "rf_address": str(8390300 + new),
                                              "rf_channel": 2, "rf_reset_count": 1, "last_event": 12})
                return {"name": self.senders[new]["name"], "teach_state": 2, "time_left": int(240 - t),
                        "sender_id": new, "sender_event": 12}

            # sensor simulation
            case "sensim_get_ids": return {"ids": sorted(self.sensim)}
            case "sensim_get_config":
                sim = self._get(self.sensim, d, service)
                return {"name": sim["name"], "sensim_id": int(d["id"]), "activity": sim["activity"]}
            case "sensim_set_config":
                sim = self.sensim.setdefault(int(d["id"]), {
                    "name": f"SenSim {d['id']}", "activity": False, "test_mode": 0, "actors": [],
                    "values": {k: (-1 if k.endswith("analog") else 0) for k in self.sensim_keys()}})
                sim["activity"] = bool(d["activity"])
                return ok
            case "sensim_get_values": return dict(self._get(self.sensim, d, service)["values"])
            case "sensim_set_values":
                sim = self._get(self.sensim, d, service)
                sim["values"] = {k: int(d.get(k, 0)) for k in self.sensim_keys()}
                return ok
            case "sensim_set_label": self._get(self.sensim, d, service)["name"] = _label(d["label"]); return ok
            case "sensim_drive": self._get(self.sensim, d, service); return ok
            case "sensim_store":
                if int(d["actor_id"]) not in self.devices:
                    return {"state": False}
                self._get(self.sensim, d, service)["actors"].append(int(d["actor_id"])); return ok
            case "sensim_delete": self._get(self.sensim, d, service); return ok
            case "sensim_factory": self.sensim.pop(int(d["id"]), None); return ok
            case "sensim_get_test":
                return {"id": int(d["id"]), "test_mode": self._get(self.sensim, d, service)["test_mode"]}
            case "sensim_set_test":
                self._get(self.sensim, d, service)["test_mode"] = int(d["test_mode"]); return ok
        raise Unknown(service)

    @staticmethod
    def services():
        """The names `handle` answers, read from its own table."""
        return set(re.findall(r'"([a-z0-9_]+)"', " ".join(re.findall(r"case (.*?):", inspect.getsource(Gateway.handle)))))

    @staticmethod
    def sensim_keys():
        return ("wind_digital", "rain_digital", "temp_digital", "light_digital", "temp_analog",
                "wind_analog", "sun_1_analog", "day_light_analog", "sun_2_analog", "sun_3_analog")


DEVICE_TYPES = ["UNKNOWN", "SHUTTER", "BLIND", "AWNING", "SWITCH", "DIMMER", "NIGHT_LIGHT",
                "DRAWN_LIGHT", "HEATING", "COOLING", "SWITCHDAY", "GATEWAY"]


def create_app(gateway: Gateway | None = None, token: str | None = None) -> web.Application:
    app = web.Application()
    gw = gateway or Gateway()

    async def service(request: web.Request) -> web.Response:
        if token and request.headers.get("Authorization") != f"Bearer {token}":
            return web.json_response({"message": "Unauthorized"}, status=401)
        name = request.match_info["service"]
        data = await request.json() if request.can_read_body else {}
        gw.calls.append((name, data))
        if name == "update_all_devices" and "return_response" in request.query:
            return web.json_response({"message": "Service does not support responses."}, status=400)
        try:
            forced = gw.fail.get(name)
            if forced == "invalid":
                raise Invalid("Invalid input")
            if forced == "schema":
                raise Unknown(name)
            if forced == "failed":
                raise Failed(f"No valid answer from the Selve gateway ({name})")
            result = {"state": False} if forced == "refused" else gw.handle(name, data)
        except Unknown:
            return web.Response(text="400: Bad Request", status=400)
        except Invalid as err:
            return web.json_response({"message": str(err)}, status=400)
        except Failed as err:
            return web.json_response({"message": str(err)}, status=500)
        except (KeyError, ValueError, TypeError) as err:
            return web.json_response({"message": f"invalid input: {err}"}, status=400)
        return web.json_response({"changed_states": [], "service_response": result})

    async def websocket(request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        await ws.send_json({"type": "auth_required"})
        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                continue
            payload = json.loads(msg.data)
            if payload.get("type") == "auth":
                await ws.send_json({"type": "auth_ok"})
            elif payload.get("type") == "subscribe_events":
                gw.listeners.add(ws)
                await ws.send_json({"id": payload["id"], "type": "result", "success": True})
        gw.listeners.discard(ws)
        return ws

    async def emit(request: web.Request) -> web.Response:
        gw.emit(**await request.json())
        return web.json_response({})

    async def fail(request: web.Request) -> web.Response:
        for name, how in (await request.json()).items():
            if how is None:  # switches a failure off again
                gw.fail.pop(name, None)
            else:
                gw.fail[name] = how
        return web.json_response(gw.fail)

    async def close_listeners(_app: web.Application) -> None:
        for ws in list(gw.listeners):  # otherwise stopping waits for the clients to hang up
            await ws.close()

    app.on_shutdown.append(close_listeners)
    async def services(_request: web.Request) -> web.Response:
        return web.json_response([{"domain": "selve", "services": {name: {} for name in Gateway.services()}}])

    app.router.add_get("/api/services", services)
    app.router.add_post("/api/services/selve/{service}", service)
    app.router.add_get("/api/websocket", websocket)
    app.router.add_post("/__emit", emit)   # {"kind": "sender_event", ...}
    app.router.add_post("/__fail", fail)   # {"device_set_label": "refused"}
    return app


if __name__ == "__main__":
    web.run_app(create_app(), host="127.0.0.1", port=8123)
