"""Backend against the fake Home Assistant: python -m unittest discover tests"""
import asyncio
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "dev"))
import fake_ha  # noqa: E402
import run  # noqa: E402

JSON = {"Content-Type": "application/json"}


class Backend(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.gw = fake_ha.Gateway()
        self.ha = TestServer(fake_ha.create_app(self.gw, token="secret"))
        await self.ha.start_server()
        self.clients = []
        self.frontend = Path(tempfile.mkdtemp())
        (self.frontend / "index.html").write_text("<html>ui</html>")
        self.client = await self._client()

    async def _client(self, **kwargs):
        app = run.create_app(ha_url=str(self.ha.make_url("")), ha_token="secret",
                             frontend=self.frontend, **kwargs)
        client = TestClient(TestServer(app))
        await client.start_server()
        self.clients.append(client)
        return client

    async def asyncTearDown(self):
        for client in self.clients:  # first: they hold the event connection
            await client.close()
        await self.ha.close()

    async def call(self, service, data=None, client=None):
        resp = await (client or self.client).post(f"/api/call/{service}", json=data or {})
        return resp.status, await resp.json()

    async def test_read_returns_the_integration_response(self):
        status, body = await self.call("device_get_info", {"id": 0})
        self.assertEqual((status, body["ok"], body["result"]["name"]), (200, True, "Schlafzimmer"))

    async def test_write_reaches_the_gateway(self):
        status, body = await self.call("device_set_label", {"id": 0, "label": "Neu"})
        self.assertEqual((status, body["ok"]), (200, True))
        self.assertEqual(self.gw.devices[0]["name"], "Neu")

    async def test_rejected_input_is_an_error_with_the_reason(self):
        status, body = await self.call("device_set_label", {"id": 0, "label": "x" * 30})
        self.assertEqual((status, body["ok"], body["kind"]), (400, False, "invalid"))
        self.assertIn("too long", body["error"])
        self.assertEqual(self.gw.devices[0]["name"], "Schlafzimmer")

    async def test_refused_command_is_an_error(self):
        self.gw.fail = {"device_delete": "refused"}
        status, body = await self.call("device_delete", {"id": 0})
        self.assertEqual((status, body["ok"], body["kind"]), (502, False, "refused"))

    async def test_gateway_without_answer_is_an_error(self):
        status, body = await self.call("device_get_info", {"id": 42})
        self.assertEqual((status, body["kind"]), (502, "gateway"))
        self.assertIn("No valid answer", body["error"])

    async def test_dead_gateway_ping_is_an_error(self):
        self.gw.fail = {"ping_gateway": "refused"}
        self.assertEqual((await self.call("ping_gateway"))[0], 502)

    async def test_off_is_a_value_not_an_error(self):
        await self.call("set_led", {"state": False})
        status, body = await self.call("get_led")
        self.assertEqual((status, body["result"]), (200, {"state": 0}))

    async def test_service_without_response_support(self):
        self.assertEqual((await self.call("update_all_devices"))[0], 200)

    async def test_unknown_and_unlisted_services_are_not_forwarded(self):
        for service in ("firmware_update", "device_set_value", "nope"):
            status, body = await self.call(service)
            self.assertEqual((status, body["kind"]), (404, "unknown_service"))
        self.assertEqual(self.gw.calls, [])

    async def test_every_listed_service_exists_in_the_fake(self):
        sample = {"id": 0, "label": "a", "name": "a", "type": "SHUTTER", "address": 1, "function": "SELECT",
                  "degrees": 5, "ids": "0", "config": "NONE", "activity": 1, "command": "STOP",
                  "actor_id": 0, "test_mode": 0, "channel": 1, "reset_count": 1, "mode": 0,
                  "net_address": 1, "state": True}
        for service in sorted(run.SERVICES):
            self.gw.__init__()
            data = dict(sample, id=5 if service.startswith("iveo") else 7 if "write_manual" in service else 0)
            if service.startswith("device_move") or service.startswith("device_save_pos"):
                data["type"], data["command"] = "DEVICE", "MANUAL"
            if service.startswith("group_move") or service == "group_stop":
                data["command"] = "MANUAL"
            if service == "sensim_drive":
                data["command"] = "STOP"
            status, body = await self.call(service, data)
            self.assertNotIn("not found", str(body.get("error")), service)
            self.assertEqual(status, 200, f"{service}: {body}")

    async def test_missing_integration_is_named(self):
        # Home Assistant answers an unknown service with a bare 400; only its service list tells why.
        run.SERVICES = run.SERVICES | {"brand_new"}
        self.addCleanup(setattr, run, "SERVICES", run.SERVICES - {"brand_new"})
        status, body = await self.call("brand_new")
        self.assertEqual((status, body["kind"]), (502, "integration"))

    async def test_data_of_the_wrong_shape_is_invalid_not_a_missing_integration(self):
        self.gw.fail = {"device_get_info": "schema"}
        status, body = await self.call("device_get_info", {"id": "abc"})
        self.assertEqual((status, body["kind"], body["error"]), (400, "invalid", ""))

    async def test_an_integration_too_old_for_group_writing_is_named(self):
        data = {"id": 3, "ids": [0, 1], "name": "Neu"}
        for version in ("3.3.9", "3.4.1"):
            self.gw.version = version
            status, body = await self.call("group_write", data)
            self.assertEqual((status, body["kind"]), (502, "integration"), version)
        # 3.3 would accept the list and write other actuators: nothing may be sent.
        self.assertNotIn("group_write", [name for name, _ in self.gw.calls])

    async def test_bare_400_for_a_group_without_a_known_version_is_an_old_integration(self):
        self.gw.version = None
        self.gw.fail = {"group_write": "schema"}
        status, body = await self.call("group_write", {"id": 3, "ids": [0], "name": "Neu"})
        self.assertEqual((status, body["kind"]), (502, "integration"))

    async def test_a_current_integration_keeps_rejected_group_input_as_rejected(self):
        status, body = await self.call("group_write", {"id": 99, "ids": [64], "name": "Neu"})
        self.assertEqual((status, body["kind"]), (400, "invalid"))
        status, body = await self.call("group_write", {"id": 3, "ids": [0], "name": "Neu"})
        self.assertEqual((status, body["ok"]), (200, True))

    async def test_the_fake_rejects_what_the_integration_rejects(self):
        for service, data in (("device_get_info", {}), ("device_get_info", {"id": "abc"}),
                              ("device_move_up", {"id": 0}), ("device_set_type", {"id": 0, "type": "ROCKET"}),
                              ("group_write", {"id": 1, "ids": [64], "name": "x"}),
                              ("sensim_set_config", {"id": 0, "activity": "maybe"})):
            status, body = await self.call(service, data)
            self.assertEqual((status, body["kind"]), (400, "invalid"), (service, data))

    async def test_the_fake_can_answer_slowly_and_leave_actuators_unnamed(self):
        resp = await self.client.session.post(self.ha.make_url("/__delay"), json={"device_get_info": 0.3})
        self.assertEqual(resp.status, 200)
        self.gw.devices[0]["name"] = ""
        loop = asyncio.get_running_loop()
        started = loop.time()
        self.assertEqual((await self.call("device_get_info", {"id": 0}))[1]["result"]["name"], "")
        self.assertGreaterEqual(loop.time() - started, 0.3)
        self.gw.none_names = True
        self.assertEqual((await self.call("device_get_info", {"id": 0}))[1]["result"]["name"], "None")

    async def test_only_json_objects_are_forwarded(self):
        for data in ([], "x", 5):
            resp = await self.client.post("/api/call/set_led", json=data)
            self.assertEqual((resp.status, (await resp.json())["kind"]), (400, "invalid"), data)
        resp = await self.client.post("/api/call/set_led", data="[" * 100000, headers={"Content-Type": "application/json"})
        self.assertIn(resp.status, (400, 413))
        self.assertEqual(self.gw.calls, [])

    async def test_an_answer_without_a_value_is_an_error(self):
        for answer in ({"state": None}, {"version": False}):
            with mock.patch.object(self.gw, "handle", return_value=answer):
                status, body = await self.call("gateway_state")
                self.assertEqual((status, body["kind"]), (502, "refused"), answer)

    async def test_wrong_token_and_unreachable_home_assistant(self):
        client = await self._client()
        client.app[run.BACKEND].ha_token = "wrong"
        self.assertEqual((await self.call("ping_gateway", client=client))[1]["kind"], "auth")
        await self.ha.close()
        status, body = await self.call("ping_gateway")
        self.assertEqual((status, body["kind"]), (502, "unreachable"))

    async def test_batch_answers_each_call(self):
        resp = await self.client.post("/api/batch", json=[
            {"service": "device_get_info", "data": {"id": 0}},
            "nonsense",
            {"service": "device_get_info", "data": {"id": 42}},
            {"service": "get_duty"}])
        body = await resp.json()
        self.assertEqual([b["ok"] for b in body], [True, False, False, True])
        self.assertEqual(body[3]["result"]["rfTraffic"], 4)

    async def test_log_records_calls_errors_and_events(self):
        await self.call("device_get_info", {"id": 0})
        await self.call("device_get_info", {"id": 42})
        for _ in range(50):
            if self.client.app[run.BACKEND].events_connected:
                break
            await asyncio.sleep(0.05)
        self.gw.emit("sender_event", id=0, senderName="Handsender", event=1)
        await asyncio.sleep(0.2)
        body = await (await self.client.get("/api/log")).json()
        entries = body["entries"]
        self.assertTrue(body["events_connected"])
        self.assertEqual([(e["kind"], e["name"], e["ok"]) for e in entries], [
            ("call", "device_get_info", True), ("call", "device_get_info", False),
            ("event", "sender_event", True)])
        self.assertEqual(entries[2]["data"], {"id": 0, "senderName": "Handsender", "event": 1})
        newer = await (await self.client.get(f"/api/log?since={entries[1]['seq']}")).json()
        self.assertEqual(len(newer["entries"]), 1)
        await self.client.post("/api/log/clear", json={})
        self.assertEqual((await (await self.client.get("/api/log")).json())["entries"], [])

    async def test_form_posts_from_other_pages_are_refused(self):
        resp = await self.client.post("/api/call/factory_reset_gateway", data="x",
                                      headers={"Content-Type": "text/plain"})
        self.assertEqual(resp.status, 415)
        resp = await self.client.post("/api/call/factory_reset_gateway")
        self.assertEqual(resp.status, 415)
        self.assertEqual(self.gw.calls, [])

    async def test_only_the_ingress_proxy_may_connect_unless_direct_access_is_on(self):
        closed = await self._client()
        closed.app[run.BACKEND].supervised = True
        self.assertEqual((await closed.get("/")).status, 403)
        self.assertEqual((await closed.post("/api/call/ping_gateway", json={})).status, 403)
        opened = await self._client(direct_access=True)
        opened.app[run.BACKEND].supervised = True
        self.assertEqual((await opened.get("/")).status, 200)
        run.INGRESS_PROXY, old = "127.0.0.1", run.INGRESS_PROXY
        self.addCleanup(setattr, run, "INGRESS_PROXY", old)
        self.assertEqual((await closed.get("/")).status, 200)
        # Behind the proxy the browser's address is Home Assistant's, whatever its name is.
        self.assertEqual((await closed.get("/", headers={"Host": "ha.example.com"})).status, 200)

    async def test_direct_access_refuses_names_a_foreign_website_could_use(self):
        for host, status in (("192.168.1.5:8199", 200), ("homeassistant:8199", 200), ("[fd00::1]:8199", 200),
                             ("homeassistant.local:8199", 200), ("rebind.attacker.example:8199", 403)):
            resp = await self.client.get("/api/info", headers={"Host": host})
            self.assertEqual(resp.status, status, host)
        resp = await self.client.post("/api/call/ping_gateway", json={}, headers={"Origin": "http://evil.example"})
        self.assertEqual(resp.status, 403)
        self.assertEqual(self.gw.calls, [])

    async def test_home_assistant_restarting_is_not_blamed_on_the_gateway(self):
        with mock.patch.object(self.gw, "handle", side_effect=web.HTTPServiceUnavailable()):
            status, body = await self.call("ping_gateway")
        self.assertEqual((status, body["kind"]), (502, "unreachable"))

    async def test_serves_the_frontend(self):
        resp = await self.client.get("/")
        self.assertEqual((resp.status, await resp.text()), (200, "<html>ui</html>"))
        self.assertEqual(resp.headers["Cache-Control"], "no-cache")
        info = await (await self.client.get("/api/info")).json()
        self.assertEqual(info["direct_access"], False)


if __name__ == "__main__":
    unittest.main()
