import test from "node:test";
import assert from "node:assert/strict";
import * as s from "../src/selve.js";

test("analog sensor values follow the scales of the specification", () => {
  assert.equal(s.fromRaw("temp_analog", 0), -40);
  assert.equal(s.fromRaw("temp_analog", 80), 0);
  assert.equal(s.fromRaw("temp_analog", 250), 85);
  assert.equal(s.fromRaw("wind_analog", 100), 50);
  assert.equal(s.fromRaw("sun_1_analog", 250), 125);
  assert.equal(s.fromRaw("day_light_analog", 250), 1000);
  for (const key of Object.keys(s.ANALOG)) assert.equal(s.fromRaw(key, -1), null, key);
  assert.equal(s.formatAnalog("temp_analog", 117), "18.5 °C");
  assert.equal(s.formatAnalog("day_light_analog", 250), "1000 Lux");
  assert.equal(s.formatAnalog("wind_analog", -1), null);
});

test("physical values convert back to raw values within range", () => {
  assert.equal(s.toRaw("temp_analog", 20), 120);
  assert.equal(s.toRaw("temp_analog", -40), 0);
  assert.equal(s.toRaw("temp_analog", 500), 250);
  assert.equal(s.toRaw("wind_analog", 12.5), 25);
  assert.equal(s.toRaw("day_light_analog", 400), 100);
  assert.equal(s.toRaw("sun_1_analog", null), -1);
  for (const key of Object.keys(s.ANALOG))
    for (const raw of [0, 1, 80, s.ANALOG[key].max]) assert.equal(s.toRaw(key, s.fromRaw(key, raw)), raw);
});

test("digital sensor values: 1 is no alarm, 2 is the alarm", () => {
  assert.equal(s.nameOf("rain", 0), "NONE");
  assert.equal(s.nameOf("rain", 1), "NO_ALARM");
  assert.equal(s.nameOf("rain", 2), "ALARM");
  assert.equal(s.nameOf("temp", 2), "FREEZING");
  assert.equal(s.nameOf("light", 4), "LIGHT");
  assert.equal(s.nameOf("light", 9), "NONE");
});

test("names are limited to 23 bytes and may not break the XML", () => {
  assert.equal(s.labelError("Wohnzimmer"), null);
  assert.equal(s.labelError("x".repeat(23)), null);
  assert.equal(s.labelError("x".repeat(24)), "tooLong");
  assert.equal(s.labelBytes("Küche"), 6);
  assert.equal(s.labelError("ü".repeat(12)), "tooLong");
  assert.equal(s.labelError("ü".repeat(11)), null);
  for (const bad of ["a&b", "a<b", "a>b", 'a"b', "a'b"]) assert.equal(s.labelError(bad), "forbidden");
  assert.equal(s.labelError("  "), "empty");
  assert.equal(s.labelError(" " + "x".repeat(23) + " "), null); // stored without the spaces around it
});

test("a gateway state that could not be read is not the bootloader", () => {
  assert.equal(s.gatewayState(3), "READY");
  assert.equal(s.gatewayState(0), "BOOTLOADER");
  assert.equal(s.gatewayState(null), null);
  assert.equal(s.gatewayState(9), null);
});

test("radio addresses are shown and read as hex", () => {
  assert.equal(s.hexAddress("327070"), "0x04FD9E");
  assert.equal(s.hexAddress(""), "");
  assert.equal(s.parseAddress("0x04FD9E"), 327070);
  assert.equal(s.parseAddress("04FD9E"), 327070);
  assert.equal(s.parseAddress("327070"), 0x327070); // as printed on the device: always hexadecimal
  assert.equal(s.parseAddress("xyz"), null);
  assert.equal(s.parseAddress(""), null);
  assert.equal(s.parseAddress("0x800000", 0, 0x7fffff), null);
});

test("group masks decode to actuator ids", () => {
  assert.deepEqual(s.maskToIds("OwAAAAAAAAA="), [0, 1, 3, 4, 5]);
  assert.deepEqual(s.maskToIds("AAAAAAAAAAA="), []);
  assert.deepEqual(s.maskToIds("AAAAAAAAAIA="), [63]);
  assert.deepEqual(s.maskToIds(""), []);
});

test("free ids and value names", () => {
  assert.deepEqual(s.freeIds([0, 1, 3], 5), [2, 4]);
  assert.equal(s.nameOf("gateway", 3), "READY");
  assert.equal(s.nameOf("movement", 2), "UP");
  assert.equal(s.deviceType(3).kind, "awning");
  assert.equal(s.deviceType(99).value, "UNKNOWN");
  assert.equal(s.NAMES.senderEvent[12], "SELECT");
});

test("reads are told apart from commands", () => {
  for (const name of ["device_get_info", "get_duty", "device_scan_result", "group_read", "ping_gateway",
    "gateway_state", "iveo_command_result", "sensor_update_values"]) assert.ok(s.isRead(name), name);
  for (const name of ["device_move_up", "set_led", "group_write", "device_scan_start", "reset",
    "device_set_label", "factory_reset_gateway"]) assert.ok(!s.isRead(name), name);
});

test("covers are shown as open percent, awnings and switches as they are", () => {
  assert.equal(s.displayPercent("cover", 0), 100);
  assert.equal(s.displayPercent("cover", 100), 0);
  assert.equal(s.displayPercent("cover", 30), 70);
  assert.equal(s.displayPercent("awning", 30), 30);
  assert.equal(s.displayPercent("switch", 100), 100);
  assert.equal(s.displayPercent("cover", null), null);
  assert.equal(s.displayPercent("cover", s.displayPercent("cover", 42)), 42);
});
